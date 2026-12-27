// The form of the data the page asks for: a statistic for every county in each year.
//
//   { years: [2009, 2010, ...], geoids: ["01001", ...], values: [[value of each county] for each year],
//     label: "median household income", format: "dollars", source: "ACS", notes: { 2026: "through November" } }
//
// values has null where a county has no value; a year when no county has one is left out, so the years are those the page's slider can show.

// byYear: a Map of year -> Map of county code -> value.
export function makeDataset(byYear, { label, format, source, notes = {} }) {
  const years = [...byYear.keys()].filter((year) => byYear.get(year).size > 0).sort((a, b) => a - b);
  const geoids = [...new Set(years.flatMap((year) => [...byYear.get(year).keys()]))].sort();
  const values = years.map((year) => geoids.map((geoid) => byYear.get(year).get(geoid) ?? null));
  return { years, geoids, values, label, format, source, notes };
}

// Put a value into a year's Map, making the Map the first time.
export function setValue(byYear, year, geoid, value) {
  if (!byYear.has(year)) byYear.set(year, new Map());
  byYear.get(year).set(geoid, value);
}

export async function fetchOk(fetcher, url) {
  const response = await fetcher(url);
  if (!response.ok) {
    // The address is left out of the message, since it may have a key in it.
    throw new Error(`${new URL(url).host} answered ${response.status}`);
  }
  return response;
}
