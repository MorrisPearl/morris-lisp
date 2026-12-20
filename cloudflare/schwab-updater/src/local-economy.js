// Jobs and unemployment from the Bureau of Labor Statistics, into the database local-economy (local-schema.sql), once a month: the Quarterly Census of
// Employment and Wages (https://www.bls.gov/cew/) and the Local Area Unemployment Statistics (https://www.bls.gov/lau/), for the United States, each state
// and each county. load-local-economy.py loads the history; this reads again the last quarters and years, which the BLS revises.

import {
  BLS_API_URL, BLS_SERIES_PER_REQUEST, BLS_REQUESTS_PER_STEP, LAUS_YEARS_BACK, LOCAL_ROWS_PER_STATEMENT, MONTHS_PER_QUARTER, MONTHS_PER_YEAR, QCEW_API_URL,
  QCEW_QUARTERS_BACK, QUARTERS_PER_YEAR, THOUSAND,
} from "./config.js";
import { csvFields } from "./house-prices.js";
import { noteRun, bumpVersion } from "./store.js";

// The QCEW's levels: the United States, a state, a county, each for all owners together (own_code 0).
const QCEW_LEVELS = { 10: "us", 50: "state", 70: "county" };
const UNKNOWN_COUNTY = "999";         // jobs not placed in any county
const US_AREA = "US000";
// The Current Population Survey's series of the employed and unemployed of the United States, which are in thousands.
const US_SERIES = { employed: "LNU02000000", unemployed: "LNU03000000" };
const LAUS_MEASURES = { employed: "05", unemployed: "04" };

/** The QCEW's rows for a quarter: [{area, month, jobs, weekly_wage, establishments}]. */
export function qcewRows(text) {
  const lines = text.split(/\r?\n/);
  const columns = csvFields(lines[0]);
  if (!columns.includes("month3_emplvl")) throw new Error("the QCEW file is not the one expected: it has no month3_emplvl");
  const found = [];
  for (const line of lines.slice(1)) {
    if (line === "") continue;
    const fields = csvFields(line);
    const row = Object.fromEntries(columns.map((column, i) => [column, fields[i] ?? ""]));
    if (row.own_code !== "0" || !QCEW_LEVELS[row.agglvl_code] || row.disclosure_code === "N" || row.area_fips.slice(2) === UNKNOWN_COUNTY) continue;
    const months = [row.month1_emplvl, row.month2_emplvl, row.month3_emplvl].map(Number);
    found.push({
      area: row.area_fips,
      month: `${row.year}-${String(Number(row.qtr) * MONTHS_PER_QUARTER).padStart(2, "0")}`,
      jobs: Math.round(months.reduce((sum, value) => sum + value, 0) / months.length),
      weekly_wage: Number(row.avg_wkly_wage),
      establishments: Number(row.qtrly_estabs),
    });
  }
  return found;
}

/** The quarters before (and in) the one of `now`, newest first: [{year, quarter}]. */
export function quartersBefore(now, count) {
  let number = now.getUTCFullYear() * QUARTERS_PER_YEAR + Math.floor(now.getUTCMonth() / MONTHS_PER_QUARTER);
  const found = [];
  for (let i = 0; i < count; i++, number--) found.push({ year: Math.floor(number / QUARTERS_PER_YEAR), quarter: (number % QUARTERS_PER_YEAR) + 1 });
  return found;
}

async function writeRows(db, table, columns, rows) {
  const statements = [];
  const picks = columns.map((_, i) => `json_extract(value, '$[${i}]')`).join(", ");
  for (let start = 0; start < rows.length; start += LOCAL_ROWS_PER_STATEMENT) {
    const part = rows.slice(start, start + LOCAL_ROWS_PER_STATEMENT).map((row) => columns.map((column) => row[column]));
    statements.push(db.prepare(`INSERT OR REPLACE INTO ${table} (${columns.join(", ")}) SELECT ${picks} FROM json_each(?1)`).bind(JSON.stringify(part)));
  }
  if (statements.length > 0) await db.batch([...statements, bumpVersion(db)]);
}

/** Loads one quarter of the QCEW, if the BLS has published it: the number of rows (0 if not). */
async function loadQuarter(env, { year, quarter }, fetcher) {
  const response = await fetcher(`${QCEW_API_URL}/${year}/${quarter}/industry/10.csv`, { headers: { "User-Agent": "morris-lisp local economy" } });
  if (response.status === 404) return 0;
  if (!response.ok) throw new Error(`the BLS answered HTTP ${response.status} for the QCEW of ${year} quarter ${quarter}`);
  const rows = qcewRows(await response.text());
  await writeRows(env.ECONOMY_DB, "jobs", ["area", "month", "jobs", "weekly_wage", "establishments"], rows);
  return rows.length;
}

/** The LAUS series of a place: {series ID: {area, measure, scale}}. */
export function seriesOfPlace(area, level) {
  const found = {};
  for (const [measure, code] of Object.entries(LAUS_MEASURES)) {
    if (level === "us") found[US_SERIES[measure]] = { area, measure, scale: THOUSAND };
    else if (level === "state") found[`LAUST${area.slice(0, 2)}00000000000${code}`] = { area, measure, scale: 1 };
    else found[`LAUCN${area}00000000${code}`] = { area, measure, scale: 1 };
  }
  return found;
}

/** One request to the BLS's API: {series ID: [[month, value], ...]}. */
async function blsSeries(env, ids, startYear, endYear, fetcher) {
  const response = await fetcher(BLS_API_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json", "User-Agent": "morris-lisp local economy" },
    body: JSON.stringify({ seriesid: ids, startyear: String(startYear), endyear: String(endYear), registrationkey: env.BLS_API_KEY }),
  });
  if (!response.ok) throw new Error(`the BLS answered HTTP ${response.status}`);
  const answer = await response.json();
  if (answer.status !== "REQUEST_SUCCEEDED") throw new Error(`the BLS refused: ${(answer.message || []).join("; ") || answer.status}`);
  const found = {};
  for (const series of answer.Results.series) {
    found[series.seriesID] = series.data
      .filter((point) => /^M(0[1-9]|1[0-2])$/.test(point.period) && point.value !== "-" && !Number.isNaN(Number(point.value)))
      .map((point) => [`${point.year}-${point.period.slice(1)}`, Number(point.value)]);
  }
  return found;
}

/** The labor force of some places (all their series, BLS_SERIES_PER_REQUEST to a request): the number of rows written. */
async function loadLabor(env, places, startYear, endYear, fetcher) {
  const series = Object.assign({}, ...places.map((place) => seriesOfPlace(place.area, place.level)));
  const ids = Object.keys(series);
  const rows = new Map();
  for (let start = 0; start < ids.length; start += BLS_SERIES_PER_REQUEST) {
    const found = await blsSeries(env, ids.slice(start, start + BLS_SERIES_PER_REQUEST), startYear, endYear, fetcher);
    for (const [id, points] of Object.entries(found)) {
      const { area, measure, scale } = series[id];
      for (const [month, value] of points) {
        const key = `${area} ${month}`;
        if (!rows.has(key)) rows.set(key, { area, month });
        rows.get(key)[measure] = value * scale;
      }
    }
  }
  const complete = [...rows.values()].filter((row) => row.employed !== undefined && row.unemployed !== undefined);
  await writeRows(env.ECONOMY_DB, "labor", ["area", "month", "employed", "unemployed"], complete);
  return complete.length;
}

/** The month's load, a Workflow step for each quarter of the QCEW and each group of requests for the LAUS. Writes a line in the log of updates. */
export async function loadLocalEconomy(env, step, clock = () => new Date(), fetcher = fetch) {
  const started = await step.do("start", async () => clock().toISOString());
  const lines = [];
  let jobsRows = 0;
  for (const quarter of quartersBefore(new Date(started), QCEW_QUARTERS_BACK)) {
    jobsRows += await step.do(`jobs: ${quarter.year} Q${quarter.quarter}`, async () => loadQuarter(env, quarter, fetcher));
  }
  const latestJobs = await step.do("jobs: latest", async () => (await env.ECONOMY_DB.prepare("SELECT MAX(month) AS m FROM jobs").first()).m);
  lines.push(`jobs: ${jobsRows} rows, to ${latestJobs}`);

  if (!env.BLS_API_KEY) {
    lines.push("unemployment: skipped, the secret BLS_API_KEY is not set");
  } else {
    const places = await step.do("unemployment: places", async () => (await env.ECONOMY_DB.prepare("SELECT area, level FROM places ORDER BY area").all()).results);
    const endYear = new Date(started).getUTCFullYear();
    const perStep = BLS_REQUESTS_PER_STEP * BLS_SERIES_PER_REQUEST / Object.keys(LAUS_MEASURES).length;
    let laborRows = 0;
    for (let start = 0; start < places.length; start += perStep) {
      laborRows += await step.do(`unemployment: places from ${start}`, async () =>
        loadLabor(env, places.slice(start, start + perStep), endYear - LAUS_YEARS_BACK, endYear, fetcher));
    }
    const latest = await step.do("unemployment: latest", async () => (await env.ECONOMY_DB.prepare("SELECT MAX(month) AS m FROM labor").first()).m);
    lines.push(`unemployment: ${laborRows} rows of ${places.length} places, to ${latest}`);
  }
  await step.do("write it down", async () => noteRun(env.DB, started, "local economy", lines.join("; ")));
  return lines;
}
