// Freddie Mac's weekly mortgage rates, from FRED (it needs a key, FRED_API_KEY: https://fred.stlouisfed.org/docs/api/api_key.html), in percent.

import { FRED_URL } from "../config.js";
import { getText, numberOrNull, replaceSeries, startDay } from "./series.js";

const SERIES = [["MORTGAGE30US", "30Y"], ["MORTGAGE15US", "15Y"]];

/** The rows [date, "freddie-mac-mortgage-rate", term, value] from FRED's observations of a series; FRED marks a missing one "." and it has no row. */
export function mortgageRows(observations, term) {
  return observations.map((observation) => [observation.date, "freddie-mac-mortgage-rate", term, numberOrNull(observation.value)])
    .filter((row) => row[3] !== null);
}

export async function updateMortgageRates(env, today) {
  const from = await startDay(env.DB, "freddie-mac-mortgage-rate", today);
  const rows = [];
  for (const [id, term] of SERIES) {
    const url = `${FRED_URL}?${new URLSearchParams({ series_id: id, api_key: env.FRED_API_KEY, file_type: "json", observation_start: from, observation_end: today })}`;
    const answer = JSON.parse(await getText(url, {}, "FRED"));
    if (!Array.isArray(answer.observations)) throw new Error(`FRED did not answer with observations: ${answer.error_message || "no reason given"}`);
    rows.push(...mortgageRows(answer.observations, term));
  }
  const written = await replaceSeries(env.DB, "freddie-mac-mortgage-rate", from, rows);
  return `${written} rates from ${from}`;
}
