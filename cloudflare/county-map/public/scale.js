// The color scale of a statistic: which values its ends stand for, and the color of a value.
"use strict";

// The colors of matplotlib's "viridis", at every tenth of the way: for a statistic of one sign
const VIRIDIS = ["#440154", "#482475", "#414487", "#355f8d", "#2a788e", "#21918c", "#22a884", "#44bf70", "#7ad151", "#bddf26", "#fde725"];
// Reds below zero and blues above it, nearly white at zero (ColorBrewer's "RdBu"): for a statistic of both signs
const RED_BLUE = ["#67001f", "#b2182b", "#d6604d", "#f4a582", "#fddbc7", "#f7f7f7", "#d1e5f0", "#92c5de", "#4393c3", "#2166ac", "#053061"];
// The colors end at these percentiles of all the county-year values, so that a few extreme counties do not leave the rest looking alike
const LOW_PERCENTILE = 1;
const HIGH_PERCENTILE = 99;

// The value that this percent of the sorted values are at or below
function percentile(sorted, percent) {
  return sorted[Math.round((percent / 100) * (sorted.length - 1))];
}

// The scale of values (a list for each year, with null where there is none):
//   low, high    the values at the two ends of the color bar
//   lowest, highest  the actual extremes of the values
//   below, above whether some values are beyond those ends (they have the end's color)
//   log          a log scale, of the values above 0 only
//   signed       some values are below zero and some above: reds and blues, with the ends the same distance from zero, so that the same size of
//                rise and of fall have the same depth of color (never, if oneColorScheme: a few values below zero among many above it)
function makeScale(years, wantLog, oneColorScheme = false) {
  const all = Float64Array.from(years.flat().filter((value) => value !== null)).sort();
  const signed = !oneColorScheme && all.length > 0 && all[0] < 0 && all.at(-1) > 0;
  const extremes = { lowest: all[0] ?? 1, highest: all.at(-1) ?? 1 };
  const log = wantLog && !signed;
  const values = log ? all.filter((value) => value > 0) : all;
  if (!values.length) return { low: 1, high: 1, ...extremes, below: false, above: false, log, signed: false };
  let low = percentile(values, LOW_PERCENTILE);
  let high = percentile(values, HIGH_PERCENTILE);
  if (low === high) {       // nearly every county has the same value: then the whole range
    low = values[0];
    high = values.at(-1);
  }
  if (signed) {
    high = Math.max(Math.abs(low), Math.abs(high));
    low = -high;
  }
  return { low, high, ...extremes, below: all[0] < low, above: all.at(-1) > high, log, signed };
}

// 0 to 1: how far along the color bar a value is
function barPosition(scale, value) {
  if (scale.log && value <= 0) return 0;       // no logarithm: the low end
  const transform = scale.log ? Math.log : (x) => x;
  const span = transform(scale.high) - transform(scale.low);
  return span ? Math.min(1, Math.max(0, (transform(value) - transform(scale.low)) / span)) : 0.5;
}

// The color at a place (0 to 1) among the colors
function between(colors, place) {
  const at = place * (colors.length - 1);
  const below = Math.min(Math.floor(at), colors.length - 2);
  const channel = (hex, i) => parseInt(hex.slice(1 + 2 * i, 3 + 2 * i), 16);
  const mixed = [0, 1, 2].map((i) => Math.round(channel(colors[below], i) + (at - below) * (channel(colors[below + 1], i) - channel(colors[below], i))));
  return `rgb(${mixed.join(",")})`;
}

function colorOf(scale, value) {
  return between(scale.signed ? RED_BLUE : VIRIDIS, barPosition(scale, value));
}

// A dataset's dollar amounts in the dollars of the price index's latest year: each year's are multiplied by how much prices have
// risen since. prices: { years: { 2009: index, ... }, baseYear }. A year the index does not have has no values.
function inDollarsOf(dataset, prices) {
  const factors = dataset.years.map((year) => (prices.years[year] ? prices.years[prices.baseYear] / prices.years[year] : null));
  const adjust = (value, factor) => (value === null || factor === null ? null : value * factor);
  return {
    ...dataset,
    values: dataset.values.map((values, i) => values.map((value) => adjust(value, factors[i]))),
    national: dataset.national.map((value, i) => adjust(value, factors[i])),
    label: `${dataset.label}, in ${prices.baseYear} dollars`,
  };
}
