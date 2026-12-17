// Run with: npm test
// The Schwab sign-in, given out to the Lisp programs: the key, the tokens, and a sign-in made on the Mac.

import assert from "node:assert/strict";
import { beforeEach, describe, test } from "node:test";

import { BATCH_TOKEN_SECONDS } from "../src/config.js";
import { makeWorker } from "../src/index.js";
import { accessToken, signInStatus } from "../src/schwab.js";
import { loginCookie } from "../src/session.js";
import { fakeD1, fakeSchwab } from "./fakes.js";

const KEY = "the-key-to-the-sign-in";
const START = Date.parse("2026-12-17T15:00:00Z") / 1000;
const MINUTE = 60;
const DAY = 24 * 60 * MINUTE;
const GOOD_SIGN_IN = { code: "good-code@", callback: "https://127.0.0.1" };

let nowSeconds;
const worker = makeWorker(() => new Date(nowSeconds * 1000));
let schwab;
let env;

beforeEach(() => {
  nowSeconds = START;
  schwab = fakeSchwab();
  globalThis.fetch = schwab.fetch;
  const started = [];
  env = {
    DB: fakeD1(), SCHWAB_SIGN_IN_KEY: KEY, DATABASE_KEY: "the-key-to-the-database", ADMIN_PASSWORD: "the-password",
    SCHWAB_CLIENT_ID: "the-id", SCHWAB_CLIENT_SECRET: "the-secret",
    UPDATER: { started, create: async ({ id }) => { started.push(id); } },
  };
});

async function ask(path, body = {}, { key = KEY, method = "POST" } = {}) {
  const headers = key === null ? {} : { Authorization: `Bearer ${key}` };
  const answer = await worker.fetch(new Request("https://updater.example" + path, { method, headers, body: method === "POST" ? JSON.stringify(body) : undefined }), env);
  const text = await answer.text();
  return { status: answer.status, text, ...JSON.parse(text) };
}

describe("the key to the sign-in", () => {
  test("nothing is given without it: not for no key, the database's key, or the page's password or cookie", async () => {
    await ask("/schwab/sign-in", GOOD_SIGN_IN);
    for (const path of ["/schwab/token", "/schwab/sign-in"]) {
      for (const key of [null, "", "the-key-to-the-sign-im", env.DATABASE_KEY, env.ADMIN_PASSWORD]) {
        const answer = await ask(path, GOOD_SIGN_IN, { key });
        assert.equal(answer.status, 401);
        assert.ok(!answer.text.includes("access-"));
      }
    }
    const cookie = (await loginCookie(env, nowSeconds * 1000)).split(";")[0];
    const withCookie = await worker.fetch(new Request("https://updater.example/schwab/token", { method: "POST", headers: { Cookie: cookie }, body: "{}" }), env);
    assert.equal(withCookie.status, 401);
  });

  test("a Worker that was given no key gives nothing, and the key does not open the database", async () => {
    assert.equal((await ask("/api/ping", {}, { method: "GET" })).status, 401);
    delete env.SCHWAB_SIGN_IN_KEY;
    assert.equal((await ask("/schwab/token")).status, 503);
    assert.equal((await ask("/schwab/token", {}, { key: "undefined" })).status, 503);
  });
});

describe("a sign-in made on the Mac", () => {
  test("its code is traded here, with the Mac's callback; the refresh token is not sent back; and an update starts", async () => {
    const answer = await ask("/schwab/sign-in", GOOD_SIGN_IN);
    assert.equal(answer.status, 200, answer.text);
    assert.equal(answer.sign_in_expires, START + 7 * DAY);
    assert.ok(!answer.text.includes("refresh"));
    const form = new URLSearchParams(schwab.requests[0].body);
    assert.equal(form.get("redirect_uri"), "https://127.0.0.1");
    assert.equal((await signInStatus(env, nowSeconds)).state, "ok");
    assert.equal(env.UPDATER.started.length, 1);
  });

  test("a bad code, or none, is refused, and the sign-in there was is kept", async () => {
    await ask("/schwab/sign-in", GOOD_SIGN_IN);
    nowSeconds += DAY;
    const bad = await ask("/schwab/sign-in", { ...GOOD_SIGN_IN, code: "wrong" });
    assert.equal(bad.status, 400);
    assert.match(bad.error, /invalid_grant/);
    assert.equal((await ask("/schwab/sign-in", {})).status, 400);
    assert.equal((await signInStatus(env, nowSeconds)).expires, START + 7 * DAY);
    assert.equal(env.UPDATER.started.length, 1);
  });
});

describe("the access token", () => {
  test("one sign-in does for both for its 7 days, and both have the same token", async () => {
    await ask("/schwab/sign-in", GOOD_SIGN_IN);
    for (let day = 0; day < 7; day++) {
      nowSeconds = START + day * DAY + MINUTE;
      const given = await ask("/schwab/token");
      assert.equal(given.status, 200, given.text);
      assert.ok(given.access_expires > nowSeconds && given.access_expires <= nowSeconds + 30 * MINUTE);
      assert.ok(!given.text.includes("the-refresh-token"));
      assert.equal(await accessToken(env, nowSeconds), given.access_token);
    }
    nowSeconds = START + 7 * DAY;
    const over = await ask("/schwab/token");
    assert.equal(over.status, 409);
    assert.match(over.error, /has run out/);
  });

  test("it is renewed only when it has run out, or when Schwab has refused it", async () => {
    await ask("/schwab/sign-in", GOOD_SIGN_IN);
    const first = await ask("/schwab/token");
    nowSeconds += 10 * MINUTE;
    assert.equal((await ask("/schwab/token")).access_token, first.access_token);
    const second = await ask("/schwab/token", { refused: first.access_token });
    assert.notEqual(second.access_token, first.access_token);
    // a program that comes later with the old one gets the new one: it is not renewed again
    assert.equal((await ask("/schwab/token", { refused: first.access_token })).access_token, second.access_token);
    nowSeconds += 30 * MINUTE;
    assert.notEqual((await ask("/schwab/token")).access_token, second.access_token);
  });

  test("a batch of the update starts with a token that lasts it, so a program that asks in the middle does not renew it", async () => {
    await ask("/schwab/sign-in", GOOD_SIGN_IN);
    nowSeconds = (await ask("/schwab/token")).access_expires - MINUTE;
    const batchToken = await accessToken(env, nowSeconds, { lasting: BATCH_TOKEN_SECONDS });
    nowSeconds += 2 * MINUTE;
    assert.equal((await ask("/schwab/token")).access_token, batchToken);
  });

  test("not signed in, a sign-in Schwab refuses, and Schwab's own trouble are told apart", async () => {
    assert.equal((await ask("/schwab/token")).status, 409);
    await ask("/schwab/sign-in", GOOD_SIGN_IN);
    nowSeconds += DAY;
    schwab.behavior.failWith = () => 400;
    const refused = await ask("/schwab/token");
    assert.equal(refused.status, 409);
    assert.match(refused.error, /refused the saved sign-in/);
    schwab.behavior.failWith = () => 503;
    assert.equal((await ask("/schwab/token")).status, 502);
    globalThis.fetch = async () => { throw new TypeError("fetch failed"); };
    assert.equal((await ask("/schwab/token")).status, 502);
  });

  test("the page says when a program last asked", async () => {
    const cookie = (await loginCookie(env, nowSeconds * 1000)).split(";")[0];
    const page = async () => (await worker.fetch(new Request("https://updater.example/", { headers: { Cookie: cookie } }), env)).text();
    assert.match(await page(), /programs have not asked for this sign-in/);
    await ask("/schwab/sign-in", GOOD_SIGN_IN);
    await ask("/schwab/token");
    assert.match(await page(), /programs last asked for this sign-in on Dec 17, 2026, 10:00/);
  });
});
