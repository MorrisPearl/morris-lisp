// The market sources that need no Schwab sign-in, each brought up to date from its own last day (as financial-data-update does on the Mac): a source that
// fails does not stop the others. A source that needs a key says which secrets, and is skipped, with a note, until they are set.

import { updateCurrentCoupons } from "./sources/coupons.js";
import { updateMortgageRates } from "./sources/fred.js";
import { updateTba } from "./sources/finra.js";
import { updateSofr } from "./sources/nyfed.js";
import { updateTreasury } from "./sources/treasury.js";

// The coupons are worked out from the TBA prices, so they come after them.
export const MARKET_SOURCES = [
  { name: "TBA prices (FINRA)", needs: ["FINRA_CLIENT_ID", "FINRA_CLIENT_SECRET"], update: updateTba },
  { name: "Treasury par yields", needs: [], update: updateTreasury },
  { name: "SOFR (New York Fed)", needs: [], update: updateSofr },
  { name: "Freddie Mac mortgage rates (FRED)", needs: ["FRED_API_KEY"], update: updateMortgageRates },
  { name: "Current coupons", needs: [], update: updateCurrentCoupons },
];

/** Brings one source up to date. Returns a line on how it went: "skipped" if a secret it needs is not set. An error is the source's. */
export async function updateSource(env, source, today) {
  const missing = source.needs.filter((secret) => !env[secret]);
  if (missing.length > 0) return `skipped: set ${missing.join(" and ")} (wrangler secret put)`;
  return source.update(env, today);
}
