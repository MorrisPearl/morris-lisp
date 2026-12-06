// The updates: what stock-prices-update and stock-dividends-update (industry_returns.lsp) do on the Mac, a few stocks at a time. The database is the same
// shape (weekly_prices, weekly_prices_asked, monthly_prices, monthly_prices_asked, stock_dividends, stock_dividend_history), and a stock is "behind" in the
// same way: it has not been asked for the last whole week (or month) yet.
//
// A batch is a few requests to Schwab, spaced out because Schwab limits how fast it can be asked. A batch asks for as many stocks as fit, saves them, and
// stops; daily.js, which goes on from batch to batch, takes the next ones. When every stock has been asked, a batch does nothing.

import {
  CONCURRENT_CALLS, DEFAULT_CALLS_PER_BATCH, DIVIDEND_BATCH, FREQUENCIES, MILLISECONDS_PER_SECOND, SECONDS_BETWEEN_CALLS, TABLE_OF, YEARS_OF_PRICES,
} from "./config.js";
import { dayOfMilliseconds, endOfPeriod, firstPeriod, lastWholePeriod, marketToday, milliseconds } from "./dates.js";
import { SchwabHttpError, SignInError, accessToken, schwabGet, signInStatus } from "./schwab.js";
import { acquireLock, getSetting, noteRun, recentRuns, releaseLock, setSetting } from "./store.js";

const DIVIDENDS_DAY_SETTING = "dividends_day";
const LAST_PROBLEM_SETTING = "last_problem";
const NO_PRICES_NOTE = "Schwab has no prices for it";
const NO_WHOLE_PERIODS_NOTE = "Schwab has no whole periods for it";
const HTTP_TOO_MANY_REQUESTS = 429;
const HTTP_UNAUTHORIZED = 401;
const HTTP_SERVER_ERROR = 500;
const DIVIDEND_ROWS_PER_STATEMENT = 500;   // (a statement may be only 100 KB long)

// The stocks Schwab is asked about: those in ticker_industry, but for the Canadian ones.
const STOCKS_WHERE = "t.ticker NOT LIKE '%.TO'";

/** A stock with classes of shares is BRK.B in our tables, but BRK/B in Schwab's market data. */
export function marketDataSymbol(symbol) {
  return /^[A-Z]+\.[A-Z]+$/.test(symbol) ? symbol.replace(".", "/") : symbol;
}

function callsPerBatch(env) {
  return Number(env.SCHWAB_CALLS_PER_BATCH) || DEFAULT_CALLS_PER_BATCH;
}

/** How long to leave between one request to Schwab and the next (in milliseconds). "0" in SCHWAB_SECONDS_BETWEEN_CALLS means no wait (for the tests). */
function pause(env) {
  const seconds = env.SCHWAB_SECONDS_BETWEEN_CALLS === undefined ? SECONDS_BETWEEN_CALLS : Number(env.SCHWAB_SECONDS_BETWEEN_CALLS);
  return seconds * MILLISECONDS_PER_SECOND;
}

/** Calls work on each of the items, a few at a time, starting them no faster than one every `spacing` milliseconds. The results are in the items' order. */
async function inParallel(items, spacing, work) {
  const results = new Array(items.length);
  let next = 0;
  let nextStart = 0;
  async function worker() {
    while (next < items.length) {
      const index = next++;
      const wait = nextStart - Date.now();
      nextStart = Math.max(nextStart, Date.now()) + spacing;
      if (wait > 0) await new Promise((resolve) => setTimeout(resolve, wait));
      results[index] = await work(items[index]);
    }
  }
  await Promise.all(Array.from({ length: Math.min(CONCURRENT_CALLS, items.length) }, worker));
  return results;
}

// ---------------------------------------------------------------------------------------------------------------------------------------------------
// Prices
// ---------------------------------------------------------------------------------------------------------------------------------------------------

/** The stocks not yet asked for the last period: {ticker, previous, previousPeriods}, where previous is the last period they were asked for (null if never). */
async function stocksBehind(db, frequency, lastPeriod, limit) {
  const asked = TABLE_OF[frequency].asked;
  const answer = await db.prepare(
    `SELECT t.ticker AS ticker, a.last_period AS previous, a.periods AS previousPeriods
       FROM ticker_industry t LEFT JOIN ${asked} a ON a.ticker = t.ticker
      WHERE ${STOCKS_WHERE} AND (a.last_period IS NULL OR a.last_period != ?1)
      ORDER BY t.ticker LIMIT ?2`).bind(lastPeriod, limit).all();
  return answer.results;
}

/** How many stocks there are, and how many have been asked for the last period. */
async function progress(db, frequency, lastPeriod) {
  const asked = TABLE_OF[frequency].asked;
  return db.prepare(
    `SELECT COUNT(*) AS stocks, COALESCE(SUM(a.last_period = ?1), 0) AS asked
       FROM ticker_industry t LEFT JOIN ${asked} a ON a.ticker = t.ticker WHERE ${STOCKS_WHERE}`).bind(lastPeriod).first();
}

/** What to do about an error from Schwab for one stock: "stop" the run (try again later, or sign in), "retry" the stock in a later run, or note it. */
function kindOfError(error) {
  if (error instanceof SchwabHttpError) {
    if (error.status === HTTP_UNAUTHORIZED) return "sign-in";
    if (error.status === HTTP_TOO_MANY_REQUESTS) return "stop";
    if (error.status >= HTTP_SERVER_ERROR) return "retry";
    return "note";
  }
  return "retry";      // (the network dropped the request)
}

/** One stock's whole periods of closes, as {rows: [[period, close], ...]} or {note} or {problem: "stop" | "retry" | "sign-in"}. */
async function askForPrices(token, frequency, ticker, first, last) {
  try {
    const answer = await schwabGet(token, "/marketdata/v1/pricehistory", {
      symbol: marketDataSymbol(ticker), periodType: "year", frequencyType: frequency, frequency: 1,
      startDate: milliseconds(first), endDate: milliseconds(endOfPeriod(frequency, last)),
    });
    const candles = (answer && answer.candles) || [];
    if (candles.length === 0) return { note: NO_PRICES_NOTE };
    const rows = candles.map((candle) => [dayOfMilliseconds(candle.datetime), candle.close])
      .filter(([period, close]) => period <= last && typeof close === "number");
    return rows.length === 0 ? { note: NO_WHOLE_PERIODS_NOTE } : { rows };
  } catch (error) {
    const kind = kindOfError(error);
    return kind === "note" ? { note: error.message } : { problem: kind, error };
  }
}

/** The statements that save what Schwab said about one stock. A stock that has prices already gets only the periods it lacks, so that a week's run writes
 *  a row a stock, not a whole history (D1's free plan allows only 100,000 rows written a day). Prices older than the years kept are dropped. */
function priceStatements(db, job, answer) {
  const { prices, asked } = TABLE_OF[job.frequency];
  const hadPrices = job.previous !== null && job.previousPeriods > 0;
  const rows = answer.rows || [];
  const newRows = hadPrices ? rows.filter(([period]) => period > job.previous) : rows;
  const statements = [
    hadPrices
      ? db.prepare(`DELETE FROM ${prices} WHERE ticker = ?1 AND period < ?2`).bind(job.ticker, job.first)
      : db.prepare(`DELETE FROM ${prices} WHERE ticker = ?1`).bind(job.ticker),
  ];
  if (newRows.length > 0) {
    statements.push(db.prepare(
      `INSERT OR REPLACE INTO ${prices} (ticker, period, close)
         SELECT ?1, json_extract(value, '$[0]'), json_extract(value, '$[1]') FROM json_each(?2)`).bind(job.ticker, JSON.stringify(newRows)));
  }
  statements.push(db.prepare(`INSERT OR REPLACE INTO ${asked} (ticker, last_period, periods, note) VALUES (?1, ?2, ?3, ?4)`)
    .bind(job.ticker, job.last, rows.length, answer.note || ""));
  return statements;
}

/** Asks Schwab for the stocks (jobs) and saves what it says. Returns {saved, text}: how many stocks it saved, and a line on how it went.
 *  tooMany is set if Schwab said it was asked too fast, and the batch stopped early. */
async function updatePrices(env, token, jobs) {
  let stopped = null;      // the problem that stopped the batch, if one did
  let retryLater = 0;
  const statements = [];
  let saved = 0;
  await inParallel(jobs, pause(env), async (job) => {
    if (stopped) return;
    const answer = await askForPrices(token, job.frequency, job.ticker, job.first, job.last);
    if (answer.problem === "stop" || answer.problem === "sign-in") {
      stopped = stopped || answer;
    } else if (answer.problem === "retry") {
      retryLater++;
    } else {
      statements.push(...priceStatements(env.DB, job, answer));
      saved++;
    }
  });
  if (statements.length > 0) await env.DB.batch(statements);
  if (stopped && stopped.problem === "sign-in") throw new SignInError(`Schwab refused the sign-in (${stopped.error.message})`);
  const parts = [`${saved} saved`];
  if (retryLater > 0) parts.push(`${retryLater} to try again`);
  if (stopped) parts.push("Schwab said too many requests, so it stopped early");
  return { saved, tooMany: Boolean(stopped), text: parts.join(", ") };
}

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
  statements.push(env.DB.prepare(RECORD_HISTORY_SQL).bind(today));
  await env.DB.batch(statements);
  await setSetting(env.DB, DIVIDENDS_DAY_SETTING, today);
  const paying = facts.filter(([, dividend]) => dividend > 0).length;
  return { saved: facts.length, text: `${facts.length} stocks, ${paying} paying a dividend` };
}

// ---------------------------------------------------------------------------------------------------------------------------------------------------
// A run
// ---------------------------------------------------------------------------------------------------------------------------------------------------

/** The stocks to ask for prices in this run: the weekly ones that are behind first, then the monthly ones, up to the room the run has. */
async function priceJobs(env, today, room) {
  const jobs = [];
  for (const frequency of FREQUENCIES) {
    if (jobs.length >= room) break;
    const last = lastWholePeriod(frequency, today);
    const first = firstPeriod(frequency, last, YEARS_OF_PRICES[frequency]);
    const behind = await stocksBehind(env.DB, frequency, last, room - jobs.length);
    jobs.push(...behind.map((stock) => ({ ...stock, frequency, first, last })));
  }
  return jobs;
}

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
  const jobs = dividendsDue ? [] : await priceJobs(env, today, room);
  if (!dividendsDue && jobs.length === 0) return { what: "nothing", result: "up to date", saved: 0 };

  const signIn = await signInStatus(env, nowSeconds);
  if (signIn.state !== "ok") throw new SignInError(signIn.state === "none" ? "not signed in to Schwab" : "the Schwab sign-in has run out");
  const token = await accessToken(env, nowSeconds);

  if (dividendsDue) {
    const { saved, text } = await updateDividends(env, token, today);
    return { what: "dividends", result: text, saved };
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
    prices[frequency] = { last, ...(await progress(env.DB, frequency, last)) };
  }
  return {
    signIn: await signInStatus(env, nowSeconds),
    prices,
    dividendsDay: await getSetting(env.DB, DIVIDENDS_DAY_SETTING),
    runs: await recentRuns(env.DB),
  };
}
