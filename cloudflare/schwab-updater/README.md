# Schwab updater

A small Cloudflare Worker with eight jobs:

1. **A page you sign in from, anywhere.** Open it, enter its password, click *Sign in to Schwab*, and sign in on Schwab's own page. The Worker keeps the
   tokens (encrypted) in the database. A Schwab sign-in lasts 7 days, so do this at least once a week. (Or sign in on the Mac, with `(schwab-login creds)`:
   it is the same sign-in, below.)
2. **An update every morning** (11:00 UTC, 6 or 7 in New York). First the market data that needs no Schwab sign-in, each source from its own last day (as
   `financial-data-update` does on the Mac): the TBA prices from FINRA (`tba_prices`), the Treasury's par yields, SOFR and its averages from the New York Fed,
   and Freddie Mac's mortgage rates from FRED (all `time_series`), and the current coupons worked out from the TBA prices. A source that fails does not stop
   the others, and the log says which failed. Then it asks Schwab about the stocks that are behind and saves the answers in the database:
   the weekly and monthly prices (`weekly_prices`, `monthly_prices` and their `_asked` tables) and the dividends (`stock_dividends`,
   `stock_dividend_history`), the whole prices again of a stock that has split (below), and, once a week, each stock's return over the last year with its market cap and dividend (`stock_returns`, for the year that
   ends on the last day of the last whole week). These are the same tables, with the same meaning, that `stock-prices-update`, `stock-dividends-update`
   and `stock-returns-update` (`lisp_interp/lib/industry_returns.lsp`) make on the Mac. Last, it asks Financial Modeling Prep about a share of the
   stocks, so that each is asked every 28 days (analysts, price targets, earnings reports, debt, sector and industry: below), which
   `company-screen` shows. A morning with nothing behind does nothing.
3. **The database, read-only, for the Lisp programs** (`/api/...`, below), with a key of its own, so that they can read it from any computer.
4. **The Schwab sign-in, for the Lisp programs** (`/schwab/token`, below), with another key, so that the Mac and the Worker have one sign-in between them.
5. **The company-screen of each month** (below): the table of every company, made in a container, and kept.
6. **The purchases of companies' insiders** (below): the shares that officers, directors and large owners have bought, brought up to date every morning.
7. **The stocks that no longer trade** (below): their prices, and how each ended, brought up to date every month.
8. **Copies of what could not be downloaded again** ("If a database is damaged", below), made every month.

It does not touch accounts, positions or orders itself: it asks only for `/marketdata/v1/pricehistory` and `/marketdata/v1/instruments`. But the sign-in it
keeps, and the tokens it gives the Lisp programs, can: see "The Schwab sign-in, shared with the Mac".

## Reading the database: the API

The Lisp interpreter reads the database through `(cloud-database creds)` (`lisp_interp/lisp_cloud_database.py`), and then everything that takes the path
of a database file takes it. It talks to three addresses of the Worker, with `Authorization: Bearer <DATABASE_KEY>`; nothing else of the Worker takes that key,
and the page's password does not open them.

| Address | What |
|---|---|
| `GET /api/ping` | `{"ok": true, "version": "17"}`: is the key right, and which version of the data this is |
| `GET /api/tables` | the tables and their columns; `/api/tables?database=fed`, those of another database (the names are in the table below) |
| `POST /api/query` | `{"sql": "SELECT ...", "params": [...], "offset": 0}` gives `{"columns", "rows", "next", "version"}` |

There are eight databases. A request that names none is of `finance`; the others are asked for by name, as `"database": "fed"` in a query, or `?database=fed`
after `/api/tables`:

| Name | D1 database | In Lisp | What | Tables made by |
|---|---|---|---|---|
| (none) | `finance` | `(cloud-database creds)` | market history, the stocks' prices, and what FMP says of them | `schema.sql` |
| `fed` | `fed-holding-companies` | `(fed-database creds)` | bank holding companies' reports to the Federal Reserve | `fed-schema.sql` |
| `housing` | `house-prices` | `(housing-database creds)` | Zillow's house prices and forecasts | `house-schema.sql` |
| `economy` | `local-economy` | `(economy-database creds)` | the BLS's jobs and unemployment, by county | `local-schema.sql` |
| `screens` | `company-screens` | `(screens-database creds)` | the company-screen of each month | `src/company-screen.js` |
| `past-screens` | `past-screens` | `(past-screens-database creds)` | the company-screens of past months, as they would have been | `load-past-screens.py` |
| `insiders` | `insider-purchases` | `(insiders-database creds)` | the purchases of companies' insiders | `insiders-schema.sql` |
| `stores` | `store-locations` | `(stores-database creds)` | how many stores companies have in each state | `stores-schema.sql` |

What every table and column means is in the library manual, `doc/lisp_library_reference.md`, "What is stored on Cloudflare".

`/api/query` runs one statement, `SELECT` or `WITH ... SELECT` or `VALUES`, and nothing that writes (`src/readonly.js` reads the SQL, ignoring what is in
quotes and comments, and refuses any statement but one, any word that writes, and anything that names a table beginning with `cloud_`: `cloud_settings`
holds the Schwab sign-in). It answers a page at a time, about 300,000 values a page (a Worker cannot hold a table of a million rows): `next` is what to send as
`offset` for the next page, or `null`. It is a number of rows to pass over, which D1 reads again and counts each time; or, for a query that reads one table from end
to end, such as all the weekly prices, `{"after": 100000}`, a row number that SQLite goes straight to. Each row is a JSON list that SQLite itself made (`json_array`), so a `REAL` that is a whole number is still
`100.0`, and the client can tell it from an `INTEGER`. Every write of the updater also adds one to the setting `data_version`, in the same transaction, and
every page says which version it is of: a client that sees the same version on every page knows that the pages are of one state of the data, and asks again
if not (the client does).

## House prices

A third D1 database, `house-prices` (`house-schema.sql`), has Zillow's Home Value Index of the United States, each state,
metropolitan area and county, every month from 2000, and Zillow's forecasts for the year ahead (`src/house-prices.js`). A
second Workflow, `schwab-updater-house-prices`, loads it at 12:00 UTC on the 20th of each month from Zillow's public files
(<https://files.zillowstatic.com/research/public_csvs/>, listed at <https://www.zillow.com/research/data/>); each load writes
the whole history again, since Zillow revises it, and keeps each month's forecast. The API serves it to a query whose body has
`"database": "housing"`; `(housing-database creds)` in Lisp is that database. A line in the log of updates says how each load
went. To load it at once, on a computer where wrangler is signed in:

```bash
npx wrangler workflows trigger schwab-updater-house-prices
```

The database was made with `wrangler d1 create house-prices` and `wrangler d1 execute house-prices --remote --file=house-schema.sql`;
its id is in `wrangler.toml`. ZIP codes are not loaded (they are about eight times as many rows as the counties).

## Jobs and unemployment

A fourth D1 database, `local-economy` (`local-schema.sql`), has the BLS's count of jobs, the Quarterly Census of Employment and
Wages (<https://www.bls.gov/cew/>), of the United States, each state and each county, every quarter from 2001; and the Local Area
Unemployment Statistics (<https://www.bls.gov/lau/>), the people employed and unemployed, every month from 2000. The Workflow
`schwab-updater-local-economy` (`src/local-economy.js`) reads again the last 8 quarters and 5 years at 12:00 UTC on the 20th of each
month, with the secret `BLS_API_KEY` (the BLS allows 500 requests a day; a month's load is about 140). The API serves it to a query
whose body has `"database": "economy"`; `(economy-database creds)` in Lisp is that database.

The history was loaded from a computer, and a copy kept in `data/local_economy.db`, with:

```bash
python3 load-local-economy.py ~/credentials.json
```

To run the month's load at once:

```bash
npx wrangler workflows trigger schwab-updater-local-economy
```

The database was made with `wrangler d1 create local-economy`; its id is in `wrangler.toml`.

## The company-screen of each month

A fifth D1 database, `company-screens` (`screens-schema.sql`), has a table for each month, such as `screen 2026-12-17`: what `(company-screen creds)`
made that day, a row for each of about 4,600 stocks, about 2 MB. In time they show how the companies chosen from them did, with nothing in them that was not
known on the day. The API serves it to a query whose body has `"database": "screens"`; `(screens-database creds)` in Lisp is that database.

After each day's update, if the month has no screen yet, the Workflow `schwab-updater-company-screen` makes one (`src/company-screen.js`). The screen is Python,
and takes about 400 MB of memory, where a Worker has 128, so it is made in a **container** (`src/containers.js`): a small computer with Python that
Cloudflare starts for it, and that is stopped when it is done. The container fetches this repository from GitHub, installs numpy, and runs
`container-jobs/company_screen_job.py`, so it uses the `company-screen` that is on GitHub that day; a change to it needs no deployment. It takes a few
minutes. A container that fails is tried once more, and then the next morning. The page's log has a line on each.

What the container is given: the SEC user agent (`SEC_USER_AGENT`), this Worker's address and the key to its API, which only reads, and a Schwab access token,
good for 30 minutes at most. It never gets the sign-in or its key, and it cannot write to a database: the Worker fetches the finished table from it and saves it.

To make today's screen now, even if the month has one (`again`):

```bash
npx wrangler workflows trigger schwab-updater-company-screen '{"again": true}'
```

The Workers Paid plan includes 25 GB-hours of containers a month, far more than this uses. The database was made with
`wrangler d1 create company-screens` and `wrangler d1 execute company-screens --remote --file=screens-schema.sql`; its id is in `wrangler.toml`.

## The screens of days in the past

Another D1 database, `past-screens` (`past-screens-schema.sql`), has the company-screen as it would have been on the first of each month from January 2019 to
December 2026, 96 tables such as `screen 2019-01-01`, made by `company-screen-as-of` (`lisp_interp/lisp_company_screen_history.py`) from what was known then. The
API serves it to a query whose body has `"database": "past-screens"`; `(past-screens-database creds)` in Lisp is that database.

**No job adds to it.** The prices in every screen, and what became of each stock since, are as of the day the screens were made, so screens made in different
months don't fit together. The months from December 2026 on are in `company-screens` (above). To make them all again, after a change to `company-screen-as-of`
(it takes hours if nothing has been downloaded yet that day, some 15 minutes if it has, and about 1.3 GB of memory), in Lisp and then here:

```lisp
(company-screen-backtest creds "past.db" :from (date 2019 1 1))
```

```bash
python3 load-past-screens.py past.db
```

Several runs can each make some of the years at the same time (`:from`, `:to`, and a file for each), if each is started when the one before it has read the weekly
prices, about half a minute: when four read them at once, D1 refuses ("D1 DB is overloaded"). They were last made on December 25, 2026, with
the corrected market values and stopped stocks of that day.

## The stocks that no longer trade

A test of a way of choosing stocks needs the ones that failed or were bought since. The database `finance` has them in two tables:

| Table | What |
|---|---|
| `delisted_stocks` | a row for each stock of the New York Stock Exchange, Nasdaq or the American Stock Exchange that has stopped trading since 2018: ticker, the company's number at the SEC (`cik`), name, industry, last day, last close, how it ended (`bankrupt`, `bought`, `renamed` or `other`), and what a share was worth then |
| `delisted_asked` | every company that was looked at, and what was found: `kept: bought`, `it still trades`, `not on an exchange: OTC` |

Their weekly prices are in `weekly_prices` with the others. The updater never asks Schwab about these stocks (`STOCKS_WHERE` in `src/shared.js`): Schwab has no
prices for a stock some weeks after it stops, and the update would delete those that are here.

The Workflow `schwab-updater-delisted-stocks` (`src/delisted-stocks.js`) looks for more at 12:00 UTC on the 20th of each month. It starts a container, which runs
`container-jobs/delisted_stocks_job.py`: that finds, with `lisp_interp/lisp_delisted_stocks.py`, the companies that have filed reports with the SEC and aren't in
its list of those that trade, and asks Financial Modeling Prep and the SEC's filings what became of each. It looks at a company never looked at; at one that still
traded, or whose ticker was in use, the last time; and again at one that stopped in the last year, since later filings tell better how it ended. The Workflow saves the
answers in parts as they come, so a run that stops halfway has kept what it had. The container is given what the insiders' job is.

To have a company looked at afresh (its prices turn out to be another's, say), delete its row of `delisted_asked` and run the Workflow: what is found then takes the
place of what was there.

To run it at once:

```bash
npx wrangler workflows trigger schwab-updater-delisted-stocks
```

The first 1,726 stocks were loaded from a computer, on December 24, 2026.

## Companies' stores by state

The D1 database `store-locations` (`stores-schema.sql`) has how many stores, restaurants, hospitals or warehouses about 700 companies had in each state, as the
8,836 annual reports they filed from 2005 to December 2026 say. The API serves it to a query whose body has `"database": "stores"`; `(stores-database creds)` in Lisp is
that database, and `store-backtest` reads it.

**No job adds to it.** To add the reports filed since, in Lisp and then here:

```lisp
(store-locations-update creds "stores.db")
```

```bash
python3 load-store-locations.py stores.db
```

The first reads only the reports that the database hasn't, no more than two a second, into the file; the second adds them to the database. The file isn't needed
after that. The database was made with `wrangler d1 create store-locations`, and first loaded on December 25, 2026.

## The purchases of companies' insiders

The D1 database `insider-purchases` (`insiders-schema.sql`), has every purchase in the open market that an officer, a director or an owner of a tenth of a
company has reported to the SEC since 2016: about 340,000, and some 230 MB. The API serves it to a query whose body has `"database": "insiders"`;
`(insiders-database creds)` in Lisp is that database, and `insider-screen` reads it.

The Workflow `schwab-updater-insider-purchases` (`src/insider-purchases.js`) brings it up to date at 11:00 UTC every day. It starts a container, as the
company-screen does (above), which runs `container-jobs/insider_purchases_job.py`: that asks the API what the database has, and reads what it hasn't, with
`lisp_interp/lisp_insider_purchases.py`. That is the forms of the day before, one at a time, about three a second; and, when the SEC has published it, some days
after a quarter ends, the file of the whole quarter, which takes the place of the forms read before it. The container has the purchases ready in parts, and
the Workflow saves each as it comes, so a run that stops halfway has kept what it had, and the next goes on from there. It is tried once more if it fails, and
then the next morning. A form that can't be fetched is asked for again the next day. The page's log has a line on each day.

What the container is given: the SEC user agent (`SEC_USER_AGENT`), the FMP key (`FMP_API_KEY`: FMP's list says which forms have purchases), this Worker's address
and the key to its API, which only reads. Nothing of Schwab's.

To run it at once:

```bash
npx wrangler workflows trigger schwab-updater-insider-purchases
```

The database was made with `wrangler d1 create insider-purchases` and `wrangler d1 execute insider-purchases --remote --file=insiders-schema.sql`; its id is in
`wrangler.toml`. Nothing was loaded from a computer: an empty database is filled by the same command, from 2016 on, in one run of about
40 minutes. An ordinary day's takes a minute or two.

## The Federal Reserve's reports on bank holding companies

A second D1 database, `fed-holding-companies` (`fed-schema.sql`), has every value of the Fed's files on holding companies
(FR Y-9C, Y-9LP and Y-9SP): one row of `filings` for each company and report date, with its values as JSON in `items`.
The same API serves it, to a query whose body has `"database": "fed"`; `(fed-database creds)` in Lisp is that database, and
`compare-companies` and `small-bank-screen` use it.

The Fed's site refuses programs, so download the files by hand from
<https://www.ffiec.gov/npw/FinancialReport/FinancialDataDownload>, then, on a computer where wrangler is signed in:

```bash
python3 load-fed-data.py ~/Downloads/BHCF20261231.ZIP
```

Small holding companies report only as of **June and December**, so those two files each year keep them current. The
March and September files have only the larger ones; load them too if you want those quarter by quarter. Loading a file
again replaces what it gave before.

The database was made with `wrangler d1 create fed-holding-companies`; its id is in `wrangler.toml`.

## The Schwab sign-in, shared with the Mac

Schwab keeps only the latest sign-in of an app (seen on December 14 and 17, 2026), so if the Mac and the Worker each had one, whichever signed in last would
lock the other out. So there is one, and the Worker keeps it (`src/handout.js`; `lisp_interp/lisp_schwab_worker.py` is the Mac's side). Signing in once, on
this page or with `(schwab-login creds)` on the Mac, does for both for 7 days.

* **When a Lisp program needs Schwab**, it asks the Worker for an access token, which is good for 30 minutes at most, and keeps it until it runs out. The
  refresh token, which is good for the 7 days, is never given to anyone.
* **When you sign in on the Mac**, Schwab's page ends with a code that can be used once. The Mac sends the code here, and the Worker trades it for the
  tokens, and starts an update.
* Only the Worker renews the token, and both use the same one. If Schwab refuses a token before its time, the Mac says so and asks for another, once. An
  update's batch starts with a token that has at least 5 minutes left, so that nobody renews it while the batch is using it.

| Address | What |
|---|---|
| `POST /schwab/token` | `{}`, or `{"refused": "a token Schwab would not take"}`, gives `{"access_token", "access_expires"}` |
| `POST /schwab/sign-in` | `{"code", "callback"}` gives `{"sign_in_expires"}` |

**Whoever has the key to these two addresses can see the Schwab accounts and trade in them**, from anywhere, for as long as someone keeps signing in. So it is a
key of its own, `SCHWAB_SIGN_IN_KEY`: the database's key does not open them, nor does the page's password. Put it only on a computer that uses Schwab. The
page says when a token was last asked for. If that was not you, or a computer with the key is lost, run `set-schwab-sign-in-key.sh` again: the old key stops
working at once, though a token already given is good until it runs out (30 minutes at most).

If Cloudflare is down, the Mac cannot use Schwab either, once the token it has runs out. To go back to a sign-in of the Mac's own, take `schwab_sign_in_key`
out of the credentials file and use `(schwab-login creds)`, which ends the Worker's.

## How the update goes

Schwab can be asked only about 120 times a minute, and a new week's prices for 4,685 stocks are 4,685 requests: over 40 minutes. A Worker run by a
cron trigger stops after 15 minutes, so the trigger starts a **Cloudflare Workflow** (`src/workflow.js`) instead, which has no time limit. The
Workflow (`src/daily.js`) takes the stocks 100 at a time (a *batch*, about a minute), saving each batch, until none is behind. If Schwab says "too many
requests" it waits two minutes; if the sign-in has run out it stops, and the page says so. If the update is stopped partway, the next one picks up
where it left off: a stock is behind until it has been asked for the last whole week (or month).

**Financial Modeling Prep.** FMP (a paid plan: the free one has only a few large companies) is asked seven things of each stock, each kept in a table of
its own (`src/fmp.js`, whose `ASKED_OF_EACH_STOCK` says how each answer becomes rows):

| Table | From | What |
|---|---|---|
| `analyst_estimates` | `/stable/analyst-estimates` | for each fiscal year not over: the average, lowest and highest estimate of earnings per share, the average of revenue, and how many analysts made them |
| `analyst_ratings` | `/stable/grades` | the firms that rated the stock in the year before, each by its latest rating, as a buy, a hold, a sell or other (the names, such as "Overweight", are in `RATING_KINDS`) |
| `price_targets` | `/stable/price-target-consensus` | the analysts' average, median, highest and lowest price target |
| `price_target_summaries` | `/stable/price-target-summary` | how many price targets were set in the last month, quarter and year, and ever, and the average of each (none where there were none). The consensus above mixes targets of all ages: a stock whose price has fallen can have a consensus far above it made of targets from before the fall |
| `earnings_reports` | `/stable/earnings` | each earnings report of the last three years and the next: earnings per share and revenue, reported and estimated |
| `balance_sheets` | `/stable/balance-sheet-statement` | the latest quarter's: its currency, total debt and the lease obligations in it (FMP counts leases of stores and offices as debt), net debt, cash and short-term investments, total assets and equity |
| `stock_profiles` | `/stable/profile` | the company's name, sector, industry, exchange, country, first day of trading, and whether it still trades |

The estimates, ratings, price targets and their summaries of each time a stock is asked are kept, by the day asked, so in time they show how they changed; an
earnings report and a balance sheet are kept by their own day, and a profile is replaced. `fmp_asked` (ticker, asked, note) has the day each stock
was last asked, and why FMP had nothing, if it said. It asks about a share of the stocks each day, a 28th of them (about 170, about five minutes
at 240 requests a minute; FMP allows 300), the ones asked longest ago, so that every stock (but the Canadian ones) is asked every 28 days. A
stock never asked about is asked the day it is seen: the first time, that is all of them, about two and a half hours. (A table added later, such as `price_target_summaries`, fills as the stocks come round again, over 28 days.) A stock's ratings are its whole
history, about 300 KB for the largest companies, so a cycle reads about 150 MB of FMP's monthly 20 GB. It needs no Schwab sign-in, and runs after
the stocks even when the sign-in has run out. The tables are made the first time it runs.

After a gap (a week without signing in), the next update catches up: the prices of the missed weeks come with the request for the stock's prices since
December 2018. The dividends are a picture of the day they are asked for, so a missed day's picture cannot be made later.

A stock that already has prices gets only the periods it lacks (about one row), not all its weeks again. (`stock-prices-update`, in Lisp, replaces all of it.) The
result is the same unless Schwab revises old prices, which it does when a stock splits:

**Splits.** When a stock splits 3 for 1, Schwab divides all its earlier prices by 3. The prices already in the database would stay as they were, beside new
ones a third as high, so a stock that split has its whole weekly and monthly prices read again (`src/splits.js`):

1. Each morning, before the stocks, FMP is asked for every split of the last 85 days up to yesterday (`/stable/splits-calendar`, one request; the plan goes
   back 91 days). Those of our stocks that are new go in the table `stock_splits`: `ticker`, `date`, `numerator`, `denominator` (1 and 20 for a reverse
   split, 1 for 20), `asked`, `settled`, `result`. FMP's `BRK-B` is our `BRK.B` or `BRKB`. It stops at yesterday because early on the day of a split
   Schwab may not have changed its prices yet.
2. Schwab is asked for all the weeks and the two years of months of each stock with a split that is not settled, and the stock's rows are replaced, all at
   once. If Schwab has no prices for the stock, the old rows are kept.
3. The split is settled, and not handled again, if Schwab's old prices have changed by it (the oldest week's price is compared with the one we had). If
   they have not, Schwab may be late, and is asked again each day until 7 days after the split.
4. By then, either the prices were right already, because they were first read after the split, or **Schwab has missed the split, as it does about one in
   twelve**. FMP's closing prices, which are changed for every split, tell which: for the last week before the split, FMP's close over Schwab's is the split's
   own ratio if Schwab missed it (1/3 for 3 for 1), and 1 if not, so even a stock dividend of 5% is told apart. If Schwab missed it, and the price
   moved on the day nearer to the split's ratio than to 1 (FMP has a few splits that did not happen, or not that day), the closes from before the split
   are multiplied by the ratio here, and **those rows then differ from Schwab's**.

`result` says how it went: *Schwab's old prices have changed*; *Schwab missed it, so the old prices were corrected here*; *Schwab's old prices are the same
as those we had* (they were right); or that Schwab has no prices for the stock, or that Schwab or FMP did not answer (it is tried again the next day). The
stocks corrected here are `SELECT * FROM stock_splits WHERE result LIKE 'Schwab missed%'`. A correction is not for ever: each time the stock's whole prices
are read again, FMP is asked whether it is still needed. A split of a stock newly added to `ticker_industry`, from before the 85 days, is not seen.

**Spin-offs.** FMP's list has stock dividends and many spin-offs too, each as the split that would have lowered the price as much (SPGI's of July 1, 2026 is
1057 for 1000), and they are handled as splits are. **A spin-off that is not in FMP's list is not handled**: if Schwab lowers the earlier prices for it, those
here stay as they were read. The same is so of a large special dividend. To have a stock's whole prices read again by hand, take out its rows of the two `_asked` tables,
and the next update will treat it as a new stock (the first statement is for a stock in `stock_splits`, so that what was corrected is corrected again):

```bash
wrangler d1 execute finance --remote --command "UPDATE stock_splits SET settled = 0, asked = NULL WHERE ticker = 'XYZ'; DELETE FROM weekly_prices_asked WHERE ticker = 'XYZ'; DELETE FROM monthly_prices_asked WHERE ticker = 'XYZ';"
```

The returns over a year (`stock_returns`) are each made from prices read together, once a week, so only the splits Schwab missed matter to them: the price
a year ago is corrected by as much as the stock's weekly price was.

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

**3. Load the data you already have**, if you have a `financial_data.db` made by `financial-data-update` (optional, but then only the newest week has to be fetched). It is about a million rows and takes some minutes.
The first command makes a file of SQL from that database, leaving out the transaction lines D1 does not accept and letting the tables that step 2
made stay as they are; the second sends it to Cloudflare.

```bash
sqlite3 ../../data/financial_data.db .dump | grep -v -E '^(BEGIN TRANSACTION;|COMMIT;|PRAGMA foreign_keys=OFF;)$' | sed 's/^CREATE TABLE /CREATE TABLE IF NOT EXISTS /; s/^CREATE INDEX /CREATE INDEX IF NOT EXISTS /' > /tmp/financial_data.sql
```
```bash
wrangler d1 execute finance --remote --file=/tmp/financial_data.sql
```

**4. Set the secrets.** Ten of them. `ADMIN_PASSWORD` is the password of the page (make one up, long; it is not in the credentials file). The other nine
are entries you already have in the credentials file of the Lisp interpreter (`credentials.json`). Do not upload that file: it has many more keys than this needs.
`set-secrets.sh` takes the nine from it, one at a time, straight into Cloudflare, without showing them:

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
| `FMP_API_KEY` | what Financial Modeling Prep (a paid plan) says of each stock, the splits, which forms have insiders' purchases, and the stocks that no longer trade | `fmp_api_key` |
| `BLS_API_KEY` | unemployment by state and county | `bureau_of_labor_statistics_api_key` |
| `SEC_USER_AGENT` | the month's company-screen, the insiders' purchases and the stocks that no longer trade: the name and address the SEC wants with every request | `sec_user_agent` |
| `WORKER_URL` | the same: this Worker's own address, where the container reads the database (written by `set-database-key.sh`, below) | `financial_database_url` |

A source whose secrets are not set is skipped, and the log says which.

The API has its own key, `DATABASE_KEY`, which the Lisp programs send. Make it, give it to the Worker, and write it into the credentials file (as
`financial_database_key`, with the Worker's address as `financial_database_url`), without showing it, with:

```bash
./set-database-key.sh /path/to/credentials.json https://schwab-updater.YOUR-NAME.workers.dev
```

Run it again for a new key. Until the Worker has a key, the API answers "no key yet".

The Schwab sign-in has another, `SCHWAB_SIGN_IN_KEY`, which can trade in your accounts ("The Schwab sign-in, shared with the Mac", above). After step 5, make
it, give it to the Worker, and write it into the credentials file (as `schwab_sign_in_key`), without showing it, with:

```bash
./set-schwab-sign-in-key.sh /path/to/credentials.json
```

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

* **One sign-in at a time.** Schwab keeps only the latest sign-in of an app, so the Mac uses the Worker's (above). A computer whose credentials file has no
  `schwab_sign_in_key`, or that has an older version of the Lisp interpreter, still signs in by itself, and that ends the Worker's. Then the morning's
  update says "sign in again", and does only what needs no sign-in, until you do. What it missed (the prices of whole weeks and months, and stocks that
  split) it makes up then, but not the missed days' dividends.
* **`cloud_settings` holds the key to your Schwab account** (encrypted, with a key made from `SCHWAB_CLIENT_SECRET`). The API never serves it, nor
  `cloud_runs`; anything else that ever serves this database to other programs must not either. `src/handout.js` gives out access tokens, with a key of its own.
* **The returns** are the biggest job of a week (about as many requests to Schwab as the weekly prices), so on a Monday the update takes two hours or so,
  and the stocks' returns come last, after the prices. Their year ends on the last day of the last whole week, so every stock has the same year.
* The page shows, for each kind of data, its earliest and latest day, its rows and how it stands (`src/coverage.js`), and the log of recent updates, a line to each source. `GET /status.json` gives the same as data.
* To change the time of the morning update, change `crons` in `wrangler.toml` (it is in UTC) and deploy again.

## If a database is damaged

D1 keeps the last 30 days of every database, without being asked to, and can put one back as it was at any minute of them ("Time Travel",
<https://developers.cloudflare.com/d1/reference/time-travel/>). On a computer where wrangler is signed in, in this folder:

```bash
npx wrangler d1 time-travel restore house-prices --timestamp=2026-12-20T00:00:00Z
```

It asks before it does anything, since **it overwrites the whole database**: what was written since then is gone. It prints a *bookmark*, which undoes it:
`npx wrangler d1 time-travel restore house-prices --bookmark=...`. A database that was deleted can be had back for 7 days, by Cloudflare's own `cf d1 undelete`.

The next morning's update brings `finance` and `insider-purchases` forward again from where they were. `finance` also has the Schwab sign-in in it, so sign in again after
restoring it to a day before the last sign-in.

After 30 days, a table has to come from the monthly copies, below, or be made again from its source.

### The monthly copies

On the 5th of each month, at 08:00 UTC, the Workflow `schwab-updater-database-copies` (`src/database-copies.js`) copies the tables that no source could give
again into Cloudflare's file storage, R2, in the bucket `morris-lisp-database-copies`:

| Database | Tables copied |
|---|---|
| `finance` | `ticker_industry`, `analyst_estimates`, `analyst_ratings`, `price_targets`, `price_target_summaries`, `stock_dividend_history`, and `tba_prices` (FINRA keeps only ten years of those) |
| `house-prices` | `house_price_forecasts` |
| `company-screens` | every month's screen |
| `past-screens` | every screen (they could be made again, but it takes hours) |
| `store-locations` | `companies` and `filings` (the same) |

A copy is a script of SQL, compressed, that makes the table again: `finance/price_targets/2027-01-05.sql.gz`. A table that is as it was in its last copy is not
copied again, so there is one copy of each past month's screen; one that has changed gets a new copy beside the old ones, so damage never takes the place of a good
copy. Nothing is ever deleted. The whole set, the first time, was 105 tables and 530,000 rows, and took two minutes. The updater's page says how each run went, under
"copies of the databases". The tables `cloud_settings` and `cloud_runs`, with the Schwab sign-in in them, are never copied.

`load-copy.py` lists the copies, and puts one back:

```bash
python3 load-copy.py
python3 load-copy.py finance price_targets finance
python3 load-copy.py finance price_targets finance 2027-01-05
```

The first line lists them. The second puts the newest copy of `price_targets` of `finance` into `finance`; the third, that of a day. A table with a primary key
keeps the rows written since the copy was made, and those of the copy take the place of rows with the same key. A table without one (`ticker_industry`, and the
screens) is replaced as a whole. If you aren't sure, put the copy into a new database first, and look at it there:

```bash
npx wrangler d1 create scratch
python3 load-copy.py finance price_targets scratch
npx wrangler d1 execute scratch --remote --command "SELECT COUNT(*) FROM price_targets"
```

(It was tried this way on December 24, 2026, with six tables of the four databases: every value was the same as in the original.)

To make copies now, not on the 5th: `npx wrangler workflows trigger schwab-updater-database-copies`.

### Making a database again

(Nobody has had to restore one or make one again yet, so the times are
estimates, but for that of `insider-purchases`.)

| Database | Made again by | What only the copies have |
|---|---|---|
| `finance` | the update, from an empty database with `ticker_industry` in it: some hours | the list `ticker_industry` itself; what analysts said on past days (`analyst_estimates`, `analyst_ratings`, the price targets); the dividends seen (`stock_dividend_history`); the mortgage bonds' prices of more than ten years ago (`tba_prices`) |
| `insider-purchases` | its Workflow: about 40 minutes | nothing |
| `company-screens` | nothing | every month's screen |
| `past-screens` | `company-screen-backtest`, then `load-past-screens.py`: hours | the screens as they are; new ones would have their prices on that day's footing |
| `house-prices` | its Workflow | the forecasts of past months |
| `local-economy` | `load-local-economy.py`, then its Workflow | nothing |
| `fed-holding-companies` | `load-fed-data.py`, with the files downloaded again | nothing |
| `store-locations` | `store-locations-update`, then `load-store-locations.py`: over an hour | nothing |

`npx wrangler d1 export company-screens --remote --output=company-screens.sql` writes a whole database to a file, if you want a copy of your own.

## Trying it without Cloudflare

`npm test` (Node 22 or later) runs the tests against a fake Schwab and a stand-in for D1 made of Node's own SQLite. They cover the password and cookie, the
sign-in (including a code nobody here asked for), the encrypted tokens, the market sources (read from the shapes their real answers have, and the current-coupon SQL
checked against the Mac's own values), a full fill of dividends and weekly and monthly prices batch by batch, the
one-row-a-stock update a week later, each stock's return over a year (and again the week after), a day's update as a Workflow (waiting when Schwab says "too many requests", stopping when the sign-in has run out or
Schwab answers nothing), what a fake FMP says of the stocks (all at first, then a share a day, a new stock, each of the seven tables, the ratings counted, a stock the plan does not cover, a wrong key, "too many requests"), and two batches at once; in `test/splits.test.js`, a split, a reverse split, a split already handled,
a Schwab that is late, has no prices, or misses the split, and requests that fail; in `test/database-copies.test.js`, that each copy makes its table again, value for value, that only what has changed is copied, and that the Schwab sign-in never is; and, in `test/api.test.js`, the API: the key, what a statement may be (every kind of writing and every
way found of hiding one, refused), the answer a page at a time, and the version; and, in `test/handout.test.js`, the sign-in given to the Lisp programs: its key
(no other opens it), a sign-in made on the Mac, and a token renewed when it has run out or been refused, and not in the middle of a batch. `test/serve.js` runs
the Worker on a port of this computer, from a SQLite file, and the Lisp interpreter's own tests (`test_cloud_database.py` and `test_schwab_worker.py`, in
`lisp_interp/tests`) use it through the real clients. The Workflow itself (`src/workflow.js`) is too small to test without Cloudflare; its logic is in `src/daily.js`.

## The files

| File | What it does |
|---|---|
| `src/worker.js` | what Cloudflare runs: the Worker and the Workflow |
| `src/index.js` | the pages, and the daily trigger |
| `src/workflow.js`, `src/daily.js` | the day's update: batches until nothing is behind |
| `src/updates.js` | one batch: what to ask Schwab for next; the dividends; what the page shows |
| `src/prices.js` | the weekly and monthly prices: which stocks are behind, asking Schwab, saving the answers |
| `src/splits.js` | the stocks that have split, whose prices are read again, and corrected if Schwab has missed the split |
| `src/fmp.js` | what FMP says of each stock (analysts, price targets, earnings reports, debt, sector and industry), a share of the stocks each day |
| `src/schwab.js` | signing in, the encrypted tokens, asking Schwab |
| `src/market.js`, `src/sources/` | FINRA, the Treasury, the New York Fed, FRED, and the current coupons |
| `src/house-prices.js` | the monthly load of Zillow's house prices |
| `src/database-copies.js`, `load-copy.py` | the monthly copies of what could not be downloaded again, and putting one back |
| `src/local-economy.js`, `load-local-economy.py` | the monthly load of the BLS's jobs and unemployment, and the load of their history |
| `src/company-screen.js`, `src/insider-purchases.js`, `src/delisted-stocks.js` | the three jobs whose work is Python, in a container: starting it, and saving what it found |
| `src/containers.js`, `src/container-job.js` | the containers, and what those jobs share |
| `container-jobs/` | the Python that runs in the containers, which uses the Lisp interpreter's own modules |
| `past-screens-schema.sql`, `load-past-screens.py` | the database of the screens of days in the past, and the load of it from a file |
| `stores-schema.sql`, `load-store-locations.py` | the database of companies' stores by state, and the load of new reports from a file |
| `src/coverage.js` | what the database has of each kind of data: earliest day, latest day, rows |
| `src/returns.js` | each stock's return over a year, with its market cap and dividend |
| `src/api.js`, `src/readonly.js` | the read-only API, and the check that a statement only reads |
| `src/handout.js` | the Schwab sign-in, for the Lisp programs: an access token, and a sign-in made on the Mac |
| `src/shared.js` | what the jobs that ask Schwab share: pacing, the kinds of error |
| `set-database-key.sh` | makes the API's key, gives it to the Worker and the credentials file |
| `set-schwab-sign-in-key.sh` | makes the key to the Schwab sign-in, gives it to the Worker and the credentials file |
| `set-secrets.sh` | gives the Worker its keys from the credentials file |
| `src/session.js` | the password and its cookie, and the check of a program's key |
| `src/dates.js` | weeks and months, as the Lisp library has them |
| `src/store.js` | settings, the lock, the log |
| `src/page.js` | the HTML |
| `src/config.js` | the numbers, with names |
| `schema.sql` | the tables of `finance`; the other databases' are in the other `-schema.sql` files |
| `test/` | the tests and the fakes |
