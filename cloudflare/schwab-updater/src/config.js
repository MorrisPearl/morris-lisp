// The numbers the updater is built on, each with a name.

export const SCHWAB_API = "https://api.schwabapi.com";
export const SCHWAB_AUTHORIZE_URL = SCHWAB_API + "/v1/oauth/authorize";
export const SCHWAB_TOKEN_URL = SCHWAB_API + "/v1/oauth/token";

// A Schwab sign-in (its refresh token) lasts 7 days, and renewing the access token does not make it last longer.
export const SIGN_IN_DAYS = 7;
export const WARN_WHEN_DAYS_LEFT = 2;       // the page turns amber when the sign-in has fewer days than this left
export const ACCESS_TOKEN_SAFETY_SECONDS = 60;   // an access token is treated as run out this long before Schwab says

// An update goes in batches, one step of a Cloudflare Workflow each. A batch asks Schwab for this many requests at most (one of them kept for renewing the
// access token). Schwab allows about 120 requests a minute, so requests are spaced out, and a batch of 100 takes about a minute.
export const DEFAULT_CALLS_PER_BATCH = 100;
export const SECONDS_BETWEEN_CALLS = 0.6;
export const CONCURRENT_CALLS = 4;          // how many requests to Schwab are in the air at once
export const DIVIDEND_BATCH = 400;          // how many stocks one request for dividends asks about

// How many whole years of prices to keep, by how often the prices are.
export const YEARS_OF_PRICES = { weekly: 3, monthly: 2 };
export const FREQUENCIES = ["weekly", "monthly"];

// How a day's update (a Workflow) goes on from one batch to the next.
export const MAX_BATCHES_PER_DAY = 400;     // far more than the 100 or so that a whole fresh set of prices takes
export const WAIT_WHEN_BUSY = "30 seconds"; // another run has the lock
export const BUSY_TRIES = 10;
export const WAIT_WHEN_TOO_MANY = "2 minutes";   // Schwab said too many requests
export const STUCK_BATCHES = 3;             // batches in a row that save nothing, after which the update gives up until tomorrow

export const DAYS_IN_WEEK = 7;
export const MONDAY = 1;
export const MILLISECONDS_PER_SECOND = 1000;
export const SECONDS_PER_MINUTE = 60;
export const SECONDS_PER_DAY = 24 * 60 * 60;

export const LOCK_SECONDS = 10 * SECONDS_PER_MINUTE;         // a batch that has not finished by then is taken to have died
export const LOGIN_PENDING_SECONDS = 10 * SECONDS_PER_MINUTE; // how long after "Sign in" Schwab's answer is accepted
export const PAGE_SESSION_DAYS = 30;                          // how long you stay logged in to the page
export const RUNS_KEPT = 500;                                 // how many lines of the log of updates to keep
export const RUNS_SHOWN = 12;

export const MARKET_TIME_ZONE = "America/New_York";

// How the dates of Schwab's weekly and monthly prices are put in the database. A period is named by its first day (a Monday, or the first of a month).
export const TABLE_OF = {
  weekly: { prices: "weekly_prices", asked: "weekly_prices_asked" },
  monthly: { prices: "monthly_prices", asked: "monthly_prices_asked" },
};
