// The Treasury's daily par yield curve, as treasury-par-curve (yield_curves.lsp) reads it. Stored as the Treasury publishes it, in percent (4.28 is 4.28%).

import { TREASURY_ARCHIVE_URL, TREASURY_FIRST_YEAR, TREASURY_LAST_YEAR_IN_ARCHIVE } from "../config.js";
import { getText, numberOrNull, replaceSeries, startDay } from "./series.js";

const EARLY_JANUARY = "01-10";
const USER_AGENT = "schwab-updater (a personal market-data updater)";

// The Treasury's heading for each maturity (in lower case), and the term it is stored as.
const TERMS = [
  ["1 mo", "1M"], ["1.5 month", "1.5M"], ["2 mo", "2M"], ["3 mo", "3M"], ["4 mo", "4M"], ["6 mo", "6M"], ["1 yr", "1Y"], ["2 yr", "2Y"],
  ["3 yr", "3Y"], ["5 yr", "5Y"], ["7 yr", "7Y"], ["10 yr", "10Y"], ["20 yr", "20Y"], ["30 yr", "30Y"],
];

/** The address of the Treasury's file that has the year's curves: one for 1990 to 2023, and one for each year after. */
export function treasuryUrl(year) {
  const name = year <= TREASURY_LAST_YEAR_IN_ARCHIVE ? `${TREASURY_FIRST_YEAR}-${TREASURY_LAST_YEAR_IN_ARCHIVE}` : String(year);
  return `${TREASURY_ARCHIVE_URL}par-yield-curve-rates-${name}.csv`;
}

/** The fields of a line of CSV, with the quotes taken off the ones that have them. */
export function csvFields(line) {
  const fields = [];
  let field = "";
  let quoted = false;
  for (const character of line) {
    if (character === '"') quoted = !quoted;
    else if (character === "," && !quoted) {
      fields.push(field);
      field = "";
    } else field += character;
  }
  fields.push(field);
  return fields.map((text) => text.trim());
}

/** The day, as YYYY-MM-DD, of the Treasury's date: MM/DD/YYYY, or already YYYY-MM-DD. Null if it is neither. */
function isoDay(text) {
  const american = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(text);
  if (american) return `${american[3]}-${american[1].padStart(2, "0")}-${american[2].padStart(2, "0")}`;
  return /^\d{4}-\d{2}-\d{2}$/.test(text) ? text : null;
}

/** The rows [date, "treasury-par", term, value] of a file of the Treasury's, for the days from `from` to `to`. A maturity the file has no heading for, or no
 *  number on a day, has no row. Headings are matched whatever their case. */
export function parseTreasuryCsv(text, from, to) {
  const [headerLine, ...lines] = text.split(/\r?\n/).filter((line) => line.trim() !== "");
  const headings = csvFields(headerLine).map((heading) => heading.toLowerCase());
  const dateColumn = headings.indexOf("date");
  if (dateColumn < 0) throw new Error("the Treasury's file has no Date column");
  const columns = TERMS.map(([heading, term]) => [headings.indexOf(heading), term]).filter(([index]) => index >= 0);
  const rows = [];
  for (const line of lines) {
    const fields = csvFields(line);
    const day = isoDay(fields[dateColumn]);
    if (!day || day < from || day > to) continue;
    for (const [index, term] of columns) {
      const value = numberOrNull(fields[index]);
      if (value !== null) rows.push([day, "treasury-par", term, value]);
    }
  }
  return rows;
}

/** Whether a missing file for this year is expected: the Treasury has none until its first business day, so in the first days of January it is no error. */
function fileNotThereYet(today) {
  return today.slice(5) <= EARLY_JANUARY;
}

export async function updateTreasury(env, today) {
  const from = await startDay(env.DB, "treasury-par", today);
  const thisYear = Number(today.slice(0, 4));
  const rows = [];
  for (let year = Math.max(Number(from.slice(0, 4)), TREASURY_FIRST_YEAR); year <= thisYear; year++) {
    try {
      rows.push(...parseTreasuryCsv(await getText(treasuryUrl(year), { headers: { "User-Agent": USER_AGENT, Accept: "text/csv,*/*" } }, "the Treasury"), from, today));
    } catch (error) {
      if (!(year === thisYear && error.status === 404 && fileNotThereYet(today))) throw error;
    }
  }
  const written = await replaceSeries(env.DB, "treasury-par", from, rows);
  return `${written} yields from ${from}`;
}
