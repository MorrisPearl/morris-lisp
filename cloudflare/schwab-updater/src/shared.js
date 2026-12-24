// What the jobs that ask Schwab about stocks have in common (updates.js: prices and dividends; returns.js: each stock's return over a year).

import { CONCURRENT_CALLS, DEFAULT_CALLS_PER_BATCH, MILLISECONDS_PER_SECOND, SECONDS_BETWEEN_CALLS } from "./config.js";
import { SchwabHttpError } from "./schwab.js";

const HTTP_TOO_MANY_REQUESTS = 429;
const HTTP_UNAUTHORIZED = 401;
const HTTP_SERVER_ERROR = 500;

// The stocks Schwab is asked about: those in ticker_industry, but for the Canadian ones, and those that no longer trade (delisted-stocks.js), whose prices
// are FMP's.
export const STOCKS_WHERE = "t.ticker NOT LIKE '%.TO' AND t.ticker NOT IN (SELECT ticker FROM delisted_stocks)";

/** A stock with classes of shares is BRK.B in our tables, but BRK/B in Schwab's market data. */
export function marketDataSymbol(symbol) {
  return /^[A-Z]+\.[A-Z]+$/.test(symbol) ? symbol.replace(".", "/") : symbol;
}

export function callsPerBatch(env) {
  return Number(env.SCHWAB_CALLS_PER_BATCH) || DEFAULT_CALLS_PER_BATCH;
}

/** How long to leave between one request to Schwab and the next (in milliseconds). "0" in SCHWAB_SECONDS_BETWEEN_CALLS means no wait (for the tests). */
export function pause(env) {
  const seconds = env.SCHWAB_SECONDS_BETWEEN_CALLS === undefined ? SECONDS_BETWEEN_CALLS : Number(env.SCHWAB_SECONDS_BETWEEN_CALLS);
  return seconds * MILLISECONDS_PER_SECOND;
}

/** Calls work on each of the items, a few at a time, starting them no faster than one every `spacing` milliseconds. The results are in the items' order. */
export async function inParallel(items, spacing, work) {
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

/** What to do about an error from Schwab for one stock: "stop" the run (try again later, or sign in), "retry" the stock in a later run, or note it. */
export function kindOfError(error) {
  if (error instanceof SchwabHttpError) {
    if (error.status === HTTP_UNAUTHORIZED) return "sign-in";
    if (error.status === HTTP_TOO_MANY_REQUESTS) return "stop";
    if (error.status >= HTTP_SERVER_ERROR) return "retry";
    return "note";
  }
  return "retry";      // (the network dropped the request)
}
