// What the Worker keeps in the database besides the stock data: settings (the Schwab tokens, a lock, when the dividends were last asked for) and a log of
// what each run did. Both tables are made by schema.sql.

import { DATA_VERSION_SETTING, LOCK_SECONDS, RUNS_KEPT, RUNS_SHOWN } from "./config.js";

export async function getSetting(db, key) {
  const row = await db.prepare("SELECT value FROM cloud_settings WHERE key = ?1").bind(key).first();
  return row ? row.value : null;
}

export async function setSetting(db, key, value) {
  await db.prepare("INSERT OR REPLACE INTO cloud_settings (key, value) VALUES (?1, ?2)").bind(key, value).run();
}

/** A statement that says the data has changed: it adds one to the data version. Put it in the batch that writes the data, so that both are saved or neither,
 *  and a reader of the API who sees the same version before and after knows that nothing was written in between. */
export function bumpVersion(db) {
  return db.prepare(`INSERT INTO cloud_settings (key, value) VALUES (?1, '1')
                       ON CONFLICT (key) DO UPDATE SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT)`).bind(DATA_VERSION_SETTING);
}

/** Takes the lock if no other run has it (or the one that had it should have finished long ago). Returns whether it was taken. */
export async function acquireLock(db, nowSeconds) {
  await db.prepare("INSERT OR IGNORE INTO cloud_settings (key, value) VALUES ('lock', '0')").run();
  const result = await db.prepare("UPDATE cloud_settings SET value = ?1 WHERE key = 'lock' AND CAST(value AS INTEGER) < ?2")
    .bind(String(nowSeconds + LOCK_SECONDS), nowSeconds).run();
  return result.meta.changes === 1;
}

export async function releaseLock(db) {
  await db.prepare("UPDATE cloud_settings SET value = '0' WHERE key = 'lock'").run();
}

/** Writes down a run: when it started, what it was about, and how it went. Keeps the last RUNS_KEPT. */
export async function noteRun(db, started, what, result) {
  await db.batch([
    db.prepare("INSERT INTO cloud_runs (started, what, result) VALUES (?1, ?2, ?3)").bind(started, what, result),
    db.prepare("DELETE FROM cloud_runs WHERE id <= (SELECT MAX(id) FROM cloud_runs) - ?1").bind(RUNS_KEPT),
  ]);
}

export async function recentRuns(db) {
  const answer = await db.prepare("SELECT started, what, result FROM cloud_runs ORDER BY id DESC LIMIT ?1").bind(RUNS_SHOWN).all();
  return answer.results;
}
