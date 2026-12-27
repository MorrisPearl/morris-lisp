// NOAA's county climate records (nClimDiv): each county's temperature and precipitation every month from 1895. No key is needed.

import { fetchOk, makeDataset, setValue, NATIONAL } from "./dataset.js";

const DIRECTORY = "https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current/";
const MONTHS = 12;
const MISSING = -9;                     // -9.99 (precipitation) and -99.90 (temperature) mean no value

// NOAA numbers the states in its own way: 01 to 48 are the states but Alaska and Hawaii, in the order of the alphabet, and 50 is Alaska.
// These are the Census's codes of the same states, in NOAA's order.
const CENSUS_STATES = ["01", "04", "05", "06", "08", "09", "10", "12", "13", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27",
  "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40", "41", "42", "44", "45", "46", "47", "48", "49", "50", "51", "53",
  "54", "55", "56"];
const NOAA_ALASKA = 50;
const NOAA_NATION = "110";              // NOAA's figure for the 48 contiguous states, in its file of states
const WASHINGTON_DC = { noaa: "18511", census: "11001" };       // NOAA puts it among Maryland's counties

export const CLIMATE = {
  "temperature": { file: "tmpccy", nationFile: "tmpcst", label: "average temperature (°F)", format: "number", total: false },
  "high-temperature": { file: "tmaxcy", nationFile: "tmaxst", label: "average daily high temperature (°F)", format: "number", total: false },
  "low-temperature": { file: "tmincy", nationFile: "tminst", label: "average daily low temperature (°F)", format: "number", total: false },
  "precipitation": { file: "pcpncy", nationFile: "pcpnst", label: "precipitation in the year (inches)", format: "number", total: true },
};

export function censusCounty(noaaState, county) {
  if (noaaState + county === WASHINGTON_DC.noaa) return WASHINGTON_DC.census;
  const number = Number(noaaState);
  const state = number === NOAA_ALASKA ? "02" : CENSUS_STATES[number - 1];
  return state === undefined ? null : state + county;
}

// A line is a code and then the twelve months. In the counties' file the code is 2 digits of state, 3 of county, 2 of what is measured, and 4 of year;
// in the states' file, 3 of state, 1 of division, 2 of what is measured, and 4 of year. { code, value }, or null for a year that is not complete.
function yearValue(line, total) {
  const words = line.trim().split(/\s+/);
  if (words.length !== MONTHS + 1) return null;
  const months = words.slice(1).map(Number);
  if (months.some((value) => value <= MISSING)) return null;
  const sum = months.reduce((a, b) => a + b);
  return { code: words[0], value: Math.round((total ? sum : sum / MONTHS) * 100) / 100 };
}

const yearOfCode = (code) => Number(code.slice(-4));

export function addLine(byYear, line, total) {
  const found = yearValue(line, total);
  const geoid = found && censusCounty(found.code.slice(0, 2), found.code.slice(2, 5));
  if (geoid) setValue(byYear, yearOfCode(found.code), geoid, found.value);
}

export function addNationLine(byYear, line, total) {
  if (!line.startsWith(NOAA_NATION)) return;
  const found = yearValue(line, total);
  if (found) setValue(byYear, yearOfCode(found.code), NATIONAL, found.value);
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
  const { file, nationFile, label, format, total } = CLIMATE[name];
  const listing = await (await fetchOk(fetcher, DIRECTORY)).text();
  const byYear = new Map();
  for (const [kind, add] of [[file, addLine], [nationFile, addNationLine]]) {
    // The files' names end in the day they were made
    const found = listing.match(new RegExp(`climdiv-${kind}-v[0-9.]+-[0-9]{8}`));
    if (!found) throw new Error(`NOAA's list of files has no ${kind} file`);
    await forEachLine(await fetchOk(fetcher, DIRECTORY + found[0]), (line) => add(byYear, line, total));
  }
  return makeDataset(byYear, { label, format, source: "NOAA", nationalName: "Lower 48 states" });
}
