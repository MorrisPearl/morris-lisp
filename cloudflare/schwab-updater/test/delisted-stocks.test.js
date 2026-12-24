// The monthly look for the stocks that no longer trade (src/delisted-stocks.js), with a stand-in for the container that finds them.

import { test } from "node:test";
import assert from "node:assert/strict";

import { saveDelistedPart, updateDelistedStocks } from "../src/delisted-stocks.js";
import { fakeD1 } from "./fakes.js";

const clock = () => new Date("2027-01-20T12:00:00Z");
const COLUMNS = ["ticker", "cik", "name", "industry", "fmp_industry", "last_day", "last_close", "ended", "value_at_end", "sic"];

function stock(ticker, cik, { lastDay = "2026-12-18", lastClose = 10.5, ended = "bought", value = 10.5 } = {}) {
  return [ticker, cik, `${ticker} "Inc"`, "Drug", "Biotechnology", lastDay, lastClose, ended, value, "2834"];
}

function partOf(asked, stocks, ...priceLists) {
  return { asked, stocks, columns: COLUMNS, blocks: priceLists.map((rows) => JSON.stringify(rows)) };
}

const TWO_GONE = partOf([[1, "kept: bought"], [2, "kept: bankrupt"], [3, "it still trades"]], [stock("ONE", 1), stock("TWO", 2, { ended: "bankrupt", value: 0 })],
                        [["ONE", "2026-12-07", 10], ["ONE", "2026-12-14", 10.5]], [["TWO", "2026-12-14", 10.5]]);

/** The market history, with a stock that trades, LIVE, and what Schwab said of ONE while it did. */
function marketHistory() {
  const db = fakeD1();
  db.sqlite.exec(`INSERT INTO ticker_industry VALUES ('LIVE', 'Drug'), ('ONE', 'Drug');
                  INSERT INTO weekly_prices VALUES ('LIVE', '2026-12-14', 5), ('ONE', '2026-12-07', 9.9), ('ONE', '2018-12-03', 1);
                  INSERT INTO weekly_prices_asked VALUES ('LIVE', '2026-12-14', 1, ''), ('ONE', '2026-12-14', 2, '')`);
  return db;
}

const rowsOf = (db) => (sql) => db.sqlite.prepare(sql).all().map((row) => Object.values(row));

test("the stocks, their prices, and what became of each company", async () => {
  const db = marketHistory();
  const rows = rowsOf(db);
  await saveDelistedPart(db, TWO_GONE);
  await saveDelistedPart(db, TWO_GONE);                    // (a step that is run again)
  assert.deepEqual(rows("SELECT * FROM delisted_stocks ORDER BY cik"), TWO_GONE.stocks);
  assert.deepEqual(rows("SELECT * FROM delisted_asked ORDER BY cik"), TWO_GONE.asked);
  assert.deepEqual(rows("SELECT * FROM weekly_prices ORDER BY ticker, period"),
                   [["LIVE", "2026-12-14", 5], ["ONE", "2026-12-07", 10], ["ONE", "2026-12-14", 10.5], ["TWO", "2026-12-14", 10.5]],
                   "FMP's prices take the place of Schwab's, and no other stock's are touched");
});

test("a stock that trades after all is taken out, and Schwab will be asked for its prices", async () => {
  const db = marketHistory();
  const rows = rowsOf(db);
  await saveDelistedPart(db, TWO_GONE);
  db.sqlite.exec("INSERT OR REPLACE INTO weekly_prices_asked VALUES ('ONE', '2026-12-14', 2, '')");
  await saveDelistedPart(db, partOf([[1, "it still trades"]], []));
  assert.deepEqual(rows("SELECT ticker FROM delisted_stocks"), [["TWO"]]);
  assert.deepEqual(rows("SELECT DISTINCT ticker FROM weekly_prices ORDER BY 1"), [["LIVE"], ["TWO"]]);
  assert.deepEqual(rows("SELECT ticker FROM weekly_prices_asked"), [["LIVE"]]);
  assert.deepEqual(rows("SELECT note FROM delisted_asked WHERE cik = 1"), [["it still trades"]]);
});

test("a stock whose ending is told better by later filings", async () => {
  const db = marketHistory();
  const rows = rowsOf(db);
  await saveDelistedPart(db, TWO_GONE);
  await saveDelistedPart(db, partOf([[1, "kept: renamed"]], [stock("ONE", 1, { ended: "renamed" })], [["ONE", "2026-12-14", 10.5]]));
  assert.deepEqual(rows("SELECT ticker, ended FROM delisted_stocks ORDER BY 1"), [["ONE", "renamed"], ["TWO", "bankrupt"]]);
  assert.deepEqual(rows("SELECT * FROM weekly_prices WHERE ticker = 'ONE'"), [["ONE", "2026-12-14", 10.5]]);
});

test("a bad part changes nothing", async () => {
  const db = marketHistory();
  const rows = rowsOf(db);
  await saveDelistedPart(db, TWO_GONE);
  await assert.rejects(saveDelistedPart(db, { ...partOf([[1, "it still trades"]], []), blocks: ["not JSON"] }));
  await assert.rejects(saveDelistedPart(db, { ...TWO_GONE, columns: ["ticker"] }), /other columns/);
  assert.deepEqual(rows("SELECT COUNT(*) FROM delisted_stocks"), [[2]]);
  assert.deepEqual(rows("SELECT COUNT(*) FROM weekly_prices"), [[4]]);
});

test("a run: each part is saved, and the log says what there was", async () => {
  const states = [{ state: "starting" }, { state: "working", parts: 1 }, { state: "done", parts: 2 }];
  const parts = [TWO_GONE, partOf([[4, "not on an exchange: OTC"]], [])];
  const starts = [];
  const container = {
    start: async (environment) => starts.push(environment) > 0,
    state: async () => (states.length > 1 ? states.shift() : states[0]),
    result: async (path) => JSON.stringify(parts[Number(path.replace("/parts/", ""))]),
    stop: async () => {},
  };
  const env = {
    DB: marketHistory(), DELISTED_CONTAINER: { getByName: () => container },
    SEC_USER_AGENT: "someone", FMP_API_KEY: "fmp-key", WORKER_URL: "https://worker.test", DATABASE_KEY: "database-key", SCHWAB_SIGN_IN_KEY: "sign-in-key",
  };
  const step = { do: async (name, work) => work(), sleep: async () => {} };
  const line = "saved 2 stocks that no longer trade, new or changed, and what was found of 2 other firms";
  assert.equal(await updateDelistedStocks(env, step, { clock }), line);
  assert.deepEqual(rowsOf(env.DB)("SELECT what, result FROM cloud_runs"), [["delisted stocks", line]]);
  assert.deepEqual(starts, [{ SEC_USER_AGENT: "someone", FMP_API_KEY: "fmp-key", DATABASE_URL: "https://worker.test", DATABASE_KEY: "database-key" }]);

  states.splice(0, states.length, { state: "done" });
  assert.equal(await updateDelistedStocks(env, step, { clock }), "nothing new");
});
