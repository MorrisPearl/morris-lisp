// The prices agency TBAs traded at each day, from FINRA's API (finra_database.lsp and lisp_finra.py do the same on the Mac). It needs a free FINRA developer
// account, https://developer.finra.org, with a Public credential: its id and secret are the secrets FINRA_CLIENT_ID and FINRA_CLIENT_SECRET.

import { FINRA_API_URL, FINRA_PAGE_SIZE, FINRA_TOKEN_URL, FIRST_RUN_YEARS, ROWS_PER_STATEMENT, TBA_MARGIN_DAYS } from "../config.js";
import { addDays, addMonths, addYears } from "../dates.js";
import { bumpVersion } from "../store.js";
import { getText, numberOrNull } from "./series.js";

// FINRA's name for each statistic (in lower case), and the column that holds it, in the order of the table's columns.
const STATISTICS = [
  ["average price", "average_price"], ["weighted avg. price", "weighted_average_price"], ["avg. price bottom 5 trades", "bottom_5_average_price"],
  ["2nd quartile price", "quartile_2_price"], ["3rd quartile price", "quartile_3_price"], ["4th quartile price", "quartile_4_price"],
  ["avg. price top 5 trades", "top_5_average_price"], ["standard deviation", "standard_deviation"], ["volume of trades (000's)", "volume_thousands"],
  ["number of trades", "trades"],
];
const KEY_COLUMNS = ["date", "product", "agency", "settlement", "settlement_month", "coupon", "coupon_rate"];
const COLUMNS = [...KEY_COLUMNS, ...STATISTICS.map(([, column]) => column)];
const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];

/** The first day of the month a settlement ("November Settlement") is in, for a report date: the month, in the report date's year, or in the next year if the
 *  month has already gone by in this one (a December report date of a January settlement). */
export function settlementMonth(settlement, reportDate) {
  const index = MONTHS.indexOf(settlement.split(" ")[0].toLowerCase());
  if (index < 0) throw new Error(`FINRA's settlement "${settlement}" does not begin with a month`);
  const month = index + 1;
  const year = Number(reportDate.slice(0, 4)) + (month < Number(reportDate.slice(5, 7)) ? 1 : 0);
  return `${year}-${String(month).padStart(2, "0")}-01`;
}

/** The number in a coupon bucket: 3.5 in "<= 3.5", 6 in "> 6", 5.5 in "5.5". */
export function couponNumber(coupon) {
  return Number(coupon.replace("<=", "").replace(">", "").trim());
}

/** The product, from FINRA's name for the pricing table: "SINGLE FAMILY 30Y", from "AGENCY PASS-THRU (TBA, STIP, $ ROLLS) - SINGLE FAMILY 30Y". */
function productOf(tableName) {
  const parts = String(tableName || "").split(" - ");
  return parts[parts.length - 1];
}

/** The rows of the table tba_prices (in the order of COLUMNS) from FINRA's records, which are one for each statistic of each day, product, agency, settlement
 *  and coupon. Rows with no trades are left out. */
export function tbaRows(records) {
  const rows = new Map();
  for (const record of records) {
    const date = String(record.reportDate || "").slice(0, 10);
    const key = [date, productOf(record.pricingTableName), record.agencyCode, record.settlementCode, record.couponRateCode].map(String).join("|");
    if (!rows.has(key)) rows.set(key, { date, product: productOf(record.pricingTableName), agency: String(record.agencyCode), settlement: String(record.settlementCode),
                                        coupon: String(record.couponRateCode), statistics: {} });
    rows.get(key).statistics[String(record.categoryCode || "").toLowerCase()] = numberOrNull(record.valueAmount);
  }
  const result = [];
  for (const row of rows.values()) {
    const trades = row.statistics["number of trades"];
    if (!(trades > 0)) continue;
    result.push([row.date, row.product, row.agency, row.settlement, settlementMonth(row.settlement, row.date), row.coupon, couponNumber(row.coupon),
                 ...STATISTICS.map(([name]) => row.statistics[name] ?? null)]);
  }
  return result;
}

/** A token for FINRA's API, for the app's client id and secret. */
async function accessToken(env) {
  const basic = btoa(`${env.FINRA_CLIENT_ID}:${env.FINRA_CLIENT_SECRET}`);
  const text = await getText(FINRA_TOKEN_URL, { method: "POST", headers: { Authorization: "Basic " + basic }, body: "" }, "FINRA's sign-in");
  const token = JSON.parse(text).access_token;
  if (!token) throw new Error("FINRA did not send a token: check FINRA_CLIENT_ID and FINRA_CLIENT_SECRET");
  return token;
}

/** All of FINRA's pricing records for the report dates from `from` to `to`, a page at a time. */
async function records(token, from, to) {
  const all = [];
  for (;;) {
    const body = JSON.stringify({ dateRangeFilters: [{ fieldName: "reportDate", startDate: from, endDate: to }], limit: FINRA_PAGE_SIZE, offset: all.length });
    const text = await getText(`${FINRA_API_URL}/data/group/fixedIncomeMarket/name/agencyTbaPricing`,
      { method: "POST", headers: { Authorization: "Bearer " + token, Accept: "application/json", "Content-Type": "application/json" }, body }, "FINRA");
    const page = text.trim() ? JSON.parse(text) : [];
    if (!Array.isArray(page)) throw new Error(`FINRA did not answer with data: ${text.slice(0, 200)}`);
    all.push(...page);
    if (page.length < FINRA_PAGE_SIZE) return all;
  }
}

/** The months from the day `from` to the day `to`, as [first day, last day], the first and last cut at `from` and `to`. */
export function monthsBetween(from, to) {
  const months = [];
  for (let start = from; start <= to; ) {
    const end = addDays(addMonths(start.slice(0, 7) + "-01", 1), -1);
    months.push([start, end < to ? end : to]);
    start = addDays(end, 1);
  }
  return months;
}

/** Replaces the database's rows from the day `from` to the day `to` with FINRA's. Nothing is changed if FINRA has none (a holiday week). */
async function updateRange(db, token, from, to) {
  const rows = tbaRows(await records(token, from, to));
  if (rows.length === 0) return 0;
  const statements = [db.prepare("DELETE FROM tba_prices WHERE date >= ?1 AND date <= ?2").bind(from, to)];
  const picks = COLUMNS.map((_, index) => `json_extract(value, '$[${index}]')`).join(", ");
  for (let start = 0; start < rows.length; start += ROWS_PER_STATEMENT) {
    statements.push(db.prepare(`INSERT OR REPLACE INTO tba_prices (${COLUMNS.join(", ")}) SELECT ${picks} FROM json_each(?1)`)
      .bind(JSON.stringify(rows.slice(start, start + ROWS_PER_STATEMENT))));
  }
  await db.batch([...statements, bumpVersion(db)]);
  return rows.length;
}

export async function updateTba(env, today) {
  const last = await env.DB.prepare("SELECT MAX(date) AS last FROM tba_prices").first();
  const from = last && last.last ? addDays(last.last, -TBA_MARGIN_DAYS) : addYears(today, -FIRST_RUN_YEARS);
  const token = await accessToken(env);
  let written = 0;
  for (const [start, end] of monthsBetween(from, today)) written += await updateRange(env.DB, token, start, end);
  return `${written} rows from ${from}`;
}
