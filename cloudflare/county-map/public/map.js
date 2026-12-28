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
  "Federal spending (USAspending)": [
    ["spending/contracts", "Federal contracts per resident"],
    ["spending/grants", "Federal grants per resident"],
    ["spending/all", "All federal awards per resident"],
  ],
  "Weather (NOAA)": [
    ["noaa/temperature", "Average temperature"],
    ["noaa/high-temperature", "Average daily high temperature"],
    ["noaa/low-temperature", "Average daily low temperature"],
    ["noaa/precipitation", "Precipitation"],
  ],
};

const NO_DATA_COLOR = "#c8c8c8";
const SVG = "http://www.w3.org/2000/svg";
const TITLE_HEIGHT = 30;            // above the map
const BAR_AREA = 160;               // to the right of it, for the color bar and its label
const LEGEND_HEIGHT = 30;           // below it, for "no data"
const BAR_WIDTH = 18;
const BAR_SHARE = 0.6;              // the color bar is this much of the map's height
const MILLION = 1000000;
const SHOW_CENTS_BELOW = 10;        // dollar amounts smaller than this are written with their cents
const TICK_GAP = 14;                // the closest a tick's name may be to the name of an end of the bar
const EXTREME_LINE = 12;            // the highest and lowest values are written this far under the names of the bar's ends
const DOT_RADIUS = 2.5;             // a city's dot, and half the side of an airport's square
const STAR_RADIUS = 5;              // a military base's star, to its points
const STAR_INNER = 2;               // and to the corners between them
const GRADIENT_STEPS = 40;          // the color bar is drawn as this many shades
const TICKS = 6;                    // about how many values the color bar names
const SEARCH_RESULTS = 200;         // the most tables a search lists
const MOST_ZOOM = 12;               // how many times larger the map can be made
const LEAST_ZOOM = 0.5;             // and how much smaller than its full size
const ZOOM_STEP = 1.5;              // what one press of + or − multiplies or divides by
const PAN_SHARE = 0.25;             // one press of an arrow moves this much of what is in view
const WHEEL_ZOOM = 0.01;            // how much each unit of a pinch's (or Ctrl + wheel's) movement zooms
// The paper a saved picture can be made for: name, width and height in inches (sideways, as the map is wider than it is tall), and dots an inch
const PAPERS = [
  ["5 × 7 in", 7, 5, 300],
  ["8.5 × 11 in (letter)", 11, 8.5, 300],
  ["8.5 × 14 in (legal)", 14, 8.5, 300],
  ["A4", 11.69, 8.27, 300],
  ["11 × 17 in (tabloid)", 17, 11, 300],
  ["18 × 24 in (poster)", 24, 18, 200],
  ["24 × 36 in (poster)", 36, 24, 150],      // fewer dots: a browser cannot make a picture of any size
];
const DEFAULT_PAPER = 1;
const PAPER_MARGIN = 0.25;          // inches left white around the map
const INCHES_PER_METER = 39.3701;
const PNG_HEADER_END = 33;          // a PNG file's signature and first part, after which the dots per meter can go
const DRAG_STARTS = 3;              // the pointer moves this many pixels before it is a drag, not a click or a hover

const element = (id) => document.getElementById(id);
let shapes = null;                  // the outlines (shapes.json)
let catalog = null;                 // the Census's variables, fetched when first wanted
let data = null;                    // the statistic on the map, as shown (perhaps adjusted for inflation)
let fetched = null;                 // and as the server gave it
let prices = null;                  // the price index, fetched when first wanted
let view = { zoom: 1, x: 0, y: 0 }; // the map is drawn zoom times larger, moved by (x, y)
let marks = [];                     // the symbols and names on the map, which stay one size as it is zoomed
let scale = null;                   // { low, high, log }
let paths = new Map();              // county code -> its <path>
let drawnSet = "";                  // which counties are drawn, to know when to draw them again
let asked = 0;                      // counts the requests, so that a late answer is not drawn over a newer one
const parts = {};                   // the pieces of the drawing that change
// The styles the page's style sheet gives the drawing, which a saved picture needs written into it
const PICTURE_STYLES = ["display", "fill", "stroke", "stroke-width", "stroke-opacity", "stroke-dasharray", "stroke-linejoin", "paint-order", "font-size"];
const LAYERS = ["districts", "cities", "airports", "bases", "reservations"];      // each has a checkbox of the same name

function make(name, attributes, parent) {
  const node = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (parent) parent.append(node);
  return node;
}

function formatted(value) {
  const whole = { maximumFractionDigits: 0 };
  const one = { minimumFractionDigits: 1, maximumFractionDigits: 1 };
  if (data.format === "dollars") {
    const cents = Math.abs(value) < SHOW_CENTS_BELOW && !Number.isInteger(value);      // or $0.40 would be "$0"
    return (value < 0 ? "-$" : "$") + Math.abs(value).toLocaleString("en-US", cents ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : whole);
  }
  if (data.format === "percent") return value.toLocaleString("en-US", one) + "%";
  return value.toLocaleString("en-US", data.format === "count" ? whole : one);
}

// The same, in few enough characters for the color bar: $20,000,000,000 is "$20B".
function short(value) {
  if (Math.abs(value) < MILLION) return formatted(value);
  const text = value.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });
  return data.format === "dollars" ? `$${text}` : text;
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

function drawFrame() {
  const svg = element("map");
  // The screen leaves out the room above the map for the title, which only a saved picture has
  svg.setAttribute("viewBox", `0 ${TITLE_HEIGHT} ${shapes.width + BAR_AREA} ${shapes.height + LEGEND_HEIGHT}`);
  parts.title = make("text", { class: "title", x: shapes.width / 2, y: 20, "text-anchor": "middle" }, svg);
  // The map is drawn inside a window of its own size; zooming and panning move it under the window
  const frame = make("g", { transform: `translate(0 ${TITLE_HEIGHT})` }, svg);
  const window = make("clipPath", { id: "window" }, make("defs", {}, frame));
  make("rect", { width: shapes.width, height: shapes.height }, window);
  parts.window = make("g", { class: "view", "clip-path": "url(#window)" }, frame);
  make("rect", { width: shapes.width, height: shapes.height, fill: "transparent" }, parts.window);      // so that the sea can be dragged
  const map = make("g", {}, parts.window);
  parts.map = map;
  parts.counties = make("g", {}, map);
  // The districts' lines go out into the water, so only what is within the states is drawn. The state lines go over them.
  const within = make("clipPath", { id: "within-states" }, make("defs", {}, map));
  make("path", { d: shapes.states.join("") }, within);
  parts.districts = make("g", { "clip-path": "url(#within-states)" }, map);
  for (const d of shapes.districts) make("path", { class: "district", d }, parts.districts);
  for (const d of shapes.states) make("path", { class: "state", d }, map);
  parts.reservations = make("g", {}, map);
  for (const { d, name } of shapes.reservations) {
    make("title", {}, make("path", { class: "reservation", d }, parts.reservations)).textContent = name;
  }
  parts.bases = make("g", { class: "place" }, map);
  for (const [x, y, short, name, side] of shapes.bases) {
    const mark = makeMark(x, y, parts.bases);
    make("title", {}, make("path", { class: "base symbol", d: star() }, mark)).textContent = name;
    if (side) placeName(mark, short, side);
  }
  parts.cities = make("g", { class: "place" }, map);
  for (const [x, y, name, side] of shapes.cities) {
    const mark = makeMark(x, y, parts.cities);
    make("circle", { r: DOT_RADIUS }, mark);
    placeName(mark, name, side);
  }
  parts.airports = make("g", { class: "place" }, map);
  for (const [x, y, code, name, side] of shapes.airports) {
    const mark = makeMark(x, y, parts.airports);
    const square = { class: "symbol", x: -DOT_RADIUS, y: -DOT_RADIUS, width: 2 * DOT_RADIUS, height: 2 * DOT_RADIUS, transform: "rotate(45)" };
    make("title", {}, make("rect", square, mark)).textContent = name;
    if (side) placeName(mark, code, side);
  }
  parts.bar = make("g", {}, svg);
  const legend = make("g", { transform: `translate(${shapes.width / 2 - 35} ${shapes.height + TITLE_HEIGHT + 8})` }, svg);
  make("rect", { class: "none", width: 24, height: 12, fill: NO_DATA_COLOR }, legend);
  make("text", { x: 32, y: 10 }, legend).textContent = "no data";
  parts.legend = legend;
}

// A group at a place on the map, for its symbol and name
function makeMark(x, y, parent) {
  const node = make("g", { transform: `translate(${x} ${y})` }, parent);
  marks.push({ node, x, y });
  return node;
}

function placeName(mark, name, side) {
  const [dx, dy, anchor] = { right: [4, 3.5, "start"], left: [-4, 3.5, "end"], above: [0, -5, "middle"], below: [0, 12, "middle"] }[side];
  make("text", { x: dx, y: dy, "text-anchor": anchor }, mark).textContent = name;
}

// A five-pointed star's path, around (0, 0)
function star() {
  const points = Array.from({ length: 10 }, (_, i) => {
    const radius = i % 2 ? STAR_INNER : STAR_RADIUS;
    const angle = (i * Math.PI) / 5;
    return `${(radius * Math.sin(angle)).toFixed(1)},${(-radius * Math.cos(angle)).toFixed(1)}`;
  });
  return `M${points.join("L")}Z`;
}

// ---- Zooming and panning

function withinZoom(zoom) {
  return Math.min(MOST_ZOOM, Math.max(LEAST_ZOOM, zoom));
}

// Show the map as the view says: enlarged, it is kept over the whole window; made smaller, it is kept in the middle
function showView() {
  view.zoom = withinZoom(view.zoom);
  const room = { x: shapes.width * (1 - view.zoom), y: shapes.height * (1 - view.zoom) };      // below zero when enlarged
  view.x = view.zoom < 1 ? room.x / 2 : Math.min(0, Math.max(room.x, view.x));
  view.y = view.zoom < 1 ? room.y / 2 : Math.min(0, Math.max(room.y, view.y));
  parts.map.setAttribute("transform", `translate(${view.x} ${view.y}) scale(${view.zoom})`);
  element("map").style.setProperty("--zoom", view.zoom);       // the lines' widths are divided by it
  element("map").classList.toggle("zoomed", view.zoom > 1);
  for (const { node, x, y } of marks) node.setAttribute("transform", `translate(${x} ${y}) scale(${1 / view.zoom})`);
}

// Zoom by a factor, keeping the point (x, y) of the window where it is
function zoomBy(factor, x = shapes.width / 2, y = shapes.height / 2) {
  const zoom = withinZoom(view.zoom * factor);
  const change = zoom / view.zoom;
  view = { zoom, x: x - (x - view.x) * change, y: y - (y - view.y) * change };
  showView();
}

function panBy(dx, dy) {
  view = { zoom: view.zoom, x: view.x + dx, y: view.y + dy };
  showView();
}

// Where in the map's window an event of the pointer is, in the drawing's units
function inWindow(event) {
  const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(element("map").getScreenCTM().inverse());
  return { x: point.x, y: point.y - TITLE_HEIGHT };
}

function setUpZooming() {
  const press = (id, action) => element(id).addEventListener("click", action);
  press("zoom-in", () => zoomBy(ZOOM_STEP));
  press("zoom-out", () => zoomBy(1 / ZOOM_STEP));
  // an arrow moves the view that way, so the map goes the other way
  press("pan-left", () => panBy(shapes.width * PAN_SHARE, 0));
  press("pan-right", () => panBy(-shapes.width * PAN_SHARE, 0));
  press("pan-up", () => panBy(0, shapes.height * PAN_SHARE));
  press("pan-down", () => panBy(0, -shapes.height * PAN_SHARE));
  press("whole-map", () => { view = { zoom: 1, x: 0, y: 0 }; showView(); });

  const window = parts.window;
  // A pinch on a trackpad comes as a wheel with Ctrl; a plain wheel is left to scroll the page
  window.addEventListener("wheel", (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    const { x, y } = inWindow(event);
    zoomBy(Math.exp(-event.deltaY * WHEEL_ZOOM), x, y);
  }, { passive: false });

  let drag = null;                  // where the pointer was last, while it is down
  window.addEventListener("pointerdown", (event) => {
    drag = { at: inWindow(event), clientX: event.clientX, clientY: event.clientY, moving: false };
  });
  window.addEventListener("pointermove", (event) => {
    if (!drag || view.zoom <= 1) return;
    if (!drag.moving) {
      if (Math.hypot(event.clientX - drag.clientX, event.clientY - drag.clientY) < DRAG_STARTS) return;
      drag.moving = true;
      window.setPointerCapture(event.pointerId);      // to go on dragging outside the map
      element("map").classList.add("dragging");
    }
    const at = inWindow(event);
    panBy(at.x - drag.at.x, at.y - drag.at.y);
    drag.at = at;
  });
  for (const end of ["pointerup", "pointercancel"]) {
    window.addEventListener(end, () => { drag = null; element("map").classList.remove("dragging"); });
  }
}

function showCountyBorders() {
  element("map").classList.toggle("no-county-borders", !element("counties").checked);
}

function showLayers() {
  for (const layer of LAYERS) parts[layer].style.display = element(layer).checked ? "" : "none";
}

function drawBar() {
  parts.bar.replaceChildren();
  const height = shapes.height * BAR_SHARE;
  const top = TITLE_HEIGHT + (shapes.height - height) / 2;
  const left = shapes.width + 5;
  const gradient = make("linearGradient", { id: "colors", x1: 0, y1: 1, x2: 0, y2: 0 }, make("defs", {}, parts.bar));
  const transform = scale.log ? Math.log : (x) => x;
  const inverse = scale.log ? Math.exp : (x) => x;
  for (let i = 0; i <= GRADIENT_STEPS; i++) {
    const share = i / GRADIENT_STEPS;
    const value = inverse(transform(scale.low) + share * (transform(scale.high) - transform(scale.low)));
    make("stop", { offset: share, "stop-color": colorOf(scale, value) }, gradient);
  }
  make("rect", { x: left, y: top, width: BAR_WIDTH, height, fill: "url(#colors)", stroke: "#000", "stroke-width": 0.8 }, parts.bar);
  const yOf = (value) => top + height * (1 - barPosition(scale, value));
  const tick = (value, text) => {
    const y = yOf(value);
    make("line", { x1: left + BAR_WIDTH, x2: left + BAR_WIDTH + 4, y1: y, y2: y, stroke: "#000", "stroke-width": 0.8 }, parts.bar);
    make("text", { x: left + BAR_WIDTH + 7, y: y + 4 }, parts.bar).textContent = text;
  };
  // An end that some values are beyond says so: "≥ $150,000"
  const ends = [];
  if (scale.below) ends.push([scale.low, "≤ "]);
  if (scale.above) ends.push([scale.high, "≥ "]);
  for (const [value, sign] of ends) tick(value, sign + short(value));
  // Under the name of each end, the actual highest or lowest value of any county in any year
  const extremes = [[scale.high, `highest: ${short(scale.highest)}`], [scale.low, `lowest: ${short(scale.lowest)}`]];
  for (const [end, text] of extremes) {
    make("text", { class: "extreme", x: left + BAR_WIDTH + 7, y: yOf(end) + 4 + EXTREME_LINE }, parts.bar).textContent = text;
  }
  for (const value of ticks()) {
    // clear of the names of the ends, and of the lines under them
    const clear = (end) => yOf(value) - yOf(end) >= TICK_GAP + EXTREME_LINE || yOf(end) - yOf(value) >= TICK_GAP;
    if (ends.every(([end]) => clear(end)) && extremes.every(([end]) => clear(end))) tick(value, short(value));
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

// What the map shows: "median household income (ACS)"
function describe() {
  return `${data.label} (${data.source})`;
}

// Draw the year the slider is at
function drawYear() {
  if (!data) return;
  const index = Number(element("year").value);
  const year = data.years[index];
  element("current").textContent = year + (data.notes[year] ? ` (${data.notes[year]})` : "");
  const national = data.national[index];
  element("national").textContent = `${data.nationalName}: ${national === null ? "no figure" : formatted(national)}`;
  parts.title.textContent = `${describe()} ${year} — ${element("national").textContent}`;
  const values = new Map();
  data.values[index].forEach((value, i) => {
    if (value !== null) values.set(data.geoids[i], value);
  });
  drawCounties(countiesFor(values));
  let missing = false;
  for (const [code, path] of paths) {
    const value = values.get(code);
    const none = value === undefined;
    missing ||= none;
    path.classList.toggle("none", none);
    const color = none ? NO_DATA_COLOR : colorOf(scale, value);
    path.setAttribute("fill", color);
    path.style.setProperty("--fill", color);
    const name = (shapes.counties[code] ?? shapes.retired[code]).name;
    path.firstChild.textContent = `${name}: ${value === undefined ? "no data" : formatted(value)}`;
  }
  parts.legend.style.display = missing ? "" : "none";
}

function redrawScale() {
  if (!data) return;
  scale = makeScale(data.values, element("log").checked, data.oneColorScheme);
  element("log").disabled = scale.signed;       // a log scale has no values below zero
  element("map").classList.toggle("signed", scale.signed);
  drawBar();
  drawYear();
}

// ---- Saving the picture

// A copy of the map as it is on the screen (year, zoom and layers), to stand by itself in a file: the styles are written into
// it, since a file does not have the page's, and it has the title. width and height are of its drawing, in its own units.
function copyOfMap() {
  const svg = element("map");
  const { width } = svg.viewBox.baseVal;
  const height = svg.viewBox.baseVal.height + TITLE_HEIGHT;
  const copy = svg.cloneNode(true);
  const originals = svg.querySelectorAll("*");
  copy.querySelectorAll("*").forEach((node, i) => {
    const style = getComputedStyle(originals[i]);
    for (const property of PICTURE_STYLES) node.style.setProperty(property, style.getPropertyValue(property));
  });
  copy.setAttribute("viewBox", `0 0 ${width} ${height}`);
  copy.querySelector(".title").style.display = "inline";
  copy.removeAttribute("class");
  copy.removeAttribute("id");
  copy.style.cssText = `font-family: ${getComputedStyle(document.body).fontFamily}`;
  return { copy, width, height };
}

// The chosen paper, and how many inches each unit of the drawing is when it is as large as fits within the margins
function paperFor(width, height) {
  const [, paperWidth, paperHeight, dots] = PAPERS[Number(element("paper").value)];
  const inchesPerUnit = Math.min((paperWidth - 2 * PAPER_MARGIN) / width, (paperHeight - 2 * PAPER_MARGIN) / height);
  return { paperWidth, paperHeight, dots, inchesPerUnit };
}

function download(blob, ending) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  const name = `county-map ${data.label} ${data.years[Number(element("year").value)]}`.replace(/[^A-Za-z0-9 -]+/g, "").slice(0, 120);
  link.download = `${name}.${ending}`;
  link.click();
}

// An SVG file of the chosen paper's size, with the map in the middle of it. The county tooltips come along.
function saveSvg() {
  const { copy, width, height } = copyOfMap();
  const { paperWidth, paperHeight, inchesPerUnit } = paperFor(width, height);
  const page = { width: paperWidth / inchesPerUnit, height: paperHeight / inchesPerUnit };      // in the drawing's units
  const x = (width - page.width) / 2;
  const y = (height - page.height) / 2;
  copy.setAttribute("width", `${paperWidth}in`);
  copy.setAttribute("height", `${paperHeight}in`);
  copy.setAttribute("viewBox", `${x} ${y} ${page.width} ${page.height}`);
  copy.prepend(make("rect", { x, y, width: page.width, height: page.height, fill: "#fff" }));
  download(new Blob([new XMLSerializer().serializeToString(copy)], { type: "image/svg+xml" }), "svg");
}

// A PNG file for the chosen paper: the copy painted in the middle of a white page
async function savePng() {
  const { copy, width, height } = copyOfMap();
  const { paperWidth, paperHeight, dots, inchesPerUnit } = paperFor(width, height);
  const fit = inchesPerUnit * dots;
  copy.setAttribute("width", width * fit);       // (the lines and letters are drawn at the paper's dots, not enlarged later)
  copy.setAttribute("height", height * fit);
  const picture = new Image();
  picture.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(copy))}`;
  await picture.decode();
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(paperWidth * dots);
  canvas.height = Math.round(paperHeight * dots);
  const context = canvas.getContext("2d");
  context.fillStyle = "#fff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(picture, (canvas.width - width * fit) / 2, (canvas.height - height * fit) / 2, width * fit, height * fit);
  const png = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!png) throw new Error("this browser cannot make a picture that large");
  download(await withDotsPerInch(png, dots), "png");
}

// The PNG with its "pHYs" part added, which says how many dots it has to a meter, so that it prints at the paper's size
async function withDotsPerInch(png, dots) {
  const part = new DataView(new ArrayBuffer(21));       // length, "pHYs", across, down, unit, check
  const perMeter = Math.round(dots * INCHES_PER_METER);
  part.setUint32(0, 9);
  [..."pHYs"].forEach((letter, i) => part.setUint8(4 + i, letter.charCodeAt(0)));
  part.setUint32(8, perMeter);
  part.setUint32(12, perMeter);
  part.setUint8(16, 1);                                  // the unit is the meter
  part.setUint32(17, crc32(new Uint8Array(part.buffer, 4, 13)));
  return new Blob([png.slice(0, PNG_HEADER_END), part, png.slice(PNG_HEADER_END)], { type: "image/png" });
}

// The check that ends each part of a PNG file
function crc32(bytes) {
  let crc = 0xffffffff;
  for (const byte of bytes) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return (crc ^ 0xffffffff) >>> 0;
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

// The statistic as it is to be shown: dollar amounts adjusted for inflation, if that is asked for
async function asShown(dataset) {
  const box = element("inflation");
  box.disabled = dataset.format !== "dollars";
  if (box.disabled || !box.checked) return dataset;
  prices ??= await fetchJson("/api/prices");
  return inDollarsOf(dataset, prices);
}

async function changeInflation() {
  if (!fetched) return;
  try {
    data = await asShown(fetched);
  } catch (error) {
    element("inflation").checked = false;
    element("status").textContent = `Could not get the price index: ${error.message}`;
    return;
  }
  element("status").textContent = describe();
  redrawScale();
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
    // A statistic that starts out on a log scale checks the box; going on to another one unchecks it again
    if (answer.log || fetched?.log) element("log").checked = Boolean(answer.log);
    fetched = answer;
    data = await asShown(answer);
    if (number !== asked) return;
    const slider = element("year");
    slider.max = data.years.length - 1;
    slider.value = nearest(data.years, before);
    element("lowest").textContent = data.years[0];
    element("highest").textContent = data.years.at(-1);
    status.textContent = describe();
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
  setUpZooming();
  options(element("paper"), PAPERS.map(([name], i) => [i, name]));
  element("paper").value = DEFAULT_PAPER;
  const saving = (save) => async () => {
    if (!data) return;
    try {
      await save();
    } catch (error) {
      element("status").textContent = `Could not save the picture: ${error.message}`;
    }
  };
  element("save").addEventListener("click", saving(savePng));
  element("save-svg").addEventListener("click", saving(saveSvg));
  menu.addEventListener("change", chooseMeasure);
  element("year").addEventListener("input", drawYear);
  element("log").addEventListener("change", redrawScale);
  element("inflation").addEventListener("change", changeInflation);
  for (const layer of LAYERS) element(layer).addEventListener("change", showLayers);
  showLayers();
  element("counties").addEventListener("change", showCountyBorders);
  showCountyBorders();
  element("search").addEventListener("input", showTables);
  element("search").addEventListener("change", chooseField);      // Enter, after a search that leaves the table wanted
  element("table").addEventListener("change", () => { showFields(); chooseField(); });
  element("field").addEventListener("change", chooseField);
  element("percent").addEventListener("change", chooseField);
  chooseMeasure();
}

start();
