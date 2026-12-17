// Each stock's return over a year, its market capitalization and its dividend: what stock-returns-update (industry_returns.lsp) keeps in the table
// stock_returns on the Mac. A stock's return is what its price gained over the year, plus the dividend, as a fraction of the price it started at:
//
//     return = (end price - start price + dividend) / start price
//
// The prices are the closing prices of the first and last days Schwab has in the year; the dividend is Schwab's dividendAmount (the dividend at its current
// rate), and the market capitalization is Schwab's marketCap. The Mac's year ends on the day it is asked for. Here it ends on the last day of the last whole
// week, so that every stock has the same year, and the table is made again once a week, when the weekly prices are.
//
// Schwab misses some splits, and then the price a year ago is of other shares than the price now. The weekly prices of such a stock are corrected (splits.js),
// and the price a year ago is corrected here by as much as they were (correction).
//
// A batch of stocks costs a request to Schwab for each stock's prices, and one more for all their market caps and dividends.

import { RETURNS_ROWS_PER_STATEMENT, RETURNS_YEARS } from "./config.js";
import { addYears, dayOfMilliseconds, endOfPeriod, lastWholePeriod, milliseconds, periodOf } from "./dates.js";
import { SignInError, schwabGet } from "./schwab.js";
import { STOCKS_WHERE, inParallel, kindOfError, marketDataSymbol, pause } from "./shared.js";
import { correctedCloses } from "./splits.js";
import { bumpVersion } from "./store.js";

const NO_PRICES_NOTE = "Schwab has no prices for it";
const NO_FACTS_NOTE = "Schwab has no market cap or dividend for it";

/** The day the year of the returns ends on: the last day of the last whole week before today. */
export function returnsEnd(today) {
  return endOfPeriod("weekly", lastWholePeriod("weekly", today));
}

/** The next `limit` stocks that have no return yet for the year that ends on `end`. */
export async function returnsStocksBehind(db, end, limit) {
  const answer = await db.prepare(
    `SELECT t.ticker AS ticker FROM ticker_industry t LEFT JOIN stock_returns r ON r.ticker = t.ticker AND r.year_end = ?1
      WHERE ${STOCKS_WHERE} AND r.ticker IS NULL ORDER BY t.ticker LIMIT ?2`).bind(end, limit).all();
  return answer.results.map((row) => row.ticker);
}

/** How many stocks there are, and how many have their return for the year that ends on `end`. */
export async function returnsProgress(db, end) {
  return db.prepare(
    `SELECT COUNT(*) AS stocks, COUNT(r.ticker) AS asked FROM ticker_industry t
       LEFT JOIN stock_returns r ON r.ticker = t.ticker AND r.year_end = ?1 WHERE ${STOCKS_WHERE}`).bind(end).first();
}

/** Schwab's market cap and annual dividend for the tickers: a Map from ticker to [marketCap, dividend]. A ticker Schwab does not know is not in it. */
async function askForFacts(token, tickers) {
  const answer = await schwabGet(token, "/marketdata/v1/instruments", { symbol: tickers.join(","), projection: "fundamental" });
  const facts = new Map();
  for (const instrument of (answer && answer.instruments) || []) {
    if (instrument.fundamental) facts.set(instrument.symbol, [instrument.fundamental.marketCap ?? 0, instrument.fundamental.dividendAmount ?? 0]);
  }
  return facts;
}

/** What to multiply Schwab's price a year ago by, for the splits Schwab has missed: the weekly close of the year's first week, as corrected in the database
 *  (corrected is a Map from week to close), over Schwab's own close at the end of that week. days is Schwab's [day, close] for each day of the year. */
function correction(days, corrected) {
  const firstWeek = periodOf("weekly", days[0][0]);
  const endOfWeek = days.filter(([day]) => periodOf("weekly", day) === firstWeek).at(-1);
  const ours = corrected.get(firstWeek);
  return ours > 0 && endOfWeek[1] > 0 ? ours / endOfWeek[1] : 1;
}

/** The first and last closing prices Schwab has for the stock in the year: {first: [day, close], last: [day, close]}, or {note}, or {problem}. corrected
 *  is the stock's weekly closes if Schwab has missed a split of it, or undefined. */
async function askForYear(token, ticker, start, end, corrected) {
  try {
    const answer = await schwabGet(token, "/marketdata/v1/pricehistory", {
      symbol: marketDataSymbol(ticker), periodType: "year", frequencyType: "daily", frequency: 1, startDate: milliseconds(start), endDate: milliseconds(end),
    });
    const candles = ((answer && answer.candles) || []).filter((candle) => typeof candle.close === "number");
    if (candles.length === 0) return { note: NO_PRICES_NOTE };
    const days = candles.map((candle) => [dayOfMilliseconds(candle.datetime), candle.close]);
    const [firstDay, firstClose] = days[0];
    return { first: [firstDay, corrected ? firstClose * correction(days, corrected) : firstClose], last: days.at(-1) };
  } catch (error) {
    const kind = kindOfError(error);
    return kind === "note" ? { note: error.message } : { problem: kind, error };
  }
}

/** A row of stock_returns: [ticker, year_end, start_date, end_date, start_price, end_price, dividend, market_cap, return, note]. */
function returnsRow(ticker, end, prices, facts) {
  const hasPrices = !prices.note;
  const marketCap = facts ? facts[0] : null;
  const dividend = facts ? facts[1] : 0;
  const startPrice = hasPrices ? prices.first[1] : null;
  const endPrice = hasPrices ? prices.last[1] : null;
  const yearReturn = hasPrices && startPrice !== 0 ? (endPrice - startPrice + dividend) / startPrice : null;
  const note = !hasPrices ? prices.note : facts ? "" : NO_FACTS_NOTE;
  return [ticker, end, hasPrices ? prices.first[0] : null, hasPrices ? prices.last[0] : null, startPrice, endPrice, dividend, marketCap, yearReturn, note];
}

/** Asks Schwab about the stocks and replaces their rows of stock_returns. Returns {saved, tooMany, text}. A stock whose request failed in a way that may pass is
 *  left for a later batch. */
export async function updateReturns(env, token, tickers, end) {
  const start = addYears(end, -RETURNS_YEARS);
  let facts;
  try {
    facts = await askForFacts(token, tickers);
  } catch (error) {
    const kind = kindOfError(error);
    if (kind === "sign-in") throw new SignInError(`Schwab refused the sign-in (${error.message})`);
    return { saved: 0, tooMany: kind === "stop", text: `Schwab would not give the market caps (${error.message})` };
  }
  const corrected = await correctedCloses(env.DB, tickers);
  let stopped = null;
  let retryLater = 0;
  const rows = [];
  await inParallel(tickers, pause(env), async (ticker) => {
    if (stopped) return;
    const prices = await askForYear(token, ticker, start, end, corrected.get(ticker));
    if (prices.problem === "stop" || prices.problem === "sign-in") stopped = stopped || prices;
    else if (prices.problem === "retry") retryLater++;
    else rows.push(returnsRow(ticker, end, prices, facts.get(ticker) || null));
  });
  if (rows.length > 0) {
    const statements = [];
    for (let first = 0; first < rows.length; first += RETURNS_ROWS_PER_STATEMENT) {
      statements.push(env.DB.prepare(
        `INSERT OR REPLACE INTO stock_returns (ticker, year_end, start_date, end_date, start_price, end_price, dividend, market_cap, return, note)
           SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]'), json_extract(value, '$[2]'), json_extract(value, '$[3]'),
                  json_extract(value, '$[4]'), json_extract(value, '$[5]'), json_extract(value, '$[6]'), json_extract(value, '$[7]'),
                  json_extract(value, '$[8]'), json_extract(value, '$[9]') FROM json_each(?1)`)
        .bind(JSON.stringify(rows.slice(first, first + RETURNS_ROWS_PER_STATEMENT))));
    }
    await env.DB.batch([...statements, bumpVersion(env.DB)]);
  }
  if (stopped && stopped.problem === "sign-in") throw new SignInError(`Schwab refused the sign-in (${stopped.error.message})`);
  const parts = [`${rows.length} saved`];
  if (retryLater > 0) parts.push(`${retryLater} to try again`);
  if (stopped) parts.push("Schwab said too many requests, so it stopped early");
  return { saved: rows.length, tooMany: Boolean(stopped), text: parts.join(", ") };
}
