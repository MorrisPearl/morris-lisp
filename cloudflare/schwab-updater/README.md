# Schwab updater

A small Cloudflare Worker with two jobs:

1. **A page you sign in from, anywhere.** Open it, enter its password, click *Sign in to Schwab*, and sign in on Schwab's own page. The Worker keeps the
   tokens (encrypted) in the database. A Schwab sign-in lasts 7 days, so do this at least once a week.
2. **A job that runs every minute** and, whenever some stocks are behind, asks Schwab about as many of them as one run has room for, and saves the answers
   in the database: the weekly and monthly prices (`weekly_prices`, `monthly_prices` and their `_asked` tables) and the dividends (`stock_dividends`,
   `stock_dividend_history`). These are the same tables, with the same meaning, that `stock-prices-update` and `stock-dividends-update`
   (`lisp_interp/lib/industry_returns.lsp`) make on the Mac. When everything is up to date a run does nothing.

It does not touch accounts, positions or orders: it asks only for `/marketdata/v1/pricehistory` and `/marketdata/v1/instruments`.

## What it does with the free plan

Cloudflare's free plan lets one run make 50 requests to other servers, so a run asks for about 45 stocks, and the next run, a minute later, the next 45.
A whole new week for 4,685 stocks takes about 105 runs, under two hours, and the monthly prices (once a month) the same. If a week's run is cut
short (Schwab says too many requests, or the sign-in ran out), the stocks it did not reach are asked for next time; nothing is lost.

A stock that already has prices gets only the periods it lacks (about one row), not its whole three years again. The Mac's job replaces all of it, which
would be about 730,000 rows a week; D1's free plan allows 100,000 rows written a day. The result is the same unless Schwab revises old prices.

On the paid plan ($5 a month), set `SCHWAB_CALLS_PER_RUN` in `wrangler.toml` higher (a few hundred) and it finishes in a few runs.

## Setting it up

You need Node (version 22 or later), a Cloudflare account, and your Schwab developer app's key and secret (the `Schwab_Client_ID` and
`Schwab_Client_Secret` of your credentials file). In this folder:

```bash
npm install --global wrangler
wrangler login
```

**1. The database.** Make it, put the id it prints in `wrangler.toml` (`database_id`), and make the tables:

```bash
wrangler d1 create financial-data
wrangler d1 execute financial-data --remote --file=schema.sql
```

To start from the data you have (so that only the newest week has to be fetched) rather than from nothing, load `financial_data.db` first. That is about a
million rows, so it needs the paid plan, or several days of the free one:

```bash
sqlite3 ../../data/financial_data.db .dump > /tmp/financial_data.sql
wrangler d1 import financial-data --remote --file=/tmp/financial_data.sql
```

Without it the updater starts with an empty `ticker_industry`, which has to be filled in, and has nothing to ask about.

**2. The secrets.** Each command asks you to type the value; nothing is written to a file.

```bash
wrangler secret put SCHWAB_CLIENT_ID
wrangler secret put SCHWAB_CLIENT_SECRET
wrangler secret put ADMIN_PASSWORD
```

`ADMIN_PASSWORD` is the password of the page; make it long. (For more protection, put the page behind Cloudflare Access too.)

**3. Deploy.**

```bash
wrangler deploy
```

It prints the page's address, `https://schwab-updater.YOUR-NAME.workers.dev`.

**4. Tell Schwab where to send you back.** At developer.schwab.com, open your app and add

```
https://schwab-updater.YOUR-NAME.workers.dev/schwab/callback
```

to its callback URLs (the field takes several, separated by commas, so the Mac's `https://127.0.0.1` can stay). The address must match exactly. Schwab may
put the app back to "Approved - Pending" for a short while after a change.

**5. Sign in.** Open the page, log in, click *Sign in to Schwab*. When Schwab sends you back, fetching starts.

## Things to know

* **One sign-in or two.** Schwab may allow only one live sign-in for an app at a time, in which case signing in on this page signs out the Mac's
  `(schwab-login ...)`, and the reverse. I have not been able to find out. If it turns out to be so, either let this page do the stock updates and leave the
  Mac's job alone, or use the Mac's login only when you want to trade.
* **The Mac's own job** (`financial_data_job`) also updates `financial_data.db` on the Mac. Until the Mac's database is replaced by the one in D1, the two
  are separate copies.
* **`cloud_settings` holds the key to your Schwab account** (encrypted, with a key made from `SCHWAB_CLIENT_SECRET`). Whatever later serves this database
  to other programs must never show that table.
* The page shows the log of recent runs. `GET /status.json` gives the same as data.

## Trying it without Cloudflare

`npm test` (Node 22 or later) runs the tests against a fake Schwab and a stand-in for D1 made of Node's own SQLite. They cover the password and cookie, the
sign-in (including a code nobody here asked for), the encrypted tokens, a full fill of dividends and weekly and monthly prices a few stocks at a time, the
one-row-a-stock update a week later, an expired sign-in, Schwab saying "too many requests", and two runs at once.

## The files

| File | What it does |
|---|---|
| `src/index.js` | the pages and the every-minute job |
| `src/updates.js` | which stocks are behind, asking Schwab, saving the answers |
| `src/schwab.js` | signing in, the encrypted tokens, asking Schwab |
| `src/session.js` | the password and its cookie |
| `src/dates.js` | weeks and months, as the Lisp library has them |
| `src/store.js` | settings, the lock, the log of runs |
| `src/page.js` | the HTML |
| `src/config.js` | the numbers, with names |
| `schema.sql` | the tables |
| `test/` | the tests and the fakes |
