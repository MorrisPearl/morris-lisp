// The Consumer Price Index (all urban consumers, all items, not seasonally adjusted: series CUUR0000SA0), for showing dollar amounts in dollars
// of one year's buying power. It comes from the Bureau of Labor Statistics' API, with a key (set-secrets.sh): without one, the few
// requests a day allowed are shared by everyone on Cloudflare.

import { fetchOk } from "./dataset.js";

const API = "https://api.bls.gov/publicAPI/v2/timeseries/data/";
const SERIES = "CUUR0000SA0";
const FIRST_YEAR = 1990;                // before the first year of any dollar statistic on the map
const YEARS_A_REQUEST = 20;             // the most the API gives at once

// The API's figures ([{ year: "2025", period: "M01", value: "317.671" }, ...]) -> { years: { 2025: the average of its months, ... },
// baseYear, baseMonths }, where baseYear is the latest year and baseMonths how many months of it there are so far. A month with no figure ("-")
// is left out.
export function yearlyPrices(figures) {
  const months = new Map();
  for (const { year, value } of figures) {
    const number = Number(value);
    if (!(number > 0)) continue;
    if (!months.has(Number(year))) months.set(Number(year), []);
    months.get(Number(year)).push(number);
  }
  if (!months.size) throw new Error("the price index has no figures");
  const years = {};
  for (const [year, values] of months) years[year] = values.reduce((a, b) => a + b) / values.length;
  const baseYear = Math.max(...months.keys());
  return { years, baseYear, baseMonths: months.get(baseYear).length };
}

export async function prices(fetcher, key, thisYear) {
  const figures = [];
  for (let first = FIRST_YEAR; first <= thisYear; first += YEARS_A_REQUEST) {
    const last = Math.min(first + YEARS_A_REQUEST - 1, thisYear);
    const response = await fetchOk(fetcher, API, {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ seriesid: [SERIES], startyear: String(first), endyear: String(last), registrationkey: key }),
    });
    const answer = await response.json();
    // A refusal (a wrong key, too many requests in a day) comes with a 200 and a message
    if (answer.status !== "REQUEST_SUCCEEDED") throw new Error(`the Bureau of Labor Statistics refused: ${answer.message?.join(" ")}`);
    figures.push(...answer.Results.series[0].data);
  }
  return yearlyPrices(figures);
}
