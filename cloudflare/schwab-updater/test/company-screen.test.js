// The month's company-screen (src/company-screen.js), with a stand-in for the container.

import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";

import { handleApi } from "../src/api.js";
import { saveMonthsScreen, saveScreen, screenOfMonth, startScreenIfNeeded } from "../src/company-screen.js";
import { SCREEN_FEWEST_STOCKS, SCREEN_LOOKS } from "../src/config.js";
import { signInWithCode } from "../src/schwab.js";
import { fakeD1, fakeSchwab } from "./fakes.js";

const NOW = new Date("2027-01-02T12:00:00Z");
const clock = () => NOW;
const SCREEN = {
  columns: [{ name: "ticker", type: "TEXT" }, { name: "price/earnings", type: "REAL" }, { name: 'odd "name"', type: "INTEGER" }],
  rows: Array.from({ length: SCREEN_FEWEST_STOCKS }, (_, i) => [`T${i}`, i % 2 ? null : 12.0, i]),
};

/** A Worker's environment, whose container gives these states, one each time it is asked (the last one again and again). */
async function setup(states, { signedIn = true } = {}) {
  const asked = { starts: [], stops: 0 };
  const container = {
    start: async (environment) => {
      asked.starts.push(environment);
      return true;
    },
    state: async () => (states.length > 1 ? states.shift() : states[0]),
    result: async (path) => {
      assert.equal(path, "/screen");
      return JSON.stringify(SCREEN);
    },
    stop: async () => {
      asked.stops++;
    },
  };
  const env = {
    DB: fakeD1(), SCREENS_DB: fakeD1(), SCREEN_CONTAINER: { getByName: () => container },
    SEC_USER_AGENT: "someone", WORKER_URL: "https://worker.test", DATABASE_KEY: "database-key", SCHWAB_CLIENT_ID: "the-id", SCHWAB_CLIENT_SECRET: "the-secret",
  };
  env.SCREENS_DB.sqlite.exec("DROP TABLE cloud_settings");
  env.SCREENS_DB.sqlite.exec(readFileSync(new URL("../screens-schema.sql", import.meta.url), "utf8"));
  const schwab = fakeSchwab();
  globalThis.fetch = schwab.fetch;
  if (signedIn) await signInWithCode(env, "good-code@", "https://callback.test", NOW.getTime() / 1000);
  const step = { do: async (name, work) => work(), sleep: async () => {} };
  const logged = () => env.DB.sqlite.prepare("SELECT what, result FROM cloud_runs").all().map((row) => `${row.what}: ${row.result}`);
  return { env, step, asked, logged };
}

test("the month's screen is made in the container and saved as a table of its own", async () => {
  const { env, step, asked, logged } = await setup([{ state: "starting" }, { state: "working" }, { state: "done", stocks: SCREEN_FEWEST_STOCKS }]);
  assert.equal(await saveMonthsScreen(env, step, { clock }), "saved the screen of 3,000 stocks");
  const rows = env.SCREENS_DB.sqlite.prepare('SELECT * FROM "screen 2027-01-02" LIMIT 2').all().map((row) => ({ ...row }));
  assert.deepEqual(rows, [{ ticker: "T0", "price/earnings": 12, 'odd "name"': 0 }, { ticker: "T1", "price/earnings": null, 'odd "name"': 1 }]);
  assert.equal(env.SCREENS_DB.sqlite.prepare('SELECT COUNT(*) AS n FROM "screen 2027-01-02"').get().n, SCREEN_FEWEST_STOCKS);
  assert.equal(asked.stops, 1);
  assert.deepEqual(logged(), ["company screen: saved the screen of 3,000 stocks"]);
});

test("the container is given an access token, and never the sign-in itself", async () => {
  const { env, step, asked } = await setup([{ state: "done", stocks: SCREEN_FEWEST_STOCKS }]);
  env.SCHWAB_SIGN_IN_KEY = "sign-in-key";
  await saveMonthsScreen(env, step, { clock });
  assert.deepEqual(Object.keys(asked.starts[0]).sort(), ["DATABASE_KEY", "DATABASE_URL", "SCHWAB_ACCESS_EXPIRES", "SCHWAB_ACCESS_TOKEN", "SEC_USER_AGENT"]);
  assert.equal(asked.starts[0].SCHWAB_ACCESS_TOKEN, "access-1");
  const given = JSON.stringify(asked.starts);
  for (const secret of ["the-refresh-token", "sign-in-key", "the-secret"]) assert.ok(!given.includes(secret), secret);
});

test("one a month: a second is not made", async () => {
  const { env, step, asked } = await setup([{ state: "done", stocks: SCREEN_FEWEST_STOCKS }]);
  await saveMonthsScreen(env, step, { clock });
  assert.equal(await saveMonthsScreen(env, step, { clock: () => new Date("2027-01-31T12:00:00Z") }), "there is one: screen 2027-01-02");
  assert.equal(asked.starts.length, 1);
  assert.equal(await screenOfMonth(env.SCREENS_DB, "2027-02-01"), null);
  assert.equal(await screenOfMonth(env.SCREENS_DB, "2028-01-05"), null);

  const later = { again: true, clock: () => new Date("2027-01-05T12:00:00Z") };
  assert.equal(await saveMonthsScreen(env, step, later), "saved the screen of 3,000 stocks");             // (unless it is asked for)
  assert.equal(env.SCREENS_DB.sqlite.prepare("SELECT COUNT(*) AS n FROM sqlite_master WHERE name LIKE 'screen %'").get().n, 2);

  const created = [];
  env.COMPANY_SCREEN = { create: async ({ id }) => created.push(id) };
  assert.equal(await startScreenIfNeeded(env, NOW), "there is one: screen 2027-01-02");
  assert.equal(await startScreenIfNeeded(env, new Date("2027-02-01T12:00:00Z")), "started");
  assert.deepEqual(created, ["company-screen-2027-02-01T12-00-00-000Z"]);
});

test("a screen that fails is tried once more, and then said in the log", async () => {
  const { env, step, asked, logged } = await setup([{ state: "failed", error: "the SEC said no" }]);
  await saveMonthsScreen(env, step, { clock });
  assert.equal(asked.starts.length, 2);
  assert.equal(asked.stops, 2);
  assert.deepEqual(logged(), ["company screen: FAILED: the SEC said no"]);
  assert.equal(await screenOfMonth(env.SCREENS_DB, "2027-01-02"), null);
});

test("a container that stops, never finishes, or misses most of the stocks", async () => {
  for (const [state, said] of [[{ state: "stopped", error: "exit code 1" }, /stopped before it had finished \(exit code 1\)/], [{ state: "working" }, /took too long/],
                               [{ state: "done", stocks: 12 }, /only 12 stocks/]]) {
    const { env, step } = await setup([state]);
    assert.match(await saveMonthsScreen(env, step, { clock }), said);
    assert.equal(await screenOfMonth(env.SCREENS_DB, "2027-01-02"), null);
  }
  assert.ok(SCREEN_LOOKS > 1);
});

test("without a sign-in to Schwab, or a secret, no container is started", async () => {
  const signedOut = await setup([{ state: "working" }], { signedIn: false });
  assert.equal(await saveMonthsScreen(signedOut.env, signedOut.step, { clock }), "FAILED: not signed in to Schwab");
  const noSecret = await setup([{ state: "working" }]);
  delete noSecret.env.SEC_USER_AGENT;
  assert.equal(await saveMonthsScreen(noSecret.env, noSecret.step, { clock }), "skipped, not set: SEC_USER_AGENT");
  assert.equal(signedOut.asked.starts.length + noSecret.asked.starts.length, 0);
});

test("saving a day's screen again replaces it, and a bad one changes nothing", async () => {
  const { env } = await setup([{ state: "working" }]);
  await saveScreen(env.SCREENS_DB, "2027-01-02", SCREEN);
  await saveScreen(env.SCREENS_DB, "2027-01-02", { columns: SCREEN.columns, rows: SCREEN.rows.slice(0, 5) });
  const count = () => env.SCREENS_DB.sqlite.prepare('SELECT COUNT(*) AS n FROM "screen 2027-01-02"').get().n;
  assert.equal(count(), 5);
  await assert.rejects(saveScreen(env.SCREENS_DB, "2027-01-02", { columns: [{ name: "x", type: "TEXT); DROP TABLE y; --" }], rows: [] }), /has the type/);
  await assert.rejects(saveScreen(env.SCREENS_DB, "2027-01-02", { columns: [SCREEN.columns[0], SCREEN.columns[0]], rows: [] }), /duplicate column/);
  assert.equal(count(), 5);
});

test("the API serves the saved screens", async () => {
  const { env } = await setup([{ state: "working" }]);
  await saveScreen(env.SCREENS_DB, "2027-01-02", SCREEN);
  const request = new Request("https://worker.test/api/query", {
    method: "POST", headers: { Authorization: "Bearer database-key" },
    body: JSON.stringify({ sql: "SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE ?", params: ["screen %"], database: "screens" }),
  });
  const answer = await (await handleApi(request, env, new URL(request.url))).json();
  assert.deepEqual(answer.rows, [["screen 2027-01-02"]]);
  assert.equal(answer.version, "1");
});
