// A day's update: first the market sources that need no sign-in (FINRA, the Treasury, the New York Fed, FRED) and the list of stocks that have split
// (splits.js), then the stocks from Schwab, in batches, one after another, until every stock is up to date, Schwab has to be waited for, or the sign-in is needed; then what Financial Modeling Prep says of a
// share of the stocks (a 28th each day: fmp.js), which needs no Schwab sign-in either.
//
// It is written for a Cloudflare Workflow (workflow.js), whose steps are remembered, so that an update that is stopped partway (Cloudflare moving the Worker, say)
// goes on from the last step done, and whose steps may take as long as they like. `step` is the Workflow's: step.do(name, work) runs work once and keeps
// its answer, and step.sleep(name, duration) waits. The tests give it a stand-in.

import { runFmp } from "./fmp.js";
import { BUSY_TRIES, MAX_BATCHES_PER_DAY, STUCK_BATCHES, WAIT_WHEN_BUSY, WAIT_WHEN_TOO_MANY } from "./config.js";
import { marketToday } from "./dates.js";
import { MARKET_SOURCES, updateSource } from "./market.js";
import { findSplits } from "./splits.js";
import { clearProblem, noteUpdate, runBatch } from "./updates.js";

/** Brings each market source up to date, a step each, so that one that fails (after the Workflow has tried it again a few times) does not stop the others.
 *  Returns a line on each. */
async function runMarket(env, step, today) {
  const lines = [];
  for (const source of MARKET_SOURCES) {
    try {
      lines.push(`${source.name}: ${await step.do(`market: ${source.name}`, async () => updateSource(env, source, today))}`);
    } catch (error) {
      lines.push(`${source.name} FAILED: ${error.message}`);
    }
  }
  return lines;
}

/** Asks FMP which stocks have split lately (the stock batches read their prices again). Returns a line on it. If it fails, the rest goes on. */
async function runSplits(env, step, today) {
  try {
    return await step.do("splits", async () => findSplits(env, today));
  } catch (error) {
    return `FAILED: ${error.message}`;
  }
}

/** Runs the market sources, asks FMP for the splits, then stock batches until there is nothing left to do, then FMP. `clock` gives the time (the tests
 *  set it). Returns {batches, market: [a line for each source], splits: a line on the splits, saved: {"weekly prices": 4685, ...}, ended: why the stocks
 *  stopped, fmp: a line on FMP}. */
export async function runDay(env, step, clock = () => new Date()) {
  const started = await step.do("start", async () => clock().toISOString());
  const today = marketToday(new Date(started));
  const market = await runMarket(env, step, today);
  const splits = await runSplits(env, step, today);
  const saved = {};
  let batches = 0;
  let busyTries = 0;
  let stuck = 0;
  let ended = "up to date";

  while (batches < MAX_BATCHES_PER_DAY) {
    batches++;
    const batch = await step.do(`batch ${batches}`, async () => runBatch(env, clock()));
    if (batch.busy) {
      if (++busyTries > BUSY_TRIES) {
        ended = "another update would not let go";
        break;
      }
      await step.sleep(`busy ${busyTries}`, WAIT_WHEN_BUSY);
      continue;
    }
    if (batch.what === "nothing") break;
    if (batch.what === "problem") {
      ended = batch.result;
      break;
    }
    saved[batch.what] = (saved[batch.what] || 0) + batch.saved;
    stuck = batch.saved === 0 ? stuck + 1 : 0;
    if (stuck >= STUCK_BATCHES) {
      ended = `Schwab gave nothing for ${STUCK_BATCHES} batches in a row: ${batch.result}`;
      break;
    }
    if (batch.tooMany) await step.sleep(`slow down after batch ${batches}`, WAIT_WHEN_TOO_MANY);
  }
  if (batches >= MAX_BATCHES_PER_DAY) ended = "too many batches for one day";

  let fmp;
  try {
    fmp = await runFmp(env, step, clock);
  } catch (error) {
    fmp = `FAILED: ${error.message}`;
  }

  const stocks = Object.entries(saved).map(([what, count]) => `${what}: ${count.toLocaleString("en-US")}`);
  const line = [...market, `splits: ${splits}`, ...stocks, `stocks: ${ended}`, `FMP: ${fmp}`].join("; ");
  await step.do("write it down", async () => {
    await noteUpdate(env.DB, started, "daily update", line);
    if (ended === "up to date") await clearProblem(env.DB);
  });
  return { batches, market, splits, saved, ended, fmp };
}
