// A stand-in for D1 (made of Node's own SQLite) and for Schwab, so that the Worker can be tried without Cloudflare or a Schwab account.

import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

import { addDays, addMonths, dayOfMilliseconds, periodOf } from "../src/dates.js";

const SCHEMA = readFileSync(new URL("../schema.sql", import.meta.url), "utf8");
const MILLISECONDS_PER_HOUR = 60 * 60 * 1000;
const CANDLE_HOUR_UTC = 5;      // Schwab's candles are at midnight in New York, which is 5 or 4 in the morning in UTC

/** D1's way of asking (prepare, bind, run, all, first, raw, batch) over a SQLite database (in memory, or the file at `path`, which is not given the tables
 *  of schema.sql). `log` collects the SQL of every statement run. */
export function fakeD1(path) {
  const sqlite = new DatabaseSync(path || ":memory:");
  if (!path) sqlite.exec(SCHEMA);
  const log = [];
  function statement(sql) {
    return {
      sql,
      params: [],
      bind(...params) {
        this.params = params;
        return this;
      },
      async all() {
        log.push({ sql, params: this.params });
        return { results: sqlite.prepare(sql).all(...this.params) };
      },
      /** The rows as arrays; with {columnNames: true}, the names of the columns first (even if there are no rows, as D1 gives them). */
      async raw({ columnNames = false } = {}) {
        log.push({ sql, params: this.params });
        const prepared = sqlite.prepare(sql);
        prepared.setReturnArrays(true);
        const rows = prepared.all(...this.params);
        return columnNames ? [prepared.columns().map((column) => column.name), ...rows] : rows;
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
    async batch(statements) {      // (all or nothing, as D1's is; a result for each statement)
      sqlite.exec("BEGIN");
      try {
        const results = [];
        for (const one of statements) results.push(/^\s*(SELECT|WITH)/i.test(one.sql) ? await one.all() : await one.run());
        sqlite.exec("COMMIT");
        return results;
      } catch (error) {
        sqlite.exec("ROLLBACK");
        throw error;
      }
    },
  };
}

function dividendFor(ticker) {
  const facts = ticker.startsWith("T0") ? { dividendAmount: 1.2, dividendFreq: 4, dividendDate: "2027-01-05T00:00:00.000+00:00" } : { dividendAmount: 0, dividendFreq: 0 };
  return { ...facts, marketCap: 1e6 * ticker.length };
}

const MILLISECONDS_PER_DAY = 24 * MILLISECONDS_PER_HOUR;
const SATURDAY_NUMBER = 6;
const SUNDAY_NUMBER = 0;

/** The close of a stock at a time, before any split. */
function closeAtTime(ticker, datetime) {
  return 100 + (ticker.charCodeAt(0) % 10) + (datetime / 1e10) % 7;
}

/** The candles Schwab would give for the dates asked: one at the start of each week or month, or one for each weekday. splitFactor(ticker, day) is what
 *  the price of the day is multiplied by. */
function candles(ticker, frequency, startMs, endMs, splitFactor) {
  const rows = [];
  const closeAt = (datetime) => closeAtTime(ticker, datetime) * splitFactor(ticker, dayOfMilliseconds(datetime));
  if (frequency === "daily") {
    for (let day = startMs; day <= endMs; day += MILLISECONDS_PER_DAY) {
      const weekday = new Date(day).getUTCDay();
      if (weekday === SATURDAY_NUMBER || weekday === SUNDAY_NUMBER) continue;
      const datetime = day + CANDLE_HOUR_UTC * MILLISECONDS_PER_HOUR;
      rows.push({ datetime, close: closeAt(datetime), open: 1, high: 1, low: 1, volume: 1 });
    }
    return rows;
  }
  let day = periodOf(frequency, dayOfMilliseconds(startMs));
  if (Date.parse(day + "T00:00:00Z") < startMs) day = frequency === "weekly" ? addDays(day, 7) : addMonths(day, 1);
  for (; Date.parse(day + "T00:00:00Z") <= endMs; day = frequency === "weekly" ? addDays(day, 7) : addMonths(day, 1)) {
    const datetime = Date.parse(day + "T00:00:00Z") + CANDLE_HOUR_UTC * MILLISECONDS_PER_HOUR;
    rows.push({ datetime, close: closeAt(datetime), open: 1, high: 1, low: 1, volume: 1 });
  }
  return rows;
}

/** A fake Schwab. `requests` collects what was asked; `failWith` (a function of the request count and URL, giving a status or null) makes it fail;
 *  `splitFactor` (a function of the ticker and the day) changes the old prices, as Schwab does when a stock splits. */
export function fakeSchwab({ clientId = "the-id", clientSecret = "the-secret" } = {}) {
  const requests = [];
  const behavior = { failWith: () => null, splitFactor: () => 1, issued: 0 };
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
      return Response.json({ symbol, empty: false, candles: candles(symbol, frequencyType, Number(startDate), Number(endDate), behavior.splitFactor) });
    }
    if (address.pathname === "/marketdata/v1/instruments") {
      const symbols = address.searchParams.get("symbol").split(",");
      return Response.json({ instruments: symbols.map((symbol) => ({ symbol, fundamental: dividendFor(symbol) })) });
    }
    return new Response("{}", { status: 404 });
  }
  return { fetch: fetchFake, requests, behavior };
}

// ---------------------------------------------------------------------------------------------------------------------------------------------------
// The market sources: the Treasury, the New York Fed, FRED and FINRA, with the shapes of their real answers
// ---------------------------------------------------------------------------------------------------------------------------------------------------

export const TREASURY_CSV = `Date,"1 Mo","1.5 Month","2 Mo","3 Mo","4 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"
12/04/2026,4.28,4.30,4.34,4.34,4.44,4.51,4.67,4.79,4.81,4.85,4.91,5.01,5.42,5.37
12/03/2026,4.29,4.30,4.35,4.34,4.45,4.52,4.71,4.86,4.89,4.92,4.99,5.08,5.47,5.42
12/02/2026,4.29,4.31,4.30,4.33,4.45,4.52,4.72,4.86,4.88,4.91,4.98,5.07,5.46,5.42
11/20/2026,4.30,,,4.30,,4.50,4.60,4.70,4.80,4.90,5.00,5.10,5.40,5.30
`;

const SOFR = { refRates: [
  { effectiveDate: "2026-12-03", type: "SOFR", percentRate: 3.93, percentPercentile1: 3.86, volumeInBillions: 3298, revisionIndicator: "" },
  { effectiveDate: "2026-12-02", type: "SOFR", percentRate: 3.99, volumeInBillions: 3310, revisionIndicator: "" },
] };
const SOFR_AVERAGES = { refRates: [
  { effectiveDate: "2026-12-04", type: "SOFRAI", average30day: 3.93536, average90day: 3.88915, average180day: 3.78526, index: 1.26979852, revisionIndicator: "" },
  { effectiveDate: "2026-12-03", type: "SOFRAI", average30day: 3.9367, average90day: 3.886, average180day: 3.78356, index: 1.26965992, revisionIndicator: "" },
] };
const FRED = {
  MORTGAGE30US: { observations: [{ date: "2026-11-26", value: "7.10" }, { date: "2026-12-03", value: "7.21" }, { date: "2026-12-10", value: "." }] },
  MORTGAGE15US: { observations: [{ date: "2026-12-03", value: "6.50" }] },
};

const STATISTIC_NAMES = ["Average Price", "Weighted Avg. Price", "Avg. Price Bottom 5 Trades", "2nd Quartile Price", "3rd Quartile Price", "4th Quartile Price",
                         "Avg. Price Top 5 Trades", "Standard Deviation", "Volume of Trades (000's)", "Number of Trades"];

/** FINRA's records for a row of the table: one for each statistic. `row` has the day, product ("SINGLE FAMILY 30Y"), agency, settlement, coupon, the
 *  weighted average price, and the number of trades; the other statistics are made up. */
export function finraRecords({ date, product, agency, settlement, coupon, price, trades }) {
  const values = [price - 0.1, price, price - 0.3, price - 0.2, price, price + 0.2, price + 0.3, 0.4, trades * 1000, trades];
  return STATISTIC_NAMES.map((categoryCode, index) => ({
    reportDate: date, pricingTableName: `AGENCY PASS-THRU (TBA, STIP, $ ROLLS) - ${product}`, agencyCode: agency, settlementCode: settlement,
    couponRateCode: coupon, categoryCode, valueAmount: String(values[index]),
  }));
}

export const FINRA_ROWS = [];
for (const date of ["2026-12-03", "2026-12-04"]) {
  const base = { date, product: "SINGLE FAMILY 30Y", agency: "UMBS", settlement: "January Settlement" };
  FINRA_ROWS.push({ ...base, coupon: "5", price: 97, trades: 0 });                  // (a coupon that did not trade)
  FINRA_ROWS.push({ ...base, coupon: "5.5", price: 99, trades: 100 });
  FINRA_ROWS.push({ ...base, coupon: "6", price: 101, trades: 100 });
  FINRA_ROWS.push({ ...base, coupon: "> 6", price: 103, trades: 10 });
  FINRA_ROWS.push({ ...base, settlement: "February Settlement", coupon: "5.5", price: 98, trades: 5 });   // (a month with few trades: not the one used)
  FINRA_ROWS.push({ ...base, settlement: "February Settlement", coupon: "6", price: 100.5, trades: 5 });
}

// Financial Modeling Prep: for each stock, estimates for 2025 (over), 2026 and 2027, ratings by three firms (one of them twice, and one more than a
// year ago), a price target, two earnings reports (one to come), a balance sheet and a profile; for NOPRICES, nothing at all; for BRK-B (as FMP calls
// BRK.B), a refusal, as for a stock the plan does not cover.
export const FMP_KEY = "the-fmp-key";

function fmpAnswer(path, symbol) {
  if (symbol === "BRK.B") return new Response("not found", { status: 404 });
  if (symbol === "BRK-B") return new Response("Premium Query Parameter: 'Special Endpoint : This value set for 'symbol' is not available", { status: 402 });
  if (symbol === "NOPRICES") return Response.json([]);
  if (path === "/stable/analyst-estimates") {
    return Response.json(["2027-12-31", "2026-12-31", "2025-12-31"].map((date, index) => ({
      symbol, date, epsAvg: 3 - index, epsLow: 2 - index, epsHigh: 4 - index, revenueAvg: 1e9, numAnalystsEps: 5 + index, numAnalystsRevenue: 4 + index })));
  }
  if (path === "/stable/price-target-summary") {
    return Response.json([{ symbol, lastMonthCount: 0, lastMonthAvgPriceTarget: 0, lastQuarterCount: 2, lastQuarterAvgPriceTarget: 100,
                            lastYearCount: 5, lastYearAvgPriceTarget: 110.5, allTimeCount: 9, allTimeAvgPriceTarget: 125, publishers: "[]" }]);
  }
  if (path === "/stable/price-target-consensus") return Response.json([{ symbol, targetHigh: 150, targetLow: 90, targetConsensus: 120, targetMedian: 118 }]);
  if (path === "/stable/earnings") {
    return Response.json([
      { symbol, date: "2027-02-10", epsActual: null, epsEstimated: 0.7, revenueActual: null, revenueEstimated: 3e8 },
      { symbol, date: "2026-11-05", epsActual: 0.8, epsEstimated: 0.75, revenueActual: 3.1e8, revenueEstimated: 3e8 },
    ]);
  }
  if (path === "/stable/balance-sheet-statement") {
    return Response.json([{ symbol, date: "2026-09-30", reportedCurrency: "USD", totalDebt: 5e8, capitalLeaseObligations: 1e8, netDebt: 4e8, cashAndShortTermInvestments: 1e8,
                            totalAssets: 2e9, totalStockholdersEquity: 9e8 }]);
  }
  if (path === "/stable/profile") {
    return Response.json([{ symbol, companyName: `${symbol} Inc.`, sector: "Industrials", industry: "Industrial - Machinery", exchange: "NYSE",
                            country: "US", ipoDate: "2001-05-01", isActivelyTrading: true }]);
  }
  return Response.json([
    { symbol, date: "2026-11-02", gradingCompany: "Firm A", previousGrade: "Hold", newGrade: "Buy", action: "upgrade" },
    { symbol, date: "2026-03-02", gradingCompany: "Firm A", previousGrade: "Hold", newGrade: "Hold", action: "maintain" },
    { symbol, date: "2026-06-01", gradingCompany: "Firm B", previousGrade: "", newGrade: "Underweight", action: "initialise" },
    { symbol, date: "2026-05-01", gradingCompany: "Firm C", previousGrade: "", newGrade: "Market Perform", action: "initialise" },
    { symbol, date: "2024-05-01", gradingCompany: "Firm D", previousGrade: "", newGrade: "Buy", action: "initialise" },
  ]);
}

/** FMP's closes of a stock, a row for each weekday from one day to another, each day's the same as the close Schwab gives for its week. Those from before a
 *  split are changed for it, so that the prices do not jump; but a split marked didNotHappen, which FMP has changed them for too, makes them jump. */
function fmpCloses(symbol, from, to, splits) {
  const rows = [];
  for (let day = from; day <= to; day = addDays(day, 1)) {
    const week = periodOf("weekly", day);
    if (day > addDays(week, 4)) continue;                  // (a Saturday or Sunday)
    const close = closeAtTime(symbol, Date.parse(`${week}T00:00:00Z`) + CANDLE_HOUR_UTC * MILLISECONDS_PER_HOUR);
    const factor = splits.filter((split) => split.symbol === symbol && !(split.didNotHappen && split.date <= day)).reduce((product, split) => product * split.denominator / split.numerator, 1);
    rows.unshift({ symbol, date: day, price: close * factor, volume: 1 });       // (FMP gives the latest day first)
  }
  return rows;
}

/** A fake of the four sources, and of FMP. `requests` collects the addresses; `failWith(url)` may give a status to fail with; `splits` is FMP's list of
 *  splits ({symbol, date, numerator, denominator}). */
export function fakeMarket() {
  const requests = [];
  const behavior = { failWith: () => null, splits: [] };
  async function fetchFake(url, options = {}) {
    const address = new URL(url);
    requests.push({ url: String(url), method: options.method || "GET", body: options.body });
    const failure = behavior.failWith(String(url));
    if (failure) return new Response("failed on purpose", { status: failure });
    if (address.hostname === "home.treasury.gov") {
      return address.pathname.endsWith("par-yield-curve-rates-2026.csv") ? new Response(TREASURY_CSV) : new Response("not found", { status: 404 });
    }
    if (address.hostname === "markets.newyorkfed.org") {
      return Response.json(address.pathname.includes("/sofrai/") ? SOFR_AVERAGES : SOFR);
    }
    if (address.hostname === "api.stlouisfed.org") {
      if (address.searchParams.get("api_key") !== "the-fred-key") return Response.json({ error_message: "Bad Request. The value for variable api_key is not registered." }, { status: 400 });
      return Response.json(FRED[address.searchParams.get("series_id")]);
    }
    if (address.hostname === "ews.fip.finra.org") {
      return options.headers.Authorization === "Basic " + btoa("finra-id:finra-secret") ? Response.json({ access_token: "finra-token" }) : new Response("no", { status: 401 });
    }
    if (address.hostname === "financialmodelingprep.com") {
      if (address.searchParams.get("apikey") !== FMP_KEY) return Response.json({ "Error Message": "Invalid API KEY." }, { status: 401 });
      if (address.pathname === "/stable/splits-calendar") {
        const [from, to] = [address.searchParams.get("from"), address.searchParams.get("to")];
        return Response.json(behavior.splits.filter((split) => split.date >= from && split.date <= to));
      }
      if (address.pathname === "/stable/historical-price-eod/light") {
        const [symbol, from, to] = ["symbol", "from", "to"].map((name) => address.searchParams.get(name));
        return Response.json(fmpCloses(symbol, from, to, behavior.splits));
      }
      return fmpAnswer(address.pathname, address.searchParams.get("symbol"));
    }
    if (address.hostname === "api.finra.org") {
      const request = JSON.parse(options.body);
      const range = request.dateRangeFilters[0];
      const records = FINRA_ROWS.filter((row) => row.date >= range.startDate && row.date <= range.endDate).flatMap(finraRecords);
      return Response.json(records.slice(request.offset, request.offset + request.limit));
    }
    return new Response("not found", { status: 404 });
  }
  return { fetch: fetchFake, requests, behavior };
}
