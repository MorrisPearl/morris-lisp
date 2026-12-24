// The daily update of insiders' purchases (src/insider-purchases.js), with a stand-in for the container that reads them.

import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";

import { handleApi } from "../src/api.js";
import { INSIDER_LOOKS } from "../src/config.js";
import { savePart, updateInsiderPurchases } from "../src/insider-purchases.js";
import { fakeD1 } from "./fakes.js";

const clock = () => new Date("2026-12-25T11:00:00Z");
const COLUMNS = ["accession", "line", "filed", "traded", "cik", "company", "ticker", "insider_cik", "insider", "role", "title", "owners", "security", "shares",
                 "price", "owned_after", "planned", "footnotes"];

function purchase(accession, filed, line = 0) {
  return [accession, line, filed, filed, 100, "Acme \"A\" Corp", "ACME", 1, "Lee Pat", "officer", "CEO", "Lee Pat", "Common Stock", 1000, 20.5, null, 0, "An average price."];
}

const blocks = (...lists) => lists.map((rows) => JSON.stringify(rows));

function quarterPart(quarter, first, after, ...lists) {
  return { quarter, first, after, last_filed: first, columns: COLUMNS, count: lists.flat().length, blocks: blocks(...lists) };
}

function formsPart(forms, rows, unreadable = []) {
  return { forms, unreadable, columns: COLUMNS, count: rows.length, blocks: blocks(rows) };
}

const THIRD_QUARTER = quarterPart("2026Q3", "2026-07-01", "2026-10-01", [purchase("Q-1", "2026-07-02"), purchase("Q-1", "2026-07-02", 1)], [purchase("Q-2", "2026-09-30")]);
const TWO_FORMS = formsPart([["F-1", "2026-10-01"], ["F-2", "2026-12-24"]], [purchase("F-1", "2026-10-01")], ["F-2"]);

/** A Worker's environment. Each of `containers` is what one container does, from its start to its stop: the states it gives, one each time it is asked (the last
 *  one again and again), and its parts. */
function setup(...containers) {
  const asked = { starts: [], stops: 0 };
  let running = null;
  const container = {
    start: async (environment) => {
      asked.starts.push(environment);
      running = containers.length > 1 ? containers.shift() : containers[0];
      return true;
    },
    state: async () => (running.states.length > 1 ? running.states.shift() : running.states[0]),
    result: async (path) => JSON.stringify(running.parts[Number(path.replace("/parts/", ""))]),
    stop: async () => {
      asked.stops++;
    },
  };
  const env = {
    DB: fakeD1(), INSIDERS_DB: fakeD1(), INSIDER_CONTAINER: { getByName: () => container },
    SEC_USER_AGENT: "someone", FMP_API_KEY: "fmp-key", WORKER_URL: "https://worker.test", DATABASE_KEY: "database-key", SCHWAB_SIGN_IN_KEY: "sign-in-key",
  };
  env.INSIDERS_DB.sqlite.exec(readFileSync(new URL("../insiders-schema.sql", import.meta.url), "utf8"));
  const step = { do: async (name, work) => work(), sleep: async () => {} };
  const rows = (sql) => env.INSIDERS_DB.sqlite.prepare(sql).all().map((row) => Object.values(row));
  const logged = () => env.DB.sqlite.prepare("SELECT what, result FROM cloud_runs").all().map((row) => `${row.what}: ${row.result}`);
  return { env, step, asked, rows, logged };
}

test("each part is saved as it comes, and the log says what there was", async () => {
  const states = [{ state: "starting" }, { state: "working" }, { state: "working", parts: 1 }, { state: "done", parts: 2 }];
  const { env, step, asked, rows, logged } = setup({ states, parts: [THIRD_QUARTER, TWO_FORMS] });
  const line = "saved 4 purchases, from 1 quarter and 2 forms (1 form could not be read)";
  assert.equal(await updateInsiderPurchases(env, step, { clock }), line);
  assert.deepEqual(logged(), [`insider purchases: ${line}`]);
  assert.deepEqual(rows("SELECT accession, line FROM insider_purchases ORDER BY 1, 2"), [["F-1", 0], ["Q-1", 0], ["Q-1", 1], ["Q-2", 0]]);
  assert.deepEqual(rows("SELECT * FROM insider_purchases WHERE accession = 'F-1'"), [purchase("F-1", "2026-10-01")]);
  assert.deepEqual(rows("SELECT * FROM insider_quarters"), [["2026Q3", 3, "2026-07-01"]]);
  assert.deepEqual(rows("SELECT * FROM insider_forms_read ORDER BY 1"), [["F-1", "2026-10-01"], ["F-2", "2026-12-24"]]);
  assert.deepEqual(rows("SELECT value FROM cloud_settings WHERE key = 'data_version'"), [["2"]]);
  assert.equal(asked.stops, 1);
});

test("the container is given what it needs to read, and nothing that signs in to Schwab", async () => {
  const { env, step, asked } = setup({ states: [{ state: "done" }], parts: [] });
  assert.equal(await updateInsiderPurchases(env, step, { clock }), "nothing new");
  assert.deepEqual(asked.starts, [{ SEC_USER_AGENT: "someone", FMP_API_KEY: "fmp-key", DATABASE_URL: "https://worker.test", DATABASE_KEY: "database-key" }]);
});

test("a container that fails halfway: what it had is saved, and a second one goes on from there", async () => {
  const first = { states: [{ state: "failed", error: "the SEC said no", parts: 1 }], parts: [THIRD_QUARTER] };
  const { env, step, asked, rows } = setup(first, { states: [{ state: "done", parts: 1 }], parts: [TWO_FORMS] });
  assert.equal(await updateInsiderPurchases(env, step, { clock }), "saved 4 purchases, from 1 quarter and 2 forms (1 form could not be read)");
  assert.deepEqual(rows("SELECT COUNT(*) FROM insider_purchases"), [[4]]);
  assert.equal(asked.starts.length, 2);
  assert.equal(asked.stops, 2);
});

test("what went wrong is in the log", async () => {
  for (const [state, line] of [[{ state: "failed", error: "the SEC said no", parts: 1 }, /^FAILED: the SEC said no \(but saved 6 purchases, from 2 quarters\)$/],
                               [{ state: "stopped", error: "exit code 1" }, /^FAILED: the container stopped before it had finished \(exit code 1\)/],
                               [{ state: "working" }, /^FAILED: the container took too long$/]]) {
    const { env, step, logged } = setup({ states: [state], parts: [THIRD_QUARTER] });
    assert.match(await updateInsiderPurchases(env, step, { clock }), line);
    assert.equal(logged().length, 1);
  }
  assert.ok(INSIDER_LOOKS > 1);
  const { env, step, asked } = setup({ states: [{ state: "done" }], parts: [] });
  delete env.FMP_API_KEY;
  assert.equal(await updateInsiderPurchases(env, step, { clock }), "skipped, not set: FMP_API_KEY");
  assert.equal(asked.starts.length, 0);
});

test("a quarter's file takes the place of the forms read before it, and of no others", async () => {
  const { env, rows } = setup();
  const early = [["F-0", "2026-06-30"], ["F-1", "2026-07-01"], ["F-2", "2026-09-30"], ["F-3", "2026-10-01"]];
  await savePart(env.INSIDERS_DB, formsPart(early, early.map(([accession, filed]) => purchase(accession, filed))));
  await savePart(env.INSIDERS_DB, THIRD_QUARTER);
  await savePart(env.INSIDERS_DB, THIRD_QUARTER);              // (a step that is run again)
  assert.deepEqual(rows("SELECT DISTINCT accession FROM insider_purchases ORDER BY 1"), [["F-0"], ["F-3"], ["Q-1"], ["Q-2"]]);
  assert.deepEqual(rows("SELECT accession FROM insider_forms_read ORDER BY 1"), [["F-0"], ["F-3"]]);
});

test("a bad part changes nothing", async () => {
  const { env, rows } = setup();
  await savePart(env.INSIDERS_DB, THIRD_QUARTER);
  await assert.rejects(savePart(env.INSIDERS_DB, { ...THIRD_QUARTER, blocks: ["not JSON"] }));
  await assert.rejects(savePart(env.INSIDERS_DB, { ...THIRD_QUARTER, columns: ["accession"] }), /other columns/);
  assert.deepEqual(rows("SELECT COUNT(*) FROM insider_purchases"), [[3]]);
});

test("the API serves them", async () => {
  const { env } = setup();
  await savePart(env.INSIDERS_DB, THIRD_QUARTER);
  const request = new Request("https://worker.test/api/query", {
    method: "POST", headers: { Authorization: "Bearer database-key" },
    body: JSON.stringify({ sql: "SELECT accession, price FROM insider_purchases WHERE filed >= ?", params: ["2026-09-01"], database: "insiders" }),
  });
  const answer = await (await handleApi(request, env, new URL(request.url))).json();
  assert.deepEqual(answer, { columns: ["accession", "price"], version: "1", next: null, rows: [["Q-2", 20.5]] });
});
