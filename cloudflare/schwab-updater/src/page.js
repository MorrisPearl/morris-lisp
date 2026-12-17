// The two pages: the password, and the page that says how the updates stand and has the buttons.

import { MARKET_TIME_ZONE, MILLISECONDS_PER_SECOND, SECONDS_PER_DAY, WARN_WHEN_DAYS_LEFT } from "./config.js";
import { endOfPeriod, nextPeriod } from "./dates.js";

const STYLE = `
  :root { color-scheme: light dark; --good: #1a7f37; --warn: #9a6700; --bad: #cf222e; --line: #8884; }
  body { font: 16px/1.5 system-ui, sans-serif; max-width: 56rem; margin: 0 auto; padding: 1rem 16px 3rem; }
  h1 { font-size: 1.4rem; } h2 { font-size: 1.1rem; margin-top: 2rem; }
  .box { border: 1px solid var(--line); border-radius: 8px; padding: 0.75rem 1rem; margin: 0.75rem 0; }
  .good { border-left: 6px solid var(--good); } .warn { border-left: 6px solid var(--warn); } .bad { border-left: 6px solid var(--bad); }
  button, .button { font: inherit; padding: 0.5rem 1rem; border-radius: 6px; border: 1px solid var(--line); background: Canvas; color: CanvasText;
                    cursor: pointer; text-decoration: none; display: inline-block; }
  .primary { background: #0969da; color: white; border-color: #0969da; }
  table { border-collapse: collapse; width: 100%; } td, th { text-align: left; padding: 0.25rem 0.5rem; border-bottom: 1px solid var(--line); }
  .small { font-size: 0.85rem; opacity: 0.8; } input { font: inherit; padding: 0.4rem; }
  .number { text-align: right; } td { vertical-align: top; } .scroll { overflow-x: auto; }
  form { display: inline; }
`;

function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function layout(title, body) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escapeHtml(title)}</title><style>${STYLE}</style></head><body>${body}</body></html>`;
}

function atMarketTime(seconds) {
  return new Date(seconds * MILLISECONDS_PER_SECOND).toLocaleString("en-US", { timeZone: MARKET_TIME_ZONE, dateStyle: "medium", timeStyle: "short" });
}

/** A page with a sentence and a way back: what Schwab's return gets, which may come without the page's cookie, so it shows nothing of the data. */
export function messagePage(text, good = false) {
  return layout("Schwab updater", `
    <h1>Schwab updater</h1>
    <p class="box ${good ? "good" : "bad"}">${escapeHtml(text)}</p>
    <p><a class="button" href="/">Open the page</a></p>`);
}

export function loginPage(message = "") {
  return layout("Schwab updater", `
    <h1>Schwab updater</h1>
    ${message ? `<p class="box bad">${escapeHtml(message)}</p>` : ""}
    <form method="post" action="/login">
      <p><label>Password <input type="password" name="password" autofocus required></label> <button class="primary">Log in</button></p>
    </form>`);
}

function signInBox(signIn, nowSeconds) {
  const button = `<a class="button primary" href="/schwab/start">Sign in to Schwab</a>`;
  if (signIn.state === "none") {
    return `<div class="box bad"><strong>Not signed in to Schwab.</strong> The updates cannot run until you sign in.<p>${button}</p></div>`;
  }
  if (signIn.state === "expired") {
    return `<div class="box bad"><strong>The Schwab sign-in ran out</strong> on ${atMarketTime(signIn.expires)}. The updates are waiting.<p>${button}</p></div>`;
  }
  const daysLeft = (signIn.expires - nowSeconds) / SECONDS_PER_DAY;
  const style = daysLeft < WARN_WHEN_DAYS_LEFT ? "warn" : "good";
  return `<div class="box ${style}"><strong>Signed in to Schwab</strong> until ${atMarketTime(signIn.expires)} (${daysLeft.toFixed(1)} days left).
    Signing in again starts another 7 days.<p>${button}</p></div>`;
}

/** When a Lisp program was last given an access token, so that you can see it if someone else has the key. */
function tokenGivenText(tokenGiven) {
  if (!tokenGiven) return "The Lisp programs have not asked for this sign-in.";
  return `The Lisp programs last asked for this sign-in on ${atMarketTime(tokenGiven)}. If that was not you, change the key (set-schwab-sign-in-key.sh).`;
}

function countText(number) {
  return Number(number).toLocaleString("en-US");
}

/** How a kind of data stands, as the page says it: whether the stocks are all up to date, or when it was last asked for; nothing for the market series.
 *  Prices are kept for whole weeks and months only, so the week or month that is not over yet is not there, and the page says so. */
function statusOf(key, summary) {
  const progress = key === "weekly" || key === "monthly" ? summary.prices[key] : key === "returns" ? summary.returns : null;
  if (progress) {
    const behind = progress.stocks - progress.asked;
    const wholePeriods = key === "returns" ? `the year ending ${progress.end}` : `whole ${key === "weekly" ? "weeks" : "months"} only; the one starting ${nextPeriod(key, progress.last)} is not over`;
    return behind === 0 ? `up to date (${wholePeriods})` : `${countText(behind)} of ${countText(progress.stocks)} stocks behind (${wholePeriods})`;
  }
  if (key === "fmp") {
    const { stocks, never, share, oldest } = summary.fmp;
    if (never === stocks) return "not yet asked about";
    const started = never > 0 ? `${countText(never)} of ${countText(stocks)} stocks not yet asked about; ` : "";
    return `${started}${countText(share)} stocks a day, the ones asked longest ago (the oldest on ${oldest})`;
  }
  if (key === "dividends") return summary.dividendsDay ? `asked for on ${summary.dividendsDay}` : "not yet asked for";
  return "";
}

/** The last day a kind of data covers: for prices by the week or the month, the last day of the last whole one (a week is named in the table for its Monday). */
function lastDay(kind) {
  const isPeriod = kind.key === "weekly" || kind.key === "monthly";
  return kind.last && isPeriod ? endOfPeriod(kind.key, kind.last) : kind.last;
}

/** The table of what the database has: for each kind of data, its earliest and latest day, how many rows, and how it stands. */
function coverageTable(summary) {
  const rows = summary.coverage.map((kind) => "<tr>" + [
    `<td>${escapeHtml(kind.name)}</td>`, `<td>${escapeHtml(kind.first ?? "none")}</td>`, `<td>${escapeHtml(lastDay(kind) ?? "none")}</td>`,
    `<td class="number">${countText(kind.rows)}</td>`, `<td class="small">${escapeHtml(statusOf(kind.key, summary))}</td>`,
  ].join("") + "</tr>").join("");
  return `<table><tr><th>Data</th><th>Earliest</th><th>Latest</th><th class="number">Rows</th><th>Status</th></tr>${rows}</table>`;
}

/** The result of an update, a part to a line: "Treasury par yields: 140 yields from 2026-11-20; SOFR ...". */
function resultLines(result) {
  return String(result).split("; ").map(escapeHtml).join("<br>");
}

export function statusPage(summary, nowSeconds, flash = "") {
  const runs = summary.runs.map((run) =>
    `<tr><td class="small">${escapeHtml(atMarketTime(Date.parse(run.started) / MILLISECONDS_PER_SECOND))}</td><td>${escapeHtml(run.what)}</td><td>${resultLines(run.result)}</td></tr>`).join("");
  return layout("Schwab updater", `
    <h1>Schwab updater</h1>
    ${flash ? `<p class="box">${escapeHtml(flash)}</p>` : ""}
    ${signInBox(summary.signIn, nowSeconds)}
    <p class="small">${tokenGivenText(summary.tokenGiven)}</p>
    <h2>What the database has</h2>
    <div class="scroll">${coverageTable(summary)}</div>
    <p><form method="post" action="/run"><button>Start an update now</button></form>
       <span class="small">An update also starts by itself every morning. It asks Schwab about the stocks that are behind, a few at a time.</span></p>
    <h2>Recent updates</h2>
    ${runs ? `<table>${runs}</table>` : "<p class=\"small\">None yet.</p>"}
    <p class="small"><form method="post" action="/logout"><button>Log out</button></form></p>`);
}
