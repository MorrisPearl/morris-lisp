// Copies of what could not be downloaded again, in Cloudflare's file storage, R2. D1 can put a database back only as it was in the last 30 days
// ("If a database is damaged", in README.md), so a mistake found later than that would lose what no source still has: the company-screen of each month, what
// analysts said on past days, the mortgage bonds' prices of more than ten years ago (FINRA keeps ten years).
//
// Once a month each table of TABLES_TO_COPY is written as a script of SQL, compressed, that makes the table again. In the bucket:
//
//   finance/price_targets/2027-01-05.sql.gz      a folder for each table, with its copies by day
//   last-run.json                                how the last run went, and every copy there is: load-copy.py reads it
//
// A table that is the same as in its last copy is not saved again, so the screens of past months, which don't change, have one copy each, and a table that was
// damaged has a new copy beside the good one, not in place of it. Nothing is ever deleted.
//
// load-copy.py puts a copy into a database. The rows of a table with a primary key are put in beside those that are there (a row with the same key is replaced),
// so rows written since the copy was made are kept. A table without one is made anew, since there would be no telling which rows are there already.

import { API_HIDDEN_PREFIX, COPY_ROWS_PER_PAGE, COPY_STATEMENT_CHARACTERS } from "./config.js";
import { noteRun } from "./store.js";

/** The tables to copy: the database's name, its binding in wrangler.toml, and the names of the tables, or how the names begin. */
export const TABLES_TO_COPY = [
  { database: "finance", binding: "DB", tables: ["ticker_industry", "analyst_estimates", "analyst_ratings", "price_targets", "price_target_summaries",
                                                 "stock_dividend_history", "tba_prices"] },
  { database: "house-prices", binding: "HOUSING_DB", tables: ["house_price_forecasts"] },
  { database: "company-screens", binding: "SCREENS_DB", tablesThatBegin: "screen " },
  { database: "past-screens", binding: "PAST_SCREENS_DB", tablesThatBegin: "screen " },
  { database: "store-locations", binding: "STORES_DB", tables: ["companies", "filings"] },
];
const LAST_RUN = "last-run.json";
const COPY_ENDING = ".sql.gz";

const inQuotes = (name) => `"${name.replaceAll('"', '""')}"`;

/** [{database, binding, table}] of every table to copy. */
async function tablesToCopy(env) {
  const found = [];
  for (const { database, binding, tables, tablesThatBegin } of TABLES_TO_COPY) {
    const names = tables ?? (await env[binding].prepare("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE ?1 || '%' ORDER BY name")
      .bind(tablesThatBegin).all()).results.map((row) => row.name);
    found.push(...names.map((table) => ({ database, binding, table })));
  }
  return found;
}

/** Gives the script of SQL that makes a table again, a piece at a time. SQLite itself writes each value (quote), so a number keeps its kind and every digit.
 *  `count.rows` is how many rows it has given. */
async function* scriptOf(db, table, count) {
  if (table.startsWith(API_HIDDEN_PREFIX)) throw new Error(`${table} is never copied: such tables hold the Schwab sign-in`);
  const columns = (await db.prepare("SELECT name, pk FROM pragma_table_info(?1) ORDER BY cid").bind(table).all()).results;
  if (columns.length === 0) throw new Error("there is no such table");
  const key = columns.filter((column) => column.pk > 0).sort((a, b) => a.pk - b.pk).map((column) => inQuotes(column.name));
  const { sql } = await db.prepare("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?1").bind(table).first();
  if (key.length > 0) yield sql.replace(/^CREATE TABLE/, "CREATE TABLE IF NOT EXISTS") + ";\n";
  else yield `DROP TABLE IF EXISTS ${inQuotes(table)};\n${sql};\n`;

  // (In the order of the key, not of when the rows were written: so a table whose rows are the same gives the same script.)
  const page = `SELECT '(' || concat_ws(', ', ${columns.map((column) => `quote(${inQuotes(column.name)})`).join(", ")}) || ')' AS row_values
                  FROM ${inQuotes(table)} ORDER BY ${key.length > 0 ? key.join(", ") : "rowid"} LIMIT ${COPY_ROWS_PER_PAGE} OFFSET ?1`;
  const insert = `INSERT OR REPLACE INTO ${inQuotes(table)} VALUES\n`;
  let statement = "";
  for (;;) {
    const rows = (await db.prepare(page).bind(count.rows).all()).results;
    for (const { row_values: values } of rows) {
      if (statement.length + values.length > COPY_STATEMENT_CHARACTERS) {
        yield statement + ";\n";
        statement = "";
      }
      statement += (statement === "" ? insert : ",\n") + values;
    }
    count.rows += rows.length;
    if (rows.length < COPY_ROWS_PER_PAGE) break;
  }
  if (statement !== "") yield statement + ";\n";
}

/** The pieces of text, compressed (gzip), as bytes. */
async function compressed(pieces) {
  const zip = new CompressionStream("gzip");
  const bytes = new Response(zip.readable).arrayBuffer();      // (it is read while it is written, so the text is never all in memory)
  const writer = zip.writable.getWriter();
  const encoder = new TextEncoder();
  try {
    for await (const piece of pieces) await writer.write(encoder.encode(piece));
    await writer.close();
  } catch (problem) {
    bytes.catch(() => {});
    await writer.abort(problem).catch(() => {});
    throw problem;
  }
  return bytes;
}

async function digestOf(bytes) {
  return [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** The copies of a table that the bucket has, oldest first (a key ends with its day). */
async function copiesOf(bucket, folder) {
  const found = [];
  let cursor;
  do {
    const page = await bucket.list({ prefix: folder, include: ["customMetadata"], cursor });
    found.push(...page.objects);
    cursor = page.truncated ? page.cursor : undefined;
  } while (cursor);
  return found.sort((a, b) => (a.key < b.key ? -1 : 1));
}

/** Copies a table, unless it is as it was in its last copy. Returns {database, table, rows, saved: whether it was, days: of every copy there is now}. */
async function copyTable(env, { database, binding, table }, day) {
  const db = env[binding];
  const folder = `${database}/${table}/`;
  const count = { rows: 0 };
  const bytes = await compressed(scriptOf(db, table, count));
  const there = (await db.prepare(`SELECT COUNT(*) AS n FROM ${inQuotes(table)}`).first()).n;
  if (there !== count.rows) throw new Error(`it was changed while it was copied: ${count.rows} rows were read, and it has ${there}`);      // (the step is tried again)

  const copies = await copiesOf(env.COPIES, folder);
  const days = copies.map((copy) => copy.key.slice(folder.length, -COPY_ENDING.length));
  const digest = await digestOf(bytes);
  const saved = copies.at(-1)?.customMetadata?.digest !== digest;
  if (saved) {
    await env.COPIES.put(folder + day + COPY_ENDING, bytes, { customMetadata: { digest, rows: String(count.rows) } });
    if (days.at(-1) !== day) days.push(day);
  }
  return { database, table, rows: count.rows, saved, days };
}

/** The month's copies, a Workflow step for each table. One that can't be copied doesn't stop the others. Writes last-run.json, and a line in the log of updates. */
export async function copyDatabases(env, step, clock = () => new Date()) {
  const started = await step.do("start", async () => clock().toISOString());
  const day = started.slice(0, "YYYY-MM-DD".length);
  const copied = [];
  const problems = [];
  for (const one of await step.do("which tables", async () => tablesToCopy(env))) {
    try {
      copied.push(await step.do(`${one.database}: ${one.table}`, async () => copyTable(env, one, day)));
    } catch (problem) {
      problems.push(`${one.database}: ${one.table} failed: ${problem.message}`);
    }
  }
  const newCopies = copied.filter((one) => one.saved).length;
  await step.do("write it down", async () => {
    await env.COPIES.put(LAST_RUN, JSON.stringify({ started, problems, tables: copied }, null, 1));
    await noteRun(env.DB, started, "copies of the databases", [`${copied.length} tables: ${newCopies} copied, the others as they were at their last copy`, ...problems].join("; "));
  });
  if (problems.length > 0) throw new Error(problems.join("; "));      // (so that Cloudflare shows the run as failed)
  return { tables: copied.length, newCopies };
}
