// Zillow's house prices and the BLS's jobs and unemployment, from the databases that the schwab-updater Worker loads every month.

import { makeDataset, setValue, NATIONAL } from "./dataset.js";

const MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

// A note for each year that does not reach December: the latest year is a part of a year.
function partYearNotes(rows, lastMonthOf) {
  const notes = {};
  for (const [year, month] of rows.map((row) => lastMonthOf(row))) {
    if (month < 12) notes[year] = `through ${MONTH_NAMES[month - 1]}`;
  }
  return notes;
}

// Each county's typical house value (ZHVI), the average of the year's months; or, with change, its percent change from the year before.
export async function houseValues(database, change) {
  const rows = await database.prepare(
    `SELECT CASE places.level WHEN 'us' THEN '${NATIONAL}' ELSE places.fips END, CAST(substr(month, 1, 4) AS INTEGER), AVG(value), MAX(CAST(substr(month, 6, 2) AS INTEGER))
     FROM house_prices JOIN places USING (place_id) WHERE places.level IN ('county', 'us') GROUP BY 1, 2`).raw();
  const averages = new Map();
  for (const [geoid, year, value] of rows) setValue(averages, year, geoid, value);
  const byYear = new Map();
  for (const [year, counties] of averages) {
    for (const [geoid, value] of counties) {
      if (!change) {
        setValue(byYear, year, geoid, Math.round(value));
      } else if (averages.get(year - 1)?.has(geoid)) {
        setValue(byYear, year, geoid, Math.round(10000 * (value / averages.get(year - 1).get(geoid) - 1)) / 100);
      }
    }
  }
  // The latest month of each year, over all counties
  const lastMonth = new Map();
  for (const [, year, , month] of rows) lastMonth.set(year, Math.max(month, lastMonth.get(year) ?? 0));
  const label = change ? "change in the typical house value from the year before" : "typical house value";
  return makeDataset(byYear, {
    label, format: change ? "percent" : "dollars", source: "Zillow",
    notes: partYearNotes([...lastMonth], (row) => row),
  });
}

// The BLS's statistics of counties: its area code of a county is the county's 5 digit code; a state's ends in 000.
const COUNTY_AREAS = "area GLOB '[0-9][0-9][0-9][0-9][0-9]' AND substr(area, 3) <> '000'";
const US_AREA = "US000";
const ECONOMY = {
  "unemployment-rate": {
    table: "labor", value: "100.0 * SUM(unemployed) / SUM(employed + unemployed)", label: "unemployment rate", format: "percent",
  },
  "jobs": { table: "jobs", value: "AVG(jobs)", label: "jobs at employers in the county", format: "count" },
  "weekly-wage": { table: "jobs", value: "AVG(weekly_wage)", label: "average weekly pay", format: "dollars" },
};

export async function economyValues(database, name) {
  const { table, value, label, format } = ECONOMY[name];
  const rows = await database.prepare(
    `SELECT CASE area WHEN '${US_AREA}' THEN '${NATIONAL}' ELSE area END, CAST(substr(month, 1, 4) AS INTEGER), ${value}, MAX(CAST(substr(month, 6, 2) AS INTEGER))
     FROM ${table} WHERE (${COUNTY_AREAS}) OR area = '${US_AREA}' GROUP BY 1, 2`).raw();
  const byYear = new Map();
  const lastMonth = new Map();
  for (const [geoid, year, amount, month] of rows) {
    if (amount !== null) setValue(byYear, year, geoid, Math.round(amount * 100) / 100);
    lastMonth.set(year, Math.max(month, lastMonth.get(year) ?? 0));
  }
  return makeDataset(byYear, { label, format, source: "BLS", notes: partYearNotes([...lastMonth], (row) => row) });
}
