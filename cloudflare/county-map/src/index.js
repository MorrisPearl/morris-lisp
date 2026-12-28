// The county map page's server. The page (public/) asks it for:
//
//   /api/catalog                      every variable of the Census's American Community Survey, and the years each was asked
//   /api/prices                       the Consumer Price Index by year (src/prices.js), for inflation-adjusted dollars
//   /api/data?source=S&name=N         a statistic for every county in each year (src/dataset.js); source is acs, zillow, bls, fdic, noaa or spending
//
// Each answer is made from its source the first time it is asked for, and kept in R2 until it is too old.

import { makeCatalog, measureOf, censusDataset } from "./census.js";
import { houseValues, economyValues } from "./cloud-databases.js";
import { NATIONAL } from "./dataset.js";
import { depositsDataset } from "./fdic.js";
import { climateDataset, CLIMATE } from "./noaa.js";
import { spendingDataset, SPENDING } from "./spending.js";
import { prices } from "./prices.js";

const CACHE_VERSION = "v2";             // change it when the form of an answer changes, so that old ones are not used
const PUERTO_RICO = "72";             // its counties' codes begin with this
const MILLISECONDS_PER_DAY = 24 * 60 * 60 * 1000;
const DAYS_TO_KEEP = { catalog: 7, acs: 30, zillow: 1, bls: 1, fdic: 30, noaa: 7, spending: 30, prices: 7 };

// The answer kept under the key, or else the one make() gives, which is then kept. If it cannot be made, an old one is better than none.
async function kept(env, key, days, make) {
  const path = `${CACHE_VERSION}/${key}.json`;
  const old = await env.CACHE.get(path);
  if (old && Date.now() - old.uploaded.getTime() < days * MILLISECONDS_PER_DAY) return old.text();
  try {
    const text = JSON.stringify(await make());
    await env.CACHE.put(path, text);
    return text;
  } catch (error) {
    if (old) return old.text();
    throw error;
  }
}

function catalogText(env, fetcher) {
  return kept(env, "catalog", DAYS_TO_KEEP.catalog, () => makeCatalog(fetcher, new Date().getFullYear()));
}

// County code (or NATIONAL) -> square meters of land, from the outlines the page draws
async function landAreas(env, origin) {
  const shapes = await (await env.ASSETS.fetch(new URL("/shapes.json", origin))).json();
  const states = Object.entries(shapes.counties).filter(([geoid]) => !geoid.startsWith(PUERTO_RICO));
  const country = states.reduce((sum, [, county]) => sum + county.area, 0);
  return (geoid) => geoid === NATIONAL ? country : (shapes.counties[geoid] ?? shapes.retired[geoid])?.area;
}

// How to make the answer to a request: { key, make }, or null if there is no such statistic.
async function request(env, fetcher, url) {
  const source = url.searchParams.get("source");
  const name = url.searchParams.get("name") ?? "";
  if (source === "acs") {
    const percent = url.searchParams.get("percent") === "1";
    const catalog = JSON.parse(await catalogText(env, fetcher));
    const measure = measureOf(catalog, name, percent);
    if (!measure) return null;
    return {
      key: `acs/${name}${percent ? "-percent" : ""}`,
      make: async () => {
        const areas = measure.perSquareMile ? await landAreas(env, url) : () => undefined;
        return censusDataset(fetcher, env.CENSUS_API_KEY, catalog, measure, areas);
      },
    };
  }
  const makers = {
    "zillow/value": () => houseValues(env.HOUSING_DB, false),
    "zillow/change": () => houseValues(env.HOUSING_DB, true),
    "bls/unemployment-rate": () => economyValues(env.ECONOMY_DB, "unemployment-rate"),
    "bls/jobs": () => economyValues(env.ECONOMY_DB, "jobs"),
    "bls/weekly-wage": () => economyValues(env.ECONOMY_DB, "weekly-wage"),
    "fdic/deposits": () => depositsDataset(fetcher, new Date().getFullYear(), false),
    "fdic/branches": () => depositsDataset(fetcher, new Date().getFullYear(), true),
  };
  for (const climate of Object.keys(CLIMATE)) makers[`noaa/${climate}`] = () => climateDataset(fetcher, climate);
  for (const kind of Object.keys(SPENDING)) makers[`spending/${kind}`] = () => spendingDataset(fetcher, new Date(), kind);
  const key = `${source}/${name}`;
  return Object.hasOwn(makers, key) ? { key, make: makers[key] } : null;
}

function json(text, status = 200) {
  return new Response(text, { status, headers: { "content-type": "application/json" } });
}

export async function handle(incoming, env, fetcher) {
  const url = new URL(incoming.url);
  try {
    if (url.pathname === "/api/catalog") return json(await catalogText(env, fetcher));
    if (url.pathname === "/api/prices") return json(await kept(env, "prices", DAYS_TO_KEEP.prices, () => prices(fetcher, env.BLS_API_KEY, new Date().getFullYear())));
    if (url.pathname === "/api/data") {
      const asked = await request(env, fetcher, url);
      if (!asked) return json(JSON.stringify({ error: "There is no such statistic." }), 404);
      return json(await kept(env, asked.key, DAYS_TO_KEEP[url.searchParams.get("source")], asked.make));
    }
  } catch (error) {
    console.error(error);
    return json(JSON.stringify({ error: error.message }), 502);
  }
  return new Response("Not found", { status: 404 });
}

export default {
  fetch: (incoming, env) => handle(incoming, env, (url, options) => fetch(url, options)),
};
