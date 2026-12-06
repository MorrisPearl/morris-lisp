// A day's update: batches, one after another, until every stock is up to date, Schwab has to be waited for, or the sign-in is needed.
//
// It is written for a Cloudflare Workflow (workflow.js), whose steps are remembered, so that an update that is stopped partway (Cloudflare moving the Worker, say)
// goes on from the last step done, and whose steps may take as long as they like. `step` is the Workflow's: step.do(name, work) runs work once and keeps
// its answer, and step.sleep(name, duration) waits. The tests give it a stand-in.

import { BUSY_TRIES, MAX_BATCHES_PER_DAY, STUCK_BATCHES, WAIT_WHEN_BUSY, WAIT_WHEN_TOO_MANY } from "./config.js";
import { noteUpdate, runBatch } from "./updates.js";

/** Runs batches until there is nothing left to do. Returns {batches, saved: {"weekly prices": 4685, ...}, ended: why it stopped}. */
export async function runDay(env, step) {
  const started = await step.do("start", async () => new Date().toISOString());
  const saved = {};
  let batches = 0;
  let busyTries = 0;
  let stuck = 0;
  let ended = "up to date";
  let problemWritten = false;      // (a problem is written in the log by the batch that met it)

  while (batches < MAX_BATCHES_PER_DAY) {
    batches++;
    const batch = await step.do(`batch ${batches}`, async () => runBatch(env, new Date()));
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
      problemWritten = true;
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

  const parts = Object.entries(saved).map(([what, count]) => `${what}: ${count.toLocaleString("en-US")}`);
  if (parts.length > 0 || (ended !== "up to date" && !problemWritten)) {
    await step.do("write it down", async () => {
      await noteUpdate(env.DB, started, "daily update", `${parts.join("; ") || "nothing saved"} (${ended})`);
    });
  }
  return { batches, saved, ended };
}
