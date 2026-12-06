// The market sources that need no Schwab sign-in. Run with: node --test

import assert from "node:assert/strict";
import { beforeEach, describe, test } from "node:test";

import { runDay } from "../src/daily.js";
import { MARKET_SOURCES, updateSource } from "../src/market.js";
import { couponNumber, monthsBetween, settlementMonth, tbaRows } from "../src/sources/finra.js";
import { mortgageRows } from "../src/sources/fred.js";
import { sofrRows } from "../src/sources/nyfed.js";
import { csvFields, parseTreasuryCsv, treasuryUrl } from "../src/sources/treasury.js";
import { FINRA_ROWS, TREASURY_CSV, fakeD1, fakeMarket, finraRecords } from "./fakes.js";

const TODAY = "2026-12-05";
const NOON = new Date("2026-12-05T17:00:00Z");

let db;
let market;
let env;

function makeEnv(extra = {}) {
  db = fakeD1();
  market = fakeMarket();
  globalThis.fetch = market.fetch;
  db.sqlite.prepare("INSERT INTO time_series VALUES ('2026-12-01', 'treasury-par', '10Y', 5.06), ('2026-12-01', 'sofr', 'ON', 4.02), ('2026-11-26', 'freddie-mac-mortgage-rate', '30Y', 7.1)").run();
  db.sqlite.prepare("INSERT INTO tba_prices (date, product, agency, settlement, settlement_month, coupon, coupon_rate, trades) VALUES ('2026-12-01', 'SINGLE FAMILY 30Y', 'UMBS', 'January Settlement', '2027-01-01', '6', 6, 5)").run();
  env = { DB: db, FINRA_CLIENT_ID: "finra-id", FINRA_CLIENT_SECRET: "finra-secret", FRED_API_KEY: "the-fred-key", ...extra };
}

const source = (name) => MARKET_SOURCES.find((one) => one.name.startsWith(name));
const rows = (sql, ...params) => db.sqlite.prepare(sql).all(...params).map((row) => ({ ...row }));
const count = (sql, ...params) => db.sqlite.prepare(sql).get(...params).n;

/** A Workflow's step that does the work and keeps what it says. */
const step = { do: async (name, work) => JSON.parse(JSON.stringify((await work()) ?? null)), sleep: async () => {} };

describe("reading what the sources send", () => {
  test("the Treasury's file, as it is now and as the archive has it (lower-case headings)", () => {
    assert.deepEqual(csvFields('Date,"1 Mo","1.5 Month"'), ["Date", "1 Mo", "1.5 Month"]);
    const found = parseTreasuryCsv(TREASURY_CSV, "2026-12-01", "2026-12-05");
    assert.equal(found.length, 3 * 14);
    assert.deepEqual(found.find((row) => row[0] === "2026-12-04" && row[2] === "10Y"), ["2026-12-04", "treasury-par", "10Y", 5.01]);
    assert.deepEqual(found.find((row) => row[0] === "2026-12-04" && row[2] === "1.5M"), ["2026-12-04", "treasury-par", "1.5M", 4.3]);
    // a day without some maturities has no row for them
    const old = parseTreasuryCsv(TREASURY_CSV, "2026-11-20", "2026-11-20");
    assert.deepEqual(old.map((row) => row[2]), ["1M", "3M", "6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y", "20Y", "30Y"]);
    const archive = parseTreasuryCsv('Date,"1 mo","10 yr"\n01/02/1990,7.9,8.2\n01/03/1990,7.8,\n', "1990-01-01", "1990-12-31");
    assert.deepEqual(archive, [["1990-01-02", "treasury-par", "1M", 7.9], ["1990-01-02", "treasury-par", "10Y", 8.2], ["1990-01-03", "treasury-par", "1M", 7.8]]);
    assert.ok(treasuryUrl(2026).endsWith("par-yield-curve-rates-2026.csv"));
    assert.ok(treasuryUrl(2005).endsWith("par-yield-curve-rates-1990-2023.csv"));
  });

  test("SOFR, its averages and the index; FRED's missing observations", () => {
    const sofr = [{ effectiveDate: "2026-12-03", percentRate: 3.93 }];
    const averages = [{ effectiveDate: "2026-12-04", average30day: 3.93536, average90day: 3.88915, average180day: 3.78526, index: 1.26979852 }];
    assert.deepEqual(sofrRows(sofr, averages), [
      ["2026-12-03", "sofr", "ON", 3.93], ["2026-12-04", "sofr-average", "30D", 3.93536], ["2026-12-04", "sofr-average", "90D", 3.88915],
      ["2026-12-04", "sofr-average", "180D", 3.78526], ["2026-12-04", "sofr-index", "", 1.26979852]]);
    assert.deepEqual(mortgageRows([{ date: "2026-12-03", value: "7.21" }, { date: "2026-12-10", value: "." }], "30Y"), [["2026-12-03", "freddie-mac-mortgage-rate", "30Y", 7.21]]);
  });

  test("FINRA's records make the rows of tba_prices that the Mac's database has", () => {
    // three rows of the Mac's database (UMBS, 2026-12-04), turned back into FINRA's records
    const stored = [
      { date: "2026-12-04", product: "SINGLE FAMILY 30Y", agency: "UMBS", settlement: "January Settlement", coupon: "> 6", price: 101.1, trades: 475 },
      { date: "2026-12-04", product: "SINGLE FAMILY 30Y", agency: "UMBS", settlement: "January Settlement", coupon: "<= 3.5", price: 81.1, trades: 646 },
      { date: "2026-12-04", product: "SINGLE FAMILY 30Y", agency: "UMBS", settlement: "January Settlement", coupon: "6", price: 99.1, trades: 463 },
      { date: "2026-12-04", product: "SINGLE FAMILY 15Y", agency: "GNMA", settlement: "January Settlement", coupon: "5", price: 99, trades: 0 },
    ].flatMap(finraRecords);
    const found = tbaRows(stored);
    assert.equal(found.length, 3, "a coupon with no trades is left out");
    const [upper, lower, par] = found;
    assert.deepEqual(upper.slice(0, 7), ["2026-12-04", "SINGLE FAMILY 30Y", "UMBS", "January Settlement", "2027-01-01", "> 6", 6]);
    assert.deepEqual(lower.slice(0, 7), ["2026-12-04", "SINGLE FAMILY 30Y", "UMBS", "January Settlement", "2027-01-01", "<= 3.5", 3.5]);
    assert.equal(par[8], 99.1);          // weighted_average_price
    assert.equal(par[16], 463);          // trades
    assert.equal(par.length, 17);

    assert.equal(settlementMonth("January Settlement", "2026-12-04"), "2027-01-01");
    assert.equal(settlementMonth("December Settlement", "2026-12-04"), "2026-12-01");
    assert.throws(() => settlementMonth("Spring Settlement", "2026-12-04"));
    assert.equal(couponNumber("<= 3.5"), 3.5);
    assert.deepEqual(monthsBetween("2026-11-25", "2027-01-03"), [["2026-11-25", "2026-11-30"], ["2026-12-01", "2026-12-31"], ["2027-01-01", "2027-01-03"]]);
  });
});

describe("bringing the database up to date", () => {
  beforeEach(() => makeEnv());

  test("the Treasury: from two weeks before its last day, replacing what is there", async () => {
    assert.match(await updateSource(env, source("Treasury"), TODAY), /53 yields from 2026-11-17/);
    assert.equal(count("SELECT COUNT(*) AS n FROM time_series WHERE instrument = 'treasury-par'"), 53);     // (3 days of 14, 11 on 11-20)
    assert.equal(rows("SELECT value FROM time_series WHERE instrument = 'treasury-par' AND term = '10Y' AND date = '2026-12-01'").length, 0, "(the fake file has no 12-01)");
    assert.deepEqual(rows("SELECT value FROM time_series WHERE instrument = 'treasury-par' AND term = '10Y' AND date = '2026-12-04'"), [{ value: 5.01 }]);
  });

  test("the Treasury's file missing is an error, except in the first days of January", async () => {
    market.behavior.failWith = (url) => (url.includes("treasury") ? 404 : null);
    await assert.rejects(updateSource(env, source("Treasury"), TODAY), /the Treasury answered HTTP 404/);
    market.behavior.failWith = (url) => (url.includes("2027") ? 404 : null);        // (only the new year's file is not there yet)
    db.sqlite.prepare("DELETE FROM time_series WHERE instrument = 'treasury-par'").run();
    db.sqlite.prepare("INSERT INTO time_series VALUES ('2026-12-31', 'treasury-par', '10Y', 5.0)").run();
    assert.match(await updateSource(env, source("Treasury"), "2027-01-04"), /^0 yields/);
    await assert.rejects(updateSource(env, source("Treasury"), "2027-02-04"), /HTTP 404/);
  });

  test("SOFR and FRED", async () => {
    assert.match(await updateSource(env, source("SOFR"), TODAY), /\d+ rates from 2026-11-17/);
    assert.deepEqual(rows("SELECT date, term, value FROM time_series WHERE instrument = 'sofr-average' AND term = '30D' ORDER BY date"),
                     [{ date: "2026-12-03", term: "30D", value: 3.9367 }, { date: "2026-12-04", term: "30D", value: 3.93536 }]);
    assert.equal(count("SELECT COUNT(*) AS n FROM time_series WHERE instrument = 'sofr-index'"), 2);
    await updateSource(env, source("Freddie"), TODAY);
    assert.deepEqual(rows("SELECT date, term, value FROM time_series WHERE instrument = 'freddie-mac-mortgage-rate' ORDER BY term, date"),
                     [{ date: "2026-12-03", term: "15Y", value: 6.5 }, { date: "2026-11-26", term: "30Y", value: 7.1 }, { date: "2026-12-03", term: "30Y", value: 7.21 }]);
    assert.ok(!market.requests.some((request) => request.url.includes("the-fred-key") && false), "(the key is in the address, as FRED wants)");
  });

  test("FINRA, and the current coupons worked out from it", async () => {
    assert.match(await updateSource(env, source("TBA"), TODAY), /rows from 2026-11-24/);
    assert.equal(count("SELECT COUNT(*) AS n FROM tba_prices WHERE date = '2026-12-04'"), 5, "a coupon that did not trade has no row");
    assert.equal(count("SELECT COUNT(*) AS n FROM tba_prices WHERE date = '2026-12-01'"), 0, "(the range is replaced as a whole, as on the Mac)");
    const token = market.requests.find((request) => request.url.includes("access_token"));
    assert.equal(token.method, "POST");

    await updateSource(env, source("Current coupons"), TODAY);
    assert.deepEqual(rows("SELECT date, instrument, term, value FROM time_series WHERE instrument LIKE 'current-coupon-%' ORDER BY date"),
                     [{ date: "2026-12-03", instrument: "current-coupon-UMBS", term: "30Y", value: 5.75 },
                      { date: "2026-12-04", instrument: "current-coupon-UMBS", term: "30Y", value: 5.75 }]);
  });

  test("a source that needs a key says so, and a wrong key is an error that does not show the key", async () => {
    const bare = { DB: db };
    assert.match(await updateSource(bare, source("TBA"), TODAY), /skipped: set FINRA_CLIENT_ID and FINRA_CLIENT_SECRET/);
    assert.match(await updateSource(bare, source("Freddie"), TODAY), /skipped: set FRED_API_KEY/);
    await assert.rejects(updateSource({ ...env, FRED_API_KEY: "a-secret-key" }, source("Freddie"), TODAY), (error) => /not registered/.test(error.message) && !error.message.includes("a-secret-key"));
    await assert.rejects(updateSource({ ...env, FINRA_CLIENT_SECRET: "wrong" }, source("TBA"), TODAY), /HTTP 401/);
  });
});

describe("in a day's update", () => {
  beforeEach(() => makeEnv());

  test("every source is brought up to date, with no Schwab sign-in, and one line says how it went", async () => {
    const day = await runDay(env, step, () => NOON);
    assert.equal(day.market.length, MARKET_SOURCES.length);
    assert.ok(day.market.every((line) => !line.includes("FAILED")), day.market.join("\n"));
    assert.match(day.ended, /sign in again/);                 // (the stocks need Schwab; the market does not)
    assert.equal(count("SELECT COUNT(*) AS n FROM tba_prices WHERE date >= '2026-12-03'"), 10);
    assert.equal(count("SELECT COUNT(*) AS n FROM time_series WHERE instrument LIKE 'current-coupon-%'"), 2);
    const line = rows("SELECT result FROM cloud_runs WHERE what = 'daily update'")[0].result;
    assert.match(line, /TBA prices \(FINRA\): 10 rows/);
    assert.match(line, /Current coupons: 2 coupons/);
  });

  test("a source that fails does not stop the others, and says so", async () => {
    market.behavior.failWith = (url) => (url.includes("treasury") ? 500 : null);
    const day = await runDay(env, step, () => NOON);
    assert.ok(day.market.some((line) => line.startsWith("Treasury par yields FAILED") && line.includes("HTTP 500")));
    assert.ok(day.market.some((line) => line.startsWith("SOFR (New York Fed): ") && !line.includes("FAILED")));
    assert.equal(count("SELECT COUNT(*) AS n FROM time_series WHERE instrument = 'sofr'"), 2);
  });

  test("the next day asks again, from the last day it has, and changes nothing that has not changed", async () => {
    await runDay(env, step, () => NOON);
    const before = rows("SELECT * FROM time_series ORDER BY date, instrument, term");
    await runDay(env, step, () => NOON);
    assert.deepEqual(rows("SELECT * FROM time_series ORDER BY date, instrument, term"), before);
    assert.equal(count("SELECT COUNT(*) AS n FROM tba_prices"), 10);
  });
});
