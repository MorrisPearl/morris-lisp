// The Schwab sign-in, for the Lisp programs (lisp_schwab.py is the client). Schwab keeps only the latest sign-in of an app, so there is one, and it is kept
// here: the programs have none of their own, and ask for an access token, good for 30 minutes at most, when they need one.
//
//   POST /schwab/token     {"refused": "..."}             -> {"access_token", "access_expires"}     a current access token
//   POST /schwab/sign-in   {"code": "...", "callback": "https://127.0.0.1"} -> {"sign_in_expires"}   finishes a sign-in that was started on the Mac
//
// (The times are in seconds since 1970. "refused" is for a token given before that Schwab would not take, and is otherwise left out.)
//
// WHOEVER HAS THE KEY TO THIS CAN TRADE IN THE SCHWAB ACCOUNTS. It is a key of its own (the secret SCHWAB_SIGN_IN_KEY, sent as "Authorization: Bearer ..."):
// the key to the database does not open this, nor does the page's password. The refresh token, which is good for 7 days, is never given to anyone.

import { SchwabHttpError, SignInError, accessToken, loadTokens, signInWithCode } from "./schwab.js";
import { hasKey } from "./session.js";
import { setSetting } from "./store.js";

export const TOKEN_GIVEN_SETTING = "schwab_token_given";      // when a token was last given out (the page shows it)

const HTTP_BAD_REQUEST = 400;
const HTTP_UNAUTHORIZED = 401;
const HTTP_NOT_FOUND = 404;
const HTTP_SIGN_IN_NEEDED = 409;
const HTTP_SERVER_ERROR = 500;         // (this and up: the server's own trouble, which may pass)
const HTTP_BAD_GATEWAY = 502;
const HTTP_UNAVAILABLE = 503;

function reply(body, status = 200) {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

async function giveToken(env, body, nowSeconds) {
  await accessToken(env, nowSeconds, { refused: body.refused });        // (renews the saved one, if need be)
  const { access_token, access_expires } = await loadTokens(env);
  await setSetting(env.DB, TOKEN_GIVEN_SETTING, String(nowSeconds));
  return reply({ access_token, access_expires });
}

/** Schwab's window on the Mac ends with a code, which can be used once. The Mac sends it here, and the tokens it buys never leave. */
async function finishSignIn(env, body, nowSeconds, startUpdate) {
  if (typeof body.code !== "string" || typeof body.callback !== "string") return reply({ error: "a sign-in needs a code and a callback" }, HTTP_BAD_REQUEST);
  await signInWithCode(env, body.code, body.callback, nowSeconds);
  await startUpdate();
  return reply({ sign_in_expires: (await loadTokens(env)).refresh_expires });
}

/** Answers a request for /schwab/token or /schwab/sign-in: the key is checked first. startUpdate is called after a sign-in, to fetch what was missed. */
export async function handleHandout(request, env, url, nowSeconds, startUpdate) {
  if (!env.SCHWAB_SIGN_IN_KEY) return reply({ error: "the Worker has no key for this yet: run set-schwab-sign-in-key.sh" }, HTTP_UNAVAILABLE);
  if (!(await hasKey(request, env.SCHWAB_SIGN_IN_KEY))) return reply({ error: "the key is missing or wrong" }, HTTP_UNAUTHORIZED);
  if (request.method !== "POST") return reply({ error: "there is nothing at that address" }, HTTP_NOT_FOUND);
  let body;
  try {
    body = (await request.json()) || {};
  } catch {
    return reply({ error: "the request is not JSON" }, HTTP_BAD_REQUEST);
  }
  try {
    if (url.pathname === "/schwab/token") return await giveToken(env, body, nowSeconds);
    return await finishSignIn(env, body, nowSeconds, startUpdate);
  } catch (error) {
    if (error instanceof SignInError) return reply({ error: error.message }, HTTP_SIGN_IN_NEEDED);
    if (error instanceof SchwabHttpError) return reply({ error: error.message }, error.status >= HTTP_SERVER_ERROR ? HTTP_BAD_GATEWAY : HTTP_BAD_REQUEST);
    return reply({ error: "the Worker could not reach Schwab" }, HTTP_BAD_GATEWAY);
  }
}
