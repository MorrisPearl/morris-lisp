// The form of the data the page asks for: a statistic for every county in each year.
//
//   { years: [2009, 2010, ...], geoids: ["01001", ...], values: [[value of each county] for each year],
//     national: [the whole country's figure for each year], nationalName: "United States",
//     label: "median household income", format: "dollars", source: "ACS", notes: { 2026: "through November" } }
//
// values has null where a county has no value; a year when no county has one is left out, so the years are those the page's slider can show.

export const NATIONAL = "US";          // in place of a county's code, for the whole country's figure

// byYear: a Map of year -> Map of county code (or NATIONAL) -> value.
export function makeDataset(byYear, { label, format, source, nationalName = "United States", notes = {} }) {
  const countiesOf = (year) => [...byYear.get(year).keys()].filter((geoid) => geoid !== NATIONAL);
  const years = [...byYear.keys()].filter((year) => countiesOf(year).length > 0).sort((a, b) => a - b);
  const geoids = [...new Set(years.flatMap(countiesOf))].sort();
  const values = years.map((year) => geoids.map((geoid) => byYear.get(year).get(geoid) ?? null));
  const national = years.map((year) => byYear.get(year).get(NATIONAL) ?? null);
  return { years, geoids, values, national, nationalName, label, format, source, notes };
}

// Put a value into a year's Map, making the Map the first time.
export function setValue(byYear, year, geoid, value) {
  if (!byYear.has(year)) byYear.set(year, new Map());
  byYear.get(year).set(geoid, value);
}

export async function fetchOk(fetcher, url, options) {
  const response = await fetcher(url, options);
  if (!response.ok) {
    // The address is left out of the message, since it may have a key in it.
    throw new Error(`${new URL(url).host} answered ${response.status}`);
  }
  return response;
}
