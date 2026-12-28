// The Worker, with its sources answered by the test in place of the real ones.

import test from "node:test";
import assert from "node:assert/strict";

import { addYear, countyValue, measureOf, yearsOf } from "../src/census.js";
import { makeDataset } from "../src/dataset.js";
import { censusCounty, addLine, addNationLine } from "../src/noaa.js";
import { spendingDataset, lastFiscalYear } from "../src/spending.js";
import { yearlyPrices } from "../src/prices.js";
import { handle } from "../src/index.js";

const variable = (label, concept) => ({ label, concept });

function catalog() {
  const tables = {};
  const concept = "Median Household Income (in 2010 Inflation-Adjusted Dollars)";
  // newest first; 2009's B19013_001E asked something else
  addYear(tables, 2010, { "B19013_001E": variable("Estimate!!Median household income (in 2010 inflation-adjusted dollars)", concept), "NAME": {} });
  addYear(tables, 2009, {
    "B19013_001E": variable("Estimate!!Aggregate travel time", concept),
    "B01001_001E": variable("Estimate!!Total:", "Sex by Age"),
  });
  addYear(tables, 2009, {});
  return {
    latestYear: 2010,
    tables: Object.entries(tables).map(([id, table]) => [id, table.concept, Object.entries(table.fields).map(([field, known]) => [field, ...known])]),
  };
}

test("a variable counts only in the years it asked the same question", () => {
  const measure = measureOf(catalog(), "B19013_001E", false);
  assert.equal(measure.format, "dollars");
  assert.deepEqual(yearsOf(catalog(), measure), [2010]);
  assert.deepEqual(yearsOf(catalog(), measureOf(catalog(), "B01001_001E", false)), [2009]);
  assert.equal(measureOf(catalog(), "B99999_001E", false), null);
  assert.equal(measureOf(catalog(), "toString", false), null);
});

test("a county's value: sums, percents, and the Census's codes for no estimate", () => {
  const cells = { a: "10", b: "30", t: "200", none: "-666666666", empty: null };
  const cell = (code) => cells[code];
  assert.equal(countyValue({ add: ["a", "b"], of: "t" }, cell), 20);
  assert.equal(countyValue({ add: ["none"] }, cell), null);
  assert.equal(countyValue({ add: ["empty"] }, cell), null);
  assert.equal(countyValue({ add: ["t"], perSquareMile: true }, cell, 2589988.11 * 4), 50);
  assert.equal(countyValue({ add: ["t"], perSquareMile: true }, cell, undefined), null);
});

test("a dataset has only the years with values", () => {
  const byYear = new Map([[2011, new Map([["01003", 5]])], [2010, new Map()], [2009, new Map([["01001", 4]])]]);
  const dataset = makeDataset(byYear, { label: "x", format: "count", source: "ACS" });
  assert.deepEqual(dataset.years, [2009, 2011]);
  assert.deepEqual(dataset.values, [[4, null], [null, 5]]);
  assert.deepEqual(dataset.national, [null, null]);
});

test("NOAA's counties and years", () => {
  assert.equal(censusCounty("01", "001"), "01001");       // Alabama
  assert.equal(censusCounty("07", "001"), "10001");       // Delaware
  assert.equal(censusCounty("48", "001"), "56001");       // Wyoming
  assert.equal(censusCounty("50", "013"), "02013");       // Alaska
  assert.equal(censusCounty("18", "511"), "11001");       // Washington, D.C.
  const byYear = new Map();
  addLine(byYear, "01001021895  1 2 3 4 5 6 7 8 9 10 11 12 ", false);
  addLine(byYear, "01001021896  1 2 3 4 5 6 7 8 9 10 11 -99.90", false);      // a year not yet complete
  assert.deepEqual([...byYear.keys()], [1895]);
  assert.equal(byYear.get(1895).get("01001"), 6.5);
  addNationLine(byYear, "1100021895  2 2 2 2 2 2 2 2 2 2 2 2", false);
  addNationLine(byYear, "0010021895  9 9 9 9 9 9 9 9 9 9 9 9", false);      // a state, not the country
  assert.equal(byYear.get(1895).get("US"), 2);
});

// An R2 bucket in memory
function bucket() {
  const kept = new Map();
  return {
    get: async (path) => kept.has(path) ? { uploaded: kept.get(path).uploaded, text: async () => kept.get(path).text } : null,
    put: async (path, text) => kept.set(path, { text, uploaded: new Date() }),
  };
}

test("an answer is made once and then kept; an unknown statistic is refused", async () => {
  let queries = 0;
  const HOUSING_DB = {
    prepare: () => ({ raw: async () => { queries++; return [["01001", 2025, 100, 12], ["01001", 2026, 110, 11], ["US", 2025, 200, 12], ["US", 2026, 210, 11]]; } }),
  };
  const env = { CACHE: bucket(), HOUSING_DB };
  const ask = (query) => handle(new Request(`https://example.test/api/data?${query}`), env, () => { throw new Error("no requests"); });
  const first = await (await ask("source=zillow&name=change")).json();
  assert.deepEqual([first.years, first.values, first.notes], [[2026], [[10]], { 2026: "through November" }]);
  assert.deepEqual([first.geoids, first.national], [["01001"], [5]]);
  await ask("source=zillow&name=change");
  assert.equal(queries, 1);
  assert.equal((await ask("source=zillow&name=nothing")).status, 404);
  assert.equal((await ask("source=constructor&name=x")).status, 404);
});

test("a source that fails is reported without its address", async () => {
  const env = { CACHE: bucket() };
  console.error = () => {};
  const answer = await handle(new Request("https://example.test/api/data?source=fdic&name=deposits"), env,
    async () => new Response("", { status: 500 }));
  assert.equal(answer.status, 502);
  assert.deepEqual(await answer.json(), { error: "api.fdic.gov answered 500" });
});

test("federal spending: a fiscal year's counties per resident, and the country's", async () => {
  assert.equal(lastFiscalYear(new Date("2026-09-30T00:00:00Z")), 2025);
  assert.equal(lastFiscalYear(new Date("2026-10-01T00:00:00Z")), 2026);
  const results = [{ shape_code: "01001", aggregated_amount: 300, population: 100 }, { shape_code: "01003", aggregated_amount: 100, population: 100 },
    { shape_code: "", aggregated_amount: 999, population: null }];
  const asked = [];
  const fetcher = async (url, options) => {
    asked.push(JSON.parse(options.body));
    return Response.json({ results });
  };
  const dataset = await spendingDataset(fetcher, new Date("2009-12-01T00:00:00Z"), "contracts");
  assert.deepEqual([dataset.years, dataset.values[0], dataset.national[0]], [[2008, 2009], [3, 1], 2]);
  assert.deepEqual(asked[0].filters.time_period, [{ start_date: "2007-10-01", end_date: "2008-09-30" }]);
  assert.deepEqual(Object.keys(dataset.notes), ["2009"]);
  assert.equal(dataset.oneColorScheme, true);
});

test("the price index by year", () => {
  const figure = (year, value) => ({ year, value });
  const figures = [figure("2025", "100"), figure("2025", "200"), figure("2026", "300"), figure("2026", "-")];
  assert.deepEqual(yearlyPrices(figures), { years: { 2025: 150, 2026: 300 }, baseYear: 2026, baseMonths: 1 });
});
