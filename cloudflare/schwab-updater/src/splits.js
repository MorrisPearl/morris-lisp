// What is done when a stock splits. Schwab changes a stock's old prices when it splits (3 for 1: each is divided by 3), but the updater asks only for the
// weeks and months it lacks (prices.js), so the prices it has from before the split would stay as they were, beside new ones a third as high. So:
//
//   1. Each day, findSplits asks Financial Modeling Prep for the splits of the last SPLITS_DAYS_BACK days, and puts those of our stocks that are not there
//      yet in the table stock_splits. A split is seen the day after it took effect: early on the day itself Schwab may not have changed its prices.
//   2. Then, for each stock with a split that is not settled, updateSplits asks Schwab for all the weeks and months that are kept, and replaces the stock's.
//
// stock_splits has a row for each split: ticker, date, numerator and denominator (3 and 1 for 3 for 1; 1 and 20 for a reverse split), asked (the day
// Schwab was last asked because of it), settled (1 once there is no more to do), and result (how it went: CHANGED, CORRECTED, and so on, below).
//
// A split is settled, and not handled again, when Schwab's old prices have changed by it. If they have not, Schwab may be late, and is asked again each
// day until SPLIT_DAYS_TO_WAIT days after the split. By then Schwab has either missed the split, as it sometimes does, or the prices were already right
// when they were first read. FMP's prices, which are changed for every split, tell which (schwabMissed). If Schwab has missed it, the prices from before
// the split are corrected here, and the split is marked CORRECTED. The correction is made again, if it is still needed, each time the stock is read.
//
// FMP's list has stock dividends and many spin-offs too, each as the split that would have lowered the price as much; they are handled as splits are. A
// spin-off that is not in the list is not handled.

import { FREQUENCIES, SPLITS_DAYS_BACK, SPLIT_DAYS_TO_WAIT, SPLIT_TOLERANCE } from "./config.js";
import { addDays, endOfPeriod, periodOf } from "./dates.js";
import { askFmp, fmpPause, fmpSymbol } from "./fmp.js";
import { askForAll, batchResult, periodsKept, priceStatements } from "./prices.js";
import { STOCKS_WHERE, inParallel } from "./shared.js";
import { bumpVersion } from "./store.js";

export const CHANGED = "Schwab's old prices have changed";
export const CORRECTED = "Schwab missed it, so the old prices were corrected here";
export const NOT_CHANGED = "Schwab's old prices are the same as those we had";
export const NO_PRICES = "Schwab has no prices for it, so the old ones were kept";
export const FAILED = "Schwab or FMP did not answer";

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

/** The stocks with splits that are not settled and that Schwab has not been asked about today: as many tickers as `room` requests are enough for. */
export async function stocksThatSplit(db, today, room) {
  await db.prepare(CREATE_STOCK_SPLITS).run();
  const most = Math.max(1, Math.floor(room / FREQUENCIES.length));
  const answer = await db.prepare(
    `SELECT DISTINCT ticker FROM stock_splits
      WHERE settled = 0 AND date < ?1 AND (asked IS NULL OR asked != ?1) ORDER BY ticker LIMIT ?2`).bind(today, most).all();
  return answer.results.map((row) => row.ticker);
}

/** Every split we know of up to the day, settled or not, of the tickers: a Map from ticker to [{date, numerator, denominator, settled, result}, ...]. */
async function splitsOf(db, tickers, today) {
  const answer = await db.prepare(
    `SELECT ticker, date, numerator, denominator, settled, result FROM stock_splits
      WHERE date < ?1 AND ticker IN (SELECT value FROM json_each(?2)) ORDER BY ticker, date`).bind(today, JSON.stringify(tickers)).all();
  const splits = new Map(tickers.map((ticker) => [ticker, []]));
  for (const { ticker, ...split } of answer.results) splits.get(ticker).push(split);
  return splits;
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

/** What a split multiplies the prices from before it by: a third for 3 for 1, 20 for 1 for 20. */
function factorOf(split) {
  return split.denominator / split.numerator;
}

/** Whether a price that was multiplied by `change` was changed by the split, and not left as it was: whether `change` is nearer to the split's factor than
 *  to 1 (nearer as a ratio, hence the logarithms). */
function isNearerToSplit(change, split) {
  return Math.abs(Math.log(change / factorOf(split))) < Math.abs(Math.log(change));
}

/** Whether Schwab's old prices have changed by the split. It looks at the oldest week that is in both `before` (a Map from week to close) and `rows`
 *  (Schwab's [week, close] now), since the weeks just before the split may have been read after Schwab changed them. */
export function pricesChanged(before, rows, split) {
  const oldest = rows.find(([week, close]) => week < periodOf("weekly", split.date) && before.get(week) > 0 && close > 0);
  return Boolean(oldest) && isNearerToSplit(oldest[1] / before.get(oldest[0]), split);
}

/** Whether the price moved on the day of the split as a split would move it, and not as if there were none. days is FMP's, the earliest first. FMP has
 *  changed the price of the day before for the split; multiplying by the split's factor gives the move as it was. (FMP has a few splits that did not
 *  happen, or not on that day, and some spin-offs and stock dividends that came with a payment that made up for them.) */
function movedOnTheDay(days, split) {
  const dayBefore = days.filter((day) => day.date < split.date).at(-1);
  const dayOf = days.find((day) => day.date >= split.date);
  return Boolean(dayBefore && dayOf) && isNearerToSplit(dayOf.price / dayBefore.price * factorOf(split), split);
}

/** Whether Schwab has missed the split, so that its closes from before it (rows of [week, close]) are not changed for it, as FMP's are. FMP's close over
 *  Schwab's is worked out for the last week before the split and for the first week that ends after it. If Schwab has missed the split, the first of these
 *  is the second times the split's factor; if not, they are the same. A split that did not move the price is not counted (movedOnTheDay). Returns false
 *  if there is nothing to tell by, and null if FMP did not answer. */
export async function schwabMissed(env, ticker, rows, split) {
  const splitWeek = periodOf("weekly", split.date);
  const before = rows.filter(([week]) => week < splitWeek).at(-1);
  const after = rows.find(([week]) => week >= splitWeek);
  if (!before || !after) return false;
  const answer = await askFmp(env.FMP_API_KEY, "/stable/historical-price-eod/light",
                              { symbol: fmpSymbol(ticker), from: before[0], to: endOfPeriod("weekly", after[0]) });
  if (answer.problem) return null;
  const days = (answer.list || []).filter((day) => typeof day.date === "string" && day.price > 0).sort((one, other) => (one.date < other.date ? -1 : 1));
  const fmpOverSchwab = ([week, close]) => {
    const lastDay = days.filter((day) => periodOf("weekly", day.date) === week).at(-1);
    return lastDay && close > 0 ? lastDay.price / close : null;
  };
  const [ratioBefore, ratioAfter] = [fmpOverSchwab(before), fmpOverSchwab(after)];
  if (!ratioBefore || !ratioAfter) return false;
  const change = ratioBefore / ratioAfter;
  return isNearerToSplit(change, split) && Math.abs(change / factorOf(split) - 1) < SPLIT_TOLERANCE && movedOnTheDay(days, split);
}

/** The rows ([period, close]) with the closes from before the split changed for it. The close of the period the split is in comes after the split. */
export function correctedFor(split, frequency, rows) {
  const splitPeriod = periodOf(frequency, split.date);
  return rows.map(([period, close]) => [period, period < splitPeriod ? close * factorOf(split) : close]);
}

const waitedLongEnough = (split, today) => today >= addDays(split.date, SPLIT_DAYS_TO_WAIT);

/** What to make of Schwab's answers for a stock ({weekly, monthly}, each {rows} or {note}), given its splits and the weekly closes we had:
 *  {answers: the same, corrected for the splits Schwab has missed, results: a Map from each split to how it went}, or null if FMP did not answer. */
async function judge(env, ticker, answers, splits, before, today) {
  const unsettled = splits.filter((split) => !split.settled);
  if (!answers.weekly.rows) return { answers, results: new Map(unsettled.map((split) => [split, NO_PRICES])) };

  const missed = [];
  for (const split of splits) {
    const mayBeMissed = split.settled ? split.result === CORRECTED : waitedLongEnough(split, today);
    if (!mayBeMissed) continue;
    const isMissed = await schwabMissed(env, ticker, answers.weekly.rows, split);
    if (isMissed === null) return null;
    if (isMissed) missed.push(split);
  }
  const corrected = {};
  for (const frequency of FREQUENCIES) {
    const { rows, ...rest } = answers[frequency];
    corrected[frequency] = rows ? { rows: missed.reduce((changed, split) => correctedFor(split, frequency, changed), rows) } : rest;
  }
  const resultOf = (split) => {
    if (missed.includes(split)) return CORRECTED;
    return pricesChanged(before, corrected.weekly.rows, split) ? CHANGED : NOT_CHANGED;
  };
  return { answers: corrected, results: new Map(unsettled.map((split) => [split, resultOf(split)])) };
}

/** The statement that writes down how it went with a split on the day. */
function splitStatement(db, ticker, split, today, result) {
  const settled = result === CHANGED || result === CORRECTED || (result !== FAILED && waitedLongEnough(split, today));
  return db.prepare("UPDATE stock_splits SET asked = ?3, settled = ?4, result = ?5 WHERE ticker = ?1 AND date = ?2")
    .bind(ticker, split.date, today, Number(settled), result);
}

/** Asks Schwab for the whole weekly and monthly prices of the stocks, replaces them (corrected for the splits Schwab has missed), and writes down how it
 *  went with each split, all of a stock's at once. A stock Schwab has no prices for keeps those it had. Returns {saved, tooMany, text}, as updatePrices
 *  does. */
export async function updateSplits(env, token, tickers, today) {
  const before = await closesWeHave(env.DB, tickers);
  const splits = await splitsOf(env.DB, tickers, today);
  const jobs = tickers.flatMap((ticker) => FREQUENCIES.map((frequency) => (
    { ticker, frequency, ...periodsKept(frequency, today), previous: null })));       // (previous: null is for every period, not only the new ones)
  const { answered, failed, stopped } = await askForAll(env, token, jobs);

  // (a stock is left out if Schwab stopped the batch before it was asked for both its weeks and its months: the next batch asks)
  const asked = tickers.filter((ticker) => [...answered.map(([job]) => job), ...failed].filter((job) => job.ticker === ticker).length === FREQUENCIES.length);
  const statements = [];
  let saved = 0;
  let retryLater = 0;
  await inParallel(asked, fmpPause(env), async (ticker) => {
    const answers = Object.fromEntries(answered.filter(([job]) => job.ticker === ticker).map(([job, answer]) => [job.frequency, answer]));
    const hasFailed = failed.some((job) => job.ticker === ticker);
    const judged = hasFailed ? null : await judge(env, ticker, answers, splits.get(ticker), before.get(ticker), today);
    if (!judged) {
      retryLater++;
      const unsettled = splits.get(ticker).filter((split) => !split.settled);
      statements.push(...unsettled.map((split) => splitStatement(env.DB, ticker, split, today, FAILED)));
      return;
    }
    saved++;
    for (const job of jobs.filter((one) => one.ticker === ticker)) {
      const answer = judged.answers[job.frequency];
      if (answer.rows) statements.push(...priceStatements(env.DB, job, answer));
    }
    for (const [split, result] of judged.results) statements.push(splitStatement(env.DB, ticker, split, today, result));
  });
  if (statements.length > 0) await env.DB.batch([...statements, bumpVersion(env.DB)]);
  return batchResult(saved, retryLater, stopped);
}

// ---------------------------------------------------------------------------------------------------------------------------------------------------
// For the returns
// ---------------------------------------------------------------------------------------------------------------------------------------------------

/** The weekly closes, as corrected here, of those of the tickers that have a split Schwab has missed: a Map from ticker to a Map from week to close. */
export async function correctedCloses(db, tickers) {
  const answer = await db.prepare("SELECT DISTINCT ticker FROM stock_splits WHERE result = ?1 AND ticker IN (SELECT value FROM json_each(?2))")
    .bind(CORRECTED, JSON.stringify(tickers)).all();
  return closesWeHave(db, answer.results.map((row) => row.ticker));
}
