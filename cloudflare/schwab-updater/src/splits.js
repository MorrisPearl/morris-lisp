// What is done when a stock splits. Schwab changes a stock's old prices when it splits (3 for 1: each is divided by 3), but the updater asks only for the
// weeks and months it lacks (prices.js), so the prices it has from before the split would stay as they were, beside new ones a third as high. So:
//
//   1. Each day, findSplits asks Financial Modeling Prep for the splits of the last SPLITS_DAYS_BACK days, and puts those of our stocks that are not there
//      yet in the table stock_splits. A split is seen the day after it took effect: early on the day itself Schwab may not have changed its prices.
//   2. Then, for each stock with a split that is not settled, updateSplits asks Schwab for all the weeks and months that are kept, and replaces the stock's.
//
// stock_splits has a row for each split: ticker, date, numerator and denominator (3 and 1 for 3 for 1; 1 and 20 for a reverse split), asked (the day
// Schwab was last asked because of it), settled (1 once there is no more to do), and result (how it went). A split is settled, and never looked at again,
// when Schwab's old prices have changed by it. If they have not, Schwab may be late, and is asked again each day until SPLIT_DAYS_TO_WAIT days after the
// split. Then it is settled as it stands: the prices were already right when they were first read, or Schwab has missed the split, as it sometimes does.
//
// A spin-off also lowers a stock's old prices, and is not handled: it is seldom in FMP's list.

import { FREQUENCIES, SPLITS_DAYS_BACK, SPLIT_DAYS_TO_WAIT } from "./config.js";
import { addDays, periodOf } from "./dates.js";
import { askFmp } from "./fmp.js";
import { askForAll, batchResult, periodsKept, priceStatements } from "./prices.js";
import { STOCKS_WHERE } from "./shared.js";
import { bumpVersion } from "./store.js";

export const CHANGED = "Schwab's old prices have changed";
export const NOT_CHANGED = "Schwab's old prices are the same as those we had";
export const NO_PRICES = "Schwab has no prices for it, so the old ones were kept";
export const FAILED = "Schwab did not answer";

export const CREATE_STOCK_SPLITS = `CREATE TABLE IF NOT EXISTS stock_splits
  (ticker TEXT, date TEXT, numerator REAL, denominator REAL, asked TEXT, settled INTEGER, result TEXT, PRIMARY KEY (ticker, date))`;

// ---------------------------------------------------------------------------------------------------------------------------------------------------
// The splits, from FMP
// ---------------------------------------------------------------------------------------------------------------------------------------------------

/** The names FMP's symbol may have in our tables: a class of shares, BRK-B at FMP, is BRK.B or BRKB here. */
export function ourNames(symbol) {
  const shareClass = /^([A-Z]+)-([A-Z])$/.exec(symbol);
  return shareClass ? [`${shareClass[1]}.${shareClass[2]}`, shareClass[1] + shareClass[2]] : [symbol];
}

/** FMP's splits of the stocks that are ours (a Set of tickers), as rows of [ticker, date, numerator, denominator]. */
export function splitsOfOurs(list, ours) {
  const isNumber = (value) => Number.isFinite(value) && value > 0;
  return list
    .filter((split) => typeof split.symbol === "string" && typeof split.date === "string" && isNumber(split.numerator) && isNumber(split.denominator))
    .flatMap((split) => ourNames(split.symbol).filter((ticker) => ours.has(ticker)).map((ticker) => [ticker, split.date, split.numerator, split.denominator]));
}

/** Asks FMP for the splits up to yesterday, and puts those of our stocks that are new in stock_splits. Returns a line on it. */
export async function findSplits(env, today) {
  if (!env.FMP_API_KEY) return "skipped: set FMP_API_KEY (wrangler secret put)";
  const answer = await askFmp(env.FMP_API_KEY, "/stable/splits-calendar", { from: addDays(today, -SPLITS_DAYS_BACK), to: addDays(today, -1) });
  if (answer.problem === "key") throw new Error("FMP refused the key (FMP_API_KEY)");
  if (answer.problem || answer.note) throw new Error(answer.note || "FMP did not give the splits");

  const stocks = await env.DB.prepare(`SELECT t.ticker AS ticker FROM ticker_industry t WHERE ${STOCKS_WHERE}`).all();
  const rows = splitsOfOurs(answer.list, new Set(stocks.results.map((row) => row.ticker)));
  await env.DB.prepare(CREATE_STOCK_SPLITS).run();
  const added = await env.DB.prepare(
    `INSERT OR IGNORE INTO stock_splits (ticker, date, numerator, denominator, settled)
       SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]'), json_extract(value, '$[2]'), json_extract(value, '$[3]'), 0 FROM json_each(?1)`)
    .bind(JSON.stringify(rows)).run();
  return `${added.meta.changes} new`;
}

// ---------------------------------------------------------------------------------------------------------------------------------------------------
// The prices, from Schwab
// ---------------------------------------------------------------------------------------------------------------------------------------------------

/** The stocks with splits that are not settled and that Schwab has not been asked about today, as many as `room` requests are enough for:
 *  [{ticker, splits: [{date, numerator, denominator}, ...]}, ...]. */
export async function stocksThatSplit(db, today, room) {
  await db.prepare(CREATE_STOCK_SPLITS).run();
  const answer = await db.prepare(
    `SELECT ticker, date, numerator, denominator FROM stock_splits
      WHERE settled = 0 AND date < ?1 AND (asked IS NULL OR asked != ?1) ORDER BY ticker, date`).bind(today).all();
  const splitsOf = new Map();
  for (const { ticker, ...split } of answer.results) splitsOf.set(ticker, [...(splitsOf.get(ticker) || []), split]);
  const most = Math.max(1, Math.floor(room / FREQUENCIES.length));
  return [...splitsOf].slice(0, most).map(([ticker, splits]) => ({ ticker, splits }));
}

/** The weekly closes the database has now for the tickers: a Map from ticker to a Map from week to close, the oldest week first. */
async function closesWeHave(db, tickers) {
  const answer = await db.prepare(
    "SELECT ticker, period, close FROM weekly_prices WHERE ticker IN (SELECT value FROM json_each(?1)) ORDER BY ticker, period")
    .bind(JSON.stringify(tickers)).all();
  const closes = new Map(tickers.map((ticker) => [ticker, new Map()]));
  for (const { ticker, period, close } of answer.results) closes.get(ticker).set(period, close);
  return closes;
}

/** Whether Schwab's old prices have changed by the split. It looks at the oldest week that is in both `before` (a Map from week to close) and `rows`
 *  (Schwab's [week, close] now), since the weeks just before the split may have been read after Schwab changed them. A 3 for 1 split makes the old price a
 *  third of what it was; it has changed if the new price over the old is nearer to a third than to 1 (nearer as a ratio, hence the logarithms). */
export function pricesChanged(before, rows, split) {
  const oldest = rows.find(([week, close]) => week < periodOf("weekly", split.date) && before.get(week) > 0 && close > 0);
  if (!oldest) return false;
  const [week, close] = oldest;
  const change = Math.log(close / before.get(week));
  const changeOfSplit = Math.log(split.denominator / split.numerator);
  return Math.abs(change - changeOfSplit) < Math.abs(change);
}

/** The statement that writes down how it went with a split on the day. */
function splitStatement(db, ticker, split, today, result) {
  const waitedLongEnough = today >= addDays(split.date, SPLIT_DAYS_TO_WAIT);
  const settled = result === CHANGED || (result !== FAILED && waitedLongEnough);
  return db.prepare("UPDATE stock_splits SET asked = ?3, settled = ?4, result = ?5 WHERE ticker = ?1 AND date = ?2")
    .bind(ticker, split.date, today, Number(settled), result);
}

/** Asks Schwab for the whole weekly and monthly prices of the stocks (as stocksThatSplit gives them), replaces them, and writes down how it went with each
 *  split, all of a stock's at once. A stock Schwab has no prices for keeps those it had. Returns {saved, tooMany, text}, as updatePrices does. */
export async function updateSplits(env, token, stocks, today) {
  const before = await closesWeHave(env.DB, stocks.map((stock) => stock.ticker));
  const jobs = stocks.flatMap(({ ticker }) => FREQUENCIES.map((frequency) => (
    { ticker, frequency, ...periodsKept(frequency, today), previous: null })));       // (previous: null is for every period, not only the new ones)
  const { answered, failed, stopped } = await askForAll(env, token, jobs);

  const statements = [];
  let saved = 0;
  let retryLater = 0;
  for (const { ticker, splits } of stocks) {
    const answers = answered.filter(([job]) => job.ticker === ticker);
    const hasFailed = failed.some((job) => job.ticker === ticker);
    if (!hasFailed && answers.length < FREQUENCIES.length) continue;       // (Schwab stopped the batch before both were asked for: the next batch asks)
    const weekly = answers.find(([job]) => job.frequency === "weekly");
    const weeklyRows = (weekly && weekly[1].rows) || [];
    const resultOf = (split) => {
      if (hasFailed) return FAILED;
      if (weeklyRows.length === 0) return NO_PRICES;
      return pricesChanged(before.get(ticker), weeklyRows, split) ? CHANGED : NOT_CHANGED;
    };
    if (hasFailed) {
      retryLater++;
    } else {
      saved++;
      for (const [job, answer] of answers) if (answer.rows) statements.push(...priceStatements(env.DB, job, answer));
    }
    statements.push(...splits.map((split) => splitStatement(env.DB, ticker, split, today, resultOf(split))));
  }
  if (statements.length > 0) await env.DB.batch([...statements, bumpVersion(env.DB)]);
  return batchResult(saved, retryLater, stopped);
}
