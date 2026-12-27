// The page: a menu of statistics, a slider of the years that the chosen one has, and a map of the counties colored by it.
"use strict";

const MENU = {
  "Census (American Community Survey)": [
    ["acs/median-household-income", "Median household income"],
    ["acs/per-capita-income", "Per capita income"],
    ["acs/poverty-rate", "Poverty rate"],
    ["acs/unemployment-rate", "Unemployment rate"],
    ["acs/labor-force-participation", "Labor force participation"],
    ["acs/bachelors-degree-or-higher", "Bachelor's degree or higher"],
    ["acs/median-home-value", "Median home value"],
    ["acs/median-gross-rent", "Median gross rent"],
    ["acs/homeownership-rate", "Homeownership rate"],
    ["acs/vacancy-rate", "Vacancy rate"],
    ["acs/population", "Population"],
    ["acs/population-density", "Population density"],
    ["acs/households", "Households"],
    ["acs/median-age", "Median age"],
    ["acs/under-18", "Under 18"],
    ["acs/65-or-over", "65 or over"],
    ["acs/foreign-born", "Foreign born"],
    ["acs/white-non-hispanic", "White, not Hispanic"],
    ["acs/black", "Black"],
    ["acs/asian", "Asian"],
    ["acs/hispanic", "Hispanic"],
    ["any", "Any other Census field…"],
  ],
  "House prices (Zillow)": [
    ["zillow/value", "Typical house value"],
    ["zillow/change", "Change in house value from the year before"],
  ],
  "Jobs (Bureau of Labor Statistics)": [
    ["bls/unemployment-rate", "Unemployment rate (BLS)"],
    ["bls/jobs", "Jobs"],
    ["bls/weekly-wage", "Average weekly pay"],
  ],
  "Banks (FDIC)": [
    ["fdic/deposits", "Deposits at bank branches"],
    ["fdic/branches", "Number of bank branches"],
  ],
  "Weather (NOAA)": [
    ["noaa/temperature", "Average temperature"],
    ["noaa/precipitation", "Precipitation"],
  ],
};

// The colors of matplotlib's "viridis", at every tenth of the way
const VIRIDIS = ["#440154", "#482475", "#414487", "#355f8d", "#2a788e", "#21918c", "#22a884", "#44bf70", "#7ad151", "#bddf26", "#fde725"];
const NO_DATA_COLOR = "#c8c8c8";
const SVG = "http://www.w3.org/2000/svg";
const TITLE_HEIGHT = 30;            // above the map
const BAR_AREA = 130;               // to the right of it, for the color bar and its label
const LEGEND_HEIGHT = 30;           // below it, for "no data"
const BAR_WIDTH = 18;
const BAR_SHARE = 0.6;              // the color bar is this much of the map's height
const MILLION = 1000000;
const TICKS = 6;                    // about how many values the color bar names
const SEARCH_RESULTS = 200;         // the most tables a search lists

const element = (id) => document.getElementById(id);
let shapes = null;                  // the outlines (shapes.json)
let catalog = null;                 // the Census's variables, fetched when first wanted
let data = null;                    // the statistic on the map
let scale = null;                   // { low, high, log }
let paths = new Map();              // county code -> its <path>
let drawnSet = "";                  // which counties are drawn, to know when to draw them again
let asked = 0;                      // counts the requests, so that a late answer is not drawn over a newer one
const parts = {};                   // the pieces of the drawing that change

function make(name, attributes, parent) {
  const node = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (parent) parent.append(node);
  return node;
}

function formatted(value) {
  const whole = { maximumFractionDigits: 0 };
  const one = { minimumFractionDigits: 1, maximumFractionDigits: 1 };
  if (data.format === "dollars") return (value < 0 ? "-$" : "$") + Math.abs(value).toLocaleString("en-US", whole);
  if (data.format === "percent") return value.toLocaleString("en-US", one) + "%";
  return value.toLocaleString("en-US", data.format === "count" ? whole : one);
}

// The same, in few enough characters for the color bar: $20,000,000,000 is "$20B".
function short(value) {
  if (Math.abs(value) < MILLION) return formatted(value);
  const text = value.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });
  return data.format === "dollars" ? `$${text}` : text;
}

// 0 to 1, where a value is on the color scale
function position(value) {
  const transform = scale.log ? Math.log : (x) => x;
  const span = transform(scale.high) - transform(scale.low);
  return span ? Math.min(1, Math.max(0, (transform(value) - transform(scale.low)) / span)) : 0.5;
}

function color(value) {
  const at = position(value) * (VIRIDIS.length - 1);
  const below = Math.min(Math.floor(at), VIRIDIS.length - 2);
  const channel = (hex, i) => parseInt(hex.slice(1 + 2 * i, 3 + 2 * i), 16);
  const mixed = [0, 1, 2].map((i) => Math.round(channel(VIRIDIS[below], i) + (at - below) * (channel(VIRIDIS[below + 1], i) - channel(VIRIDIS[below], i))));
  return `rgb(${mixed.join(",")})`;
}

// The values the color bar names: round numbers for a plain scale; for a log one, 1, 2 and 5 times the powers of 10.
function ticks() {
  const { low, high, log } = scale;
  if (log) {
    const found = [];
    for (let power = Math.floor(Math.log10(low)); power <= Math.ceil(Math.log10(high)); power++) {
      for (const times of [1, 2, 5]) found.push(times * 10 ** power);
    }
    const inside = found.filter((value) => value >= low && value <= high);
    const every = Math.ceil(inside.length / TICKS);
    return inside.filter((_, i) => i % every === 0);
  }
  if (high === low) return [low];
  const rough = (high - low) / TICKS;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((times) => times * power).find((size) => size >= rough);
  const found = [];
  for (let value = Math.ceil(low / step) * step; value <= high; value += step) found.push(value);
  return found;
}

// The lowest and highest value of all the years (only those above 0 on a log scale)
function makeScale() {
  const log = element("log").checked;
  let low = Infinity;
  let high = -Infinity;
  for (const year of data.values) {
    for (const value of year) {
      if (value === null || (log && value <= 0)) continue;
      low = Math.min(low, value);
      high = Math.max(high, value);
    }
  }
  if (low > high) return { low: 1, high: 1, log };
  return { low, high, log };
}

function drawFrame() {
  const svg = element("map");
  svg.setAttribute("viewBox", `0 0 ${shapes.width + BAR_AREA} ${shapes.height + TITLE_HEIGHT + LEGEND_HEIGHT}`);
  parts.title = make("text", { class: "title", x: shapes.width / 2, y: 20, "text-anchor": "middle" }, svg);
  const map = make("g", { transform: `translate(0 ${TITLE_HEIGHT})` }, svg);
  parts.counties = make("g", {}, map);
  for (const d of shapes.states) make("path", { class: "state", d }, map);
  parts.bar = make("g", {}, svg);
  const legend = make("g", { transform: `translate(${shapes.width / 2 - 35} ${shapes.height + TITLE_HEIGHT + 8})` }, svg);
  make("rect", { width: 24, height: 12, fill: NO_DATA_COLOR }, legend);
  make("text", { x: 32, y: 10 }, legend).textContent = "no data";
  parts.legend = legend;
}

function drawBar() {
  parts.bar.replaceChildren();
  const height = shapes.height * BAR_SHARE;
  const top = TITLE_HEIGHT + (shapes.height - height) / 2;
  const left = shapes.width + 5;
  const gradient = make("linearGradient", { id: "viridis", x1: 0, y1: 1, x2: 0, y2: 0 }, make("defs", {}, parts.bar));
  VIRIDIS.forEach((hex, i) => make("stop", { offset: i / (VIRIDIS.length - 1), "stop-color": hex }, gradient));
  make("rect", { x: left, y: top, width: BAR_WIDTH, height, fill: "url(#viridis)", stroke: "#000", "stroke-width": 0.8 }, parts.bar);
  for (const value of ticks()) {
    const y = top + height * (1 - position(value));
    make("line", { x1: left + BAR_WIDTH, x2: left + BAR_WIDTH + 4, y1: y, y2: y, stroke: "#000", "stroke-width": 0.8 }, parts.bar);
    make("text", { x: left + BAR_WIDTH + 7, y: y + 4 }, parts.bar).textContent = short(value);
  }
  // A long name of a Census field is cut short here; the whole of it is in the tooltip and the menus.
  const name = data.label.length > 70 ? data.label.slice(0, 69) + "…" : data.label;
  const x = shapes.width + BAR_AREA - 12;
  make("text", { x, y: top + height / 2, "text-anchor": "middle", transform: `rotate(-90 ${x} ${top + height / 2})` }, parts.bar).textContent = name;
}

// The counties to draw for a year's values: today's, unless some values are for counties since replaced (Connecticut's before 2022). Then those are
// drawn, and today's counties on the same ground that have no value of their own are left out.
function countiesFor(values) {
  const old = [...values.keys()].filter((code) => !shapes.counties[code] && shapes.retired[code]);
  const covered = new Set(old.flatMap((code) => shapes.retired[code].covers));
  const current = Object.keys(shapes.counties).filter((code) => values.has(code) || !covered.has(code));
  return [...current, ...old];
}

function drawCounties(codes) {
  const key = codes.join();
  if (key === drawnSet) return;
  drawnSet = key;
  paths = new Map();
  parts.counties.replaceChildren();
  for (const code of codes) {
    const county = shapes.counties[code] ?? shapes.retired[code];
    const path = make("path", { class: "county", d: county.d }, parts.counties);
    make("title", {}, path);
    paths.set(code, path);
  }
}

// Draw the year the slider is at
function drawYear() {
  if (!data) return;
  const index = Number(element("year").value);
  const year = data.years[index];
  element("current").textContent = year + (data.notes[year] ? ` (${data.notes[year]})` : "");
  parts.title.textContent = `${data.source} ${year}`;
  const national = data.national[index];
  element("national").textContent = `${data.nationalName}: ${national === null ? "no figure" : formatted(national)}`;
  const values = new Map();
  data.values[index].forEach((value, i) => {
    if (value !== null) values.set(data.geoids[i], value);
  });
  drawCounties(countiesFor(values));
  let missing = false;
  for (const [code, path] of paths) {
    const value = values.get(code);
    const none = value === undefined || (scale.log && value <= 0);
    missing ||= none;
    path.setAttribute("fill", none ? NO_DATA_COLOR : color(value));
    const name = (shapes.counties[code] ?? shapes.retired[code]).name;
    path.firstChild.textContent = `${name}: ${value === undefined ? "no data" : formatted(value)}`;
  }
  parts.legend.style.display = missing ? "" : "none";
}

function redrawScale() {
  if (!data) return;
  scale = makeScale();
  drawBar();
  drawYear();
}

async function fetchJson(address) {
  const response = await fetch(address);
  const answer = await response.json().catch(() => ({ error: `the server answered ${response.status}` }));
  if (!response.ok) throw new Error(answer.error);
  return answer;
}

// Where in the years the one nearest to the year is; the first, if there is no year yet.
function nearest(years, year) {
  if (year === null) return 0;
  const distance = (i) => Math.abs(years[i] - year);
  return years.reduce((best, _, i) => (distance(i) < distance(best) ? i : best), 0);
}

// Fetch the chosen statistic and show it, staying as near as it can to the year being looked at.
async function load(source, name, percent) {
  const number = ++asked;
  const status = element("status");
  status.textContent = "Loading… (the first time anyone asks for a statistic can take a little while)";
  element("map").style.opacity = 0.4;
  try {
    const answer = await fetchJson(`/api/data?${new URLSearchParams({ source, name, percent: percent ? "1" : "0" })}`);
    if (number !== asked) return;
    if (!answer.years.length) throw new Error("There is no county data for this field.");
    const before = data ? data.years[Number(element("year").value)] : null;
    data = answer;
    const slider = element("year");
    slider.max = data.years.length - 1;
    slider.value = nearest(data.years, before);
    element("lowest").textContent = data.years[0];
    element("highest").textContent = data.years.at(-1);
    status.textContent = data.label;
    redrawScale();
  } catch (error) {
    if (number !== asked) return;
    status.textContent = `Could not get it: ${error.message}`;
  }
  element("map").style.opacity = 1;
}

// ---- The menus

function options(select, entries) {
  select.replaceChildren(...entries.map(([value, text]) => new Option(text, value)));
}

function chooseField() {
  load("acs", `${element("table").value}_${element("field").value}E`, element("percent").checked);
}

function showFields() {
  const table = catalog.tables.find((entry) => entry[0] === element("table").value);
  options(element("field"), table[2].map(([field, label]) => [field, label]));
}

// The tables whose number or subject has every word of the search
function showTables() {
  const words = element("search").value.toLowerCase().split(/\s+/).filter(Boolean);
  const found = catalog.tables.filter(([id, concept]) => words.every((word) => `${id} ${concept}`.toLowerCase().includes(word)));
  if (!found.length) {
    element("status").textContent = "No table has all those words.";
    return;
  }
  const before = element("table").value;
  options(element("table"), found.slice(0, SEARCH_RESULTS).map(([id, concept]) => [id, `${concept} (${id})`]));
  element("status").textContent = `${found.length} tables` + (found.length > SEARCH_RESULTS ? `, the first ${SEARCH_RESULTS} listed` : "");
  if (found.some(([id]) => id === before)) element("table").value = before;
  showFields();
}

async function chooseMeasure() {
  const choice = element("measure").value;
  element("census").hidden = choice !== "any";
  if (choice !== "any") {
    const [source, name] = choice.split("/");
    load(source, name, false);
    return;
  }
  element("status").textContent = "Loading the Census's list of variables…";
  try {
    catalog ??= await fetchJson("/api/catalog");
  } catch (error) {
    element("status").textContent = `Could not get the list: ${error.message}`;
    return;
  }
  showTables();
  chooseField();
}

async function start() {
  const menu = element("measure");
  for (const [group, entries] of Object.entries(MENU)) {
    const part = document.createElement("optgroup");
    part.label = group;
    part.append(...entries.map(([value, text]) => new Option(text, value)));
    menu.append(part);
  }
  menu.value = "acs/median-household-income";      // (a browser may bring back an earlier choice)
  element("status").textContent = "Loading the map…";
  shapes = await fetchJson("shapes.json");
  drawFrame();
  menu.addEventListener("change", chooseMeasure);
  element("year").addEventListener("input", drawYear);
  element("log").addEventListener("change", redrawScale);
  element("search").addEventListener("input", showTables);
  element("search").addEventListener("change", chooseField);      // Enter, after a search that leaves the table wanted
  element("table").addEventListener("change", () => { showFields(); chooseField(); });
  element("field").addEventListener("change", chooseField);
  element("percent").addEventListener("change", chooseField);
  chooseMeasure();
}

start();
