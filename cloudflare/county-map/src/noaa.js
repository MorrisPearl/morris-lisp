// NOAA's county climate records (nClimDiv): each county's temperature and precipitation every month from 1895. No key is needed.

import { fetchOk, makeDataset, setValue } from "./dataset.js";

const DIRECTORY = "https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current/";
const MONTHS = 12;
const MISSING = -9;                     // -9.99 (precipitation) and -99.90 (temperature) mean no value

// NOAA numbers the states in its own way: 01 to 48 are the states but Alaska and Hawaii, in the order of the alphabet, and 50 is Alaska.
// These are the Census's codes of the same states, in NOAA's order.
const CENSUS_STATES = ["01", "04", "05", "06", "08", "09", "10", "12", "13", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27",
  "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40", "41", "42", "44", "45", "46", "47", "48", "49", "50", "51", "53",
  "54", "55", "56"];
const NOAA_ALASKA = 50;
const WASHINGTON_DC = { noaa: "18511", census: "11001" };       // NOAA puts it among Maryland's counties

export const CLIMATE = {
  "temperature": { file: "tmpccy", label: "average temperature (°F)", format: "number", total: false },
  "precipitation": { file: "pcpncy", label: "precipitation in the year (inches)", format: "number", total: true },
};

export function censusCounty(noaaState, county) {
  if (noaaState + county === WASHINGTON_DC.noaa) return WASHINGTON_DC.census;
  const number = Number(noaaState);
  const state = number === NOAA_ALASKA ? "02" : CENSUS_STATES[number - 1];
  return state === undefined ? null : state + county;
}

// A line is: 2 digits of state, 3 of county, 2 of what is measured, 4 of year, and then the twelve months. A year that is not complete is left out.
export function addLine(byYear, line, total) {
  const words = line.trim().split(/\s+/);
  if (words.length !== MONTHS + 1) return;
  const code = words[0];
  const geoid = censusCounty(code.slice(0, 2), code.slice(2, 5));
  const months = words.slice(1).map(Number);
  if (geoid === null || months.some((value) => value <= MISSING)) return;
  const sum = months.reduce((a, b) => a + b);
  setValue(byYear, Number(code.slice(7, 11)), geoid, Math.round((total ? sum : sum / MONTHS) * 100) / 100);
}

// The file is some 40 MB, so it is read a line at a time.
async function forEachLine(response, each) {
  let rest = "";
  for await (const chunk of response.body.pipeThrough(new TextDecoderStream())) {
    const lines = (rest + chunk).split("\n");
    rest = lines.pop();
    lines.forEach(each);
  }
  if (rest) each(rest);
}

export async function climateDataset(fetcher, name) {
  const { file, label, format, total } = CLIMATE[name];
  const listing = await (await fetchOk(fetcher, DIRECTORY)).text();
  // The files' names end in the day they were made
  const found = listing.match(new RegExp(`climdiv-${file}-v[0-9.]+-[0-9]{8}`));
  if (!found) throw new Error(`NOAA's list of files has no ${file} file`);
  const byYear = new Map();
  await forEachLine(await fetchOk(fetcher, DIRECTORY + found[0]), (line) => addLine(byYear, line, total));
  return makeDataset(byYear, { label, format, source: "NOAA" });
}
