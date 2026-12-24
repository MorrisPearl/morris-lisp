// Run with: npm test      (Node 22 or later: the fake database is Node's own SQLite)

import assert from "node:assert/strict";
import { beforeEach, describe, test } from "node:test";

import { addMonths, endOfPeriod, firstPeriod, lastWholePeriod, marketToday, periodOf } from "../src/dates.js";
import { makeWorker } from "../src/index.js";
import { decrypt, encrypt, signInStatus } from "../src/schwab.js";
import { isLoggedIn, loginCookie, passwordIsRight } from "../src/session.js";
import { runDay } from "../src/daily.js";
import { FIRST_WEEK, FMP_CYCLE_DAYS } from "../src/config.js";
import { ASKED_OF_EACH_STOCK, createTableSql, fmpSymbol, ratingCounts, runFmpBatch } from "../src/fmp.js";
import { runBatch, summary } from "../src/updates.js";
import { FMP_KEY, fakeD1, fakeMarket, fakeSchwab } from "./fakes.js";

const SATURDAY = new Date("2026-12-05T15:00:00Z");           // 10:00 in New York; the last whole week began on Monday 2026-11-23
const A_WEEK_LATER = new Date("2026-12-12T15:00:00Z");
const NINE_DAYS_LATER = new Date("2026-12-14T15:00:00Z");
const SECONDS = 1000;

let clockNow = SATURDAY;
const worker = makeWorker(() => clockNow);
let db;
let schwab;
let market;
let env;

function makeEnv(extra = {}) {
  db = fakeD1();
  schwab = fakeSchwab();
  market = fakeMarket();
  globalThis.fetch = (url, options) => (String(url).startsWith("https://api.schwabapi.com") ? schwab.fetch(url, options) : market.fetch(url, options));
  for (const ticker of ["T01", "T02", "T03", "BRK.B", "NOPRICES", "CAN.TO"]) {
    db.sqlite.prepare("INSERT INTO ticker_industry VALUES (?, 'Industry')").run(ticker);
  }
  // what the market sources already have, so that they ask only for the last few days
  db.sqlite.prepare("INSERT INTO time_series VALUES ('2026-12-01', 'treasury-par', '10Y', 5.06), ('2026-12-01', 'sofr', 'ON', 4.02), ('2026-11-26', 'freddie-mac-mortgage-rate', '30Y', 7.1)").run();
  clockNow = SATURDAY;
  const started = [];
  const updater = { started, async create({ id }) {
    if (started.includes(id)) throw new Error("an instance with that id already exists");
    started.push(id);
  } };
  env = {
    DB: db, UPDATER: updater, SCHWAB_CLIENT_ID: "the-id", SCHWAB_CLIENT_SECRET: "the-secret", ADMIN_PASSWORD: "the-password",
    SCHWAB_CALLS_PER_BATCH: "6", SCHWAB_SECONDS_BETWEEN_CALLS: "0", ...extra,
  };
}

/** A Workflow's step, which does the work once and keeps what it says (as JSON), and notes how long it was told to sleep. */
function makeStep() {
  const sleeps = [];
  return {
    sleeps,
    do: async (name, work) => JSON.parse(JSON.stringify((await work()) ?? null)),
    sleep: async (name) => { sleeps.push(name); },
  };
}

/** Signs in as the page does: the password, then Schwab's callback. Returns the cookie. */
async function signIn(now = SATURDAY) {
  clockNow = now;
  const cookie = (await loginCookie(env, now.getTime())).split(";")[0];
  await worker.fetch(new Request("https://updater.example/schwab/start", { headers: { Cookie: cookie } }), env);
  const answer = await worker.fetch(new Request("https://updater.example/schwab/callback?code=good-code%40&session=x", { headers: { Cookie: cookie } }), env);
  assert.match(await answer.text(), /Signed in to Schwab/);
  return cookie;
}

/** Runs batches, as a day's update does, until there is nothing left; returns how many did something. */
async function runUntilDone(now, limit = 30) {
  let batches = 0;
  while ((await runBatch(env, now)).what !== "nothing") {
    assert.ok(++batches < limit, "it never finished");
  }
  return batches;
}

const count = (sql, ...params) => db.sqlite.prepare(sql).get(...params).n;

describe("dates", () => {
  test("periods, as the Lisp library has them", () => {
    assert.equal(periodOf("weekly", "2026-12-06"), "2026-11-30");        // a Sunday belongs to the week that began on the Monday before
    assert.equal(periodOf("weekly", "2026-11-30"), "2026-11-30");
    assert.equal(periodOf("monthly", "2026-12-06"), "2026-12-01");
    assert.equal(lastWholePeriod("weekly", "2026-12-05"), "2026-11-23");
    assert.equal(lastWholePeriod("monthly", "2026-12-05"), "2026-11-01");
    assert.equal(lastWholePeriod("monthly", "2026-01-15"), "2025-12-01");
    assert.equal(firstPeriod("weekly", "2026-11-23", 3), "2023-11-20");
    assert.equal(firstPeriod("monthly", "2026-11-01", 2), "2024-11-01");
    assert.equal(endOfPeriod("weekly", "2026-11-23"), "2026-11-29");
    assert.equal(endOfPeriod("monthly", "2026-02-01"), "2026-02-28");
    assert.equal(addMonths("2026-05-31", -3), "2026-02-28");             // (no later than the month's last day)
  });

  test("today is New York's: late on an evening there is already the next day in UTC", () => {
    assert.equal(marketToday(new Date("2026-12-06T02:00:00Z")), "2026-12-05");
  });
});

describe("the page's password and the saved tokens", () => {
  beforeEach(() => makeEnv());

  test("the password, and the cookie it earns", async () => {
    assert.equal(await passwordIsRight(env, "the-password"), true);
    assert.equal(await passwordIsRight(env, "the-passwor"), false);
    assert.equal(await passwordIsRight({ ...env, ADMIN_PASSWORD: undefined }, ""), false);
    const cookie = (await loginCookie(env, SATURDAY.getTime())).split(";")[0];
    const asked = (text) => new Request("https://x.example/", { headers: { Cookie: text } });
    assert.equal(await isLoggedIn(env, asked(cookie), SATURDAY.getTime()), true);
    assert.equal(await isLoggedIn(env, asked(cookie + "0"), SATURDAY.getTime()), false);      // (changed)
    assert.equal(await isLoggedIn(env, asked(""), SATURDAY.getTime()), false);
    assert.equal(await isLoggedIn(env, asked(cookie), SATURDAY.getTime() + 40 * 24 * 3600 * SECONDS), false);   // (run out)
  });

  test("encrypted text comes back only with the same secret", async () => {
    const sealed = await encrypt(env, "refresh-token");
    assert.ok(!sealed.includes("refresh"));
    assert.equal(await decrypt(env, sealed), "refresh-token");
    await assert.rejects(decrypt({ ...env, SCHWAB_CLIENT_SECRET: "another" }, sealed));
  });
});

describe("signing in", () => {
  beforeEach(() => makeEnv());

  test("the page wants the password; Schwab's code is kept, encrypted; a stranger's code is not", async () => {
    const without = await worker.fetch(new Request("https://updater.example/"), env);
    assert.equal(without.status, 401);
    assert.match(await without.text(), /Password/);

    const cookie = (await loginCookie(env, clockNow.getTime())).split(";")[0];
    const asked = (path) => new Request("https://updater.example" + path, { headers: { Cookie: cookie } });

    // a code that arrives without the sign-in having been started here is refused
    const stranger = await worker.fetch(asked("/schwab/callback?code=good-code%40"), env);
    assert.match(await stranger.text(), /not started on the page/);
    assert.equal((await signInStatus(env, clockNow.getTime() / SECONDS)).state, "none");

    const start = await worker.fetch(asked("/schwab/start"), env);
    const authorize = new URL(start.headers.get("Location"));
    assert.equal(authorize.origin + authorize.pathname, "https://api.schwabapi.com/v1/oauth/authorize");
    assert.equal(authorize.searchParams.get("client_id"), "the-id");
    assert.equal(authorize.searchParams.get("redirect_uri"), "https://updater.example/schwab/callback");

    await worker.fetch(asked("/schwab/callback?code=good-code%40&session=x"), env);
    const status = await signInStatus(env, clockNow.getTime() / SECONDS);
    assert.equal(status.state, "ok");
    assert.ok(Math.abs(status.expires - (clockNow.getTime() / SECONDS + 7 * 24 * 3600)) < 5);
    const saved = db.sqlite.prepare("SELECT value FROM cloud_settings WHERE key = 'schwab_tokens'").get().value;
    assert.ok(!saved.includes("the-refresh-token") && !saved.includes("access-"));
    // the sign-in is good for one callback only
    const again = await worker.fetch(asked("/schwab/callback?code=good-code%40"), env);
    assert.match(await again.text(), /not started on the page/);
  });
});

describe("coming back from Schwab without the page's cookie", () => {
  beforeEach(() => makeEnv());

  test("the sign-in finishes, shows nothing of the data, and starts the update; a code without a sign-in started here is refused", async () => {
    const withoutStart = await worker.fetch(new Request("https://updater.example/schwab/callback?code=good-code%40"), env);
    assert.equal(withoutStart.status, 400);
    assert.equal((await signInStatus(env, clockNow.getTime() / SECONDS)).state, "none");

    const cookie = (await loginCookie(env, clockNow.getTime())).split(";")[0];
    await worker.fetch(new Request("https://updater.example/schwab/start", { headers: { Cookie: cookie } }), env);
    const back = await worker.fetch(new Request("https://updater.example/schwab/callback?code=good-code%40&session=x"), env);     // (no cookie)
    assert.equal(back.status, 200);
    const text = await back.text();
    assert.match(text, /Signed in to Schwab/);
    assert.ok(!text.includes("Weekly prices"), "no data on a page that anyone could get");
    assert.equal((await signInStatus(env, clockNow.getTime() / SECONDS)).state, "ok");
    assert.ok(env.UPDATER.started.some((id) => id.startsWith("sign-in-")));

    const again = await worker.fetch(new Request("https://updater.example/schwab/callback?code=good-code%40"), env);
    assert.equal(again.status, 400, "one sign-in lets one code in");
  });

  test("Schwab saying no, or a bad code, is shown, and nothing is kept", async () => {
    const cookie = (await loginCookie(env, clockNow.getTime())).split(";")[0];
    const start = () => worker.fetch(new Request("https://updater.example/schwab/start", { headers: { Cookie: cookie } }), env);
    await start();
    const denied = await worker.fetch(new Request("https://updater.example/schwab/callback?error=access_denied"), env);
    assert.match(await denied.text(), /did not sign you in: access_denied/);
    await start();
    const bad = await worker.fetch(new Request("https://updater.example/schwab/callback?code=wrong"), env);
    assert.equal(bad.status, 502);
    assert.match(await bad.text(), /Signing in failed/);
    assert.equal((await signInStatus(env, clockNow.getTime() / SECONDS)).state, "none");
  });
});

describe("the updates", () => {
  beforeEach(() => makeEnv());

  test("everything gets asked for, a few stocks at a time, and nothing more once it has", async () => {
    await signIn();
    const runs = await runUntilDone(SATURDAY);
    assert.equal(runs, 5, "the dividends, then five weekly prices and five monthly ones, five to a batch, then the returns of four stocks and of one");

    // dividends
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_dividends"), 5);       // (not the Canadian one)
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_dividend_history"), 3);
    assert.equal(db.sqlite.prepare("SELECT payment FROM stock_dividend_history WHERE ticker = 'T01'").get().payment, 0.3);
    assert.equal(db.sqlite.prepare("SELECT ex_date FROM stock_dividends WHERE ticker = 'T01'").get().ex_date, "2027-01-05");

    // prices: every stock but the Canadian one is asked; a stock Schwab has none for says so
    for (const frequency of ["weekly", "monthly"]) {
      assert.equal(count(`SELECT COUNT(*) AS n FROM ${frequency}_prices_asked`), 5);
      assert.equal(count(`SELECT COUNT(*) AS n FROM ${frequency}_prices_asked WHERE ticker = 'CAN.TO'`), 0);
      assert.equal(db.sqlite.prepare(`SELECT note FROM ${frequency}_prices_asked WHERE ticker = 'NOPRICES'`).get().note, "Schwab has no prices for it");
    }
    assert.equal(db.sqlite.prepare("SELECT MIN(last_period) AS m, MAX(last_period) AS x FROM weekly_prices_asked").get().x, "2026-11-23");
    assert.equal(db.sqlite.prepare("SELECT MIN(last_period) AS m FROM monthly_prices_asked").get().m, "2026-11-01");
    const weekly = db.sqlite.prepare("SELECT MIN(period) AS first, MAX(period) AS last, COUNT(*) AS n FROM weekly_prices WHERE ticker = 'T01'").get();
    assert.equal(weekly.first, FIRST_WEEK);
    assert.equal(weekly.last, "2026-11-23");
    assert.equal(weekly.n, 417);
    assert.equal(count("SELECT COUNT(*) AS n FROM monthly_prices WHERE ticker = 'T01'"), 25);

    // each stock's return over the year that ends on the last day of the last whole week: the Mac's formula, Schwab's market cap and dividend
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_returns"), 5);
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_returns WHERE year_end = '2026-11-29'"), 5);
    const returns = db.sqlite.prepare("SELECT * FROM stock_returns WHERE ticker = 'T01'").get();
    assert.equal(returns.start_date, "2025-12-01");                        // (the first weekday of the year, a Monday)
    assert.equal(returns.end_date, "2026-11-27");
    assert.equal(returns.dividend, 1.2);
    assert.equal(returns.market_cap, 3e6);
    assert.ok(Math.abs(returns.return - (returns.end_price - returns.start_price + 1.2) / returns.start_price) < 1e-12);
    assert.equal(returns.note, "");
    const none = db.sqlite.prepare("SELECT * FROM stock_returns WHERE ticker = 'NOPRICES'").get();
    assert.equal(none.return, null);
    assert.equal(none.note, "Schwab has no prices for it");
    assert.equal(none.market_cap, 8e6);
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_returns WHERE ticker = 'CAN.TO'"), 0);

    // the class-of-shares symbol, as Schwab's market data wants it; and the stock that is not asked for at all
    const symbols = schwab.requests.filter((r) => r.path.endsWith("pricehistory")).map((r) => r.params.symbol);
    assert.ok(symbols.includes("BRK/B") && !symbols.includes("BRK.B") && !symbols.some((s) => s.includes("CAN")));

    // no run asked for more than it has room for, and the page says it is up to date
    assert.ok(schwab.requests.length <= (runs + 2) * 6, "it asked too often");
    assert.equal((await runBatch(env, SATURDAY)).what, "nothing");
    const status = await (await worker.fetch(new Request("https://updater.example/status.json", { headers: { Cookie: (await loginCookie(env, clockNow.getTime())).split(";")[0] } }), env)).json();
    assert.equal(status.prices.weekly.asked, status.prices.weekly.stocks);
    assert.deepEqual(status.returns, { end: "2026-11-29", stocks: 5, asked: 5 });
  });

  test("the page says, for each kind of data, its earliest and latest day and its rows, and how it stands", async () => {
    await signIn();
    await runUntilDone(SATURDAY);
    const cookie = (await loginCookie(env, clockNow.getTime())).split(";")[0];
    const status = await (await worker.fetch(new Request("https://updater.example/status.json", { headers: { Cookie: cookie } }), env)).json();
    const kinds = Object.fromEntries(status.coverage.map((kind) => [kind.key, kind]));
    const direct = db.sqlite.prepare("SELECT MIN(period) AS first, MAX(period) AS last, COUNT(*) AS rows FROM weekly_prices").get();
    assert.deepEqual({ first: kinds.weekly.first, last: kinds.weekly.last, rows: kinds.weekly.rows }, { ...direct });
    assert.equal(kinds.weekly.first, FIRST_WEEK);
    assert.equal(kinds.weekly.last, "2026-11-23");
    assert.equal(kinds.monthly.last, "2026-11-01");
    assert.equal(kinds.returns.last, "2026-11-27");
    assert.equal(kinds.returns.rows, 5);
    assert.equal(kinds.dividends.rows, 3);
    assert.deepEqual({ first: kinds.tba.first, rows: kinds.tba.rows }, { first: null, rows: 0 }, "a kind with nothing yet");
    assert.deepEqual([kinds["treasury-par"].first, kinds["treasury-par"].last, kinds["treasury-par"].rows], ["2026-12-01", "2026-12-01", 1]);
    assert.ok(kinds.sofr && kinds["freddie-mac-mortgage-rate"], "each series is a kind of its own");

    const page = await (await worker.fetch(new Request("https://updater.example/", { headers: { Cookie: cookie } }), env)).text();
    assert.match(page, /<th>Earliest<\/th><th>Latest<\/th>/);
    assert.match(page, /<td>Weekly prices<\/td><td>2018-12-03<\/td><td>2026-11-29<\/td><td class="number">[\d,]+<\/td>/);
    assert.match(page, /<td>TBA prices \(FINRA\)<\/td><td>none<\/td><td>none<\/td>/);
    assert.match(page, /up to date \(whole weeks only; the one starting 2026-11-30 is not over\)/);
    assert.match(page, /asked for on 2026-12-05/);
  });

  test("the lines of a day's update are one to a line on the page", async () => {
    db.sqlite.prepare("INSERT INTO cloud_runs (started, what, result) VALUES ('2026-12-05T11:00:00Z', 'daily update', 'Treasury par yields: 140 yields from 2026-11-20; SOFR: 49 rates <b>from</b> 2026-11-23')").run();
    const cookie = (await loginCookie(env, clockNow.getTime())).split(";")[0];
    const page = await (await worker.fetch(new Request("https://updater.example/", { headers: { Cookie: cookie } }), env)).text();
    assert.match(page, /Treasury par yields: 140 yields from 2026-11-20<br>SOFR: 49 rates &lt;b&gt;from&lt;\/b&gt; 2026-11-23/);
  });

  test("each write to the data adds one to the data version, in the same transaction", async () => {
    await signIn();
    const version = () => Number(db.sqlite.prepare("SELECT value FROM cloud_settings WHERE key = 'data_version'").get()?.value || 0);
    assert.equal(version(), 0);
    await runBatch(env, SATURDAY);                                        // (the dividends)
    assert.equal(version(), 1);
    await runUntilDone(SATURDAY);
    assert.equal(version(), 1 + 4, "a weekly and a monthly batch, and two batches of returns");
    await runBatch(env, SATURDAY);                                        // (nothing to do)
    assert.equal(version(), 5);
  });

  test("a week later the returns are made again, for the new year", async () => {
    await signIn();
    await runUntilDone(SATURDAY);
    await signIn(A_WEEK_LATER);
    await runUntilDone(A_WEEK_LATER);
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_returns"), 5, "a row for each stock, replaced");
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_returns WHERE year_end = '2026-12-06'"), 5);
  });

  test("Schwab isn't asked about a stock that no longer trades, and its prices stay", async () => {
    db.sqlite.exec(`INSERT INTO delisted_stocks (ticker, cik) VALUES ('T01', 1); INSERT INTO weekly_prices VALUES ('T01', '2024-01-01', 12)`);
    await signIn();
    await runUntilDone(SATURDAY);
    assert.deepEqual(db.sqlite.prepare("SELECT period, close FROM weekly_prices WHERE ticker = 'T01'").all().map((row) => ({ ...row })),
                     [{ period: "2024-01-01", close: 12 }]);
    assert.equal(count("SELECT COUNT(*) AS n FROM weekly_prices_asked WHERE ticker = 'T01'"), 0);
  });

  test("a week later only the new week is written", async () => {
    await signIn();
    await runUntilDone(SATURDAY);
    db.log.length = 0;
    await signIn(A_WEEK_LATER);                                           // (signing in again: another seven days)
    await runUntilDone(A_WEEK_LATER);

    const written = db.log.filter((entry) => /INSERT OR REPLACE INTO (weekly|monthly)_prices \(/.test(entry.sql));
    assert.ok(written.length > 0);
    for (const entry of written) {
      if (entry.sql.includes("weekly_prices")) assert.equal(JSON.parse(entry.params[1]).length, 1, "only the new week");
    }
    const weekly = db.sqlite.prepare("SELECT MIN(period) AS first, MAX(period) AS last, COUNT(*) AS n FROM weekly_prices WHERE ticker = 'T01'").get();
    assert.deepEqual({ ...weekly }, { first: FIRST_WEEK, last: "2026-11-30", n: 418 });
    const monthly = db.sqlite.prepare("SELECT MIN(period) AS first FROM monthly_prices WHERE ticker = 'T01'").get();
    assert.equal(monthly.first, "2024-11-01", "two years of months");
    assert.equal(db.sqlite.prepare("SELECT last_seen FROM stock_dividend_history WHERE ticker = 'T01'").get().last_seen, "2026-12-12");
  });

  test("without a sign-in, or when it has run out, it says so once and waits", async () => {
    assert.match((await runBatch(env, SATURDAY)).result, /not signed in/);
    await runBatch(env, SATURDAY);
    assert.equal(count("SELECT COUNT(*) AS n FROM cloud_runs"), 1, "the same problem is written down once");

    await signIn();
    await runUntilDone(SATURDAY);
    const expired = await runBatch(env, NINE_DAYS_LATER);
    assert.equal(expired.what, "problem");
    assert.match(expired.result, /sign in again/);
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_dividends"), 5, "what it had is still there");
  });

  test("when Schwab says too many requests, the run stops and a later one finishes", async () => {
    await signIn();
    assert.equal((await runBatch(env, SATURDAY)).what, "dividends");
    let asked = 0;
    schwab.behavior.failWith = (_, path) => (path.endsWith("pricehistory") && ++asked === 3 ? 429 : null);
    const first = await runBatch(env, SATURDAY);
    assert.equal(first.what, "weekly prices");
    assert.match(first.result, /too many requests/);
    assert.ok(count("SELECT COUNT(*) AS n FROM weekly_prices_asked") < 5, "it stopped early");
    schwab.behavior.failWith = () => null;
    await runUntilDone(SATURDAY);
    assert.equal(count("SELECT COUNT(*) AS n FROM weekly_prices_asked"), 5);
    assert.equal(count("SELECT COUNT(*) AS n FROM monthly_prices_asked"), 5);
  });

  test("a run that is going keeps another out", async () => {
    await signIn();
    db.sqlite.prepare("INSERT OR REPLACE INTO cloud_settings VALUES ('lock', ?)").run(String(Math.floor(SATURDAY.getTime() / SECONDS) + 100));
    const busy = await runBatch(env, SATURDAY);
    assert.equal(busy.busy, true);
    assert.match(busy.result, /still going/);
  });
});

describe("a day's update", () => {
  beforeEach(() => makeEnv());

  test("the cron trigger starts one update a day, and the page's button another", async () => {
    await worker.scheduled({}, env);
    await worker.scheduled({}, env);          // (a trigger that comes twice)
    assert.deepEqual(env.UPDATER.started, ["daily-2026-12-05"]);

    const cookie = (await loginCookie(env, clockNow.getTime())).split(";")[0];
    const answer = await worker.fetch(new Request("https://updater.example/run", { method: "POST", headers: { Cookie: cookie } }), env);
    assert.match(await answer.text(), /update has started/);
    assert.equal(env.UPDATER.started.length, 2);
    assert.match(env.UPDATER.started[1], /^manual-/);
  });

  test("it goes on, batch after batch, until everything is up to date, and writes down one line", async () => {
    await signIn();
    const step = makeStep();
    const day = await runDay(env, step, () => clockNow);
    assert.deepEqual(day.saved, { dividends: 5, "weekly prices": 5, "monthly prices": 5, "stock returns": 5 });
    assert.equal(day.ended, "up to date");
    assert.equal(step.sleeps.length, 0);
    const lines = db.sqlite.prepare("SELECT what, result FROM cloud_runs").all();
    assert.equal(lines.length, 1);
    assert.match(lines[0].result, /weekly prices: 5; monthly prices: 5; stock returns: 5/);
    assert.match(lines[0].result, /Treasury par yields: \d+ yields/);
    assert.match(lines[0].result, /TBA prices \(FINRA\): skipped: set FINRA_CLIENT_ID and FINRA_CLIENT_SECRET/);

    const again = await runDay(env, makeStep(), () => clockNow);      // (the next morning, with nothing new: a line of its own)
    assert.equal(again.ended, "up to date");
    assert.equal(count("SELECT COUNT(*) AS n FROM cloud_runs"), 2);
  });

  test("it waits when Schwab says too many requests, and then finishes", async () => {
    await signIn();
    let asked = 0;
    schwab.behavior.failWith = (_, path) => (path.endsWith("pricehistory") && ++asked === 3 ? 429 : null);
    const step = makeStep();
    const day = await runDay(env, step, () => clockNow);
    assert.ok(step.sleeps.some((name) => name.startsWith("slow down")));
    assert.equal(day.ended, "up to date");
    assert.equal(count("SELECT COUNT(*) AS n FROM monthly_prices_asked"), 5);
  });

  test("it stops, and says why once, when the sign-in is needed; and it gives up on a Schwab that answers nothing", async () => {
    const day = await runDay(env, makeStep(), () => clockNow);
    assert.match(day.ended, /sign in again/);
    assert.equal(count("SELECT COUNT(*) AS n FROM cloud_runs WHERE what = 'problem'"), 1, "the problem is written down once");
    await runDay(env, makeStep(), () => clockNow);
    assert.equal(count("SELECT COUNT(*) AS n FROM cloud_runs WHERE what = 'problem'"), 1, "and not again");

    await signIn();
    await runBatch(env, SATURDAY);                                       // (the dividends)
    schwab.behavior.failWith = (_, path) => (path.endsWith("pricehistory") ? 500 : null);
    const stuck = await runDay(env, makeStep(), () => clockNow);
    assert.match(stuck.ended, /gave nothing/);
    assert.equal(count("SELECT COUNT(*) AS n FROM weekly_prices_asked"), 0, "nothing was saved for a stock Schwab failed on");
  });
});

describe("what FMP says of each stock", () => {
  const DAY = 24 * 60 * 60 * SECONDS;
  const daysAfter = (days) => new Date(NINE_DAYS_LATER.getTime() + days * DAY);
  const askedOn = (day) => db.sqlite.prepare("SELECT ticker FROM fmp_asked WHERE asked = ? ORDER BY ticker").all(day).map((row) => row.ticker);
  const row = (sql, ...params) => ({ ...db.sqlite.prepare(sql).get(...params) });
  beforeEach(() => makeEnv({ FMP_API_KEY: FMP_KEY, FMP_SECONDS_BETWEEN_STOCKS: "0" }));

  test("the first time every stock is asked about, and each answer is kept in its table", async () => {
    const batch = await runFmpBatch(env, NINE_DAYS_LATER);
    assert.equal(batch.what, "FMP");
    assert.equal(batch.saved, 5, "every stock but the Canadian one");
    assert.deepEqual(askedOn("2026-12-14"), ["BRK.B", "NOPRICES", "T01", "T02", "T03"]);
    assert.equal(count("SELECT COUNT(*) AS n FROM analyst_estimates"), 6, "2026 and 2027 (not 2025) for each of three stocks");
    assert.deepEqual(row("SELECT * FROM analyst_estimates WHERE ticker = 'T01' AND fiscal_year_end = '2026-12-31'"),
                     { ticker: "T01", asked: "2026-12-14", fiscal_year_end: "2026-12-31", eps_analysts: 6, revenue_analysts: 5, eps_average: 2,
                       eps_low: 1, eps_high: 3, revenue_average: 1e9 });
    assert.deepEqual(row("SELECT firms, buy, hold, sell, other FROM analyst_ratings WHERE ticker = 'T01'"),
                     { firms: 3, buy: 1, hold: 1, sell: 1, other: 0 }, "Firm A by its latest, Buy; Firm D's is over a year old");
    assert.deepEqual(row("SELECT asked, consensus, median, high, low FROM price_targets WHERE ticker = 'T02'"),
                     { asked: "2026-12-14", consensus: 120, median: 118, high: 150, low: 90 });
    assert.deepEqual(row("SELECT * FROM price_target_summaries WHERE ticker = 'T02'"),
                     { ticker: "T02", asked: "2026-12-14", last_month_count: 0, last_month_average: null, last_quarter_count: 2,
                       last_quarter_average: 100, last_year_count: 5, last_year_average: 110.5, all_time_count: 9, all_time_average: 125 },
                     "no average where there were no targets (FMP says 0)");
    assert.deepEqual(row("SELECT date, eps_actual, eps_estimated FROM earnings_reports WHERE ticker = 'T03' ORDER BY date LIMIT 1"),
                     { date: "2026-11-05", eps_actual: 0.8, eps_estimated: 0.75 });
    assert.equal(row("SELECT eps_actual FROM earnings_reports WHERE ticker = 'T03' AND date = '2027-02-10'").eps_actual, null, "a report to come");
    assert.deepEqual(row("SELECT date, reported_currency, total_debt, lease_obligations, total_equity FROM balance_sheets WHERE ticker = 'T01'"),
                     { date: "2026-09-30", reported_currency: "USD", total_debt: 5e8, lease_obligations: 1e8, total_equity: 9e8 });
    assert.deepEqual(row("SELECT asked, company_name, sector, industry, is_actively_trading FROM stock_profiles WHERE ticker = 'T01'"),
                     { asked: "2026-12-14", company_name: "T01 Inc.", sector: "Industrials", industry: "Industrial - Machinery", is_actively_trading: 1 });
    assert.deepEqual(row("SELECT firms, buy FROM analyst_ratings WHERE ticker = 'NOPRICES'"), { firms: 0, buy: 0 });
    for (const table of ["analyst_estimates", "price_targets", "price_target_summaries", "earnings_reports", "balance_sheets", "stock_profiles"]) {
      assert.equal(count(`SELECT COUNT(*) AS n FROM ${table} WHERE ticker IN ('NOPRICES', 'BRK.B')`), 0, table);
    }
    assert.match(row("SELECT note FROM fmp_asked WHERE ticker = 'BRK.B'").note, /^estimates: FMP: Premium Query Parameter/, "asked as BRK-B, and refused");
    assert.equal((await runFmpBatch(env, NINE_DAYS_LATER)).what, "nothing", "and not again that day");
  });

  test("schema.sql makes the same tables as fmp.js does", () => {
    for (const asked of ASKED_OF_EACH_STOCK) {
      const fresh = fakeD1(":memory:");
      fresh.sqlite.exec(createTableSql(asked));
      const columns = (database) => database.sqlite.prepare(`PRAGMA table_info(${asked.table})`).all().map((column) => [column.name, column.type, column.pk]);
      assert.deepEqual(columns(db), columns(fresh), asked.table);
    }
  });

  test("after that, a share a day, the stocks asked longest ago, so that each is asked once in 28 days; a new stock the day it is seen, as one of the share", async () => {
    await runFmpBatch(env, NINE_DAYS_LATER);
    const share = Math.ceil(5 / FMP_CYCLE_DAYS);                      // (1: there are only five stocks)
    assert.equal((await runFmpBatch(env, daysAfter(1))).saved, share);
    assert.deepEqual(askedOn("2026-12-15"), ["BRK.B"]);
    assert.equal((await runFmpBatch(env, daysAfter(1))).what, "nothing", "the day's share is done");
    await runFmpBatch(env, daysAfter(2));
    assert.deepEqual(askedOn("2026-12-16"), ["NOPRICES"]);

    db.sqlite.prepare("INSERT INTO ticker_industry VALUES ('NEW', 'Industry')").run();
    await runFmpBatch(env, daysAfter(3));
    await runFmpBatch(env, daysAfter(3));
    assert.deepEqual(askedOn("2026-12-17"), ["NEW"], "(in place of one of the day's share)");
    await runFmpBatch(env, daysAfter(4));
    assert.deepEqual(askedOn("2026-12-18"), ["T01"]);
    assert.equal(count("SELECT COUNT(*) AS n FROM analyst_estimates WHERE ticker = 'T01'"), 4, "each time's estimates are kept");
    assert.equal(count("SELECT COUNT(*) AS n FROM price_targets WHERE ticker = 'T01'"), 2, "and price targets");
    assert.equal(count("SELECT COUNT(*) AS n FROM earnings_reports WHERE ticker = 'T01'"), 2, "a report is kept by its own day");
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_profiles WHERE ticker = 'T01'"), 1, "a profile is replaced");
  });

  test("in a day's update, a line says how it went", async () => {
    clockNow = NINE_DAYS_LATER;
    const day = await runDay(env, makeStep(), () => clockNow);
    assert.equal(day.fmp, "5 stocks, up to date");
    assert.match(row("SELECT result FROM cloud_runs WHERE what = 'daily update'").result, /FMP: 5 stocks, up to date/);
    clockNow = daysAfter(1);
    assert.equal((await runDay(env, makeStep(), () => clockNow)).fmp, "1 stocks, up to date");
  });

  test("without the key it is skipped; a wrong key is a problem that does not show the key", async () => {
    makeEnv();
    clockNow = NINE_DAYS_LATER;
    assert.match((await runDay(env, makeStep(), () => clockNow)).fmp, /skipped: set FMP_API_KEY/);
    makeEnv({ FMP_API_KEY: "a-wrong-key", FMP_SECONDS_BETWEEN_STOCKS: "0" });
    clockNow = NINE_DAYS_LATER;
    const day = await runDay(env, makeStep(), () => clockNow);
    assert.match(day.fmp, /FAILED: FMP refused the key/);
    assert.ok(!day.fmp.includes("a-wrong-key"));
    assert.equal(count("SELECT COUNT(*) AS n FROM fmp_asked"), 0);
  });

  test("it waits when FMP says too many requests, and then finishes; a stock it stopped in the middle of is asked again", async () => {
    clockNow = NINE_DAYS_LATER;
    let asked = 0;
    globalThis.fetch = (url, options) => {
      if (String(url).startsWith("https://financialmodelingprep.com") && ++asked === 9) return Promise.resolve(new Response("{}", { status: 429 }));
      return String(url).startsWith("https://api.schwabapi.com") ? schwab.fetch(url, options) : market.fetch(url, options);
    };
    const step = makeStep();
    const day = await runDay(env, step, () => clockNow);
    assert.ok(step.sleeps.some((name) => name.startsWith("FMP: slow down")));
    assert.equal(day.fmp, "5 stocks, up to date");
    assert.equal(count("SELECT COUNT(*) AS n FROM fmp_asked"), 5);
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_profiles"), 3, "every stock FMP covers has all seven");
  });

  test("the names of ratings, and of stocks with classes of shares", () => {
    const grades = [["Strong Buy", "2026-12-01"], ["Sector Perform", "2026-12-01"], ["Reduce", "2026-12-01"], ["Speculative Hold", "2026-12-01"]]
      .map(([newGrade, date], index) => ({ gradingCompany: `Firm ${index}`, newGrade, date }));
    assert.deepEqual(ratingCounts(grades, "2026-12-14"), { firms: 4, buy: 1, hold: 1, sell: 1, other: 1 });
    assert.deepEqual(ratingCounts(grades, "2026-11-30"), { firms: 0, buy: 0, hold: 0, sell: 0, other: 0 }, "(none yet that day)");
    assert.equal(fmpSymbol("BRK.B"), "BRK-B");
    assert.equal(fmpSymbol("AAPL"), "AAPL");
  });

  test("the page says how the asking stands", async () => {
    assert.deepEqual({ ...(await summary(env, NINE_DAYS_LATER)).fmp }, { stocks: 5, never: 5, today: 0, oldest: null, share: 1 });
    await runFmpBatch(env, NINE_DAYS_LATER);
    const status = await summary(env, daysAfter(1));
    assert.deepEqual({ ...status.fmp }, { stocks: 5, never: 0, today: 0, oldest: "2026-12-14", share: 1 });
    assert.ok(status.coverage.some((kind) => kind.key === "fmp" && kind.rows === 6 && kind.last === "2026-12-14"));
  });
});
