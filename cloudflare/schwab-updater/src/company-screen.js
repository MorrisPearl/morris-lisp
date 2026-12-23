// The month's company-screen: the table of every company whose stock trades that (company-screen creds) makes in the Lisp interpreter, kept once a month, so
// that in time one can see how the companies chosen from it did. After each day's update, if the database company-screens has no screen of the month yet,
// one is made: so it is the first of the month, or as soon after as the Schwab sign-in allows.
//
// The screen is Python, and takes more memory than a Worker has, so it is made in a container (screen-container.js), which runs the program
// screen-container/company_screen_job.py. The container is given what it needs to read, but nothing that writes: it holds the finished table, and this
// Workflow fetches it and saves it, as a table of its own, "screen 2027-01-02". What happened is a line in the log of updates.

import { SCREEN_FEWEST_STOCKS, SCREEN_LOOKS, SCREEN_MINUTES, SCREEN_ROWS_PER_STATEMENT, SCREEN_TRIES, SCREEN_WAIT, SECONDS_PER_MINUTE,
         MILLISECONDS_PER_SECOND } from "./config.js";
import { marketToday } from "./dates.js";
import { SignInError, accessToken, loadTokens } from "./schwab.js";
import { bumpVersion, noteRun } from "./store.js";

const TABLE_PREFIX = "screen ";
const COLUMN_TYPES = new Set(["TEXT", "REAL", "INTEGER", ""]);
const SECRETS_NEEDED = ["SEC_USER_AGENT", "WORKER_URL", "DATABASE_KEY"];

/** The table of the screen saved in the month of `day`, or null if there is none. */
export async function screenOfMonth(db, day) {
  const month = day.slice(0, "YYYY-MM".length);
  const row = await db.prepare("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE ?1 ORDER BY name").bind(`${TABLE_PREFIX}${month}-%`).first();
  return row ? row.name : null;
}

/** Starts the Workflow that makes the month's screen, unless there is one. Returns what it did, in words. */
export async function startScreenIfNeeded(env, now) {
  const saved = await screenOfMonth(env.SCREENS_DB, marketToday(now));
  if (saved) return `there is one: ${saved}`;
  await env.COMPANY_SCREEN.create({ id: `company-screen-${now.toISOString().replace(/[^0-9TZ]/g, "-")}` });
  return "started";
}

function quoteIdentifier(name) {
  return '"' + String(name).replace(/"/g, '""') + '"';
}

/** Saves a screen, {columns: [{name, type}], rows: [[...]]}, as the one of the day: all of it or, if anything goes wrong, nothing. Returns how many stocks. */
export async function saveScreen(db, day, screen) {
  const { columns, rows } = screen;
  for (const { name, type } of columns) if (!COLUMN_TYPES.has(type)) throw new Error(`the column ${name} has the type ${type}`);
  const table = quoteIdentifier(TABLE_PREFIX + day);
  const picks = columns.map((_, i) => `json_extract(value, '$[${i}]')`).join(", ");
  const statements = [
    db.prepare(`DROP TABLE IF EXISTS ${table}`),              // (there is one if this step is run again after it had saved)
    db.prepare(`CREATE TABLE ${table} (${columns.map(({ name, type }) => `${quoteIdentifier(name)} ${type}`).join(", ")})`),
  ];
  for (let start = 0; start < rows.length; start += SCREEN_ROWS_PER_STATEMENT) {
    const part = rows.slice(start, start + SCREEN_ROWS_PER_STATEMENT);
    statements.push(db.prepare(`INSERT INTO ${table} SELECT ${picks} FROM json_each(?1)`).bind(JSON.stringify(part)));
  }
  await db.batch([...statements, bumpVersion(db)]);
  return rows.length;
}

/** Starts the container, with what it needs to read. Returns null, or why it could not be started. */
async function startContainer(env, container, clock) {
  const nowSeconds = Math.floor(clock().getTime() / MILLISECONDS_PER_SECOND);
  try {
    await accessToken(env, nowSeconds, { lasting: SCREEN_MINUTES * SECONDS_PER_MINUTE });       // (renews the saved one, if need be)
  } catch (error) {
    if (error instanceof SignInError) return error.message;
    throw error;
  }
  const { access_token, access_expires } = await loadTokens(env);       // (the refresh token stays here)
  const started = await container.start({
    SEC_USER_AGENT: env.SEC_USER_AGENT,
    DATABASE_URL: env.WORKER_URL,
    DATABASE_KEY: env.DATABASE_KEY,
    SCHWAB_ACCESS_TOKEN: access_token,
    SCHWAB_ACCESS_EXPIRES: String(access_expires),
  });
  return started ? null : "another screen is being made";
}

/** Asks the container how far it is until it has finished, one way or another. Returns null if the screen is done, or what went wrong. */
async function waitForScreen(step, container, attempt) {
  for (let look = 1; look <= SCREEN_LOOKS; look++) {
    await step.sleep(`wait ${attempt}.${look}`, SCREEN_WAIT);
    const { state, error, stocks } = await step.do(`look ${attempt}.${look}`, async () => container.state());
    if (state === "done") return stocks >= SCREEN_FEWEST_STOCKS ? null : `the screen has only ${stocks} stocks, so it was not saved: something is missing from it`;
    if (state === "failed") return error;
    if (state === "stopped") return `the container stopped before it had finished${error ? ` (${error})` : ""}: its log on Cloudflare says more`;
  }
  return "the container took too long";
}

/** Makes the screen and saves it. Returns a line on how it went. */
async function makeScreen(env, step, day, clock) {
  const missing = SECRETS_NEEDED.filter((name) => !env[name]);
  if (missing.length > 0) return `skipped, not set: ${missing.join(", ")}`;
  const container = env.SCREEN_CONTAINER.getByName("company-screen");
  let problem;
  for (let attempt = 1; attempt <= SCREEN_TRIES; attempt++) {
    const refused = await step.do(`start ${attempt}`, async () => startContainer(env, container, clock));
    if (refused) return `FAILED: ${refused}`;
    try {
      problem = await waitForScreen(step, container, attempt);
      if (problem === null) {
        const stocks = await step.do("save", async () => saveScreen(env.SCREENS_DB, day, JSON.parse(await container.screen())));
        return `saved the screen of ${stocks.toLocaleString("en-US")} stocks`;
      }
    } finally {
      await step.do(`stop ${attempt}`, async () => container.stop());
    }
  }
  return `FAILED: ${problem}`;
}

/** The Workflow: the month's screen, unless it is saved already (or `again` asks for today's all the same). Writes a line in the log of updates, and
 *  returns it. */
export async function saveMonthsScreen(env, step, { again = false, clock = () => new Date() } = {}) {
  const started = await step.do("begin", async () => clock().toISOString());
  const day = marketToday(new Date(started));
  const saved = await step.do("is there one?", async () => screenOfMonth(env.SCREENS_DB, day));
  if (saved && !again) return `there is one: ${saved}`;
  let line;
  try {
    line = await makeScreen(env, step, day, clock);
  } catch (error) {
    line = `FAILED: ${error.message}`;
  }
  await step.do("write it down", async () => noteRun(env.DB, started, "company screen", line));
  return line;
}
