// House prices from Zillow (https://www.zillow.com/research/data/), into the database house-prices (house-schema.sql): the Home Value Index of the United
// States, each state, metropolitan area and county, every month from 2000, and Zillow's forecast for the year ahead. Zillow posts the month before
// around the middle of each month, and revises the past as it does, so each load writes the whole history again. The job is monthly (wrangler.toml).

import { MONTHS_PER_YEAR, ZILLOW_FILES_URL, ZILLOW_PLACES_PER_BATCH } from "./config.js";
import { noteRun, bumpVersion } from "./store.js";

const SERIES = "uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv";      // all homes, middle third, smoothed, seasonally adjusted
export const ZILLOW_FILES = {
  metro: `zhvi/Metro_zhvi_${SERIES}`,              // (the United States is in it too)
  state: `zhvi/State_zhvi_${SERIES}`,
  county: `zhvi/County_zhvi_${SERIES}`,
  forecast: `zhvf_growth/Metro_zhvf_growth_${SERIES}`,
};
const LEVEL_OF_REGION_TYPE = { country: "us", state: "state", msa: "metro", county: "county" };
const DATE_COLUMN = /^\d{4}-\d{2}-\d{2}$/;

const STATE_ABBREVIATIONS = {
  "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
  "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
  "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
  "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ",
  "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR",
  "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT",
  "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
};

/** The fields of one line of CSV (a field in quotes may have commas in it, and "" for a quote). */
export function csvFields(line) {
  const fields = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const character = line[i];
    if (quoted) {
      if (character !== '"') field += character;
      else if (line[i + 1] === '"') { field += '"'; i++; }
      else quoted = false;
    } else if (character === '"') quoted = true;
    else if (character === ",") { fields.push(field); field = ""; }
    else field += character;
  }
  fields.push(field);
  return fields;
}

/** Downloads one of Zillow's files: {columns: the names in its first line, rows: an object for each other line, one at a time}. */
async function download(file, fetcher) {
  const response = await fetcher(`${ZILLOW_FILES_URL}/${file}`, { headers: { "User-Agent": "morris-lisp house prices" } });
  if (!response.ok) throw new Error(`Zillow answered HTTP ${response.status} for ${file}`);
  const lines = (await response.text()).split(/\r?\n/);
  const columns = csvFields(lines[0]);
  if (!columns.includes("RegionID")) throw new Error(`${file} is not the file expected: its first line has no RegionID`);
  function* rows() {
    for (const line of lines.slice(1)) {
      if (line === "") continue;
      const fields = csvFields(line);
      yield Object.fromEntries(columns.map((column, i) => [column, fields[i] ?? ""]));
    }
  }
  return { columns, rows: rows() };
}

/** The metropolitan area (its place_id) that a county file's long name is, or null. The county file says "Chicago-Naperville-Elgin, IL-IN-WI" where the
 *  metro file says "Chicago, IL": the city and state of the metro file's name are one of the cities and one of the states of the long name. */
export function metroOfLongName(longName, metroIds) {
  const [cities, states] = longName.split(",").map((part) => part.trim());
  if (!states) return null;
  for (const city of cities.split(/[-/]/)) {
    for (const state of states.split("-")) {
      const id = metroIds.get(`${city.trim()}, ${state.trim()}`);
      if (id !== undefined) return id;
    }
  }
  return null;
}

/** What the table places says of one line of a file. */
function placeOf(row, metroIds) {
  const level = LEVEL_OF_REGION_TYPE[row.RegionType];
  const place = { id: Number(row.RegionID), level, name: row.RegionName, state: row.StateName || null, fips: null, metro: null };
  if (level === "state") place.state = STATE_ABBREVIATIONS[row.RegionName] ?? null;
  if (level === "county") {
    place.fips = row.StateCodeFIPS.padStart(2, "0") + row.MunicipalCodeFIPS.padStart(3, "0");
    place.metro = row.Metro ? metroOfLongName(row.Metro, metroIds) : null;
  }
  return place;
}

/** Writes the places of one of the value files and every month's value of each. Returns {places, months: rows written, latest: the last month}. */
async function loadValues(env, file, fetcher) {
  const db = env.HOUSING_DB;
  const metroIds = new Map((await db.prepare("SELECT name, place_id FROM places WHERE level = 'metro'").all()).results.map((m) => [m.name, m.place_id]));
  const { columns, rows } = await download(file, fetcher);
  const dates = columns.filter((column) => DATE_COLUMN.test(column));
  if (dates.length === 0) throw new Error(`${file} has no months in it`);
  const found = { places: 0, months: 0, latest: dates[dates.length - 1].slice(0, 7) };

  let statements = [];
  const save = async () => {
    if (statements.length === 0) return;
    await db.batch([...statements, bumpVersion(db)]);
    statements = [];
  };
  for (const row of rows) {
    const place = placeOf(row, metroIds);
    if (!place.level) continue;
    const values = [];
    for (const date of dates) if (row[date] !== "") values.push([date.slice(0, 7), Math.round(Number(row[date]))]);
    statements.push(
      db.prepare("INSERT OR REPLACE INTO places (place_id, level, name, state, fips, metro_id) VALUES (?1, ?2, ?3, ?4, ?5, ?6)")
        .bind(place.id, place.level, place.name, place.state, place.fips, place.metro),
      db.prepare("INSERT OR REPLACE INTO house_prices (place_id, month, value) SELECT ?1, json_extract(value, '$[0]'), json_extract(value, '$[1]') FROM json_each(?2)")
        .bind(place.id, JSON.stringify(values)));
    found.places++;
    found.months += values.length;
    if (found.places % ZILLOW_PLACES_PER_BATCH === 0) await save();
  }
  await save();
  return found;
}

function monthNumber(date) {
  return Number(date.slice(0, 4)) * MONTHS_PER_YEAR + Number(date.slice(5, 7));
}

/** Writes this month's forecast. Returns {places, base: the month it is made from}. */
async function loadForecast(env, fetcher) {
  const db = env.HOUSING_DB;
  const { columns, rows } = await download(ZILLOW_FILES.forecast, fetcher);
  const targets = columns.filter((column) => DATE_COLUMN.test(column));
  if (targets.length === 0 || !columns.includes("BaseDate")) throw new Error("the forecast file has no BaseDate or no forecasts");
  const statements = [];
  let places = 0;
  let base = null;
  for (const row of rows) {
    base = row.BaseDate.slice(0, 7);
    for (const target of targets) {
      if (row[target] === "") continue;
      statements.push(db.prepare("INSERT OR REPLACE INTO house_price_forecasts (place_id, base_month, months, percent) VALUES (?1, ?2, ?3, ?4)")
        .bind(Number(row.RegionID), base, monthNumber(target) - monthNumber(row.BaseDate), Number(row[target])));
    }
    places++;
  }
  for (let start = 0; start < statements.length; start += ZILLOW_PLACES_PER_BATCH) {
    await db.batch([...statements.slice(start, start + ZILLOW_PLACES_PER_BATCH), bumpVersion(db)]);
  }
  return { places, base };
}

/** A state's Census code is the first two digits of its counties'. */
async function fillStateCodes(env) {
  const db = env.HOUSING_DB;
  await db.batch([
    db.prepare(`UPDATE places SET fips = (SELECT substr(c.fips, 1, 2) FROM places c WHERE c.level = 'county' AND c.state = places.state LIMIT 1)
                 WHERE level = 'state'`),
    bumpVersion(db),
  ]);
}

/** The month's load, a Workflow step for each file (the metro file first: the counties are matched to its areas). Writes a line in the log of updates.
 *  `step` is the Workflow's (daily.js says how it is used); the tests give it a stand-in, and a `fetcher` that stands in for Zillow. */
export async function loadHousePrices(env, step, clock = () => new Date(), fetcher = fetch) {
  const started = await step.do("start", async () => clock().toISOString());
  const lines = [];
  const found = {};
  for (const name of ["metro", "state", "county"]) {
    found[name] = await step.do(`house prices: ${name}`, async () => loadValues(env, ZILLOW_FILES[name], fetcher));
    lines.push(`${name}: ${found[name].places} places to ${found[name].latest}`);
  }
  await step.do("house prices: state codes", async () => fillStateCodes(env));
  found.forecast = await step.do("house prices: forecast", async () => loadForecast(env, fetcher));
  lines.push(`forecast: ${found.forecast.places} places from ${found.forecast.base}`);
  await step.do("write it down", async () => noteRun(env.DB, started, "house prices", lines.join("; ")));
  return found;
}
