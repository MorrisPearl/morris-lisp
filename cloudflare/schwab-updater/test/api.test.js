// Run with: npm test
// The read-only API: the key, what it will and will not run, and a big answer in pages.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { beforeEach, describe, test } from "node:test";

import { makeWorker } from "../src/index.js";
import { checkQuery } from "../src/readonly.js";
import { fakeD1 } from "./fakes.js";

const KEY = "a-long-secret-key";
const worker = makeWorker();
let db;
let env;

beforeEach(() => {
  db = fakeD1();
  env = { DB: db, DATABASE_KEY: KEY };
  db.sqlite.exec(`
    INSERT INTO weekly_prices VALUES ('AAA', '2026-11-16', 100.0), ('AAA', '2026-11-23', 101.5), ('BBB', '2026-11-16', 7.0), ('BBB', '2026-11-23', 8);
    INSERT INTO ticker_industry VALUES ('AAA', 'Software'), ('BBB', 'Say "hi"; it''s fine');
    INSERT INTO cloud_settings VALUES ('schwab_tokens', 'the-encrypted-tokens'), ('data_version', '41');
    INSERT INTO cloud_runs (started, what, result) VALUES ('2026-12-01', 'daily update', 'ok');`);
});

async function ask(path, { method = "GET", body, key = KEY } = {}) {
  const headers = key === null ? {} : { Authorization: `Bearer ${key}` };
  const answer = await worker.fetch(new Request("https://updater.example" + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) }), env);
  return { status: answer.status, text: await answer.text() };
}

async function query(sql, params, extra = {}) {
  const answer = await ask("/api/query", { method: "POST", body: { sql, params, ...extra } });
  return { status: answer.status, text: answer.text, ...JSON.parse(answer.text) };
}

describe("the key", () => {
  test("the API is shut until it has a key, and open only to the one key", async () => {
    env = { DB: db };
    assert.equal((await ask("/api/ping")).status, 503);
    env = { DB: db, DATABASE_KEY: KEY };
    assert.equal((await ask("/api/ping", { key: null })).status, 401);
    assert.equal((await ask("/api/ping", { key: "a-long-secret-kex" })).status, 401);
    assert.equal((await ask("/api/ping", { key: "" })).status, 401);
    assert.equal((await ask("/api/query", { method: "POST", body: { sql: "SELECT 1" }, key: "nope" })).status, 401);
    const good = await ask("/api/ping");
    assert.equal(good.status, 200);
    assert.deepEqual(JSON.parse(good.text), { ok: true, version: "41" });
  });

  test("the page's password is not the key, and the API does not need the page's cookie", async () => {
    env.ADMIN_PASSWORD = "the-password";
    assert.equal((await ask("/api/ping", { key: "the-password" })).status, 401);
    assert.equal((await ask("/api/ping")).status, 200);
  });
});

describe("the other database, the Federal Reserve's", () => {
  test("a query that names it reads it, and nothing else is changed", async () => {
    const fed = fakeD1();
    fed.sqlite.exec(readFileSync(new URL("../fed-schema.sql", import.meta.url), "utf8"));
    fed.sqlite.exec(`INSERT INTO filings VALUES (1404632, '2026-09-30', 'FIRST BANKERS', '{"BHCK4340":6453}');
                     INSERT INTO cloud_settings VALUES ('data_version', '3');`);
    env.FED_DB = fed;
    const answer = await query("SELECT json_extract(items, '$.BHCK4340') AS income FROM filings", [], { database: "fed" });
    assert.equal(answer.status, 200, answer.text);
    assert.deepEqual(answer.rows, [[6453]]);
    assert.equal(answer.version, "3");
    assert.equal((await query("SELECT 1 AS one", [], { database: "other" })).status, 400);
  });
});

describe("what it will run", () => {
  test("a SELECT gives its columns and its rows, and a REAL that is a whole number keeps its .0", async () => {
    const answer = await query("SELECT ticker, period, close FROM weekly_prices ORDER BY ticker, period");
    assert.equal(answer.status, 200);
    assert.deepEqual(answer.columns, ["ticker", "period", "close"]);
    assert.deepEqual(answer.rows, [["AAA", "2026-11-16", 100], ["AAA", "2026-11-23", 101.5], ["BBB", "2026-11-16", 7], ["BBB", "2026-11-23", 8]]);
    assert.match(answer.text, /"AAA","2026-11-16",100\.0\]/, "a real stays a real, as text");
    const kinds = await query("SELECT 7 AS whole, 7.0 AS real, COUNT(*) AS counted FROM weekly_prices");
    assert.match(kinds.text, /"rows":\[\[7,7\.0,4\]\]/, "an integer stays an integer, a real a real");
    assert.equal(answer.next, null);
    assert.equal(answer.version, "41");
  });

  test("values to bind, NULL, text with quotes and semicolons, and a comment in the SQL", async () => {
    const answer = await query(`SELECT industry, NULL AS nada, ? AS given, 'a;b' AS text -- a comment; with a semicolon
                                FROM ticker_industry /* and another */ WHERE ticker = ?;`, [3.5, "BBB"]);
    assert.equal(answer.status, 200, answer.text);
    assert.deepEqual(answer.rows, [['Say "hi"; it\'s fine', null, 3.5, "a;b"]]);
  });

  test("names of columns: expressions, the same name twice, and an answer with no rows still has them", async () => {
    const counted = await query("SELECT COUNT(*), MAX(close) AS top FROM weekly_prices");
    assert.deepEqual(counted.columns, ["COUNT(*)", "top"]);
    assert.deepEqual(counted.rows, [[4, 101.5]]);
    const twice = await query("SELECT a.ticker, b.ticker FROM weekly_prices a JOIN weekly_prices b ON a.period = b.period AND a.ticker < b.ticker LIMIT 1");
    assert.equal(twice.status, 200, twice.text);
    assert.equal(twice.columns.length, 2);
    assert.deepEqual(twice.rows, [["AAA", "BBB"]]);
    const empty = await query("SELECT ticker, close FROM weekly_prices WHERE ticker = 'ZZZ'");
    assert.deepEqual(empty.columns, ["ticker", "close"]);
    assert.deepEqual(empty.rows, []);
  });

  test("WITH, VALUES, the library's own current-coupon SQL, REPLACE as a function and UPDATE as text", async () => {
    assert.deepEqual((await query("WITH t AS (SELECT ticker FROM ticker_industry) SELECT COUNT(*) AS n FROM t")).rows, [[2]]);
    assert.deepEqual((await query("VALUES (1, 'a'), (2, 'b')")).rows, [[1, "a"], [2, "b"]]);
    assert.deepEqual((await query("SELECT REPLACE('a/b', '/', '-') AS x, 'please UPDATE or DELETE' AS y")).rows, [["a-b", "please UPDATE or DELETE"]]);
    const coupons = await query((await import("../src/sources/coupons.js")).CURRENT_COUPON_SELECT.replace("?1", "'2026-01-01'"));
    assert.equal(coupons.status, 200, coupons.text);
  });

  test("a mistake in the SQL is SQLite's message, as a 400", async () => {
    const answer = await query("SELECT nada FROM nowhere");
    assert.equal(answer.status, 400);
    assert.match(answer.error, /no such table: nowhere/);
    assert.doesNotMatch(answer.error, /D1_ERROR|SQLITE_ERROR/);
  });
});

describe("what it will not run", () => {
  const refused = [
    ["INSERT INTO weekly_prices VALUES ('X', 'y', 1)", /only SELECT/],
    ["DELETE FROM weekly_prices", /only SELECT/],
    ["  update weekly_prices set close = 0", /only SELECT/],
    ["WITH t AS (SELECT 1) DELETE FROM weekly_prices", /read-only/],
    ["WITH t AS (SELECT 1) INSERT INTO weekly_prices SELECT 'X', 'y', 1", /read-only/],
    ["SELECT 1; DELETE FROM weekly_prices", /one statement/],
    ["SELECT 1; SELECT 2", /one statement/],
    ["REPLACE INTO weekly_prices VALUES ('X', 'y', 1)", /only SELECT/],
    ["PRAGMA table_info(weekly_prices)", /only SELECT/],
    ["DROP TABLE weekly_prices", /only SELECT/],
    ["ATTACH DATABASE 'x' AS y", /only SELECT/],
    ["SELECT * FROM cloud_settings", /not served/],
    ["SELECT * FROM CLOUD_SETTINGS", /not served/],
    ['SELECT * FROM "cloud_settings"', /not served/],
    ["SELECT value FROM [cloud_settings]", /not served/],
    ["SELECT * FROM cloud_runs", /not served/],
    ["SELECT 1 /* unclosed", /comment is not closed/],
    ["SELECT 'unclosed", /quotation is not closed/],
    ["", /no SQL/],
  ];
  for (const [sql, message] of refused) {
    test(`refuses ${JSON.stringify(sql)}`, async () => {
      const answer = await query(sql);
      assert.ok(answer.status === 400 || answer.status === 403, `status ${answer.status}`);
      assert.match(answer.error, message);
    });
  }

  test("nothing was changed, and the tokens are not in anything it said", async () => {
    for (const [sql] of refused) await query(sql);
    assert.equal(db.sqlite.prepare("SELECT COUNT(*) AS n FROM weekly_prices").get().n, 4);
    const everything = [await ask("/api/tables"), await query("SELECT * FROM sqlite_master"), await query("SELECT * FROM weekly_prices")].map((one) => one.text).join();
    assert.doesNotMatch(everything, /the-encrypted-tokens/);
  });

  test("too many bound values, and values that are not text or numbers", () => {
    assert.throws(() => checkQuery("SELECT 1", new Array(101).fill(1)), /no more than 100/);
    assert.throws(() => checkQuery("SELECT 1", [{ a: 1 }]), /text, a number or null/);
    assert.deepEqual(checkQuery("SELECT ?", [true, null, "x", 2]).params, [1, null, "x", 2]);
  });
});

describe("tables and pages", () => {
  test("the tables, without the updater's own", async () => {
    const answer = JSON.parse((await ask("/api/tables")).text);
    const names = answer.tables.map((table) => table.name);
    assert.ok(names.includes("weekly_prices") && names.includes("time_series") && names.includes("stock_returns"));
    assert.ok(!names.some((name) => name.startsWith("cloud_") || name.startsWith("sqlite_")));
    assert.deepEqual(answer.tables.find((table) => table.name === "weekly_prices").columns,
                     [{ name: "ticker", type: "TEXT" }, { name: "period", type: "TEXT" }, { name: "close", type: "REAL" }]);
  });

  test("a big answer comes a page at a time, in order, and the pages are of one version", async () => {
    db.sqlite.exec("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 1000) INSERT INTO time_series SELECT date('2020-01-01', i || ' days'), 'x', '', i * 1.0 FROM n");
    env.API_PAGE_CELLS = 600;                                    // (300 rows of two columns to a page)
    const seen = [];
    let offset = 0;
    let pages = 0;
    for (;;) {
      const page = await query("SELECT date, value FROM time_series WHERE instrument = 'x' ORDER BY date", [], { offset });
      assert.equal(page.version, "41");
      seen.push(...page.rows);
      pages++;
      if (page.next === null) break;
      assert.equal(page.next, offset + 300);
      offset = page.next;
    }
    assert.equal(pages, 4);
    assert.equal(seen.length, 1000);
    assert.deepEqual(seen[0], ["2020-01-02", 1]);
    assert.deepEqual(seen[999], ["2022-09-27", 1000]);
    assert.equal(new Set(seen.map((row) => row[0])).size, 1000, "no row twice");
  });

  test("an answer of exactly one page says there is no next", async () => {
    env.API_PAGE_CELLS = 8;                                      // (four rows of two columns)
    const page = await query("SELECT ticker, close FROM weekly_prices ORDER BY ticker, period");
    assert.equal(page.rows.length, 4);
    assert.equal(page.next, null);
  });
});
