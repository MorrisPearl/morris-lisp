// The container that makes the month's company-screen (company-screen.js asks for it). Cloudflare gives each container a Durable Object that starts it, talks to
// it and stops it: this one. (Kept apart because "cloudflare:workers" exists only on Cloudflare, not in the tests.)

import { DurableObject } from "cloudflare:workers";

import { MILLISECONDS_PER_SECOND, SCREEN_CODE_FOLDER, SCREEN_CODE_URL, SCREEN_MINUTES, SCREEN_PORT, SECONDS_PER_MINUTE } from "./config.js";

// What the container runs first: it fetches this repository, installs what the screen needs, and runs the program that makes it. So the screen is made
// with the code that is on GitHub that day, and a change to company-screen needs no new image or deployment.
const START_PROGRAM = `
import io, subprocess, sys, tarfile, urllib.request
archive = urllib.request.urlopen("${SCREEN_CODE_URL}").read()
tarfile.open(fileobj=io.BytesIO(archive)).extractall("/job", filter="data")
folder = "/job/${SCREEN_CODE_FOLDER}/cloudflare/schwab-updater/screen-container/"
subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--only-binary", ":all:", "-r", folder + "requirements.txt"], check=True)
subprocess.run([sys.executable, folder + "company_screen_job.py"], check=True)
`;

export class ScreenContainer extends DurableObject {
  /** Starts the container with these environment variables. Returns whether it did: not if it is running already. */
  async start(environment) {
    const container = this.ctx.container;
    if (container.running) return false;
    this.problem = null;
    container.start({ entrypoint: ["python3", "-c", START_PROGRAM], env: environment, enableInternet: true });
    this.ctx.waitUntil(container.monitor().catch((error) => {
      this.problem = error.message;
    }));
    await container.setInactivityTimeout(SCREEN_MINUTES * SECONDS_PER_MINUTE * MILLISECONDS_PER_SECOND);
    return true;
  }

  ask(path) {
    return this.ctx.container.getTcpPort(SCREEN_PORT).fetch(`http://container${path}`);
  }

  /** How far it is: what company_screen_job.py says (working, failed or done), or starting (it does not answer yet), or stopped. */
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

  /** The finished screen, as JSON text. */
  async screen() {
    const answer = await this.ask("/screen");
    if (!answer.ok) throw new Error(`the container answered HTTP ${answer.status} when asked for the screen`);
    return answer.text();
  }

  async stop() {
    if (this.ctx.container.running) await this.ctx.container.destroy();
  }
}
