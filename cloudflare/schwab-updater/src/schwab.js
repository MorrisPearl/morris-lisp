// Schwab: signing in, keeping the tokens, and asking for data. The same steps as lisp_schwab.py takes.
//
// A sign-in gives an access token (good for 30 minutes) and a refresh token (good for 7 days). The refresh token buys new access tokens, but is not itself
// renewed: after 7 days you have to sign in again by hand. The tokens are kept in the database, encrypted with a key made from Schwab's app secret, so that
// a copy of the database (an export, say) is no use without the secret.

import {
  ACCESS_TOKEN_SAFETY_SECONDS, SCHWAB_API, SCHWAB_AUTHORIZE_URL, SCHWAB_TOKEN_URL, SECONDS_PER_DAY, SIGN_IN_DAYS,
} from "./config.js";
import { getSetting, setSetting } from "./store.js";

const TOKENS_SETTING = "schwab_tokens";
const ERROR_TEXT_LENGTH = 300;
const encoder = new TextEncoder();
const decoder = new TextDecoder();

/** The sign-in is missing, has run out, or was refused: you have to sign in again on the page. */
export class SignInError extends Error {}

/** Schwab answered a request with an error. */
export class SchwabHttpError extends Error {
  constructor(status, message) {
    super(`Schwab says (HTTP ${status}): ${message}`);
    this.status = status;
  }
}

// --- keeping the tokens ---

function toBase64(bytes) {
  return btoa(String.fromCharCode(...new Uint8Array(bytes)));
}

function fromBase64(text) {
  return Uint8Array.from(atob(text), (character) => character.charCodeAt(0));
}

async function encryptionKey(env) {
  const bytes = await crypto.subtle.digest("SHA-256", encoder.encode("token-key:" + env.SCHWAB_CLIENT_SECRET));
  return crypto.subtle.importKey("raw", bytes, "AES-GCM", false, ["encrypt", "decrypt"]);
}

export async function encrypt(env, text) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const sealed = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, await encryptionKey(env), encoder.encode(text));
  return toBase64(iv) + ":" + toBase64(sealed);
}

export async function decrypt(env, sealedText) {
  const [iv, sealed] = sealedText.split(":");
  const bytes = await crypto.subtle.decrypt({ name: "AES-GCM", iv: fromBase64(iv) }, await encryptionKey(env), fromBase64(sealed));
  return decoder.decode(bytes);
}

/** The saved tokens -- {access_token, refresh_token, access_expires, refresh_expires}, the expiries in seconds since 1970 -- or null if there are none. */
export async function loadTokens(env) {
  const sealed = await getSetting(env.DB, TOKENS_SETTING);
  if (!sealed) return null;
  try {
    return JSON.parse(await decrypt(env, sealed));
  } catch {
    return null;       // (made with another app secret: as good as none)
  }
}

async function saveTokens(env, tokens) {
  await setSetting(env.DB, TOKENS_SETTING, await encrypt(env, JSON.stringify(tokens)));
}

/** How the sign-in stands: {state: "none" | "expired" | "ok", expires} (expires in seconds since 1970). */
export async function signInStatus(env, nowSeconds) {
  const tokens = await loadTokens(env);
  if (!tokens) return { state: "none" };
  if (nowSeconds >= tokens.refresh_expires) return { state: "expired", expires: tokens.refresh_expires };
  return { state: "ok", expires: tokens.refresh_expires };
}

// --- signing in ---

export function authorizeUrl(env, callbackUrl) {
  return SCHWAB_AUTHORIZE_URL + "?" + new URLSearchParams({ client_id: env.SCHWAB_CLIENT_ID, redirect_uri: callbackUrl });
}

/** What Schwab's error answer says. */
function schwabMessage(text) {
  try {
    const answer = JSON.parse(text);
    for (const key of ["message", "error_description", "error"]) if (answer[key]) return String(answer[key]);
    if (Array.isArray(answer.errors)) return answer.errors.map((e) => e.detail || e.title || JSON.stringify(e)).join("; ");
  } catch {
    // (not JSON: say what it says, shortened)
  }
  return text.replace(/\s+/g, " ").slice(0, ERROR_TEXT_LENGTH) || "no reason given";
}

async function tokenRequest(env, form) {
  const basic = btoa(`${env.SCHWAB_CLIENT_ID}:${env.SCHWAB_CLIENT_SECRET}`);
  const response = await fetch(SCHWAB_TOKEN_URL, {
    method: "POST",
    headers: { Authorization: "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
    body: new URLSearchParams(form),
  });
  const text = await response.text();
  if (!response.ok) throw new SchwabHttpError(response.status, schwabMessage(text));
  const answer = JSON.parse(text);
  if (!answer.access_token) throw new Error("Schwab didn't send a token");
  return answer;
}

function tokensFrom(answer, nowSeconds, refreshExpires) {
  return {
    access_token: answer.access_token,
    refresh_token: answer.refresh_token,
    access_expires: nowSeconds + Number(answer.expires_in || 1800) - ACCESS_TOKEN_SAFETY_SECONDS,
    refresh_expires: refreshExpires,
  };
}

/** Finishes signing in: trades the code Schwab sent to the callback for tokens, and keeps them. */
export async function signInWithCode(env, code, callbackUrl, nowSeconds) {
  const answer = await tokenRequest(env, { grant_type: "authorization_code", code, redirect_uri: callbackUrl });
  await saveTokens(env, tokensFrom(answer, nowSeconds, nowSeconds + SIGN_IN_DAYS * SECONDS_PER_DAY));
}

/** A current access token: the saved one, or -- if it has run out -- a new one, from the refresh token. */
export async function accessToken(env, nowSeconds) {
  const tokens = await loadTokens(env);
  if (!tokens) throw new SignInError("not signed in to Schwab");
  if (nowSeconds < tokens.access_expires) return tokens.access_token;
  if (nowSeconds >= tokens.refresh_expires) throw new SignInError(`the Schwab sign-in has run out (it lasts ${SIGN_IN_DAYS} days)`);
  let answer;
  try {
    answer = await tokenRequest(env, { grant_type: "refresh_token", refresh_token: tokens.refresh_token });
  } catch (error) {
    if (error instanceof SchwabHttpError && (error.status === 400 || error.status === 401)) {
      throw new SignInError(`Schwab refused the saved sign-in (${error.message})`);
    }
    throw error;
  }
  const renewed = tokensFrom(answer, nowSeconds, tokens.refresh_expires);
  renewed.refresh_token = renewed.refresh_token || tokens.refresh_token;
  await saveTokens(env, renewed);
  return renewed.access_token;
}

/** Whether the access token is still good, without renewing it (a renewal is a request to Schwab, and counts toward a run's limit). */
export async function needsRenewal(env, nowSeconds) {
  const tokens = await loadTokens(env);
  return !tokens || nowSeconds >= tokens.access_expires;
}

// --- asking for data ---

/** The answer (as JSON) to a request for information. */
export async function schwabGet(token, path, params) {
  const response = await fetch(SCHWAB_API + path + "?" + new URLSearchParams(params), {
    headers: { Authorization: "Bearer " + token, Accept: "application/json" },
  });
  const text = await response.text();
  if (!response.ok) throw new SchwabHttpError(response.status, schwabMessage(text));
  return text.trim() ? JSON.parse(text) : null;
}
