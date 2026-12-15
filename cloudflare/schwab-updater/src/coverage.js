// What the database has of each kind of data: the earliest and the latest date, and how many rows. The page shows it, so that a gap at either end is seen
// at once (and /status.json gives it as data).

const SERIES_NAMES = {
  "treasury-par": "Treasury par yields",
  "sofr": "SOFR",
  "sofr-average": "SOFR averages (30, 90 and 180 days)",
  "sofr-index": "SOFR index",
  "freddie-mac-mortgage-rate": "Freddie Mac mortgage rates",
  "current-coupon": "Current coupons (from the TBA prices)",
};
const CURRENT_COUPON_PREFIX = "current-coupon-";

// The kinds of data kept in a table of their own: the key the page knows it by, what it is called, and the query for its earliest day, latest day and rows.
const TABLES = [
  { key: "weekly", name: "Weekly prices", sql: "SELECT MIN(period) AS first, MAX(period) AS last, COUNT(*) AS rows FROM weekly_prices" },
  { key: "monthly", name: "Monthly prices", sql: "SELECT MIN(period) AS first, MAX(period) AS last, COUNT(*) AS rows FROM monthly_prices" },
  { key: "returns", name: "Returns over a year", sql: "SELECT MIN(start_date) AS first, MAX(end_date) AS last, COUNT(*) AS rows FROM stock_returns" },
  { key: "dividends", name: "Dividends (ex-dates in the history)", sql: "SELECT MIN(ex_date) AS first, MAX(ex_date) AS last, COUNT(*) AS rows FROM stock_dividend_history" },
  { key: "fmp", name: "What FMP says of the stocks (the days asked; rows of estimates)", sql: "SELECT MIN(asked) AS first, MAX(asked) AS last, COUNT(*) AS rows FROM analyst_estimates" },
  { key: "tba", name: "TBA prices (FINRA)", sql: "SELECT MIN(date) AS first, MAX(date) AS last, COUNT(*) AS rows FROM tba_prices" },
];

const SERIES_SQL = `SELECT CASE WHEN instrument LIKE '${CURRENT_COUPON_PREFIX}%' THEN 'current-coupon' ELSE instrument END AS kind,
                           MIN(date) AS first, MAX(date) AS last, COUNT(*) AS rows
                      FROM time_series GROUP BY kind ORDER BY kind`;

/** A row for each kind of data: {key, name, first, last, rows}. first and last are null for a kind with no rows yet. */
export async function coverage(db) {
  const answers = await db.batch([...TABLES.map((table) => db.prepare(table.sql)), db.prepare(SERIES_SQL)]);
  const found = TABLES.map((table, index) => ({ key: table.key, name: table.name, ...answers[index].results[0] }));
  const series = answers[TABLES.length].results.map((row) => ({ key: row.kind, name: SERIES_NAMES[row.kind] || row.kind, first: row.first, last: row.last, rows: row.rows }));
  return [...found, ...series];
}
