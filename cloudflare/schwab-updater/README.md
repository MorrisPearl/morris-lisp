# Schwab updater

A small Cloudflare Worker with two jobs:

1. **A page you sign in from, anywhere.** Open it, enter its password, click *Sign in to Schwab*, and sign in on Schwab's own page. The Worker keeps the
   tokens (encrypted) in the database. A Schwab sign-in lasts 7 days, so do this at least once a week.
2. **An update every morning** (11:00 UTC, 6 or 7 in New York). First the market data that needs no Schwab sign-in, each source from its own last day (as
   `financial-data-update` does on the Mac): the TBA prices from FINRA (`tba_prices`), the Treasury's par yields, SOFR and its averages from the New York Fed,
   and Freddie Mac's mortgage rates from FRED (all `time_series`), and the current coupons worked out from the TBA prices. A source that fails does not stop
   the others, and the log says which failed. Then it asks Schwab about the stocks that are behind and saves the answers in the database:
   the weekly and monthly prices (`weekly_prices`, `monthly_prices` and their `_asked` tables) and the dividends (`stock_dividends`,
   `stock_dividend_history`). These are the same tables, with the same meaning, that `stock-prices-update` and `stock-dividends-update`
   (`lisp_interp/lib/industry_returns.lsp`) make on the Mac. A morning with nothing behind does nothing.

It does not touch accounts, positions or orders: it asks only for `/marketdata/v1/pricehistory` and `/marketdata/v1/instruments`.

## How the update goes

Schwab can be asked only about 120 times a minute, and a new week's prices for 4,685 stocks are 4,685 requests: over 40 minutes. A Worker run by a
cron trigger stops after 15 minutes, so the trigger starts a **Cloudflare Workflow** (`src/workflow.js`) instead, which has no time limit. The
Workflow (`src/daily.js`) takes the stocks 100 at a time (a *batch*, about a minute), saving each batch, until none is behind. If Schwab says "too many
requests" it waits two minutes; if the sign-in has run out it stops, and the page says so. If the update is stopped partway, the next one picks up
where it left off: a stock is behind until it has been asked for the last whole week (or month).

After a gap (a week without signing in), the next update catches up: the prices of the missed weeks come with the request for the stock's last three
years. The dividends are a picture of the day they are asked for, so a missed day's picture cannot be made later.

A stock that already has prices gets only the periods it lacks (about one row), not its whole three years again. The Mac's job replaces all of it. The
result is the same unless Schwab revises old prices.

## Setting it up

Run these in a terminal, in the folder `cloudflare/schwab-updater`. You need Node (version 22 or later; the Mac has it now), a Cloudflare account on the
**Workers Paid plan** ($5 a month, which Workflows and the million-row database load need), and your Schwab developer app's key and secret (the
`Schwab_Client_ID` and `Schwab_Client_Secret` of your credentials file).

**1. Install Cloudflare's tool and log in.** The second command opens a browser page where you allow it.

```bash
npm install --global wrangler
wrangler login
```

**2. Make the tables in the database.** The D1 database `finance` (its id is already in `wrangler.toml`) exists and is empty.

```bash
wrangler d1 execute finance --remote --file=schema.sql
```

**3. Load the data you already have** (optional, but then only the newest week has to be fetched). It is about a million rows and takes some minutes.
The first command makes a file of SQL from the Mac's database, leaving out the transaction lines D1 does not accept and letting the tables that step 2
made stay as they are; the second sends it to Cloudflare.

```bash
sqlite3 ../../data/financial_data.db .dump | grep -v -E '^(BEGIN TRANSACTION;|COMMIT;|PRAGMA foreign_keys=OFF;)$' | sed 's/^CREATE TABLE /CREATE TABLE IF NOT EXISTS /; s/^CREATE INDEX /CREATE INDEX IF NOT EXISTS /' > /tmp/financial_data.sql
```
```bash
wrangler d1 execute finance --remote --file=/tmp/financial_data.sql
```

**4. Set the secrets.** Six of them. `ADMIN_PASSWORD` is the password of the page (make one up, long; it is not in the credentials file). The other five
are keys you already have in the credentials file of the Lisp interpreter (`credentials.json`). Do not upload that file: it has many more keys than this needs.
`set-secrets.sh` takes the five from it, one at a time, straight into Cloudflare, without showing them:

```bash
wrangler secret put ADMIN_PASSWORD
```
```bash
./set-secrets.sh /path/to/credentials.json
```

| Secret | What for | The credentials file's entry |
|---|---|---|
| `SCHWAB_CLIENT_ID`, `SCHWAB_CLIENT_SECRET` | signing in to Schwab | `Schwab_Client_ID`, `Schwab_Client_Secret` |
| `FINRA_CLIENT_ID`, `FINRA_CLIENT_SECRET` | the TBA prices | `finra_client_id`, `finra_client_secret` |
| `FRED_API_KEY` | Freddie Mac's mortgage rates | `fred_api_key` |

A source whose secrets are not set is skipped, and the log says which.

**5. Deploy.** It prints the page's address, `https://schwab-updater.YOUR-NAME.workers.dev`.

```bash
wrangler deploy
```

**6. Tell Schwab where to send you back.** At developer.schwab.com, open your app and add

```
https://schwab-updater.YOUR-NAME.workers.dev/schwab/callback
```

to its callback URLs (the field takes several, separated by commas, so the Mac's `https://127.0.0.1` can stay). The address must match exactly. Schwab may
put the app back to "Approved - Pending" for a short while after a change.

**7. Sign in.** Open the page, log in with `ADMIN_PASSWORD`, click *Sign in to Schwab*. When Schwab sends you back, the first update starts. Reload the page
to see how far it is. After that, one starts every morning; sign in again once a week.

## Things to know

* **One sign-in or two.** Schwab may allow only one live sign-in for an app at a time, in which case signing in on this page signs out the Mac's
  `(schwab-login ...)`, and the reverse. I have not been able to find out. If it turns out to be so, either let this page do the stock updates and leave the
  Mac's job alone, or use the Mac's login only when you want to trade.
* **The Mac's own job** (`financial_data_job`) also updates `financial_data.db` on the Mac. Until the Mac's database is replaced by the one in D1, the two
  are separate copies.
* **`cloud_settings` holds the key to your Schwab account** (encrypted, with a key made from `SCHWAB_CLIENT_SECRET`). Whatever later serves this database
  to other programs must never show that table.
* The page shows the log of recent updates. `GET /status.json` gives the same as data.
* To change the time of the morning update, change `crons` in `wrangler.toml` (it is in UTC) and deploy again.

## Trying it without Cloudflare

`npm test` (Node 22 or later) runs the tests against a fake Schwab and a stand-in for D1 made of Node's own SQLite. They cover the password and cookie, the
sign-in (including a code nobody here asked for), the encrypted tokens, the market sources (read from the shapes their real answers have, and the current-coupon SQL
checked against the Mac's own values), a full fill of dividends and weekly and monthly prices batch by batch, the
one-row-a-stock update a week later, a day's update as a Workflow (waiting when Schwab says "too many requests", stopping when the sign-in has run out or
Schwab answers nothing), and two batches at once. The Workflow itself (`src/workflow.js`) is too small to test without Cloudflare; its logic is in `src/daily.js`.

## The files

| File | What it does |
|---|---|
| `src/worker.js` | what Cloudflare runs: the Worker and the Workflow |
| `src/index.js` | the pages, and the daily trigger |
| `src/workflow.js`, `src/daily.js` | the day's update: batches until nothing is behind |
| `src/updates.js` | which stocks are behind, asking Schwab, saving the answers |
| `src/schwab.js` | signing in, the encrypted tokens, asking Schwab |
| `src/market.js`, `src/sources/` | FINRA, the Treasury, the New York Fed, FRED, and the current coupons |
| `set-secrets.sh` | gives the Worker its keys from the credentials file |
| `src/session.js` | the password and its cookie |
| `src/dates.js` | weeks and months, as the Lisp library has them |
| `src/store.js` | settings, the lock, the log |
| `src/page.js` | the HTML |
| `src/config.js` | the numbers, with names |
| `schema.sql` | the tables |
| `test/` | the tests and the fakes |
