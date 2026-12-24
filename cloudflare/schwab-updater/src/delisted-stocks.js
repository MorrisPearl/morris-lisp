// The stocks that no longer trade, looked for once a month: the tables delisted_stocks and delisted_asked of the market history, and those stocks' prices in
// weekly_prices. The screens of days in the past have them (company-screen-as-of), and so do the tests of ways of choosing stocks, which without them would
// count only the companies that lasted.
//
// Finding them is Python (lisp_interp/lisp_delisted_stocks.py, which says how it is done), run in a container (containers.js) by
// container-jobs/delisted_stocks_job.py. The container asks this Worker's API what the database has, finds what has changed, and holds it in parts; this Workflow
// saves each part as it comes. What happened is a line in the log of updates.

import { DELISTED_LOOKS, DELISTED_TRIES, DELISTED_WAIT } from "./config.js";
import { counted, runAndLog, runReadingJob } from "./container-job.js";
import { bumpVersion } from "./store.js";

const COLUMNS = ["ticker", "cik", "name", "industry", "fmp_industry", "last_day", "last_close", "ended", "value_at_end", "sic"];

/** The items of a JSON list of lists (?1), as columns: json_extract(value, '$[0]'), ... */
function picks(count) {
  return Array.from({ length: count }, (_, i) => `json_extract(value, '$[${i}]')`).join(", ");
}

/** Saves a part, as delisted_stocks_job.py lays it out: all of it or, if anything goes wrong, nothing. Saving it again changes nothing.
 *
 *  What was found of a company before gives way to what was found now. If its stock trades after all, that leaves it without prices, and forgetting that Schwab
 *  was asked for them (weekly_prices_asked) has the next daily update ask for all of them. */
export async function saveDelistedPart(db, part) {
  if (part.columns.join() !== COLUMNS.join()) throw new Error(`the container's stocks have other columns than the database: ${part.columns.join(", ")}`);
  const companies = JSON.stringify(part.asked.map(([cik]) => cik));
  const tickers = JSON.stringify(part.stocks.map(([ticker]) => ticker));
  const foundBefore = "SELECT ticker FROM delisted_stocks WHERE cik IN (SELECT value FROM json_each(?1))";
  await db.batch([
    db.prepare(`DELETE FROM weekly_prices WHERE ticker IN (${foundBefore})`).bind(companies),
    db.prepare(`DELETE FROM weekly_prices_asked WHERE ticker IN (${foundBefore})`).bind(companies),
    db.prepare("DELETE FROM delisted_stocks WHERE cik IN (SELECT value FROM json_each(?1))").bind(companies),
    db.prepare(`INSERT OR REPLACE INTO delisted_asked (cik, note) SELECT ${picks(2)} FROM json_each(?1)`).bind(JSON.stringify(part.asked)),
    db.prepare(`INSERT OR REPLACE INTO delisted_stocks (${COLUMNS.join(", ")}) SELECT ${picks(COLUMNS.length)} FROM json_each(?1)`).bind(JSON.stringify(part.stocks)),
    db.prepare("DELETE FROM weekly_prices WHERE ticker IN (SELECT value FROM json_each(?1))").bind(tickers),        // (Schwab's, from when it traded)
    ...part.blocks.map((block) => db.prepare(`INSERT OR REPLACE INTO weekly_prices (ticker, period, close) SELECT ${picks(3)} FROM json_each(?1)`).bind(block)),
    bumpVersion(db),
  ]);
}

/** What was saved, in words, from how many of each there were in each part. */
function described(saved) {
  const total = (name) => saved.reduce((sum, one) => sum + one[name], 0);
  return `saved ${counted(total("stocks"), "stock")} that no longer trade, new or changed, and what was found of ${counted(total("others"), "other firm")}`;
}

/** The Workflow: saves what has changed. Writes a line in the log of updates, and returns it. */
export async function updateDelistedStocks(env, step, { clock = () => new Date() } = {}) {
  const save = async (part) => {
    await saveDelistedPart(env.DB, part);
    return { stocks: part.stocks.length, others: part.asked.length - part.stocks.length };
  };
  const container = env.DELISTED_CONTAINER.getByName("delisted-stocks");
  const job = { tries: DELISTED_TRIES, looks: DELISTED_LOOKS, wait: DELISTED_WAIT, save, describe: described };
  return runAndLog(env, step, "delisted stocks", async () => runReadingJob(env, step, container, job), clock);
}
