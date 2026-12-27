// Federal spending in each county, from USAspending.gov: the awards (contracts, grants, loans, payments) of each federal fiscal year, by the county
// where the work is done. No key is needed. It is federal money only.
//
// USAspending divides each county's dollars by one recent population, whatever the year.

import { fetchOk, makeDataset, setValue, NATIONAL } from "./dataset.js";

const API = "https://api.usaspending.gov/api/v2/search/spending_by_geography/";
const FIRST_YEAR = 2008;                // the first fiscal year the API has
const FISCAL_YEAR_START = 9;            // October, counting months from 0: fiscal 2026 ran from October 2025 through September 2026
const MONTHS_TO_REPORT = 6;             // awards go on being reported for some months after a year ends (defense contracts for three)
const YEARS_AT_ONCE = 3;                // the server drops connections when asked for many years at once
const TRIES = 3;                        // of each year, since a connection is sometimes lost
const WAIT_MILLISECONDS = 2000;         // before trying again
const CODE_LENGTH = 5;
const CLIENT = "county-map";            // the API refuses a request that does not name its client, and a Worker's does not by itself

// The kinds of award, by the API's codes
export const SPENDING = {
  contracts: { codes: ["A", "B", "C", "D"], label: "federal contracts per resident" },
  grants: { codes: ["02", "03", "04", "05"], label: "federal grants per resident" },
  all: { codes: null, label: "all federal awards per resident" },
};

// The last fiscal year that has ended by the date
export function lastFiscalYear(date) {
  return date.getUTCMonth() >= FISCAL_YEAR_START ? date.getUTCFullYear() : date.getUTCFullYear() - 1;
}

// The answer for one year's request, trying again if it fails
async function counties(fetcher, request) {
  for (let attempt = 1; ; attempt++) {
    try {
      return (await (await fetchOk(fetcher, API, request)).json()).results;
    } catch (error) {
      if (attempt === TRIES) throw error;
      await new Promise((resolve) => setTimeout(resolve, WAIT_MILLISECONDS));
    }
  }
}

export async function spendingDataset(fetcher, today, kind) {
  const { codes, label } = SPENDING[kind];
  const lastYear = lastFiscalYear(today);
  const byYear = new Map();
  const addYear = async (year) => {
    const filters = { time_period: [{ start_date: `${year - 1}-10-01`, end_date: `${year}-09-30` }] };
    if (codes) filters.award_type_codes = codes;
    const results = await counties(fetcher, {
      method: "POST", headers: { "content-type": "application/json", "user-agent": CLIENT },
      body: JSON.stringify({ scope: "place_of_performance", geo_layer: "county", filters }),
    });
    let dollars = 0;
    let residents = 0;
    for (const county of results) {
      if (county.shape_code?.length !== CODE_LENGTH || !county.population) continue;
      setValue(byYear, year, county.shape_code, Math.round((county.aggregated_amount / county.population) * 100) / 100);
      dollars += county.aggregated_amount;
      residents += county.population;
    }
    if (residents) setValue(byYear, year, NATIONAL, Math.round((dollars / residents) * 100) / 100);
  };
  for (let first = FIRST_YEAR; first <= lastYear; first += YEARS_AT_ONCE) {
    const count = Math.min(YEARS_AT_ONCE, lastYear - first + 1);
    await Promise.all(Array.from({ length: count }, (_, i) => addYear(first + i)));
  }
  const monthsSince = (today.getUTCFullYear() - lastYear) * 12 + today.getUTCMonth() - FISCAL_YEAR_START;
  const notes = monthsSince < MONTHS_TO_REPORT ? { [lastYear]: "fiscal year; not all reported yet" } : {};
  const dataset = makeDataset(byYear, { label, format: "dollars", source: "USAspending", nationalName: "United States, in counties", notes });
  // A few counties are below zero (money taken back), and a few are hundreds of times the rest: one color scheme, on a log scale.
  return { ...dataset, oneColorScheme: true, log: true };
}
