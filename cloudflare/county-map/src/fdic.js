// The FDIC's Summary of Deposits: every bank branch's deposits on June 30 of each year from 1994, added up by county. No key is needed.

import { fetchOk, makeDataset, setValue, NATIONAL } from "./dataset.js";

const API = "https://api.fdic.gov/banks/sod";
const FIRST_YEAR = 1994;
const MOST_COUNTIES = 10000;            // more than there are, to have them all in one answer
const YEARS_AT_ONCE = 6;                // the years are asked for together, this many (a Worker has 6 connections)
const DOLLARS_PER_UNIT = 1000;          // the FDIC's deposits are in thousands of dollars

export async function depositsDataset(fetcher, thisYear, branches) {
  const byYear = new Map();
  const addYear = async (year) => {
    const url = `${API}?filters=YEAR:${year}&agg_by=STCNTYBR&agg_sum_fields=DEPSUMBR&agg_limit=${MOST_COUNTIES}&format=json`;
    const answer = await (await fetchOk(fetcher, url)).json();
    for (const { data } of answer.data) {
      const geoid = String(data.STCNTYBR).padStart(5, "0");
      setValue(byYear, year, geoid, branches ? data.count : data.sum_DEPSUMBR * DOLLARS_PER_UNIT);
    }
    if (answer.data.length) {       // all branches, the territories' too
      setValue(byYear, year, NATIONAL, branches ? answer.totals.count : answer.totals.sum_DEPSUMBR * DOLLARS_PER_UNIT);
    }
  };
  for (let first = FIRST_YEAR; first <= thisYear; first += YEARS_AT_ONCE) {
    const count = Math.min(YEARS_AT_ONCE, thisYear - first + 1);
    await Promise.all(Array.from({ length: count }, (_, i) => addYear(first + i)));
  }
  return makeDataset(byYear, {
    label: branches ? "bank branches" : "deposits at bank branches in the county",
    format: branches ? "count" : "dollars", source: "FDIC",
  });
}
