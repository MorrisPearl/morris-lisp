// The Cloudflare Workflows: a day's updates, and the loads of each month. (Kept apart because "cloudflare:workers" exists only on Cloudflare, not in the tests.)

import { WorkflowEntrypoint } from "cloudflare:workers";

import { saveMonthsScreen, startScreenIfNeeded } from "./company-screen.js";
import { runDay } from "./daily.js";
import { copyDatabases } from "./database-copies.js";
import { updateDelistedStocks } from "./delisted-stocks.js";
import { loadHousePrices } from "./house-prices.js";
import { updateInsiderPurchases } from "./insider-purchases.js";
import { loadLocalEconomy } from "./local-economy.js";

export class UpdateWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    const result = await runDay(this.env, step);
    result.screen = await step.do("the month's company-screen", async () => startScreenIfNeeded(this.env, new Date()));      // (it wants the day's prices)
    return result;
  }
}

export class CompanyScreenWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    return saveMonthsScreen(this.env, step, { again: event.payload?.again === true });
  }
}

export class InsiderPurchasesWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    return updateInsiderPurchases(this.env, step);
  }
}

export class DelistedStocksWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    return updateDelistedStocks(this.env, step);
  }
}

export class DatabaseCopiesWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    return copyDatabases(this.env, step);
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
