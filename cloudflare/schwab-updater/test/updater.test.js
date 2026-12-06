// Run with: node --test      (Node 22 or later: the fake database is Node's own SQLite)

import assert from "node:assert/strict";
import { beforeEach, describe, test } from "node:test";

import { addMonths, endOfPeriod, firstPeriod, lastWholePeriod, marketToday, periodOf } from "../src/dates.js";
import { makeWorker } from "../src/index.js";
import { decrypt, encrypt, signInStatus } from "../src/schwab.js";
import { isLoggedIn, loginCookie, passwordIsRight } from "../src/session.js";
import { runUpdates } from "../src/updates.js";
import { fakeD1, fakeSchwab } from "./fakes.js";

const SATURDAY = new Date("2026-12-05T15:00:00Z");           // 10:00 in New York; the last whole week began on Monday 2026-11-23
const A_WEEK_LATER = new Date("2026-12-12T15:00:00Z");
const NINE_DAYS_LATER = new Date("2026-12-14T15:00:00Z");
const SECONDS = 1000;

let clockNow = SATURDAY;
const worker = makeWorker(() => clockNow);
let db;
let schwab;
let env;

function makeEnv(extra = {}) {
  db = fakeD1();
  schwab = fakeSchwab();
  globalThis.fetch = schwab.fetch;
  for (const ticker of ["T01", "T02", "T03", "BRK.B", "NOPRICES", "CAN.TO"]) {
    db.sqlite.prepare("INSERT INTO ticker_industry VALUES (?, 'Industry')").run(ticker);
  }
  clockNow = SATURDAY;
  env = { DB: db, SCHWAB_CLIENT_ID: "the-id", SCHWAB_CLIENT_SECRET: "the-secret", ADMIN_PASSWORD: "the-password", SCHWAB_CALLS_PER_RUN: "6", ...extra };
}

/** What a Worker is given to run work after its answer: this keeps the work, so that a test can wait for it. */
function makeContext() {
  const pending = [];
  return { waitUntil: (promise) => pending.push(promise), settled: () => Promise.all(pending) };
}

/** Signs in as the page does: the password, then Schwab's callback. Returns the cookie. */
async function signIn(now = SATURDAY) {
  clockNow = now;
  const cookie = (await loginCookie(env, now.getTime())).split(";")[0];
  const context = makeContext();
  await worker.fetch(new Request("https://updater.example/schwab/start", { headers: { Cookie: cookie } }), env, context);
  const answer = await worker.fetch(new Request("https://updater.example/schwab/callback?code=good-code%40&session=x", { headers: { Cookie: cookie } }), env, context);
  assert.equal(answer.headers.get("Location"), "/?signed-in=1");
  await context.settled();       // (the first run, started by signing in)
  return cookie;
}

async function runUntilDone(now, limit = 30) {
  let runs = 0;
  while ((await runUpdates(env, now)).what !== "nothing") {
    assert.ok(++runs < limit, "it never finished");
  }
  return runs;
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
    const context = makeContext();
    const without = await worker.fetch(new Request("https://updater.example/"), env, context);
    assert.equal(without.status, 401);
    assert.match(await without.text(), /Password/);

    const cookie = (await loginCookie(env, clockNow.getTime())).split(";")[0];
    const asked = (path) => new Request("https://updater.example" + path, { headers: { Cookie: cookie } });

    // a code that arrives without the sign-in having been started here is refused
    const stranger = await worker.fetch(asked("/schwab/callback?code=good-code%40"), env, context);
    assert.match(await stranger.text(), /not started here/);
    assert.equal((await signInStatus(env, clockNow.getTime() / SECONDS)).state, "none");

    const start = await worker.fetch(asked("/schwab/start"), env, context);
    const authorize = new URL(start.headers.get("Location"));
    assert.equal(authorize.origin + authorize.pathname, "https://api.schwabapi.com/v1/oauth/authorize");
    assert.equal(authorize.searchParams.get("client_id"), "the-id");
    assert.equal(authorize.searchParams.get("redirect_uri"), "https://updater.example/schwab/callback");

    await worker.fetch(asked("/schwab/callback?code=good-code%40&session=x"), env, context);
    await context.settled();
    const status = await signInStatus(env, clockNow.getTime() / SECONDS);
    assert.equal(status.state, "ok");
    assert.ok(Math.abs(status.expires - (clockNow.getTime() / SECONDS + 7 * 24 * 3600)) < 5);
    const saved = db.sqlite.prepare("SELECT value FROM cloud_settings WHERE key = 'schwab_tokens'").get().value;
    assert.ok(!saved.includes("the-refresh-token") && !saved.includes("access-"));
    // the sign-in is good for one callback only
    const again = await worker.fetch(asked("/schwab/callback?code=good-code%40"), env, context);
    assert.match(await again.text(), /not started here/);
  });
});

describe("the updates", () => {
  beforeEach(() => makeEnv());

  test("everything gets asked for, a few stocks at a time, and nothing more once it has", async () => {
    await signIn();
    const runs = await runUntilDone(SATURDAY);
    assert.equal(runs, 2, "ten stocks to ask for (five weekly and five monthly), five to a run");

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
    assert.equal(weekly.first, "2023-11-20");
    assert.equal(weekly.last, "2026-11-23");
    assert.equal(weekly.n, 158);                                          // (the same as the Mac's database has for each stock)
    assert.equal(count("SELECT COUNT(*) AS n FROM monthly_prices WHERE ticker = 'T01'"), 25);

    // the class-of-shares symbol, as Schwab's market data wants it; and the stock that is not asked for at all
    const symbols = schwab.requests.filter((r) => r.path.endsWith("pricehistory")).map((r) => r.params.symbol);
    assert.ok(symbols.includes("BRK/B") && !symbols.includes("BRK.B") && !symbols.some((s) => s.includes("CAN")));

    // no run asked for more than it has room for, and the page says it is up to date
    assert.ok(schwab.requests.length <= (runs + 2) * 6, "it asked too often");
    assert.equal((await runUpdates(env, SATURDAY)).what, "nothing");
    const status = await (await worker.fetch(new Request("https://updater.example/status.json", { headers: { Cookie: (await loginCookie(env, clockNow.getTime())).split(";")[0] } }), env, {})).json();
    assert.equal(status.prices.weekly.asked, status.prices.weekly.stocks);
    assert.ok(status.runs.length > 0);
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
    assert.deepEqual({ ...weekly }, { first: "2023-11-27", last: "2026-11-30", n: 158 });     // (the oldest week dropped, the new one added)
    assert.equal(db.sqlite.prepare("SELECT last_seen FROM stock_dividend_history WHERE ticker = 'T01'").get().last_seen, "2026-12-12");
  });

  test("without a sign-in, or when it has run out, it says so once and waits", async () => {
    assert.match((await runUpdates(env, SATURDAY)).result, /not signed in/);
    await runUpdates(env, SATURDAY);
    assert.equal(count("SELECT COUNT(*) AS n FROM cloud_runs"), 1, "the same problem is written down once");

    await signIn();
    await runUntilDone(SATURDAY);
    const expired = await runUpdates(env, NINE_DAYS_LATER);
    assert.equal(expired.what, "problem");
    assert.match(expired.result, /sign in again/);
    assert.equal(count("SELECT COUNT(*) AS n FROM stock_dividends"), 5, "what it had is still there");
  });

  test("when Schwab says too many requests, the run stops and a later one finishes", async () => {
    await signIn();
    let asked = 0;
    schwab.behavior.failWith = (_, path) => (path.endsWith("pricehistory") && ++asked === 3 ? 429 : null);
    const first = await runUpdates(env, SATURDAY);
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
    assert.equal((await runUpdates(env, SATURDAY)).result, "another run is still going");
  });
});
