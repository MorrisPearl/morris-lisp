// What Financial Modeling Prep (FMP, https://site.financialmodelingprep.com/developer/docs) says of each stock: seven requests a stock, each kept in a
// table of its own (ASKED_OF_EACH_STOCK says which, and how each answer becomes rows):
//
//   analyst_estimates   (/stable/analyst-estimates) for each fiscal year not over on the day asked: the average, lowest and highest estimate of
//                       earnings per share, the average of revenue, and how many analysts made them (eps_analysts is how many follow the stock)
//   analyst_ratings     (/stable/grades) the firms that rated the stock in the year before the day asked, each counted by its latest rating as a
//                       buy, a hold, a sell, or other (a name not in RATING_KINDS)
//   price_targets       (/stable/price-target-consensus) the analysts' price targets: consensus (their average), median, high, low
//   price_target_summaries (/stable/price-target-summary) how many price targets were set in the last month, quarter, year, and ever, and the
//                       average of each (null where there were none): the consensus mixes old targets with new ones, which these keep apart
//   earnings_reports    (/stable/earnings) each report, past and to come: the earnings per share and revenue reported, and what was estimated
//   balance_sheets      (/stable/balance-sheet-statement) the latest quarter's: its currency, total debt and the lease obligations in it (FMP
//                       counts a store's or an office's lease as debt), net debt, cash and short-term investments, total assets and equity
//   stock_profiles      (/stable/profile) the company's name, sector, industry, exchange, country, first day of trading, and whether it trades
//
// The stocks are asked about a share at a time, a share each day, so that every stock is asked once in FMP_CYCLE_DAYS: each day, the stocks asked
// longest ago. A stock never asked about (all of them, the first time; a new one in ticker_industry after that) is asked the day it is seen, and counts
// as one of that day's share. The estimates, ratings and price targets of each time a stock is asked are kept (by the day asked), so in time they show
// how they have changed; an earnings report and a balance sheet are kept by their own day, and a profile is replaced. fmp_asked has the day each stock
// was last asked, and why FMP had nothing, if it said. The tables are made here if they are not there yet (and in schema.sql).
//
// It needs a key of a paid FMP plan (the free one has only a few large companies), the secret FMP_API_KEY; without it the step is skipped. The plan
// allows 300 requests a minute: a day's share (about 170 stocks) takes about five minutes, and the first time, every stock, about two and a half hours.

import {
  FMP_CYCLE_DAYS, FMP_STOCKS_PER_BATCH, BUSY_TRIES, FMP_API, FMP_SECONDS_BETWEEN_STOCKS, MAX_FMP_BATCHES_PER_DAY, MILLISECONDS_PER_SECOND,
  RATINGS_YEARS, ROWS_PER_STATEMENT, STUCK_BATCHES, WAIT_WHEN_BUSY, WAIT_WHEN_TOO_MANY,
} from "./config.js";
import { addYears, marketToday } from "./dates.js";
import { STOCKS_WHERE, inParallel } from "./shared.js";
import { acquireLock, bumpVersion, releaseLock } from "./store.js";

const HTTP_PAYMENT_REQUIRED = 402;      // (FMP's answer for a stock the plan does not cover)
const HTTP_TOO_MANY_REQUESTS = 429;
const HTTP_UNAUTHORIZED = 401;
const HTTP_FORBIDDEN = 403;
const HTTP_SERVER_ERROR = 500;
const FISCAL_YEARS_ASKED = 10;          // FMP gives the years newest first, the coming ones and then the past ones
const EARNINGS_REPORTS_ASKED = 12;      // three years of quarters, and the one to come
const NOTE_LENGTH = 120;                // how much of FMP's reason for having nothing is kept

// What each rating's name means. The names are the firms' own, which FMP passes on.
const RATING_KINDS = {
  buy: ["buy", "strong buy", "outperform", "overweight", "market outperform", "sector outperform", "positive", "accumulate", "add", "long term buy",
        "conviction buy", "top pick", "speculative buy"],
  hold: ["hold", "neutral", "equal weight", "equal-weight", "market perform", "perform", "sector perform", "in line", "in-line", "sector weight",
         "peer perform", "mixed"],
  sell: ["sell", "strong sell", "underweight", "underperform", "market underperform", "sector underperform", "reduce", "negative"],
};
const KIND_OF_RATING = new Map(Object.entries(RATING_KINDS).flatMap(([kind, names]) => names.map((name) => [name, kind])));

const numberOrNull = (value) => (Number.isFinite(value) ? value : null);
const textOrNull = (value) => (typeof value === "string" && value !== "" ? value : null);

/** The firms that rated the stock in the RATINGS_YEARS before today, each by its latest rating: {firms, buy, hold, sell, other}. */
export function ratingCounts(grades, today) {
  const since = addYears(today, -RATINGS_YEARS);
  const latest = new Map();          // firm -> [day, rating]
  for (const grade of grades) {
    if (typeof grade.date !== "string" || grade.date < since || grade.date > today || !grade.gradingCompany) continue;
    const before = latest.get(grade.gradingCompany);
    if (!before || grade.date >= before[0]) latest.set(grade.gradingCompany, [grade.date, String(grade.newGrade || "")]);
  }
  const counts = { firms: latest.size, buy: 0, hold: 0, sell: 0, other: 0 };
  for (const [, rating] of latest.values()) counts[KIND_OF_RATING.get(rating.trim().toLowerCase()) || "other"]++;
  return counts;
}

// What is asked of each stock. For each: the request (path and parameters, besides the symbol and the key), the table its answer goes in and that
// table's columns after ticker (and asked, if `byAsked` is true: the rows are kept by the day asked), its `key` (the columns that tell its rows apart, besides those), and `rows`, which makes FMP's answer (a list) into
// rows of those columns, on the day asked.
export const ASKED_OF_EACH_STOCK = [
  {
    name: "estimates", path: "/stable/analyst-estimates", parameters: { period: "annual", page: 0, limit: FISCAL_YEARS_ASKED },
    table: "analyst_estimates", byAsked: true, key: ["fiscal_year_end"],
    columns: ["fiscal_year_end TEXT", "eps_analysts INTEGER", "revenue_analysts INTEGER", "eps_average REAL", "eps_low REAL", "eps_high REAL",
              "revenue_average REAL"],
    rows: (list, today) => list.filter((year) => typeof year.date === "string" && year.date >= today)
      .map((year) => [year.date, numberOrNull(year.numAnalystsEps), numberOrNull(year.numAnalystsRevenue), numberOrNull(year.epsAvg),
                      numberOrNull(year.epsLow), numberOrNull(year.epsHigh), numberOrNull(year.revenueAvg)]),
  },
  {
    name: "ratings", path: "/stable/grades", parameters: {},
    table: "analyst_ratings", byAsked: true, key: [],
    columns: ["firms INTEGER", "buy INTEGER", "hold INTEGER", "sell INTEGER", "other INTEGER"],
    rows: (list, today) => {
      const { firms, buy, hold, sell, other } = ratingCounts(list, today);
      return [[firms, buy, hold, sell, other]];
    },
  },
  {
    name: "price targets", path: "/stable/price-target-consensus", parameters: {},
    table: "price_targets", byAsked: true, key: [],
    columns: ["consensus REAL", "median REAL", "high REAL", "low REAL"],
    rows: (list) => list.filter((target) => Number.isFinite(target.targetConsensus))
      .map((target) => [target.targetConsensus, numberOrNull(target.targetMedian), numberOrNull(target.targetHigh), numberOrNull(target.targetLow)]),
  },
  {
    name: "recent price targets", path: "/stable/price-target-summary", parameters: {},
    table: "price_target_summaries", byAsked: true, key: [],
    columns: ["last_month_count INTEGER", "last_month_average REAL", "last_quarter_count INTEGER", "last_quarter_average REAL",
              "last_year_count INTEGER", "last_year_average REAL", "all_time_count INTEGER", "all_time_average REAL"],
    rows: (list) => list.slice(0, 1).map((summary) => {
      const countAndAverage = (count, average) => (Number.isFinite(count) && count > 0 ? [count, numberOrNull(average)] : [0, null]);
      return [...countAndAverage(summary.lastMonthCount, summary.lastMonthAvgPriceTarget),
              ...countAndAverage(summary.lastQuarterCount, summary.lastQuarterAvgPriceTarget),
              ...countAndAverage(summary.lastYearCount, summary.lastYearAvgPriceTarget),
              ...countAndAverage(summary.allTimeCount, summary.allTimeAvgPriceTarget)];
    }),
  },
  {
    name: "earnings", path: "/stable/earnings", parameters: { limit: EARNINGS_REPORTS_ASKED },
    table: "earnings_reports", byAsked: false, key: ["date"],
    columns: ["date TEXT", "eps_actual REAL", "eps_estimated REAL", "revenue_actual REAL", "revenue_estimated REAL"],
    rows: (list) => list.filter((report) => typeof report.date === "string")
      .map((report) => [report.date, numberOrNull(report.epsActual), numberOrNull(report.epsEstimated), numberOrNull(report.revenueActual),
                        numberOrNull(report.revenueEstimated)]),
  },
  {
    name: "balance sheet", path: "/stable/balance-sheet-statement", parameters: { period: "quarter", limit: 1 },
    table: "balance_sheets", byAsked: false, key: ["date"],
    columns: ["date TEXT", "reported_currency TEXT", "total_debt REAL", "lease_obligations REAL", "net_debt REAL", "cash_and_short_term_investments REAL",
              "total_assets REAL", "total_equity REAL"],
    rows: (list) => list.filter((sheet) => typeof sheet.date === "string")
      .map((sheet) => [sheet.date, textOrNull(sheet.reportedCurrency), numberOrNull(sheet.totalDebt), numberOrNull(sheet.capitalLeaseObligations),
                       numberOrNull(sheet.netDebt), numberOrNull(sheet.cashAndShortTermInvestments), numberOrNull(sheet.totalAssets),
                       numberOrNull(sheet.totalStockholdersEquity)]),
  },
  {
    name: "profile", path: "/stable/profile", parameters: {},
    table: "stock_profiles", byAsked: false, key: [],
    columns: ["asked TEXT", "company_name TEXT", "sector TEXT", "industry TEXT", "exchange TEXT", "country TEXT", "ipo_date TEXT",
              "is_actively_trading INTEGER"],
    rows: (list, today) => list.slice(0, 1).map((profile) => [today, textOrNull(profile.companyName), textOrNull(profile.sector),
      textOrNull(profile.industry), textOrNull(profile.exchange), textOrNull(profile.country), textOrNull(profile.ipoDate),
      typeof profile.isActivelyTrading === "boolean" ? Number(profile.isActivelyTrading) : null]),
  },
];

/** A table's columns, ticker (and asked) first, as [name, type] pairs. */
function columnsOf(asked) {
  const names = [["ticker", "TEXT"], ...(asked.byAsked ? [["asked", "TEXT"]] : []), ...asked.columns.map((column) => column.split(" "))];
  return names;
}

/** The statement that makes a table if it is not there: its key is the ticker, the day asked (if its rows are kept by it), and `key`. */
export function createTableSql(asked) {
  const key = ["ticker", ...(asked.byAsked ? ["asked"] : []), ...asked.key];
  return `CREATE TABLE IF NOT EXISTS ${asked.table} (${columnsOf(asked).map(([name, type]) => `${name} ${type}`).join(", ")}, PRIMARY KEY (${key.join(", ")}))`;
}

const CREATE_TABLES = [...ASKED_OF_EACH_STOCK.map(createTableSql), "CREATE TABLE IF NOT EXISTS fmp_asked (ticker TEXT PRIMARY KEY, asked TEXT, note TEXT)"];

// The stocks, each with the day it was last asked about (null if never).
const STOCKS_AND_ASKED = `SELECT t.ticker AS ticker, a.asked AS asked
                            FROM (SELECT DISTINCT ticker FROM ticker_industry t WHERE ${STOCKS_WHERE}) t
                                 LEFT JOIN fmp_asked a ON a.ticker = t.ticker`;

/** How long to leave between one stock and the next (in milliseconds). "0" in FMP_SECONDS_BETWEEN_STOCKS means no wait (for the tests). */
export function fmpPause(env) {
  const seconds = env.FMP_SECONDS_BETWEEN_STOCKS === undefined ? FMP_SECONDS_BETWEEN_STOCKS : Number(env.FMP_SECONDS_BETWEEN_STOCKS);
  return seconds * MILLISECONDS_PER_SECOND;
}

/** A stock with classes of shares is BRK.B in our tables, but BRK-B at FMP. */
export function fmpSymbol(ticker) {
  return /^[A-Z]+\.[A-Z]+$/.test(ticker) ? ticker.replace(".", "-") : ticker;
}

async function makeTables(db) {
  await db.batch(CREATE_TABLES.map((sql) => db.prepare(sql)));
}

/** How the asking stands on a day: {stocks, never (never asked about), today (asked about today), share (a day's share), oldest (the day of the one asked
 *  longest ago, null if none has been)}. */
export async function fmpProgress(db, today) {
  await makeTables(db);
  const found = await db.prepare(
    `SELECT COUNT(*) AS stocks, COALESCE(SUM(asked IS NULL), 0) AS never, COALESCE(SUM(asked = ?1), 0) AS today, MIN(asked) AS oldest
       FROM (${STOCKS_AND_ASKED})`).bind(today).first();
  return { ...found, share: Math.ceil(found.stocks / FMP_CYCLE_DAYS) };
}

/** The stocks to ask about next, up to limit: those never asked about, and then, until today's share has been asked, those asked longest ago (not today). */
async function stocksToAsk(db, today, limit) {
  const never = await db.prepare(`SELECT ticker FROM (${STOCKS_AND_ASKED}) WHERE asked IS NULL ORDER BY ticker LIMIT ?1`).bind(limit).all();
  if (never.results.length > 0) return never.results.map((row) => row.ticker);
  const progress = await fmpProgress(db, today);
  const left = Math.min(limit, progress.share - progress.today);
  if (left <= 0) return [];
  const oldest = await db.prepare(`SELECT ticker FROM (${STOCKS_AND_ASKED}) WHERE asked < ?1 ORDER BY asked, ticker LIMIT ?2`).bind(today, left).all();
  return oldest.results.map((row) => row.ticker);
}

/** FMP's answer to one request: {list} (an empty one if FMP has nothing), {note} if FMP would not say (a stock the plan does not cover), or {problem:
 *  "stop" | "key" | "retry"}. The key never shows in what it says. */
export async function askFmp(key, path, parameters) {
  const url = `${FMP_API}${path}?${new URLSearchParams({ ...parameters, apikey: key })}`;
  let answer;
  try {
    answer = await fetch(url);
  } catch {
    return { problem: "retry" };       // (the network dropped the request)
  }
  if (answer.status === HTTP_TOO_MANY_REQUESTS) return { problem: "stop" };
  if (answer.status === HTTP_UNAUTHORIZED || answer.status === HTTP_FORBIDDEN) return { problem: "key" };
  if (answer.status >= HTTP_SERVER_ERROR) return { problem: "retry" };
  const text = await answer.text();
  if (answer.status === HTTP_PAYMENT_REQUIRED) return { note: `FMP: ${text.slice(0, NOTE_LENGTH)}`.replaceAll(key, "...") };
  let list;
  try {
    list = JSON.parse(text);
  } catch {
    return { problem: "retry" };
  }
  if (!Array.isArray(list)) {
    return { note: `FMP: ${String((list && (list["Error Message"] || list.error)) || `HTTP ${answer.status}`).slice(0, NOTE_LENGTH)}`.replaceAll(key, "...") };
  }
  return { list };
}

/** One stock: {rows: {table: [rows]}, notes: [...]}, or {problem} if a request has to be tried again (the stock is then left for later). A request FMP
 *  would not answer (a note) leaves its table without rows for the stock, and the others go on. */
async function askAboutStock(key, ticker, today) {
  const symbol = fmpSymbol(ticker);
  const rows = {};
  const notes = [];
  for (const asked of ASKED_OF_EACH_STOCK) {
    const answer = await askFmp(key, asked.path, { symbol, ...asked.parameters });
    if (answer.problem) return answer;
    if (answer.note) {
      notes.push(`${asked.name}: ${answer.note}`);
      if (asked === ASKED_OF_EACH_STOCK[0]) break;     // (a stock the plan does not cover: the rest would say the same)
      continue;
    }
    rows[asked.table] = asked.rows(answer.list, today).map((row) => [ticker, ...(asked.byAsked ? [today] : []), ...row]);
  }
  return { rows, notes };
}

/** Statements that put rows (arrays, a value for each column) in a table, ROWS_PER_STATEMENT a statement. */
function insertStatements(db, table, columns, rows) {
  const statements = [];
  const values = columns.map((_, index) => `json_extract(value, '$[${index}]')`).join(", ");
  for (let start = 0; start < rows.length; start += ROWS_PER_STATEMENT) {
    statements.push(db.prepare(`INSERT OR REPLACE INTO ${table} (${columns.join(", ")}) SELECT ${values} FROM json_each(?1)`)
      .bind(JSON.stringify(rows.slice(start, start + ROWS_PER_STATEMENT))));
  }
  return statements;
}

/** The statements that save the answers: {ticker: answer} for the stocks FMP answered. */
function saveStatements(db, answers, today) {
  const statements = [];
  for (const asked of ASKED_OF_EACH_STOCK) {
    const rows = Object.values(answers).flatMap((answer) => answer.rows[asked.table] || []);
    statements.push(...insertStatements(db, asked.table, columnsOf(asked).map(([name]) => name), rows));
  }
  const notes = Object.entries(answers).map(([ticker, answer]) => [ticker, today, answer.notes.join("; ")]);
  statements.push(...insertStatements(db, "fmp_asked", ["ticker", "asked", "note"], notes));
  return statements;
}

async function doFmpBatch(env, today) {
  await makeTables(env.DB);
  const tickers = await stocksToAsk(env.DB, today, FMP_STOCKS_PER_BATCH);
  if (tickers.length === 0) return { what: "nothing", result: "up to date", saved: 0 };

  const answers = {};
  let stopped = null;
  let retryLater = 0;
  await inParallel(tickers, fmpPause(env), async (ticker) => {
    if (stopped) return;
    const answer = await askAboutStock(env.FMP_API_KEY, ticker, today);
    if (answer.problem === "stop" || answer.problem === "key") stopped = stopped || answer.problem;
    else if (answer.problem === "retry") retryLater++;
    else answers[ticker] = answer;
  });
  if (stopped === "key") return { what: "problem", result: "FMP refused the key (FMP_API_KEY)", saved: 0 };
  const saved = Object.keys(answers).length;
  if (saved > 0) await env.DB.batch([...saveStatements(env.DB, answers, today), bumpVersion(env.DB)]);
  const parts = [`${saved} saved`];
  if (retryLater > 0) parts.push(`${retryLater} to try again`);
  if (stopped) parts.push("FMP said too many requests, so it stopped early");
  return { what: "FMP", result: parts.join(", "), saved, tooMany: Boolean(stopped) };
}

/** One batch: asks FMP about as many of the stocks to ask about today (stocksToAsk) as a batch has room for, and saves the answers. Returns {what, result,
 *  saved} as runBatch (updates.js) does: what is "FMP", "nothing" (busy is set if another batch has the lock), or "problem". */
export async function runFmpBatch(env, now = new Date()) {
  const nowSeconds = Math.floor(now.getTime() / MILLISECONDS_PER_SECOND);
  if (!(await acquireLock(env.DB, nowSeconds))) return { what: "nothing", result: "another batch is still going", saved: 0, busy: true };
  try {
    return await doFmpBatch(env, marketToday(now));
  } catch (error) {
    return { what: "problem", result: error.message, saved: 0 };
  } finally {
    await releaseLock(env.DB);
  }
}

/** FMP's part of a day's update (daily.js): batches until today's share of the stocks (and any never asked about) have been asked. Returns a line on how
 *  it went. */
export async function runFmp(env, step, clock) {
  if (!env.FMP_API_KEY) return "skipped: set FMP_API_KEY (wrangler secret put)";
  let saved = 0;
  let batches = 0;
  let busyTries = 0;
  let stuck = 0;
  while (batches < MAX_FMP_BATCHES_PER_DAY) {
    batches++;
    const batch = await step.do(`FMP ${batches}`, async () => runFmpBatch(env, clock()));
    if (batch.busy) {
      if (++busyTries > BUSY_TRIES) return `${saved} stocks; another update would not let go`;
      await step.sleep(`FMP busy ${busyTries}`, WAIT_WHEN_BUSY);
      continue;
    }
    if (batch.what === "nothing") return saved === 0 ? "up to date" : `${saved.toLocaleString("en-US")} stocks, up to date`;
    if (batch.what === "problem") return `${saved} stocks; FAILED: ${batch.result}`;
    saved += batch.saved;
    stuck = batch.saved === 0 ? stuck + 1 : 0;
    if (stuck >= STUCK_BATCHES) return `${saved} stocks; FMP gave nothing for ${STUCK_BATCHES} batches in a row: ${batch.result}`;
    if (batch.tooMany) await step.sleep(`FMP: slow down after batch ${batches}`, WAIT_WHEN_TOO_MANY);
  }
  return `${saved.toLocaleString("en-US")} stocks; too many batches for one day`;
}
