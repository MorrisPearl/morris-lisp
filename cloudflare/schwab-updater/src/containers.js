// The containers that run this repository's Python for the Worker, where the work is Python already or takes more memory than a Worker has. Cloudflare gives
// each container a Durable Object that starts it, talks to it and stops it: these. (Kept apart because "cloudflare:workers" exists only on Cloudflare, not in
// the tests. container-job.js has the rest.)

import { DurableObject } from "cloudflare:workers";

import { CONTAINER_CODE_FOLDER, CONTAINER_CODE_URL, CONTAINER_IDLE_MINUTES, CONTAINER_PORT, MILLISECONDS_PER_SECOND, SECONDS_PER_MINUTE } from "./config.js";

/** What a container runs first: it fetches this repository, installs what the jobs need, and runs the job's program. So the work is done with the code that is
 *  on GitHub that day, and a change to it needs no new image or deployment. */
function startProgram(program) {
  return `
import io, subprocess, sys, tarfile, urllib.request
archive = urllib.request.urlopen("${CONTAINER_CODE_URL}").read()
tarfile.open(fileobj=io.BytesIO(archive)).extractall("/job", filter="data")
folder = "/job/${CONTAINER_CODE_FOLDER}/cloudflare/schwab-updater/container-jobs/"
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--only-binary", ":all:", "-r", folder + "requirements.txt"], check=True)
subprocess.run([sys.executable, folder + "${program}"], check=True)
`;
}

class JobContainer extends DurableObject {
  program = null;       // the file in container-jobs/ that it runs

  /** Starts the container with these environment variables. Returns whether it did: not if it is running already. */
  async start(environment) {
    const container = this.ctx.container;
    if (container.running) return false;
    this.problem = null;
    container.start({ entrypoint: ["python3", "-c", startProgram(this.program)], env: environment, enableInternet: true });
    this.ctx.waitUntil(container.monitor().catch((error) => {
      this.problem = error.message;
    }));
    await container.setInactivityTimeout(CONTAINER_IDLE_MINUTES * SECONDS_PER_MINUTE * MILLISECONDS_PER_SECOND);
    return true;
  }

  ask(path) {
    return this.ctx.container.getTcpPort(CONTAINER_PORT).fetch(`http://container${path}`);
  }

  /** How far it is: what the job says (working, failed or done, and more), or starting (it does not answer yet), or stopped. */
  async state() {
    if (!this.ctx.container.running) return { state: "stopped", error: this.problem };
    let answer;
    try {
      answer = await this.ask("/state");
    } catch {
      return { state: "starting" };
    }
    return answer.json();
  }

  /** One of the job's results, as JSON text. */
  async result(path) {
    const answer = await this.ask(path);
    if (!answer.ok) throw new Error(`the container answered HTTP ${answer.status} when asked for ${path}`);
    return answer.text();
  }

  async stop() {
    if (this.ctx.container.running) await this.ctx.container.destroy();
  }
}

/** Makes the month's company-screen (company-screen.js). */
export class ScreenContainer extends JobContainer {
  program = "company_screen_job.py";
}

/** Reads the day's new purchases by insiders (insider-purchases.js). */
export class InsiderPurchasesContainer extends JobContainer {
  program = "insider_purchases_job.py";
}

/** Looks for the stocks that no longer trade (delisted-stocks.js). */
export class DelistedStocksContainer extends JobContainer {
  program = "delisted_stocks_job.py";
}
