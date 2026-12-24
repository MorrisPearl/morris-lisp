// The purchases of companies' officers, directors and large owners, brought up to date every day: the database insider-purchases (insiders-schema.sql), which
// insider-screen reads.
//
// An insider reports a purchase to the SEC on a Form 4, within two business days. The SEC publishes all the forms of a quarter as one file, some days after the
// quarter ends; until then each form is read by itself. Reading them is Python (lisp_interp/lisp_insider_purchases.py), run in a container (containers.js) by
// container-jobs/insider_purchases_job.py. The container asks this Worker's API what the database has, reads what it hasn't, and holds it in parts; this
// Workflow saves each part as it comes, so a day that stops halfway has saved what it had, and the next day carries on. An empty database is filled the same
// way, from 2016: about 60 parts, in some 40 minutes. What happened is a line in the log of updates.

import { INSIDER_LOOKS, INSIDER_TRIES, INSIDER_WAIT } from "./config.js";
import { counted, runAndLog, runReadingJob } from "./container-job.js";
import { bumpVersion } from "./store.js";

const COLUMNS = ["accession", "line", "filed", "traded", "cik", "company", "ticker", "insider_cik", "insider", "role", "title", "owners", "security", "shares",
                 "price", "owned_after", "planned", "footnotes"];

/** Saves a part, as insider_purchases_job.py lays it out: all of it or, if anything goes wrong, nothing. Saving it again changes nothing. A quarter's file has
 *  every form of the quarter, so it takes the place of those that were read one at a time. */
export async function savePart(db, part) {
  if (part.columns.join() !== COLUMNS.join()) throw new Error(`the container's purchases have other columns than the database: ${part.columns.join(", ")}`);
  const picks = COLUMNS.map((_, i) => `json_extract(value, '$[${i}]')`).join(", ");
  const statements = [];
  if (part.quarter) {
    statements.push(
      db.prepare("DELETE FROM insider_purchases WHERE filed >= ?1 AND filed < ?2").bind(part.first, part.after),
      db.prepare("DELETE FROM insider_forms_read WHERE filed >= ?1 AND filed < ?2").bind(part.first, part.after),
      db.prepare("INSERT OR REPLACE INTO insider_quarters (quarter, purchases, last_filed) VALUES (?1, ?2, ?3)").bind(part.quarter, part.count, part.last_filed),
    );
  } else {
    statements.push(db.prepare("INSERT OR REPLACE INTO insider_forms_read (accession, filed) SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]') FROM json_each(?1)")
      .bind(JSON.stringify(part.forms)));
  }
  for (const block of part.blocks) {
    statements.push(db.prepare(`INSERT OR REPLACE INTO insider_purchases (${COLUMNS.join(", ")}) SELECT ${picks} FROM json_each(?1)`).bind(block));
  }
  await db.batch([...statements, bumpVersion(db)]);
}

/** What was saved, in words, from what each part was. */
function described(saved) {
  const total = (name) => saved.reduce((sum, one) => sum + one[name], 0);
  const quarters = saved.filter((one) => one.quarter).length;
  const pieces = [...(quarters ? [counted(quarters, "quarter")] : []), ...(total("forms") ? [counted(total("forms"), "form")] : [])];
  const unreadable = total("unreadable");
  return `saved ${counted(total("count"), "purchase")}, from ${pieces.join(" and ") || "no forms"}${unreadable ? ` (${counted(unreadable, "form")} could not be read)` : ""}`;
}

/** The Workflow: saves what the database hasn't. Writes a line in the log of updates, and returns it. */
export async function updateInsiderPurchases(env, step, { clock = () => new Date() } = {}) {
  const save = async (part) => {
    await savePart(env.INSIDERS_DB, part);
    return { quarter: part.quarter ?? null, forms: part.forms?.length ?? 0, unreadable: part.unreadable?.length ?? 0, count: part.count };
  };
  const container = env.INSIDER_CONTAINER.getByName("insider-purchases");
  const job = { tries: INSIDER_TRIES, looks: INSIDER_LOOKS, wait: INSIDER_WAIT, save, describe: described };
  return runAndLog(env, step, "insider purchases", async () => runReadingJob(env, step, container, job), clock);
}
