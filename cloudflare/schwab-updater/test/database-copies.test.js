// The month's copies of the databases (src/database-copies.js), into a stand-in for R2, and the script of SQL in each: run, it makes the table again.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { beforeEach, test } from "node:test";
import { gunzipSync } from "node:zlib";
import { DatabaseSync } from "node:sqlite";

import { API_HIDDEN_PREFIX, COPIES_CRON, COPY_ROWS_PER_PAGE, COPY_STATEMENT_CHARACTERS } from "../src/config.js";
import { copyDatabases, TABLES_TO_COPY } from "../src/database-copies.js";
import { makeWorker } from "../src/index.js";
import { fakeD1 } from "./fakes.js";

const step = { do: async (name, work) => work() };
const on = (day) => () => new Date(day + "T08:00:00Z");
const PER_LIST = 2;                       // (R2 gives a long list a page at a time: this one's pages are short)

/** R2's way of asking (put, list), over a Map. */
function fakeBucket() {
  const objects = new Map();
  return {
    objects,
    async put(key, value, options = {}) {
      objects.set(key, { key, customMetadata: options.customMetadata, bytes: Buffer.from(value) });
    },
    async list({ prefix, include, cursor = "0" }) {
      const all = [...objects.values()].filter((one) => one.key.startsWith(prefix)).sort((a, b) => (a.key < b.key ? -1 : 1));
      const start = Number(cursor);
      const shown = all.slice(start, start + PER_LIST).map(({ key, customMetadata }) => (include?.includes("customMetadata") ? { key, customMetadata } : { key }));
      return { objects: shown, truncated: start + PER_LIST < all.length, cursor: String(start + PER_LIST) };
    },
  };
}

let env;
beforeEach(() => {
  env = { DB: fakeD1(), HOUSING_DB: fakeD1(), SCREENS_DB: fakeD1(), PAST_SCREENS_DB: fakeD1(), STORES_DB: fakeD1(), COPIES: fakeBucket() };
  env.HOUSING_DB.sqlite.exec(readFileSync(new URL("../house-schema.sql", import.meta.url), "utf8"));
  env.STORES_DB.sqlite.exec(readFileSync(new URL("../stores-schema.sql", import.meta.url), "utf8"));
  env.STORES_DB.sqlite.exec(`INSERT INTO filings VALUES (1, '2026-02-19', '2025-12-27', 'https://sec.example/1', 'table', 'store', NULL, '{"TX": 269}', '')`);
  env.DB.sqlite.exec(`
    INSERT INTO ticker_industry VALUES ('AAA', 'Banks'), ('AAA', 'Banks'), ('BBB', 'Women''s; "shoes" -- é'), (NULL, NULL);
    INSERT INTO price_targets VALUES ('BBB', '2026-12-15', 98.63, 99.0, 112, NULL), ('AAA', '2026-12-15', 0.1, 1e300, -5.5, 0.30000000000000004);
    INSERT INTO cloud_settings VALUES ('schwab_tokens', 'the-encrypted-tokens');`);
  env.HOUSING_DB.sqlite.exec("INSERT INTO house_price_forecasts VALUES (43, '2026-11', 12, 2.0), (43, '2026-11', 1, 0.1)");
  env.SCREENS_DB.sqlite.exec(`CREATE TABLE "screen 2026-12-23" ("ticker" TEXT, "market cap ($M)" REAL, "options" INTEGER);
                              INSERT INTO "screen 2026-12-23" VALUES ('KO', 401711.0, 1), ('AAA', NULL, 0);`);
});

const scriptIn = (key) => gunzipSync(env.COPIES.objects.get(key).bytes).toString("utf8");
const lastRun = () => JSON.parse(env.COPIES.objects.get("last-run.json").bytes.toString("utf8"));
const lastLine = () => env.DB.sqlite.prepare("SELECT what, result FROM cloud_runs ORDER BY id DESC LIMIT 1").get();
/** Every row of a table, with the kind of each value. */
function rowsOf(sqlite, table) {
  const columns = sqlite.prepare(`SELECT name FROM pragma_table_info('${table}')`).all().map((column) => `quote("${column.name}")`);
  return sqlite.prepare(`SELECT concat_ws('|', ${columns.join(", ")}) AS r FROM "${table}" ORDER BY r`).all().map((row) => row.r);
}

test("a copy makes its table again in an empty database, every value and its kind the same", async () => {
  await copyDatabases(env, step, on("2027-01-05"));
  for (const [key, from, table] of [["finance/ticker_industry", env.DB, "ticker_industry"], ["finance/price_targets", env.DB, "price_targets"],
                                    ["house-prices/house_price_forecasts", env.HOUSING_DB, "house_price_forecasts"],
                                    ["company-screens/screen 2026-12-23", env.SCREENS_DB, "screen 2026-12-23"], ["store-locations/filings", env.STORES_DB, "filings"]]) {
    const empty = new DatabaseSync(":memory:");
    empty.exec(scriptIn(`${key}/2027-01-05.sql.gz`));
    assert.deepEqual(rowsOf(empty, table), rowsOf(from.sqlite, table), key);
    const kindOf = (sqlite) => sqlite.prepare("SELECT sql FROM sqlite_master WHERE name = ?").get(table).sql;
    assert.equal(kindOf(empty), kindOf(from.sqlite));
  }
  assert.match(lastLine().result, /^11 tables: 11 copied, the others/);
  assert.equal(lastLine().what, "copies of the databases");
});

test("a table that has not changed is not copied again, though its rows were written again; one that has gets a new copy beside the old", async () => {
  await copyDatabases(env, step, on("2027-01-05"));
  const before = scriptIn("finance/price_targets/2027-01-05.sql.gz");
  env.DB.sqlite.exec("INSERT OR REPLACE INTO price_targets SELECT * FROM price_targets WHERE ticker = 'AAA'");      // (it is now the last row written)
  env.SCREENS_DB.sqlite.exec(`DELETE FROM "screen 2026-12-23" WHERE ticker = 'KO'`);
  assert.deepEqual(await copyDatabases(env, step, on("2027-02-05")), { tables: 11, newCopies: 1 });
  assert.equal(scriptIn("finance/price_targets/2027-01-05.sql.gz"), before);
  assert.ok(!env.COPIES.objects.has("finance/price_targets/2027-02-05.sql.gz"));
  assert.match(scriptIn("company-screens/screen 2026-12-23/2027-01-05.sql.gz"), /'KO'/);
  assert.doesNotMatch(scriptIn("company-screens/screen 2026-12-23/2027-02-05.sql.gz"), /'KO'/);
  const screen = lastRun().tables.find((one) => one.table === "screen 2026-12-23");
  assert.deepEqual(screen, { database: "company-screens", table: "screen 2026-12-23", rows: 1, saved: true, days: ["2027-01-05", "2027-02-05"] });
  for (const day of ["2027-03-05", "2027-04-05"]) await copyDatabases(env, step, on(day));       // (compared with the last of several copies)
  assert.equal([...env.COPIES.objects.keys()].filter((key) => key.startsWith("company-screens/")).length, 2);
});

test("loading a copy keeps the rows written since, where a table has a key, and does not double the rows of one that has none", async () => {
  await copyDatabases(env, step, on("2027-01-05"));
  env.DB.sqlite.exec(`DELETE FROM price_targets WHERE ticker = 'AAA'; UPDATE price_targets SET high = 1;
                      INSERT INTO price_targets VALUES ('BBB', '2027-01-12', 1, 2, 3, 4);`);
  env.DB.sqlite.exec(scriptIn("finance/price_targets/2027-01-05.sql.gz"));
  assert.deepEqual(env.DB.sqlite.prepare("SELECT ticker, asked, high FROM price_targets ORDER BY 1, 2").all().map((row) => Object.values(row)),
                   [["AAA", "2026-12-15", -5.5], ["BBB", "2026-12-15", 112], ["BBB", "2027-01-12", 3]]);
  const industries = rowsOf(env.DB.sqlite, "ticker_industry");
  env.DB.sqlite.exec(scriptIn("finance/ticker_industry/2027-01-05.sql.gz"));
  assert.deepEqual(rowsOf(env.DB.sqlite, "ticker_industry"), industries);
});

test("a big table: several pages, and no statement longer than D1 takes", async () => {
  const rows = 2 * COPY_ROWS_PER_PAGE + 7;
  env.DB.sqlite.exec(`WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < ${rows})
    INSERT INTO stock_dividend_history SELECT 'T' || i, '2026-12-01', i / 8.0, i, 4, '2026-11-24', '2026-12-24' FROM n`);
  await copyDatabases(env, step, on("2027-01-05"));
  const script = scriptIn("finance/stock_dividend_history/2027-01-05.sql.gz");
  assert.ok(Math.max(...script.split(";\n").map((statement) => statement.length)) < COPY_STATEMENT_CHARACTERS + 1000);
  const empty = new DatabaseSync(":memory:");
  empty.exec(script);
  assert.deepEqual(rowsOf(empty, "stock_dividend_history"), rowsOf(env.DB.sqlite, "stock_dividend_history"));
  assert.equal(lastRun().tables.find((one) => one.table === "stock_dividend_history").rows, rows);
});

test("the Schwab sign-in is in no copy", async () => {
  await copyDatabases(env, step, on("2027-01-05"));
  for (const [key, { bytes }] of env.COPIES.objects) {
    assert.ok(!key.includes(API_HIDDEN_PREFIX), key);
    assert.doesNotMatch(key.endsWith(".gz") ? gunzipSync(bytes).toString("utf8") : bytes.toString("utf8"), /the-encrypted-tokens/, key);
  }
  TABLES_TO_COPY.push({ database: "finance", binding: "DB", tables: ["cloud_settings"] });
  try {
    await assert.rejects(copyDatabases(env, step, on("2027-01-05")), /cloud_settings is never copied/);
  } finally {
    TABLES_TO_COPY.pop();
  }
  assert.ok(![...env.COPIES.objects.keys()].some((key) => key.includes("cloud_settings")));
});

test("a table that can't be copied is said, and doesn't stop the others", async () => {
  env.DB.sqlite.exec("DROP TABLE analyst_ratings");
  await assert.rejects(copyDatabases(env, step, on("2027-01-05")), /finance: analyst_ratings failed: there is no such table/);
  assert.ok(env.COPIES.objects.has("company-screens/screen 2026-12-23/2027-01-05.sql.gz"));
  assert.match(lastLine().result, /^10 tables: 10 copied.*analyst_ratings failed/);
  assert.equal(lastRun().problems.length, 1);
});

test("a table that is written to while it is copied is not saved", async () => {
  const prepare = env.DB.prepare;
  env.DB.prepare = (sql) => {
    if (/COUNT\(\*\) AS n FROM "price_targets"/.test(sql)) env.DB.sqlite.exec("INSERT INTO price_targets VALUES ('CCC', '2027-01-05', 1, 2, 3, 4)");
    return prepare(sql);
  };
  await assert.rejects(copyDatabases(env, step, on("2027-01-05")), /price_targets failed: it was changed while it was copied: 2 rows were read, and it has 3/);
  assert.ok(!env.COPIES.objects.has("finance/price_targets/2027-01-05.sql.gz"));
});

test("the 5th of the month starts it, and nothing else; the times are those of wrangler.toml", async () => {
  const started = [];
  const workflow = (name) => ({ create: async ({ id }) => started.push([name, id]) });
  await makeWorker(on("2027-01-05")).scheduled({ cron: COPIES_CRON }, { DATABASE_COPIES: workflow("copies"), UPDATER: workflow("update"), INSIDER_PURCHASES: workflow("insiders") });
  assert.deepEqual(started, [["copies", "database-copies-2027-01-05"]]);
  assert.ok(readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8").includes(`"${COPIES_CRON}"`));
});
