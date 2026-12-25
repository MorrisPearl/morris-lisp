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

// The prices that are kept: the weekly ones from the week of FIRST_WEEK on, and the monthly ones of some years. (The screens of days in the past, and what is
// tested on them, begin in January 2019: lisp_company_screen_history.py.)
export const FIRST_WEEK = "2018-12-03";
export const YEARS_OF_MONTHLY_PRICES = 2;
export const FREQUENCIES = ["weekly", "monthly"];

// Splits (splits.js). Each day FMP is asked for the splits of this many days back, so that days the updater missed are made up; FMP's plan goes back 91.
export const SPLITS_DAYS_BACK = 85;
export const SPLIT_DAYS_TO_WAIT = 7;        // how long after a split Schwab is asked each day, if its old prices have not changed yet
export const SPLIT_TOLERANCE = 0.03;        // how near FMP's prices must be to what they would be if Schwab has missed a split (FMP rounds to a cent)

// Each stock's return over a year (the table stock_returns), asked for again once a week: the year ends on the last day of the last whole week.
export const RETURNS_YEARS = 1;
export const RETURNS_ROWS_PER_STATEMENT = 200;   // how many rows one INSERT of a batch carries (a statement may be only 100 KB long)

// What Financial Modeling Prep says of each stock (fmp.js): a share of the stocks each day, so that each is asked once in FMP_CYCLE_DAYS (28, so
// that every month has them all). Seven requests a stock; FMP allows 300 requests a minute.
export const FMP_API = "https://financialmodelingprep.com";
export const FMP_STOCKS_PER_BATCH = 50;             // a batch of 50 takes about 75 seconds
export const FMP_SECONDS_BETWEEN_STOCKS = 1.75;     // seven requests each: 240 a minute
export const FMP_CYCLE_DAYS = 28;
export const RATINGS_YEARS = 1;                     // the firms that rated a stock in this many years before are counted
export const MAX_FMP_BATCHES_PER_DAY = 150;         // a day's share is 4 batches; the first time, every stock, about 95

// How a day's update (a Workflow) goes on from one batch to the next.
export const MAX_BATCHES_PER_DAY = 400;     // far more than the 100 or so that a whole fresh set of prices takes
export const WAIT_WHEN_BUSY = "30 seconds"; // another run has the lock
export const BUSY_TRIES = 10;
export const WAIT_WHEN_TOO_MANY = "2 minutes";   // Schwab said too many requests
export const STUCK_BATCHES = 3;             // batches in a row that save nothing, after which the update gives up until tomorrow

// The market data (not Schwab's): where each source is, and how far back before its last day an update starts again (a source corrects a number now and then).
export const SERIES_MARGIN_DAYS = 14;       // for the series in time_series
export const TBA_MARGIN_DAYS = 7;           // for the TBA prices
export const FIRST_RUN_YEARS = 10;          // how far back a source with nothing in the database starts
export const TREASURY_ARCHIVE_URL = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/";
export const TREASURY_FIRST_YEAR = 1990;
export const TREASURY_LAST_YEAR_IN_ARCHIVE = 2023;   // the years 1990 to 2023 are one file; each year after has its own
export const NYFED_RATES_URL = "https://markets.newyorkfed.org/api/rates";
export const FRED_URL = "https://api.stlouisfed.org/fred/series/observations";
export const FINRA_API_URL = "https://api.finra.org";
export const FINRA_TOKEN_URL = "https://ews.fip.finra.org/fip/rest/ews/oauth2/access_token?grant_type=client_credentials";
export const FINRA_PAGE_SIZE = 5000;        // the most records FINRA sends in one answer
export const ROWS_PER_STATEMENT = 300;      // how many rows one INSERT of a batch carries (a statement may be only 100 KB long)

// House prices (house-prices.js).
export const ZILLOW_FILES_URL = "https://files.zillowstatic.com/research/public_csvs";
export const ZILLOW_PLACES_PER_BATCH = 100;   // how many places (with all their months) one write to the database has
export const MONTHS_PER_YEAR = 12;
export const MONTHLY_CRON = "0 12 20 * *";   // (as in wrangler.toml) the 20th of each month: Zillow posts the month before around the middle

// Jobs and unemployment (local-economy.js).
export const QCEW_API_URL = "https://data.bls.gov/cew/data/api";
export const QCEW_QUARTERS_BACK = 8;          // the quarters read again each month (the newest few are not published yet; the BLS revises the others)
export const BLS_API_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/";
export const BLS_SERIES_PER_REQUEST = 50;     // the most the BLS gives in one request
export const BLS_REQUESTS_PER_STEP = 10;
export const LAUS_YEARS_BACK = 4;             // the years before this one that are read again (the BLS revises them each spring)
export const LOCAL_ROWS_PER_STATEMENT = 1000;
export const MONTHS_PER_QUARTER = 3;
export const QUARTERS_PER_YEAR = 4;
export const THOUSAND = 1000;

// The containers that run this repository's Python (containers.js).
export const CONTAINER_CODE_URL = "https://codeload.github.com/MorrisPearl/morris-lisp/tar.gz/refs/heads/main";   // this repository, as it is on GitHub
export const CONTAINER_CODE_FOLDER = "morris-lisp-main";
export const CONTAINER_PORT = 8080;                    // (as in container-jobs/job_server.py)
export const CONTAINER_IDLE_MINUTES = 20;              // a container that nobody has asked anything for this long stops by itself

// The day's new purchases by insiders (insider-purchases.js), read in a container.
export const INSIDER_TRIES = 2;                        // containers started in a day, if the first does not finish
export const INSIDER_LOOKS = 240;                      // how many times a container is asked how far it is, this long apart: 2 hours, for the first fill
export const INSIDER_WAIT = "30 seconds";

// The stocks that no longer trade (delisted-stocks.js), looked for once a month in a container.
export const DELISTED_TRIES = 2;                       // containers started in a month, if the first does not finish
export const DELISTED_LOOKS = 360;                     // how many times a container is asked how far it is, this long apart: 3 hours, for a first fill
export const DELISTED_WAIT = "30 seconds";

// The month's company-screen (company-screen.js), made in a container.
export const SCREEN_TRIES = 2;                         // containers started in a day, if the first does not finish
export const SCREEN_LOOKS = 40;                        // how many times a container is asked whether it has finished, this long apart: 20 minutes
export const SCREEN_WAIT = "30 seconds";
export const SCREEN_MINUTES = 20;                      // it is given a Schwab token good for at least this long
export const SCREEN_FEWEST_STOCKS = 3000;              // a whole screen has about 4,600: one with fewer than this is missing something
export const SCREEN_ROWS_PER_STATEMENT = 500;

// The month's copies of what could not be downloaded again (database-copies.js).
export const COPIES_CRON = "0 8 5 * *";                // (as in wrangler.toml) the 5th of each month, hours before the day's update: the month has its screen by then
export const COPY_ROWS_PER_PAGE = 5000;
export const COPY_STATEMENT_CHARACTERS = 50000;        // (D1 takes a statement of up to 100,000 bytes, and a character can be more than one)

export const DAYS_IN_WEEK = 7;
export const MONDAY = 1;
export const MILLISECONDS_PER_SECOND = 1000;
export const SECONDS_PER_MINUTE = 60;
export const SECONDS_PER_DAY = 24 * 60 * 60;

export const LOCK_SECONDS = 10 * SECONDS_PER_MINUTE;         // a batch that has not finished by then is taken to have died
export const BATCH_TOKEN_SECONDS = 5 * SECONDS_PER_MINUTE;    // a batch starts with an access token good for at least this long (a batch takes a minute or two)
export const LOGIN_PENDING_SECONDS = 10 * SECONDS_PER_MINUTE; // how long after "Sign in" Schwab's answer is accepted
export const PAGE_SESSION_DAYS = 30;                          // how long you stay logged in to the page
export const RUNS_KEPT = 500;                                 // how many lines of the log of updates to keep
export const RUNS_SHOWN = 12;

export const MARKET_TIME_ZONE = "America/New_York";

// The read-only API that serves the database to the Lisp programs (api.js). Every write to the data bumps the setting DATA_VERSION_SETTING in the same
// transaction, so that a program that reads a big answer a page at a time can tell that nothing changed in between.
export const DATA_VERSION_SETTING = "data_version";
export const API_PAGE_CELLS = 300000;         // the values (rows times columns) one answer carries at most
export const API_MAX_PARAMETERS = 100;        // D1 binds no more than this many values to a statement
export const API_MAX_COLUMNS = 100;           // json_array takes no more than this many
export const API_MAX_SQL_CHARACTERS = 100000; // D1's limit for a statement
export const API_HIDDEN_PREFIX = "cloud_";    // the tables the updater keeps for itself (the Schwab tokens among them) are never served

// How the dates of Schwab's weekly and monthly prices are put in the database. A period is named by its first day (a Monday, or the first of a month).
export const TABLE_OF = {
  weekly: { prices: "weekly_prices", asked: "weekly_prices_asked" },
  monthly: { prices: "monthly_prices", asked: "monthly_prices_asked" },
};
