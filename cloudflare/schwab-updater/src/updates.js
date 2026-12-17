// The updates: what stock-prices-update and stock-dividends-update (industry_returns.lsp) do on the Mac, a few stocks at a time. The database is the same
// shape (weekly_prices, weekly_prices_asked, monthly_prices, monthly_prices_asked, stock_dividends, stock_dividend_history), and a stock is "behind" in the
// same way: it has not been asked for the last whole week (or month) yet.
//
// The prices are in prices.js, what is done when a stock splits in splits.js, and the weekly returns of each stock (stock_returns) in returns.js. A day's
// order is the dividends, the stocks that split, the prices, and then the returns.
//
// A batch is a few requests to Schwab, spaced out because Schwab limits how fast it can be asked. A batch asks for as many stocks as fit, saves them, and
// stops; daily.js, which goes on from batch to batch, takes the next ones. When every stock has been asked, a batch does nothing.

import { fmpProgress } from "./fmp.js";
import { BATCH_TOKEN_SECONDS, DIVIDEND_BATCH, FREQUENCIES, MILLISECONDS_PER_SECOND } from "./config.js";
import { TOKEN_GIVEN_SETTING } from "./handout.js";
import { lastWholePeriod, marketToday } from "./dates.js";
import { coverage } from "./coverage.js";
import { priceJobs, pricesProgress, updatePrices } from "./prices.js";
import { returnsEnd, returnsProgress, returnsStocksBehind, updateReturns } from "./returns.js";
import { SignInError, accessToken, schwabGet, signInStatus } from "./schwab.js";
import { STOCKS_WHERE, callsPerBatch, inParallel, pause } from "./shared.js";
import { stocksThatSplit, updateSplits } from "./splits.js";
import { acquireLock, bumpVersion, getSetting, noteRun, recentRuns, releaseLock, setSetting } from "./store.js";

const DIVIDENDS_DAY_SETTING = "dividends_day";
const LAST_PROBLEM_SETTING = "last_problem";
const DIVIDEND_ROWS_PER_STATEMENT = 500;   // (a statement may be only 100 KB long)

// ---------------------------------------------------------------------------------------------------------------------------------------------------
// Dividends
// ---------------------------------------------------------------------------------------------------------------------------------------------------

// stock_dividends is a picture of today (Schwab gives only the latest or next ex-date, and the dividend at its current rate). stock_dividend_history keeps
// each picture, a row for each stock and ex-date, so that it grows into a record of what was paid. The same SQL as stock-dividends--record-history.
const RECORD_HISTORY_SQL = `
  INSERT INTO stock_dividend_history (ticker, ex_date, payment, annual_dividend, payments_per_year, first_seen, last_seen)
    SELECT ticker, ex_date, CASE WHEN payments_per_year > 0 THEN annual_dividend / payments_per_year ELSE annual_dividend END,
           annual_dividend, payments_per_year, ?1, ?1
      FROM stock_dividends WHERE annual_dividend > 0 AND ex_date != ''
    ON CONFLICT (ticker, ex_date) DO UPDATE SET payment = excluded.payment, annual_dividend = excluded.annual_dividend,
                                               payments_per_year = excluded.payments_per_year, last_seen = excluded.last_seen`;

/** Schwab's dividend facts for the tickers: rows of [ticker, annual_dividend, payments_per_year, ex_date ("" if none)]. */
async function askForDividends(token, tickers) {
  const answer = await schwabGet(token, "/marketdata/v1/instruments", { symbol: tickers.join(","), projection: "fundamental" });
  const exDate = (facts) => (typeof facts.dividendDate === "string" && facts.dividendDate.length >= "YYYY-MM-DD".length ? facts.dividendDate.slice(0, 10) : "");
  return ((answer && answer.instruments) || [])
    .filter((instrument) => instrument.fundamental)
    .map(({ symbol, fundamental }) => [symbol, fundamental.dividendAmount ?? 0, fundamental.dividendFreq ?? 0, exDate(fundamental)]);
}

/** Replaces stock_dividends with Schwab's dividend facts for every stock, and adds them to the history. Nothing is changed unless every request worked. */
async function updateDividends(env, token, today) {
  const stocks = await env.DB.prepare(`SELECT t.ticker AS ticker FROM ticker_industry t WHERE ${STOCKS_WHERE} ORDER BY t.ticker`).all();
  const tickers = stocks.results.map((row) => row.ticker);
  const batches = [];
  for (let start = 0; start < tickers.length; start += DIVIDEND_BATCH) batches.push(tickers.slice(start, start + DIVIDEND_BATCH));
  if (batches.length > callsPerBatch(env) - 1) {
    throw new Error(`the dividends take ${batches.length} requests to Schwab, more than a batch's ${callsPerBatch(env)}: raise SCHWAB_CALLS_PER_BATCH`);
  }
  const found = await inParallel(batches, pause(env), (batch) => askForDividends(token, batch));
  const facts = found.flat();
  const statements = [env.DB.prepare("DELETE FROM stock_dividends")];
  for (let start = 0; start < facts.length; start += DIVIDEND_ROWS_PER_STATEMENT) {
    statements.push(env.DB.prepare(
      `INSERT OR REPLACE INTO stock_dividends (ticker, annual_dividend, payments_per_year, ex_date)
         SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]'), json_extract(value, '$[2]'), json_extract(value, '$[3]') FROM json_each(?1)`)
      .bind(JSON.stringify(facts.slice(start, start + DIVIDEND_ROWS_PER_STATEMENT))));
  }
  statements.push(env.DB.prepare(RECORD_HISTORY_SQL).bind(today), bumpVersion(env.DB));
  await env.DB.batch(statements);
  await setSetting(env.DB, DIVIDENDS_DAY_SETTING, today);
  const paying = facts.filter(([, dividend]) => dividend > 0).length;
  return { saved: facts.length, text: `${facts.length} stocks, ${paying} paying a dividend` };
}

// ---------------------------------------------------------------------------------------------------------------------------------------------------
// A run
// ---------------------------------------------------------------------------------------------------------------------------------------------------

/** Writes down a problem, but only when it is a different one from the last (a run a minute would otherwise fill the log). */
async function noteProblem(db, started, text) {
  if ((await getSetting(db, LAST_PROBLEM_SETTING)) === text) return;
  await setSetting(db, LAST_PROBLEM_SETTING, text);
  await noteRun(db, started, "problem", text);
}

async function doBatch(env, now) {
  const nowSeconds = Math.floor(now.getTime() / MILLISECONDS_PER_SECOND);
  const today = marketToday(now);
  const room = callsPerBatch(env) - 1;       // (one request is kept for renewing the access token)
  const dividendsDue = (await getSetting(env.DB, DIVIDENDS_DAY_SETTING)) !== today;
  const split = dividendsDue ? [] : await stocksThatSplit(env.DB, today, room);
  const jobs = dividendsDue || split.length > 0 ? [] : await priceJobs(env, today, room);
  const end = returnsEnd(today);
  const returnsLeft = dividendsDue || split.length > 0 || jobs.length > 0 ? [] : await returnsStocksBehind(env.DB, end, room - 1);   // (one request is for their market caps)
  if (!dividendsDue && split.length === 0 && jobs.length === 0 && returnsLeft.length === 0) return { what: "nothing", result: "up to date", saved: 0 };

  const signIn = await signInStatus(env, nowSeconds);
  if (signIn.state !== "ok") throw new SignInError(signIn.state === "none" ? "not signed in to Schwab" : "the Schwab sign-in has run out");
  // (The token must last the batch, so that the Lisp programs, which share it, have no reason to renew it in the middle.)
  const token = await accessToken(env, nowSeconds, { lasting: BATCH_TOKEN_SECONDS });

  if (dividendsDue) {
    const { saved, text } = await updateDividends(env, token, today);
    return { what: "dividends", result: text, saved };
  }
  if (split.length > 0) {
    const { saved, tooMany, text } = await updateSplits(env, token, split, today);
    return { what: "prices of stocks that split", result: text, saved, tooMany };
  }
  if (returnsLeft.length > 0) {
    const { saved, tooMany, text } = await updateReturns(env, token, returnsLeft, end);
    return { what: "stock returns", result: text, saved, tooMany };
  }
  const what = [...new Set(jobs.map((job) => job.frequency))].join(" and ") + " prices";
  const { saved, tooMany, text } = await updatePrices(env, token, jobs);
  return { what, result: text, saved, tooMany };
}

/** One batch: asks Schwab for as many of the stocks that are behind as the batch has room for, and saves them. Returns {what, result, saved}, where what is
 *  "dividends", "weekly prices" and so on, "nothing" (up to date, or another batch has the lock: busy is set), or "problem" (the sign-in, say).
 *  A problem is written in the log, once; what went well is for the caller (daily.js) to write. */
export async function runBatch(env, now = new Date()) {
  const nowSeconds = Math.floor(now.getTime() / MILLISECONDS_PER_SECOND);
  if (!(await acquireLock(env.DB, nowSeconds))) return { what: "nothing", result: "another batch is still going", saved: 0, busy: true };
  try {
    return await doBatch(env, now);
  } catch (error) {
    const text = error instanceof SignInError ? `sign in again: ${error.message}` : error.message;
    await noteProblem(env.DB, now.toISOString(), text);
    return { what: "problem", result: text, saved: 0 };
  } finally {
    await releaseLock(env.DB);
  }
}

export async function noteUpdate(db, started, what, result) {
  await noteRun(db, started, what, result);
}

/** Forgets the last problem, so that a problem that comes back is written down again. */
export async function clearProblem(db) {
  await setSetting(db, LAST_PROBLEM_SETTING, "");
}

/** Everything the page shows. */
export async function summary(env, now = new Date()) {
  const nowSeconds = Math.floor(now.getTime() / MILLISECONDS_PER_SECOND);
  const today = marketToday(now);
  const prices = {};
  for (const frequency of FREQUENCIES) {
    const last = lastWholePeriod(frequency, today);
    prices[frequency] = { last, ...(await pricesProgress(env.DB, frequency, last)) };
  }
  return {
    signIn: await signInStatus(env, nowSeconds),
    tokenGiven: Number(await getSetting(env.DB, TOKEN_GIVEN_SETTING)) || null,       // (in seconds since 1970)
    prices,
    returns: { end: returnsEnd(today), ...(await returnsProgress(env.DB, returnsEnd(today))) },
    dividendsDay: await getSetting(env.DB, DIVIDENDS_DAY_SETTING),
    fmp: await fmpProgress(env.DB, today),
    coverage: await coverage(env.DB),
    runs: await recentRuns(env.DB),
  };
}
