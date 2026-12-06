// SOFR and its averages and index, from the New York Fed's API (no key needed), as financial-data--update-sofr stores them. In percent, as the Fed publishes them.

import { NYFED_RATES_URL } from "../config.js";
import { getText, numberOrNull, replaceSeries, startDay } from "./series.js";

async function records(path, from, to) {
  const url = `${NYFED_RATES_URL}/${path}/search.json?${new URLSearchParams({ startDate: from, endDate: to })}`;
  const answer = JSON.parse(await getText(url, { headers: { Accept: "application/json" } }, "the New York Fed"));
  if (!Array.isArray(answer.refRates)) throw new Error("the New York Fed did not answer with rates");
  return answer.refRates;
}

/** The rows [date, instrument, term, value] that SOFR's records (secured/sofr) and its averages' (secured/sofrai) make. */
export function sofrRows(sofr, averages) {
  const rows = [];
  const add = (day, instrument, term, value) => {
    const number = numberOrNull(value);
    if (number !== null) rows.push([day, instrument, term, number]);
  };
  for (const record of sofr) add(record.effectiveDate, "sofr", "ON", record.percentRate);
  for (const record of averages) {
    add(record.effectiveDate, "sofr-average", "30D", record.average30day);
    add(record.effectiveDate, "sofr-average", "90D", record.average90day);
    add(record.effectiveDate, "sofr-average", "180D", record.average180day);
    add(record.effectiveDate, "sofr-index", "", record.index);
  }
  return rows;
}

export async function updateSofr(env, today) {
  const from = await startDay(env.DB, "sofr%", today);
  const rows = sofrRows(await records("secured/sofr", from, today), await records("secured/sofrai", from, today));
  const written = await replaceSeries(env.DB, "sofr%", from, rows);
  return `${written} rates from ${from}`;
}
