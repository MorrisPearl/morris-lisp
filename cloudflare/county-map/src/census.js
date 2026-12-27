// The Census Bureau's American Community Survey (ACS), its 5-year estimates: any variable of its detailed tables, for every county, each year from 2009.

import { fetchOk, makeDataset, setValue, NATIONAL } from "./dataset.js";

export const FIRST_YEAR = 2009;                 // the first 5-year estimates (2005 to 2009)
const API = "https://api.census.gov/data";
const VARIABLE = /^([BC]\d{5}[A-Z]{0,3})_(\d{3})E$/;    // "B19013_001E": table B19013, field 001
const ANNOTATION = -111111111;                  // this and below are the Census's codes for "no estimate"
const SQUARE_METERS_PER_SQUARE_MILE = 2589988.11;

// The statistics with names, the same as the Lisp interpreter's (map-measures): the variables added up, and the variable they are a percent of.
function numbers(table, fields) {
  return fields.map((field) => `${table}_${String(field).padStart(3, "0")}E`);
}

export const NAMED = {
  "median-household-income": { label: "median household income", add: ["B19013_001E"], format: "dollars" },
  "per-capita-income": { label: "per capita income", add: ["B19301_001E"], format: "dollars" },
  "poverty-rate": { label: "poverty rate", add: ["B17001_002E"], of: "B17001_001E" },
  "unemployment-rate": { label: "unemployment rate", add: ["B23025_005E"], of: "B23025_003E" },
  "labor-force-participation": { label: "labor force participation", add: ["B23025_002E"], of: "B23025_001E" },
  "bachelors-degree-or-higher": { label: "bachelor's degree or higher", add: numbers("B15003", [22, 23, 24, 25]), of: "B15003_001E" },
  "median-home-value": { label: "median home value", add: ["B25077_001E"], format: "dollars" },
  "median-gross-rent": { label: "median gross rent", add: ["B25064_001E"], format: "dollars" },
  "homeownership-rate": { label: "homeownership rate", add: ["B25003_002E"], of: "B25003_001E" },
  "vacancy-rate": { label: "vacancy rate", add: ["B25002_003E"], of: "B25002_001E" },
  "population": { label: "population", add: ["B01003_001E"], format: "count" },
  "population-density": { label: "people per square mile", add: ["B01003_001E"], format: "number", perSquareMile: true },
  "households": { label: "households", add: ["B11001_001E"], format: "count" },
  "median-age": { label: "median age", add: ["B01002_001E"], format: "number" },
  "under-18": { label: "under 18", add: ["B09001_001E"], of: "B01003_001E" },
  "65-or-over": { label: "65 or over", add: numbers("B01001", [20, 21, 22, 23, 24, 25, 44, 45, 46, 47, 48, 49]), of: "B01001_001E" },
  "foreign-born": { label: "foreign born", add: ["B05002_013E"], of: "B05002_001E" },
  "white-non-hispanic": { label: "white, not Hispanic", add: ["B03002_003E"], of: "B03002_001E" },
  "black": { label: "black", add: ["B03002_004E"], of: "B03002_001E" },
  "asian": { label: "asian", add: ["B03002_006E"], of: "B03002_001E" },
  "hispanic": { label: "hispanic", add: ["B03002_012E"], of: "B03002_001E" },
};

// A label or concept of the Census's, as words to read: "Estimate!!Total:!!Male:" is "Total › Male".
export function readable(text) {
  return text.replace(/^Estimate!!/, "").split("!!").map((part) => part.replace(/:$/, "")).join(" › ");
}

// The same words, whatever year's dollars and capitals they are written in, to tell whether a variable means the same in two years.
export function meaning(label) {
  return readable(label).toLowerCase().replace(/\s*\(in \d{4} inflation-adjusted dollars\)/g, "");
}

// Adds one year's list of variables (the Census's variables.json) to the catalog. The years must be added newest first: a variable's words are the newest
// year's, and an older year counts only if it says the same, since the Census has used a variable's code again for another question.
export function addYear(tables, year, variables) {
  const bit = 1 << (year - FIRST_YEAR);
  for (const [code, variable] of Object.entries(variables)) {
    const match = VARIABLE.exec(code);
    if (!match) continue;
    const [, table, field] = match;
    tables[table] ??= { concept: variable.concept ?? table, fields: {} };
    const known = tables[table].fields[field];
    if (!known) {
      tables[table].fields[field] = [readable(variable.label), bit];
    } else if (meaning(known[0]) === meaning(variable.label)) {
      known[1] |= bit;
    }
  }
}

// { latestYear, tables: [[table, concept, [[field, label, years]]]] }: years has bit 0 set for 2009, bit 1 for 2010, and so on.
export async function makeCatalog(fetcher, thisYear) {
  const tables = {};
  let latestYear = null;
  for (let year = thisYear; year >= FIRST_YEAR; year--) {     // one at a time: each list is some 10 MB
    const response = await fetcher(`${API}/${year}/acs/acs5/variables.json`);
    if (response.status === 404 && latestYear === null) continue;      // the estimates of this year are not out yet
    if (!response.ok) throw new Error(`the Census answered ${response.status} for ${year}'s variables`);
    latestYear ??= year;
    addYear(tables, year, (await response.json()).variables);
  }
  const list = Object.keys(tables).sort().map((table) => [
    table,
    tables[table].concept,
    Object.keys(tables[table].fields).sort().map((field) => [field, ...tables[table].fields[field]]),
  ]);
  return { latestYear, tables: list };
}

function findField(catalog, code) {
  const match = VARIABLE.exec(code);
  const table = match && catalog.tables.find((entry) => entry[0] === match[1]);
  const field = table && table[2].find((entry) => entry[0] === match[2]);
  return field ? { concept: table[1], label: field[1], years: field[2] } : null;
}

// What to ask the Census for: a named statistic, or a variable's code, and then whether to show it as a percent of its table's total (field 001).
export function measureOf(catalog, name, percent) {
  if (Object.hasOwn(NAMED, name)) return { ...NAMED[name] };
  const found = findField(catalog, name);
  if (!found) return null;
  const words = `${found.concept} ${found.label}`;
  const dollars = /inflation-adjusted dollars|\(dollars\)/i.test(words) && /\b(median|mean|average|aggregate|per capita)\b/i.test(words);
  const measure = { label: `${readable(found.concept)}: ${found.label}`, add: [name], format: dollars ? "dollars" : "count" };
  if (percent) {
    measure.of = name.replace(/_\d{3}E$/, "_001E");
    measure.label += " (percent of the table's total)";
    measure.format = "percent";
  }
  return measure;
}

// The years in which every variable of the measure was asked.
export function yearsOf(catalog, measure) {
  const masks = [...measure.add, ...(measure.of ? [measure.of] : [])].map((code) => findField(catalog, code)?.years ?? 0);
  const all = masks.reduce((a, b) => a & b);
  const years = [];
  for (let year = FIRST_YEAR; year <= catalog.latestYear; year++) {
    if (all & (1 << (year - FIRST_YEAR))) years.push(year);
  }
  return years;
}

// One county's value of the measure, from its cells in the Census's answer; null where it has none.
export function countyValue(measure, cell, area) {
  const number = (code) => {
    const text = cell(code);
    const value = text === null || text === "" ? NaN : Number(text);
    return value > ANNOTATION ? value : NaN;
  };
  let value = measure.add.reduce((sum, code) => sum + number(code), 0);
  if (measure.of) value = (100 * value) / number(measure.of);
  if (measure.perSquareMile) value = value / (area / SQUARE_METERS_PER_SQUARE_MILE);
  return Number.isFinite(value) ? Math.round(value * 100) / 100 : null;
}

// areas: county code (or NATIONAL) -> square meters of land, for people per square mile.
export async function censusDataset(fetcher, key, catalog, measure, areas) {
  const variables = [...measure.add, ...(measure.of ? [measure.of] : [])];
  const byYear = new Map();
  await Promise.all(yearsOf(catalog, measure).map(async (year) => {
    byYear.set(year, new Map());
    // The counties, and then the whole country (which, to the Census, leaves out Puerto Rico)
    for (const place of ["county:*", "us:1"]) {
      const url = `${API}/${year}/acs/acs5?get=${variables.join(",")}&for=${place}&key=${key}`;
      const response = await fetchOk(fetcher, url);
      // (a key the Census does not accept gets a web page, not an error)
      const rows = await response.json().catch(() => { throw new Error("the Census did not accept the request"); });
      const [header, ...records] = rows;
      for (const record of records) {
        const geoid = place === "us:1" ? NATIONAL : record[header.indexOf("state")] + record[header.indexOf("county")];
        const value = countyValue(measure, (code) => record[header.indexOf(code)], areas(geoid));
        if (value !== null) setValue(byYear, year, geoid, value);
      }
    }
  }));
  return makeDataset(byYear, { label: measure.label, format: measure.format ?? "percent", source: "ACS" });
}
