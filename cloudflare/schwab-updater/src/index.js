// The Worker: a page to sign in to Schwab from anywhere, and a job, every morning, that fetches the stock data Schwab has and the database lacks.
//
//   GET  /                 the page: how the sign-in and the data stand (the password page, if you are not logged in)
//   POST /login, /logout   the password
//   GET  /schwab/start     sends you to Schwab's sign-in page
//   GET  /schwab/callback  where Schwab sends you back, with a code that is traded for tokens
//   POST /run              starts an update now (the daily one is started by the cron trigger)
//   GET  /status.json      what the page shows, as data

import { LOGIN_PENDING_SECONDS, MILLISECONDS_PER_SECOND } from "./config.js";
import { loginPage, statusPage } from "./page.js";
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
  try {
    await env.UPDATER.create({ id });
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

async function finishSignIn(env, request, clock) {
  const params = new URL(request.url).searchParams;
  const nowSeconds = Math.floor(clock().getTime() / MILLISECONDS_PER_SECOND);
  // (Only a sign-in that was started on this page a moment ago is accepted, so that nobody can send you here with a code of their own.)
  const pendingUntil = Number(await getSetting(env.DB, PENDING_LOGIN_SETTING));
  await setSetting(env.DB, PENDING_LOGIN_SETTING, "0");
  if (!(pendingUntil >= nowSeconds)) return showStatus(env, clock, "That sign-in was not started here, or took too long. Start it again.");
  if (params.get("error")) return showStatus(env, clock, `Schwab did not sign you in: ${params.get("error_description") || params.get("error")}`);
  const code = params.get("code");
  if (!code) return showStatus(env, clock, "Schwab did not send a sign-in code.");
  try {
    await signInWithCode(env, code, callbackUrl(env, request), nowSeconds);
  } catch (error) {
    return showStatus(env, clock, `Signing in failed: ${error.message}`);
  }
  await startUpdate(env, uniqueId("sign-in", clock()));        // (start fetching at once)
  return redirect("/?signed-in=1");
}

async function handle(request, env, clock) {
  const url = new URL(request.url);
  const post = request.method === "POST";

  if (post && url.pathname === "/login") {
    const form = await request.formData();
    if (await passwordIsRight(env, String(form.get("password") || ""))) return redirect("/", { "Set-Cookie": await loginCookie(env, clock().getTime()) });
    return html(loginPage("That is not the password."), 401);
  }
  if (!(await isLoggedIn(env, request, clock().getTime()))) return html(loginPage(), 401);

  if (post && url.pathname === "/logout") return redirect("/", { "Set-Cookie": logoutCookie() });
  if (post && url.pathname === "/run") {
    const started = await startUpdate(env, uniqueId("manual", clock()));
    return showStatus(env, clock, started ? "An update has started. It runs by itself, for as long as it takes; reload this page to see how far it is." : "The update could not be started.");
  }
  if (url.pathname === "/schwab/start") return startSignIn(env, request, clock);
  if (url.pathname === "/schwab/callback") return finishSignIn(env, request, clock);
  if (url.pathname === "/status.json") return Response.json(await summary(env, clock()));
  if (url.pathname === "/") return showStatus(env, clock, url.searchParams.has("signed-in") ? "Signed in to Schwab. Fetching has started." : "");
  return html(loginPage("There is nothing at that address."), 404);
}

/** The Worker. The tests give it a clock of their own. */
export function makeWorker(clock = () => new Date()) {
  return {
    async fetch(request, env) {
      return handle(request, env, clock);
    },

    async scheduled(event, env) {
      await startUpdate(env, "daily-" + marketToday(clock()));
    },
  };
}

export default makeWorker();
