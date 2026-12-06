// The Cloudflare Workflow that a day's update runs as. (Kept apart because "cloudflare:workers" exists only on Cloudflare, not in the tests.)

import { WorkflowEntrypoint } from "cloudflare:workers";

import { runDay } from "./daily.js";

export class UpdateWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    return runDay(this.env, step);
  }
}
