// The monthly load of Zillow's house prices (src/house-prices.js), with small files in the shape of Zillow's.

import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";

import { csvFields, loadHousePrices, metroOfLongName, ZILLOW_FILES } from "../src/house-prices.js";
import { MONTHLY_CRON } from "../src/config.js";
import { makeWorker } from "../src/index.js";
import { fakeD1 } from "./fakes.js";

const DATES = "2025-11-30,2026-10-31,2026-11-30";
const FILES = {
  metro: `RegionID,SizeRank,RegionName,RegionType,StateName,${DATES}
102001,0,United States,country,,300,310,312
394913,1,"New York, NY",msa,NY,500,520,525.4
`,
  state: `RegionID,SizeRank,RegionName,RegionType,StateName,${DATES}
40,11,New Jersey,state,,400,410,412
`,
  county: `RegionID,SizeRank,RegionName,RegionType,StateName,State,Metro,StateCodeFIPS,MunicipalCodeFIPS,${DATES}
1,1,Bergen County,county,NJ,NJ,"New York-Newark-Jersey City, NY-NJ-PA",34,3,600,,630
2,2,Nowhere County,county,NJ,NJ,,34,999,100,101,102
`,
  forecast: `RegionID,SizeRank,RegionName,RegionType,StateName,BaseDate,2026-12-31,2027-11-30
102001,0,United States,country,,2026-11-30,-0.1,0.5
394913,1,"New York, NY",msa,NY,2026-11-30,0.0,2.0
`,
};

function setup() {
  const env = { DB: fakeD1(), HOUSING_DB: fakeD1() };
  env.HOUSING_DB.sqlite.exec(readFileSync(new URL("../house-schema.sql", import.meta.url), "utf8"));
  const step = { do: async (name, work) => work() };
  const fetcher = async (url) => new Response(FILES[Object.keys(ZILLOW_FILES).find((name) => url.endsWith(ZILLOW_FILES[name]))]);
  return { env, step, fetcher };
}

const rows = (env, sql) => env.HOUSING_DB.sqlite.prepare(sql).all().map((row) => ({ ...row }));

test("a month's load: places, values, the county's metro, state codes, and the forecast", async () => {
  const { env, step, fetcher } = setup();
  const found = await loadHousePrices(env, step, undefined, fetcher);
  assert.equal(found.county.places, 2);
  assert.equal(found.forecast.base, "2026-11");
  assert.deepEqual(rows(env, "SELECT level, name, state, fips, metro_id FROM places WHERE level IN ('county', 'state') ORDER BY place_id"), [
    { level: "county", name: "Bergen County", state: "NJ", fips: "34003", metro_id: 394913 },
    { level: "county", name: "Nowhere County", state: "NJ", fips: "34999", metro_id: null },
    { level: "state", name: "New Jersey", state: "NJ", fips: "34", metro_id: null },
  ]);
  assert.deepEqual(rows(env, "SELECT month, value FROM house_prices WHERE place_id = 1 ORDER BY month"), [{ month: "2025-11", value: 600 }, { month: "2026-11", value: 630 }]);
  assert.deepEqual(rows(env, "SELECT months, percent FROM house_price_forecasts WHERE place_id = 394913 ORDER BY months"), [{ months: 1, percent: 0 }, { months: 12, percent: 2 }]);
  assert.ok(Number(rows(env, "SELECT value FROM cloud_settings WHERE key = 'data_version'")[0].value) > 0);
  assert.match(env.DB.sqlite.prepare("SELECT result FROM cloud_runs").get().result, /county: 2 places to 2026-11/);
  await loadHousePrices(env, step, undefined, fetcher);        // (again: replaced, not doubled)
  assert.equal(rows(env, "SELECT COUNT(*) AS n FROM house_prices")[0].n, 3 + 3 + 3 + 3 + 2);
});

test("a file that is not there is an error", async () => {
  const { env, step } = setup();
  await assert.rejects(loadHousePrices(env, step, undefined, async () => new Response("", { status: 404 })), /HTTP 404/);
});

test("lines of CSV, and a county's long metro name", () => {
  assert.deepEqual(csvFields('1,"A, B","say ""hi""",,x'), ["1", "A, B", 'say "hi"', "", "x"]);
  const metros = new Map([["Louisville, KY", 7]]);
  assert.equal(metroOfLongName("Louisville/Jefferson County, KY-IN", metros), 7);
  assert.equal(metroOfLongName("Elsewhere, KY", metros), null);
});

test("the monthly trigger starts the monthly loads, the daily one the updates", async () => {
  const started = [];
  const binding = (name) => ({ create: async ({ id }) => started.push(`${name} ${id}`) });
  const worker = makeWorker(() => new Date("2026-12-20T12:00:00Z"));
  const env = { UPDATER: binding("updater"), HOUSE_PRICES: binding("house"), LOCAL_ECONOMY: binding("economy"), INSIDER_PURCHASES: binding("insiders"),
                DELISTED_STOCKS: binding("delisted") };
  await worker.scheduled({ cron: MONTHLY_CRON }, env);
  await worker.scheduled({ cron: "0 11 * * *" }, env);
  assert.deepEqual(started, ["house house-prices-2026-12-20", "economy local-economy-2026-12-20", "delisted delisted-stocks-2026-12-20", "updater daily-2026-12-20",
                             "insiders insider-purchases-2026-12-20"]);
});
