// The Worker: a page to sign in to Schwab from anywhere, and a job, every morning, that fetches the stock data Schwab has and the database lacks.
//
//   GET  /                 the page: how the sign-in and the data stand (the password page, if you are not logged in)
//   POST /login, /logout   the password
//   GET  /schwab/start     sends you to Schwab's sign-in page
//   GET  /schwab/callback  where Schwab sends you back, with a code that is traded for tokens
//   POST /run              starts an update now (the daily one is started by the cron trigger)
//   GET  /status.json      what the page shows, as data
//   POST /schwab/token, /schwab/sign-in   the Schwab sign-in, for the Lisp programs (handout.js; they have their own key, SCHWAB_SIGN_IN_KEY)
//   /api/ping, /api/tables, /api/query   the database, read-only, for the Lisp programs (api.js; they have their own key, DATABASE_KEY)

import { handleApi } from "./api.js";
import { handleHandout } from "./handout.js";
import { LOGIN_PENDING_SECONDS, MILLISECONDS_PER_SECOND, COPIES_CRON, MONTHLY_CRON } from "./config.js";
import { loginPage, messagePage, statusPage } from "./page.js";
import { authorizeUrl, signInWithCode } from "./schwab.js";
import { isLoggedIn, loginCookie, logoutCookie, passwordIsRight } from "./session.js";
import { getSetting, setSetting } from "./store.js";
import { marketToday } from "./dates.js";
import { summary } from "./updates.js";

const PENDING_LOGIN_SETTING = "pending_login";
const HTML = { "Content-Type": "text/html; charset=utf-8" };

function html(body, status = 200, headers = {}) {
  return new Response(body, { status, headers: { ...HTML, ...headers } });
}

function redirect(location, headers = {}) {
  return new Response(null, { status: 303, headers: { Location: location, ...headers } });
}

/** Starts an update (the Workflow of workflow.js, which runs on its own as long as it takes). A Workflow's id may be used once: the daily one is named for
 *  the day, so that a trigger that comes twice starts it once. Returns whether it was started. */
async function startUpdate(env, id) {
  return startWorkflow(env.UPDATER, id);
}

async function startWorkflow(workflow, id) {
  try {
    await workflow.create({ id });
    return true;
  } catch {
    return false;      // (there is one with that id already)
  }
}

function uniqueId(kind, now) {
  return `${kind}-${now.toISOString().replace(/[^0-9TZ]/g, "-")}`;
}

/** The address Schwab sends you back to: it must be exactly the one registered for the app at developer.schwab.com. */
function callbackUrl(env, request) {
  return env.CALLBACK_URL || new URL("/schwab/callback", request.url).toString();
}

async function showStatus(env, clock, flash = "") {
  const now = clock();
  return html(statusPage(await summary(env, now), Math.floor(now.getTime() / MILLISECONDS_PER_SECOND), flash));
}

async function startSignIn(env, request, clock) {
  const expires = Math.floor(clock().getTime() / MILLISECONDS_PER_SECOND) + LOGIN_PENDING_SECONDS;
  await setSetting(env.DB, PENDING_LOGIN_SETTING, String(expires));
  return redirect(authorizeUrl(env, callbackUrl(env, request)));
}

/** Where Schwab sends you back. It may come without the page's cookie (the sign-in goes through several windows), so it does not ask for one: only a sign-in
 *  started here, by you, in the last few minutes, is accepted, and only once. */
async function finishSignIn(env, request, clock) {
  const params = new URL(request.url).searchParams;
  const nowSeconds = Math.floor(clock().getTime() / MILLISECONDS_PER_SECOND);
  const pendingUntil = Number(await getSetting(env.DB, PENDING_LOGIN_SETTING));
  await setSetting(env.DB, PENDING_LOGIN_SETTING, "0");
  if (!(pendingUntil >= nowSeconds)) return html(messagePage("That sign-in was not started on the page, or took too long. Start it again from the page."), 400);
  if (params.get("error")) return html(messagePage(`Schwab did not sign you in: ${params.get("error_description") || params.get("error")}`), 400);
  const code = params.get("code");
  if (!code) return html(messagePage("Schwab did not send a sign-in code."), 400);
  try {
    await signInWithCode(env, code, callbackUrl(env, request), nowSeconds);
  } catch (error) {
    return html(messagePage(`Signing in failed: ${error.message}`), 502);
  }
  await startUpdate(env, uniqueId("sign-in", clock()));        // (start fetching at once)
  return html(messagePage("Signed in to Schwab. The update has started: it asks about the stocks a few at a time, and takes under an hour. Open the page to see how it goes.", true));
}

async function handle(request, env, clock) {
  const url = new URL(request.url);
  const post = request.method === "POST";

  if (post && url.pathname === "/login") {
    const form = await request.formData();
    if (await passwordIsRight(env, String(form.get("password") || ""))) return redirect("/", { "Set-Cookie": await loginCookie(env, clock().getTime()) });
    return html(loginPage("That is not the password."), 401);
  }
  if (url.pathname.startsWith("/api/")) return handleApi(request, env, url);        // (has its own key, not the page's password)
  if (url.pathname === "/schwab/token" || url.pathname === "/schwab/sign-in") {              // (so do these)
    const nowSeconds = Math.floor(clock().getTime() / MILLISECONDS_PER_SECOND);
    return handleHandout(request, env, url, nowSeconds, () => startUpdate(env, uniqueId("sign-in", clock())));
  }
  if (url.pathname === "/schwab/callback") return finishSignIn(env, request, clock);
  if (!(await isLoggedIn(env, request, clock().getTime()))) return html(loginPage(), 401);

  if (post && url.pathname === "/logout") return redirect("/", { "Set-Cookie": logoutCookie() });
  if (post && url.pathname === "/run") {
    const started = await startUpdate(env, uniqueId("manual", clock()));
    return showStatus(env, clock, started ? "An update has started. It runs by itself, for as long as it takes; reload this page to see how far it is." : "The update could not be started.");
  }
  if (url.pathname === "/schwab/start") return startSignIn(env, request, clock);
  if (url.pathname === "/status.json") return Response.json(await summary(env, clock()));
  if (url.pathname === "/") return showStatus(env, clock);
  return html(loginPage("There is nothing at that address."), 404);
}

/** The Worker. The tests give it a clock of their own. */
export function makeWorker(clock = () => new Date()) {
  return {
    async fetch(request, env) {
      return handle(request, env, clock);
    },

    async scheduled(event, env) {
      if (event.cron === MONTHLY_CRON) {
        await startWorkflow(env.HOUSE_PRICES, "house-prices-" + marketToday(clock()));
        await startWorkflow(env.LOCAL_ECONOMY, "local-economy-" + marketToday(clock()));
        await startWorkflow(env.DELISTED_STOCKS, "delisted-stocks-" + marketToday(clock()));
      } else if (event.cron === COPIES_CRON) {
        await startWorkflow(env.DATABASE_COPIES, "database-copies-" + marketToday(clock()));
      } else {
        await startUpdate(env, "daily-" + marketToday(clock()));
        await startWorkflow(env.INSIDER_PURCHASES, "insider-purchases-" + marketToday(clock()));
      }
    },
  };
}

export default makeWorker();
