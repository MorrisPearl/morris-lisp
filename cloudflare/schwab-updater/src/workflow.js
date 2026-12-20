// The Cloudflare Workflow that a day's update runs as. (Kept apart because "cloudflare:workers" exists only on Cloudflare, not in the tests.)

import { WorkflowEntrypoint } from "cloudflare:workers";

import { runDay } from "./daily.js";
import { loadHousePrices } from "./house-prices.js";
import { loadLocalEconomy } from "./local-economy.js";

export class UpdateWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    return runDay(this.env, step);
  }
}

export class HousePricesWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    return loadHousePrices(this.env, step);
  }
}

export class LocalEconomyWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    return loadLocalEconomy(this.env, step);
  }
}
