// Making sure a statement that comes from outside only reads. The Lisp programs send their own SELECTs (the library's are long, with CTEs and window
// functions), so this is not a list of allowed queries but a check of the text: one statement, which starts with SELECT, WITH or VALUES, which has no word
// that writes or changes anything (a WITH can lead to a DELETE), which says nothing of the tables the updater keeps for itself (the Schwab tokens are in
// one), and which has no more bound values than D1 takes.

import { API_HIDDEN_PREFIX, API_MAX_PARAMETERS, API_MAX_SQL_CHARACTERS } from "./config.js";

const HTTP_BAD_REQUEST = 400;
const HTTP_FORBIDDEN = 403;

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

const FIRST_WORDS = new Set(["SELECT", "WITH", "VALUES"]);
const WRITING_WORDS = new Set(["INSERT", "UPDATE", "DELETE", "DROP", "CREATE", "ALTER", "ATTACH", "DETACH", "PRAGMA", "VACUUM", "REINDEX", "ANALYZE",
                               "BEGIN", "COMMIT", "ROLLBACK", "SAVEPOINT", "RELEASE"]);
const QUOTES = { "'": "'", '"': '"', "`": "`", "[": "]" };
const BLANK = "Q";       // what the inside of a quotation is made into, in the skeleton

/** Goes through the SQL once. Returns {text, skeleton, words}: the SQL without its comments; the same with the inside of everything quoted blanked out (so
 *  that a ";" or a word in a string is not mistaken for SQL); and the words that are SQL, in capitals. */
function scan(sql) {
  let text = "";
  let skeleton = "";
  const words = [];
  let at = 0;
  while (at < sql.length) {
    const here = sql[at];
    const next = sql[at + 1];
    if (here === "-" && next === "-") {
      const end = sql.indexOf("\n", at);
      at = end < 0 ? sql.length : end;
      text += " ";
      skeleton += " ";
    } else if (here === "/" && next === "*") {
      const end = sql.indexOf("*/", at + 2);
      if (end < 0) throw new ApiError(HTTP_BAD_REQUEST, "a comment is not closed");
      at = end + 2;
      text += " ";
      skeleton += " ";
    } else if (here in QUOTES) {
      const close = QUOTES[here];
      let end = at + 1;
      for (;;) {
        end = sql.indexOf(close, end);
        if (end < 0) throw new ApiError(HTTP_BAD_REQUEST, "a quotation is not closed");
        if (close !== "]" && sql[end + 1] === close) end += 2;      // (a doubled quote is a quote in the text)
        else break;
      }
      text += sql.slice(at, end + 1);
      skeleton += BLANK.repeat(end + 1 - at);
      at = end + 1;
    } else if (/[A-Za-z_]/.test(here)) {
      const word = /^[A-Za-z0-9_$]+/.exec(sql.slice(at))[0];
      words.push(word.toUpperCase());
      text += word;
      skeleton += word;
      at += word.length;
    } else {
      text += here;
      skeleton += here;
      at++;
    }
  }
  return { text, skeleton, words };
}

/** The statement and values to run, from what a program sent: the SQL without its comments or closing semicolon, and the values as D1 binds them. Throws an
 *  ApiError (what is wrong, as a person can read it) if it is not a plain read. */
export function checkQuery(sql, params = []) {
  if (typeof sql !== "string" || sql.trim() === "") throw new ApiError(HTTP_BAD_REQUEST, "there is no SQL to run");
  if (sql.length > API_MAX_SQL_CHARACTERS) throw new ApiError(HTTP_BAD_REQUEST, `the SQL is longer than ${API_MAX_SQL_CHARACTERS} characters`);
  if (sql.toLowerCase().includes(API_HIDDEN_PREFIX)) throw new ApiError(HTTP_FORBIDDEN, `the tables whose names begin with ${API_HIDDEN_PREFIX} are not served`);

  const { text, skeleton, words } = scan(sql);
  const length = skeleton.replace(/[\s;]+$/, "").length;      // (the closing semicolon is no harm)
  if (skeleton.slice(0, length).includes(";")) throw new ApiError(HTTP_BAD_REQUEST, "one statement at a time");
  if (!FIRST_WORDS.has(words[0])) throw new ApiError(HTTP_FORBIDDEN, "only SELECT (or WITH ... SELECT, or VALUES) is served");
  words.forEach((word, index) => {
    if (WRITING_WORDS.has(word) || (word === "REPLACE" && words[index + 1] === "INTO")) {
      throw new ApiError(HTTP_FORBIDDEN, `this database is read-only (${word.toLowerCase()} is not served)`);
    }
  });

  if (!Array.isArray(params)) throw new ApiError(HTTP_BAD_REQUEST, "params must be a list");
  if (params.length > API_MAX_PARAMETERS) throw new ApiError(HTTP_BAD_REQUEST, `no more than ${API_MAX_PARAMETERS} values can be bound to a statement`);
  const values = params.map((value) => {
    if (value === null || typeof value === "string" || typeof value === "number") return value;
    if (typeof value === "boolean") return value ? 1 : 0;
    throw new ApiError(HTTP_BAD_REQUEST, "a bound value is text, a number or null");
  });
  return { sql: text.slice(0, length).trim(), params: values };
}
