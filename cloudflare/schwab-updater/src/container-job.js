// Running a job in a container (containers.js), from a Workflow: start it, ask how far it is until it has finished, one way or another, and stop it.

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
