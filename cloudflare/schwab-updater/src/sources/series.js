// The table time_series (date, instrument, term, value), which the market sources other than the TBA prices write, and what they have in common.

import { FIRST_RUN_YEARS, ROWS_PER_STATEMENT, SERIES_MARGIN_DAYS } from "../config.js";
import { addDays, addYears } from "../dates.js";
import { bumpVersion } from "../store.js";

/** The day to ask a source from: the margin before the last day the database has for the instruments that match the pattern (SQL's LIKE), or some years
 *  ago if it has none. */
export async function startDay(db, instrumentPattern, today) {
  const row = await db.prepare("SELECT MAX(date) AS last FROM time_series WHERE instrument LIKE ?1").bind(instrumentPattern).first();
  return row && row.last ? addDays(row.last, -SERIES_MARGIN_DAYS) : addYears(today, -FIRST_RUN_YEARS);
}

/** Replaces what the database has of the instruments that match the pattern, from the day `from` on, with the rows [date, instrument, term, value].
 *  Nothing is deleted if there are no rows. Returns how many rows were written. */
export async function replaceSeries(db, instrumentPattern, from, rows) {
  if (rows.length === 0) return 0;
  const statements = [db.prepare("DELETE FROM time_series WHERE instrument LIKE ?1 AND date >= ?2").bind(instrumentPattern, from)];
  for (let start = 0; start < rows.length; start += ROWS_PER_STATEMENT) {
    statements.push(db.prepare(
      `INSERT OR REPLACE INTO time_series (date, instrument, term, value)
         SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]'), json_extract(value, '$[2]'), json_extract(value, '$[3]') FROM json_each(?1)`)
      .bind(JSON.stringify(rows.slice(start, start + ROWS_PER_STATEMENT))));
  }
  await db.batch([...statements, bumpVersion(db)]);
  return rows.length;
}

/** A number from a source's text, or null if it is not one. */
export function numberOrNull(text) {
  if (text === null || text === undefined || String(text).trim() === "") return null;
  const value = Number(text);
  return Number.isFinite(value) ? value : null;
}

/** The text a source answered with. An error says which source and what status, and never the address (which may hold a key). */
export async function getText(url, options, what) {
  const response = await fetch(url, options);
  const text = await response.text();
  if (!response.ok) {
    const error = new Error(`${what} answered HTTP ${response.status}: ${text.replace(/\s+/g, " ").slice(0, 200)}`);
    error.status = response.status;
    throw error;
  }
  return text;
}

export function describe(count, what) {
  return `${count.toLocaleString("en-US")} ${what}`;
}
