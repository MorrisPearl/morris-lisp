// The weekly and monthly prices of each stock, from Schwab: which stocks are behind, asking for them, and the statements that save the answers.
// (splits.js uses the same to read a stock's whole prices again after it has split.)

import { FIRST_WEEK, FREQUENCIES, TABLE_OF, YEARS_OF_MONTHLY_PRICES } from "./config.js";
import { dayOfMilliseconds, endOfPeriod, firstPeriod, lastWholePeriod, milliseconds } from "./dates.js";
import { SignInError, schwabGet } from "./schwab.js";
import { STOCKS_WHERE, inParallel, kindOfError, marketDataSymbol, pause } from "./shared.js";
import { bumpVersion } from "./store.js";

const NO_PRICES_NOTE = "Schwab has no prices for it";
const NO_WHOLE_PERIODS_NOTE = "Schwab has no whole periods for it";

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
export async function pricesProgress(db, frequency, lastPeriod) {
  const asked = TABLE_OF[frequency].asked;
  return db.prepare(
    `SELECT COUNT(*) AS stocks, COALESCE(SUM(a.last_period = ?1), 0) AS asked
       FROM ticker_industry t LEFT JOIN ${asked} a ON a.ticker = t.ticker WHERE ${STOCKS_WHERE}`).bind(lastPeriod).first();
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
 *  a row a stock, not a whole history (D1's free plan allows only 100,000 rows written a day). Prices older than those kept are dropped. */
export function priceStatements(db, job, answer) {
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

/** Asks Schwab for the prices of each job ({ticker, frequency, first, last}). Returns {answered: [[job, answer], ...], failed: the jobs whose request
 *  failed in a way that may pass, stopped: the problem that stopped the asking early ("stop" or "sign-in", with its error), or null}. */
export async function askForAll(env, token, jobs) {
  const answered = [];
  const failed = [];
  let stopped = null;
  await inParallel(jobs, pause(env), async (job) => {
    if (stopped) return;
    const answer = await askForPrices(token, job.frequency, job.ticker, job.first, job.last);
    if (answer.problem === "stop" || answer.problem === "sign-in") stopped = stopped || answer;
    else if (answer.problem === "retry") failed.push(job);
    else answered.push([job, answer]);
  });
  return { answered, failed, stopped };
}

/** What a batch that asked for prices says of itself, once it has saved them: {saved, tooMany, text}. tooMany is set if Schwab said it was asked too fast,
 *  and the batch stopped early. A sign-in that Schwab refused is an error. */
export function batchResult(saved, retryLater, stopped) {
  if (stopped && stopped.problem === "sign-in") throw new SignInError(`Schwab refused the sign-in (${stopped.error.message})`);
  const parts = [`${saved} saved`];
  if (retryLater > 0) parts.push(`${retryLater} to try again`);
  if (stopped) parts.push("Schwab said too many requests, so it stopped early");
  return { saved, tooMany: Boolean(stopped), text: parts.join(", ") };
}

/** Asks Schwab for the stocks (jobs) and saves what it says. Returns {saved, tooMany, text}: how many stocks it saved, and a line on how it went. */
export async function updatePrices(env, token, jobs) {
  const { answered, failed, stopped } = await askForAll(env, token, jobs);
  const statements = answered.flatMap(([job, answer]) => priceStatements(env.DB, job, answer));
  if (statements.length > 0) await env.DB.batch([...statements, bumpVersion(env.DB)]);
  return batchResult(answered.length, failed.length, stopped);
}

/** The first and last periods of the prices that are kept, as of today. */
export function periodsKept(frequency, today) {
  const last = lastWholePeriod(frequency, today);
  return { first: frequency === "weekly" ? FIRST_WEEK : firstPeriod(frequency, last, YEARS_OF_MONTHLY_PRICES), last };
}

/** The stocks to ask for prices in this run: the weekly ones that are behind first, then the monthly ones, up to the room the run has. */
export async function priceJobs(env, today, room) {
  const jobs = [];
  for (const frequency of FREQUENCIES) {
    if (jobs.length >= room) break;
    const { first, last } = periodsKept(frequency, today);
    const behind = await stocksBehind(env.DB, frequency, last, room - jobs.length);
    jobs.push(...behind.map((stock) => ({ ...stock, frequency, first, last })));
  }
  return jobs;
}
