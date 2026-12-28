// The page's color scale (public/scale.js, a script of the browser's, so it is read and run here).

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const source = readFileSync(new URL("../public/scale.js", import.meta.url), "utf8");
const { makeScale, barPosition, colorOf, inDollarsOf } = new Function(`${source}; return { makeScale, barPosition, colorOf, inDollarsOf };`)();

const upTo = (n) => Array.from({ length: n }, (_, i) => i + 1);

test("the colors end at the 1st and 99th percentiles", () => {
  const scale = makeScale([[...upTo(101), null]], false);
  assert.deepEqual([scale.low, scale.high, scale.below, scale.above, scale.signed], [2, 100, true, true, false]);
  assert.equal(colorOf(scale, 1000), colorOf(scale, 100));
  assert.equal(barPosition(scale, 51), 0.5);
});

test("both signs: red below zero, blue above, the same distance the same depth", () => {
  const scale = makeScale([[-2, -1, 0, 4]], true);
  assert.deepEqual([scale.signed, scale.log, scale.low, scale.high], [true, false, -4, 4]);
  assert.equal(colorOf(scale, 0), "rgb(247,247,247)");
  assert.equal(colorOf(scale, 4), "rgb(5,48,97)");
  const [red, , blue] = colorOf(scale, -2).match(/\d+/g).map(Number);
  assert.ok(red > blue);
  assert.equal(colorOf(scale, -100), colorOf(scale, scale.low));       // beyond an end: the end's color
});

test("a log scale, one value, nearly all the same, and no values", () => {
  assert.equal(makeScale([[0, 10, 100]], true).low, 10);
  assert.deepEqual([makeScale([[5]], false).low, makeScale([[5]], false).high], [5, 5]);
  const mostlyZero = makeScale([[...Array(500).fill(0), 9]], false);
  assert.deepEqual([mostlyZero.low, mostlyZero.high], [0, 9]);
  assert.equal(makeScale([[null]], false).high, 1);
});

test("the actual extremes; a statistic that keeps one color scheme", () => {
  const scale = makeScale([[-5, ...upTo(100)]], false, true);
  assert.deepEqual([scale.signed, scale.lowest, scale.highest], [false, -5, 100]);
  assert.equal(barPosition(makeScale([[-5, 1, 10, 100]], true, true), -5), 0);
});

test("dollars adjusted for inflation", () => {
  const dataset = { years: [2000, 2026], values: [[100, null], [100, 50]], national: [200, null], label: "income", format: "dollars" };
  const adjusted = inDollarsOf(dataset, { years: { 2000: 150, 2026: 300 }, baseYear: 2026 });
  assert.deepEqual(adjusted.values, [[200, null], [100, 50]]);
  assert.deepEqual([adjusted.national, adjusted.label], [[400, null], "income, in 2026 dollars"]);
});
