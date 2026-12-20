// The monthly load of the BLS's jobs and unemployment (src/local-economy.js), with small answers in the shapes of the BLS's.

import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";

import { loadLocalEconomy, qcewRows, quartersBefore, seriesOfPlace } from "../src/local-economy.js";
import { fakeD1 } from "./fakes.js";

const COLUMNS = `"area_fips","own_code","industry_code","agglvl_code","size_code","year","qtr","disclosure_code","qtrly_estabs","month1_emplvl","month2_emplvl","month3_emplvl","total_qtrly_wages","avg_wkly_wage"`;
const QCEW = `${COLUMNS}
"US000","0","10","10","0","2026","2","",100,1000,1001,1005,5,1500
"34000","0","10","50","0","2026","2","",20,200,210,220,5,1600
"34003","0","10","70","0","2026","2","",5,50,51,52,5,1700
"34003","5","10","71","0","2026","2","",4,40,41,42,5,1700
"34999","0","10","70","0","2026","2","",1,1,1,1,5,1
"34005","0","10","70","0","2026","2","N",1,0,0,0,0,0
`;

function setup() {
  const env = { DB: fakeD1(), ECONOMY_DB: fakeD1(), BLS_API_KEY: "key" };
  env.ECONOMY_DB.sqlite.exec(readFileSync(new URL("../local-schema.sql", import.meta.url), "utf8"));
  env.ECONOMY_DB.sqlite.exec("INSERT INTO places VALUES ('US000', 'us', 'United States', NULL), ('34003', 'county', 'Bergen County', 'NJ')");
  const step = { do: async (name, work) => work() };
  const requests = [];
  const fetcher = async (url, options) => {
    if (url.includes("cew")) return url.includes("/2026/2/") ? new Response(QCEW) : new Response("", { status: 404 });
    const body = JSON.parse(options.body);
    requests.push(body);
    const point = (month, value) => ({ year: "2026", period: month, value });
    const series = body.seriesid.map((id) => ({ seriesID: id, data: [point("M10", id.startsWith("LNU") ? "2" : "700"), point("M09", "-"), point("M13", "9")] }));
    return Response.json({ status: "REQUEST_SUCCEEDED", message: [], Results: { series } });
  };
  return { env, step, fetcher, requests };
}

const rows = (env, sql) => env.ECONOMY_DB.sqlite.prepare(sql).all().map((row) => ({ ...row }));
const clock = () => new Date("2026-12-20T12:00:00Z");

test("a month's load: the quarters published, and the labor force of every place", async () => {
  const { env, step, fetcher, requests } = setup();
  await loadLocalEconomy(env, step, clock, fetcher);
  assert.deepEqual(rows(env, "SELECT area, month, jobs FROM jobs ORDER BY area"),
    [{ area: "34000", month: "2026-06", jobs: 210 }, { area: "34003", month: "2026-06", jobs: 51 }, { area: "US000", month: "2026-06", jobs: 1002 }]);
  assert.deepEqual(rows(env, "SELECT area, month, employed, unemployed FROM labor ORDER BY area"),
    [{ area: "34003", month: "2026-10", employed: 700, unemployed: 700 }, { area: "US000", month: "2026-10", employed: 2000, unemployed: 2000 }]);
  assert.equal(requests[0].startyear, "2022");
  assert.match(env.DB.sqlite.prepare("SELECT result FROM cloud_runs").get().result, /jobs: 3 rows, to 2026-06; unemployment: 2 rows of 2 places, to 2026-10/);
});

test("without the BLS key, the jobs only", async () => {
  const { env, step, fetcher } = setup();
  delete env.BLS_API_KEY;
  const lines = await loadLocalEconomy(env, step, clock, fetcher);
  assert.match(lines[1], /BLS_API_KEY is not set/);
});

test("a refusal by the BLS is an error", async () => {
  const { env, step, fetcher } = setup();
  const refusing = async (url, options) => (url.includes("cew") ? fetcher(url, options) : Response.json({ status: "REQUEST_NOT_PROCESSED", message: ["daily threshold"] }));
  await assert.rejects(loadLocalEconomy(env, step, clock, refusing), /daily threshold/);
});

test("series IDs, quarters, and the rows kept of the QCEW", () => {
  assert.deepEqual(Object.keys(seriesOfPlace("34003", "county")), ["LAUCN340030000000005", "LAUCN340030000000004"]);
  assert.deepEqual(Object.keys(seriesOfPlace("34000", "state")), ["LAUST340000000000005", "LAUST340000000000004"]);
  assert.deepEqual(quartersBefore(new Date("2026-02-01T00:00:00Z"), 3), [{ year: 2026, quarter: 1 }, { year: 2025, quarter: 4 }, { year: 2025, quarter: 3 }]);
  assert.equal(qcewRows(QCEW).length, 3);
});
