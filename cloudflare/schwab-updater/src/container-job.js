// Running a job in a container (containers.js), from a Workflow: start it, ask how far it is until it has finished, one way or another, and stop it.

import { noteRun } from "./store.js";

const READING_SECRETS = ["SEC_USER_AGENT", "FMP_API_KEY", "WORKER_URL", "DATABASE_KEY"];

/** Asks the container how far it is, `looks` times at most, `wait` apart. Each time, `collect` is given its state, takes the results that are ready, and
 *  returns null, or what is wrong with them. Returns null if the job is done, or what went wrong. */
async function waitForJob(step, container, { looks, wait, collect }, attempt) {
  for (let look = 1; look <= looks; look++) {
    await step.sleep(`wait ${attempt}.${look}`, wait);
    const said = await step.do(`look ${attempt}.${look}`, async () => container.state());
    const problem = await collect(said, attempt);
    if (problem) return problem;
    if (said.state === "done") return null;
    if (said.state === "failed") return said.error;
    if (said.state === "stopped") return `the container stopped before it had finished${said.error ? ` (${said.error})` : ""}: its log on Cloudflare says more`;
  }
  return "the container took too long";
}

/** Runs the job, and if it does not finish, once more, up to `tries` times. `start` starts the container, and returns null or why it could not (then it is not
 *  tried again); the rest is waitForJob's. Returns null if the job is done, or what went wrong. */
export async function runJob(step, container, { tries, start, ...waiting }) {
  let problem;
  for (let attempt = 1; attempt <= tries; attempt++) {
    const refused = await step.do(`start ${attempt}`, start);
    if (refused) return refused;
    try {
      problem = await waitForJob(step, container, waiting, attempt);
      if (problem === null) return null;
    } finally {
      await step.do(`stop ${attempt}`, async () => container.stop());
    }
  }
  return problem;
}

/** Runs a job whose results come in parts: the state says how many there are so far, and they are at /parts/0, /parts/1 and so on. Each is saved as it comes:
 *  `save` is given the part, and returns what to remember of it. Returns {problem, saved}: null or what went wrong, and what `save` returned for each part.
 *  A second container has only what the database still hasn't, from its own part 0 on. */
async function runJobInParts(step, container, { save, ...job }) {
  const saved = [];
  let next = { attempt: 1, part: 0 };        // the part to save next, of which container
  const collect = async ({ parts = 0 }, attempt) => {
    if (attempt !== next.attempt) next = { attempt, part: 0 };
    for (; next.part < parts; next.part++) {
      const path = `/parts/${next.part}`;
      saved.push(await step.do(`save ${attempt}${path}`, async () => save(JSON.parse(await container.result(path)))));
    }
    return null;
  };
  const problem = await runJob(step, container, { ...job, collect });
  return { problem, saved };
}

/** Runs a job in parts that reads the SEC, Financial Modeling Prep, and this Worker's API, which is what its container is given the means to do, and nothing that
 *  writes. Returns a line on how it went, in which `describe` says what was saved, from what `save` returned for each part. */
export async function runReadingJob(env, step, container, { describe, ...job }) {
  const missing = READING_SECRETS.filter((name) => !env[name]);
  if (missing.length > 0) return `skipped, not set: ${missing.join(", ")}`;
  const { problem, saved } = await runJobInParts(step, container, {
    ...job,
    start: async () => {
      const started = await container.start({
        SEC_USER_AGENT: env.SEC_USER_AGENT, FMP_API_KEY: env.FMP_API_KEY, DATABASE_URL: env.WORKER_URL, DATABASE_KEY: env.DATABASE_KEY,
      });
      return started ? null : "another update is running";
    },
  });
  const done = saved.length > 0 ? describe(saved) : "nothing new";
  if (problem === null) return done;
  return `FAILED: ${problem}${saved.length > 0 ? ` (but ${done})` : ""}`;
}

/** Does the work of a Workflow, and writes a line on it in the log of updates, as `what`: the line the work returns, or how it failed. Returns the line. */
export async function runAndLog(env, step, what, work, clock) {
  const started = await step.do("begin", async () => clock().toISOString());
  let line;
  try {
    line = await work();
  } catch (error) {
    line = `FAILED: ${error.message}`;
  }
  await step.do("write it down", async () => noteRun(env.DB, started, what, line));
  return line;
}

/** "3 forms", "1 quarter" */
export function counted(number, name) {
  return `${number.toLocaleString("en-US")} ${name}${number === 1 ? "" : "s"}`;
}
