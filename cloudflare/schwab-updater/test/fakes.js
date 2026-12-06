// A stand-in for D1 (made of Node's own SQLite) and for Schwab, so that the Worker can be tried without Cloudflare or a Schwab account.

import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

import { addDays, addMonths, dayOfMilliseconds, periodOf } from "../src/dates.js";

const SCHEMA = readFileSync(new URL("../schema.sql", import.meta.url), "utf8");
const MILLISECONDS_PER_HOUR = 60 * 60 * 1000;
const CANDLE_HOUR_UTC = 5;      // Schwab's candles are at midnight in New York, which is 5 or 4 in the morning in UTC

/** D1's way of asking (prepare, bind, run, all, first, batch) over a SQLite database. `log` collects the SQL of every statement run. */
export function fakeD1() {
  const sqlite = new DatabaseSync(":memory:");
  sqlite.exec(SCHEMA);
  const log = [];
  function statement(sql) {
    return {
      params: [],
      bind(...params) {
        this.params = params;
        return this;
      },
      async all() {
        log.push({ sql, params: this.params });
        return { results: sqlite.prepare(sql).all(...this.params) };
      },
      async first() {
        log.push({ sql, params: this.params });
        return sqlite.prepare(sql).get(...this.params) ?? null;
      },
      async run() {
        log.push({ sql, params: this.params });
        return { meta: { changes: Number(sqlite.prepare(sql).run(...this.params).changes) } };
      },
    };
  }
  return {
    sqlite,
    log,
    prepare: statement,
    async batch(statements) {      // (all or nothing, as D1's is)
      sqlite.exec("BEGIN");
      try {
        for (const one of statements) await one.run();
        sqlite.exec("COMMIT");
      } catch (error) {
        sqlite.exec("ROLLBACK");
        throw error;
      }
    },
  };
}

function dividendFor(ticker) {
  return ticker.startsWith("T0") ? { dividendAmount: 1.2, dividendFreq: 4, dividendDate: "2027-01-05T00:00:00.000+00:00" } : { dividendAmount: 0, dividendFreq: 0 };
}

/** The candles Schwab would give for the dates asked: one at the start of each week or month. */
function candles(ticker, frequency, startMs, endMs) {
  const rows = [];
  let day = periodOf(frequency, dayOfMilliseconds(startMs));
  if (Date.parse(day + "T00:00:00Z") < startMs) day = frequency === "weekly" ? addDays(day, 7) : addMonths(day, 1);
  for (; Date.parse(day + "T00:00:00Z") <= endMs; day = frequency === "weekly" ? addDays(day, 7) : addMonths(day, 1)) {
    const datetime = Date.parse(day + "T00:00:00Z") + CANDLE_HOUR_UTC * MILLISECONDS_PER_HOUR;
    rows.push({ datetime, close: 100 + (ticker.charCodeAt(0) % 10) + (datetime / 1e10) % 7, open: 1, high: 1, low: 1, volume: 1 });
  }
  return rows;
}

/** A fake Schwab. `requests` collects what was asked; `failWith` (a function of the request count and URL, giving a status or null) makes it fail. */
export function fakeSchwab({ clientId = "the-id", clientSecret = "the-secret" } = {}) {
  const requests = [];
  const behavior = { failWith: () => null, issued: 0 };
  async function fetchFake(url, options = {}) {
    const address = new URL(url);
    requests.push({ path: address.pathname, params: Object.fromEntries(address.searchParams), headers: options.headers || {}, body: options.body });
    const failure = behavior.failWith(requests.length, address.pathname);
    if (failure) return new Response(JSON.stringify({ message: "failed on purpose" }), { status: failure });

    if (address.pathname === "/v1/oauth/token") {
      const expected = "Basic " + btoa(`${clientId}:${clientSecret}`);
      if (options.headers.Authorization !== expected) return new Response('{"error":"invalid_client"}', { status: 401 });
      behavior.issued++;
      const form = new URLSearchParams(options.body);
      const grant = form.get("grant_type");
      if (grant === "authorization_code" && form.get("code") !== "good-code@") return new Response('{"error":"invalid_grant"}', { status: 400 });
      return Response.json({ access_token: `access-${behavior.issued}`, refresh_token: "the-refresh-token", expires_in: 1800 });
    }
    if (!(options.headers.Authorization || "").startsWith("Bearer access-")) return new Response('{"message":"no"}', { status: 401 });
    if (address.pathname === "/marketdata/v1/pricehistory") {
      const { symbol, frequencyType, startDate, endDate } = Object.fromEntries(address.searchParams);
      if (symbol === "NOPRICES") return Response.json({ symbol, empty: true, candles: [] });
      return Response.json({ symbol, empty: false, candles: candles(symbol, frequencyType, Number(startDate), Number(endDate)) });
    }
    if (address.pathname === "/marketdata/v1/instruments") {
      const symbols = address.searchParams.get("symbol").split(",");
      return Response.json({ instruments: symbols.map((symbol) => ({ symbol, fundamental: dividendFor(symbol) })) });
    }
    return new Response("{}", { status: 404 });
  }
  return { fetch: fetchFake, requests, behavior };
}
