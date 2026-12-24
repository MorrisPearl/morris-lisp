// The read-only API that serves the database to the Lisp programs (lisp_cloud_database.py is the client). It is not the page: it has its own key
// (the secret DATABASE_KEY, sent as "Authorization: Bearer ..."), and nothing here writes.
//
//   GET  /api/ping     {"ok": true, "version": "17"}                     is the key right, and which version of the data is it
//   GET  /api/tables   {"tables": [{"name", "columns": [{"name", "type"}]}]}   what there is to ask about
//   POST /api/query    {"sql": "SELECT ...", "params": [...], "offset": 0}
//                      -> {"columns": ["date", "value"], "rows": [[...], ...], "next": null or the offset to ask for next, "version": "17"}
//                      "database": "fed" asks another database, the Federal Reserve's reports on bank holding companies (fed-schema.sql), and
//                      "database": "housing" Zillow's house prices (house-schema.sql), and
//                      "database": "economy" the BLS's jobs and unemployment (local-schema.sql), and
//                      "database": "screens" the company-screen of each month (company-screen.js), and
//                      "database": "past-screens" the screens of the first of each month since 2019, as they would have been (past-screens-schema.sql), and
//                      "database": "insiders" the purchases of companies' insiders (insiders-schema.sql)
//
// A query answers a page at a time (a page is about API_PAGE_CELLS values), because a Worker cannot hold the whole of a table of a million rows. The program asks
// for the next page with "offset" until "next" is null, and checks that "version" is the same in every page: every write to the data changes it, in the
// same transaction, so the same version means that the pages are of one state of the data. A row is a JSON list made by SQLite itself (json_array), so a
// REAL that is a whole number keeps its ".0" and the program can tell it from an INTEGER.

import { API_MAX_COLUMNS, API_PAGE_CELLS, DATA_VERSION_SETTING } from "./config.js";
import { ApiError, checkQuery } from "./readonly.js";
import { hasKey } from "./session.js";

// The name a query calls each database but the market history, and its binding in wrangler.toml
const OTHER_DATABASES = new Map([["fed", "FED_DB"], ["housing", "HOUSING_DB"], ["economy", "ECONOMY_DB"], ["screens", "SCREENS_DB"],
                                 ["past-screens", "PAST_SCREENS_DB"], ["insiders", "INSIDERS_DB"]]);

const HTTP_UNAUTHORIZED = 401;
const HTTP_BAD_REQUEST = 400;
const HTTP_NOT_FOUND = 404;
const HTTP_UNAVAILABLE = 503;
const JSON_HEADERS = { "Content-Type": "application/json", "Cache-Control": "no-store" };

function reply(body, status = 200) {
  return new Response(typeof body === "string" ? body : JSON.stringify(body), { status, headers: JSON_HEADERS });
}

/** D1's message without its wrapping: what is wrong with the SQL, as SQLite said it. */
function sqlMessage(error) {
  return String(error.message || error).replace(/^D1_ERROR:\s*/, "").replace(/:\s*SQLITE_[A-Z_]+(\s*\(.*\))?$/, "");
}

function quoteIdentifier(name) {
  return '"' + name.replace(/"/g, '""') + '"';
}

async function dataVersion(db) {
  const row = await db.prepare("SELECT value FROM cloud_settings WHERE key = ?1").bind(DATA_VERSION_SETTING).first();
  return row ? row.value : "0";
}

/** The names of the columns a SELECT gives, even when it gives no rows. */
async function columnNames(db, sql, params) {
  const named = await db.prepare(`SELECT * FROM (${sql}) LIMIT 0`).bind(...params).raw({ columnNames: true });
  if (named.length > 0 && named[0].length > 0) return named[0];
  const first = await db.prepare(`SELECT * FROM (${sql}) LIMIT 1`).bind(...params).raw({ columnNames: true });
  return first.length > 0 ? first[0] : [];
}

/** The database a query is of: the market history unless it names another. */
function databaseNamed(env, name) {
  if (name === undefined || name === null) return env.DB;
  const db = OTHER_DATABASES.has(name) ? env[OTHER_DATABASES.get(name)] : null;
  if (!db) throw new ApiError(HTTP_BAD_REQUEST, `there is no database called ${name}`);
  return db;
}

async function query(env, body) {
  const db = databaseNamed(env, body.database);
  const { sql, params } = checkQuery(body.sql, body.params);
  const offset = Number.isInteger(body.offset) && body.offset > 0 ? body.offset : 0;
  const columns = await columnNames(db, sql, params);
  if (columns.length > API_MAX_COLUMNS) throw new ApiError(HTTP_BAD_REQUEST, `a query may have no more than ${API_MAX_COLUMNS} columns`);
  if (columns.length === 0) return reply({ columns: [], rows: [], next: null, version: await dataVersion(db) });

  const rowsPerPage = Math.max(1, Math.floor((Number(env.API_PAGE_CELLS) || API_PAGE_CELLS) / columns.length));      // (the tests make pages small)
  const picks = columns.map(quoteIdentifier).join(", ");
  // (One more row than a page, to know whether there is another page. The version is read in the same transaction as the rows.)
  const [version, page] = await db.batch([
    db.prepare("SELECT value FROM cloud_settings WHERE key = ?1").bind(DATA_VERSION_SETTING),
    db.prepare(`SELECT json_array(${picks}) AS r FROM (${sql}) LIMIT ${rowsPerPage + 1} OFFSET ${offset}`).bind(...params),
  ]);
  const rows = page.results.map((result) => result.r);
  const more = rows.length > rowsPerPage;
  if (more) rows.pop();
  const versionText = version.results.length > 0 ? version.results[0].value : "0";
  return reply(`{"columns":${JSON.stringify(columns)},"version":${JSON.stringify(versionText)},"next":${more ? offset + rowsPerPage : "null"},"rows":[${rows.join(",")}]}`);
}

async function tables(env) {
  const answer = await env.DB.prepare(
    `SELECT m.name AS table_name, p.name AS column_name, p.type AS column_type
       FROM sqlite_master m JOIN pragma_table_info(m.name) p
      WHERE m.type = 'table' AND m.name NOT LIKE 'cloud\\_%' ESCAPE '\\' AND m.name NOT LIKE 'sqlite\\_%' ESCAPE '\\' AND m.name NOT LIKE '\\_cf\\_%' ESCAPE '\\'
      ORDER BY m.name, p.cid`).all();
  const found = new Map();
  for (const row of answer.results) {
    if (!found.has(row.table_name)) found.set(row.table_name, []);
    found.get(row.table_name).push({ name: row.column_name, type: row.column_type });
  }
  return reply({ tables: [...found].map(([name, columns]) => ({ name, columns })) });
}

/** Answers a request for /api/...: the key is checked first, and nothing is said of the database to a request without it. */
export async function handleApi(request, env, url) {
  if (!env.DATABASE_KEY) return reply({ error: "the API has no key yet: set the secret DATABASE_KEY (wrangler secret put DATABASE_KEY)" }, HTTP_UNAVAILABLE);
  if (!(await hasKey(request, env.DATABASE_KEY))) return reply({ error: "the key is missing or wrong" }, HTTP_UNAUTHORIZED);
  try {
    if (request.method === "GET" && url.pathname === "/api/ping") return reply({ ok: true, version: await dataVersion(env.DB) });
    if (request.method === "GET" && url.pathname === "/api/tables") return await tables(env);
    if (request.method === "POST" && url.pathname === "/api/query") {
      let body;
      try {
        body = await request.json();
      } catch {
        throw new ApiError(HTTP_BAD_REQUEST, "the request is not JSON");
      }
      return await query(env, body || {});
    }
    return reply({ error: "there is nothing at that address" }, HTTP_NOT_FOUND);
  } catch (error) {
    if (error instanceof ApiError) return reply({ error: error.message }, error.status);
    return reply({ error: sqlMessage(error) }, HTTP_BAD_REQUEST);       // (SQLite's own complaint about the SQL: a missing table, a typo)
  }
}
