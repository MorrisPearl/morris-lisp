// Who may use the page: whoever knows ADMIN_PASSWORD. A correct password gets a cookie, signed so that it cannot be made without the password.
// And who may use the addresses that are for programs (api.js, handout.js): a request that has the right key.

import { MILLISECONDS_PER_SECOND, PAGE_SESSION_DAYS, SECONDS_PER_DAY } from "./config.js";

const encoder = new TextEncoder();
const COOKIE_NAME = "session";

function hex(bytes) {
  return [...new Uint8Array(bytes)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function sign(env, text) {
  const keyBytes = await crypto.subtle.digest("SHA-256", encoder.encode("session-key:" + env.ADMIN_PASSWORD));
  const key = await crypto.subtle.importKey("raw", keyBytes, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, encoder.encode(text)));
}

/** Whether two texts are the same, taking as long to say no as to say yes, so that the time says nothing about how much of a guess was right. */
function sameText(first, second) {
  if (first.length !== second.length) return false;
  let difference = 0;
  for (let i = 0; i < first.length; i++) difference |= first.charCodeAt(i) ^ second.charCodeAt(i);
  return difference === 0;
}

/** Whether a request carries the key ("Authorization: Bearer ..."). */
export async function hasKey(request, key) {
  const sent = (request.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
  // (The digests are the same length, whatever was sent.)
  const [given, wanted] = await Promise.all([sent, key].map(async (text) => hex(await crypto.subtle.digest("SHA-256", encoder.encode(text)))));
  return sameText(given, wanted);
}

export async function passwordIsRight(env, attempt) {
  if (!env.ADMIN_PASSWORD) return false;      // (no password set: nobody gets in)
  // (Signing both makes them the same length, whatever was typed.)
  return sameText(await sign(env, "check:" + attempt), await sign(env, "check:" + env.ADMIN_PASSWORD));
}

/** The Set-Cookie header that logs in. */
export async function loginCookie(env, now = Date.now()) {
  const expires = Math.floor(now / MILLISECONDS_PER_SECOND) + PAGE_SESSION_DAYS * SECONDS_PER_DAY;
  const value = expires + "." + (await sign(env, "session:" + expires));
  // Lax, not Strict: Schwab sends you back to this site from its own, and the cookie has to come along.
  return `${COOKIE_NAME}=${value}; Path=/; Max-Age=${PAGE_SESSION_DAYS * SECONDS_PER_DAY}; HttpOnly; Secure; SameSite=Lax`;
}

export function logoutCookie() {
  return `${COOKIE_NAME}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax`;
}

export async function isLoggedIn(env, request, now = Date.now()) {
  if (!env.ADMIN_PASSWORD) return false;
  const cookies = request.headers.get("Cookie") || "";
  const match = cookies.split(/;\s*/).find((cookie) => cookie.startsWith(COOKIE_NAME + "="));
  if (!match) return false;
  const [expires, signature] = match.slice(COOKIE_NAME.length + 1).split(".");
  if (!expires || !signature) return false;
  if (Number(expires) * MILLISECONDS_PER_SECOND < now) return false;
  return sameText(signature, await sign(env, "session:" + expires));
}
