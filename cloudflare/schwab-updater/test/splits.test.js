// What is done when a stock splits (src/splits.js). Run with: npm test

import assert from "node:assert/strict";
import { beforeEach, describe, test } from "node:test";

import { MILLISECONDS_PER_SECOND } from "../src/config.js";
import { runDay } from "../src/daily.js";
import { signInWithCode } from "../src/schwab.js";
import { CHANGED, CORRECTED, CREATE_STOCK_SPLITS, FAILED, NOT_CHANGED, NO_PRICES, correctedFor, ourNames, pricesChanged, splitsOfOurs } from "../src/splits.js";
import { FMP_KEY, fakeD1, fakeMarket, fakeSchwab } from "./fakes.js";

// The splits take effect on Monday 2026-12-07, and the updates of these tests run at 11:00 UTC. The last whole week on that Monday began on 2026-11-30,
// and so it does all that week.
const SPLIT_DAY = "2026-12-07";
const at = (day) => new Date(`${day}T11:00:00Z`);
const DAY_AFTER = "2026-12-08";
const TWO_DAYS_AFTER = "2026-12-09";
const A_WEEK_AFTER = "2026-12-14";
const WEEK_BEFORE_SPLIT = "2026-11-30";
const WEEKS_KEPT = 418;            // (from the week of 2018-12-03, FIRST_WEEK)
const MONTHS_KEPT = 25;

let db;
let schwab;
let market;
let env;

const signIn = (day) => signInWithCode(env, "good-code@", "https://updater.example/schwab/callback", at(day).getTime() / MILLISECONDS_PER_SECOND);

/** An update of the day, as the Workflow runs it. */
async function update(day) {
  const step = { do: async (name, work) => JSON.parse(JSON.stringify((await work()) ?? null)), sleep: async () => {} };
  return runDay(env, step, () => at(day));
}

/** FMP says the stock split. */
function split(symbol, numerator, denominator, { date = SPLIT_DAY, didNotHappen = false } = {}) {
  market.behavior.splits.push({ symbol, date, numerator, denominator, splitType: "stock-split", didNotHappen });
}

/** After the split the stock's price is lower (or higher) by the split, and Schwab changes the prices from before it as much. */
function schwabChangesOldPrices(ticker, numerator, denominator) {
  schwab.behavior.splitFactor = (asked) => (asked === ticker ? denominator / numerator : 1);
}

/** After the split the stock's price is lower (or higher) by the split, but Schwab leaves the prices from before it as they were. */
function schwabMissesTheSplit(ticker, numerator, denominator) {
  schwab.behavior.splitFactor = (asked, day) => (asked === ticker && day >= SPLIT_DAY ? denominator / numerator : 1);
}

const prices = (table, ticker) => new Map(db.sqlite.prepare(`SELECT period, close FROM ${table} WHERE ticker = ? ORDER BY period`).all(ticker)
  .map((row) => [row.period, row.close]));
const splitRow = (ticker) => ({ ...db.sqlite.prepare("SELECT * FROM stock_splits WHERE ticker = ?").get(ticker) });
const requestsFor = (symbol) => schwab.requests.filter((request) => request.params.symbol === symbol && request.params.frequencyType !== "daily").length;

/** Checks that every price of the stock from before the split is `factor` times what it was. */
function assertAllChanged(table, ticker, before, factor) {
  const now = prices(table, ticker);
  for (const [period, close] of before) {
    if (now.has(period)) assert.ok(Math.abs(now.get(period) / close - factor) < 1e-9, `${table} ${ticker} ${period}: ${close} became ${now.get(period)}`);
  }
}

beforeEach(async () => {
  db = fakeD1();
  schwab = fakeSchwab();
  market = fakeMarket();
  globalThis.fetch = (url, options) => (String(url).startsWith("https://api.schwabapi.com") ? schwab.fetch(url, options) : market.fetch(url, options));
  for (const ticker of ["T01", "T02", "BRKB", "NOPRICES", "CAN.TO"]) db.sqlite.prepare("INSERT INTO ticker_industry VALUES (?, 'Industry')").run(ticker);
  env = { DB: db, SCHWAB_CLIENT_ID: "the-id", SCHWAB_CLIENT_SECRET: "the-secret", FMP_API_KEY: FMP_KEY, FMP_SECONDS_BETWEEN_STOCKS: "0",
          SCHWAB_CALLS_PER_BATCH: "6", SCHWAB_SECONDS_BETWEEN_CALLS: "0" };
  await signIn(SPLIT_DAY);
  await update(SPLIT_DAY);         // (the first fill: every stock's prices, from before the split)
});

describe("a stock that splits", () => {
  for (const { name, numerator, denominator } of [{ name: "a split, 3 for 1", numerator: 3, denominator: 1 },
                                                  { name: "a reverse split, 1 for 20", numerator: 1, denominator: 20 }]) {
    test(`${name}: the day after, all its weekly and monthly prices are read again, and no other stock's`, async () => {
      const weekly = prices("weekly_prices", "T01");
      const monthly = prices("monthly_prices", "T01");
      const others = prices("weekly_prices", "T02");
      const othersAsked = requestsFor("T02");
      split("T01", numerator, denominator);
      schwabChangesOldPrices("T01", numerator, denominator);

      const day = await update(DAY_AFTER);
      assert.equal(day.splits, "1 new");
      assert.equal(day.saved["prices of stocks that split"], 1);
      assert.equal(day.ended, "up to date");
      assertAllChanged("weekly_prices", "T01", weekly, denominator / numerator);
      assertAllChanged("monthly_prices", "T01", monthly, denominator / numerator);
      assert.equal(prices("weekly_prices", "T01").size, WEEKS_KEPT);
      assert.equal(prices("monthly_prices", "T01").size, MONTHS_KEPT);
      assert.deepEqual(prices("weekly_prices", "T02"), others);
      assert.equal(requestsFor("T02"), othersAsked);
      assert.deepEqual(splitRow("T01"), { ticker: "T01", date: SPLIT_DAY, numerator, denominator, asked: DAY_AFTER, settled: 1, result: CHANGED });
    });
  }

  test("a split already handled is not handled again", async () => {
    split("T01", 3, 1);
    schwabChangesOldPrices("T01", 3, 1);
    await update(DAY_AFTER);
    const asked = requestsFor("T01");

    const sameDay = await update(DAY_AFTER);
    assert.equal(sameDay.splits, "0 new");
    const dayAfter = await update(TWO_DAYS_AFTER);
    assert.equal(dayAfter.saved["prices of stocks that split"], undefined);
    assert.equal(requestsFor("T01"), asked, "Schwab is not asked for its prices again");
    assert.equal(splitRow("T01").asked, DAY_AFTER);
  });

  test("nothing is done on the day of the split itself, when Schwab may not have changed its prices yet", async () => {
    split("T01", 3, 1);
    const asked = requestsFor("T01");
    assert.equal((await update(SPLIT_DAY)).splits, "0 new");
    assert.equal(requestsFor("T01"), asked);
  });

  test("the week before the split may have been read after Schwab changed its prices: the weeks before that tell", async () => {
    db.sqlite.prepare("UPDATE weekly_prices SET close = close / 3 WHERE ticker = 'T01' AND period = ?").run(WEEK_BEFORE_SPLIT);
    split("T01", 3, 1);
    schwabChangesOldPrices("T01", 3, 1);
    await update(DAY_AFTER);
    assert.equal(splitRow("T01").result, CHANGED);
    const closes = [...prices("weekly_prices", "T01").values()];
    assert.ok(Math.max(...closes) / Math.min(...closes) < 1.2, "no week stands three times as high as the others");
  });

  test("if Schwab is late, it is asked again each day until its prices change", async () => {
    const weekly = prices("weekly_prices", "T01");
    split("T01", 3, 1);
    await update(DAY_AFTER);
    assert.deepEqual([splitRow("T01").settled, splitRow("T01").result], [0, NOT_CHANGED]);
    const asked = requestsFor("T01");
    await update(DAY_AFTER);
    assert.equal(requestsFor("T01"), asked, "once a day");

    schwabChangesOldPrices("T01", 3, 1);
    await update(TWO_DAYS_AFTER);
    assert.deepEqual([splitRow("T01").settled, splitRow("T01").result], [1, CHANGED]);
    assertAllChanged("weekly_prices", "T01", weekly, 1 / 3);
  });

  test("a split from before the stock's prices were first read, which Schwab did not miss, changes nothing", async () => {
    schwabChangesOldPrices("T01", 3, 1);
    db.sqlite.exec("DELETE FROM weekly_prices_asked; DELETE FROM monthly_prices_asked");
    await update(SPLIT_DAY);           // (the first fill, made again)
    const weekly = prices("weekly_prices", "T01");
    split("T01", 3, 1);
    await signIn(A_WEEK_AFTER);        // (the first sign-in has run out)
    await update(A_WEEK_AFTER);
    assertAllChanged("weekly_prices", "T01", weekly, 1);
    assert.deepEqual([splitRow("T01").settled, splitRow("T01").result], [1, NOT_CHANGED]);
  });

  test("a stock Schwab has no prices for keeps the ones it had", async () => {
    db.sqlite.prepare("INSERT INTO weekly_prices VALUES ('NOPRICES', '2026-11-23', 5)").run();
    split("NOPRICES", 1, 10);
    await update(DAY_AFTER);
    assert.equal(prices("weekly_prices", "NOPRICES").get("2026-11-23"), 5);
    assert.deepEqual([splitRow("NOPRICES").settled, splitRow("NOPRICES").result], [0, NO_PRICES]);
  });

  test("a request that fails leaves the stock's prices alone, the other stocks' updates go on, and it is asked again the next day", async () => {
    const weekly = prices("weekly_prices", "T01");
    split("T01", 3, 1);
    schwabChangesOldPrices("T01", 3, 1);
    let asked = 0;
    schwab.behavior.failWith = (_, path) => (path.endsWith("pricehistory") && ++asked === 1 ? 500 : null);
    const day = await update(DAY_AFTER);
    assert.equal(day.ended, "up to date");
    assert.deepEqual(prices("weekly_prices", "T01"), weekly);
    assert.deepEqual([splitRow("T01").settled, splitRow("T01").result], [0, FAILED]);
    await update(TWO_DAYS_AFTER);
    assert.equal(splitRow("T01").result, CHANGED);
  });

  test("when Schwab says too many requests between a stock's weekly and monthly prices, the stock waits for the next batch", async () => {
    const weekly = prices("weekly_prices", "T01");
    split("T01", 3, 1);
    schwabChangesOldPrices("T01", 3, 1);
    let asked = 0;
    schwab.behavior.failWith = (_, path) => (path.endsWith("pricehistory") && ++asked === 2 ? 429 : null);
    await update(DAY_AFTER);
    assert.equal(splitRow("T01").result, CHANGED);
    assertAllChanged("weekly_prices", "T01", weekly, 1 / 3);
  });

  test("more stocks than fit in a batch are done in several, and a stock that split twice is read once", async () => {
    split("T01", 1, 2);
    split("T01", 1, 5, { date: "2026-12-04" });
    split("T02", 1, 10);
    split("BRK-B", 2, 1);
    schwab.behavior.splitFactor = (ticker, day) => (day >= SPLIT_DAY ? 1 : 10);
    const asked = requestsFor("T01");
    const day = await update(DAY_AFTER);
    assert.equal(day.splits, "4 new");
    assert.equal(day.saved["prices of stocks that split"], 3);
    assert.equal(requestsFor("T01"), asked + 2, "its weekly and its monthly prices");
    assert.equal(db.sqlite.prepare("SELECT COUNT(*) AS n FROM stock_splits WHERE ticker = 'T01' AND settled = 1").get().n, 2);
    assert.equal(splitRow("BRKB").numerator, 2, "FMP's BRK-B is our BRKB");
  });
});

describe("a split that Schwab misses", () => {
  for (const { name, numerator, denominator } of [{ name: "3 for 1", numerator: 3, denominator: 1 }, { name: "1 for 20", numerator: 1, denominator: 20 },
                                                  { name: "a stock dividend of 5%", numerator: 21, denominator: 20 }]) {
    test(`${name}: a week after it, the prices from before it are corrected here, and those after it are not`, async () => {
      const weekly = prices("weekly_prices", "T01");
      const monthly = prices("monthly_prices", "T01");
      split("T01", numerator, denominator);
      schwabMissesTheSplit("T01", numerator, denominator);
      await update(DAY_AFTER);
      assertAllChanged("weekly_prices", "T01", weekly, 1);
      assert.equal(splitRow("T01").settled, 0, "Schwab may only be late");

      await signIn(A_WEEK_AFTER);
      await update(A_WEEK_AFTER);
      assert.deepEqual([splitRow("T01").settled, splitRow("T01").result], [1, CORRECTED]);
      assertAllChanged("weekly_prices", "T01", weekly, denominator / numerator);
      assertAllChanged("monthly_prices", "T01", monthly, denominator / numerator);
      const [closeBefore, closeAfter] = [WEEK_BEFORE_SPLIT, SPLIT_DAY].map((week) => prices("weekly_prices", "T01").get(week));
      assert.ok(Math.abs(closeAfter / closeBefore - 1) < 0.01, "the close of the week of the split is as Schwab gives it, and no longer a jump");
    });
  }

  test("the stock's return over a year is of the same shares at both ends", async () => {
    const returnOf = () => db.sqlite.prepare("SELECT start_price, end_price, return FROM stock_returns WHERE ticker = 'T01'").get();
    const before = returnOf().start_price;
    split("T01", 1, 20);
    schwabMissesTheSplit("T01", 1, 20);
    await signIn(A_WEEK_AFTER);
    await update(A_WEEK_AFTER);
    assert.ok(Math.abs(returnOf().start_price / before / 20 - 1) < 0.1, "a year ago the price was 20 times what Schwab says");
    const other = db.sqlite.prepare("SELECT start_price FROM stock_returns WHERE ticker = 'T02'").get().start_price;
    assert.ok(other < 115, "and another stock's is as Schwab says");
  });

  test("it is corrected again when the stock splits again, and not twice if Schwab has changed its prices for it since", async () => {
    const weekly = prices("weekly_prices", "T01");
    split("T01", 1, 20);
    schwabMissesTheSplit("T01", 1, 20);
    await signIn(A_WEEK_AFTER);
    await update(A_WEEK_AFTER);

    // the next split, which Schwab does not miss: the old prices are changed for both
    const nextSplit = "2026-12-16";
    split("T01", 2, 1, { date: nextSplit });
    schwab.behavior.splitFactor = (ticker, day) => (ticker !== "T01" ? 1 : day < SPLIT_DAY ? 1 / 2 : 20 / 2);
    await update("2026-12-17");
    assertAllChanged("weekly_prices", "T01", weekly, 20 / 2);
    const results = () => db.sqlite.prepare("SELECT result FROM stock_splits WHERE ticker = 'T01' ORDER BY date").all().map((row) => row.result);
    assert.deepEqual(results(), [CORRECTED, CHANGED]);

    // Schwab changes its prices for the first split too; the stock is read again by hand
    schwab.behavior.splitFactor = (ticker) => (ticker === "T01" ? 20 / 2 : 1);
    db.sqlite.exec("UPDATE stock_splits SET settled = 0, asked = NULL WHERE ticker = 'T01'");
    await signIn("2026-12-18");
    await update("2026-12-18");
    assertAllChanged("weekly_prices", "T01", weekly, 20 / 2);
    assert.ok(!results().includes(CORRECTED));
  });

  test("if FMP does not answer, nothing is changed, and it is tried again the next day", async () => {
    const weekly = prices("weekly_prices", "T01");
    split("T01", 1, 20);
    schwabMissesTheSplit("T01", 1, 20);
    market.behavior.failWith = (url) => (url.includes("historical-price") ? 500 : null);
    await signIn(A_WEEK_AFTER);
    await update(A_WEEK_AFTER);
    assertAllChanged("weekly_prices", "T01", weekly, 1);
    assert.deepEqual([splitRow("T01").settled, splitRow("T01").result], [0, FAILED]);
    market.behavior.failWith = () => null;
    await update("2026-12-15");
    assertAllChanged("weekly_prices", "T01", weekly, 20);
  });

  test("a split of FMP's that did not move the price is not corrected for, though FMP's old prices are changed for it", async () => {
    const weekly = prices("weekly_prices", "T01");
    split("T01", 6, 5, { didNotHappen: true });
    await signIn(A_WEEK_AFTER);
    await update(A_WEEK_AFTER);
    assertAllChanged("weekly_prices", "T01", weekly, 1);
    assert.deepEqual([splitRow("T01").settled, splitRow("T01").result], [1, NOT_CHANGED]);
  });

  test("the period a split is in is not changed: it closes after the split", () => {
    const threeForOne = { date: "2026-12-09", numerator: 3, denominator: 1 };
    assert.deepEqual(correctedFor(threeForOne, "weekly", [["2026-11-30", 90], ["2026-12-07", 31]]), [["2026-11-30", 30], ["2026-12-07", 31]]);
    assert.deepEqual(correctedFor(threeForOne, "monthly", [["2026-11-01", 90], ["2026-12-01", 31]]), [["2026-11-01", 30], ["2026-12-01", 31]]);
  });
});

describe("the list of splits", () => {
  test("FMP's names for classes of shares, and ours", () => {
    assert.deepEqual(ourNames("BRK-B"), ["BRK.B", "BRKB"]);
    assert.deepEqual(ourNames("AAPL"), ["AAPL"]);
    assert.deepEqual(ourNames("0700.HK"), ["0700.HK"]);
    const list = [{ symbol: "BRK-B", date: SPLIT_DAY, numerator: 50, denominator: 1 }, { symbol: "ELSE", date: SPLIT_DAY, numerator: 2, denominator: 1 },
                  { symbol: "T01", date: SPLIT_DAY, numerator: null, denominator: 1 }];
    assert.deepEqual(splitsOfOurs(list, new Set(["BRK.B", "T01"])), [["BRK.B", SPLIT_DAY, 50, 1]], "not a stock we don't have, nor a split without its numbers");
  });

  test("whether the old prices have changed by the split, even a small one", () => {
    const before = new Map([["2026-11-23", 100], ["2026-11-30", 102]]);
    const stockDividend = { date: SPLIT_DAY, numerator: 21, denominator: 20 };
    assert.equal(pricesChanged(before, [["2026-11-23", 100 / 1.05], ["2026-11-30", 102 / 1.05]], stockDividend), true);
    assert.equal(pricesChanged(before, [["2026-11-23", 100], ["2026-11-30", 102]], stockDividend), false);
    assert.equal(pricesChanged(new Map(), [["2026-11-23", 100]], stockDividend), false, "no prices from before to compare with");
  });

  test("without FMP's key, or when FMP fails, the log says so and the stocks go on", async () => {
    market.behavior.failWith = (url) => (url.includes("splits-calendar") ? 500 : null);
    const failed = await update(DAY_AFTER);
    assert.equal(failed.splits, "FAILED: FMP did not give the splits");
    assert.equal(failed.ended, "up to date");
    delete env.FMP_API_KEY;
    assert.match((await update(DAY_AFTER)).splits, /skipped: set FMP_API_KEY/);
    assert.match(db.sqlite.prepare("SELECT result FROM cloud_runs ORDER BY id DESC LIMIT 1").get().result, /splits: skipped/);
  });

  test("schema.sql makes the same table as splits.js does", () => {
    const fresh = fakeD1(":memory:");
    fresh.sqlite.exec(CREATE_STOCK_SPLITS);
    const columns = (database) => database.sqlite.prepare("PRAGMA table_info(stock_splits)").all().map((column) => [column.name, column.type, column.pk]);
    assert.deepEqual(columns(db), columns(fresh));
  });
});
