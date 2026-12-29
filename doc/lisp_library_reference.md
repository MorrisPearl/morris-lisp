# morris-lisp — The library

The functions for investment analysis: getting data (prices, option chains,
and accounts from Schwab and tastytrade; economic and financial data from
FRED, the SEC, the FDIC, the BLS, the BEA, the Census Bureau, and Alpha
Vantage; any web API, and SQLite), statistical models (regression, linear
programming, and stratification), dates and cash flows, and investments
(option prices, the volatility smile, option checks, and portfolios), and
maps. Yield curves, and simulated paths of interest rates and of investment
prices, are in their own manual, [lisp_paths_manual.md](lisp_paths_manual.md), regression in
[lisp_regression_manual.md](lisp_regression_manual.md), baseball (`lib/baseball.lsp`)
in [lisp_baseball_manual.md](lisp_baseball_manual.md). Most are builtins,
written in Python; the rest are libraries in `lib/`, written in Lisp.

The language itself, and the general builtins these all work with --
tables, vectors and statistics, dates, charts, and displaying and saving
things -- are in the language manual,
[lisp_interpreter_reference.md](lisp_interpreter_reference.md). A section
name in quotes is a section of this manual, unless it says it's in that
one.

For a guide to the economic and financial data by topic -- which agency
publishes what, and which function gets it -- see
[economic_data_guide.md](economic_data_guide.md). The programs in `examples/`
that use all this are described in
[lisp_example_programs.md](lisp_example_programs.md).

<!-- This list is made from the headings below: after adding or renaming a section, run
     python3 tools/make_contents.py -->
## Contents

- [Where things are](#where-things-are)
- [Getting data](#getting-data)
  - [Downloading data from the web](#downloading-data-from-the-web)
  - [FRED (Federal Reserve Bank of St. Louis) data](#fred-federal-reserve-bank-of-st-louis-data)
  - [The New York Fed's reference rates (SOFR, EFFR, ...)](#the-new-york-feds-reference-rates-sofr-effr-)
  - [SEC financial statements](#sec-financial-statements)
  - [SEC filings: what companies write](#sec-filings-what-companies-write)
  - [FDIC bank data](#fdic-bank-data)
  - [Small banks whose stock trades](#small-banks-whose-stock-trades)
  - [House prices](#house-prices)
  - [Jobs and unemployment](#jobs-and-unemployment)
  - [Mortgage delinquency](#mortgage-delinquency)
  - [Do they foretell how banks do?](#do-they-foretell-how-banks-do)
  - [Which banks get bought?](#which-banks-get-bought)
  - [Where a company's stores are](#where-a-companys-stores-are)
  - [Do they foretell how chains of stores do?](#do-they-foretell-how-chains-of-stores-do)
  - [Holding companies' reports to the Federal Reserve](#holding-companies-reports-to-the-federal-reserve)
  - [Baby bonds](#baby-bonds)
  - [Census data](#census-data)
  - [Maps](#maps)
  - [The rest of the world](#the-rest-of-the-world)
  - [Population and economic statistics on maps](#population-and-economic-statistics-on-maps)
  - [BLS data](#bls-data)
  - [BEA data](#bea-data)
  - [World Bank and IMF data](#world-bank-and-imf-data)
  - [SQLite](#sqlite)
  - [tastytrade (real broker data)](#tastytrade-real-broker-data)
  - [Schwab (your accounts)](#schwab-your-accounts)
  - [FINRA (bond prices and market data)](#finra-bond-prices-and-market-data)
  - [A database of market history](#a-database-of-market-history)
  - [The database on Cloudflare](#the-database-on-cloudflare)
  - [What is stored on Cloudflare](#what-is-stored-on-cloudflare)
  - [Do industries separate returns?](#do-industries-separate-returns)
  - [Alpha Vantage (dividends, prices, analysts' estimates)](#alpha-vantage-dividends-prices-analysts-estimates)
  - [Financial Modeling Prep (dividends, prices, earnings, price targets, profiles)](#financial-modeling-prep-dividends-prices-earnings-price-targets-profiles)
  - [A parser framework](#a-parser-framework)
- [Reporting](#reporting)
  - [Google Sheets](#google-sheets)
  - [Three-statement models](#three-statement-models)
  - [Screening companies](#screening-companies)
  - [Choosing companies, and checking the choice](#choosing-companies-and-checking-the-choice)
  - [A brief on a company](#a-brief-on-a-company)
  - [Insiders who are buying](#insiders-who-are-buying)
  - [Special situations](#special-situations)
  - [Comparing companies](#comparing-companies)
  - [Reports with control breaks](#reports-with-control-breaks)
- [Dates and cash flows](#dates-and-cash-flows)
  - [Monthly time series](#monthly-time-series)
  - [Trading days (the NYSE's calendar)](#trading-days-the-nyses-calendar)
  - [Day counts and cash flows](#day-counts-and-cash-flows)
- [Statistical models](#statistical-models)
  - [Yield curves and paths of rates](#yield-curves-and-paths-of-rates)
  - [Regression models](#regression-models)
  - [Models fitted to Freddie Mac's loans](#models-fitted-to-freddie-macs-loans)
  - [Clustering by e-means](#clustering-by-e-means)
  - [Linear programming](#linear-programming)
  - [Stratification tables](#stratification-tables)
  - [Hand-drawn charts](#hand-drawn-charts)
  - [Vega charts](#vega-charts)
- [Games](#games)
  - [Backgammon](#backgammon)
- [Investments](#investments)
  - [Option prices](#option-prices)
  - [Implied volatility smiles: finding options out of line](#implied-volatility-smiles-finding-options-out-of-line)
  - [Simulating investment prices](#simulating-investment-prices)
  - [Checking option prices against simulated paths](#checking-option-prices-against-simulated-paths)
  - [Valuing options three ways](#valuing-options-three-ways)
  - [Option spreads](#option-spreads)
  - [Covered calls](#covered-calls)
  - [A scenario: every position, every expiration](#a-scenario-every-position-every-expiration)
  - [Portfolios](#portfolios)
  - [The risk of your holdings](#the-risk-of-your-holdings)
  - [Factor exposures](#factor-exposures)
  - [Backtests](#backtests)
- [Taxes](#taxes)
  - [Income taxes in New York City](#income-taxes-in-new-york-city)

## Where things are

The functions for investment analysis, in the order an analysis uses them.

1. **Data.** "Schwab (your accounts)": prices, quotes, your positions and
   orders. "tastytrade (real broker data)": option chains, futures curves,
   and SOFR rates. "FRED (Federal Reserve Bank of St. Louis) data", "SEC
   financial statements", "FDIC bank data", "BLS data", "BEA data",
   "Census data", and "Alpha Vantage (dividends)". Anything else on the
   web: "Downloading data from the web". Files: "SQLite", `load-csv`
   (under "Input / output", in the language manual), and, for text in a
   small language of its own, "A parser framework". Each gives a
   **table**, so they all work the same way after that. And the other way:
   "Google Sheets" sends tables out, to a spreadsheet, "Three-statement models" makes a
   company's statements and a forecast of them, as formulas, in one, and "Reports with
   control breaks" writes a table as a text report, with totals for each group.
   What is saved on Cloudflare, ready to be asked with SQL -- the stocks' prices, insiders' purchases,
   house prices, jobs, holding companies' reports: "What is stored on Cloudflare".
   To find companies: "Screening companies" (every company, with its price, ratios and ranks),
   "Choosing companies, and checking the choice", and "A brief on a company".
2. **Tables and numbers.** In the language manual: "Tables", "Vectors",
   "Vector math and statistics" (`vector-drawdowns` is there), "Displaying
   tables", "Charting", and "Saving variables". Here: "Stratification
   tables" (and `stratify-explorer`, a form in a notebook for choosing them) and "Maps".
3. **Dates.** "Dates", in the language manual. Here: "Trading days (the
   NYSE's calendar)", "Monthly time series" (daily data made monthly, and
   several series lined up), and "Day counts and cash flows" (`npv`, `irr`,
   `bond-yield`, `duration`, ...).
4. **Simulated prices.** An investment's returns, with its dividends, and
   paths of its price made from its own history, started as calm or as wild
   as the market is today: Part 4 of [lisp_paths_manual.md](lisp_paths_manual.md).
   "Portfolios":
   several investments together, their covariance and correlation, a
   portfolio's value, and Markowitz's best weights. "The risk of your
   holdings": each holding's Greeks, beta-weighted, added up, and what the
   account gains if the market moves. "Factor exposures": returns regressed
   on the Fama-French factors. "Backtests": a rule's weights traded on past
   prices, with costs.
5. **Options.** "Option prices": Black-Scholes, implied volatility, the
   Greeks, and American options (`binomial-tree` shows the tree). "Implied
   volatility smiles": options out of line with the rest of their chain.
   "Checking option prices against simulated paths": options out of line
   with the underlying's history. "Valuing options three ways": a stock's
   options by Black-Scholes, a binomial tree, and simulated paths, next to
   their bids and asks. "Option spreads": the best position to take, if you expect
   the stock at a price on the day its options expire, with the order to trade it, for
   seventeen kinds of position (vertical spreads, butterflies, iron condors, straddles, strangles,
   single options, covered calls, protective puts, collars, and owning the stock),
   and the best of each side by side. "A scenario: every position, every expiration": for a
   price on any date, every position of every expiration on or after it, ranked by the return on
   the money it commits, with what it loses if you are wrong and if nothing happens.
   "Covered calls": which stocks have calls worth selling against their shares.
6. **Rates and mortgages.** The Treasury's, the Fed's and SOFR futures' yield curves,
   and the two-factor model of rates, with paths of rates drawn from it and fitted to
   option prices, are in their own manual, [lisp_paths_manual.md](lisp_paths_manual.md); futures curves
   (`futures-curve-fit`), `lib/column_engine.lsp` and `lib/template.lsp`, tables of
   formulas, and `lib/freddie_prepayment.lsp` and `lib/freddie_default.lsp`, a prepayment model and a default model fitted to Freddie Mac's loans. A structured deal, a tree of tranches with interest, principal, losses
   and shortfalls, is in its own manual, [lisp_cmo_manual.md](lisp_cmo_manual.md)
   (`lib/deal.lsp`).
7. **Models.** Regression, in its own manual, [lisp_regression_manual.md](lisp_regression_manual.md) (least squares,
   least absolute deviation, quantiles, logistic, Poisson, ridge and lasso, nonlinear, and splines of them),
   "Clustering by e-means", "Linear programming", and `lib/solver.lsp`. Baseball, as a chain of states played from Retrosheet's plays, is in its own manual,
   [lisp_baseball_manual.md](lisp_baseball_manual.md) (`lib/baseball.lsp`).

**Built in, or loaded.** Everything above is built in, and there whenever
the interpreter is, except the libraries in `lib/`, which are loaded with
`(load "name.lsp")`: `vol_smile.lsp`, `option_check.lsp`, `option_methods.lsp`,
`solver.lsp`, `column_engine.lsp`, `template.lsp`, and `model_utils.lsp`, among others. (Their functions can be
called without loading them, too: every notebook, console, and script loads
`lib/autoloads.lsp`, which makes a stand-in for each: see `lazy-load`.) The rule: what has to be fast, or talks
to the world outside, is a builtin, written in Python; a model made of
those is a library, written in Lisp, to be read and changed.

**Examples.** `examples/` has a program for most of this, run from that
directory with `python3 ../lisp_interpreter.py name.lsp`; all of them are
described in [lisp_example_programs.md](lisp_example_programs.md), which also
explains the programming techniques they show:
`investment_paths_example.lsp` (simulated prices, an option on them, and
dividends), `option_methods_example.lsp` (a stock's listed options valued
by Black-Scholes, a binomial tree, and simulated paths, next to their bids
and asks: give it the stock's symbol), `vol_smile_example.lsp`, `option_chain_example.lsp`,
`fred_example.lsp`, `sec_example.lsp`, `fdic_example.lsp`,
`census_bls_example.lsp`, `bea_example.lsp`, `prepayment_demo.lsp`,
`regression_kinds_example.lsp` (the kinds of regression on the same data,
charted -- with a floor and ceiling, a quantile band, a smooth spline --
and cross-validated), and `deal_example.lsp` (a structured deal).

## Getting data

Each of these gives a table (see "Tables", in the
[language manual](lisp_interpreter_reference.md#tables)), so the data from
all of them works the same way after that.

When a site can't be reached, doesn't answer, or says it can't answer now,
the error is a **network** error, which a program can catch alone and get
past -- use a saved copy, or try later -- while any other error stops it as
usual:

```lisp
(define rates
  (catch-error (fred-table creds '("DGS10")) (message) :only (network)
    (load-variables "rates.json")     ; a copy saved earlier with (save-variables "rates.json" rates)
    rates))
```

(See "Catching only the problems you expect" in the language manual.)

### Downloading data from the web

(In `lisp_http.py`.) These reach any web API that returns JSON, CSV, or
plain text — the New York Fed's SOFR history, the Treasury's yield curves,
the BLS, and so on — without writing any Python.

**Caching.** Each takes an optional `cache-hours`. Given a number of hours,
the download is saved on disk, and asking for the same URL again within
that many hours reads the saved copy instead of the network: reruns are
fast, you stay under the API's rate limits, and a notebook gives the same
answer twice. Without `cache-hours` (or with 0), every call downloads.
Saved copies go in `~/.cache/morris_lisp/http`, or the directory named by
the `LISP_HTTP_CACHE` environment variable. A saved copy more than 31
days old is deleted when a new one is saved, so the directory doesn't
only grow. (None of the built-in data functions keeps one longer, so a
`cache-hours` of more than 744 acts as 744.)

**Headers.** Each also takes an optional `headers`: a list of
`(name . value)` pairs to send with the request, for an API that wants a
key in a header.

A failed download — a bad URL, no network, or an error status from the
server — raises a `LispError` giving the URL and the server's reason.
Some failures may pass: no answer, a dropped connection, or the server's
own trouble (HTTP 500 and up). Those are tried once more, two seconds
later, before giving up. A failure that won't pass, such as a 404 (no
such page), isn't tried again.

#### `(http-get-json url [cache-hours headers])`
The JSON at `url`, as Lisp data: a JSON object becomes a hash table with
string keys (read it with `hash-table-ref`), an array becomes a list,
`true`/`false` become `#t`/`#f`, and `null` becomes `'()`.

```lisp
; The latest three SOFR fixings, from the New York Fed (no API key needed):
(define reply (http-get-json "https://markets.newyorkfed.org/api/rates/secured/sofr/last/3.json" 12))
(define fixings (hash-table-ref reply "refRates"))
(map (lambda (f) (list (hash-table-ref f "effectiveDate") (hash-table-ref f "percentRate")))
     fixings)
; e.g. (("2026-09-23" 3.87) ("2026-09-22" 3.87) ("2026-09-21" 3.85))
```

(`nyfed-rates`, below, gives these rates as a table.)

#### `(http-get-csv url [headings cache-hours headers] [:text columns] [:skip rows] [:missing texts] [:separator char])`
The CSV file at `url`, as a table, read exactly as `load-csv` reads a file:
`:text` names the columns to keep as strings, as written, such as zip
codes, which would lose their leading zeros as numbers; `:skip` leaves out the
notes above the header, and `:missing` names what is read as a blank, such as
`"NA"` (see `load-csv`, in the language manual). `headings` is `#t`, `#f`, or a list of the
column names to use, as for `load-csv`; `:separator` is the character between the values of a line, if it is not a comma
(`"|"`, `";"`, `"\t"` for a tab).

```lisp
; Zillow's home values by zip code: the zip is RegionName (RegionID is Zillow's own number)
(define zips (http-get-csv "https://files.zillowstatic.com/research/public_csvs/zhvi/Zip_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv"
                           #t 24 :text "RegionName"))
```

```lisp
; The Treasury's daily par yield curve for 2026 (dates are MM/DD/YYYY, read as dates; newest day first):
(define ust (http-get-csv (string-append
                "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
                "daily-treasury-rate-archives/par-yield-curve-rates-2026.csv")
              #t 12))
(series-monthly (table-select ust '("Date" "10 Yr")))   ; monthly averages of the 10-year yield
```

#### `(http-get-text url [cache-hours headers])`
The page at `url`, as a string.

#### `(http-url base parameters)`
`base` with a query string built from `parameters` — a list of
`(name . value)` pairs, or a hash table. The values are encoded properly,
so spaces and symbols in them are safe.

```lisp
(http-url "https://x.org/data" (list (cons "series" "DGS10") (cons "limit" 5)))   ; => "https://x.org/data?series=DGS10&limit=5"
(http-url "https://x.org/data" (list (cons "q" "a b&c")))    ; => "https://x.org/data?q=a+b%26c"
```

#### `(http-clear-cache)`
Deletes every saved download, and returns how many there were. It doesn't
delete the maps' boundary files, which are kept for good in their own
directory (see "Maps").

### FRED (Federal Reserve Bank of St. Louis) data

#### `(fred-table creds ids [:start-date d :end-date d :frequency f :cache-hours h])`
One FRED series, or a list or vector of them, by ID (`"UNRATE"`,
`"DGS10"`), as a table, like the other data functions give:

- a `date` column, oldest first;
- a column for each series, headed by its ID;
- NaN where a series has no value for a date, so daily, weekly, and
  monthly series line up by date.

`creds` is the credentials file's path; its `"fred_api_key"` entry goes
with each request. The table covers all of each series, unless
`:start-date` or `:end-date` (a date, or `"YYYY-MM-DD"`) says otherwise.
`:frequency "quarterly"` (or `"weekly"`, `"monthly"`, `"annual"`) has FRED
average each series over each period, dated its first day: a monthly
series becomes the average of each quarter's three months.
Each download is kept for 12 hours, unless `:cache-hours` says otherwise
(0 downloads it every time). FRED's site (https://fred.stlouisfed.org)
finds a series' ID.

```lisp
(define rates (fred-table creds '("DGS10" "FEDFUNDS" "MORTGAGE30US") :start-date (date 2020 1 1)))
(plot-chart (list (list "10-year Treasury" (table-column rates "date") (table-column rates "DGS10"))
                  (list "30-year mortgage" (table-column rates "date") (table-column rates "MORTGAGE30US"))))
```

`examples/fred_example.lsp` has more: a whole series, a date range, and
several series lined up by month.

### The New York Fed's reference rates (SOFR, EFFR, ...)

(In `lisp_nyfed.py`.) The overnight rates the Federal Reserve Bank of New York publishes
each business day, from its free API: no key or account needed. A rate is named by:

| Name | The rate | From |
|---|---|---|
| `"SOFR"` | the Secured Overnight Financing Rate: what overnight loans backed by Treasuries cost; floating-rate loans follow it | April 2, 2018 |
| `"TGCR"`, `"BGCR"` | the Tri-Party and Broad General Collateral Rates, parts of SOFR's market | April 2, 2018 |
| `"EFFR"` | the Effective Federal Funds Rate, the rate the Fed sets a target range for | July 3, 2000 |
| `"OBFR"` | the Overnight Bank Funding Rate | March 1, 2016 |
| `"SOFR-30"`, `"SOFR-90"`, `"SOFR-180"` | SOFR's average over 30, 90 and 180 days, as many floating-rate loans use it | March 2, 2020 |
| `"SOFR-INDEX"` | what $1 put in SOFR on April 2, 2018 has grown to, compounding each day | March 2, 2020 |

Rates are in percent, as the Fed publishes them (`3.94`, not `0.0394`). A rate's date is
the day it is for; the averages and the index are dated the day they are published, which
is the next business day. FRED has some of these too (`"SOFR"`, `"DFF"`), and FRED's
`"DFF"` goes back to 1954; these come straight from the Fed, with the rest of what it
publishes about them.

#### `(nyfed-rates names [:start-date d :end-date d :cache-hours h])`
One rate, or a list of them, by name, as a table like `fred-table`'s: a `date` column,
oldest first, and a column for each rate, headed by its name in capitals, with NaN where
a rate has no value for a date. The table covers each rate's whole history, unless
`:start-date` or `:end-date` (a date, or `"YYYY-MM-DD"`) says otherwise. Each download is
kept for 12 hours, unless `:cache-hours` says otherwise (0 downloads it every time).

```lisp
(define rates (nyfed-rates '("SOFR" "EFFR") :start-date "2025-01-01"))
(plot-chart (list (list "SOFR" (table-column rates "date") (table-column rates "SOFR"))
                  (list "EFFR" (table-column rates "date") (table-column rates "EFFR"))))
```

#### `(nyfed-rate-details name [:start-date d :end-date d :cache-hours h])`
One rate with all the Fed publishes about it each day, as a table: `date`; `rate`;
`percentile-1`, `percentile-25`, `percentile-75` and `percentile-99`, the rates that 1%,
25%, 75% and 99% of the day's dollars traded at or below; `volume-billions`, the dollars
traded, in billions; and for EFFR, `target-from` and `target-to`, the Fed's target range.
For `"SOFR-30"`, `"SOFR-90"`, `"SOFR-180"` and `"SOFR-INDEX"` it is all four:
`average-30-day`, `average-90-day`, `average-180-day` and `index`. The options are as for
`nyfed-rates`.

```lisp
(define effr (nyfed-rate-details "EFFR" :start-date "2026-01-01"))
(table-tail effr 3)       ; date, rate, the percentiles, volume-billions, target-from, target-to
```

`examples/sofr_and_mortgage_rates.lsp` asks whether the 30-year mortgage rate can be told
from SOFR. Over the years the two move together, but from week to week a mortgage rate
follows the 10-year Treasury yield, and SOFR adds nothing once that is known.

### SEC financial statements

(In `lisp_sec.py`.) The income statement, balance sheet, and cash flow
statement of any company that files with the SEC, in a standard form.
Every 10-K and 10-Q is filed with its numbers tagged in XBRL — XML in
which each number is a *fact*: a concept from a standard list (the
US-GAAP taxonomy: `NetIncomeLoss`, `Assets`, ...), a value, a unit, and
the period it covers. The SEC collects every fact a company has filed
into one file, its *company facts*; these functions download that and
arrange the facts as statements. That works for any company that files
XBRL: all US public companies since about 2011 (the largest since 2009),
and foreign companies that file annual reports (20-F, 40-F).

**Credentials.** The SEC asks every program that downloads from it to say
who's asking, with a name and an email address. Put them in your
credentials file (the one `tastytrade-*` and `fred-table` use) as
`"sec_user_agent"`:
```json
{"sec_user_agent": "Jane Smith jane@example.com", ...}
```
Each function takes the credentials file's path first, and a company: its
ticker (`"AAPL"`, `"BRK.B"`) or its CIK number (`320193`). A company's
facts are downloaded once and kept for 12 hours (in the cache
`http-clear-cache` empties), so asking for several statements is quick.

**Normalized.** Companies don't all tag a number the same way: revenue is
`Revenues` for some and `RevenueFromContractWithCustomerExcludingAssessedTax`
for others — and Apple switched from one to the other in 2018. So each line
of the statements has a list of concepts to try, in order, for each
period (`LINE_ITEMS` in `lisp_sec.py`; the `source` column of a statement
says which were used). Gross profit, total liabilities, and free cash flow
are worked out from other lines (revenue less cost of revenue, and so on)
when a company doesn't report them. A company that reports under IFRS
rather than US GAAP (many foreign companies) is covered too, in its own
currency (the `unit` column: `EUR`, `JPY`, ...). A line a company doesn't
report — interest expense, at many — is missing, and a statement leaves
out lines that have no values at all.

**Periods.** A fiscal year is the period an annual report covers, however
the company's year falls (Apple's ends in late September). A quarter's
income and cash flows come from its 10-Q; when the 10-Q gives only the
year to date (as most cash flow statements do), the quarter is the year to
date at its end less the year to date at the end of the quarter before,
and the fourth quarter, which has no 10-Q, is the year less the first three
quarters. Per-share amounts and share counts are averages, not sums, so a
fourth quarter has them only if the company reported them for the quarter
by itself. A company outside the US files only annual reports with the
SEC, so it has no quarters. When a number was reported more than once —
last year's figure appears again in this year's 10-K — the most recently
filed one is used, so restatements are picked up.

#### `(sec-income-statement creds company [:period p :count n :in-millions flag])`, `(sec-balance-sheet ...)`, `(sec-cash-flow-statement ...)`
A statement laid out as the company would show it: a table with a row per
line item (`item`), a column per period, named by the date it ends (newest
first), then `unit` and `source`. `:period` is `"annual"` (the default),
`"semiannual"` (half years) or `"quarterly"`; `:count` is how many periods (5
years, 6 half years or 8 quarters, unless given). Amounts are in millions unless `:in-millions` is `#f`; per-share
amounts never are.

| Statement | Lines |
|---|---|
| income | revenue, cost of revenue, gross profit, research and development, selling, general and administrative, operating expenses, operating income, interest expense, income before taxes, income tax, net income, earnings per share (basic and diluted), average shares (basic and diluted) |
| balance sheet | cash and equivalents, short-term investments, receivables, inventory, total current assets, property, plant and equipment, goodwill, intangible assets, total assets, accounts payable, current debt, total current liabilities, long-term debt, total liabilities, stockholders' equity, equity with minority interests, total liabilities and equity, shares outstanding |
| cash flow | cash from operations, depreciation and amortization, stock-based compensation, capital expenditures, free cash flow (cash from operations less capital expenditures), cash from investing, cash from financing, dividends paid, shares repurchased |

Payments (capital expenditures, dividends, buybacks) are positive numbers,
as companies report them.

```lisp
(display-table (sec-income-statement creds "AAPL"))
(display-table (sec-balance-sheet creds "MSFT" :period "quarterly" :count 4))
```

#### `(sec-financials creds company [:period p :count n])`
Every line of all three statements, arranged for working with: a row per
period (oldest first) and a column per line, named by its key (`revenue`,
`net-income`, `total-assets`, `free-cash-flow`, ... — the lines above,
lower case, joined by hyphens), after `period-end`, `fiscal-year`, and
`fiscal-period` (`FY`, or `Q1` to `Q4`). Amounts are in dollars (or the
company's currency) and shares, as reported.

```lisp
(define f (sec-financials creds "KO"))
(define net-margin (/ (table-column f "net-income") (table-column f "revenue")))
(define return-on-equity (/ (table-column f "net-income") (table-column f "stockholders-equity")))
```

#### `(sec-facts creds company concept)`
Every value the company has reported for one concept — `"NetIncomeLoss"`
(US GAAP), or with its taxonomy, `"ifrs-full:Revenue"` — in every filing:
a table with the columns `start` (missing for a balance, which is at a
moment), `end`, `value`, `unit`, `fiscal-year` and `fiscal-period` (of the
filing), `form` (`10-K`, `10-Q`, ...), `filed`, `frame` (the calendar
period the SEC assigns it, as `CY2024Q3`), and `accession` (the filing's
number). For anything the statements don't include.

#### `(sec-values creds company concepts [:period "annual" :count 5])`
Any concepts, laid out as `sec-financials` lays out the statements: a row per period (oldest first: `period-end`, `fiscal-year`,
`fiscal-period`) and a column for each concept, named as the concept is. A balance (a value at a moment, such as `"Assets"`) is its value at
the end of the period; a flow (such as `"Revenues"`) is its value for the period, worked out for a fourth quarter from the year less the
nine months, as for the statements. A period or a concept the company has no value for is missing. `concepts` is a list of names as
`sec-concepts` gives them, or one name. `vendor-financing`, below, is built on it.

```lisp
(sec-values creds "NVDA" '("Revenues" "EquitySecuritiesFvNi") :period "quarterly" :count 4)
```

#### `(sec-concepts creds company)`
Every concept the company has reported: a table with its `taxonomy`,
`concept`, `label`, `unit`, how many `facts`, and the end of the `first`
and `last` period. To see what's there to ask `sec-facts` for.

#### `(sec-company creds company)`
A hash table with the company's `"name"` and `"cik"`.

`examples/sec_example.lsp` shows the three statements for Apple, quarters
for Microsoft, margins and returns for three companies, and every annual
EPS figure Coca-Cola has filed.

#### Vendor financing: `(vendor-financing creds ticker [:count 8])`

(In `lib/vendor_financing.lsp`.) How much of a company's sales its own money pays for. Much of the building of data centers for artificial
intelligence is paid for with borrowed money: Oracle's bonds, private-credit funds that lend against data centers and chips, and the chip
makers themselves. `vendor-financing` shows the last, for any company, from what it reports to the SEC: the stakes it buys in other companies (often its customers), the gains it books when they rise, and the debts of others
it guarantees, beside its revenue (billions of dollars):

```lisp
(vendor-financing creds "NVDA")
```

For Nvidia, in the quarters to July 2026 (its fiscal year 2027 starts at the end of January 2026):

| Quarter ending | Revenue | Private stakes | Public stakes | New money in stakes | Per dollar of sales | Gains on stakes | Share of pretax income | Guarantees |
|---|---|---|---|---|---|---|---|---|
| 2025-10-26 | 57.0 | 8.2 | | | | 1.4 | 4% | 0.9 |
| 2026-01-25 | 68.1 | 22.3 | 12.9 | | | 5.5 | 11% | |
| 2026-04-26 | 81.6 | 42.3 | 30.2 | 21.5 | 26 cents | 15.9 | 23% | |
| 2026-07-26 | 96.2 | 47.9 | 42.8 | 10.3 | 11 cents | 7.8 | 11% | 108.5 |

So, in the first half of its fiscal year 2027, Nvidia put about 18 cents into stakes in other companies for each dollar of its sales,
and the rise in the value of those stakes was 11% to 23% of its income before taxes. Its 10-Q for that quarter (`sec-filings`,
`sec-filing-text`) says more than the numbers do:

- The stakes are "in AI model makers, infrastructure financiers, and other private companies": $99 billion in all, with $25 billion more
  committed. Not all of them are customers (a stake in Intel is not a purchase of Nvidia's chips), so 18 cents is an upper limit on the
  part of its sales paid for with its own money, and a rough one: a customer that gets money from Nvidia also gets it from others.
- It guarantees $108.5 billion of others' obligations, $105 billion of it for leases of data centers being built in Ohio for OpenAI, under
  which Nvidia pays the landlord if OpenAI doesn't. These begin as the buildings are finished, from 2028.
- It has agreed to buy $36 billion of computing over about six years from "AI clouds" that buy its chips, if they can't sell it to others.
- It gives some customers up to a year to pay.

This is vendor financing, the same thing the makers of telecom equipment (Lucent, Nortel) did for their customers in the late 1990s.
It means two things: if its customers fail, the chip maker's own shares fall with theirs (it owns their shares and stands behind their
leases); and the gains on its stakes, a fifth of its income in one quarter, are profits that a fall in its customers' value would take back.

### SEC filings: what companies write

(In `lisp_sec_filings.py`, and `lib/filing_tone.lsp`.) The SEC financial
statements are the numbers companies report; these read the words. EDGAR
keeps every filing: 10-Ks and 10-Qs, 8-Ks (news a company must report
within days: its results, a new chief executive, a merger), and the rest.
They take the credentials file's path and a company (a ticker or a CIK
number), as the financial statements do, and need the same
`"sec_user_agent"` entry. A filing never changes, so its text is kept for
a week; a list of filings, for 12 hours.

**The tone of the words.** A filing's words are scored by the
Loughran-McDonald word lists: lists, made by Tim Loughran and Bill
McDonald of the University of Notre Dame from reading 10-Ks, of the words
that make a financial report sound negative, positive, uncertain,
litigious (about lawsuits), or constraining. Lists made for everyday
English call words such as "liability", "tax", and "cost" negative, which
in a 10-K they aren't. The lists are free for research, not for
commercial use, as one CSV file from
https://sraf.nd.edu/loughranmcdonald-master-dictionary/. Download it and
put it in `morris_lisp/data` (git leaves it out) or leave it in your
Downloads folder: `text-tone` finds it in either, or where `:word-lists`
says.

What a tone tells you is mostly a change: a company's next 10-K against
its last, or one company against others in its business. Filings are
written to sound cautious, so the negative words are always well ahead of
the positive ones. In 10-Ks' risk factors, about 3 to 5 percent of the
words are on the negative list, and under 1 percent on the positive.

#### `(sec-filings creds company [:forms f :count n])`
The company's filings: a table with a row for each, oldest first, of its
`filing-date`; `report-date`, the end of the period it reports on (`'()`
for a filing that doesn't report on one); `form` (`"10-K"`, `"10-Q"`,
`"8-K"`, ...); `items`, for an 8-K the numbers of the items it reports
(`"2.02"` is results, `"5.02"` a change of officers, `"1.01"` a major
agreement); `description`; `accession`, the SEC's number for the filing;
and `url`, its main document, for `sec-filing-text`. `:forms`, a form or a
list of them, keeps just those; `:count` keeps just the most recent that
many. A filing from before about 2001 has no main document, and its `url`
is the whole filing as one text file, the way it was sent to the SEC.

```lisp
(define apple-8ks (sec-filings creds "AAPL" :forms "8-K" :count 4))
(display-table apple-8ks '(("url" hide) ("description" hide)))
```

#### `(sec-insider-trades creds company [:count n])`
(In `lisp_sec_insiders.py`.) What the company's **insiders** -- its officers, its directors, and anyone who owns a tenth of
it -- have bought and sold of its shares, from the reports they must file within two business days (Form 4): a table with a
row for each trade of the last `:count` Form 4s (40 unless you say), oldest first, of `filing-date`, `date` (of the trade),
`insider`, `role` (their title, director, ten-percent owner), `code`, `what` (the code in words), `shares` (above 0 acquired,
below 0 disposed of), `price`, `value` (shares times price), `owned-after` (the shares they own after it), `planned` (`#t` if
the trade was under a plan set up in advance, a "10b5-1 plan"), and `url` (the Form 4). The codes that matter most: `P`, bought
in the open market with their own money, the trade that says the most; `S`, sold (often planned, which says little); `A`, a
grant of shares as pay; `M`, an option exercised; `F`, shares withheld for the tax on a grant; `G`, a gift. Only the shares
are read, not the table of options.

```lisp
(define trades (sec-insider-trades creds "AAPL"))
(display-table (table-where trades "code" "P"))             ; the open-market purchases
```

#### `(sec-filing-text creds url [:section s])`
The words of a filing, as plain text, a line for each paragraph (or row
of a table): the document at `url`, a `url` from `sec-filings`. With
`:section`, just one section of a 10-K or 10-Q, from its heading to the
next item's:

| `:section` | In a 10-K | In a 10-Q |
|---|---|---|
| `"risk-factors"` | Item 1A, Risk Factors (since 2005) | Part II, Item 1A: usually just the changes since the 10-K |
| `"management-discussion"` | Item 7, Management's Discussion and Analysis | Part I, Item 2, the same |

A filing without the section is an error of the kind `no-section`, which
`catch-error` can catch alone.

Some companies, most of the big banks among them, write their MD&A (and
sometimes their risk factors) as part of their annual report to
shareholders, and the 10-K's item only says where it is: *Information in
response to this Item 7 can be found in the 2025 Annual Report to
Shareholders under "Financial Review."* Then the section is read from
there, by the title the item quotes (or, if it quotes none, the section's
usual title, or one in parentheses on its heading): later in the 10-K's
own document, where JPMorgan and Exxon put their annual reports, or from
the annual report filed with it as Exhibit 13, as Wells Fargo does. It
runs from a line with that title to the next heading that starts another
part of the report (the risk factors, controls and procedures,
management's report on internal control, the auditors' report, or the
financial statements). An item that points to another filing -- a
10-Q's *see the risk factors in our Annual Report on Form 10-K* -- is
left as it is, a few dozen words; so is one that just says *Not
applicable*. A section of fewer than 150 words is most likely one of
these, and the `words` column of `filing-tone` shows it.

```lisp
(define latest (vector-ref (table-column (sec-filings creds "AAPL" :forms "10-K" :count 1) "url") 0))
(define risks (sec-filing-text creds latest :section "risk-factors"))
(display (substring risks 0 300))
```

#### `(text-tone text [:word-lists path])`
The tone of any text's words, by the Loughran-McDonald word lists: a hash
table of `"words"`, how many words the text has; `"negative"`,
`"positive"`, `"uncertainty"`, `"litigious"`, and `"constraining"`, the
percent of its words on each list; and `"net-tone"`, positive less
negative. A positive word just after "not", "no", "never", and the like
("not profitable") isn't counted, as Loughran and McDonald suggest. A text
with no words has NaN for each percent.

```lisp
(define tone (text-tone "Net sales declined on weak demand, though margins improved."))
(hash-table-ref tone "negative")   ; => 22.22... -- declined, weak: 2 of the 9 words
```

#### `(filing-tone creds company [:forms f :section s :count n :word-lists path])`
A company's filings, each scored by `text-tone` (in `lib/filing_tone.lsp`,
loaded when it's first called): a table with a row for each filing,
oldest first, of its `filing-date`, `report-date`, and `form`; `text-tone`'s
measures, as columns (`words`, `negative`, `positive`, `uncertainty`,
`litigious`, `constraining`, `net-tone`); and its `url`. `:forms` is
`"10-K"` unless it says; `:section` scores just that section of each (a
filing without it has 0 words, and NaN for the rest); `:count` keeps just
the most recent that many filings.

#### `(show-filing-tone tones)`, `(plot-filing-tone tones [:measures m :title t])`
A `filing-tone` table shown with each percent to two places; and a chart
of its measures, filing by filing -- negative, positive, and uncertainty,
unless `:measures` names others.

```lisp
(define apple (filing-tone creds "AAPL" :section "risk-factors" :count 10))
(show-filing-tone apple)
; filing-date  report-date  form   words  negative  positive  uncertainty  litigious  constraining  net-tone
; -----------  -----------  ----  ------  --------  --------  -----------  ---------  ------------  --------
; ...
; 2023-11-03   2023-09-30   10-K   9,827      4.59      0.50         2.61       1.40          1.13     -4.09
; 2024-11-01   2024-09-28   10-K   9,954      4.63      0.49         2.49       1.43          1.08     -4.14
; 2025-10-31   2025-09-27   10-K   9,817      4.75      0.49         2.71       1.68          1.16     -4.26
(plot-filing-tone apple :measures '("negative" "litigious"))
```

`examples/filing_tone_example.lsp` shows a company's risk factors, year by
year, and charts them.

### FDIC bank data

(In `lisp_fdic.py`.) Every FDIC-insured bank files a Call Report each
quarter — its balance sheet, income, loans, deposits, and capital — and the
FDIC publishes them, with ratios it works out from them, back to 1984,
through its BankFind API (https://api.fdic.gov/banks/docs/). These
functions put them in tables, in the same form as the SEC functions above.

The data is for each insured *bank*, not its holding company: Wells Fargo
Bank, N.A., not Wells Fargo & Company. A bank is its FDIC certificate
number (Wells Fargo Bank is 3511), or a name that matches just one bank
open now — `fdic-find-bank` looks them up. Each function takes the
credentials file's path first; its `"fdic_api_key"` entry, if it has one,
goes with each request (the key never appears in an error message).
Downloads are kept for 12 hours.

**Amounts and periods.** The FDIC reports dollars in thousands; these
functions give dollars (or millions, in the reports). Ratios are percents,
as the FDIC gives them: `1.46` means 1.46%. Income in a Call Report is for
the year to date; a quarter's figure is the FDIC's own quarterly one where
it has one (net income, net interest income, and most others), or else the
year to date less the year to date at the end of the quarter before. Ratios
for a quarter are for the quarter alone, annualized. A year is the four
quarters to December 31 — every bank's year, in a Call Report — so
`:period "annual"` gives the December reports, with income and ratios for
the whole year.

#### `(fdic-find-bank creds name)`
The banks, open or closed, whose names — now or before — match `name`,
largest first: a table of `cert` (the certificate number), `name`, `city`,
`state`, `total-assets` (dollars, at the last report), `active` (1 if
open), `holding-company`, and `last-report` (the date of its last Call
Report).

```lisp
(display-table (fdic-find-bank creds "silicon valley"))
```

#### `(fdic-balance-sheet creds bank [:period p :count n :in-millions flag])`, `(fdic-income-statement ...)`, `(fdic-ratios ...)`
A report laid out as a statement: a row per item, a column per report
date (newest first), then `unit` and `field` (the FDIC's name for it, for
`fdic-get` and `fdic-fields`). `:period` is `"quarterly"` (the default) or
`"annual"`; `:count` is how many periods (8 quarters or 5 years, unless
given); dollar amounts are in millions unless `:in-millions` is `#f`.
Ratios are rounded to two decimals here.

| Report | Items |
|---|---|
| balance sheet | cash and due from banks, securities, fed funds sold and reverse repos, loans and leases, allowance for credit losses, net loans, total assets, total deposits, insured and uninsured deposits (estimated), brokered deposits, fed funds purchased and repos, other borrowed money, total liabilities, equity capital; loans by type: real estate (1-4 family, multifamily, construction, nonfarm nonresidential), commercial and industrial, consumer, agricultural |
| income | interest income, interest expense, net interest income, noninterest income, noninterest expense, provision for credit losses, income before taxes, income taxes, net income, net charge-offs |
| ratios | return on assets, return on equity, net interest margin, efficiency ratio, net charge-offs / loans, noncurrent loans / loans, net loans / deposits, equity / assets, tier 1 leverage ratio, common equity tier 1 ratio, total risk-based capital ratio; and full-time employees |

```lisp
(display-table (fdic-balance-sheet creds 3511 :count 4))
(display-table (fdic-ratios creds "Wells Fargo Bank, National Association" :period "annual"))
```

#### `(fdic-financials creds bank [:period p :count n])`
Every item, arranged for working with: a row per period (oldest first)
and a column per item, named by its key (`total-assets`,
`uninsured-deposits`, `net-income`, `return-on-assets`, ... — the items
above, lower case, joined by hyphens), after `report-date` and `name`.
Dollars and percents.

```lisp
(define svb (fdic-financials creds 24735))          ; Silicon Valley Bank's last 8 quarters
(/ (table-column svb "uninsured-deposits") (table-column svb "total-deposits"))
```

#### `(fdic-get creds dataset [parameters])`
Any of the FDIC's datasets — `"financials"` (every Call Report field,
about 2,400 of them), `"institutions"`, `"failures"`, `"locations"`
(branches), `"history"` (mergers and other changes), `"summary"`, `"sod"`
(the summary of deposits, by branch), `"demographics"` — as a table, a
column per field, with fields as the FDIC gives them (dollars in
thousands; its own date formats). The parameters are a list of
`(name . value)` pairs, as the API takes them: `"filters"`, `"fields"`,
`"search"`, `"sort_by"`, `"sort_order"`, ... — all in upper case, as it
asks. Every matching record comes back (in as many requests as that
takes), unless `"limit"` is given.

```lisp
(fdic-get creds "failures" '(("filters" . "FAILDATE:[2023-01-01 TO *]")
                             ("fields" . "NAME,CITY,FAILDATE,QBFASSET,COST")))
(fdic-get creds "financials" '(("filters" . "CERT:3511 AND REPDTE:20241231")
                               ("fields" . "REPDTE,ASSET,DEP,LNCI,LNRENRES")))
```

#### `(fdic-loan-losses creds bank)`
A bank's loans by type, from its latest Call Report, and what it has lost on each: a table with a row for each type
(1-4 family residential mortgages, multifamily, construction, commercial real estate, farmland, commercial and industrial,
credit cards, auto, other consumer, agricultural, loans to financial companies that are not banks, leases, and everything
else) and one for all loans, with the columns `type`, `loans` (in millions), `share` (of all loans), `noncurrent` (the share
90 days or more past due or not accruing interest), `losses-last-year` (net charge-offs in the 12 months to the latest
report, over the loans a year before), `losses-average-5-years`, `losses-worst-year` (since 2001), and `worst-year` (the
date the worst 12 months ended). `bank` is a certificate number, a list of them, the name of a bank open now, or the name
or ticker of a **holding company** ("KeyCorp", "KEY"), whose banks are added up. The bank model's Credit Losses tab
("Three-statement models") is made from the same numbers.

```lisp
(display-table (fdic-loan-losses creds "JPMorgan Chase & Co."))
(display-table (fdic-loan-losses creds '(628 21761)))      ; the same, by certificate numbers
```

#### `(fdic-county-deposits creds bank [:year y])`
Where a bank's deposits are: the counties in which it has branches, from the FDIC's Summary of Deposits at June 30, as a
table of `county` (the county's 5-digit FIPS code), `name`, `state`, `branches` (how many), and `deposits` (dollars), most
deposits first. `bank` is a certificate number, a list of them, the name of a bank open now, or the name or **ticker** of a
holding company (`"KeyCorp"` or `"KEY"`), whose banks are added up. `:year` is the Summary of Deposits' year (the latest unless
given). A ticker is one that `small-bank-screen` finds a bank for, so it may be of a small bank that doesn't file with the SEC; the first one
in a session takes a few seconds. A short word in capitals that isn't a bank's ticker or whole name is an error.

A bank books each account at one of its branches, so the county of its head office, or of the branch that holds large
companies' accounts, can have far more than the people and businesses there deposit: JPMorgan Chase books over a third of
its deposits in New York County.

```lisp
(define chase (fdic-county-deposits creds "JPMorgan Chase & Co."))          ; or "JPM"
(display-table (table-head chase 10))
(plot-county-map chase :title "JPMorgan Chase's deposits")        ; a map of them: see "Maps"
```

#### `(fdic-fields creds dataset [search])`
What a dataset's fields mean: a table of `field`, `title`, and
`description` — only those whose name or title contains `search`, if it's
given. (Needs the `yaml` package, to read the FDIC's lists.)

```lisp
(display-table (fdic-fields creds "financials" "uninsured"))
```

`examples/fdic_example.lsp` finds a bank, shows Wells Fargo Bank's
reports, follows Silicon Valley Bank's uninsured deposits and securities
up to its failure, and lists the largest failures since 2023.

### Small banks whose stock trades

(In `lisp_bank_screen.py`.) About 3,800 of the 4,400 banks in the United States have less than $3 billion of assets. A few
hundred of them belong to a company whose stock trades -- many over the counter, few followed by any analyst, and traded a few
thousand dollars a day, too little for a fund of any size to bother with. A bank is valued by its tangible book value and what
it earns on it, and its books are public every quarter, so a bank that is cheap for how sound it is shows up once the numbers
are side by side. `small-bank-screen` puts them side by side.

**How it is worked out.** (1) The FDIC's latest Call Reports, for every bank; the banks of one holding company are added up.
(2) A ticker for each holding company: from the SEC's list of companies with tickers, by name (`"First Keystone Corp"` is
`"FIRST KEYSTONE CORP"`, `"Bancorp"` is the FDIC's `"BCORP"`), where the SEC's total assets are near the banks' (within half
again), and by state where two holding companies share a name; then, for the stocks of the database's bank industries
(`"Bank"`, `"Bank (Regional)"`, `"Thrift"` in `ticker_industry`), by size and state alone (within 3%), for a company whose name
isn't its holding company's at the FDIC -- a middle company held by a mutual holding company, or one that has changed its
name. Then the banks that don't file with the SEC: those Financial Modeling Prep (FMP) lists as trading over the counter, by the name and
the state it gives them (many banks share a name), and, with Schwab, the rest of those and of the banks of those industries, by the name
Schwab gives them (which Schwab cuts
off after 20 characters, so the last word may be only the start of one). FMP needs `fmp_api_key` in the credentials file; without it, a line
says so, and most of these banks are left out. `compare-companies` and `three-statement-model` find the
FDIC's bank for such a ticker the same way, and say so if no one bank has Schwab's name, rather than taking a name that only looks
like the ticker; give the certificate number then. (The first run in a month takes a minute more, to ask FMP where each bank is.) A bank owned
abroad (Mizuho's, the Royal Bank of Canada's) is never matched: its owner's stock isn't a small bank's. (3) Tangible book value:
the holding company's from the SEC's financial data for the same quarter (stockholders' equity less goodwill, other intangible
assets, and preferred stock; many companies give the SEC their goodwill by itself only once a year, so where it isn't there it is the banks', from
their Call Reports), or the banks' own (equity less intangible assets) for a company that doesn't file with the SEC.
A holding company that has borrowed has less than its banks; the column `book from` says which was used. For a company that
doesn't file with the SEC but whose reports to the Federal Reserve are in the database on Cloudflare, the book value is from
them (`book from` is `Fed holding company`: its equity, less preferred stock and the banks' intangible assets; see "Holding companies'
reports to the Federal Reserve"). (4) Earnings, for price/earnings and return on tangible equity: the holding company's over four quarters,
from the same reports to the Fed, whether or not it files with the SEC, since its stockholders get what is left after it pays the
interest on its debt and its own costs. In December 2026 the banks' own income was more than their holding company's by 8% for the middle
one, and by over a quarter for one in nine. `earnings from` says which was used, and the day those four quarters end: the smaller holding companies
report to the Fed only as of June and December. The banks' income is used where the Fed has no figures, or where they are of another
company than the one whose stock trades: a mutual holding company, or any whose book value is more than a quarter off the SEC's for the stock.
(5) The price and
shares: Schwab's quote, with the bid and ask and the average volume, if you are signed in (`schwab-login`); or else the last
price and market value in the database (the one on Cloudflare, unless `:database` gives another), with a note that Schwab didn't answer.
Without Schwab, the price of a bank that isn't in the database is FMP's.

**Losses that the book value doesn't show.** Bonds a bank says it will hold to maturity are in its books at what they cost. If interest rates
have risen since it bought them they would sell for less, and it is this loss that sank Silicon Valley Bank, once depositors took out their
money and the bonds had to be sold. The Call Report gives both amounts. `bond losses/tangible book %` is the loss, less the 21% tax it would
save, as a percent of the tangible book value; `price/book after bond losses` is the price to what is left. (Losses on the bonds
available for sale are taken out of equity already. Loans at old, low rates have lost value too, and nothing here shows that.)

**Wrong share counts.** Schwab and FMP sometimes have the wrong number of shares for a stock that hardly trades, and a bank with too few
looks very cheap. So look at `market cap check` before believing a bargain: it says what FMP's market value is where the two are more than a
quarter apart, `only FMP's` where Schwab has no price, `no share count` where Schwab hasn't one (there is no price to book then), and
`some shares not counted?` where the price is under twice the earnings. A bank with two classes of shares is the usual case. Bank of Utica has
50,000 shares that vote (`BKUT`) and 200,000 that don't (`BKUTK`): FMP counts only the first, and so does Schwab's number of shares, which makes
it look almost five times as cheap as it is. Schwab's market value is of both, so the screen uses that where it comes to at least 10% more shares
(in December 2026 it mattered for nine banks). And look at `last trade`: the price of some is months old.

**Has it been growing?** `tangible book growth 1yr %` is how much the tangible book value of a share has grown in a year, after the dividends were
paid: with those, it is what the owners of a bank have gained, whatever its price did. It falls when a bank loses money, pays too much for another
bank, or sells shares for less than their book value, and rises when interest rates fall and its bonds are worth more. `book growth from` says what
it is of. `per share, SEC` is what you want: the shares on the day of each balance sheet, with those of a year before counted as they would be after
any split. The rest are the growth of the whole company's book value, `all shares, Fed holding company` or `all shares, FDIC banks`, since nobody gives the number
of shares: there a bank that sold new shares seems to have grown, and one that bought its own back to have shrunk.

**What it pays for its money.** `deposit cost %` is the interest it paid on deposits over the last four quarters, as a percent of its deposits (the
average of now and a year before). A bank that pays little has customers who keep their money there out of habit or convenience, which is most
of what makes one bank worth more than another. In December 2026 the middle one of these banks paid 1.8%, a quarter of them under 1.4%, and a quarter over 2.2%.

**Can you buy any?** `days to buy` is how many trading days it would take to buy `:to-buy` dollars of the stock (100,000 unless you say) while being no more
than a fifth of the shares that trade, by the average volume of a year. Buying faster than that tends to push the price up, and selling is as slow. The middle one
takes 5 days; some take years.

**Warning signs** are those the regulators watch, as the bank model's Credit Losses tab has them: `CRE` (commercial real estate
-- construction, multifamily, nonfarm nonresidential not occupied by its owner, and loans for real estate not secured by it --
more than 300% of total risk-based capital; nearly half of the banks use the simpler community bank leverage ratio and don't report that, so for them it is
their tier 1 capital and their allowance for loan losses), `construction` (more than 100%), `reserves` (an allowance smaller than the
noncurrent loans), `nonperforming` (noncurrent loans and foreclosed real estate more than 3% of loans and foreclosed real
estate), `uninsured` (more than half of deposits), `brokered` (more than 10% of deposits), `loans/deposits` (more loans than
deposits), `thin capital` (tangible equity less than 7% of tangible assets), `bond losses` (losses on bonds held to maturity, after tax, of
more than 10% of tangible book value: our own rule of thumb), `losing money` (a loss over the last four quarters),
and `house prices` (house prices where it lends have fallen over the last year; see "House prices").
Income and net charge-offs are of **the last four quarters reported**: a Call Report's are for the year to date, so they are last
year's, plus this year's to date, less last year's to the same date. (A bank that has opened since then has its income put at a
year's rate.)

#### `(small-bank-screen creds [:most-assets 2e9 :least-assets 0 :states s :all #f :to-buy 1e5 :grace-days 1 :expert-market #t :quotes #t :database d :house-database h])`
The holding companies with banks of from `:least-assets` to `:most-assets` dollars in all whose stock trades, cheapest first by
price to tangible book: a table of `ticker`, `name`, `state`, `assets ($M)`, `market cap ($M)`, `price`,
`price/tangible book`, `price/book after bond losses`, `bond losses/tangible book %`, `price/earnings` (on the holding company's net income
over four quarters, or its banks'), `tangible book growth 1yr %`, `return on assets %` (the banks'), `return on tangible equity %`, `tangible equity/assets %`, `nonperforming %`, `reserves/noncurrent %`, `net charge-offs
%`, `CRE/capital %`, `construction/capital %`, `deposit cost %`, `uninsured deposits %`, `brokered deposits %`, `loans/deposits %`, `efficiency
%` (noninterest expense over revenue), `house prices 1yr %`, `house prices 2yr %`,
`house prices 3yr %`, `house price forecast %` and
`house prices weighted by` (where the banks lend; see "House prices"), `mortgages 30-89 days late %`, `mortgages 90+ days late %` and
`mortgages 90+ change 1yr` (points: the CFPB's percents of all mortgages late where the banks lend, weighted the same way, in its latest month,
about six months back; see "Mortgage delinquency"), `warnings` (how many signs) and `warning signs` (which), `book from`, `earnings from`, `book growth from`, `SEC` (1 if the
company files with the SEC, so that `compare-companies` and `three-statement-model` can read its statements; 0 for a bank that
doesn't, found by the name FMP or Schwab gives it -- look at those with `fdic-financials` and the certificate numbers),
`dollar volume a
day`, `days to buy` and `spread %` (the bid and ask, as a percent of their middle; all three from Schwab, the spread only while the market is open -- outside its hours Schwab's bid and ask are placeholders), `price from` (`"Schwab"`,
`"database"`, or `"FMP"`), `last trade`, `recent price` (1 if that was today or the trading day before, 0 if it is older, and empty if the price isn't
Schwab's), `market cap check`, `exchange`, `OTC tier` (`"OTCQX U.S."`, `"OTCQB"`, `"Pink Limited"`, `"Expert Market"` and so on; empty for a stock
listed on an exchange, and `"unknown"` if Schwab doesn't say), `report date`, and `certs` (the banks' FDIC certificate numbers, for `fdic-financials` and
`fdic-loan-losses`). `:states` is a state or a list of them; `:all #t` keeps the holding companies with no ticker too;
`:quotes #f` uses only the database's prices. `:house-database` is a house price database of your own.

**A stock that hasn't traded lately is left out**, since its price is no measure of what it is worth now. One is kept if it traded today or on the
trading day before, by the day of its last trade at Schwab. `:grace-days` is how many trading days before today are allowed: 1 unless you say,
`0` for today only, `5` for a trading week, and `#f` to keep every stock, however long ago it traded. A line says how many were left out. On a weekend or
a holiday of the market, the last trading day counts as today. Where the price isn't Schwab's (with `:quotes #f`, all of them) the day
of the last trade isn't known, so the stock is kept, and a line says how many of those there are.

`:expert-market #f` leaves out the stocks in the Expert Market. The public isn't shown quotes for them, and many brokers won't take an order to
buy one, so a bank there may look cheap only because its price is of a trade long ago (see `schwab-quote-details`). The tier is
from Schwab: the stocks whose tier is `"unknown"` are kept, and a line says how many there are. With `:quotes #f` that is every stock not known to be
listed on an exchange.

```lisp
(define banks (small-bank-screen creds :most-assets 1e9 :expert-market #f))
(define more-banks (small-bank-screen creds :most-assets 1e9 :grace-days 5))     ; those that hardly trade too, if they did in the last week
(display-table (table-select (table-filter banks (vector< (table-column banks "warnings") 2))
                             '("ticker" "name" "state" "price/tangible book" "return on tangible equity %"
                               "nonperforming %" "warning signs" "dollar volume a day" "last trade" "market cap check")))
(fdic-loan-losses creds 2312)          ; then look closer at one, by its certificate number
; compare the cheapest that file with the SEC (compare-companies leaves out any it can't read, and says why)
(define cheap (table-filter banks (vector-and (vector= (table-column banks "SEC") 1)
                                             (vector< (table-column banks "price/tangible book") 0.8))))
(compare-companies creds (table-column cheap "ticker") :basis "assets")
```

#### `(mutual-banks creds [:least-assets 0 :states s])`
The banks that have no stockholders -- owned, in effect, by their depositors -- and those held by a mutual holding company
(MHC), which may have sold a minority of the bank's stock: a table of `name`, `city`, `state`, `kind` (`"mutual"` or `"MHC"`),
`assets ($M)`, `deposits ($M)`, `tangible equity/assets %`, `return on assets %`, `nonperforming %`, `holding company`,
`ticker` (where one is found: it has sold stock already), and `cert`, largest first.

When a mutual converts to stock, it sells its shares first to its depositors, at a price set by an appraisal -- usually 60% to
75% of the tangible book value it will have once the money it raises is added -- and the right to buy goes to those who had
deposits before a date set well before the conversion is announced. A mutual with a lot of capital for its size converts into
a company with more capital than it can use, which is why such stocks have often risen after they were sold, and why the
banks are often bought a few years later. So this is a list of banks to have deposits at, if their conversions are to be
bought into. (The FDIC's flag for a mutual isn't always current: Needham Bank's holding company sold its stock in 2023, and
has a ticker here.)

```lisp
(display-table (mutual-banks creds :least-assets 5e8 :states '("MA" "NY" "NJ" "PA")))
```


### House prices

(In `lisp_house_prices.py`.) Zillow's [Home Value Index](https://www.zillow.com/research/data/) -- the typical home's value,
all homes, the middle third of the market, smoothed and seasonally adjusted -- for the United States, every state, about 900
metropolitan areas and about 3,100 counties, every month from 2000, and Zillow's forecast of the year ahead. It is in the
database `house-prices` on Cloudflare, reached with the same address and key in the credentials file as the database of market
history. The Worker loads it again on the 20th of each month (Zillow posts the month before around the middle). Zillow revises
its past values, so the whole history is as of the last load. Every month's forecast is kept.

A **place** is `"United States"`, a state (`"NJ"` or `"New Jersey"`), a county (`"Bergen County, NJ"` or its 5 digit FIPS
code), or a metropolitan area named as Zillow names it (`"New York, NY"`). A **month** is a date or text like `"2021-11"`.

```lisp
; the change in percent between two months, and a year, compounded
(house-price-appreciation creds "Bergen County, NJ" "2021-11" "2026-11")
(house-price-appreciation creds "Bergen County, NJ" "2021-11" "2026-11" :annual #t)
; Zillow's forecast for the next 12 months, percent (:months 1 or 3 for nearer)
(expected-house-price-appreciation creds "Bergen County, NJ")
; where a bank lends, and what house prices have done there
(display-table (bank-house-prices creds 12266))
```

#### `(house-price-appreciation creds place from to [:annual #f :database d])`
The change, in percent, of the typical home's value between two months; `:annual #t` gives the change a year, compounded.

#### `(expected-house-price-appreciation creds place [:months 12 :database d])`
Zillow's forecast, in percent, from the latest month it has to 1, 3 or 12 months later. Zillow forecasts only the United States
and metropolitan areas: a county's forecast is its metropolitan area's (a county outside any has none), and a state has none.

#### `(house-prices creds place [:database d])`
Every month's value: a table of `month` and `value` (dollars), for a chart or a model.

#### `(house-price-places creds "part of a name" [:database d])`
The places whose names have that in them: a table of `name`, `level`, `state` and `fips`.

#### `(bank-house-prices creds bank [:database d])`
The counties where a bank lends, and what house prices there have done. `bank` is a certificate number, a name, a list of
numbers, or the text in `small-bank-screen`'s column `certs`. A table of `county`, `state`, `number`, `amount ($M)`,
`share %`, `house prices 1yr %`, `house prices 2yr %`, `house prices 3yr %`, `forecast 1yr %` and `weighted by`, largest
first; the last row, `all`, weights the counties by dollars.

**Where a bank lends** comes from the Home Mortgage Disclosure Act data ([HMDA](https://ffiec.cfpb.gov/data-browser/), in
`lisp_hmda.py`): the mortgages the bank made in the last three years published and didn't sell, by the property's county,
weighted by their dollars (`weighted by` is `HMDA loans`, `number` and `amount` are of loans). These are home purchase,
refinance, home equity and multifamily loans -- not other commercial real estate, construction lending to builders, or
business loans. A bank with fewer than 25 such loans, or that doesn't file (the smallest, and those with no office in a
metropolitan area), is weighted by the deposits of its branches instead, from the FDIC's latest Summary of Deposits
(`weighted by` is `branches`). A bank is found in HMDA by its Federal Reserve number, in the newest list of filers the
FFIEC publishes (2023), so one that began filing since is weighted by branches.

**Where else these show:** `small-bank-screen` has them for every bank it lists; `compare-companies` has rows for them, with
a median, when the companies are banks; and a bank's `three-statement-model` lists them at the foot of its Valuation tab, with
its ten largest counties. They don't enter any value.

**What it does and doesn't say.** Falling house prices weaken the collateral behind a bank's loans, so they are a warning sign.
Rising fast is not the same as safe: Nevada's and Arizona's banks were in the fastest rising markets before 2008. A bank
whose loans are mostly commercial has few mortgages, so HMDA may say little about where its money is. Connecticut's figures are approximate (the FDIC uses its new
planning regions, and Zillow the old counties). Zillow has no house prices for Puerto Rico.

#### `(housing-database creds)`
The database itself, for `sqlite-open`: the tables `places`, `house_prices` and `house_price_forecasts`.

### Jobs and unemployment

(In `lisp_local_economy.py`.) The BLS's count of jobs, the [Quarterly Census of Employment and Wages](https://www.bls.gov/cew/)
(the jobs of employers in a place, from their unemployment insurance filings), every quarter from 2001; and the
[Local Area Unemployment Statistics](https://www.bls.gov/lau/) (the people of a place employed and unemployed), every month
from 2000, not seasonally adjusted. For the United States, every state and every county. They are in the database
`local-economy` on Cloudflare, reached like the house prices; the Worker reads the latest years again on the 20th of each month.
The jobs come out about five months after their quarter, unemployment about six weeks after its month.

<!-- not run by the tests: they need the database on Cloudflare -->
```lisp
(display-table (local-jobs creds "Bergen County, NJ"))
(display-table (local-unemployment creds "NJ"))
; where a bank lends, and what has happened to jobs and unemployment there
(display-table (bank-local-economy creds 12266))
```

#### `(local-jobs creds place [:database d])`
A table of `month` (each quarter's last), `jobs` (the average of its months), `weekly-wage` and `establishments`. A place is
`"US"`, a state, or a county (`"Bergen County, NJ"` or its FIPS code).

#### `(local-unemployment creds place [:database d])`
A table of `month`, `employed`, `unemployed` and `unemployment-rate`.

#### `(bank-local-economy creds bank [:database d :house-database h])`
The counties where a bank lends (chosen and weighted as `bank-house-prices` does), with the growth of jobs and of employment
over 1 and 3 years, the unemployment rate and its change over a year; then all of them together, and the United States. Growth
of employment and the unemployment rate are of the latest three months' average, against the same months before. Connecticut's
counties get the whole state's figures (the BLS changed from counties to planning regions partway through).

These also show on a bank's Valuation tab (`three-statement-model`) and as rows of `compare-companies`, under the house prices.

#### `(economy-database creds)`
The database itself, for `sqlite-open`: the tables `places`, `jobs` and `labor`.

### Mortgage delinquency

(In `lisp_mortgage_delinquency.py`.) The CFPB's [Mortgage Performance Trends](https://www.consumerfinance.gov/data-research/mortgage-performance-trends/):
the percent of mortgages 30 to 89 days late, and 90 or more days late, every month from January 2008, for the United States,
every state, about 310 metropolitan areas, the rural part of each state, and about 510 of the larger counties. They are drawn
from the National Mortgage Database, a 5% sample of all mortgages, so a small county's figure moves about from month to month.
The CFPB updates its files every three months or so, about six months after their last month; they are downloaded straight from
the CFPB (no key needed) and kept for a week.

A **place** is `"US"`, a state (`"NJ"` or `"New Jersey"`), a county (`"Bergen County, NJ"` or its 5 digit FIPS code), or a
metropolitan area as the Census Bureau names it (`"New York-Newark-Jersey City, NY-NJ"`) or its 5 digit CBSA code. **A county
the CFPB has no figures for** is given its metropolitan area's; one outside any metropolitan area the CFPB has, the rural part
of its state; or else its state's. A line (or the column `figures of`) says whose figures they are. Which counties are in which
metropolitan area is the Census Bureau's list of July 2023; a county outside every metropolitan and micropolitan area is found
by its FIPS code, not its name.

<!-- not run by the tests: they download the CFPB's files -->
```lisp
(display-table (mortgage-delinquency "Bergen County, NJ" :from "2024-01"))
(display-table (mortgage-delinquency-places "sussex"))
; where a bank lends, and how many mortgages there are late
(display-table (bank-mortgage-delinquency creds 12266))
```

#### `(mortgage-delinquency place [:from "2020-01"])`
A table of `month`, `30-89 days late %` and `90+ days late %`, from January 2008 or the month `:from` gives.

#### `(mortgage-delinquency-places "part of a name")`
The places whose names have that in them: a table of `place`, `level` (`US`, `state`, `metro`, `nonmetro`, `county`), `code`,
and `figures of` (whose figures a county without its own is given).

#### `(bank-mortgage-delinquency creds bank)`
The counties where a bank lends, chosen and weighted as `bank-house-prices` does (its HMDA mortgages, or else its branches'
deposits), with `30-89 days late %` and `90+ days late %` in the latest month, `90+ change 1yr` (points, against the same
month a year before), `figures of` and `weighted by`, largest first; the last row, `all`, weights the counties by dollars.

**What it does and doesn't say.** These are all mortgages where the bank lends, not the bank's own: the bank's own noncurrent
loans are in its Call Report (`fdic-ratios`). They say how the borrowers around it are doing, and so how its own may do -- the
90 days late figure for the whole country rose from 1.6% in January 2008 to 4.9% in January 2010 (it was 1.1% in March 2026).
They are only home mortgages, not commercial real estate or business loans. And they come six months late.

These also show on a bank's Valuation tab (`three-statement-model`: all its counties together, the United States, and its ten
largest counties, with whose figures each has) and as rows of `compare-companies` (all its counties together), under the jobs
and unemployment.

### Do they foretell how banks do?

(In `lisp_bank_backtest.py`.) For each year from 2001, what was known at its end about jobs, unemployment and house prices where
a bank's branches are (weighted by their deposits), against what happened to the bank in the next one and two years.

<!-- not run by the tests: it needs the database on Cloudflare and the FDIC -->
```lisp
(define results (bank-economy-backtest creds))
(display-table (table-where results "result" "charge-offs next year"))
(display-table (bank-economy-backtest creds :max-assets 1e9 :first-year 2013))
(define panel (bank-economy-panel creds))        ; a row for each bank and year, for your own regressions
```

#### `(bank-economy-backtest creds [:first-year 2001 :last-year y :min-assets 1e8 :max-assets #f :database d :house-database h])`
A row for each signal and result. Each year's banks are compared with each other, so the ups and downs of the whole country
drop out, and the years are averaged; a `t` beyond about 2 is unlikely to be chance (though with 64 rows a few will be).

| column | what |
|---|---|
| `rank correlation`, `t` | between the signal and the result, among the banks of a year |
| `effect`, `effect t` | the change in the result (in percentage points) for one standard deviation more of the signal, holding fixed the bank's own charge-offs, noncurrent loans, return on assets and size: what the signal adds to what the bank's books say |
| `top less bottom fifth` | the average result of the fifth of banks highest in the signal, less the lowest fifth's |
| `correlation, all years` | of all bank-years together, which includes the good years and bad of the whole country |

#### `(bank-economy-panel creds [the same options])`
The data itself: a row for each bank and year, with each signal, the bank's own figures then, and each result.

**What the backtest found** (run December 2026: 2001-2025, banks of $100 million or more, about 4,400 a year; the average
charge-off rate was 0.37% and return on assets 0.99%):

| one standard deviation more of | next year's charge-offs | next year's return on assets |
|---|---|---|
| house prices over 1 year | -0.048 points (t -3.5) | +0.055 points (t 2.3) |
| unemployment rate | +0.020 (t 3.2) | -0.056 (t -5.5) |
| job growth over 1 year | -0.016 (t -2.6) | +0.028 (t 2.8) |
| employment growth over 1 year | -0.012 (t -1.8) | +0.018 (t 1.7) |

* **House prices** went most closely with later losses: the fifth of banks where they had risen most lost 0.25 points less the
  next year than the fifth where they had risen least. Nearly all of that is 2001-2012 (-0.086 points per standard deviation);
  since 2013 it is -0.009, still distinguishable from nothing but small.
* **A high unemployment rate** went with lower returns, in both halves of the period (since 2013, -0.045 points, t -4.7).
* **Growth of jobs and of employed residents** added little once a bank's own figures were known, and over 3 years nothing.
* **The largest banks** (over $10 billion, about 120) showed no steady relation: their lending is not where their branches'
  deposits are booked.
* **Read with care.** The figures are those of the latest revision, not those first published. A bank that failed or merged
  has no later results (failures have a row of their own, where the signals added little). The weights are branches' deposits
  (HMDA's loans reach back only to 2018). Twenty-four years, with one great housing bust among them, are few.

### Which banks get bought?

(In `lisp_bank_takeover.py`.) A model of which banking companies are bought, learned from the FDIC's record of every bank merger
(its `history` dataset) and every bank's year-end Call Report since 2000; a backtest of it; and a screen of the small banks whose
stock trades, by their chance of being bought. A company bought is usually paid a premium over its share price, so a bank more
likely than others to be bought may be worth more than its price -- if the price doesn't already say so.

<!-- not run by the tests: they need the FDIC -->
```lisp
(display-table (bank-takeover-model creds))        ; what goes with being bought
(display-table (bank-takeover-backtest creds))     ; how well it would have picked them, year by year
(display-table (bank-takeover-screen creds))       ; today's small banks whose stock trades, most likely first
(display-table (bank-takeover-screen creds :states '("PA" "NJ") :most-assets 1e9))
```

The first run downloads 27 years of Call Reports, about two minutes; after that the FDIC's answers are kept for 12 hours and the
model's data for the session.

**A banking company** is a holding company's banks together (a bank without one is a company of its own), as in
`small-bank-screen`; its main bank is its largest. **It is bought** if its main bank is merged into a bank outside the company
(the FDIC's event 223, "merger without assistance", dated when it takes effect), or if its main bank's top holding company
changes to one that already owned another bank (a company bought and its bank kept as it was; dated June 30 of the year the
change first shows at a year end). Mergers inside a company, failures, and banks that just close are not takeovers.

**Timing.** December's Call Reports are out by about March, and a bank merger takes effect about six months after it is
announced. So the model, from the Call Report of December of year t, looks for takeovers that take effect from October 1 of
t+1 to September 30 of t+3: about two years of announcements after the data was out. A company bought between January and
September of t+1 was probably announced already, so it is left out of year t. A year's outcome is known three year ends later.

**The measures**, each of December of year t (the FDIC's ratios averaged over a company's banks, weighted by their assets; each
continuous one pulled in to its year's 1st and 99th percentiles): log assets and its square, equity/assets, return on assets,
the efficiency ratio, loans/deposits, noncurrent loans, asset growth over the year, uninsured deposits, log of the number of
offices, the main bank's age, whether it is a mutual, a Subchapter S company, has a holding company, or a holding company with
several banks; whether its main bank turned from a mutual into a stock bank less than three years before (the regulators
usually don't let one be bought for three years) or three or more years before (seen since 2000); and the percent of its state's
companies bought in the two years to December t (a wave of mergers in a state).

#### `(bank-takeover-model creds [:first-year 2000 :last-year y :least-assets 5e7 :most-assets 1e10])`
The model -- a logistic regression -- fit to every year whose outcome is known. A row for each measure: its `coefficient`, `z`
(allowing for one company's years being alike), and `odds x per sd`, how many times the odds of being bought are for one
standard deviation more of it (for a yes-or-no measure, for having it). The first row is the share bought and the number of
company-years. The sizes are of a company's banks' assets, in dollars.

#### `(bank-takeover-backtest creds [the same options])`
Walk forward: each year's companies ranked by the model fit only to the years whose outcomes were known by then (t-3 and
before). A row for each year: `companies`, `bought`, `share bought %`, the `top tenth` by the model and how many of them were
bought, their share, `lift` (that share over the share of all) and `AUC` (the chance a company bought was ranked above one not
bought; 0.5 is no better than chance). The last row is all the years together.

#### `(bank-takeover-screen creds [:least-assets 5e7 :most-assets 2e9 :states s :all #f :quotes #t :database d])`
The holding companies of small banks whose stock trades (tickers found as `small-bank-screen` finds them), most likely to be
bought first, by the model fit to every year whose outcome is known and applied to the latest Call Reports: `ticker`, `name`,
`state`, `assets ($M)`, `chance bought 2yr %`, `rank` (among all the companies of that size, ticker or not), `price`,
`price/tangible book`, `market cap ($M)`, `return on assets %`, `efficiency ratio %`, `equity/assets %`, `age (years)`,
`converted` (the year its main bank became a stock bank, if since 2000), `report date` and `certs`. `:all #t` keeps those with
no ticker too; `:states`, `:quotes` and `:database` are as in `small-bank-screen`.

#### `(bank-takeover-panel creds [the same options])`
The data itself: a row for each company and year, with its measures, `bought` (1, 0, or empty while not known or already being
bought) and `bought on`.

**What the backtest found** (run December 2026: companies of $50 million to $10 billion, 2002-2022, about 5,200 a year; 4.7%
bought in each two-year window, 83% of them by a merger and 17% by a change of holding company):

| tested on | companies | bought | top tenth bought | lift | AUC |
|---|---|---|---|---|---|
| 2007-2022, each year's model fit to the years before | 80,413 | 4.4% | 8.7% | 2.0 | 0.59 (0.55 to 0.67 in single years) |

* **What goes with being bought** (odds for one standard deviation more): a higher efficiency ratio, that is higher costs (1.21);
  slower growth (0.83 for faster); being younger (0.74 for older); less equity (0.93); fewer noncurrent loans (0.89); more
  offices (1.10); and a wave of takeovers in the state (1.13). Mutuals (0.28), Subchapter S companies (0.66) and holding
  companies with several banks (0.62) are bought less; thrifts that became stock banks three or more years before, more (1.43),
  and less in their first three years (0.60). The middle sizes are bought most.
* **The lift is steady**: the top tenth was bought about twice as often as all companies in every year from 2007, in the
  housing bust (when few were bought) and after.
* **Read with care.** It picks companies twice as likely as others to be bought, not ones likely to be: even in the top tenth
  about nine in ten were not bought within two years. The model doesn't know which deals are already announced (a company
  being bought still shows, at a price near the deal's), the managers' ages or plans, or what was paid. Whether a higher chance
  of being bought is worth buying depends on the price: the backtest is of takeovers, not of share prices.

### Where a company's stores are

(In `lisp_sec_locations.py`.) Many retailers, restaurant chains, hospital and storage companies list in their 10-K how many
places they have in each state. These read that list, and the revenue a company tags by state or region.

<!-- not run by the tests: it needs the SEC -->
```lisp
(display-table (company-locations creds "TSCO"))             ; stores by state, latest 10-K
(company-locations creds "TXRH" :years 5)                    ; the last five 10-Ks
(display-table (geographic-segments creds "LEN"))            ; revenue by state or region
```

#### `(company-locations creds company [:years 1])`
A row for each state of each 10-K: `filed`, `state`, `count`, `counts` (what is counted, a word found near the table),
`check` (`adds up` if the states come to the table's own total, `no total` if it has none, `does not add up` otherwise) and
`from` (`table` or `list`). The tables are laid out in many ways, so look at `check` and at the filing before relying on one
company's figures. Some companies only name the states, or have no such table; they have no rows.

#### `(geographic-segments creds company)`
The latest year's revenue the 10-K tags by state or region: `filed`, `axis` (`geography`, or `business` for business segments
that are places), `place`, `kind` and `revenue`. Few companies tag any.

### Do they foretell how chains of stores do?

(In `lisp_store_backtest.py`.) `bank-economy-backtest` for companies with stores: for each year from 2008, what was known at
its end about jobs, unemployment and house prices in the states where a company's stores are (weighted by the number of
stores, from its latest 10-K by then), against its next year's sales, profits and share price. Each company is compared with
the others of its industry in the same year.

The stores are in a database on Cloudflare, [`(stores-database creds)`](#stores-by-state-stores-database-creds), with the 10-Ks filed
from 2005 to December 2026.

<!-- not run by the tests: it needs the SEC, FMP and the databases on Cloudflare -->
```lisp
(display-table (store-backtest creds))
```

#### `(store-backtest creds [:stores s :database d :house-database h])`
A row for each signal and result, with the columns of `bank-economy-backtest` (above); here `effect` holds fixed the
company's sales growth, operating margin and share price change in the year just ended. `:stores` is a file to read the stores
from instead, such as `store-locations-update` makes.

#### `(store-locations-update creds "stores.db")`
Reads the 10-Ks filed since those in the database, for their tables of places by state, into a new file. The companies are those of
consumer-facing industries (retail, restaurants, hospitals, storage and other REITs, casinos, homebuilders, utilities and more),
including those since delisted. It asks the SEC for no more than 2 filings a second, so a year's take some minutes. If it is stopped,
give it the same file again, and it goes on from there. It returns the number of 10-Ks it read. The database on Cloudflare can't be changed from Lisp:
`python3 load-store-locations.py stores.db`, in `cloudflare/schwab-updater`, adds to it what is in the file, which isn't needed after that.

**What the backtest found** (run December 2026: 2008-2025, 214 companies with usable tables, about 80 a year with all the
figures): **nothing**. Of the 32 pairs of signal and result, none had an `effect` or rank correlation with a `t` beyond 2.
Looking only at the 110 companies with at least half their stores in three states, one did (about what chance gives).

* Most chains big enough to be studied are spread over many states, so the average of where their stores are differs little
  from the country's, and what differs is small beside what else happens to a company.
* About 80 companies a year for 14 years can show a rank correlation of roughly 0.07 or more; a smaller one could be missed.
* The share prices are without dividends, companies delisted before 2019 are missing, and the economic figures are the
  latest revisions.
* Of 517 companies' latest 10-Ks, only 19 tagged revenue for two or more regions of the country (mostly homebuilders and
  casino companies), too few to test.

### Holding companies' reports to the Federal Reserve

(In `lisp_fed_holding.py`.) The FDIC's figures are of banks alone; a holding company's own debt and costs are only in its
reports to the Federal Reserve (FR Y-9C, and FR Y-9SP for small ones). They are in a database on Cloudflare, reached with the
same address and key in the credentials file as the database of market history, so any computer with that file can use it.
(How to load new quarters: `cloudflare/schwab-updater/README.md`.)

For a bank that doesn't file with the SEC, `compare-companies` uses the holding company's equity and preferred stock at each
period's end that the reports have, and its net income of the last four quarters for the valuation; the income statement and
cash flows stay the banks'. Its Notes tab says which. `small-bank-screen` does the same for book value and earnings. A small
holding company reports only as of June and December, so its figures can be a quarter behind the banks'; a report more than
six months older than the banks' latest isn't used.

#### `(fed-database creds)`
The database, to look at any value in the reports. Its table `filings` has `rssd` (the Fed's number of the company), `date`,
`name`, and `items`, every value of the report as JSON by the Fed's code for it; amounts are in thousands.

<!-- not run by the tests -->
```lisp
(define fed (sqlite-open (fed-database creds)))
(display-table (sqlite-query fed "SELECT date, json_extract(items, '$.BHCK4340') AS net_income FROM filings
                                  WHERE name LIKE 'FIRST BANKERS TRUSTSHARES%' ORDER BY date"))
```

### Baby bonds

(In `lib/baby_bonds.lsp`.) "Baby bonds" are notes and debentures a company sells in $25 pieces and lists on
the New York Stock Exchange or Nasdaq, so that they trade like stocks, mostly among individuals: Ford's 6.20%
Notes due 2059 are one (`F/PRB` at Schwab). Buy them as stocks, with limit orders: many trade a few hundred
thousand dollars a day, with wide spreads. An issue is a few hundred million dollars, too small for most
institutions, so their prices are set by people who look mostly at the coupon, and can be out of line with what
the same company's other debt pays.

**The list** is Nasdaq's directory of every security listed on a United States exchange (`nasdaqtraded.txt`, no
key needed), where a baby bond's name says what it is -- "Ford Motor Company 6.20% Notes due June 1, 2059" -- so
its issuer, coupon, year due, rank, and kind are read from the name. Funds' "term preferred shares due 2028" are
stock, and are left out. **The prices** are Schwab's (`schwab-quote-details`; sign in with `schwab-login`),
with the dates of the interest payments, from which the payments still to come are laid out; Schwab's
description has the exact maturity. Most notes pay every quarter.

**The yields.** A baby bond trades *flat*: its price includes the interest earned since the last payment, and
falls by the payment on the ex-date. So the yields are of the price as it is, against the payments a buyer
today would get (the latest one declared only if its ex-date is still to come):

| Measure | What |
|---|---|
| `current yield %` | the coupon over the price |
| `yield to maturity %` | the yield, compounded as often as it pays, that makes the payments to maturity worth the price |
| `yield if called %` | nearly all may be called at $25 (or a little more, for their first years), most five years after they were sold, and a company calls a bond when it is worth more than its call price. When it can first be called, and at what price, is read from the prospectus it was sold with (`baby-bond-terms`, below): this is the yield if it is called then (or at its next payment, if it can be called now), for one priced above its call price. For one whose prospectus isn't found, or says no call, it is the yield if called at its next payment: the worst case |
| `yield to worst %` | the lower of the two, and `worst date` the date of that case |
| `spread to worst` | how much more than Treasuries it pays, in basis points: its z-spread (as `bond-z-spread` has it) over the Treasury's curve of today, of the payments to the worst date. Beyond 30 years the curve is flat |
| `OAS` | the option-adjusted spread, in basis points: what the bond pays over Treasuries after paying for the company's right to call it (below) |
| `option cost` | the spread to maturity less the OAS: what that right costs the holder, in basis points a year |

**What the call costs.** A company's right to call a bond is an option its holder has sold it: when rates fall the
company takes the bond back at $25, and when they rise the holder keeps it. Part of the bond's yield only pays for
that. Yield to worst doesn't show it: a bond below $25 has its whole yield to maturity there, as if the call were
worth nothing. The OAS does. The bond is valued on a tree of interest rates that starts on today's Treasury curve,
backward from maturity: on each payment date from the first call on, the company calls if leaving the bond
outstanding would cost it more than calling and refinancing. The spread over the tree's rates that gives the
bond's price is its OAS. It pays for the company's credit and for a bond that is hard to sell, so it is what to compare
between bonds with different calls, or with a company's bonds that can't be called.

For example, a 6.5% bond of 30 years, callable at $25 after five, on a flat 4.5% curve:

```lisp
(define curve (curve-forward-rates (make-table "years" (vector 1 30) "zero" (vector 0.045 0.045))))
(define flows (make-table "years" (/ (+ 1 (vector-range 120)) 4)                        ; every quarter for 30 years
                          "amount" (vector-append (make-vector 119 0.40625) (vector 25.40625))))
(define oas (callable-bond-oas curve flows 5 25 24))              ; at a price of $24
(define z-spread (callable-bond-oas curve flows 5 100000 24))     ; as if it could never be called
(format "{:.2%} {:.2%}" z-spread oas)                             ; => "2.26% 1.22%"
(format "{:.2f}" (callable-bond-value curve flows 5 25 0.02))     ; => "22.53"
(format "{:.2f}" (callable-bond-value curve flows 5 100000 0.02)) ; => "24.83"
```

What to know about it:

- **The volatility is an assumption**, and the option's cost depends on it. `:volatility` is how much the short rate moves
  in a year; 0.012 (1.2 points) makes the 10-year yield move about 1 point, near what options on the 10-year note
  future said in October 2026. For today's, use `note-option-rate-volatility` (in
  [lisp_paths_manual.md](lisp_paths_manual.md)), as below. Try 0.009 and 0.015 to see how much it matters.
- **Only rates move.** A company also calls when its own credit gets better, so for a weak company the option is worth
  more than this says, and the OAS is less.
- The company is taken to call as soon as it gains by it, with refinancing at a cost of 3%. Companies are often slower.
- The call price is the first one, on every date after: a price that steps down (102%, 101%, 100%) makes the option worth a
  little more.
- It is missing (NaN) for a bond whose first call isn't known, and for `reset` and `fixed-to-floating` ones: a coupon
  that follows rates makes the option worth much less, and isn't modeled.

**Rank.** `senior` notes are paid before `subordinated` ones if the company fails, and those before `junior
subordinated` ones, whose interest the company can usually put off for five or ten years; `senior secured` are a
utility's mortgage bonds. **Kind**: `reset` and `fixed-to-floating` issues pay their coupon only until a date, and
then a rate set from Treasury or SOFR rates; their yields here are as if the coupon stayed as it is.

What to look for: issues of the same rank and about the same maturity that pay different amounts -- across
companies of similar credit, or within one company's own issues -- and, for an issue above $25, the yield to
worst rather than the coupon.

#### `(baby-bond-list [:cache-hours 12])`
Every baby bond listed on a United States exchange, from Nasdaq's directory: a table of `ticker` (Schwab's form:
Nasdaq's `F$B` is `F/PRB`), `issuer`, `name`, `coupon` (a decimal), `due-year`, `rank`, `kind`, and `exchange`
(Nasdaq's letter: `N` the New York Stock Exchange, `Q` Nasdaq, `P` NYSE Arca).

```lisp
(define bonds (baby-bond-list))
(display-table (table-where bonds "rank" "junior subordinated"))
```

#### `(baby-bond-screen creds [:calls c :least-volume v :ranks r :fixed-only #f :volatility 0.012])`
Every baby bond Schwab prices, with its yields and spreads (above), the highest spread to worst first: a table of
`ticker`, `issuer`, `coupon %`, `maturity`, `rank`, `kind`, `price`, `current yield %`, `yield to maturity %`,
`yield if called %`, `yield to worst %`, `worst date`, `spread to worst` and `spread to maturity` (basis points), `option cost` and `OAS` (basis points),
`dollar volume a day` (over the last 30 days, from Schwab's daily prices), `bid`, `ask`, and `spread %` (while the
market is open), `ex-date` (of the latest payment declared), `name`, `first call` and `call price` (the date and
dollars of the call that `yield if called` is to), and `calls from` (`"prospectus"`, `"given"`, or `"none"`).
`:calls` is `'prospectus` (the default), to read each bond's first call from its prospectus
(`baby-bond-prospectus-calls`: a minute or two the first time, and quick for a week after), or an association
list of ticker and first call date -- or ticker, date, and call price in percent of $25 -- for those you know; `:least-volume` leaves out those that trade fewer dollars a day;
`:ranks` keeps those of the ranks listed; `:fixed-only #t` leaves out the reset and fixed-to-floating ones; `:volatility` is the OAS's. It
takes about a minute: Schwab's daily prices are asked for one bond at a time.

```lisp
(define screen (baby-bond-screen creds :least-volume 250000 :fixed-only #t))
(display-table (table-select screen '("ticker" "issuer" "maturity" "rank" "price" "yield to worst %"
                                      "spread to worst" "dollar volume a day")))
(define with-oas (table-filter screen (> (table-column screen "OAS") 0)))      ; (this leaves out those with none, too)
(display-table (table-sort with-oas "OAS" #t))                      ; the highest OAS first
(define chain (tastytrade-option-chain tastytrade-creds "ZN" 12 12))     ; options on the 10-year note future
(baby-bond-screen creds :volatility (note-option-rate-volatility chain))   ; with the volatility they imply today
(baby-bond-screen creds :calls '(("OXLCI" . 2027-06-30)))          ; a first call date you know
(baby-bond-screen creds :calls '(("ATLCZ" 2026-12-10 102)))         ; callable now, at $25.50
```

On December 10, 2026, run five minutes after the market opened, the screen priced 151 of the 153 listed baby bonds,
read the first call from the prospectus of 129, and had a bid and ask for nearly all, with spreads mostly from 0.1%
to 3% of the price; the BRC Group (B. Riley) notes yielded over 40% to maturity, and the mortgage REITs' (Redwood
Trust, Angel Oak, Chimera, MFA, TPG) 10% to 16%.

#### `(baby-bond-terms creds name [ticker])`
(In `lisp_baby_bond_terms.py`.) What a baby bond's prospectus says, read from its words. `name` is the bond's name
in Nasdaq's directory, as `baby-bond-list` has it ("Ford Motor Company 6.20% Notes due June 1, 2059"), and `ticker`
its ticker (Schwab's form, `F/PRB`), which helps find the company. A hash table of `"title"`, `"prospectus"` (its
address), `"maturity"`, `"interest paid"` (times a year), `"payment days"` (`(month day)` pairs), `"calls"` (a list of
`(date price%)`, the date `"from the start"` for a call from the start), `"first call"` (`(date price%)`: the first
date it may be called at a stated price, after any make-whole call -- today, if it may be called now -- or `'()`),
`"make-whole until"`, `"event calls"`, `"interest deferrable"` (1 or 0), and `"lines"`: each `(what line)`, the
line of the prospectus each term was read from, **to check them by**: words can be read wrongly.

The prospectus is found with EDGAR's full-text search for the bond's title ("5.875% Subordinated Debentures due
2059") in the issuer's prospectus filings (424B1 to 424B5) -- the earliest; the issuer's SEC number is from the SEC's
list of tickers, which has many baby bonds' own tickers (Ford's `F/PRB` is `F-PB` there), or else its name. Then it
is read sentence by sentence, and line by line for the rows of a table of prices:

| What | The words it is read from |
|---|---|
| a call when the company likes | "on or after *date*" (or "beginning with the interest payment date of *date*", or "on *date* ... and on any interest payment date thereafter"), at the price the sentence gives -- a percent of the principal, dollars per $25, or "principal amount" or "par" -- or the next sentence's, or par if neither gives one (the line says `[par assumed]`); "at any time", from the start; or a table whose rows begin "On or after *date*" with a price |
| a make-whole call, until a date | "prior to *date*" with "make-whole", "present value", "Treasury Rate", or "basis points": a price that pays the holder the interest he loses, so it does no harm, and isn't counted as a call |
| a call only on some event | a tax event or change in tax law, a rating agency event, a regulatory capital event, an investment company event, a change of control, a delisting |
| the maturity | the date after "mature on" or "maturity date", of the year the title says |
| when interest is paid | the sentence that says "quarterly" (or monthly, semi-annually) and names the days |
| whether interest may be deferred | "defer interest payments", "deferral period" |

A sentence that lists several calls -- "(i) on the Reset Date ..., (ii) on or after December 1, 2032, or (iii)
upon the occurrence of a Regulatory Capital Treatment Event" -- is read part by part, and a date the prospectus
names ("March 1, 2028 (the "Reset Date")") is read as that date. Sentences about the company's other securities
-- preferred stock, its notes of other years ("the 2028 Notes"), debt securities in general -- are passed over. Of
the 153 baby bonds listed on December 10, 2026, the prospectus of 146 was found, and calls read from 142; the
others' titles aren't in their prospectuses word for word ("6%" for "6.000%", "due June 2070").

<!-- not run by the tests: it reads a prospectus at the SEC -->
```lisp
(define terms (baby-bond-terms creds "Atlanticus Holdings Corporation - 9.25% Senior Notes due 2029" "ATLCZ"))
(hash-table-ref terms "calls")          ; => ((2026-01-31 102.0) (2027-01-31 101.0) (2028-01-31 100.0))
(hash-table-ref terms "make-whole until")    ; => 2026-01-31
(for-each (lambda (line) (display line) (newline)) (hash-table-ref terms "lines"))
```

The parts are functions too: `baby-bond-payments` (the payments a buyer gets, to maturity or a call),
`baby-bond-yield`, `baby-bond-z-spread`, `baby-bond-measures` (all the yields of one at a price), `baby-bond-oas`,
`baby-bond-maturity`, `baby-bond-dollar-volume`, and `baby-bond-rank`, `baby-bond-kind`, `baby-bond-issuer`,
`baby-bond-coupon`, and `baby-bond-due`, which read a name.

### Census data

(In `lisp_census.py`.) The Census Bureau's API
(https://www.census.gov/data/developers.html) has some 1,800 datasets. The
richest is the American Community Survey (ACS): population, age, race,
income, poverty, education, jobs, commuting, housing, rents, home values,
and much more, for every state, county, city, census tract, and zip code.
There are also the 2020 census, population estimates, County Business
Patterns, and monthly economic indicators. These functions put them in
tables.

Each function takes the credentials file's path first. Its
`"us_census_api_key"` entry, if it has one, goes with each request, and the
key never appears in an error message. Data is kept for 12 hours. The lists
of variables, places, and datasets are kept for 30 days.

**Places.** A place is given the way the Census writes it:

- `"state:*"` is every state.
- `"county:*"` with `:within "state:36"` is every county in New York.
- `"county:061"` with `:within "state:36"` is one county.
- `"tract:*"` with `:within "state:36 county:061"` is every census tract in Manhattan.
- Others include `"us:1"`, `"place:*"` (cities and towns), `"metropolitan statistical area/micropolitan statistical area:*"`, and `"zip code tabulation area:10027"`.

`census-geographies` lists the levels a dataset has. The codes are FIPS
codes, and they come back as text, in a column per level: `"36"`,
`"061"`, `"001"`. The leading zeros matter. A state's code followed by a
county's (`"36061"`) is what `bls-local-area` takes.

**Values.** The Census sends every value as text. Numbers become numbers.
The Census's special negative codes for "no estimate" (such as
-666666666) become NaN. Codes with leading zeros stay text.

**Years.** A dataset is named without its year, such as `"acs/acs5"`, and
`:year` picks the year. Without `:year`, the latest year of the last few
that has data is used. The latest 5-year ACS is 2024, the five years
2020–2024. A full path such as `"2019/acs/acs5"` works too. Time series
(`"timeseries/..."`) have no year; a `"time"` predicate picks their dates.

Some datasets worth knowing:

| Dataset | What it is |
|---|---|
| `acs/acs5` | ACS 5-year estimates: about 28,000 variables, for every place down to census tracts and block groups |
| `acs/acs1` | ACS 1-year estimates: more current, for places of 65,000 people or more |
| `acs/acs5/profile` | ACS data profiles: ready-made percents (`DP02` social, `DP03` economic, `DP04` housing, `DP05` demographic) |
| `acs/acs5/subject` | ACS subject tables (`S...`) |
| `dec/dhc` | The 2020 census: demographic and housing characteristics (`:year 2020`) |
| `pep/charv` | Population estimates by age, sex, race, and Hispanic origin |
| `cbp` | County Business Patterns: establishments, employment, and payroll by industry (NAICS) |
| `timeseries/poverty/saipe` | Income and poverty estimates for states and counties, each year |
| `timeseries/eits/resconst` | New residential construction: permits, starts, completions |
| `timeseries/eits/marts` | Advance monthly retail sales |
| `timeseries/eits/m3` | Manufacturers' shipments, inventories, and orders |
| `timeseries/eits/hv` | Housing vacancies and homeownership |
| `timeseries/intltrade/exports/hs`, `.../imports/hs` | Monthly trade, by product |

#### `(census-get creds dataset variables geography [:within w :year y :predicates p])`
The variables of a dataset, for each place that `geography` names, as a
table. There is a column per variable, and then a column per level of
place.

- `variables` is a name or a list of names, such as `"NAME"`,
  `"B19013_001E"`, or `"group(B19013)"` for a whole table.
- `:within` narrows the places. It is a string such as `"state:36"`, or a
  list of such strings.
- `:predicates` is a list of `(name . value)` pairs for anything else the
  dataset takes, such as a time series' `"time"`, or `"NAICS2017"` for
  County Business Patterns. A predicate's column comes back as text, as it
  was given (an industry's code `"52"`, like `"00"`), except `time`'s.

```lisp
(census-get creds "acs/acs5" '("NAME" "B19013_001E") "county:*" :within "state:36")
(census-get creds "acs/acs1" '("NAME" "B19013_001E") "state:*" :year 2019)
(census-get creds "timeseries/eits/resconst" '("cell_value" "time_slot_id") "us:*"
            :predicates '(("time" . "from 2025") ("category_code" . "APERMITS")
                          ("data_type_code" . "TOTAL") ("seasonally_adj" . "yes")))
```

#### `(census-profile creds geography [:within w :year y])`
A standard profile of each place, from the 5-year ACS. It is a table of
`name`, the place's codes, and these columns. The rates and shares are
percents of the group given, rounded to two decimals.

| Column | What it is |
|---|---|
| `population`, `median-age`, `households` | |
| `median-household-income`, `per-capita-income` | dollars |
| `poverty-rate` | of those whose poverty status is known |
| `labor-force-participation` | of those 16 and over |
| `unemployment-rate` | of the civilian labor force |
| `bachelors-degree-or-higher` | of those 25 and over |
| `median-home-value`, `median-gross-rent` | dollars |
| `homeownership-rate` | of occupied homes |
| `vacancy-rate` | of all homes |
| `white-non-hispanic`, `black`, `asian`, `hispanic` | of the population |

```lisp
(census-profile creds "state:*")
(census-profile creds "county:*" :within "state:*")       ; every county in the country
```

#### `(census-variables creds dataset [search] [:year y])`
A dataset's variables, as a table of `name`, `label`, `concept` (the table
the variable belongs to), `group`, and `type`. With `search`, only the
variables whose name, label, or concept contains it. The 5-year ACS's
list is 10 MB, so it takes a few seconds the first time; after that it is
kept.

```lisp
(census-variables creds "acs/acs5" "median gross rent as a percentage")
```

#### `(census-geographies creds dataset [:year y])`
The kinds of place a dataset has data for, as a table:

- `level` is the level, such as `"county"`.
- `within` lists the levels that a request for it must give with `:within`.
- `within-may-be-*` lists which of those may be `*`.

For example, `county` is within `state`, which may be `*`. A tract needs one
state, but its county may be `*`.

```lisp
(census-geographies creds "acs/acs5")
```

#### `(census-datasets creds [search])`
Every dataset, as a table of `title`, `dataset` (the name to give
`census-get`), `year` (empty for a time series), and `description`. With
`search`, only those whose title or name contains it.

```lisp
(census-datasets creds "business patterns")
```

### Maps

(In `lisp_maps.py`.) `census-shapes` gets places' outlines, and
`plot-map` draws maps of them:

- each place colored by a value (a *choropleth* map);
- a symbol on each place, sized by a value (a *proportional symbol* map);
- or both.

`plot-county-map` draws one or more lists of amounts by county, such as several banks' deposits.
For places outside the United States, `world-shapes` gets countries, provinces, and districts, and `world-lines` roads,
railroads, and rivers (in `lisp_world_maps.py`; see "The rest of the world" below).

A map goes where every chart goes: inline in a notebook, or a one-line
summary at the console. `save-chart` saves it.

**The outlines** come from the Census Bureau's cartographic boundary
files (https://www.census.gov/geographies/mapping-files.html). These are
its boundaries simplified for maps and clipped to the shoreline. Each is a
zipped *shapefile*: a `.shp` file of outlines and a `.dbf` file of each
place's codes and name. `lisp_maps.py` reads them itself, so no other
package is needed. No key is needed.

**Where the files are kept.** A boundary file is downloaded once and kept
for good, since a year's boundaries never change.

- They're in `~/.cache/morris_lisp/maps`, or the directory the
  `LISP_MAPS_DIRECTORY` environment variable names.
- Each has the Census's own name for it, such as
  `cb_2025_us_county_20m.zip`. Most are small, but the ZIP code areas'
  file is 67 MB.
- To free the space, or to have a file downloaded again, delete it, or
  the whole directory.
- `http-clear-cache` leaves them alone.

**The projection.** A map is drawn with the Albers equal-area
projection: a place's size on the map is in proportion to its size on the
ground, so big places don't look bigger than they are.

A map of the whole country is drawn the usual way:

- The contiguous states use the standard projection for them (standard
  parallels 29.5° and 45.5° north, centered on 96° west).
- Alaska, Hawaii, and Puerto Rico each get their own projection, and are
  moved into the empty corners below. Alaska is drawn at 35% of the scale,
  as on most maps of the country, so areas compare truly only within each
  part.
- Guam, American Samoa, and the Northern Mariana Islands aren't drawn.

A map of anything smaller, such as one state or one county's tracts, has
a projection fitted to it.

**Major cities.** Both `plot-map` and `plot-county-map` name cities with
`:cities #t` (25 names at most) or `:cities n` (at most *n*).

- The biggest cities on the map are named first. Only cities in the places
  drawn are named: a map of New York and New Jersey doesn't name
  Philadelphia.
- A city whose name would cover another's is passed over, so ask for more
  names on a bigger map (`:width`), or fewer to keep it clear.
- On a map of the whole country, Alaska, Hawaii, and Puerto Rico each have
  their biggest city named.
- The cities come from [Natural Earth](https://www.naturalearthdata.com)'s
  "populated places" file (public domain), which is downloaded once and kept
  with the boundary files. Its populations are mostly of metropolitan areas,
  and a few are odd (Irvine, California, has 3 million), which changes the
  order in which cities are tried.

### The rest of the world

`world-shapes` gives a table that `plot-map` draws, like one from `census-shapes`:

```lisp
(plot-map (world-shapes "admin0") :fill "population" :log #t)              ; every country
(plot-map (world-shapes "admin0" :in "Africa") :fill "gdp" :log #t :cities #t)
(plot-map (world-shapes "admin1" :in "France") :cities #t :lines (list "roads" "rivers"))
(plot-map (world-shapes "admin2" :in "Kenya") :names #t :parent-names #t :width 12 :lines "roads")
```

**The level above, outlined darker.** A map of `"admin1"` also outlines the countries, and a map of `"admin2"` the
states or provinces, in a heavier line. `:borders #f` leaves them out, and `:borders` with a table draws that table's
outlines instead. For provinces the countries' outlines are from the same source as the provinces. For districts, the
provinces' outlines are geoBoundaries' (another download for each country), or the country's own where geoBoundaries has
no provinces for it.

**Names.** `:names #t` writes each place's name on it, and `:parent-names #t` the darker-outlined places' names in bigger
letters. Names don't cover one another: the outlined places' are written first, then the cities' (`:cities`), then the
places' own, the largest first, and one with no room is left out. To see more of them, make the map bigger with `:width`.
`:names` works on a map of the Census's places too.

**Where it comes from.** Each file is downloaded when it is first asked for, and kept for good with the Census's
boundary files. No key is needed.

| What | From | Size of the download |
|---|---|---|
| Countries (`"admin0"`) | [Natural Earth](https://www.naturalearthdata.com), public domain | 1 MB (50m) or 5 MB (10m) |
| States and provinces (`"admin1"`) | Natural Earth | 15 MB, every country |
| Districts and counties (`"admin2"`) | [geoBoundaries](https://www.geoboundaries.org), an open license for each country | a few MB a country; some are 40 MB |
| Roads, railroads, rivers | Natural Earth | 9, 15, and 2 MB |

geoBoundaries' licenses ask that it, and the source of each country's file, be credited; the `license` and `provider`
columns say what they are. Natural Earth draws borders as they are controlled on the ground, and governments don't all
agree with them.

**What a map shows.** A country's map is of its main body: France's doesn't reach to French Guiana, and it takes a map
of French Guiana's own places to see it. A map of several countries of one continent stays within the continent, so
Europe's map shows the western part of Russia. Continents and countries are drawn with the Lambert azimuthal
equal-area projection, and the world with the Equal Earth projection, so areas compare truly. For the United States,
`census-shapes` is better: it has Alaska and Hawaii in insets.

**Data about countries.** `GEOID` is a country's three-letter ISO code (`"KEN"`), so `plot-map`'s `:data` and `:key`
match the data of the World Bank and others that use those codes. Provinces have ISO 3166-2 codes (`"FR-01"`) where
there are ones; districts have geoBoundaries' own codes, so match them by `NAME` with `:symbol-data` and `table-join`.

#### `(world-shapes level [:in where :resolution r :source s])`
A table with a row for each place: `GEOID`, `NAME`, `country`, `continent`, and the outline (`shape`). Countries also
have `population` and `gdp` (millions of dollars); provinces their `type`; districts their `license` and `provider`.

| Option | What it does |
|---|---|
| `level` | `"admin0"` (countries), `"admin1"` (states, provinces), or `"admin2"` (districts, counties) |
| `:in` | A continent (`"Africa"`, `"Asia"`, `"Europe"`, `"North America"`, `"Oceania"`, `"South America"`, `"Antarctica"`), a country's name or three-letter code, or a list of them. The default is the whole world. `"admin2"` needs countries. |
| `:resolution` | For countries: `"10m"`, `"50m"`, or `"110m"` (the simplest). The default is 10m for countries asked for by name, 50m otherwise. |
| `:source` | `"geoboundaries"` takes `"admin1"` from geoBoundaries, whose provinces fit its districts exactly |

#### `(world-lines kind)`
The major `"roads"`, `"railroads"`, or `"rivers"` of the world, as a table: `name`, `type`, `rank` (the smaller, the
more important), and `shape`. Any map, of the United States too, draws lines with `:lines` — a kind, a list of kinds,
or a table from `world-lines`, so that you can keep only some:

```lisp
(define roads (world-lines "roads"))
(define main-roads (table-filter roads (<= (table-column roads "rank") 4)))
(plot-map (world-shapes "admin0" :in "Europe") :lines main-roads)
```

Lines are drawn only on the places of the map. Roads are major highways only, and Natural Earth's are a few years old:
good for showing where places are, not for finding the way.

#### `(census-shapes level [:state s :year y :resolution r])`
The places of one kind, as a table: a row for each place, with its codes
and names as the Census gives them, and its outline in the `shape`
column. `level` is one of these:

| Level | The places | Comes as |
|---|---|---|
| `"state"` | the 50 states, DC, and Puerto Rico | one file for the country |
| `"county"` | counties and the places counted as counties (3,222, with Puerto Rico's municipios) | one file for the country |
| `"tract"` | census tracts: neighborhoods of about 4,000 people | a file for each state: give `:state` |
| `"place"` | cities, towns, and villages | a file for each state: give `:state` |
| `"zcta"` (or `"zip"`) | ZIP code areas (ZCTAs), as drawn for the 2020 census | one file for the country (67 MB) |
| `"congressional-district"` (or `"cd"`) | the districts of the current Congress | one file for the country |
| `"metro-area"` (or `"cbsa"`) | metropolitan and micropolitan areas | one file for the country |
| `"nation"` | the country's outline | one file |

The columns that matter most:

- `GEOID`: the place's code. A state is 2 digits (`"36"`), a county 5
  (the state's and its own: `"36061"`), a tract 11 (its county's, then 6
  more), and a ZCTA its ZIP code.
- `NAME`.
- `STATEFP` and `STUSPS`: the state's code and its abbreviation.
- `ALAND` and `AWATER`: land and water area, in square meters.

The 2020 ZCTA file's columns end in `20`; that's dropped, so it has
`GEOID` and `NAME` too.

- `:state` picks one state's places, by abbreviation (`"NY"`) or code
  (`36`). Tracts and places need it.
- `:resolution` is `"20m"` (the simplest outlines, fine for the whole
  country), `"5m"`, or `"500k"` (the most detail). The default is 20m for
  the whole country and 500k for one state. Tracts, places, and ZCTAs
  come only at 500k.
- `:year` picks the boundaries' year. ZCTAs are always 2020's. Without
  `:year`, it's the newest year already downloaded, so a map needs no
  network once its file is kept. The first time, it's the newest year the
  Census has. To use a later year's boundaries once there are any, give
  `:year`.

```lisp
(define states (census-shapes "state"))
(define ny-counties (census-shapes "county" :state "NY"))
(define tracts (census-shapes "tract" :state "NY"))   ; New York's census tracts
(define zips (census-shapes "zcta"))                   ; every ZIP code area
```

#### `(plot-county-map lists [options])`
A map of amounts by county, such as banks' deposits, with a symbol in each county. A symbol's **area** is in proportion
to its amount, on one scale for every list, so any two symbols on the map compare truly, whatever their shapes.

`lists` is a table, or a list of `(name table [list options])`, one for each bank (or whatever) to be told apart. Each
list has its own color and shape. A table needs a column of county FIPS codes (`county`, `fips`, or `GEOID`) and a
column of amounts (`deposits`), which is what `fdic-county-deposits` gives. A county with more than one row has them added
up, and an amount of 0 or less has no symbol.

| List option | What it does |
|---|---|
| `:color`, `:symbol` | The list's color and shape (`"circle"`, `"square"`, `"triangle"`, `"diamond"`, `"star"`, ...). By default each list gets the next of each. |
| `:key`, `:value` | The table's columns of county codes and of amounts, if they aren't the ones above |

| Option | What it does |
|---|---|
| `:area` | `"us"` (the default): the whole country, with Alaska, Hawaii, and Puerto Rico. `"lower-48"`: the 48 contiguous states and DC. `"states"`: just the states that have amounts, each shown whole. |
| `:title` | The title |
| `:symbol-size` | The largest symbol's width, in points (default 40). A larger one makes small amounts easier to see. |
| `:amount-label` | What the amounts are, for the legend (default `"deposits"`) |
| `:format` | How the legend writes amounts, as for `plot-map`. By default they are dollars: `$2.5 billion`. |
| `:county-lines` | `#f` to leave out the counties' outlines, and show only the states' |
| `:cities` | `#t` or how many: name the major cities (see above) |
| `:names` | `#t` or how many: name the counties that have amounts, the largest first (without lists, the biggest counties) |
| `:states` | Which states to draw, such as `'("NY" "NJ")`, in place of `:area` |
| `:color-by`, `:size-by`, `:creds`, `:year` | Color counties, or size symbols, by a Census statistic (see "Population and economic statistics on maps" below) |
| `:data`, `:fill`, `:key` | Color counties by your own table: `:fill` is its column of values, and `:key` its column of county codes (`GEOID` or `fips` without it). `:colors`, `:log`, `:fill-min`, `:fill-max`, `:fill-label` are as for `plot-map`. |
| `:lines`, `:line-color`, `:line-width` | Roads, railroads, or rivers, as for `plot-map` |
| `:width`, `:height`, `:legend` | As for `plot-map` (the default width is 11 inches) |

Amounts in counties that aren't on the map (Alaska's on a map of the lower 48, or Guam's on any) are totaled in a note
under the map, so nothing is left out without saying so. Connecticut replaced its counties with planning regions in 2022;
amounts that still use the old counties are put where those counties were.

```lisp
(define mt (fdic-county-deposits creds "M&T Bank Corporation"))
(define key (fdic-county-deposits creds "KeyCorp"))
(plot-county-map (list (list "M&T" mt) (list "KeyCorp" key :color "red"))
                 :area "states" :title "Deposits by county")
(plot-county-map (list (list "M&T" mt) (list "KeyCorp" key)) :area "lower-48" :cities #t)
```

#### `(plot-map shapes [options])`
A map of the places in `shapes`, a table from `census-shapes` (or a
part of one, such as `(table-filter ...)` or `(table-head ...)`). With
no options, each place is drawn in light gray, outlined.

**Values from a table.** To color places or size symbols by values, give
a table of them with `:data`, and say which of its columns holds the
places' codes with `:key`:

- `:key` is a column's name, or a list of columns whose values are put
  together. `(list "state" "county")` makes `"36"` and `"061"` into
  `"36061"`, which is how `census-get` gives a county's codes.
- The default key is the data's `GEOID` column, or else its `fips`, `zip`,
  or `zcta` column.

Codes match the shapes' `GEOID`s, written as they are:

- A number is padded with zeros: a state's `6` is `"06"`, a ZIP code's
  `1001` is `"01001"`.
- A state's 5-character BEA code (`"36000"`) is its 2-digit code.
- A place with no row in the data has no value. Two rows for one place
  are an error: add them up first, with `table-group-by`.

Without `:data`, `:fill` and `:symbols` name columns of `shapes` itself,
such as a column `table-join` added, or `ALAND`.

| Option | What it does |
|---|---|
| `:fill` | The data column that colors the places. A place with no value is gray, and the legend says so. |
| `:fill-label` | The color bar's label. The default is the column's name. |
| `:colors` | A matplotlib color map: `"viridis"` (the default), `"YlGnBu"`, `"Blues"`, `"YlOrRd"`, `"RdBu"`, ... |
| `:log` | `#t` for a log scale of colors, for values that run from small to very large, such as population. The values must be above 0. |
| `:fill-min`, `:fill-max` | The values at the two ends of the colors. The defaults are the smallest and largest values. Values beyond them get the end colors. |
| `:symbols` | The data column that sizes a symbol on each place. The symbol goes at the center of its largest piece. A symbol's *area* is in proportion to its value, so one twice as big stands for twice as much. A place with no value, or a value of 0 or less, has no symbol. |
| `:symbol-label` | The symbols' legend title. The default is the column's name. |
| `:symbols-on` | Other places to put the symbols on (another table from `census-shapes`), such as ZIP code areas on a map of states. Their codes then match the data. |
| `:symbol-data`, `:symbol-key` | A different table, and key, for the symbols, when the colors and the symbols come from different tables. The defaults are `:data` and `:key`. |
| `:symbol-size` | The largest symbol's width, in points (default 24) |
| `:symbol-color` | The symbols' color (default red). They're partly see-through. |
| `:symbol` | The symbols' shape: `"circle"` (the default), `"square"`, `"triangle"`, `"diamond"`, `"star"`, ... (as for `plot-chart`) |
| `:format` | How the legends write values: a template, such as `"${:,.0f}"` or `"{:.1%}"`, as for `plot-chart`'s `:y-format` |
| `:color-by`, `:size-by`, `:creds`, `:year` | Color places, or size symbols, by a named Census or World Bank statistic (see "Population and economic statistics on maps" above) |
| `:borders` | Another table from `census-shapes` whose outlines are drawn on top, such as the states' over a map of counties. `world-shapes`' `"admin1"` and `"admin2"` outline the level above by themselves; `#f` leaves that out. |
| `:names` | `#t` to write each place's name on it (its `NAME`), a number to name only that many of the largest, or the name of another column of `shapes` to write. A name that would cover another is left out, so a bigger map shows more. |
| `:parent-names` | `#t` to name the darker-outlined countries or provinces (`world-shapes` `"admin1"` and `"admin2"` only), in bigger letters |
| `:edge-color`, `:edge-width` | The places' outlines (default white and thin when colored, gray otherwise) |
| `:title`, `:legend` | The title, and `#f` for no legends |
| `:cities` | `#t` or how many: name the major cities (see above) |
| `:lines` | Draw `"roads"`, `"railroads"`, `"rivers"`, a list of those, or a table from `world-lines` |
| `:line-color`, `:line-width` | The lines' color and width, in points. By default each kind has its own. |
| `:width`, `:height` | The map's size in inches. The default is 8 wide, and as tall as the map needs. |

The color bar is beside the map. The symbols' sizes (three round values),
and gray for "no data", are shown below it. Returns `'()`.

```lisp
; Every county, colored by per capita personal income (BEA), with the states' borders
(define income (bea-regional creds "CAINC1" 3 "COUNTY" :start-year 2024 :end-year 2024))
(plot-map (census-shapes "county") :data income :key "fips" :fill "2024" :log #t :colors "YlGnBu"
          :format "${:,.0f}" :fill-label "per capita income" :borders (census-shapes "state"))

; New York's counties, with a circle on each ZIP code area, sized by its population (Census)
(define people (census-get creds "acs/acs5" '("B01003_001E") "zip code tabulation area:*"))
(plot-map (census-shapes "county" :state "NY") :symbols-on (census-shapes "zcta")
          :data people :key "zip code tabulation area" :symbols "B01003_001E" :symbol-label "people"
          :format "{:,.0f}")

; Manhattan's census tracts, colored by median household income (Census)
(define incomes (census-get creds "acs/acs5" '("B19013_001E") "tract:*" :within "state:36 county:061"))
(define ny-tracts (census-shapes "tract" :state "NY"))
(define manhattan (table-where ny-tracts "COUNTYFP" "061"))
(plot-map manhattan :data incomes :key '("state" "county" "tract") :fill "B19013_001E"
          :format "${:,.0f}" :fill-label "median household income")
```

### Population and economic statistics on maps

(In `lisp_map_measures.py`.) `plot-county-map` and `plot-map` can color places, or size a symbol on each, by a
statistic named in the call, which they fetch themselves:

- `:color-by` colors the places.
- `:size-by` draws a symbol on each place, its area in proportion to the value.
- For **US counties and states**, the statistics are population and demographics from the Census Bureau's American
  Community Survey (ACS), its 5-year estimates. Give `:creds`, your credentials file.
- For the **world's countries** (`world-shapes "admin0"`), they are economic and demographic statistics from the World
  Bank's World Development Indicators. No key is needed.

```lisp
(plot-county-map '() :creds creds :color-by "median-household-income")            ; every county, colored
(plot-county-map '() :creds creds :size-by "population" :area "lower-48")         ; a symbol on every county
(plot-county-map '() :creds creds :color-by "poverty-rate" :states '("NY" "NJ"))
(define mt (fdic-county-deposits creds "M&T Bank Corporation"))
(plot-county-map (list (list "M&T" mt)) :creds creds :color-by "65-or-over" :area "states")
(plot-map (census-shapes "state") :creds creds :color-by "bachelors-degree-or-higher")
(plot-map (world-shapes "admin0") :color-by "gdp-per-capita" :log #t :size-by "population" :width 14)
(plot-map (world-shapes "admin0" :in "Africa") :color-by "life-expectancy" :year 2022)
```

| Option | What it does |
|---|---|
| `:color-by`, `:size-by` | The statistic: a name below, an ACS variable (`"B19013_001E"`), or a World Bank indicator's code (`"SP.DYN.LE00.IN"`) |
| `:creds` | The credentials file, for the Census's statistics |
| `:year` | The ACS's year, or the World Bank's. By default the latest ACS, and each country's newest value in the last ten years. |

The legend says what the numbers are and their year, and `:format`, `:colors`, `:log`, `:fill-min`, `:fill-max`,
`:fill-label`, `:symbol-label`, `:symbol-size`, `:symbol-color`, and `:symbol` work as for `plot-map`.

On a county map, the lists' symbols show their amounts, so a statistic can only color the counties there (in grays, so
the symbols stand out, unless `:colors` says otherwise). Without lists (`'()`), use either option, or both.

**For US counties and states** (percents are of the people, households, or homes the statistic is about):

| Name | What it is |
|---|---|
| `population`, `households`, `median-age` | |
| `population-density` | People per square mile of land |
| `under-18`, `65-or-over` | Percent of the population |
| `white-non-hispanic`, `black`, `asian`, `hispanic`, `foreign-born` | Percent of the population |
| `median-household-income`, `per-capita-income` | Dollars |
| `poverty-rate`, `unemployment-rate`, `labor-force-participation` | Percent |
| `bachelors-degree-or-higher` | Percent of those 25 and over |
| `median-home-value`, `median-gross-rent` | Dollars |
| `homeownership-rate`, `vacancy-rate` | Percent |

**For countries:**

| Name | What it is |
|---|---|
| `population`, `population-growth`, `population-density`, `urban` | Density is per square kilometer |
| `under-15`, `65-or-over` | Percent of the population |
| `life-expectancy`, `fertility-rate`, `infant-mortality`, `literacy-rate` | |
| `gdp`, `gdp-per-capita`, `gdp-per-capita-ppp`, `gni-per-capita` | US dollars; `ppp` adjusts for prices |
| `gdp-growth`, `inflation`, `unemployment-rate` | Percent |
| `poverty-rate`, `gini` | Poverty below the international line; the Gini index of inequality |
| `government-debt`, `trade` | Percent of GDP |
| `internet-users`, `electricity-access` | Percent of the population |

Countries report at different speeds, and some not at all: `literacy-rate`, `government-debt`, `gini`, and
`poverty-rate` leave many countries gray. `worldbank-search` finds other indicators.

**Counties of earlier years.** Some counties have been replaced, most of all Connecticut's 8, which became 9 planning
regions in 2022. When `plot-county-map` has a statistic, or `:data`, for the old ones, it draws the old ones. (`plot-map`
draws the shapes you give it: get the old ones with `(census-shapes "county" :year 2021)`.)

#### `(census-history creds measure [:level "county"] [:from year] [:to year] [:states s])`
The statistic (a name below, or an ACS variable) for every county, or with `:level "state"` every state, in each year, as
a table of `year`, `GEOID`, and `value`. The default years are from the first that has the statistic (2009 for most;
2011 for `unemployment-rate` and `labor-force-participation`, 2012 for `bachelors-degree-or-higher`) to the latest.

**A map that follows a slider.** `column-slider` (see "Widgets in a notebook" in the language manual) draws the rows of
one year at a time:

```lisp
(define history (census-history creds "median-household-income"))
(define (income-map rows year)
  (plot-county-map '() :data rows :fill "value" :format "${:,.0f}"
                   :fill-label "median household income" :title (format "ACS {}" year)))
(column-slider history "year" income-map :description "year")
```

Every year is drawn when the slider is made, which takes about half a minute for county maps of the whole country.
The color scale runs from the lowest to the highest value in all of `history`, so it is the same for every year. A few
very high or low counties can leave the rest looking alike: `:fill-min` and `:fill-max` narrow it. Each year is a five-year average, so neighboring years
share most of their data, and dollar amounts aren't adjusted for inflation.

The same map is a web page too, for someone without the interpreter: <https://county-map.morris-pearl.workers.dev>. Its menu
has these statistics, any variable of the Census's detailed tables, Zillow's house values, the BLS's jobs, the FDIC's
deposits, federal spending in each county, and NOAA's weather, and checkboxes add cities, airports, military bases and
reservations (`cloudflare/county-map/README.md`).

#### `(map-measures)`
The names, as a table of `measure`, `places`, `source`, and `code` (the Census's variables or the World Bank's
indicator).

### BLS data

(In `lisp_bls.py`.) The Bureau of Labor Statistics' API
(https://www.bls.gov/developers/) has the government's numbers on prices,
jobs, and pay:

- consumer, producer, import, and export prices;
- employment and unemployment for the country, each state, county, and metro area;
- payrolls, hours, and earnings by industry;
- job openings, hires, and quits;
- the employment cost index;
- productivity.

Each of these is a *series* with an ID, such as `CUSR0000SA0` for the CPI. The
BLS's Data Finder (https://data.bls.gov/dataQuery/) finds series IDs, and
https://www.bls.gov/help/hlpforma.htm explains how they are made.

Each function takes the credentials file's path first. Its
`"bureau_of_labor_statistics_api_key"` entry goes with each request, and the
key never appears in an error message. With a key, the BLS allows 500
requests a day, of up to 50 series and 20 years each. These functions split
bigger requests into as many as it takes. Data is kept for 12 hours.

**Dates.** Each value is dated the first day of its period:

| Period | Dated |
|---|---|
| monthly | the first of the month |
| quarterly | the first day of the quarter: April 1 for the second |
| semiannual | January 1 and July 1 |
| annual | January 1 |

Values the BLS doesn't have, written `-`, are NaN. October 2025 is one of
these: it wasn't collected because of the government shutdown.

**Changes from a year before.** Price indexes are levels; inflation is
their change from a year before. `(vector-pct-change column 12)` gives
each value's change from 12 rows before (a year, in a monthly table; use 4
for a quarterly one), as a fraction: `0.03` is 3%. The first 12 rows are
NaN. `vector-diff` gives the difference instead, such as the jobs added
each month (`(vector-diff payrolls 1)`).

#### `(bls-series creds series [:start-year y :end-year y :annual flag])`
One series, or a list or vector of them, as a table. Each series is an ID
or a short name from `bls-names`. The table has a `date` column and a
column per series, headed by the name given, oldest first. Where a series
has no value for a date, the value is NaN, so monthly and quarterly series
line up by date. It covers the last 10 years, unless `:start-year` or
`:end-year` says otherwise.

`:annual #t` gives each year's average instead. Not every series has
averages: seasonally adjusted ones usually don't, so use `"cpi-nsa"` for
the CPI's annual average.

```lisp
(bls-series creds '("cpi" "core-cpi" "unemployment-rate") :start-year 2020)
(bls-series creds "cpi-nsa" :start-year 1980 :annual #t)
(bls-series creds '("SMS36000000000000001" "SMS06000000000000001"))   ; payrolls in NY and CA
```

#### `(bls-names)`
The short names, as a table of `name`, `series-id`, and `description`:

| Name | Series |
|---|---|
| `cpi`, `core-cpi`, `cpi-nsa`, `cpi-food`, `cpi-rent` | Consumer prices (CPI-U). All seasonally adjusted except `cpi-nsa`. |
| `unemployment-rate`, `labor-force-participation`, `employment-population-ratio` | The household survey, in percent |
| `nonfarm-payrolls`, `average-hourly-earnings`, `average-weekly-hours` | The payroll survey |
| `job-openings`, `hires`, `quits` | JOLTS, in thousands |
| `ppi-final-demand` | Producer prices |
| `employment-cost-index`, `productivity` | Quarterly |
| `import-prices`, `export-prices` | Import and export prices |

Other IDs follow patterns:

- **CPI:** `CU`, then `S` or `U` (seasonally adjusted or not), `R`, an area (`0000` for the US), and an item (`SA0` for all items, `SA0L1E` for core).
- **National payrolls:** `CES`, an 8-digit industry (`00000000` for total nonfarm, `05000000` for total private), and a data type (`01` employees, `02` weekly hours, `03` hourly earnings).
- **State payrolls:** `SMS`, the state's FIPS code, `00000`, and the same industry and data type.
- **Local unemployment:** see `bls-local-area`.

#### `(bls-series-info creds series)`
What each series is, as a table of `name`, `series-id`, `title`, `survey`,
and `seasonality`. Some surveys, such as job openings, have no titles. For
a short name, its description from `bls-names` is used in place of a
missing title.

```lisp
(bls-series-info creds '("cpi" "LNS14000000"))
```

#### `(bls-local-area creds places [:start-year y :end-year y])`
States' or counties' labor force, employment, unemployment, and
unemployment rate (in percent), each month, as a table.

- `places` is a state's 2-digit code (`"36"`) or a county's 5-digit code
  (`"36061"`). These are the codes `census-get` gives.
- For one place, the table has a row per month: `date`, `labor-force`,
  `employed`, `unemployed`, and `unemployment-rate`.
- `places` can also be a list or vector of codes, such as a column of
  `census-shapes`' `GEOID`s. Then the table has a row per place per month,
  with the place's code in a `fips` column first. Up to 12 places come in
  one request, so every county in New York (62) takes 6 of the BLS's 500
  requests a day.
- States' numbers are seasonally adjusted; counties' aren't. The BLS
  doesn't adjust them.
- The series behind it are `LA`, then `S` or `U`, a 15-character area
  code, and a measure: `03` is the rate, `04` unemployed, `05` employed,
  `06` labor force.

```lisp
(bls-local-area creds "36")                      ; New York State
(bls-local-area creds "36061" :start-year 2020)  ; New York County (Manhattan)

; Every county in New York, mapped by its unemployment rate in the latest month
(define counties (census-shapes "county" :state "NY"))
(define jobless (bls-local-area creds (table-column counties "GEOID") :start-year 2026))
(define latest (table-where jobless "date" (vector-ref (table-column jobless "date")
                                                       (- (table-row-count jobless) 1))))
(plot-map counties :data latest :key "fips" :fill "unemployment-rate" :fill-label "unemployment rate, %")
```

`examples/census_bls_example.lsp` does these things:

- profiles the states;
- relates income to education across all US counties;
- finds and gets a Census variable;
- works out inflation and real wage growth from the BLS;
- shows Manhattan's unemployment.

### BEA data

(In `lisp_bea.py`.) The Bureau of Economic Analysis's API
(https://apps.bea.gov/api/) has these accounts:

- **The national accounts (NIPA tables):** GDP and its parts, personal
  income and spending, saving, the PCE price index, and corporate profits.
  Each table comes quarterly, monthly, or yearly.
- **The regional accounts:** GDP, personal income, population, and price
  levels for every state, county, and metro area.
- International trade and investment, GDP by industry, and more.

Each function takes the credentials file's path first. Its `"bea_api_key"`
entry goes with each request. The key never appears in an error message:
the BEA's own answers repeat it, so they're cleaned of it first. Data is
kept for 12 hours, and the lists of datasets, parameters, and their values
for 30 days.

**Units.** Amounts in the NIPA tables are given in billions of dollars,
as the BEA's tables show them. The BEA sends them in millions, and these
functions divide by 1,000. Most are at seasonally adjusted annual rates.
Other values come as the BEA sends them:

- price indexes are index numbers (2017 = 100);
- rates and percent changes are percents (`2.5` is 2.5%);
- population is in thousands.

A regional table's values are in its `unit` column, such as `"Dollars"`
or `"Thousands of dollars"`. A value the BEA marks as not available, such
as `(NA)` or `(D)`, is NaN.

**Dates.** A value is dated the first day of its period: a quarter's first
day (2026Q2 is April 1), a month's first day, or January 1 for a year.

**Changes from a year before.** The PCE price index is a level; inflation
is its change from a year before. `(vector-pct-change column 12)` gives
each value's change from 12 rows before (a year, in a monthly table; use 4
for a quarterly one), as a fraction: `0.03` is 3%. The first 12 rows are
NaN. `vector-diff` gives the difference instead, such as the change in the
saving rate.

#### `(bea-series creds names [:start-year y :end-year y :frequency f])`
Headline series by short name, as a table. `names` is one short name or a
list of them. The table has a `date` column and a column for each series,
headed by its name, oldest first. Monthly and quarterly series line up by
date, with NaN where a series has no value. It covers the last 10 years,
unless `:start-year` or `:end-year` says otherwise.

Each series comes at its usual frequency. `:frequency` asks for another:
`"A"` (annual), `"Q"`, or `"M"`. GDP isn't published monthly. A series
published monthly comes from one table, and quarterly or yearly from
another; `bea-series` picks the right one.

| Name | Usual frequency | What it is |
|---|---|---|
| `gdp`, `real-gdp` | quarterly | GDP in billions of dollars, and in billions of chained (2017) dollars |
| `real-gdp-growth` | quarterly | Real GDP, percent change from the quarter before, at an annual rate |
| `gdp-price-index` | quarterly | 2017 = 100 |
| `pce` | monthly | Personal consumption expenditures, billions of dollars |
| `pce-price-index`, `core-pce-price-index` | monthly | The PCE price index, and the index excluding food and energy (the Fed's measure of inflation), 2017 = 100 |
| `personal-income`, `disposable-income`, `real-disposable-income` | monthly | Billions of dollars (real: of chained 2017 dollars) |
| `personal-saving-rate` | monthly | Personal saving, percent of disposable personal income |
| `corporate-profits` | quarterly | With inventory valuation and capital consumption adjustments, billions of dollars |

```lisp
(bea-series creds '("real-gdp-growth" "core-pce-price-index" "personal-saving-rate") :start-year 2020)
(bea-series creds '("gdp" "personal-saving-rate") :frequency "A")
```

#### `(bea-names)`
The short names, as a table of `name`, `frequency` (its usual one),
`published` (the frequencies it comes at), `table` and `line` (where it
is, at its usual frequency), and `description`.

#### `(bea-nipa creds table [:frequency f :start-year y :end-year y :lines l])`
Any NIPA table, by its name, as a table. For example, `"T10101"` is the
percent change in real GDP, and `"T20600"` is personal income and its
disposition, monthly. The table has a `date` column and a column for each
of its lines. Each column is headed by its line's description. When two
lines have the same description, such as exports' and imports' `Goods`,
the line number is added: `Goods (line 17)`.

- `:lines` picks lines: a line number, or a list of them.
- `:frequency` is `"Q"`, `"M"`, or `"A"`. Without it, the table comes
  quarterly if it has quarterly data, or else monthly, or else annually.
- It covers the last 10 years, unless `:start-year` or `:end-year` says
  otherwise.

`bea-parameter-values` finds a table:
`(bea-parameter-values creds "NIPA" "TableName" "personal income")`.

```lisp
(bea-nipa creds "T10102" :lines '(1 2 7 15 22))     ; contributions to GDP growth, by its parts
(bea-nipa creds "T20600" :lines 35 :start-year 1990)  ; the saving rate, monthly
```

#### `(bea-nipa-lines creds table [:frequency f])`
A NIPA table's lines, as a table:

- `line`, `description`, and `series-code` (the BEA's code for the line);
- `unit`, as the BEA gives it, such as `"Level"` or `"Percent change, annual rate"`;
- `scale`: `"billions"` for amounts in billions (sent in millions),
  `"thousands"`, or nothing.

It lists the lines with data in the last two years.

#### `(bea-regional creds table line geography [:start-year y :end-year y])`
One statistic of a regional table, for each place. For example, table
`"SAINC1"`, line 3 is per capita personal income by state. The result is
a table with a row for each place:

- `fips`: the BEA's 5-character code for the place. A state's code is its
  FIPS code followed by `000` (New York is `36000`). A county's is its
  5-digit FIPS code.
- `name`.
- A column for each year, or each quarter (`"2025Q1"`) for a quarterly table, oldest first.
- `unit`.

It covers the last 5 years with data, unless `:start-year` or `:end-year`
says otherwise.

`geography` is one of these, or a list of codes:

- `"STATE"` for every state. This also gives the US (`00000`) and the
  BEA's eight regions (`91000` to `98000`).
- `"COUNTY"` for every county.
- `"MSA"` for every metro area.
- A state's abbreviation, such as `"NY"`, for its counties.
- A code: a state's 2-digit FIPS code (`"36"`, as `census-get` gives it),
  or a 5-digit code for a county or a metro area.

Some regional tables:

| Table | What it is |
|---|---|
| `SAINC1`, `CAINC1` | Personal income, population, and per capita personal income, by state and by county |
| `SQINC1` | Personal income by state, quarterly |
| `SAGDP1`, `SQGDP1`, `CAGDP2` | GDP by state (annual and quarterly) and by county |
| `SARPP` | Regional price parities by state: price levels relative to the US |

`(bea-parameter-values creds "Regional" "TableName")` lists them all.

```lisp
(bea-regional creds "SAINC1" 3 "STATE")                        ; per capita income, every state
(bea-regional creds "CAINC1" 3 "NY" :start-year 2015)          ; every county in New York
(bea-regional creds "SQGDP1" 1 '("36" "06" "48"))               ; real GDP, quarterly, three states
```

#### `(bea-regional-lines creds table)`
The statistics (lines) a regional table has, as a table of `line` and
`description`.

#### `(bea-get creds dataset [parameters])`
Any of the BEA's datasets, as the API gives it, as a table with a column
for each field. `parameters` is a list of `(name . value)` pairs, as the
API takes them. `DataValue` is a number, but not scaled: use `UNIT_MULT`,
the power of 10 it's in.

```lisp
(bea-get creds "GDPbyIndustry" '(("TableID" . "1") ("Frequency" . "A") ("Year" . "2024") ("Industry" . "ALL")))
```

#### `(bea-datasets creds)`, `(bea-parameters creds dataset)`, `(bea-parameter-values creds dataset parameter [search])`
What there is to ask for:

- `bea-datasets`: the datasets, as a table of `name` and `description`.
- `bea-parameters`: the parameters a dataset takes, as a table of `name`,
  `description`, `required`, `multiple` (whether it takes a list of
  values, separated by commas), and `all` (the value that means all of
  them).
- `bea-parameter-values`: the values a parameter can have, as a table of
  `value` and `description`. With `search`, only those that contain it.

`examples/bea_example.lsp` shows these things:

- the latest headline numbers;
- a stacked bar chart of what made GDP grow;
- core PCE inflation and the saving rate, in panels;
- the 15 states with the highest per capita income.

### World Bank and IMF data

(In `lisp_worldbank.py` and `lisp_imf.py`.) Statistics for the countries of the world, as tables. Neither needs a key.

- The **World Bank**'s [Indicators API](https://api.worldbank.org) serves the databases of its
  [DataBank](https://databank.worldbank.org): the World Development Indicators (about 1,500 statistics on some 200
  countries, many from 1960) and about 70 other databases.
- The **IMF**'s [DataMapper](https://www.imf.org/external/datamapper) has about 130 statistics, among them the World
  Economic Outlook's, which include **forecasts** about five years ahead. A table doesn't mark which years are
  forecasts, and even the latest past years are often estimates.

Both give yearly numbers, and identify a country by its three-letter code, which is also the `GEOID` of
[`world-shapes`](#the-rest-of-the-world), so a table of data goes straight onto a map with `:data d :key "country"`.
A few codes differ: Kosovo is `XKX` at the World Bank, `UVK` at the IMF, and `KOS` on the maps.

```lisp
(worldbank-search "life expectancy")                            ; find a statistic's code
(define life (worldbank-data "SP.DYN.LE00.IN" :start-year 2018 :latest #t))
(plot-map (world-shapes "admin0") :data life :key "country" :fill "value")
(worldbank-series "NY.GDP.MKTP.KD.ZG" '("USA" "IND") :start-year 2000)   ; to chart

(imf-indicators "inflation")
(imf-data "PCPIPCH" :countries '("WEOWORLD" "ADVEC" "KEN") :start-year 2024)
(imf-series "GGXWDG_NGDP" '("USA" "JPN"))                       ; government debt, percent of GDP
```

Data is kept for 12 hours, and the lists of countries and indicators for 30 days; `:cache-hours 0` downloads again.

#### `(worldbank-data indicator [:countries c :start-year y :end-year y :latest #t :aggregates #t :source s])`
A row for each country: `country`, `name`, and a column for each year (`"2024"`), with NaN where there is no value.

| Option | What it does |
|---|---|
| `:countries` | A code (`"KEN"` or `"KE"`) or a list of them. The default is every country. |
| `:start-year`, `:end-year` | The years. The default is the last 10. |
| `:latest` | `#t`: instead of the years, columns `value` and `year`, each country's newest value in them |
| `:aggregates` | `#t` to include the World Bank's groups of countries, such as the World (`WLD`) and the euro area |
| `:source` | Another database than the World Development Indicators, by its number from `worldbank-sources` |

#### `(worldbank-series indicator countries [:start-year y :end-year y :source s])`
The same, turned around: a `year` column and a column for each country, named by its code.

#### `(worldbank-search words [:source s])`
The indicators whose names have all the words in them: `code`, `name`, `source`. It searches the World Development
Indicators; `:source "all"` searches every database (a 15 MB download).

#### `(worldbank-countries [:aggregates #t])` and `(worldbank-sources)`
The countries (`country`, `name`, `region`, `income`, `capital`, `longitude`, `latitude`), and the databases
(`source`, `name`, `updated`).

#### `(imf-data indicator [:countries c :start-year y :end-year y :aggregates #t])`
A row for each country: `country`, `name`, and a column for each year. The default is the last 10 years and all the
forecasts. `:countries` may include the IMF's regions and groups (`"WEOWORLD"`, `"ADVEC"`, `"AFQ"`); `:aggregates #t`
includes them all.

#### `(imf-series indicator countries [:start-year y :end-year y])`
A `year` column and a column for each country (or region or group).

#### `(imf-indicators [words])` and `(imf-countries [:aggregates #t])`
The statistics (`code`, `name`, `unit`, `dataset`, `source`), and the countries (`country`, `name`, `kind`).

`examples/world_data_example.lsp` charts growth and debt for a few countries, and maps GDP per person and forecast
inflation.

### SQLite

(In `lisp_sqlite.py`.) Builtins for reading and writing a local SQLite
database file, built on Python's standard-library `sqlite3` module. There
are two ways to get a query's results, matching two different needs:

- `sqlite-query` runs a statement to completion and hands back the WHOLE
  result set at once as a table (see "Tables", in the [language manual](lisp_interpreter_reference.md#tables)) — a list of
  `(name . vector)` columns.
- `sqlite-execute` + `sqlite-fetch-row` run a statement and then step
  through it one row at a time, for a result set you'd rather not
  materialize all at once, or want to process row-by-row in a loop.

`sqlite-write-table` goes the other way, saving a table as a SQLite table.

`sqlite-open` also takes the database of market history that is kept on Cloudflare,
`(cloud-database creds)` (see "The database on Cloudflare", below), where it takes the path of a
file. That database only reads: `sqlite-query` and `sqlite-execute` with a `SELECT` work as they do
on a file, and a statement that would write is an error.

Both accept an optional trailing `params` argument — a Lisp list of values
bound, in order, to `?` placeholders in the SQL text, via SQLite's own
native parameter binding (not string-building), which is what makes this
safe against SQL injection no matter what a value contains. Writing the
placeholders and the query text that will fill them by hand is easy to get
out of sync on a query with more than a couple of parameters; `template.lsp`
(in `lib/`) is a small templating engine built to generate both
together instead — write `{{name}}` right where a value belongs (e.g.
`"...WHERE state = {{state}}"`), and `template-render-sql` produces the
`"?"`-ified SQL text and the matching params list as one pair; `{{name}}` is
ALWAYS a bound parameter there, never text spliced into the query, so it
can't be used to build an unsafe query even by accident. `template.lsp` is
also a general-purpose text templating engine on its own (variable
substitution, with format specs as `format` takes them, `{{#each}}`
loops, `{{#if}}` conditionals) — see its own
header comment for the full syntax and worked examples, and
`sqlite-query-template`/`sqlite-execute-template` (also there) for running
a template against a connection in one call.

#### `(sqlite-open "path/to/db.sqlite")`
Opens (creating it first if it doesn't already exist, same as Python's
`sqlite3.connect`) a SQLite database file and returns a connection value —
pass it to `sqlite-query`, `sqlite-execute`, and `sqlite-close`. Raises
`LispError` if the file can't be opened as a SQLite database.

#### `(sqlite-close conn)`
Closes a connection opened by `sqlite-open`. Returns `'()`.

Rather than calling `sqlite-open` and `sqlite-close` yourself, you can use
`(with-sqlite (conn "path/to/db.sqlite") body...)` (see "Standard
macros"). It opens the database, runs the body, and closes the connection
even if the body stops with an error:

```lisp
(with-sqlite (conn "loans.db")
  (sqlite-query conn "SELECT * FROM pools WHERE state = ?" '() '() (list "CA")))
```

#### `(sqlite-query conn "SELECT ..." [dtypes max-rows params])`
Runs a SQL statement and returns its ENTIRE result set at once, column-wise:
a table — a Lisp list of `(name . vector)` columns, one per output
column, in query order, named as the query names them. Each column is read
the way `load-csv` reads a CSV column: if every value that isn't `NULL` is
a number, the column is a vector of numbers with `nan` for `NULL`; if
every one is text in the form `YYYY-MM-DD`, it's a vector of dates (SQLite
has no date type, so that's how `sqlite-write-table` stores dates);
otherwise the values come back as they are, with `NULL` as `'()`. Raises
`LispError` on a SQL error (bad syntax, unknown column/table, etc) or if
`conn` isn't a value from `sqlite-open`.

```lisp
(define conn (sqlite-open "donors.db"))
(define cols (sqlite-query conn "SELECT name, amount FROM donors ORDER BY amount DESC"))
(display-table cols)                       ; shown as a table
(write-columns-csv "donors.csv" cols)      ; or straight out to a CSV file
(sqlite-close conn)
```

**`dtypes` and `max-rows`** — two optional arguments for a *huge* result
(tens of millions of rows), where the ordinary path above — grow a plain
Python list per column as rows stream in, then have each column's vector
figure out its own dtype by scanning every value — means briefly holding
the whole result twice over (once as a list of individually-boxed values,
once as the final packed vector) and spending real time on that scan.

`dtypes`: a string with exactly one character per output column, in query
order — `"B"`/`"I"`/`"F"` (case-insensitive) for Boolean/Integer/Float,
forcing that column straight to a vector of
`LispVector.BOOL_INT_DTYPE`/`INT_DTYPE`/`FLOAT_DTYPE` (see "Vectors", in the [language manual](lisp_interpreter_reference.md#vectors),
above) instead of inferring it from the data. Any other character —
conventionally `.` — leaves that one column un-hinted, inferred the normal
way, so a `dtypes` string only needs real letters over a query's numeric
columns; a text column, say, can be left un-hinted in an otherwise-hinted
query. **Hints are trusted, not verified against the data**: a value the
hinted dtype genuinely can't hold — a `NULL` in a `B`/`I` column (there's
no integer NaN), a string, a number too big for the dtype — raises a
`LispError` naming the row and column it happened at, but a value that
merely doesn't *match* — e.g. a fractional number arriving in an `"I"`
column — is silently truncated exactly the way an unchecked `vector-set!`
would be (see "Vectors", in the [language manual](lisp_interpreter_reference.md#vectors) for the general dtype-widening machinery this
bypasses on purpose, for speed). A `NULL` in an `"F"` column becomes `NaN`
instead of erroring, matching numpy/pandas' own convention for a missing
float — no special handling needed for that case specifically.

`max-rows`: an upper bound on how many rows the query will return. Given
*together with* `dtypes`, every hinted column's vector is allocated once,
up front, at this size, and each row's values are written directly into it
as they stream from the cursor — no intermediate Python list for that
column at all, and no separate dtype-scanning pass afterward (an un-hinted
column, if any, still collects into a plain list either way, since its
eventual dtype isn't known until every value's been seen). If the query
actually returns *more* than `max-rows` rows, that's a `LispError` — raise
the bound, or drop `max-rows` to fall back to an ordinary, unbounded
collection — rather than silently reallocating past the bound you gave, or
silently dropping rows.

Measured on a 3-column, 2,000,000-row table: `dtypes` alone cuts query time
by about 4x (skipping the per-value wrapping and the dtype-inference scan);
adding `max-rows` on top cuts peak memory by roughly 45% further (skipping
the intermediate Python list entirely, for hinted columns).

```lisp
(define big (sqlite-query conn "SELECT id, balance, delinquent FROM loans"
                           "IFB" 10000000))    ; up to 10M rows expected
```

**`params`** (last argument, so existing 2/3/4-argument calls keep working
unchanged): a Lisp list of values bound, in order, to `?` placeholders in
`sql`, via SQLite's own parameter binding — the value is sent to SQLite
separately from the SQL text, so it's never interpreted as SQL syntax no
matter what it contains, which is what actually prevents SQL injection (as
opposed to splicing a value into the query string, safely or not). See
"SQLite", above, for `template.lsp`, a small templating engine for
generating the `"?"`-placeholder text and this params list together instead
of writing both by hand and keeping them in sync yourself.

```lisp
(sqlite-query conn "SELECT * FROM loans WHERE state = ? AND balance > ?"
              '() '() (list "CA" 100000))
```

#### `(sqlite-write-table conn name table [mode])`
Saves a table (a list of `(name . vector)` columns — see "Tables", in the [language manual](lisp_interpreter_reference.md#tables)) as a
SQLite table called `name`, and returns how many rows were written.
`mode` says what to do if a table with that name already exists:

- `'create` (the default) — it's an error, so nothing is overwritten by
  accident;
- `'replace` — drop it and write the new table in its place;
- `'append` — add the rows to it (its columns must have the same names).

Each column gets the SQLite type `INTEGER`, `REAL`, or `TEXT` to match its
vector. Dates are stored as `YYYY-MM-DD` text, which `sqlite-query` reads
back as dates; `nan` and `'()` are stored as `NULL`. All the rows are
written in one transaction — fast, even for millions of rows — and if
anything goes wrong, the database is left unchanged. Table and column
names can contain spaces or other symbols; they're quoted.

```lisp
(define conn (sqlite-open ":memory:"))          ; a database held in memory
(define t (make-table "id" (vector "a" "b") "balance" (vector 100.5 nan)
                      "as_of" (vector (date 2024 1 1) (date 2024 2 1))))
(sqlite-write-table conn "loans" t)              ; => 2
(sqlite-query conn "SELECT * FROM loans")        ; => (("id" . #("a" "b")) ("balance" . #(100.5 nan)) ("as_of" . #(2024-01-01 2024-02-01)))
(sqlite-write-table conn "loans" t 'append)      ; => 2
```

#### `(sqlite-execute conn "SELECT ..." [params])`
Runs a SQL statement and returns a CURSOR immediately, without reading any
rows yet — pass it to `sqlite-fetch-row`, repeatedly, to pull one row at a
time. Also fine for a non-`SELECT` statement (`INSERT`/`UPDATE`/`CREATE
TABLE`/...); `sqlite-fetch-row` on the resulting cursor just returns `'()`
right away, since there's nothing to fetch. `params`: same as
`sqlite-query`'s. Raises `LispError` the same way `sqlite-query` does.

#### `(sqlite-fetch-row cursor)`
Pulls the next row from a cursor returned by `sqlite-execute`, as a Lisp
list of that row's values in column order (same NULL/text/number
conversion as `sqlite-query`), or `'()` once every row has already been
fetched — so a plain `while`/`null?` loop drains a cursor one row at a time:

```lisp
(define conn (sqlite-open "donors.db"))
(sqlite-execute conn "CREATE TABLE IF NOT EXISTS donors (name TEXT, amount REAL)")
(define cur (sqlite-execute conn "SELECT name, amount FROM donors ORDER BY name"))
(define row (sqlite-fetch-row cur))
(while (not (null? row))
  (begin
    (display (car row)) (display ": ") (display (car (cdr row))) (newline)
    (set! row (sqlite-fetch-row cur))))
(sqlite-close conn)
```

`sqlite-connection?` and `sqlite-cursor?` are the matching type predicates,
alongside `date?`/`vector?`/`struct?` and the rest (see "Comparison /
equality / booleans").

### tastytrade (real broker data)

Requires the `tastytrade` package (`pip install tastytrade`, version 12 or
later) and a tastytrade account. One general function, `tastytrade-get`,
makes any of the requests for information that tastytrade's API offers;
the others are special cases of it, for what's most often wanted: quotes,
option chains, and futures curves. **Every request only reads** — nothing
here places, changes, or cancels an order.

The functions that use the network take `credentials-path` first: a local
JSON file,
```json
{"client_secret": "...", "refresh_token": "...", "is_test": false}
```
(`is_test` defaults to `false` if omitted). This is the same file
`fred-table` reads a `"fred_api_key"` entry from, so one JSON file can
hold both APIs' credentials. See `tasty_api/README.md` for the one-time
OAuth setup (create an OAuth application on tastytrade, save the client
secret, then use "Create Grant" to generate a refresh token — refresh
tokens don't expire).

A request takes about a fifth of a second. The first one also logs in,
which takes about a second more; the login is good for 15 minutes, and
it's kept and reused by the calls after it, for each credentials file,
until it runs out (when the next call logs in again by itself). They all
work in a Jupyter notebook too.

`tastytrade-products` uses no network: it lists the futures product codes.
Nor do `futures-curve-fit` and `futures-leg-carry` (in `lisp_futures.py`),
which analyze a futures curve already fetched with
`tastytrade-futures-curve-rows`, so you can fetch a curve once and re-run
either analysis as often as you like.

#### `(tastytrade-get credentials-path path [parameters])`
The answer to any of tastytrade's requests for information, as Lisp data.
The requests are listed at https://developer.tastytrade.com/open-api-spec/ .
`path` is the request's path, such as `"/market-metrics"`, or a list of
its parts, such as `(list "option-chains" "BRK/B")`: each part is encoded,
so a `/` or a space in a symbol can't be taken for part of the path.
`parameters` is a list of `(name . value)` pairs, or a hash table. A value
that's a list is sent once for each of its items — `(cons "symbol[]"
(list "AAPL" "MSFT"))` asks about both — a date is sent as `YYYY-MM-DD`,
and `#t`/`#f` as `true`/`false`.

The result is the `data` part of tastytrade's JSON answer, as
`http-get-json` returns JSON: an object becomes a hash table with string
keys (read it with `hash-table-ref`), an array a list, `true`/`false`
`#t`/`#f`, and `null` `'()`. tastytrade sends decimal numbers as text with
a decimal point — `"765.53"`, `"10.0"` — and those become numbers; text
without a decimal point, such as an ID or a CUSIP, stays text. An answer
that comes in pages (a long list of transactions, say) is put together
from all of them, unless `parameters` asks for one page with
`"page-offset"`. A request tastytrade refuses is an error that says what
tastytrade said.

Some requests worth knowing:

| Path | What it gives |
|---|---|
| `/market-data/by-type` | Quotes, with the symbols in parameters named `equity`, `equity-option`, `future`, `future-option`, `index`, and `cryptocurrency`, up to 100 in all. `tastytrade-quotes` uses this. |
| `/market-metrics` | For the symbols in parameter `symbols` (`"SPY,QQQ"`): implied volatility, its rank and percentile, liquidity, beta, and earnings and dividend dates |
| `/option-chains/SYMBOL` | Every option on an equity or index; `/option-chains/SYMBOL/nested` groups them by expiration and strike |
| `/futures-option-chains/ROOT` | Every option on a futures product, such as `CL` |
| `/instruments/equities/SYMBOL`, `/instruments/equity-options/SYMBOL`, `/instruments/futures/SYMBOL` | What tastytrade knows about one instrument |
| `/customers/me/accounts` | Your accounts |
| `/accounts/NUMBER/positions`, `/accounts/NUMBER/balances` | An account's positions and balances |
| `/accounts/NUMBER/transactions` | An account's transactions (parameters `start-date`, `end-date`, ...) |
| `/accounts/NUMBER/orders/live` | Today's orders |

A request your login isn't allowed to make — the OAuth grant decides
which — is refused with `Token has insufficient scopes for this request`.
(Asking about several options at once, as `/instruments/equity-options`
with `symbol[]`, can be refused that way while asking about one at a
time, with the symbol in the path, is allowed.)

```lisp
(define creds "tastytrade_credentials.json")
(define spy (tastytrade-get creds (list "instruments" "equities" "SPY")))
(hash-table-ref spy "description")       ; "State Street SPDR S&P 500 ETF Trust"
(define metrics (tastytrade-get creds "/market-metrics" '(("symbols" . "SPY,QQQ"))))
(map (lambda (m) (hash-table-ref m "implied-volatility-index-rank"))
     (hash-table-ref metrics "items"))  ; (0.3496 0.4733), say
```

#### `(tastytrade-get-table credentials-path path [parameters])`
The same request as `tastytrade-get`, with what it returns as a table
(see "Tables", in the [language manual](lisp_interpreter_reference.md#tables)): a row for each of the answer's `items`, or one row if the
answer is a single object. Each key becomes a column, as `table-from-rows`
makes a table from hash tables: a value that is itself an object or a
list is left out, and `true`/`false` become 1 and 0.

```lisp
(display-table (table-select (tastytrade-get-table creds "/market-metrics" '(("symbols" . "SPY,QQQ")))
                             '("symbol" "implied-volatility-index" "implied-volatility-index-rank"))
               '(("implied-volatility-index" ".1%") ("implied-volatility-index-rank" ".1%")))
```

#### `(tastytrade-quotes credentials-path symbols)`
The current bid, ask, and more, for one symbol or a list of them, as a
table with a row for each, in the order given. The symbols can be any
mix of:

| Symbol | Kind |
|---|---|
| `"SPY"`, `"BRK/B"`, `"SPX"` | a stock, ETF, or index |
| `"SPY   261218C00700000"` | an equity option, in OCC's form: the root padded with spaces to six characters, the expiration as YYMMDD, `C` or `P`, and the strike times 1000 in eight digits — as `tastytrade-option-chain`'s `symbol` column has it |
| `"/CLZ6"` | a futures contract |
| `"./CLX6 LO1X6 261117P60"` | a futures option, as `tastytrade-option-chain` has it |
| `"BTC/USD"` | a cryptocurrency |

The columns: `symbol`, `instrument-type`, `bid`, `ask`, `mid`, `mark`,
`last`, `bid-size`, `ask-size`, `volume`, `open-interest`,
`implied-volatility`, `delta`, `gamma`, `theta`, `vega`, `prev-close`, and
`updated-at` (when tastytrade last updated it, as text). The implied
volatility and Greeks are there for options only; a value tastytrade
doesn't give, or a symbol it doesn't know, is missing (`nan`, or `'()`).
It asks for 100 symbols at a time, so any number can be given.

```lisp
(define q (tastytrade-quotes creds (list "SPY" "SPY   261218C00700000" "/CLZ6")))
(display-table (table-select q '("symbol" "bid" "ask" "mid" "implied-volatility")))
(vector-ref (table-column q "ask") 1)   ; the option's ask
```

#### `(tastytrade-option-chain credentials-path symbol [n-months max-strikes-per-expiration])`
Fetches an option chain — for a CME futures product **or for any equity
symbol** — with each option's current bid and ask. Returns a **table**
(see "Tables", in the [language manual](lisp_interpreter_reference.md#tables)), one row per option, sorted by expiration and then strike,
with these columns:

| Column | What it holds |
|---|---|
| `symbol` | the option's symbol, which `tastytrade-quotes` takes too |
| `type` | `"Call"` or `"Put"` |
| `strike` | the exercise price |
| `expiration-date` | the expiration, a date |
| `days-to-expiration` | a whole number of days |
| `delivery-month` | for a futures option, the contract's delivery month (a date); for an equity option, missing |
| `underlying` | the futures contract, e.g. `"CLZ6"`, or the equity's symbol |
| `underlying-price` | the underlying's price now: the middle of its bid and ask |
| `bid`, `ask`, `mid` | the option's bid, ask, and the middle of the two |
| `last-price` | the option's last trade |
| `implied-volatility` | e.g. `0.23` for 23% |
| `delta` | the option's delta |
| `vega` | how much its price changes for a 1-point change in volatility (from 0.20 to 0.21) |
| `volume`, `open-interest` | contracts |

A value tastytrade didn't report is missing: `nan` in a column of
numbers, `'()` otherwise. A comparison with a missing value is false, so
an option with no open interest never passes a test on open interest.
Being a table, the chain can be filtered, sorted, and summarized with the
table functions a whole column at a time, or looked at one option at a
time with `table-rows` (see "Rows", under "Tables", in the [language manual](lisp_interpreter_reference.md#tables)). `(table-row-count
chain)` is the number of options; `(length chain)` is the number of
columns.

`symbol` is classified into one of three cases:

| Form | Treated as | Notes |
|---|---|---|
| Starts with `"/"`, e.g. `"/CL"` | Futures, using the root exactly as given | tastytrade's own convention — works for **any** futures root, not just ones in `tastytrade-products` |
| A known short code, e.g. `"CL"` | Futures, translated to `"/CL"` | |
| Anything else, e.g. `"AAPL"`, `"BRK/B"` | Equity | used exactly as given (upper-cased) |

For a **futures** chain, `n-months` (default `12`) is how many upcoming
*delivery months* to include (as in `tastytrade-futures-curve`); for an
**equity** chain, how many months ahead to look for expirations. Each
expiration keeps only the `max-strikes-per-expiration` (default `15`)
strikes nearest the underlying's price, calls and puts both.

```lisp
(define creds "tastytrade_credentials.json")
(define chain (tastytrade-option-chain creds "/CL" 2 5))     ; futures, explicit root
(define chain2 (tastytrade-option-chain creds "CL" 2 5))     ; futures, short code (same as above)
(define aapl (tastytrade-option-chain creds "AAPL" 2 10))    ; equity
```

**Filtering and showing a chain.** Fetch it, pick the options that meet
your criteria, and show them. The formats say how to lay out each column
(see "Displaying tables", in the [language manual](lisp_interpreter_reference.md#displaying-tables)):

```lisp
(define spy (tastytrade-option-chain creds "SPY" 2 10))
(define chain-formats
  '(("strike" ",.2f") ("bid" ",.2f") ("ask" ",.2f") ("mid" ",.2f")
    ("implied-volatility" ".1%") ("volume" ",.0f") ("open-interest" ",.0f")))
(display-table spy chain-formats)                ; the whole chain

; Calls expiring in 20 to 60 days with at least 100 contracts open,
; tested a whole column at a time:
(define (column name) (table-column spy name))
(define liquid-calls
  (table-filter spy (vector-and (= (column "type") "Call")
                                (<= 20 (column "days-to-expiration") 60)
                                (>= (column "open-interest") 100))))
(display-table (table-sort liquid-calls "strike") chain-formats)

; Puts over 20% volatility and $1, tested one option at a time:
(define (expensive-put? option)
  (with-struct option
    (and (string=? type "Put") (> implied-volatility 0.20) (> mid 1.0))))
(display-table (filter expensive-put? (table-rows spy)) chain-formats)

; One row per expiration: how many options, and their average volatility.
(display-table (table-group-by spy "expiration-date"
                               '(("options" count) ("average-iv" mean "implied-volatility")))
               '(("average-iv" ".1%")))
```

`examples/option_chain_example.lsp` does all of this and a little more
(a column computed from two others, and one line of text per option).

#### `(tastytrade-futures-curve credentials-path product [n-months])`
Fetches the product's futures term structure. `product` is one of the
futures short codes — `(tastytrade-products)` lists them, e.g. `"ES"`,
`"CL"`, `"GC"`, `"6E"`, `"ZC"`, `"BTC"`; an unknown one is an error that
names them all. `n-months` (default `18`) is how many upcoming calendar
months to check for a listed contract — months that don't exist for this
product (e.g. non-quarterly months on ES/NQ/ZN) are skipped, not an error.
Returns `(cons delivery-dates-vector prices-vector)`, one entry per
contract month that has a price — its settlement price if it has one,
else its last trade — sorted by delivery date, ready for `plot-chart`,
`linear-regression`, `spline-regression`, and so on. For the contracts'
bids and asks, give their symbols (`"/CLZ6"`) to `tastytrade-quotes`.

```lisp
(define curve (tastytrade-futures-curve "tastytrade_credentials.json" "CL" 12))
(plot-chart (list (list "CL" (car curve) (cdr curve))))
```

#### `(tastytrade-futures-curve-rows credentials-path product [n-months])`
The same futures term structure as `tastytrade-futures-curve`, as a list
of rows, each a 4-element list:
```
(delivery-month futures-symbol days-to-delivery price)
```
`futures-symbol` has the leading `"/"` stripped (e.g. `"CLZ6"`);
`days-to-delivery` is an integer (negative if the contract's
first-of-month delivery date has passed but it's still trading). This is
the input `futures-curve-fit` and `futures-leg-carry` take — fetch
once with this, then call either one as often as you like.

```lisp
(define rows (tastytrade-futures-curve-rows "tastytrade_credentials.json" "CL" 8))
(define fit (futures-curve-fit rows 0.75))
```

#### `(tastytrade-test-connection credentials-path)`
Logs in and lists your accounts. Returns a status string naming the
account number(s) found (or noting that logging in worked but there are
no accounts). Raises an error if logging in fails — run this first to
check that your credentials work.

```lisp
(display (tastytrade-test-connection "tastytrade_credentials.json"))
```

#### `(tastytrade-products)`
The futures short codes (around 60) that `tastytrade-futures-curve`,
`tastytrade-futures-curve-rows`, and `tastytrade-option-chain` accept.

```lisp
(tastytrade-products)          ; => ("ES" "MES" "NQ" "MNQ" "YM" "MYM" ... "SR3" ...)
```

#### `(futures-curve-fit curve-rows [rich-cheap-threshold-pct poly-degree])`
(In `lisp_futures.py`.) Pure function — no networking. Per-contract rich/cheap analysis: fits
`ln(price)` vs. `days-to-delivery` with a low-order polynomial across
every row in `curve-rows` (the output of `tastytrade-futures-curve-rows`,
or anything shaped the same way), then flags each contract's deviation
from that fitted curve. This is the futures-curve analogue of bond
rich/cheap-to-curve analysis — generic, and doesn't require any rate
assumption. Returns a Lisp list of rows, each a 7-element list:
```
(delivery-month futures-symbol days-to-delivery last-price
 fitted-price rich-cheap-pct signal)
```
`signal` is the string `"Rich"` if the contract trades more than
`rich-cheap-threshold-pct` (default `0.75`) above the fit, `"Cheap"` if
that far below, else `"Fair"`.

`poly-degree` (optional) controls the fit's polynomial degree; omit it,
or pass `#f`/`'()`, for the automatic default (`min(3, max(1, n-1))`,
where `n` is the row count) — or pass an integer to override it.

Needs at least 3 rows; returns `'()` if `curve-rows` has fewer.

```lisp
(define rows (tastytrade-futures-curve-rows creds "CL" 8))
(define fit (futures-curve-fit rows 0.75))
(define fit-strict (futures-curve-fit rows 0.25))   ; re-run, no re-fetch, tighter threshold
```

#### `(futures-leg-carry curve-rows funding-rate-pct storage-cost-pct [leg-signal-threshold-pct])`
Pure function — no networking. Pairwise (adjacent contract month)
implied cost-of-carry decomposition. For each pair of adjacent months in
`curve-rows` (near, far) with positive spacing between them:
```
c = ln(far-price / near-price) / ((days-between) / 365)      -- OBSERVED
net storage cost  (u - y) = c - r                             -- given r
convenience yield  y = r + u - c                              -- given r AND u
```
where `r` = `funding-rate-pct` / 100 (your assumed annualized funding
rate) and `u` = `storage-cost-pct` / 100 (your assumed annualized storage
cost), both supplied by you as arguments — the model backs out what's
implied by the actual curve, and can't fully separate storage cost from
convenience yield without your `u` assumption too (that limitation is
inherent to the model). Returns a Lisp list of rows, each a 9-element
list:
```
(near-month far-month near-price far-price days-between
 implied-carry-rate-pct implied-net-storage-cost-pct
 implied-convenience-yield-pct signal)
```
`signal` is `"Far month rich / near cheap"` if that leg's implied carry
rate `c` exceeds the *median* carry rate across all legs by more than
`leg-signal-threshold-pct` percentage points (default `1.0`),
`"Far month cheap / near rich"` if that far below, else `"Fair"`.

**Important for non-commodity products:** "storage cost" and
"convenience yield" are physical-commodity concepts. For a storable
physical commodity (`CL`, `MCL`, ...) they have a real economic
interpretation. For financial futures (`ES`, `NQ`, `ZN`, `SR3`, ...)
there's no physical storage — the *math* (the implied carry rate `c`) is
still valid and meaningful, but the storage/convenience-yield split
doesn't map to anything real; read those two fields as "what a
storage-cost story would require to be true, if you insisted on one" for
those products, not as an actual estimate. `futures-curve-fit`'s
per-contract rich/cheap view is the more broadly meaningful of the two
for non-commodity products.

Needs at least 2 rows; returns `'()` if `curve-rows` has fewer, or if no
adjacent pair has positive day spacing.

```lisp
(define legs (futures-leg-carry rows 4.25 3.0 1.0))
```

#### SOFR futures and their options

`sofr-forward-curve` makes a curve of forward rates from SOFR futures' prices (`(tastytrade-futures-curve-rows creds
"SR3" 40)`), and `sofr-calibration-data` fetches SOFR futures and options on them, for fitting the model of interest
rates: see [lisp_paths_manual.md](lisp_paths_manual.md).

**Example** (also runnable as [`tastytrade_example.lsp`](../lisp_interp/examples/tastytrade_example.lsp) —
`python3 ../lisp_interpreter.py tastytrade_example.lsp`, from `examples/`). Exercises all
ten `tastytrade-*` builtins; abridged here:

```lisp
(define creds "tastytrade_credentials.json")   ; edit to your credentials file's path

; confirm the credentials work
(display (tastytrade-test-connection creds)) (newline)

; WTI Crude Oil (CL) futures term structure, next 6 contract months
(define curve (tastytrade-futures-curve creds "CL" 6))

; CL options on the next 2 delivery months, 5 strikes nearest the money
(define chain (tastytrade-option-chain creds "CL" 2 5))
(display-table chain '(("strike" ",.2f") ("bid" ",.2f") ("ask" ",.2f")
                       ("implied-volatility" ".1%") ("delta" ".3f")))

; bids and asks for a stock, an index, an equity option, a future, and the
; first CL option in the chain
(define quotes (tastytrade-quotes creds (list "SPY" "SPX" "SPY   261218C00700000" "/CLZ6"
                                              (vector-ref (table-column chain "symbol") 0))))
(display-table (table-select quotes '("symbol" "bid" "ask" "mid" "last")))

; an equity option chain
(define aapl-chain (tastytrade-option-chain creds "AAPL" 2 5))

; rich/cheap analysis and implied carry: fetch the curve rows once, then
; analyze with no further network use
(define curve-rows (tastytrade-futures-curve-rows creds "CL" 8))
(define fit (futures-curve-fit curve-rows 0.75))
(define legs (futures-leg-carry curve-rows 4.25 3.0 1.0))

; anything else the API offers: market metrics as a table, and one
; instrument's description
(display-table (tastytrade-get-table creds "/market-metrics" '(("symbols" . "SPY,QQQ"))))
(hash-table-ref (tastytrade-get creds (list "instruments" "equities" "BRK/B")) "description")
```

### Schwab (your accounts)

(In `lisp_schwab.py`.) Your Charles Schwab accounts, through Schwab's API
(https://developer.schwab.com):

- what's in each account;
- quotes, and daily price histories for stocks and ETFs;
- the options listed on a stock, with their bids and asks;
- what happened in each account: trades, dividends, fees, deposits;
- orders, for whenever you want them.

"Everything Schwab's API can do", at the end of this section, lists every
request Schwab's API takes and how to make it from Lisp.

It needs an app registered on Schwab's developer site, with its key and
secret in the credentials file as `"Schwab_Client_ID"` and
`"Schwab_Client_Secret"`. If the app's callback URL isn't
`https://127.0.0.1`, give it as `"Schwab_Callback_URL"`.

**Signing in.** Schwab signs in with OAuth, so a program never sees your
password. `(schwab-login creds)` opens a small browser window with
Schwab's sign-in page. There you go through whatever steps Schwab uses
for your account: logging in, perhaps two-factor authentication, and
approving the app for one or more of your accounts, which it may ask
about a few times.

- Schwab then sends the window to the app's callback URL, with a code in
  it. The window watches for that, closes, and uses the code to get the
  tokens that let the app connect to Schwab.
- The tokens are kept in `schwab_tokens.json`, next to the credentials
  file, readable only by you.
- The access token lasts 30 minutes and is renewed as needed. The sign-in
  itself lasts 7 days; then `schwab-login` again. A function that needs
  it says so when it has run out.
- The window needs PyQt6's web engine (`pip install PyQt6-WebEngine`).
  Without it, Schwab's page opens in your own browser instead. After you
  sign in, that browser ends on an error page at `https://127.0.0.1/...`;
  paste that address when asked.
- It works from a notebook or the console.

**One sign-in for this and the Worker on Cloudflare.** Schwab keeps only the latest sign-in of an app. The Worker that
brings the [database on Cloudflare](#the-database-on-cloudflare) up to date uses the same app, so if each signed in by itself,
whichever signed in last would lock the other out. So the Worker keeps the only sign-in, if the credentials file has
these two entries (`lisp_schwab_worker.py`):

| Entry | What |
|---|---|
| `financial_database_url` | The Worker's address |
| `schwab_sign_in_key` | The key to its Schwab sign-in (the Worker's secret `SCHWAB_SIGN_IN_KEY`), which `set-schwab-sign-in-key.sh`, in the Worker's folder, makes and writes |

- Sign in once a week, with `(schwab-login creds)` or on the Worker's page, from any computer: either does for both. `schwab-login`
  looks the same as ever, but the Worker gets the tokens.
- A function that needs Schwab asks the Worker for an access token when it has none that is current. Only that token, good for 30
  minutes at most, is kept in `schwab_tokens.json`.
- **Whoever has `schwab_sign_in_key` can see your accounts and trade in them, from anywhere.** It is not the key to the
  database. Copy it only to a computer that uses Schwab, and if it is lost, run `set-schwab-sign-in-key.sh` for a new one.
- If the Worker can't be reached, neither can Schwab, once the token runs out.

Without a `schwab_sign_in_key`, this computer signs in by itself, as above.

Nothing is cached: every call asks Schwab.

**Accounts are shown by name**, the nickname you gave each one on
Schwab's site; one without a nickname is shown as `...` and the last 4
digits of its number. Wherever a function wants an account (`:account`,
or an order's `account`), give its name (upper or lower case), its
number, or the last 3 or more digits of its number, as text: `"IRA"` or
`"1234"`.

**Every field.** Each table has the most useful of the fields Schwab
sends. The comments in each function in `lisp_schwab.py` list all of
the available fields: dozens of balances for an account, tax-lot prices
for a holding, dividends and P/E for a quote, fills for an order, etc.
`schwab-get` gets any of them, as Lisp data.

#### `(schwab-login creds)`
Sign in, as above: for this computer, or, with a `schwab_sign_in_key`, for the Worker on Cloudflare too. Returns `#t`.

#### `(schwab-accounts creds)`
Each of your accounts, as a table:

- `account`: its name;
- `type`: `CASH` or `MARGIN`;
- `value`: what it would be worth if everything were sold (Schwab's
  liquidation value);
- `cash`;
- `long-value`, `short-value`: the market value of its long and short
  positions.

#### `(schwab-positions creds [:account a])`
What's in your accounts, as a table with a row for each holding in each
account. Its columns:

- `account` (its name), `symbol`, `description`;
- `asset-type`: `EQUITY`, `OPTION`, `MUTUAL_FUND`, ...;
- `quantity`: negative for a short position;
- `average-price`: what was paid, on average;
- `market-value`, `unrealized-gain`, `day-gain`;
- `cusip`;
- `underlying`: for an option, its stock's symbol (`BRK.B` for an
  option whose symbol starts `BRKB`); empty for anything else.

`:account` picks one account, by its name or number (see above). Cash
isn't a holding: see `schwab-accounts`.

```lisp
(define holdings (schwab-positions creds))
(display-table (table-sort holdings "market-value" #t) '(("market-value" ",.0f") ("unrealized-gain" ",.0f")))
(table-group-by holdings "account" '(("total" sum "market-value")))     ; each account's total
```

#### `(schwab-quotes creds symbols)`
Quotes for a symbol, or a list or vector of them, as a table: `symbol`,
`description`, `bid`, `ask`, `last`, `mark`, `change`, `change-percent`,
`volume`, `52-week-high`, `52-week-low`. A symbol can be a stock, an ETF,
an index (`$SPX`), or an option. One Schwab doesn't know has NaNs.
A class of shares can be named as the positions name it, `BRK.B`, though
Schwab's market data calls it `BRK/B`: `schwab-quotes`,
`schwab-price-history` and `schwab-option-chain` ask for `BRK/B`, and the
table says `BRK.B`.

#### `(schwab-quote-details creds symbols)`
Quotes with what Schwab knows of each security besides its price: a table
of `symbol`, `description`, `asset-type` (Schwab's: `"COE"` a common
stock, `"PRF"` a preferred stock or a note listed as one, `"ETF"`, ...),
`otc-tier` (see below),
`last`, `last-trade` and `recent-price` (the price, and how old it is: see
below), `bid` and `ask`, `average-volume` (shares a day, over the last 10 days that it traded;
Schwab has 0 for many notes, whose daily volumes are in
`schwab-price-history`), `shares` (outstanding), `payments-a-year` and
`paid-a-year` (the dividend or interest a year, dollars a share), and
`ex-date`, `pay-date`, `next-ex-date`, `next-pay-date`: the latest payment
declared (which may still be to come) and the one after it. One who buys
on or after an ex-date doesn't get that payment. The bid and ask are NaN
outside market hours (9:30 to 4, New York time), when Schwab's are
placeholders: 0.0001 and 2,000 over the counter, a dollar or more either
side of the price on Nasdaq. A symbol Schwab doesn't know is left out.

`last-trade` is the day of the trade that the price is of. `recent-price` is
1 if that is today or the trading day before (on a weekend or a holiday of
the market, the last trading day counts as today), 0 if it is older, and
NaN if Schwab doesn't say. A stock that hardly trades can have a price that is months old.

`otc-tier` is the tier of OTC Markets that a stock traded over the counter
is in: `"OTCQX U.S."`, `"OTCQX International"`, `"OTCQB"`, `"OTCID"`,
`"Pink Limited"`, `"Grey Market"`, or `"Expert Market"`. It is `""` for a stock listed on an
exchange, and `"unknown"` for one that isn't and that Schwab gives no tier
for. Quotes in the **Expert Market** aren't shown to the public, mostly
because the company doesn't publish what SEC Rule 15c2-11 asks for before a
broker may quote its stock. (Schwab gives the tier, not the reason.) Its
`last` can be the price of a trade long ago, and many brokers won't take an
order to buy it.

```lisp
(schwab-quote-details creds "UFCP")              ; its otc-tier was "Expert Market" in December 2026
(schwab-quote-details creds '("F/PRB" "AFGB"))   ; two baby bonds: Ford's 6.20% notes and AFG's 5.875% debentures
```

#### `(schwab-price-history creds symbol [:start-date d :end-date d :frequency f])`
A stock's, ETF's, or index's prices, as a table of `date`, `open`,
`high`, `low`, `close`, and `volume`, oldest first, as Schwab gives them.

- `:frequency` is `"daily"` (the default), `"weekly"`, or `"monthly"`.
- It covers the last 10 years, unless `:start-date` or `:end-date` (dates,
  or `"YYYY-MM-DD"`) says otherwise.

`vector-pct-change` turns closing prices into returns: `(vector-pct-change
(table-column h "close") 1)`.

#### `(schwab-option-chain creds symbol [:expiration d :type t :strikes n])`
The options listed on a stock or ETF, as a table with the columns of
`tastytrade-option-chain`'s -- so whatever takes one takes the other (the
option libraries below do): `symbol` (the option's, in the form orders
use), `type` (`"Call"` or `"Put"`), `strike`, `expiration-date`,
`days-to-expiration`, `delivery-month` (always `'()`), `underlying`,
`underlying-price`, `bid`, `ask`, `mid`, `last-price`,
`implied-volatility` (a fraction: 0.215 is 21.5%), `delta`, `vega`,
`volume`, and `open-interest`. What Schwab doesn't have, as a Greek for an
option with no volatility, is NaN.

- The bids and asks are live while the market is open, and the last close's
  after.
- `:expiration` (a date, or `"YYYY-MM-DD"`) asks for only that
  expiration's options. Without it you get every expiration Schwab has,
  which for a big ETF is a lot: ask for the one you want. If Schwab says it
  cut the chain short (more than it will send at once), this is an error
  rather than a table with strikes missing: ask for less.
- `:type` is `"CALL"`, `"PUT"`, or `"ALL"` (the default).
- `:strikes` asks for only that many strikes nearest the price, in each
  expiration.

```lisp
(define chain (schwab-option-chain creds "SPY" :expiration (date 2026 11 20) :type "CALL"))
(display-table (table-select chain '("strike" "bid" "ask" "volume" "open-interest")) '() :max-rows 10)
```

The comments in `lisp_schwab.py` list every field Schwab's answer has.
It was checked against Schwab's real answer for SPY (221 calls for one
expiration, the same as the number Schwab says it sent). To see the answer
itself, `(schwab-get creds "/marketdata/v1/chains" '(("symbol" . "SPY")
("contractType" . "CALL") ("fromDate" . "2026-11-20") ("toDate" . "2026-11-20")))`.

#### `(schwab-orders creds [:account a :days n])`
The orders entered in the last `n` days (30, unless `:days` says;
Schwab keeps 60), in all your accounts or just `:account`'s, as a table:
`account`, `order-id`, `entered`, `status`, `instruction`, `symbol`,
`quantity`, `filled`, `type`, `price`, `duration`.

#### `(schwab-transactions creds [:account a :days n :type t :symbol s])`
What happened in your accounts in the last `n` days (30, unless `:days`
says): trades, dividends and interest, fees, deposits, withdrawals, and
transfers. A table, oldest first, of:

- `account` (its name), `date`, `type` (Schwab's kind of transaction, as
  below), `description` (Schwab's words, such as `ORDINARY DIVIDEND`);
- `symbol`, `quantity`, `price`: the security, if there is one (a
  deposit has none), how much of it (below 0 for what went out), and at
  what price;
- `amount`: the money that came in, or, below 0, went out, fees and all;
- `fees`: the commission and other fees, as Schwab gives them;
- `transaction-id`.

`:account` picks one account (by its name, as everywhere). `:type` is one
of Schwab's kinds of transaction, or a list of them (upper or lower
case); without it, all of them: `TRADE`, `RECEIVE_AND_DELIVER`,
`DIVIDEND_OR_INTEREST`, `ACH_RECEIPT`, `ACH_DISBURSEMENT`, `CASH_RECEIPT`,
`CASH_DISBURSEMENT`, `ELECTRONIC_FUND`, `WIRE_OUT`, `WIRE_IN`, `JOURNAL`,
`MEMORANDUM`, `MARGIN_CALL`, `MONEY_MARKET`, `SMA_ADJUSTMENT`. `:symbol`
keeps only one security's. How far back Schwab goes is Schwab's to say;
it may refuse a long `:days`.

```lisp
(define dividends (schwab-transactions creds :days 90 :type "DIVIDEND_OR_INTEREST"))
(table-group-by dividends "account" '(("total" sum "amount")))     ; each account's dividends and interest
```

The table was checked only against a stand-in for Schwab, made from
Schwab's documentation of its answer; the comments in `lisp_schwab.py`
list every field that answer has.

#### `(schwab-get creds path [parameters] [:account a])`
The answer to any of the API's requests for information, as Lisp data.
`path` is its path, such as `"/trader/v1/userPreference"` or
`"/marketdata/v1/chains"`, and `parameters` a list of `(name . value)`
pairs. For example, every balance of every account, or a quote's
dividends and P/E:

```lisp
(schwab-get creds "/trader/v1/accounts")
(schwab-get creds "/marketdata/v1/quotes" '(("symbols" . "AAPL") ("fields" . "quote,fundamental")))
```

Schwab's paths name an account by a code of its own, not by its number.
Write `{account}` in the path where the account goes, and name the
account with `:account`, as everywhere else:

```lisp
(schwab-get creds "/trader/v1/accounts/{account}/orders/1004538291" :account "IRA")     ; one order, every field
```

#### Orders: `schwab-order`, `schwab-spread-order`, `schwab-multi-leg-order`, `schwab-preview-order`, `schwab-place-order`, `schwab-cancel-order`
For whenever you want to trade.

- `(schwab-order instruction symbol quantity [:type t :price p :stop-price s :duration d :asset-type a])`
  makes an order, as a hash table in Schwab's form. It sends nothing.
  - The `instruction` for a stock or ETF is `BUY`, `SELL`, `SELL_SHORT`,
    or `BUY_TO_COVER`.
  - For an option (`:asset-type "OPTION"`, with the option's symbol), it's
    `BUY_TO_OPEN`, `BUY_TO_CLOSE`, `SELL_TO_OPEN`, or `SELL_TO_CLOSE`.
  - `:type` is `MARKET` (the default), `LIMIT` (needs `:price`), `STOP`
    (needs `:stop-price`), or `STOP_LIMIT` (needs both).
  - `:duration` is `DAY` (the default), `GOOD_TILL_CANCEL`, or
    `FILL_OR_KILL`.
- `(schwab-spread-order buy-symbol sell-symbol quantity net-debit [:duration d])`
  makes an order for a **vertical spread**: buy one option and sell
  another of the same stock, expiration, and type, for a net debit -- a
  limit on what is paid in all, for a share (rounded to a cent). `quantity`
  is how many spreads, the contracts of each. For calls, the one bought has
  the lower strike; for puts, the higher; the other way round would be a
  credit spread, which this refuses to make, and so it does a pair that
  differ in stock, expiration, or type. The symbols are options' in the form
  the chain has (the stock's, padded to 6 characters, the expiration as
  YYMMDD, `C` or `P`, and the strike times 1000 in 8 digits). It sends
  nothing; it opens new positions (`BUY_TO_OPEN`, `SELL_TO_OPEN`) as a
  single order (`orderType` `NET_DEBIT`, `complexOrderStrategyType`
  `VERTICAL`), both legs filling together or not at all.
- `(schwab-multi-leg-order strategy legs price [:credit #t :duration d])`
  makes an order for the other usual spreads, of one stock and expiration, as
  one order that fills all together or not at all. `strategy` is `VERTICAL`,
  `BUTTERFLY`, `IRON_CONDOR`, `STRADDLE`, or `STRANGLE`; `legs` is a list of
  `(instruction symbol quantity)`, the instruction `BUY_TO_OPEN` or
  `SELL_TO_OPEN`, the symbol an option's (in the form `schwab-spread-order`
  takes), and the quantity the contracts; and `price` is a limit on the net
  debit for a share (what is paid in all), or with `:credit #t` on the net
  credit (what is got), above 0, rounded to a cent. The legs must have the
  shape of the strategy, which it checks, and says what is wrong: a vertical
  is two options of one type, one bought and one sold, in equal numbers; a
  butterfly is three of one type, the strikes equally far apart, the outer two
  bought and the middle sold, in the numbers 1, 2, 1 (or the other way round);
  an iron condor is two puts below two calls, the wings of equal width, the
  outer two bought and the inner two sold (or the other way round), in equal
  numbers; a straddle is a call and a put at one strike, both bought or both
  sold, in equal numbers; and a strangle is a put below a call. It sends
  nothing. `option-spread-order` (see "Option spreads") makes these from a
  search.
- `(schwab-preview-order creds account order)` gives what Schwab makes of
  the order, without placing it: any warnings or reasons it would be
  rejected, and the estimated cost.
- `(schwab-place-order creds account order :confirm #t)` places it, for
  real, and returns its order ID. **Nothing is sent without
  `:confirm #t`.** An app can place 10 orders a day.
- `(schwab-cancel-order creds account order-id)` cancels an order that
  hasn't been filled.

```lisp
(define order (schwab-order "BUY" "VTI" 10 :type "LIMIT" :price 250.00))
(schwab-preview-order creds "IRA" order)               ; check it first
; (schwab-place-order creds "IRA" order :confirm #t)   ; then, if you mean it
```

`schwab-spread-order`'s form of an order is Schwab's, from its documentation
of the Trader API. Schwab's preview accepted one for a SPY call spread (as
a limit order of the strategy `VERTICAL`, for the net debit given, with the
commission and fees, and no warnings), on 2026-10-14. The program's own
tests use a stand-in for Schwab, and no spread order has been placed by it.
Preview yours (that places nothing) before you place it. The forms
`schwab-multi-leg-order` makes for the other strategies, and for a net credit,
are from the same documentation and have not been previewed with Schwab.

#### Everything Schwab's API can do
Every request that Schwab's Trader API takes, and how to make it from
Lisp. The paths and parameters are Schwab's. (Its own documentation, on
https://developer.schwab.com, needs a sign-in; this list agrees with
`schwab-py`, a widely used client for the API.) A function in the second
column gives a table; `schwab-get` gives Schwab's whole answer as Lisp
data (hash tables and lists). Where a path has `{account}`, give
`:account` with the account's name.

**Your accounts**

| What | From Lisp | Schwab's request |
|---|---|---|
| Each account's balances | `schwab-accounts`; every balance: `(schwab-get creds "/trader/v1/accounts")` | `GET /trader/v1/accounts` (`fields=positions` adds the holdings) |
| One account | `(schwab-get creds "/trader/v1/accounts/{account}" :account "IRA")` | `GET /trader/v1/accounts/{account}` (`fields`) |
| What's in each account | `schwab-positions` | the two above, with `fields=positions` |
| Account numbers and their codes | used inside, to find an account by name | `GET /trader/v1/accounts/accountNumbers` |
| Your preferences: each account's nickname, and what the streaming service needs | `(schwab-get creds "/trader/v1/userPreference")` | `GET /trader/v1/userPreference` |
| Transactions | `schwab-transactions` | `GET /trader/v1/accounts/{account}/transactions` (`startDate`, `endDate`, `types`, `symbol`) |
| One transaction, every field | `(schwab-get creds "/trader/v1/accounts/{account}/transactions/ID" :account "IRA")` | `GET /trader/v1/accounts/{account}/transactions/ID` |

**Orders**

| What | From Lisp | Schwab's request |
|---|---|---|
| Orders in all accounts | `schwab-orders` | `GET /trader/v1/orders` (`fromEnteredTime`, `toEnteredTime`, `maxResults`, `status`) |
| Orders in one account | `(schwab-orders creds :account "IRA")` | `GET /trader/v1/accounts/{account}/orders` (the same) |
| One order, every field | `(schwab-get creds "/trader/v1/accounts/{account}/orders/ID" :account "IRA")` | `GET /trader/v1/accounts/{account}/orders/ID` |
| Preview an order | `schwab-preview-order` | `POST /trader/v1/accounts/{account}/previewOrder` |
| Place an order | `schwab-place-order` | `POST /trader/v1/accounts/{account}/orders` |
| Cancel an order | `schwab-cancel-order` | `DELETE /trader/v1/accounts/{account}/orders/ID` |
| Replace an order with another | not done here: cancel it and place the new one | `PUT /trader/v1/accounts/{account}/orders/ID` |

An order's `status` is one of `AWAITING_PARENT_ORDER`,
`AWAITING_CONDITION`, `AWAITING_STOP_CONDITION`, `AWAITING_MANUAL_REVIEW`,
`ACCEPTED`, `AWAITING_UR_OUT`, `PENDING_ACTIVATION`, `QUEUED`, `WORKING`,
`REJECTED`, `PENDING_CANCEL`, `CANCELED`, `PENDING_REPLACE`, `REPLACED`,
`FILLED`, `EXPIRED`, `NEW`, `AWAITING_RELEASE_TIME`,
`PENDING_ACKNOWLEDGEMENT`, `PENDING_RECALL`, `UNKNOWN`. To see only the
orders still working:
`(schwab-get creds "/trader/v1/orders" '(("status" . "WORKING") ("fromEnteredTime" . "2026-10-01T00:00:00.000Z") ("toEnteredTime" . "2026-10-29T00:00:00.000Z")))`.

**Market data**

| What | From Lisp | Schwab's request |
|---|---|---|
| Quotes for several symbols | `schwab-quotes` | `GET /marketdata/v1/quotes` (`symbols`; `fields`: `quote`, `fundamental`, `extended`, `reference`, `regular`; `indicative`) |
| A quote for one symbol | `(schwab-get creds "/marketdata/v1/AAPL/quotes")` | `GET /marketdata/v1/SYMBOL/quotes` (`fields`) |
| An option chain | `schwab-option-chain` | `GET /marketdata/v1/chains` (below) |
| The expiration dates of a stock's options | `(schwab-get creds "/marketdata/v1/expirationchain" '(("symbol" . "SPY")))` | `GET /marketdata/v1/expirationchain` (`symbol`) |
| Daily, weekly, or monthly prices | `schwab-price-history` | `GET /marketdata/v1/pricehistory` (below) |
| Prices by the minute | `(schwab-get creds "/marketdata/v1/pricehistory" '(("symbol" . "SPY") ("periodType" . "day") ("period" . "1") ("frequencyType" . "minute") ("frequency" . "5")))` | the same |
| The biggest movers in an index | `(schwab-get creds "/marketdata/v1/movers/$SPX" '(("sort" . "PERCENT_CHANGE_UP")))` | `GET /marketdata/v1/movers/INDEX` (`sort`, `frequency`) |
| When markets open and close | `(schwab-get creds "/marketdata/v1/markets" '(("markets" . "equity,option")))` | `GET /marketdata/v1/markets` (`markets`, `date`) |
| One market's hours | `(schwab-get creds "/marketdata/v1/markets/equity")` | `GET /marketdata/v1/markets/MARKET` (`date`) |
| Find a security by symbol or description | `(schwab-get creds "/marketdata/v1/instruments" '(("symbol" . "vanguard") ("projection" . "desc-search")))` | `GET /marketdata/v1/instruments` (`symbol`, `projection`) |
| A security by its CUSIP | `(schwab-get creds "/marketdata/v1/instruments/037833100")` | `GET /marketdata/v1/instruments/CUSIP` |

The parameters, where they have choices:

- **Option chains** (`/chains`): `symbol`; `contractType` (`CALL`, `PUT`,
  `ALL`); `strikeCount`; `includeUnderlyingQuote`; `strategy`
  (`SINGLE`, `ANALYTICAL`, `COVERED`, `VERTICAL`, `CALENDAR`, `STRANGLE`,
  `STRADDLE`, `BUTTERFLY`, `CONDOR`, `DIAGONAL`, `COLLAR`, `ROLL`);
  `interval`; `strike`; `range` (`ITM`, `NTM`, `OTM`, `SAK`, `SBK`, `SNK`,
  `ALL`); `fromDate` and `toDate` (`YYYY-MM-DD`); for `ANALYTICAL`,
  `volatility`, `underlyingPrice`, `interestRate`, and
  `daysToExpiration`; `expMonth` (`JAN` ... `DEC`, `ALL`); `optionType`
  (`S`, `NS`, `ALL`); `entitlement` (`PP`, `NP`, `PN`).
- **Price history** (`/pricehistory`): `symbol`; `periodType` (`day`,
  `month`, `year`, `ytd`) and `period` (how many of them); `frequencyType`
  (`minute`, `daily`, `weekly`, `monthly`) and `frequency` (for minutes,
  1, 5, 10, 15, or 30); `startDate` and `endDate` (milliseconds since
  1970); `needExtendedHoursData`; `needPreviousClose`.
- **Movers** (`/movers/INDEX`): the index is `$DJI`, `$COMPX`, `$SPX`,
  `NYSE`, `NASDAQ`, `OTCBB`, `INDEX_ALL`, `EQUITY_ALL`, `OPTION_ALL`,
  `OPTION_PUT`, or `OPTION_CALL`; `sort` is `VOLUME`, `TRADES`,
  `PERCENT_CHANGE_UP`, or `PERCENT_CHANGE_DOWN`; `frequency` is 0, 1, 5,
  10, 30, or 60.
- **Market hours** (`/markets`): `markets` is any of `equity`, `option`,
  `bond`, `future`, `forex`, joined by commas; `date` is `YYYY-MM-DD`.
- **Instruments** (`/instruments`): `projection` is `symbol-search`,
  `symbol-regex`, `desc-search`, `desc-regex`, `search`, or `fundamental`
  (the last gives a stock's fundamentals: P/E, dividend yield, and so on).

**Streaming.** Schwab also sends live quotes, charts, order books, and
your account's activity as they happen, over a WebSocket (its address and
your sign-in for it are in `/trader/v1/userPreference`'s `streamerInfo`).
That isn't done here: every function asks once and answers once.

### FINRA (bond prices and market data)

(In `lisp_finra.py`.) The prices that agency mortgage-backed securities
traded at each day, from FINRA (https://developer.finra.org), which
collects every trade in them through TRACE. They are not quotes or a
model's prices: they summarize the trades of the day, for each kind of
security.

- **TBAs**: UMBS, Freddie Mac, and Ginnie Mae single-family 15- and
  30-year, by coupon and settlement month (usually this month and next).
- **Specified pools**: fixed-rate pass-throughs, by agency and coupon.
- **ARMs and hybrids**: specified pools, by agency and fixed-rate period
  (5/1, 7/1, ...).

FINRA's API needs an account, which is free: an Individual account (from
"Console" on https://developer.finra.org) with a "Public" credential,
whose fee is $0 a month. FINRA emails a link to set the credential's
secret. Its client ID and secret go in the credentials file as
`"finra_client_id"` and `"finra_client_secret"`. The secret runs out
after a year.

A day's prices come the next morning, and there are none for weekends
and holidays. Each answer is kept for 12 hours, as the other data
functions' are (`(http-clear-cache)` deletes them).

Each table has a row for each day, `product` (`SINGLE FAMILY 30Y`, ...),
`agency`, `settlement` (for TBAs), and `coupon` (or `period`, for ARMs),
and a column for each of the ten statistics FINRA gives, named as FINRA
names them, in lower case: the average price, the weighted average price
(weighted by size), the average of the 5 lowest trades, the quartiles,
the average of the 5 highest trades, the standard deviation of the
prices, the dollar volume of the trades (in thousands), and the number of
trades. A statistic FINRA has no value for is NaN. A coupon is FINRA's
bucket, as text: `"<= 3.5"`, `"4"`, ... `"> 6"`.

#### `(finra-tba-prices creds [:start-date d :end-date d :agency a])`
The prices TBAs traded at each day. The last week, unless `:start-date`
or `:end-date` (dates, or `"YYYY-MM-DD"`) says otherwise. `:agency` is
`"UMBS"`, `"FHLMC"`, or `"GNMA"`, or a list of them.

```lisp
(define tbas (finra-tba-prices creds :agency "UMBS"))
(display-table (table-where tbas "product" "SINGLE FAMILY 30Y"))
```

#### `(finra-mbs-prices creds [:start-date d :end-date d :agency a])`
The prices specified pools (fixed-rate pass-throughs) traded at each day,
in the same form, without `settlement`. Comparing a coupon's price with
the TBA's shows the pay-up for specified pools.

#### `(finra-arm-prices creds [:start-date d :end-date d :agency a])`
The prices specified ARM and hybrid pools traded at each day, with a
`period` column (`5/1`, `7/1`, ...) in place of `coupon`.

#### `(finra-get creds group dataset [:start-date d :end-date d :filters f :date-field name])`
Any of the datasets of FINRA's API, as a table with a column for each of
its fields, as FINRA sends them. `group` and `dataset` are FINRA's names:
`finra-datasets` lists those a Public credential can read.
`:start-date` and `:end-date` ask for those dates (the last week, if only
one is given) of the dataset's own date field, as `finra-datasets` has it
(`reportDate` for the prices, `tradeReportDate` for the corporate bond
market, `settlementDate` for short interest, ...), or of the field
`:date-field` names; `:filters` is a list of `(field . value)` pairs, and
keeps the records whose field has that value.

```lisp
(finra-get creds "fixedIncomeMarket" "agencyMbsTradingActivity" :filters '(("agencyCode" . "GNMA")))
(finra-get creds "fixedIncomeMarket" "treasuryDailyAggregates" :start-date "2026-12-01")
```

#### `(finra-datasets)`
The datasets of FINRA's API that a free (Public) credential can read, as
a table of `group`, `name`, `date-field`, and `what`, checked in December
2026: the prices of agency MBS (TBAs, pools, ARMs, CMOs), CMBS, non-agency
CMOs and ABS, and CLOs; how much of each traded; the corporate, 144A, and
agency bond markets each day (`finra-corporate-market`); Treasury trading
volume; and, in the group `"otcMarket"`, short interest, short sale
volume, the Reg SHO threshold list, OTC corporate actions, and the shares
traded off exchanges. The others in FINRA's catalog (the TRACE report
cards, firm and registration data) are refused to it.

**No prices of single corporate bonds.** TRACE's bond-by-bond prices are
on finra.org's Market Data Center, not in the API; its corporate bond
datasets are of the whole market. Bonds listed on an exchange -- the $25
"baby bonds" -- are priced as stocks are: see "Baby bonds", below.

#### `(finra-corporate-market creds [:start-date d :end-date d])`
The corporate bond market each day, as TRACE saw it: a table with a row
for each day and `category` (`"all securities"`, `"investment grade"`,
`"high yield"`, `"convertibles"`), of `advances` and `declines` (the bonds
that last traded higher, or lower, than the trade before), `unchanged`,
`new-highs` and `new-lows` (at a 52-week high or low), `trades`, and
`volume-millions` (millions of dollars of par). Many more declines than
advances, and many new lows among the high-yield bonds, are how stress in
credit shows. The last week, unless the dates say.

```lisp
(define market (finra-corporate-market creds :start-date "2026-11-01"))
(display-table (table-where market "category" "high yield"))
```

These functions were written from FINRA's documentation of its API and
tested against a stand-in for FINRA, and `finra-tba-prices` has since been
run against FINRA itself (October 2026). FINRA's TBA prices go back to
October 2016.

#### `(finra-short-interest symbol [:months n])`
How many of a stock's shares are sold short -- borrowed and sold by
investors betting the price will fall -- at each of the dates FINRA
collects them (the middle and the end of each month): a table, oldest
first, of `date`, `short-shares`, `change` (since the date before, as a
fraction), `average-daily-volume` (the shares traded a day), and
`days-to-cover`, the days of ordinary trading it would take the short
sellers to buy their shares back. For the last `:months` months (12 unless
you say). This is FINRA's public data: it needs no account or credentials.
Short interest that is a large share of the shares outstanding, or many days
to cover (above 5 or so), says many investors think the stock will fall, and
that a rise in its price could force them to buy (a "squeeze").

```lisp
(define short (finra-short-interest "AAPL"))
(display-table (table-tail short 3))
```

#### A database of TBA prices

`finra-tba-prices` gives the last week, or the days you ask for. To keep
all the history (ten years of it) in one place to ask questions of, the
library `finra_database.lsp` keeps the TBA prices in a SQLite database
file and brings it up to date:

#### `(finra-tba-update creds "path/to/financial_data.db" [:start-date d :end-date d])`
Makes the database if there isn't one, and fills it from FINRA, a month at
a time. The first time, it asks for ten years of days (the history is
about 125,000 rows in a 28 MB file, and takes about twenty minutes to fetch); after that, only for
what the database lacks, from a week before its last day to today, which
takes seconds, because FINRA corrects a day's prices now and then, and
the week replaces what was there. Run it as often as you like: a day's
prices come the next morning, and there are none for weekends and
holidays. It prints each month as it asks for it and returns a table of
what the database has (as `finra-tba-summary` does). `:start-date` and
`:end-date` ask for those days instead.

#### `(finra-tba-summary "path/to/financial_data.db")`
A table of what the database has: for each agency and product, its
`rows`, `first_day` and `last_day`.

The database has one table, `tba_prices`, with a row for each day,
product, agency, settlement month and coupon that had trades (FINRA sends
a row for every coupon every day, with zeros where nothing traded; those
are not kept):

| Column | What |
|---|---|
| `date`, `product`, `agency` | As `finra-tba-prices` has them (`SINGLE FAMILY 30Y` or `15Y`; `FNMA` and `FHLMC` until 2019, `FNMA/UMBS` during the 2019 changeover, `UMBS` since, and `GNMA`, which has only 30-year) |
| `settlement` | FINRA's name for the settlement month: `November Settlement` |
| `settlement_month` | The first day of that month, as a date |
| `coupon` | FINRA's bucket, as text: `4`, `4.5`, ... and, at the ends, `<= 3.5` and `> 6`. FINRA moves the ends with the market (`<= 2`, `<= 3.0`, `> 4`, `> 5.5` in other years) |
| `coupon_rate` | The number in it (the end buckets give their limit, so use `coupon` to tell `> 6` from `6`) |
| `average_price`, `weighted_average_price` | The mean of the day's prices, and the mean weighted by size, per 100 of face |
| `bottom_5_average_price`, `top_5_average_price` | The means of the 5 lowest and 5 highest |
| `quartile_2_price`, `quartile_3_price`, `quartile_4_price` | The quartiles |
| `standard_deviation` | Of the day's prices |
| `volume_thousands`, `trades` | Dollar volume in thousands, and the number of trades |

The key is `(date, product, agency, settlement, coupon)`. It is an
ordinary SQLite file, so ask it with `sqlite-query`, or from `sqlite3` or
anything else that reads SQLite. A price history of a coupon for
next-month settlement, say:

```lisp
(define db "financial_data.db")
(finra-tba-update creds db)          ; the first time takes a while; after that, seconds
(with-sqlite (conn db)
  (define history
    (sqlite-query conn "SELECT date, weighted_average_price AS price, trades FROM tba_prices
                        WHERE agency = 'UMBS' AND product = 'SINGLE FAMILY 30Y' AND coupon = '5.5'
                          AND settlement_month = date(date, 'start of month', '+1 month')
                        ORDER BY date"))
  (display-table (table-tail history 5)))
```

### A database of market history

(In `lib/financial_data.lsp`; the TBA part is `lib/finra_database.lsp`.) One SQLite
database that keeps ten years of market history, to ask questions of and to compare one
series with another over time (how the mortgage rate follows the 10-year Treasury, say).
**It is kept on Cloudflare, and brought up to date there every morning** (see "The database on
Cloudflare", below): to read it, use `(cloud-database creds)` where these functions take a path.
The functions that bring a database up to date, described here, work on a file on your own
computer, if you want a copy of it:

```lisp
(financial-data-update creds "/Users/morris/morris_lisp/data/financial_data.db")
```

The first call makes the file and fills it (about twenty minutes, most of it FINRA's
TBA prices). After that, each call asks each source only for what it lacks, from two
weeks before the last day the database has to today, which takes seconds. Run it
whenever you like. It prints each source as it asks, and returns what the database
has, as `financial-data-summary` does.

#### `(financial-data-update creds "path/to/financial_data.db" [:start-date d :end-date d])`
Brings the whole database up to date: the TBA prices (`finra-tba-update`, described
under FINRA above), then each time series, and the current coupons from the TBA prices.
`:start-date` asks every source from that day instead, replacing what the database has
from then on; it is how a series is worked out again after its definition changes.
`:end-date` is today unless given.

#### `(financial-data-summary "path/to/financial_data.db")`
A table of the time series: for each instrument and term, its `rows`, `first_day` and
`last_day`.

#### `(financial-data-behind "path/to/financial_data.db" [day])`
The sources that are behind on `day` (today): a list of `(name last-day due-day update)`, one
for each source whose last day is before the last day it could have:

| Source | The last day it could have | Its update |
|---|---|---|
| TBA prices, Treasury par yields, SOFR | the trading day before `day` | `market` (`financial-data-update`) |
| Freddie Mac's mortgage rate | a week before `day` (it comes out each Thursday) | `market` |
| the stocks' weekly prices (Schwab) | the Monday of the last whole week before `day`'s | `weekly-stock-prices` (`stock-prices-update`) |
| the stocks' monthly prices (Schwab) | the first of the month before `day`'s | `monthly-stock-prices` (`stock-prices-update :frequency "monthly"`) |

A stock price table's last day is the period every stock has been asked for
(`stock-prices-asked-through`), so a run of `stock-prices-update` that stopped part way is behind.
`last-day` is `'()` for a source with nothing yet. An empty list means the database is up to date.

```lisp
(financial-data-behind db (date 2026 11 24))
; (("SOFR (New York Fed)" 2026-11-20 2026-11-23 market))   -- SOFR alone is behind
```

#### `(financial-data-update-if-behind creds "path/to/financial_data.db" [:force #t :tries n :wait-seconds s])`
Runs each update that has a source behind: the market data first, then the weekly stock
prices, then the monthly ones, each on its own, so that one that fails (Schwab's sign-in
runs out each week) does not stop the others. An update is not run again on a day it has
already gone through (unless `:force #t`): a source still behind afterwards has not
published yet, or had a holiday, and asking again the same day would not bring it. An update
that fails is tried `:tries` times (1), `:wait-seconds` apart (60). It prints a line or two
about what it found and did, notes each update in the database's `update_runs` table (`day`,
`started`, `update_name`, `behind`, `result`: `done` or `failed: ` and why), and returns
`up-to-date`, or a list of `(update result)`, such as `((market updated) (weekly-stock-prices failed))`,
where a result is `updated`, `already-updated-today` or `failed`. It is for a copy of the database in a file of
your own; the database on Cloudflare is kept up to date by the Worker.

The `time_series` table has a row for each day, instrument and term, with these columns:

| Column | What |
|---|---|
| `date` | The day |
| `instrument` | What it is (below) |
| `term` | Which one of the instrument, for those that come in terms (`10Y`); `""` for those that don't |
| `value` | A rate is in percent, as its source publishes it (4.25 means 4.25%); the SOFR index is dollars |

| Instrument | Terms | What, and from where |
|---|---|---|
| `treasury-par` | `1M` `1.5M` `2M` `3M` `4M` `6M` `1Y` `2Y` `3Y` `5Y` `7Y` `10Y` `20Y` `30Y` | The Treasury's par yield curve, every business day (`treasury-par-curve`). A maturity the Treasury did not publish that day has no row: the 1.5M began in 2025 and the 4M in 2022 |
| `freddie-mac-mortgage-rate` | `30Y` `15Y` | Freddie Mac's weekly survey (Thursdays), from FRED (`MORTGAGE30US`, `MORTGAGE15US`) |
| `sofr` | `ON` | The Secured Overnight Financing Rate, from the New York Fed (`nyfed-rates`), since April 2018 |
| `sofr-average` | `30D` `90D` `180D` | The averages of SOFR, since March 2020 |
| `sofr-index` | `""` | What $1 put in SOFR on April 2, 2018 has grown to, since March 2020 |
| `current-coupon-FNMA`, `-FHLMC`, `-FNMA-UMBS`, `-UMBS`, `-GNMA` | `30Y` `15Y` | The coupon at which a TBA is worth 100, worked out from the TBA prices (below). The agencies are those of FINRA's data: FNMA and FHLMC until 2019, FNMA-UMBS in 2019, UMBS since; GNMA has only the 30-year |

The key is `(date, instrument, term)`.

**The current coupon.** TBAs trade in coupons half a point apart, so the coupon at which a TBA is worth
100 is on the line between the coupon priced just under 100 and the one just over it. The prices are
the day's weighted average, of the settlement month with the most trades (the month being traded). FINRA
gives the coupons at the two ends of the range as buckets (`<= 3.0`, `> 5.5`), not one by one, so when par is
beyond the last coupon given alone (5.5 is under 100 and the `> 5.5` bucket over it), the line through the last two
coupons is carried on to 100, if that is within half a point. A day where it is further, or where there are
no two coupons half a point apart that trade, has no current coupon, so the series has gaps (the
UMBS 30-year has a value on about 1,360 of the roughly 1,800 days since the UMBS began). The SQL is `current-coupon-sql`,
in the library.

#### `(time-series conn instrument [term])`
One series, as a table of `date` and `value`, oldest first. `conn` is a connection (`with-sqlite`).

#### `(time-series-table conn series)`
Several series side by side, as a table with a row for each day any of them has a value and a column for each,
headed by the instrument and term (`"treasury-par 10Y"`), with `nan` where a series has no value that day.
`series` is a list of `(instrument term)`. Weekly and daily series line up by date.

```lisp
(define db (cloud-database creds))
(with-sqlite (conn db)
  (define rates (time-series-table conn '(("treasury-par" "10Y") ("current-coupon-UMBS" "30Y")
                                          ("freddie-mac-mortgage-rate" "30Y") ("sofr" "ON"))))
  (display-table (table-tail rates 5)))
```

### The database on Cloudflare

(In `lisp_cloud_database.py`; the Worker that keeps it is in `cloudflare/schwab-updater`, and its README
says how to set it up.) Six other databases are kept there too: [What is stored on Cloudflare](#what-is-stored-on-cloudflare), below, says
what is in each of them, and in this one, table by table. The database of market history is kept on Cloudflare, so that it is the same on every
computer, and is brought up to date every morning at 6 or 7, New York time, without a computer of yours having to
be on. The update has the market data that needs no sign-in (the TBA prices, the Treasury's par yields, SOFR,
Freddie Mac's mortgage rates, the current coupons), and the stocks' weekly and monthly prices, their dividends
and their returns over the last year (`stock_returns`, once a week), from Schwab, which needs a Schwab sign-in
at least once a week (on the Worker's page, from anywhere, or with [`schwab-login`](#schwab-your-accounts)). Everything in the sections above and below
that *reads* the database works on it, in place of the path of a file: `time-series`, `financial-data-summary`,
`industry-returns`, `periodic-returns`, `return-components`, `rate-changes`, `stock-dividend-history`, and a
query of your own.

The credentials file has two entries for it, which `set-database-key.sh` (in the Worker's folder) writes:

| Entry | What |
|---|---|
| `financial_database_url` | The Worker's address, `https://schwab-updater.your-name.workers.dev` |
| `financial_database_key` | The key to it (the Worker's secret `DATABASE_KEY`). It is never shown: not in an error message, and not when the database is printed |

```lisp
(define db (cloud-database creds))
(with-sqlite (conn db)
  (display-table (table-tail (time-series conn "treasury-par" "10Y") 3)))
(display-table (industry-returns db))
```

#### `(cloud-database creds)`
The database on Cloudflare, as a value to give where a database path goes: `sqlite-open`, `with-sqlite`, and the
first argument of the functions above. It reads the two entries of the credentials file `creds`, and does not
ask anything of Cloudflare until it is used.

#### `(use-cloud-database creds)`
Makes the database on Cloudflare the one that functions with a `:database` option (`comparable-companies`,
`compare-companies`) use when they are not given one. A file on your computer is used only if you give its path.
It returns the database, or `#f` (and changes nothing) if the credentials file does not name one, so it is safe
in `init.lsp`, where it is. (`compare-companies` also finds the database through the credentials file it is
given.)

#### `(cloud-database-tables database)`
What there is to ask about in any of the databases on Cloudflare (this one, `housing-database`, `insiders-database` and the others): a table with a
row for each column of each table, with its `table`, `column` and `type`.

#### `(cloud-database? x)`
`#t` for a database from `cloud-database`.

**How it behaves.** A query is sent to the Worker, which checks that it only reads (one `SELECT`, `WITH ... SELECT` or
`VALUES`, with no word that writes; the Worker's own tables, which hold the Schwab sign-in, are not served) and
runs it on the database, and the answer comes back a page at a time, which are put together here. A number
keeps its kind: a `REAL` that happens to be whole (`100.0`) is still a float, and an `INTEGER` an integer, as in a
file. Some functions that only read first make sure that their tables are there (`CREATE TABLE IF NOT EXISTS`); that
is skipped, since the Worker has them all. Anything that writes is an error that says so: `financial-data-update`,
`stock-prices-update`, `stock-returns-update`, `sqlite-write-table`; the Worker does that. A big answer (all of
`weekly_prices` is about 2 million rows) takes some seconds to half a minute to come, so ask for what you need. If the data
is brought up to date while the pages are coming, the answer is asked for again from the start; a request that fails in
a way that may pass is tried twice more (an error of kind `network` if it still fails, which `catch-error` with `:only (network)`
can catch). The answer reflects the last update, not the instant: the market data of yesterday is there from about 6 in
the morning, New York time.

### What is stored on Cloudflare

Eight databases are kept there. Each has a function that gives it as a value, to use where the path of a SQLite file goes. All of them use the same two entries of the
credentials file, `financial_database_url` and `financial_database_key` (above), so a computer that can read one can read them all, and nothing can be changed through them.

| Database | What | How far back | Brought up to date |
|---|---|---|---|
| `(cloud-database creds)` | [Market history](#market-history-cloud-database-creds): the stocks' prices, dividends, splits and returns, what analysts say of them, the stocks that no longer trade, and Treasury, SOFR and mortgage rates and prices | prices from December 2018, rates and mortgage bonds from the fall of 2016 | every morning |
| `(insiders-database creds)` | [Purchases of their own companies' shares](#insiders-purchases-insiders-database-creds) by officers, directors and large owners | January 2016 | every morning |
| `(screens-database creds)` | [The `company-screen` of each month](#the-screens-screens-database-creds-and-past-screens-database-creds), as it was that day | December 2026 | once a month |
| `(past-screens-database creds)` | The same for months gone by, as it would have been | January 2019 to December 2026 | never: it is finished |
| `(housing-database creds)` | [House prices](#house-prices-housing-database-creds), and forecasts of them, by state, metropolitan area and county | March 2000 | the 20th of each month |
| `(economy-database creds)` | [Jobs, pay and unemployment](#jobs-and-unemployment-economy-database-creds) by state and county | jobs from 2001, unemployment from 2000 | the 20th of each month |
| `(fed-database creds)` | [Bank holding companies' reports](#holding-companies-reports-fed-database-creds) to the Federal Reserve | March 2025 | by hand, when there is a new file |
| `(stores-database creds)` | [How many stores companies have in each state](#stores-by-state-stores-database-creds) | reports filed since 2005 | by hand, with `store-locations-update` |

The mornings' updates begin at 11:00 UTC, 6 or 7 in New York, and those of the 20th at 12:00 UTC. The updater's own page (the address in `financial_database_url`, opened in a browser) says how each
one went. How they work, and how to run one at once, is in `cloudflare/schwab-updater/README.md`. Beside the databases, a copy of the code on GitHub is saved on Cloudflare every day:
`cloudflare/git-backup/README.md` says how to get it back.

**To look around in one**, ask what tables it has, then ask it anything with SQL:

<!-- not run by the tests: it reads the databases on Cloudflare -->
```lisp
(display-table (cloud-database-tables (housing-database creds)))         ; each table, its columns and their types
(with-sqlite (conn (housing-database creds))
  (display-table (sqlite-query conn "SELECT * FROM places WHERE state = 'NJ' AND level = 'county' LIMIT 5")))
```

Often you needn't: most of what is there has functions that read it for you, named with each database below. In every table a day is text such as `2026-12-24`, and a month `2026-12`, so they sort and compare
as they should (`WHERE date >= '2026-01-01'`). What a source didn't say is NULL, which comes to Lisp as `nan` in a column of numbers.

#### Market history: `(cloud-database creds)`

Functions that read it: `time-series`, `time-series-table`, `industry-returns`, `periodic-returns`, `stock-dividend-history`, `comparable-companies`, `compare-companies` and `company-screen`.

| Table | A row for each | Columns |
|---|---|---|
| `ticker_industry` | stock that is followed, about 4,800 | `ticker`, and `industry`, one of 97. This list decides which stocks the updater asks about. The Canadian ones (`AC.TO`) have no prices |
| `weekly_prices` | stock and week, about 2 million | `period` is the Monday the week begins, and `close` the price at the week's end. Prices are adjusted for splits, but not for dividends. The stocks that no longer trade are here too, some from January 2018 |
| `monthly_prices` | stock and month | The same by month: `period` is the first of the month. The last two years or so |
| `stock_dividends` | stock | Today's: `annual_dividend`, what it pays in a year at its present rate; `payments_per_year`; `ex_date`, its latest or next ex-dividend date |
| `stock_dividend_history` | stock and ex-dividend date | The same, kept since November 24, 2026, with `payment`, the amount of one, and `first_seen` and `last_seen`, the days the updater first and last saw it |
| `stock_returns` | stock | Its return over a year, made again each week: `year_end`; `start_date`, `start_price`, `end_date` and `end_price`; `dividend`, for the year; `return`, a fraction (0.36 is 36%), with the dividend; `market_cap`, dollars; and `note`, why there is no return if there isn't |
| `stock_splits` | split the updater has dealt with: those since the fall of 2026, and some older ones, back to December 2023 | `date`; `numerator` and `denominator` (3 and 1 for 3 for 1; 1 and 20 for a reverse split); `asked`, the day the prices were last looked at; `settled`, 1 when it is dealt with; `result`, what was found, such as that Schwab missed the split and the prices were corrected here |
| `delisted_stocks` | stock that has stopped trading since 2018, about 1,750 | `cik`, its number at the SEC; `name`; `industry`, as in `ticker_industry`; `fmp_industry`, as Financial Modeling Prep has it; `sic`, the SEC's industry code; `last_day`, `last_close`; `ended`: `bought`, `bankrupt`, `renamed` or `other`; `value_at_end`, what a holder is taken to have got for a share: the last close, or 0 after a bankruptcy, or 70% of the last close for `other` |
| `analyst_estimates` | stock, day asked and fiscal year not yet over | `fiscal_year_end`; `eps_average`, `eps_low`, `eps_high`, estimates of earnings per share; `revenue_average`; `eps_analysts` and `revenue_analysts`, how many made them |
| `analyst_ratings` | stock and day asked | `firms` that rated it in the year before, and how many of them say `buy`, `hold`, `sell` or `other` |
| `price_targets` | stock and day asked | `consensus` (the average), `median`, `high` and `low` of the analysts' price targets, old ones too |
| `price_target_summaries` | stock and day asked | How many targets were set in the last month, quarter and year, and ever, and their average: `last_quarter_count`, `last_quarter_average`, and so on |
| `earnings_reports` | stock and report, three years of them and the next | `date`; `eps_actual`, `eps_estimated`, `revenue_actual`, `revenue_estimated`. The actual ones of a report still to come are NULL |
| `balance_sheets` | stock and quarter's end | `total_debt`, with the `lease_obligations` in it; `net_debt`; `cash_and_short_term_investments`; `total_assets`; `total_equity`; and `reported_currency`, which the amounts are in |
| `stock_profiles` | stock | `company_name`, `sector`, `industry` (FMP's, not that of `ticker_industry`), `exchange`, `country`, `ipo_date`, and `is_actively_trading`, 1 or 0 |
| `time_series` | day, instrument and term | Treasury yields, SOFR, mortgage rates and current coupons in `value`: the instruments are listed under [A database of market history](#a-database-of-market-history) |
| `tba_prices` | day, product, agency, settlement month and coupon | Prices and volumes of mortgage-backed securities to be announced: the columns are under `finra-tba-summary`, above |

The tables from `analyst_estimates` to `stock_profiles` are Financial Modeling Prep's, which is asked about each stock once in 28 days; `asked` is the day, so take a stock's latest. Those with a day asked in
the row keep every answer, so in time they show how opinion has changed. The rest are the updater's own notes: `weekly_prices_asked`, `monthly_prices_asked`, `fmp_asked` and `delisted_asked` say when
each stock or company was last asked about, and in `note` what was wrong, if something was. `update_runs` is the log of an updater that ran on a Mac until December 6, 2026.

<!-- not run by the tests: it reads the database on Cloudflare -->
```lisp
(with-sqlite (conn (cloud-database creds))
  ; a stock's last few weeks
  (display-table (sqlite-query conn "SELECT period, close FROM weekly_prices WHERE ticker = 'KO' ORDER BY period DESC LIMIT 5"))
  ; what became of the stocks that stopped trading, by year
  (display-table (sqlite-query conn "SELECT substr(last_day, 1, 4) AS year, ended, COUNT(*) AS stocks FROM delisted_stocks GROUP BY year, ended ORDER BY year, ended"))
  ; the oil companies whose analysts' targets of the last quarter are furthest above their price
  (display-table (sqlite-query conn "SELECT i.ticker, r.end_price, t.last_quarter_average AS target, ROUND(100 * (t.last_quarter_average / r.end_price - 1), 1) AS above
                                       FROM ticker_industry i JOIN stock_returns r ON r.ticker = i.ticker JOIN price_target_summaries t ON t.ticker = i.ticker
                                      WHERE i.industry = 'Petroleum (Producing)' AND t.last_quarter_count >= 3
                                        AND t.asked = (SELECT MAX(asked) FROM price_target_summaries WHERE ticker = i.ticker)
                                      ORDER BY above DESC LIMIT 10")))
```

#### Insiders' purchases: `(insiders-database creds)`

Functions that read it: [`insider-screen` and `insider-screen-backtest`](#insiders-database-creds). The table `insider_purchases` has a row for each purchase in the open market, about 340,000:

| Columns | What |
|---|---|
| `accession`, `line` | The SEC's number for the form, and which of its purchases this is, from 0 |
| `filed`, `traded` | The day the form was filed, and the day of the purchase. Nobody outside knew of it before `filed`, so a test of the past must go by that |
| `cik`, `company`, `ticker` | The company: its number at the SEC, its name, and its ticker, as the form has them |
| `insider_cik`, `insider`, `role`, `title` | Who bought: the first person on the form. `role` is `officer`, `director`, `ten-percent owner` or `other`, or several of them, with commas between |
| `owners` | Everyone the form is for (a fund and its manager, say), with `;` between them |
| `security`, `shares`, `price`, `owned_after` | What was bought, how many, at what price each, and how many the buyer had afterwards |
| `planned` | 1 if it was bought under a plan made in advance (a 10b5-1 plan), 0 if not |
| `footnotes` | What the form's notes say of it, such as that it was part of an offering |

`insider_quarters` and `insider_forms_read` are the updater's notes of what it has read.

<!-- not run by the tests: it reads the database on Cloudflare -->
```lisp
(with-sqlite (conn (insiders-database creds))       ; the largest purchases by officers and directors since the first of December, 2026
  (display-table (sqlite-query conn "SELECT filed, ticker, insider, title, ROUND(shares * price) AS dollars FROM insider_purchases
                                      WHERE filed >= '2026-12-01' AND (role LIKE '%officer%' OR role LIKE '%director%') ORDER BY dollars DESC LIMIT 10")))
```

#### The screens: `(screens-database creds)` and `(past-screens-database creds)`

Each screen is a table of its own, named by its day, such as `screen 2026-12-23`, with a row for each company and the columns that [`company-screen`](#screening-companies) gives. `saved-company-screens`
lists the days, `saved-company-screen` gives one, and `company-screen-results` says how the companies chosen from each did. The first database has what `company-screen` really said on the day. The
second was made in December 2026 from what was known on each past day, and what couldn't be known is empty:
see [Screens of days in the past](#screens-of-days-in-the-past-past-screens-database-creds). The market values in the second are worked out, not quoted.
Nineteen of twenty are within a factor of 2 of Financial Modeling Prep's. Where they differ greatly it is often FMP's that is wrong, but a few of these are
too: Mobileye (`MBLY`) in 2023 at a fifteenth of what it was worth, since the cover of its report counts only the shares that trade, and Harvard Bioscience
(`HBIO`) in 2019 and 2020 at ten times, since its prices then allow twice for a split.

<!-- not run by the tests: it reads the databases on Cloudflare -->
```lisp
(define past (past-screens-database creds))
(display-table (table-head (saved-company-screens past) 3))                              ; the first days there are
(define april-2020 (saved-company-screen past (date 2020 4 1)))
(display-table (table-select (table-where april-2020 "ticker" "KO") '("ticker" "name" "price" "market cap ($M)" "value rank")))
```

#### House prices: `(housing-database creds)`

Functions that read it: [`house-price-appreciation`, `expected-house-price-appreciation` and `bank-house-prices`](#house-prices).

| Table | A row for each | Columns |
|---|---|---|
| `places` | place | `place_id`, Zillow's number for it; `level`: `us`, `state`, `metro` or `county`; `name`; `state`, two letters; `fips`, the Census's code of a state or county; `metro_id`, the `place_id` of the metropolitan area a county is in |
| `house_prices` | place and month | `value`, what the typical home is worth, in dollars (Zillow's Home Value Index, seasonally adjusted) |
| `house_price_forecasts` | place, month it was made and months ahead | `base_month`; `months`, 1, 3 or 12; `percent`, how much Zillow expects prices to change by then. Only the United States and metropolitan areas have them |

<!-- not run by the tests: it reads the database on Cloudflare -->
```lisp
(with-sqlite (conn (housing-database creds))         ; the counties of New Jersey, by how much prices have risen in five years
  (display-table (sqlite-query conn "SELECT p.name, new.value, ROUND(100 * (new.value / old.value - 1), 1) AS percent
                                       FROM places p JOIN house_prices new ON new.place_id = p.place_id AND new.month = '2026-11'
                                                     JOIN house_prices old ON old.place_id = p.place_id AND old.month = '2021-11'
                                      WHERE p.level = 'county' AND p.state = 'NJ' ORDER BY percent DESC LIMIT 5")))
```

#### Jobs and unemployment: `(economy-database creds)`

Functions that read it: [`local-jobs`, `local-unemployment` and `bank-local-economy`](#jobs-and-unemployment).

| Table | A row for each | Columns |
|---|---|---|
| `places` | place | `area`: `US000`, a state's two digits and `000` (`34000`), or a county's five-digit Census code (`34003`); `level`: `us`, `state` or `county`; `name`; `state`, two letters |
| `jobs` | place and quarter | `month`, the quarter's last; `jobs`, the average of its three months, counted where people work; `weekly_wage`, the average pay in dollars a week; `establishments`, the places of work |
| `labor` | place and month | `employed` and `unemployed`, the people who live there who are. The unemployment rate is `unemployed / (employed + unemployed)`. Not seasonally adjusted |

<!-- not run by the tests: it reads the database on Cloudflare -->
```lisp
(with-sqlite (conn (economy-database creds))         ; the states with the highest unemployment in October 2026
  (display-table (sqlite-query conn "SELECT p.name, ROUND(100 * l.unemployed / (l.employed + l.unemployed), 1) AS rate
                                       FROM labor l JOIN places p ON p.area = l.area WHERE p.level = 'state' AND l.month = '2026-10' ORDER BY rate DESC LIMIT 5")))
```

#### Holding companies' reports: `(fed-database creds)`

Functions that read it: `compare-companies` and `small-bank-screen` (see
[Holding companies' reports to the Federal Reserve](#holding-companies-reports-to-the-federal-reserve), which has an example). The one table, `filings`, has a row for each holding company and report: `rssd`, the
Fed's number of the company; `date`, the day the report is of; `name`; and `items`, every value of the report as JSON, by the Fed's code for it, in thousands of dollars.
`json_extract(items, '$.BHCK4340')` is the net income of the year to date. The small companies, which are most of them, report only as of June and December.

#### Stores by state: `(stores-database creds)`

Functions that read it: [`store-backtest`](#do-they-foretell-how-chains-of-stores-do). It has the places (stores, restaurants, hospitals, warehouses) that about 700 companies
said they had in each state, in the 10-Ks they filed from 2005 to December 2026.

| Table | A row for each | Columns |
|---|---|---|
| `companies` | company that was looked at | `cik`, its number at the SEC; `ticker`; `name`; `industry`; `delisted`, 1 if its stock had stopped trading |
| `filings` | 10-K | `cik`; `filed`, the day; `report_date`, the last day of the company's year; `url`; `kind`, where the numbers were (`table` or `list`); `counts`, what is counted, a word found near the table (`store`); `checked`, 1 if the states add up to the table's own total, 0 if they don't, NULL if it has none; `states`, the numbers, as JSON (`{"TX": 269, "NM": 33}`); `note`, what went wrong, if the 10-K couldn't be read |

Seven of ten 10-Ks have no such table: their `kind`, `counts`, `checked` and `states` are NULL.

<!-- not run by the tests: it reads the database on Cloudflare -->
```lisp
(with-sqlite (conn (stores-database creds))         ; Tractor Supply's stores in Texas, as each of the last five years' reports says
  (display-table (sqlite-query conn "SELECT f.report_date, json_extract(f.states, '$.TX') AS texas
                                       FROM filings f JOIN companies c ON c.cik = f.cik
                                      WHERE c.ticker = 'TSCO' AND f.states IS NOT NULL ORDER BY f.filed DESC LIMIT 5")))
```

#### If a database is damaged

Cloudflare keeps the last 30 days of every database, and can put one back as it was at any minute of them. The steps are under "If a database is damaged" in
`cloudflare/schwab-updater/README.md`, with what can be loaded again from its source and what can't.

What can't (the screens of each month, what analysts said on past days, the forecasts of house prices, the mortgage bonds' prices of more than ten years ago), and what would take hours (the past screens, the stores by state), is copied
on the 5th of each month into Cloudflare's file storage, and the copies are kept. In `cloudflare/schwab-updater`, `python3 load-copy.py` lists them, and puts one back:
"The monthly copies" in the same README says how.

### Do industries separate returns?

(In `lib/industry_returns.lsp`.) Stocks are put in industries on the idea that those in
one industry move together. Is that so? These functions take the table `ticker_industry`
(columns `ticker` and `industry`) in the database `financial_data.db`, get each stock's
return over the last year from Schwab, and compare how far apart stocks are *within* an
industry with how far apart the industries are *from each other*.

```lisp
(define db (cloud-database creds))       ; the database on Cloudflare, where stock_returns is made again every week
(display-table (industry-returns db))    ; each industry's return
(display-table (industry-variation db))  ; within against between
```

A stock's return is what its price gained over the year, plus its dividend, as a fraction
of the price it started at: `(end price - start price + dividend) / start price`. The prices
are the closes of the first and last days Schwab has in the year. The dividend is Schwab's
`dividendAmount`, which is what the stock pays in a year *at its current rate*; Schwab's
price history has no dividends in it, so a company that raised, cut, began or stopped its
dividend in the year is only approximated. The weights are Schwab's `marketCap`, which is
today's.

#### `(stock-returns-update creds "path/to/financial_data.db" [:end-date d])`
(The database on Cloudflare has this done every week, for the year ending on the last day of the last whole
week; this is for a file of your own.) Asks Schwab for the market cap and dividend of the stocks (400 to a request), and for each
stock's prices for the year ending `:end-date` (today), and keeps them in the table
`stock_returns`: `ticker`, `year_end`, `start_date`, `end_date`, `start_price`, `end_price`,
`dividend`, `market_cap`, `return` and `note`. A stock Schwab has no prices for (a delisted
one, or a ticker it spells differently) has no return and a `note` that says why. Each stock
is saved as it is done, and a second call, for the same `:end-date`, skips those it has, so a
run that is stopped (or that finds the Schwab sign-in has run out: `(schwab-login creds)`)
carries on where it left off. It returns a table of how many stocks have a return, and how many
do not, by reason. It only reads from Schwab.

#### `(industry-returns "path/to/financial_data.db")`
A table with a row for each industry, largest first by market cap: `stocks` in it,
`market-cap`, `weighted-return` (the industry's return, each stock weighted by its market cap),
`average-return` (the plain average of the stocks' returns) and `stdev-of-returns` (how far apart
the stocks in it are). Stocks without a return or a market cap are left out.

#### `(industry-variation "path/to/financial_data.db")`
How well the industries separate returns. A table with a row for each measure, and a column
for weighting every stock equally and one for weighting by market cap:

| Measure | What |
|---|---|
| `stdev-of-all-returns` | How far a stock's return is from the average of all stocks', typically |
| `stdev-within-industries` | How far it is from the average of its own industry, typically |
| `stdev-between-industries` | How far its industry's average is from the average of all, typically |
| `share-explained-by-industry` | The between-industries variation as a share of the total (R-squared): 0 if knowing the industry tells you nothing, 1 if every stock in an industry had the same return |
| `share-by-chance` | What that share would be if the stocks were put into the industries at random: the industries less 1, over the stocks less 1. It is above 0 because the average of a few stocks moves with them. Equal weights only |
| `stocks`, `industries` | How many of each |

A stock's distance from the average of all splits into its industry's distance from the average
plus its own distance from its industry, and the squares add up:
`stdev-within² + stdev-between² = stdev-of-all²`. If `share-explained-by-industry` is not much above
`share-by-chance`, the industries are not separating returns.

#### Weekly returns, and the patterns that explain them

The same file has a second look at the stocks: three years of weekly returns (or, with
`:frequency "monthly"`, two years of monthly ones), and their principal components, the few patterns of
moving together that explain much of how all the stocks' returns went up and down.

```lisp
(stock-prices-update creds db)                ; slow, once: about an hour and a half
(define components (return-components db))
(display-table (cdr (assoc "variance" components)))
(display-table (cdr (assoc "industries" components)))
```

Each function takes `:frequency`, `"weekly"` (the default) or `"monthly"`, and `:years`, how far back (3
for weekly, 2 for monthly). A period is named by its first day: the Monday of a week, as Schwab dates its
weekly prices, or the first of a month. Only whole periods are used, and the Canadian stocks (tickers ending
`.TO`) are left out.

A period's return is `(its close - the last period's close + the dividends with an ex-date in it) / the last
period's close`. The dividend is the current one, the same number of dollars each time: Schwab's
`dividendAmount` (a year's dividends at the current rate) over `dividendFreq` (payments a year: 4 for most,
12 for some, 2 for some foreign companies). The ex-dates, the days the price falls by the dividend, are
Schwab's `dividendDate` (the latest or the next) and the same day of the month every 12 / `dividendFreq`
months before and after it, which only approximates the real ones: they move about by a few days, and a
company that changed its dividend paid other amounts. A stock with a dividend but no ex-date, or a number of
payments that doesn't divide the year into whole months, gets its dividend spread evenly (a 52nd a week).

Where the history of dividends (`stock-dividend-history`, below) has a stock, its own record is used
instead, for the periods it knows about: from the period of the stock's first recorded ex-date to the period
of the last day the history saw the stock. In those, a period's dividend is the payments recorded with an
ex-date in it, at the amounts paid, and none if there are none. Before and after them, the dividend is
worked out from today's, as above. The history began on November 24, 2026, so for now it changes only the
latest weeks; as it grows, more of the returns use real payments. It is only as complete as its updates
were regular: the daily job runs `stock-dividends-update` each week, which sees every payment, but if the
updates stopped for longer than the time between two payments, a payment missed counts as none.

**Why weekly.** Twenty-four monthly returns are few: a correlation measured from 24 numbers is uncertain by
about 0.2, and there can be no more than 23 components. Three years of weeks give 156 returns. Daily returns
would give more still, but a small stock that trades rarely has a closing price that is often stale, which
makes it seem to move with nothing; a week is long enough for that to wash out.

#### `(stock-dividends-update creds "path/to/financial_data.db")`
Schwab's dividend facts for every stock but the Canadian ones, kept in the table `stock_dividends`
(`ticker`, `annual_dividend`, `payments_per_year`, `ex_date`) in place of what it had: a few requests,
400 stocks at a time. That table is a picture of today's dividends, a row for each stock: each call
replaces the last. It asks for every stock before it deletes anything, so a call that fails (the sign-in has
run out) leaves the table as it was. Each call also adds today's picture to `stock_dividend_history`, the
history of dividends, a row for each stock and ex-date (below). `stock-prices-update` calls it first. Returns how many stocks it has, and how many
pay a dividend.

#### `(stock-dividend-history "path/to/financial_data.db" [ticker])`
The dividends seen so far, for one stock or all: a table of `ticker`, `ex_date`, `payment`, `annual_dividend`,
`payments_per_year`, `first_seen` and `last_seen`, in order of ticker and ex-date. Schwab gives only a stock's
latest (or next) ex-date, so the history grows one payment at a time, from the day it began (November 24,
2026); a stock that pays four times a year gets four rows a year. `payment` is the annual dividend over the
payments a year. `first_seen` and `last_seen` are the days `stock-dividends-update` first and last saw it;
if Schwab revises the amount for an ex-date it has already given, the row takes the new one. A stock that pays
nothing, or has no ex-date, has no rows. `stock-prices-update` brings the dividends up to date too, so running
it each week is often enough to see every payment.

#### `(stock-prices-update creds "path/to/financial_data.db" [:frequency f :years n :end-date d])`
Each stock's closes at the end of each week (or month) for the last `:years`, from Schwab, kept in the
table `weekly_prices` (or `monthly_prices`): `ticker`, `period`, `close`. It brings the dividends up to date
first. The last period is the one before the period of `:end-date` (today). Like `stock-returns-update`, it
keeps going from where it stopped when it is called again, and it notes the stocks Schwab has no prices for
(in `weekly_prices_asked`). An error that would happen for every stock, a sign-in that has run out or Schwab
not answering, stops it instead. It returns how many stocks have every period, how many some, and how many
none, by reason.

#### `(stock-prices-last-whole-period frequency day)`
The first day of the last whole week (its Monday) or month (`frequency` `"weekly"` or `"monthly"`) before the
one `day` is in: the last period `stock-prices-update` asks for on that day.

#### `(stock-prices-asked-through conn frequency)`
With a connection to the database, the last period that every stock has been asked for: the earliest of the
stocks' last periods in `weekly_prices_asked` (or `monthly_prices_asked`), or `'()` if a stock has not been
asked for at all. `financial-data-behind` compares it with `stock-prices-last-whole-period`.

#### `(periodic-returns "path/to/financial_data.db" [:frequency f :years n])`
A table with a `period` column and a column of returns for each stock that has a return in every one of the
periods, named by its ticker.

#### `(return-components "path/to/financial_data.db" [:frequency f :years n :count k :standardize b :rotate "varimax" :weights w])`
The principal components (`principal-components`, under [Portfolios](#portfolios)) of the returns: the
`:count` (5) patterns that explain the most. With `:standardize #t` (the default) the stocks' returns are
first put on one scale, so that a small stock whose price jumps around does not decide the patterns. With `:weights
"market-cap"` each stock counts in proportion to its market cap (from `stock_returns`), as in an index fund,
so the components are the big companies'; with `"equal"` (the default) every stock counts the same, and the
thousands of small companies shape them. A list
of four tables, read with `(cdr (assoc "stocks" components))`:

| Table | Columns |
|---|---|
| `"components"` | `component` (`pc1`, ...), `variance-share` (the share of all the stocks' variation it explains), `cumulative-share`, `share-if-unrelated`, `correlation-with-market`, `industry-share`, `industry-share-by-chance`, `best-industry`, `best-industry-correlation` and `label` (below) |
| `"stocks"` | `ticker`, `industry`, `market_cap`, `pc1` ... (the correlation of the stock's returns with each component, from -1 to 1) and `explained` (the share of its variation the components explain: the correlations' squares added up) |
| `"industries"` | `industry`, `stocks`, and the average of its stocks' `pc1` ... and `explained`; largest first |
| `"periods"` | `period`, `pc1` ... (each component's value that week or month) and `market-return` (all the stocks' return, weighted by market cap) |

`share-if-unrelated` is what each component would explain if the stocks moved independently of each other:
1 over the periods less 1 (with 156 weeks, under 1%). A component well above it is a real pattern.
`correlation-with-market` says whether a component is the whole market moving (the first usually is).

Whether a component is an industry: `industry-share` is how much of the difference between the stocks in how
closely they move with it (their correlations with it) the industries explain, measured as `industry-variation`
measures returns, and `industry-share-by-chance` what that would be if the stocks were put in industries at random.
`best-industry` is the one industry most associated with the component, and `best-industry-correlation` the
correlation between being in that industry (1 or 0) and the stock's correlation with the component: near 1, the
component is that industry. `label` names the two industries (of 10 stocks or more) whose stocks move most with
the component, "vs" the two that move least or against it, which is how to say what a component is: "Bank,
R.E.I.T. vs Computer Software, Biotechnology" is something that moves banks and software in opposite directions,
such as interest rates. Rotation (`:rotate "varimax"`) usually makes the labels clearer: the market is then spread
over the components rather than being the first of them.

#### `(stock-components components [:top n])`
Each stock's most important components, from what `return-components` returned: a table with `:top` (3) rows for
each stock, its components in order of the share of its variation they explain, and two more rows, the share the
other components explain and the share none of them do (`"its own"`). The columns are `ticker`, `industry`, `rank`,
`component`, `label` (the component's), `correlation` (of the stock's returns with the component: below 0, it moves
against it) and `share` (of the stock's variation: the correlation squared). A stock's shares add up to 1.

```lisp
(define components (return-components db :count 8 :rotate "varimax"))
(define mine (stock-components components))
(display-table (table-where mine "ticker" "JPM"))
```

#### How other things go with the components

Bonds, oil, currencies, gold and crops are not in the stocks' components, but they can be compared with them: a
component that moves with Treasury notes is probably interest rates, one that moves with oil is probably energy.

```lisp
(define others (table-join (other-returns creds '("IEF" "USO" "FXE" "GLD" "SOYB"))
                           (rate-changes db "treasury-par" "10Y") "period"))
(display-table (components-and-others components others))
```

#### `(other-returns creds symbols [:frequency f :years n :end-date d])`
A table of `period` and a column for each symbol: its price return in each whole week (or month) of the last
`:years`, from Schwab, the same periods as the stocks'. Exchange-traded funds stand in for things that aren't
stocks: IEF holds 7- to 10-year Treasury notes, USO crude oil futures, FXE euros, GLD gold, SOYB soybean futures.
They are price changes alone (a fund's distributions are left out); a fund of futures also loses a little, slowly,
each time it replaces the futures that are about to run out, which hardly matters week to week.

#### `(rate-changes "path/to/financial_data.db" instrument term [:frequency f])`
A table of `period` and the change in a rate of the `time_series` table (see [A database of market
history](#a-database-of-market-history)), such as `"treasury-par" "10Y"`, from the last day it has in one week (or
month) to the last day in the next, in percentage points. The column is named for the rate, with `" change"`
after: `"treasury-par 10Y change"`. When the yield goes up, a note's price goes down, so it goes with the
components the other way from IEF.

#### `(components-and-others components others)`
How each column of `others` (a table with a `period` column, as `other-returns` and `rate-changes` make, joined as
you like) goes with the components `return-components` found: a row for each column, with its correlation with each
component (`pc1`, ...), `explained` (the share of its variation the components explain together: as they are
unrelated to each other, the correlations' squares added up) and `periods` (how many of the components' periods it
has; it is compared over those).

### Alpha Vantage (dividends, prices, analysts' estimates)

(In `lisp_alpha_vantage.py`.) The dividends a stock has paid, its latest
price, and what analysts expect it to earn, from Alpha Vantage
(https://www.alphavantage.co), a market-data site with a free tier.
Schwab's API gives only a stock's latest dividend, not its history.

It needs a free API key (https://www.alphavantage.co/support/#api-key), as
the `"alpha_vantage_api_key"` entry of the credentials file. A free key is
limited to 25 requests a day, and to one a second, so each download is
kept for 12 hours, as the other data functions' are (`(http-clear-cache)`
deletes them). An answer that says a limit has been passed is not kept.

#### `(alpha-vantage-dividends creds symbol)`
A stock's or ETF's dividends: a table with a row for each, oldest first,
of its `ex-date` (the first day its shares trade without the dividend),
`declaration-date`, `record-date`, `payment-date`, and `amount` per share.
A date Alpha Vantage doesn't have, as for the oldest dividends, is `'()`.
A share class is written `"BRK-B"` or, as Schwab writes it, `"BRK/B"`. A
stock that has paid no dividends (or one Alpha Vantage doesn't know) has a
table with no rows.

```lisp
(define dividends (alpha-vantage-dividends creds "SPY"))
(display-table (table-tail dividends 3))
; ex-date     declaration-date  record-date  payment-date    amount
; ----------  ----------------  -----------  ------------  --------
; 2026-03-20  2026-01-02        2026-03-20   2026-04-30    1.796999
; 2026-06-18  2026-01-02        2026-06-18   2026-07-31    1.903516
; 2026-09-18  2026-01-02        2026-09-18   2026-10-30    1.888834
```

`daily-returns` takes this table as its `:dividends`: see Part 4 of [lisp_paths_manual.md](lisp_paths_manual.md).

#### `(alpha-vantage-price creds symbol)`
The stock's latest price, a number: during the trading day the price now
(a few minutes late, with a free key), after it the day's close. A price is
kept for an hour, not 12. `compare-companies` uses it for `:prices #t`.

#### `(alpha-vantage-estimates creds symbol)`
What analysts expect the company to earn: a table with a row for each
fiscal quarter and year, the coming ones and those already reported, oldest
first, of `period-end`, `horizon` (`"fiscal quarter"` or `"fiscal year"`),
`eps` (the average of the analysts' estimates of earnings per share),
`eps-low`, `eps-high`, `eps-analysts` (how many), `eps-7-days-ago`,
`eps-30-days-ago`, `eps-90-days-ago` (what the average was then),
`eps-revision-30-days` (the change since 30 days ago, as a fraction),
`raised-30-days` and `lowered-30-days` (how many analysts raised or cut
theirs), and `revenue`, `revenue-low`, `revenue-high` (in millions) and
`revenue-analysts`. **Revisions** are the signal: estimates being raised
tend to go on being raised, and a stock with them tends to do better than
one whose estimates are cut. The coming year's `revenue` is also a check on
a forecast of `three-statement-model`: a forecast far from what analysts
expect needs a reason.

```lisp
(define estimates (alpha-vantage-estimates creds "AAPL"))
(display-table (table-where estimates "horizon" "fiscal year"))
```

### Financial Modeling Prep (dividends, prices, earnings, price targets, profiles)

(In `lisp_fmp.py`.) Financial Modeling Prep (FMP, https://site.financialmodelingprep.com) has, for nearly every stock that trades in
the US (small ones over the counter too), what analysts estimate and how they rate it, its earnings reports and price targets, its
statements, prices and dividends, and its sector and industry. It needs a key from a paid plan (the free one has only a few large
companies), as the `"fmp_api_key"` entry of the credentials file. The plan allows 300 requests a minute and 20 GB a month; each answer is
kept for a day (prices for an hour), as the other data functions' are (`(http-clear-cache)` deletes them).

Two ways it is used: the updater on Cloudflare asks it about every stock in the database once every 28 days, a share each day, and
`company-screen` shows what it got (see "Screening companies"); and these functions ask it about one stock, now. A share class is
written `"BRK.B"`, `"BRK/B"` or `"BRK-B"`. Something the plan doesn't cover is an error that says so.

#### `(fmp-dividends creds symbol)`
The dividends a stock has paid: a table with a row for each, oldest first, of `ex-date`, `declaration-date`, `record-date`,
`payment-date`, and `amount` per share: the same as `alpha-vantage-dividends`, with no limit a day.

#### `(dividend-history creds symbol)`
The same table, from FMP if the credentials file has an `"fmp_api_key"`, or else from Alpha Vantage (`alpha-vantage-dividends`, 25
requests a day). The option libraries (`option-methods`, `check-option-prices`) use it.

#### `(fmp-prices creds symbol [:from date :to date])`
The stock's prices each trading day: a table of `date`, `open`, `high`, `low`, `close`, and `volume`, oldest first; the last year, or
from `:from` to `:to` (dates, or `"YYYY-MM-DD"`). The prices are as they traded (adjusted for splits, not for dividends). It has the
small stocks traded over the counter too.

#### `(fmp-earnings creds symbol)`
The stock's earnings reports, past and to come, oldest first: `date`, `eps-actual` (the earnings per share reported), `eps-estimated`
(what analysts had estimated), `revenue-actual`, and `revenue-estimated`. The next report has its estimates and NaN for what is reported.
After a report well above or below the estimate, a stock's price has tended to keep drifting the same way for weeks.

#### `(fmp-price-target creds symbol)`
The price analysts expect the stock to reach (in a year, mostly): a hash table of `"recent"` (the average of the targets set in the last
quarter, or if none were, in the last year), `"recent count"` (how many that is), `"recent from"` (`"last quarter"` or `"last year"`), and
`"consensus"` (FMP's average of all of them), `"median"`, `"high"`, and `"low"`; each `'()` if no analyst has given one. The consensus has
targets of all ages in it: after a fall in the price it can be far above anything set since. Blue Bird's consensus was $80.40 while the two
targets set in the last quarter averaged $64.50, and a stock with one target, set months ago, has just that.

#### `(fmp-profile creds symbol)`
What FMP knows of the company: a hash table of `"name"`, `"sector"`, `"industry"`, `"exchange"`, `"country"`, `"ipo date"`,
`"employees"`, `"website"`, and `"description"`. FMP's sectors and industries are its own (`"Banks - Regional"`), not the database's.

<!-- not run by the tests: it needs FMP -->
```lisp
(define profile (fmp-profile creds "SFM"))
(hash-table-ref profile "industry")                ; "Grocery Stores"
(hash-table-ref (fmp-price-target creds "SFM") "recent")
(display-table (table-tail (fmp-earnings creds "SFM") 4))
```

### A parser framework

`lib/parser.lsp` reads text in a small language -- a query language, a
calculator, a configuration file, a data format -- by a **table of rules**,
instead of a function for each part of the grammar. The text is cut into
tokens with regular expressions, and the rules say what the tokens make.
It is no more powerful than recursive descent: a rule that has to guess
which way to go tries one way, and if that fails tries the next. The SQL
interpreter in `examples/sql.lsp` is read by it, and the library is meant to be
read, too; [the example programs](lisp_example_programs.md#a-language-from-a-table-the-parser-framework)
explain how it works and what to learn from it.

```lisp
(load "parser.lsp")

(define-grammar calculator
  (token skip   "\\s+")                              ; spaces: read, and thrown away
  (token number "\\d+(?:\\.\\d+)?"  string->number)  ; the text is made a number
  (token symbol "[-+*/()]")

  (rule expression ((chain term ("+" . +) ("-" . -))))
  (rule term       ((chain factor ("*" . *) ("/" . /))))
  (rule factor     (number))
  (rule factor     ("(" expression ")")))

(grammar-parse calculator "2 + 3 * (4 - 1)")         ; the tree (+ 2 (* 3 (- 4 1)))
(eval (grammar-parse calculator "2 + 3 * (4 - 1)"))  ; 11
```

`define-grammar` is a macro, so load the library by hand (it isn't one of the
autoloaded ones); `make-grammar` makes the same grammar from a list of rows, for
a grammar a program builds. `(grammar-parse grammar text [:start rule])` returns
the value of the text, or signals an error that says what was expected where.
`(grammar-tokens grammar text)` shows how the text was cut up, as a list of
`(kind text)`, to see what the token rows make of it.

**Token rows**, `(token kind regular-expression [function])`. At each place in the
text the regular expressions are tried in the order of the rows, and the first
that matches takes its piece (not the longest, so `<=` goes before `<`, and
keywords before names). The token's value is the text, or what the function makes
of it. A token of kind `skip` is read and thrown away. A character no row matches is a
token of kind `unknown`, which no rule accepts, so it's an error where it is. The
expressions can't capture groups (use `(?:...)`) or begin with a flag such as `(?i)`
(write `(?i:...)` around what it applies to); the grammar says so when it's made.

**Rule rows**, `(rule name (item ...) [action])`. Several rows with the same name are
alternatives, tried in the order written; the first whose items all match is the
rule's value. An item is:

| Item | Matches | Its value |
|---|---|---|
| `"text"` | a token with that text | none |
| `kind` | a token of that kind (a name from a token row) | the token's value |
| `name` | the rule of that name | what the rule makes |
| `end` | only the end of the text | none |
| `(opt item ...)` | the items, or nothing | their value, or `'()` |
| `(flag item ...)` | the items, or nothing | `#t` or `#f` |
| `(star item ...)`, `(plus item ...)` | the items again and again (`plus`: at least once) | the list of their values |
| `(sep-by sep item ...)` | the items one or more times with `sep` between | the list of their values |
| `(or item ...)` | the first of the items that matches | its value |
| `(one-of "a" "b")` | one of these texts | the text as written in the rule |
| `(seq item ...)` | the items in a row | their value |
| `(drop item ...)` | the items | none |
| `(not item ...)` | succeeds, reading nothing, if the items do not match | none |
| `(chain operand ("+" . add) ...)` | an operand, and more of them each after an operator, grouped from the left | `(add left right)`, or the procedure's value |

The value of several items together (the items of a rule, or inside an `opt`,
`star`, and so on) is the value of the one that has a value, or the list of the
values of several, or `#t` if none has one. A rule's **action** is a procedure called
with the value of each item of the row that has one; what it returns is the rule's
value. With no action the value is that of the items together. `(node-builder 'x)`
makes the action that returns `(x value ...)`, for a tree. A `chain` operator's node is
a symbol, which makes the tree `(node left right)` (so `("+" . +)` makes Lisp that
`eval` can run), or, in a grammar made by `make-grammar`, a procedure.

Other rows: `(option ignore-case #t)` (the texts in rules match in any case, and a
message shows them in capitals), `(option start name)`, `(option error-prefix "sql:")`,
`(option end-name "the end of the statement")`, and `(describe name "a number")`, which
says what a rule or kind of token is called in a message.

**When the text doesn't fit** the error says what could have come next at the furthest
place the text was read to, and what was there:
`sql: expected ; or the end of the statement but found t3 (at character 19)`. Parts that
are optional aren't listed while something else was required, and a rule with a
`describe` is named by it instead of by each thing it tried.

How it works: the rules are tried in order at each place in the tokens, and what each rule
found at each place is remembered. A rule that is tried again at a place -- as it is when
an alternative that went some way fails and the next one starts the same way -- costs
nothing, so the time is in proportion to the length of the text, however many alternatives
begin alike. (This is the "packrat" method, and the grammars it reads, "parsing expression
grammars".) A rule that begins with itself, as `sum = sum "+" product`, would never stop,
and the error says so: write it as a `chain`, `star`, or `sep-by`.

## Reporting
### Google Sheets

(In `lisp_google.py`.) Tables, sent out to a new spreadsheet in your own
Google Drive: one tab for each table, with each column's numbers laid out
the way `display-table` lays them out. It's the way to hand a result to
someone who works in a spreadsheet, or to look at many tables at once --
all of `stratify-all`'s, say.

```lisp
(define strata (stratify-all loans '(("fico" (equal-count 5)) ("state" each)) '(("rate" weighted-mean)) :weight "balance"))
(apply google-sheet creds "Loan strata"
       '(("count" ",d") ("percent" ".1%") ("total_balance" ",.0f") ("rate" ".3f"))
       strata)
; => "https://docs.google.com/spreadsheets/d/.../edit"
```

**Setting it up** takes about ten minutes, once. Google asks every program
that uses a Google account to be registered:

1. In the Google Cloud console (https://console.cloud.google.com), make a
   project -- "morris-lisp", say -- and, under "APIs & Services", turn on
   the **Google Sheets API**.
2. Set up the project's **OAuth consent screen** (now called "Google Auth
   Platform"): an app name, your email address, the audience "External",
   and yourself as a test user. For the data access ("scopes"), add
   `https://www.googleapis.com/auth/drive.file`. That's the one permission
   the program asks for: to see and change *the files it made itself*, and
   none of your others.
3. Under "Credentials", make an **OAuth client ID**, of the type "Desktop
   app". Google shows its client ID and client secret. (For a desktop app,
   the secret isn't one in the usual sense, but it stays in the credentials
   file with the others.)
4. Put them in the credentials file:

   ```
   "google_client_id": "....apps.googleusercontent.com",
   "google_client_secret": "..."
   ```

5. A project whose consent screen is in "Testing" signs you out after a
   week. To stay signed in, publish the app ("In production") on the same
   screen: `drive.file` isn't one of the scopes Google calls "sensitive", so
   an app that asks only for it, and that only you use, shouldn't need
   Google's review.

The wording of Google's console changes from time to time; those are the
four things it asks for.

**Signing in.** `(google-login creds)` opens Google's sign-in page in your
browser, where you sign in as you would to Gmail and approve the program.
(Google may say it hasn't verified the app; it's yours, so continue.)
Google then sends the browser back to a port on your own computer, which
the program is listening at, with a code in the address; it trades the
code for the tokens, and the browser shows a page saying you can close it.
Your password never reaches the program. The tokens are kept in
`google_tokens.json`, next to the credentials file, readable only by you;
the access token lasts an hour and is renewed as needed. It works from
a notebook or the console. If you aren't signed in,
`google-sheet` says so. (Schwab's sign-in shows its page in a small
window of its own; Google doesn't allow that, which is why this one uses
your browser.)

#### `(google-login creds)`
Sign in, as above. Returns `#t`.

#### `(google-sheet creds title formats table ... [:names names])`
Makes a new spreadsheet called `title`, in the Drive of whoever signed in,
with a tab for each `table`, and returns its address, as a string. Nothing
is shared with anyone: the spreadsheet is yours, to share from Google.

`formats` is a list, in the form `display-table` takes -- `'(("balance"
",.2f") ("rate" ".3%"))` -- for the columns' number formats, or `'()` for
none. A column that isn't in the list is written as it is. A column whose
format is `hide`, or that is *just* `(column-name)`, is left out. So a
list can say which columns to leave out, with no format for the rest:

```lisp
(google-sheet creds "Strata" '(("percent" ".1%") ("total_balance")) strata)
```

writes every column of every table but `total_balance`, with `percent`
as a percentage. A format for a column a table doesn't have isn't used,
so one list can serve all the tables, as for `display-table`.

Each tab has a bold heading row, which stays at the top as you scroll,
and a row for each row of the table, with the columns as wide as their
contents. A tab is named for its table's first column -- for a
`stratify-all` table, the column it was stratified by -- with a number
added to the second of two tabs with the same name (`state`, `state 2`).
`:names` gives them instead, a list of strings, one for each table:

```lisp
(google-sheet creds "Strata" '() by-fico by-state :names '("By FICO" "By state"))
```

What is written:

- **Numbers are numbers**, not text, so the sheet can add them up. A
  missing number (NaN) is an empty cell.
- **Dates are dates**, shown as `2025-06-30`, whatever the format says.
- **Text is text** -- never a formula: a name that begins with `=` or `+`
  stays as typed.
- The formats are display-table's, as a spreadsheet writes them. The ones
  that can be: `f` (decimals: `".2f"` is `0.00`), `d` (a whole number),
  `%` (a percentage: `".1%"` is `0.0%`, as for `format`), and `e` (powers
  of 10), each with `,` for commas (`",.2f"` is `#,##0.00`), `+` to always
  show the sign, and `.N` for the number of decimals; and `,` alone, which
  is a whole number with commas. A spec that only lays out text -- `">12"`,
  `"<20"` -- is ignored, since a sheet has its own column widths. One a
  spreadsheet has no equivalent of -- `g`, `x`, `b` -- is an error, naming
  the column. A number format is for a column of numbers; a text column
  with one is an error too, as it is in `display-table`.
- The values are the table's, to the digits they are stored in: a number
  that `display-table` rounds to show is not rounded in the sheet. The
  format only changes how the sheet shows it.

Everything is checked before the sign-in is used, so a mistake -- a bad
format, a table that isn't one -- sends nothing to Google. If a request
fails part way, the error says where the spreadsheet is, and that it isn't
finished. A spreadsheet holds at most 10,000,000 cells in all; a long table
is sent in pieces. Google limits how fast a program can make spreadsheets
-- about 60 changes a minute -- which a few tables don't come near.

### Three-statement models

(In `lisp_financial_model.py`, with `lisp_sec_segments.py`, `lisp_financial_bank.py` (and `lisp_financial_credit.py` and
`lisp_financial_equity_valuation.py`), `lisp_financial_quality.py`, and `lisp_financial_insurer.py`.)
A company's income statement, balance sheet, and cash
flow statement, as it reported them to the SEC for the last few years -- or quarters -- and **forecast** for the
next few, in a Google Sheet. The forecast is made of formulas, which follow a short list of assumptions that
you type over: revenue growth (for each segment, if the company reports them), margins, days of sales in
receivables, capital spending, and so on. Change one and every statement follows, and the balance sheet still
balances. It is the "integrated three-statement model" of a finance course (for example
[this one](https://www.wallstreetprep.com/knowledge/build-integrated-3-statement-financial-model/)), built from
the company's own numbers, so that the work left to you is the thinking: what *will* revenue do?

```lisp
(three-statement-model creds "AAPL")
; makes a spreadsheet in your Google Drive, and gives its address
(three-statement-model creds "AAPL" :period "quarterly" :history 8 :forecast 8)
(three-statement-model creds "KO" :segments #f :title "Coca-Cola, total revenue only")
(three-statement-model creds "JPM")       ; a bank: loans, deposits, interest rates, credit losses
(three-statement-model creds "TRV")       ; a property and casualty insurer: premiums, loss and expense ratios, float
```

It needs what `sec-income-statement` and `google-sheet` need: the credentials file's `sec_user_agent` entry, and a
Google sign-in (`(google-login creds)`, once; "Google Sheets" says how to set it up). The sheet is made in your own
Drive, and shared with no one.

#### `(three-statement-model creds ticker [:period p :history n :forecast n :kind k :aum a :flows f :price p :volatility v :segments s :sensitivity b :fdic f :source s :title t])`
Makes the spreadsheet and returns its address, as a string.

- `:period` is `"annual"` (the default), `"semiannual"` or `"quarterly"`. See "Half years" below.
- `:history` is how many periods to show as reported, and `:forecast` how many to forecast: 5 and 5 for years, 6 and 6
  for half years, 8 and 8 for quarters, unless you say. A company with fewer periods on file than `:history` gets the ones
  it has. A model needs at least two years -- or three half years, or five quarters, since growth is measured against the
  same period a year before -- of history.
- `:kind` is what kind of company it is, which decides the lines of the statements and what drives the forecast:
  `"general"` (an ordinary company, described first below), `"bank"`, `"insurer"` (a property and casualty insurer),
  `"reit"` (a real estate investment trust), `"consumer-lender"`, or `"asset-manager"`, the last five described under
  "Banks, insurers, asset managers, REITs, and consumer lenders" below. `"auto"`, the default,
  chooses by the SEC's industry code for the company (national and state commercial banks and savings institutions are
  banks; fire, marine, and casualty insurers and surety insurers are insurers; real estate investment trusts are REITs;
  personal credit institutions, short-term business credit institutions, and finance services are consumer lenders; investment advisers are
  asset managers; everything else is general; and a company is an asset manager if you give `:aum`), and models it as an
  ordinary company if the SEC's facts lack what the other kind needs (a REIT of mortgages has no buildings; a lender that
  does not report its loans or its provision), saying why on the Notes tab. Asking for a kind is an error if its
  lines are missing.
- `:aum`, for an asset manager, is its assets under management in billions at the end of each period, oldest first, ending
  with the latest period reported, such as `(list 8590 10010 11550)`. They are not in the SEC's data, so you type them from the
  annual reports. If you give fewer than there are periods, the history is cut to the periods you have.
- `:flows`, for an asset manager (with `:aum`), is its **net flows** in billions -- the new money its clients put in during each
  period, less what they took out -- oldest first, ending with the latest, such as `(list -11 -51 -86)`. They split the growth of
  AUM into organic growth and the market's (below). Fewer than there are periods leave the earliest without.
- `:price` is today's share price, for the DCF tab (below): with it the weight of debt in the discount rate is worked out
  from the market value of the shares, and the tab shows how the value compares with the price. For a bank it is for the
  Valuation tab (and an insurer's): price to tangible book value, the return on tangible equity the price implies, and price to
  earnings. With it the DCF tab also works out the growth the price implies (a reverse DCF, below).
- `:volatility`, with `:price`, is the **implied volatility** of the company's options, a year's, as a fraction (0.3 for 30%):
  what the options market expects the price to move. The DCF or Valuation tab then shows the range the market expects the price
  to be in a year from now, about two chances in three -- the price times e to the minus and the plus the volatility -- and how
  far the value is from the price in those standard deviations. Find it with `tastytrade-option-chain` or
  `schwab-option-chain` (the `implied-volatility` of the options near the money, a year out).
- `:segments`, for an ordinary company, is how revenue is forecast. `"auto"` (the default) is by **business segment**, if the company reports
  them, or else by **product or service**, and if it has neither (or they can't be found for every period) by its total
  revenue alone, and the Notes tab says why. `"business"`, `"product"`, or `"geography"` asks for that breakdown, and it is
  an error if it can't be found; `#f` is total revenue only.
- `:sensitivity`, `#f` to leave out the two Monte Carlo tabs that an ordinary company or asset manager has after its DCF tab,
  and a bank after its Valuation tab ("Sensitivity analysis" below).
- `:fdic`, for a bank: where its loans by type come from, for the Credit Losses and FDIC Call Reports tabs ("Credit losses by type of
  loan, and scenarios" below). `#t`, the default, looks for the company's banks at the FDIC by its name; a string is the
  name of a bank or holding company as the FDIC has it; a number, or a list of them, is the banks' FDIC certificate numbers
  (`fdic-find-bank` finds them); `#f` leaves the tabs out.
- `:source` is where the statements come from: `"sec"` (the company's to the SEC), `"fdic"` (a bank's Call Reports to the
  FDIC), or `"auto"`, the default: the SEC's, or, for a bank, the FDIC's when the SEC hasn't the company, or its SEC
  facts can't be modeled as a bank's (see "Banks from the FDIC's Call Reports", below). `ticker` may then also be an FDIC
  certificate number, or a bank's name as the FDIC has it.
- `:title` is the spreadsheet's name; the default is the company's, and "annual" or "quarterly".

**The tabs.** The Assumptions tab and the three statements have the same periods in the same columns, so a period's revenue, in
column E of the income statement, is in column E of the others, and of the assumptions. Column B of those four, *History*, is a
**sparkline** of each line: a small chart of the periods reported, without the forecast. Each has its own scale, from the line's
lowest value to its highest, so compare their shapes and not their heights. (A line of a statement that the company has never reported
has none, nor do the days in the period and the checks.) The labels and the sparklines stay in place as you scroll across. The other tabs have
no sparklines, so their periods start a column earlier. The reported periods come first and then the
forecast, in grey. The first five rows say what each column is: its name (`FY2025`, `Q3 FY2026`, with an `E` for a
forecast), when it ends, and its **period number**: 0 in the first forecast period, 1 in the next, and -1 in the last period
reported, -2 in the one before (row 5; the formulas below use it). (The DCF tab has its title and units at the top and then its
single values, such as the discount rate; its three period rows are just above the free cash flow, the first row that has a value
in each period, and its formulas use the period number there.)

| Tab | What it has |
|---|---|
| Assumptions | One row for each assumption. In the reported periods it is worked out from the statements, so you can see what happened; in the forecast it is a **formula** on a yellow background, for you to type over (see below). |
| Income Statement | Revenue (by segment, if any), cost of revenue, gross profit, research and development, selling, general and administrative, other operating expenses, operating income, interest, other income, taxes, net income, shares, and earnings per share. |
| Balance Sheet | Cash, receivables, inventory, plant and equipment, goodwill, intangibles, payables, debt, equity, with their totals; and, at the bottom, a **check** -- assets less liabilities and equity -- that is 0 in every period. |
| Cash Flow | Net income, depreciation, stock compensation, the changes in receivables, inventory, and payables, cash from operations; capital expenditures, cash from investing; borrowing, dividends, buybacks, cash from financing; the net change in cash, and the cash at the end. |
| Quality and Risk | Ordinary companies and asset managers: debt and interest coverage, the quality of earnings, the Altman Z'' score, and the Piotroski F-score, in every period, as formulas of the statements (see "Quality and risk" below). |
| DCF | What the company is worth by discounting its forecast free cash flow (see "Valuation" below), with its returns on invested capital and the growth the share price implies. Ordinary companies and asset managers; a bank or an insurer has a **Valuation** tab in its place ("Valuation of a bank or an insurer" below). |
| Sensitivity, Sensitivity Macro | Monte Carlo analysis of the DCF (or a bank's Valuation tab): the cells to vary and how, the results of many runs, and the macro that makes them (see "Sensitivity analysis" below). With the DCF or Valuation tab. |
| Notes | How to read the sheet, how the forecast works, which of the company's XBRL tags each reported line came from, and which lines it didn't report. |

**Colors,** as in most models: **blue** is a number typed in -- reported by the company, or an assumption; **black** is a
formula; **green** is a link to another tab. A cell on **yellow** is an assumption for you to change: black if it is a formula
(most are), blue if it is a number.

**Formulas reach a line by its name.** Every line of the Assumptions tab and of the three statements has a name, and a
formula uses it with `OFFSET` and the period number in row 5 of its own column, so that cells read

```
=G9*(1+OFFSET(greater_china_growth,0,H$5))                       revenue: last year's times one plus the growth assumed
=OFFSET(revenue,0,H$5)*(1-OFFSET(gross_margin,0,H$5))            cost of revenue
=OFFSET(cash_end,0,H$5)                                          cash on the balance sheet: the cash flow's
=OFFSET(receivables,0,H$5-1)-OFFSET(receivables,0,H$5)           change in receivables: last period's less this one's
=SUM(H7:H11)                                                     total current assets
```

and not `=G9*(1+Assumptions!H12)` or `='Cash Flow'!H28`. The name is of the line's cell in the first forecast period, so
`OFFSET(name,0,0)` is that cell; `OFFSET(name,0,H$5)` moves along the row by this column's period number (0 in the
first forecast period, 1 in the next, -1 in the last reported), and `H$5-1` reaches the period before. A formula has an
**address** only for the line's own earlier period (`G9`, as copying a formula across does), and for the ends of a sum down a
column; on the DCF tab also the table at the bottom. The names are the lines' own: `revenue`, `net_income`, `receivables`,
`cash_end`, `gross_margin`, `tax_rate`, `days_in_period` (`revenue_growth` for the revenue growth, because `GROWTH`
and `DAYS` are functions of Google Sheets), and for a segment its own name and `_growth` (`greater_china_growth`). Where two
tabs have a line of the same name, the later tab's has its tab's name before it (`cash_flow_net_income`, `dcf_tax_rate`).
On the DCF tab the single values are named too (`wacc`, `terminal_growth`, `enterprise_value`), and `last_reported_period`
(-1) and `last_forecast_period` say which column the debt and cash, or the end of the forecast, are taken from.
Google Sheets lists the names under *Data > Named ranges*. Typing over an assumption changes
the formulas that use it, as before; and you can write your own formula in the same style, on any tab:
`=OFFSET(tax_rate,0,H$5)*H20`. (`OFFSET` is recalculated whenever anything changes, which a sheet this size does not notice;
the formulas are written for Google Sheets and have not been tried in Excel.)

**The forecast assumptions are formulas.** In the first forecast period an assumption's cell is a formula of the reported
periods that starts the forecast -- the last period's value, within the limits (`=MIN(MAX(G12,-0.2),0.2)`), or the average
of the last year's quarters (their median, for growth over a year before), or of the last three years for a payout (`=MIN(MAX(AVERAGE(E30,F30,G30),0),1.5)`) -- so you can
see where it came from. In every later forecast period it is the **period before's** (`=H12`; for research and development and SG&A, times a change that is 1 unless you change the two shares of "Fixed and variable costs", below), so changing one period
changes all the periods after it, until one of them has a number or a formula of its own. Type over any cell: a number, or
a formula that depends on the period before (`=H12*0.9` for a growth rate that fades a tenth each year; `=H12-0.01` for a
margin that slips a point).

**How the forecast works,** in the order the formulas depend on each other. Nothing refers to itself: interest uses
the debt and cash at the *end of the period before* (so cash is "invested at the end of the period"), and so
there are no circular formulas to iterate.

1. *Revenue* is the revenue of the period a year before (for years, the year before; for half years and quarters, the
   same one, so the seasons stay) times one plus the assumed growth. With segments, each segment grows at its own rate and revenue is
   their sum; the growth of the total is then a result, shown on the Assumptions tab.
2. *Costs* are a percentage of revenue: cost of revenue as one less the gross margin, then research and development,
   selling, general and administrative, and other operating expenses. Research and development and SG&A can be made to follow
   only part of a change in revenue ("Fixed and variable costs", below).
3. *Interest expense* is the assumed rate times last period's debt (for a quarter, a quarter of the year's rate);
   *interest and other income* is a yield on last period's cash and short-term investments. *Taxes* are the tax rate
   times income before taxes. Net income follows; the diluted share count changes at the assumed rate, and earnings per share
   is net income over shares.
4. *The cash flow statement* starts with net income, adds depreciation and stock compensation (percentages of revenue),
   and takes the changes in receivables, inventory, and payables from the balance sheet: receivables are assumed to be
   so many days of revenue, and inventory and payables so many days of the cost of revenue. Capital expenditures are a
   percentage of revenue; borrowing is an amount you type; dividends and buybacks are percentages of net income.
5. *The balance sheet*: plant and equipment is last period's plus capital expenditures less depreciation; debt is
   last period's plus what is borrowed; equity is last period's plus net income and stock compensation, less
   dividends and buybacks; and **cash is last period's plus the net change in cash on the cash flow statement**. Short-term
   investments, goodwill, intangibles, and the other assets and liabilities stay as they were.

That every number on the balance sheet follows from a statement or an assumption, and the check is still 0, is
the test that the formulas fit together. If you add a line of your own, the check will tell you whether you did it right.

**Fixed and variable costs.** Some of a company's overhead -- research and development, and SG&A -- is there whatever is sold. Two rows of the
Assumptions tab let it follow only part of a change in revenue: how much of revenue's **growth** R&D and SG&A follow, and how much of its
**decline**. Both start at 100%, which keeps them the same percentages of revenue. With 90% and 50%, if revenue grows 10% they grow 9%, and if it falls 20%
they fall 10%: as percentages of revenue they fall as the company grows, and rise if it shrinks. (At 0 they are fixed. For quarters and
half years it comes to the same over a year, a step each period.) If you type a percentage of revenue over one of theirs, the later periods go on from it. An
ordinary company's model has the rows, and an asset manager's and a REIT's.

90% and 50% are what companies have usually done, and the rows' labels say so. Of about 2,200 companies with over $100 million of revenue, from 2009 to 2025, SG&A
followed about 90% of revenue's growth over five years, but only about half of its falls; research and development was much the same. The cost of revenue followed nearly all
of both, so it is always a percentage of revenue. It matters most in a forecast of falling revenue: in years when it fell by more than 10%, keeping last year's
percentage missed SG&A by 2.2% of revenue (the median), and following half of the fall by 1.4%. Fitting a fixed cost and a rate to each company's own last five or ten
years did worse than keeping last year's percentage: so few years cannot tell a fixed cost from growth and inflation, and a third of the "fixed costs" came out below zero.

A share of growth below 100% adds up over the years, most of all for a company that grows fast on thin margins: a grocer's SG&A is mostly its stores, and
grows with them, so leave it at 100% there, or look hard at the operating margin it gives.

**The assumptions' starting values** are guesses from the reported periods, so that the sheet works as it comes: the last
period's value (for half years and quarters, the average of the last year's), kept within limits so that one extraordinary year is not
assumed to go on for ever -- growth between -20% and +20% a period, the tax rate between 0 and 40%, and so on (they are named at
the top of `lisp_financial_model.py`). A payout is lumpy -- a company buys back no stock for years and then a great deal in
one -- so the dividend and buyback percentages, for years, are the average of the last three. For quarters, growth over the same quarter a year before
(revenue, each segment's, a bank's noninterest income, an insurer's premiums) starts from the **median** of the last four quarters,
not their average: when a quarter a year ago had a big loss or gain, the growth since is hundreds of percent, and would swamp the
other three. (KeyCorp's noninterest income was negative in the fourth quarter of 2024, so its growth a year later was -499%; the
other three grew 2% to 8%.) A bank's loans and deposits start from their growth over the last year. They are guesses, not
forecasts: **replace them**. In particular, borrowing starts at 0 whatever the company has been doing, so a company
that has been borrowing to fund its buybacks will show its cash piling up (or, if it spends more than it earns, going negative:
nothing in the model borrows for you).

**Where the numbers come from.** The reported lines are those of `sec-financials`: each found under whichever of the
company's XBRL tags it uses, a fiscal year from its annual report and a quarter from its 10-Q or, for the fourth, the year less
the nine months before. The model has fewer lines than a company's statements, so each statement has lines called *other* --
other operating expenses, other current assets, other non-current liabilities, "other operating activities" -- which are
what is left between the lines shown and the subtotals the company reported, so that every subtotal is the company's
own, and the balance sheet balances as reported. (A line a company doesn't report is zero.) In the forecast the other balance
sheet lines stay as they were, and the other cash flows are zero; they are plain numbers in blue, for you to change.

**Segments.** The SEC's summary of a company's numbers has only its totals, so the segments are read from the
filings themselves: since about 2019 each 10-K and 10-Q has its numbers tagged in the page ("inline XBRL"), and a number for a
part of the company -- a business segment, a product, a region -- is tagged with the part it is for. `three-statement-model`
reads the tagged revenue of the annual reports (and, for quarters, the quarterly ones) that cover the periods shown, and takes
the largest set of segments that add up to the company's revenue: Apple's regions (Americas, Europe, ...), or, if you ask for
`"product"`, iPhone, Mac, iPad, Wearables, and Services, but not Product and Service together, which overlap. A
line called "Other revenue" is what the segments don't add up to, if it is more than rounding. Two cautions. A company that
changes how it defines its segments restates only the few years it shows beside the new ones, so a jump between two years
may be the definition and not the business: look at the numbers. And a segment that has no number for every period
shown, such as a new one, can't be used, so the model falls back to total revenue and says why.
The names come from the company's tags (`Rest Of Asia Pacific`), not its labels; rename them in the sheet if you like.

**Limits.** The model is a way of working with a company's numbers, not a prediction. It has one line for debt and no minimum
cash, so it does not borrow when cash runs out; it does not know about leases, taxes paid later than they are owed, acquisitions,
or minority interests (the equity line includes them, and net income is the company's); accrued liabilities, deferred revenue,
and the other current assets and liabilities stay as they were, though a service company's grow with its revenue (so its cash
flow is a little understated); and a company that acquires others (Accenture, Equifax) has goodwill that stays as it was and
intangibles that wear away, because the cash spent on acquisitions is an amount you type, 0 to begin with. A company outside the US that files only annual reports can have only annual models. A conglomerate that
is part insurer, part something else (Berkshire Hathaway: insurance, a railroad, utilities, manufacturing, retail)
is modeled as an ordinary company, by whatever segments its filings give (see below); a model that is half insurer
and half railroad would need its insurance and the rest apart, which the SEC's summary of its numbers does not have.

**Half years.** `:period "semiannual"` makes each column six months: the first six months of the fiscal year, and the rest
of it (the year less the first six months). It suits the small banks whose holding companies report to the Federal Reserve
only in June and December, since their reported equity is for those dates. The banks' own Call Reports, and most companies'
SEC filings, are quarterly, and are added up into half years. A forecast starts from the average of the last two half
years, so an unusual one (a large loss, say) carries into it: type over the assumption cells if it shouldn't.

```
(three-statement-model creds "FBTT" :period "semiannual")
(compare-companies creds '("FBTT" "MCBK") :period "semiannual")
```

#### Service companies

A company with little inventory and little plant -- Accenture, Equifax, Paychex, Cognizant -- is an ordinary company to the model, and
the lines that matter to it work as they do for anyone: revenue (by segment if reported), receivables as days of revenue,
a margin, taxes, payouts. What such companies report differently has its own handling:

- **Costs.** Many report no cost of revenue (or one that leaves out depreciation: `CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization`),
  and *selling and marketing* and *general and administrative* apart; the model finds the first and adds the other two
  to make selling, general and administrative. A company with no cost of revenue has its payables (and inventory)
  as days of **revenue**, as the Assumptions tab says; otherwise payables would be days of nothing and fall to zero.
- **Depreciation and amortization.** Where the company reports the amortization of intangibles apart
  (`AmortizationOfIntangibleAssets`) it is taken off the **intangibles**, as a percentage of last period's, and only the
  depreciation comes off the plant; so a company that buys other companies does not see its plant shrink for the
  amortization of the intangibles it bought. Depreciation is also never more than the plant there is (plant stays at 0 or more).
- **Payouts.** Dividends are found under the tags companies use (`PaymentsOfDividends`, `...CommonStock`, `PaymentsOfOrdinaryDividends`),
  and the payout assumptions are the average of three years, not the last, so a year of heavy buybacks does not become the plan.

#### Banks, insurers, asset managers, REITs, and consumer lenders

A bank does not sell a product. It borrows, mostly from depositors, lends for more, and keeps the difference less its
losses; an insurer collects premiums now, pays claims later, and invests the "float" in between. For them, revenue
growth and gross margin say little, so their models have other lines and other assumptions. The tabs, the colors, the
periods in the same columns, the "other" lines that make the subtotals the company's, the balance **check**, and the
rule that nothing refers to itself are the same.

**A bank** (`:kind "bank"`, or `"auto"` for a bank by industry code; `lisp_financial_bank.py`):

| | |
|---|---|
| Balance sheet | Loans and deposits grow from the period before at the rates you assume, which are **a year's rates** whatever the period: a quarter's growth is (1 + the rate)^(days/365), so 4% a year is about 1% a quarter. (Income has its seasons, so it grows from the same period a year before; a balance carries on from where it was.) For half years and quarters the first forecast rate is the growth over the last year reported. Cash and securities are percentages of deposits; the allowance for credit losses is a percentage of loans. **Borrowings are what funds the rest** (total assets less deposits, other liabilities, and equity), so if loans grow faster than deposits, borrowings grow. Goodwill and intangibles (a line of their own), trading assets, premises and the like stay as they were. |
| Unrealized gains and losses | Two memo lines under the securities, **in no total**: what the bonds are worth less what they cost, before taxes, for each period reported. Bonds **available for sale** are on the balance sheet at what they are worth, so their gain or loss is already in the securities and (after taxes) in equity. Bonds **held to maturity** are there at cost, so a loss on them is in neither: it is what the bank would lose if it had to sell them, as Silicon Valley Bank did. When a bank moves bonds from the first kind to the second, the loss up to that day stays in equity, and only what comes after is in the second line. A cell is empty where the bank's data doesn't say, and in the forecast, since these follow interest rates and not the bank's plans. |
| Interest | A rate times the balance at the end of the period before: on loans, on securities and cash, on deposits, on borrowings. Net interest income is the difference. |
| The Fed's rate | The **federal funds rate**, the average of each period reported (the effective rate, from the New York Fed), is on the Assumptions tab; in the forecast it is held at the last period's, for you to type the rates you expect the Fed to set. Each forecast interest rate is the period before's plus its **beta** times the change in the federal funds rate (never below 0). A beta is the share of a move of the Fed's rate that a rate follows: how much it moved over the biggest move of the Fed's rate in the history (for most banks' annual models, FY2022 to FY2024), over that move, between 0 and 1. Deposits' is the **deposit beta** that analysts watch: a bank whose depositors are paid more as soon as rates rise has a high one, and earns less from higher rates. If the history has no move of a point or more (eight quarters of 2024-2026 do not), the betas are typical figures: loans 0.5, securities and cash 0.6, deposits 0.35, borrowings 0.9. If the New York Fed can't be reached, the rates are as they were without it, and the Notes say so. |
| The common shareholders | **Net income to common shareholders** is net income less the preferred dividends (held at the last period's), and earnings per share are of it. **Tangible common equity**, under the balance sheet, is equity less preferred stock and minority interests (held as they are) and goodwill and intangibles: what the common shareholders own that a bank in trouble could sell. |
| Credit losses | Net charge-offs are a percentage of last period's loans. The **provision** is the charge-offs plus the growth of the allowance. |
| Other lines | Noninterest income grows at an assumed rate (from the same period a year before, for half years and quarters); noninterest expense is the **efficiency ratio** times net revenue (net interest income plus noninterest income). Equity is last period's plus net income, less dividends and repurchases. |
| Cash flow | The balance sheet seen as flows: net income, less the growth of loans and securities, plus the growth of deposits and borrowings, less the payouts. It ends with the cash the balance sheet has: a second check line on the Balance Sheet, 0 in every forecast period, says so. |
| Ratios | Net interest margin, efficiency ratio, return on equity, on assets, and on **tangible common equity** (ROTCE, what banks are priced by), and pre-provision net revenue -- profit before credit losses, the cushion that takes the losses of a scenario (below the income statement); tangible common equity to tangible assets, loans to deposits, borrowings to assets, equity to assets, allowance to loans (below the balance sheet). They are results, not assumptions: they say whether the forecast is one a bank could live with. |

**Credit losses by type of loan, and scenarios** (`lisp_financial_credit.py`). The SEC's facts say how much a bank lost on
all its loans, not on which. The FDIC's **Call Reports** say both, for every insured bank: how much it has lent on houses,
apartment buildings, construction, offices and shops, to businesses, on credit cards, cars, and farms, how much of each it
has charged off every year, and how much is past due. So a bank's model has two more tabs, before the Notes, made from the
Call Reports of the company's banks -- all of a holding company's, added up (JPMorgan Chase & Co. has two; the SEC's name
and the FDIC's, "JPMORGAN CHASE&CO", are matched by their words):

| Tab | What it has |
|---|---|
| FDIC Call Reports | For each type of loan, the loans at the end of each 12 months since 2001 (the 12 months to the date of the latest Call Report: June 30, if that is the latest), the net charge-offs in them, and the noncurrent loans (90 days or more past due, or no longer accruing interest); then the **loss rate**, net charge-offs over the loans at the start of the 12 months, as formulas. Then, for the end of each of those 12 months: the banks' **capital** (common equity tier 1, tier 1, total risk-based capital, risk-weighted assets, the CET1 ratio, tier 1 over total assets); their **funding** (deposits, those that pay no interest, the uninsured ones -- above the FDIC's limit, the banks' estimate -- brokered deposits, and Federal Home Loan Bank advances, each as a share, and loans to deposits); their **securities** at cost and at fair value, available for sale and held to maturity, the unrealized gains or losses, those as a share of CET1 capital, and the CET1 ratio counting them (as if the bank had to sell); the **allowance** for credit losses, as a share of loans and of the noncurrent loans (its coverage); and **commercial real estate as the regulators count it** (construction and land, multifamily, nonresidential not occupied by its owner, and loans to finance real estate not secured by it, from 2007, when the Call Report began to say who occupies the buildings) over total risk-based capital, construction over it, and its growth over 3 years. |
| Credit Losses | A row for each type: today's loans and their share, the share noncurrent, and the loss rate last year, on average over the last five years, and in the worst year since 2001. Then three **scenarios**, Base, Adverse, and Severe, each a **default rate** (the share of the loans that stop paying in a year) and a **recovery** (how much of a defaulted loan the bank gets back); a scenario's loss rate is the default rate times the share not recovered. A drop-down cell at the top chooses the scenario of the forecast, and another how many periods it lasts (2 years, or 8 quarters, to start with). At the bottom, what each scenario would cost, side by side, from today's loans alone: the losses over the periods of stress, the part more than the base scenario's after taxes, and the CET1 ratio left if nothing else changed. Last, the **warning signs** from the latest Call Report, each with the guide the regulators use (or a rule of thumb), a "Yes" where the bank is past it, and what to watch: commercial real estate over 300% of total risk-based capital, construction over 100%, and commercial real estate that grew over 50% in 3 years (the regulators' guidance of 2006); the allowance as a share of loans, and under 100% of the noncurrent loans; uninsured deposits over half of deposits (Silicon Valley Bank's were over 90%), deposits that pay no interest, brokered deposits and Federal Home Loan Bank advances over 10%, loans over deposits; unrealized losses on securities over a quarter of CET1 capital, and the CET1 ratio counting them under 7%. |

The scenarios start from the bank's own history: **Base** has the default rates of its last five years' average loss rates,
**Severe** those of its worst year (for most banks, the 12 months around 2009 or 2010), and **Adverse** halfway between. The
recoveries start from a typical figure for each type -- 70% for a house, 10% for a credit card; the Call Report doesn't say
what a bank recovers -- and are 5 points lower in Adverse, 10 in Severe. Every one is a yellow cell to type over: a higher
default rate on commercial real estate alone, a lower recovery on construction loans. The forecast's **net charge-off rate**
(Assumptions tab) is the chosen scenario's loss rate (all types weighted by today's loans) for the periods of stress and the
base scenario's after, so a worse scenario raises the provision and lowers net income, equity, and a new line under the
balance sheet: the **common equity tier 1 ratio**, the banks' own (from the FDIC) in the periods reported, and in the forecast
their capital plus the growth of the company's equity since, over their risk-weighted assets grown with its loans -- an
estimate, since the holding company's own ratio is in its reports to the Federal Reserve, not here.

What the scenarios leave out: the allowance stays the percentage of loans assumed (a bank expecting losses would raise it
at once, so its provision would come sooner), interest is still earned on the loans that default, and a bank's history is
its banks' under their own certificates (a bank it bought keeps its own, so loans may jump in the year of the purchase; the
rates are what matter). If the FDIC has no bank by the company's name, the model has no such tabs and the Notes say how to
name the banks with `:fdic`.

```lisp
(three-statement-model creds "KEY")                          ; KeyCorp: its bank, KeyBank, found by the name
(three-statement-model creds "WAL" :fdic 57512)              ; the bank given by its certificate number
(display-table (fdic-loan-losses creds "KeyCorp"))           ; the same numbers as a table, without a spreadsheet
```

**Banks from the FDIC's Call Reports.** Most small banks don't file with the SEC -- they report only to the FDIC -- and
many that do tag too little of their statements for a bank's model (no loans, or no interest expense, in their SEC data).
Their banks' Call Reports have it all, every quarter, and `lisp_fdic_facts.py` lays them out as the SEC's facts are laid
out: each Call Report field under the concept the bank model reads (`INTINC`, total interest income, as
`InterestAndDividendIncomeOperating`), in dollars, each December's report as a year and the others as quarters, the banks
of a holding company added up (a bank is left out of the dates before it began to report, and a date not every bank's
report is in for yet is left out). So the model, its Credit Losses and Valuation tabs, and `compare-companies` work the same
on them. With `:source "auto"` they are used for a bank the SEC hasn't (a ticker that `small-bank-screen` finds, such as an
over-the-counter bank's), and for one whose SEC facts lack a bank's lines or have too few periods (a bank that has just sold
its stock); the Notes say so. What they differ in:

- They are the **banks'**, not the holding company's: a holding company's own debt, its cash (a bank that has just sold its
  stock may keep much of the money at the holding company), and its other businesses are not in them.
- A Call Report has **no cash flow statement** (dividends paid are there), so the Cash Flow tab's reported periods are
  empty.
- A Call Report has **no shares**: today's shares outstanding -- from Schwab, or the database's market value over its
  price -- are used for every period, so earnings per share in the past are as if there had always been as many. For a
  bank whose stock doesn't trade (a mutual, say), there are no shares, and the per-share values are blank.

```lisp
(three-statement-model creds "SRNN")                         ; Southern Banc: an over-the-counter bank, from the FDIC
(three-statement-model creds 29731)                          ; the same bank, by its certificate number
(three-statement-model creds "Ridgewood Savings Bank")       ; a mutual: no stock, so no per-share values
(three-statement-model creds "ASRV" :source "fdic")          ; AmeriServ's banks' Call Reports, not its SEC filings
(fdic-company-facts creds "SRNN")                            ; what the model reads, concept by concept
```

#### `(fdic-company-facts creds bank)`
(In `lisp_fdic_facts.py`.) A bank's Call Reports since 2000 as `three-statement-model` and `compare-companies` read them:
a hash table of each concept, as the SEC names it (`"Deposits"`, `"NetIncomeLoss"`, ...), to a table of its values --
`end`, `start` (for income, which is for the year to date), `value` (dollars), and `form` (`10-K` for a December report,
`10-Q` for the others). `bank` is a ticker, a certificate number or a list of them, or a name as the FDIC has it.

Banks tag their statements in more different ways than other companies, and the model needs interest income and
expense and their parts on loans and deposits, noninterest income and expense, loans, deposits, total assets, and equity.
If the SEC's facts lack one in some of the older periods, the history starts later (the Notes tab says where and why); if
they lack one in the latest, the company is modeled as an ordinary one. Of the large banks, JPMorgan, Bank of America,
Citigroup, U.S. Bancorp, PNC, and most regional banks work; Wells Fargo (which stopped tagging its total loans in 2022) and
M&T (which doesn't tag its deposit interest as a total) do not.

**A property and casualty insurer** (`:kind "insurer"`; `lisp_financial_insurer.py`):

| | |
|---|---|
| Income statement | Premiums earned grow at the rate you assume. Losses and loss adjustment expense are the **loss ratio** times premiums, and the other underwriting, acquisition, and operating costs the **expense ratio** times premiums; together they are the **combined ratio**, under 100% when the insurer makes money underwriting. Net investment income is a yield on last period's investments and cash. Realized gains are an amount you type, 0 to begin with. |
| Balance sheet | Loss reserves are an assumed number of years of losses; unearned premiums a percentage of a year's premiums; premiums receivable some days of premiums; reinsurance recoverables a percentage of the reserves; deferred acquisition costs a percentage of unearned premiums. Equity is last period's plus net income, less dividends and repurchases (unrealized gains and losses on bonds, which move equity when interest rates do, are not forecast). |
| Cash flow | Net income, plus the growth of the reserves and the unearned premiums (the **float**: money held before it is paid out), less the growth of receivables, recoverables, and acquisition costs. What is left after dividends, repurchases, and borrowing is **invested**, in the share you assume (all of it, to begin with), so investments grow by it; the rest stays as cash. |
| Ratios | Underwriting income, loss ratio, expense ratio, and combined ratio (below the income statement); a year's premiums, reserves, and investments to equity, tangible book value (equity less goodwill and intangibles), book value per share, and its growth over a year -- with the dividends, what an insurer's shareholders earn (below the balance sheet). |
| Reserve development | Where the insurer reports it, the losses incurred for **prior years' claims**: above 0, the reserves it set aside before were too small (they "developed adversely"), and its past profits were overstated; below 0, they were too large. As a percentage of premiums it is points of the combined ratio. Travelers and Hartford tag it only by line of business, which the SEC's summary leaves out, so their sheets don't have it; Chubb's, Progressive's, and Berkley's do. |

The insurer's model needs premiums earned, losses incurred, net investment income, revenues, investments, loss reserves,
unearned premiums, total assets, and equity. Travelers, Chubb, Progressive, Hartford, and W. R. Berkley have them; Allstate
(whose losses are not tagged for every year) and Berkshire Hathaway (whose insurance is in one set of statements with its
railroad, utilities, and manufacturing, without these lines) do not, and are modeled as ordinary companies. Life and health
insurers have other lines (policy benefits, annuities), and are not covered.

**An asset manager** (`:kind "asset-manager"`, or `"auto"` for an investment adviser, or whenever you give `:aum`;
`lisp_financial_asset_manager.py`) earns a small fee on a very large amount of other people's money, so its model is driven
by **assets under management (AUM)**, not by revenue:

| | |
|---|---|
| AUM | At the end of each period, in billions. The reported periods' are the ones you gave (`:aum`), in blue; each forecast period's is last period's times one plus the **growth of AUM** you assume, which is the market's appreciation plus the net money the clients put in (flows) -- the one number that matters most, and the one nobody knows. To see the two apart, type a formula in the cell, such as `=0.06+0.02`. |
| Revenue | The **fee rate**, in basis points of average AUM (a year's), times the average of the AUM at the start and the end of the period. The Assumptions tab works the fee rate out for the periods reported (T. Rowe Price: about 45 basis points) so you can see it drift down as money moves to index funds; the forecast starts from the last one. The growth of revenue is then a result. |
| The rest | Operating expenses (compensation, distribution, general and administrative) are percentages of revenue, so the operating margin is what you assume; the rest is the ordinary company's: receivables and payables as days of revenue, plant, intangibles, interest, taxes, payouts. |

**Net flows** (`:flows`) split the growth of AUM in two: **organic growth**, the net new money over the AUM at the start -- the measure
of an asset manager's business that the market's ups and downs hide -- and **market and other**, the rest (the market's
appreciation, currencies, acquisitions). In the forecast both are assumptions and the growth of AUM is their sum; the flows are
organic growth times the AUM at the start. The asset manager's Quality and Risk tab also has the **compensation ratio**,
compensation over revenue, where the company reports its compensation.

The SEC's summary of a company's numbers has no AUM (T. Rowe Price tagged it until 2022; BlackRock and the others never did),
and in the filings it is in the text of the annual report, not tagged; so the program asks you for it. Two cautions. Interest
and other income is a yield on last period's cash, as for any company, though an asset manager's is mostly the return on
the investments it holds (seed capital, consolidated funds), which it does not model; look at that line. And a company
whose SEC filings changed hands -- BlackRock became a new registrant in 2024, so the SEC has only two years under its
ticker -- has only the history there is. Alternative managers (Blackstone, KKR), whose income is performance fees and
carried interest, are not what this model is for.

**A REIT** (`:kind "reit"`, or `"auto"` for a real estate investment trust; `lisp_financial_reit.py`) owns buildings, rents
them, and pays most of what it earns to its shareholders. Its books differ from an ordinary company's where it matters:

| | |
|---|---|
| FFO | **Funds from operations**: net income plus the depreciation and amortization of real estate and impairments, less the gains on selling properties. It is on the Income Statement, with FFO per share, because a REIT's net income understates what it earns (buildings are depreciated on paper and usually rise in value). Gains and impairments are not forecast. The company's own FFO counts other adjustments, and leaves out amortization that is not of real estate; this one is made from what the SEC's facts give |
| Dividends | A percentage of FFO, not of net income (which can be small, or negative, for a REIT that pays well) |
| The plant | The real estate (net of depreciation), plus any plant of the company's own. It is last period's plus **the spending on property** (what is acquired, developed, and improved: a percentage of revenue) less depreciation. Sales of property are not forecast |
| Funding | A REIT buys with debt and new shares. The cash flow statement has **money from selling shares** (as reported, and in the forecast an amount on the Assumptions tab, like the debt borrowed); both start at the average of the last few years' (the last year's quarters'), so the REIT goes on funding itself as it has. A forecast that spends more takes cash below zero: change them, or the spending. Shares sold add to equity; the share count grows at the rate you assume |
| No DCF tab | A REIT's capital expenditures are mostly buildings bought, which are the business, not upkeep, so cash from operations less capital expenditures is not what the owners could take out. Compare the price with FFO per share. It has the Quality and Risk tab |

The model needs revenue, real estate (or plant), total assets, equity, and depreciation. A REIT that pays its shareholders under a tag of
its own (Simon Property) has its dividends worked out as what it paid a share times its shares. A REIT of mortgages (Annaly, AGNC)
has no buildings and is modeled as an ordinary company; so is a tower company that tags its plant only in some years.

**A consumer lender** (`:kind "consumer-lender"`, or `"auto"` for a personal credit, short-term business credit, or finance services company;
`lisp_financial_lender.py`) -- a card issuer (Synchrony), an installment lender (OneMain), a subprime auto lender (Credit Acceptance), a
student lender -- is a bank's business funded by borrowing more than by deposits, and its model is the bank's, with these differences:

- Cash and securities are percentages of **loans**, not of deposits (a lender may have none). Borrowings fund what the equity and the
  deposits (if any) do not, as for a bank.
- Its rates are a lender's: the starting guesses are limited to a yield on loans of 60% a year, an allowance of 40% of loans, and
  charge-offs of 40% of loans a year (a bank's limits are 15%, 10%, and 15%), and the rates do not follow the federal funds rate.
- Its filings may give less: where it reports no interest on loans, all its interest income (or its revenues) is the interest on loans; where
  it gives only its total costs, noninterest expense is what is left after interest and the provision; where its tag for the loans it
  wrote off says 0, the losses are what the provision and the allowance say they were.
- **Other income (expense)**, the difference between the lines shown and the income before taxes, is held as it was, not taken as 0:
  for Synchrony it is mostly what it pays its retail partners for a share of the profit, billions a year.
- There is no FDIC data (a lender that is not a bank is not in it): no Credit Losses tab, no house prices. It has the bank's Valuation tab:
  excess returns on tangible equity.

It needs interest income (or revenues), interest expense, the provision for credit losses, noninterest expense (or total costs), loans,
total assets, and equity. Synchrony, OneMain, Credit Acceptance, and Bridgecrest have them; Enova (which reports its loans at fair value),
Navient, American Express (whose loans are not tagged), and SLM (whose provision is not tagged for every year) do not, and are modeled as ordinary companies
or, where the SEC puts them in the banks' industries, as banks.

**Berkshire Hathaway and segments that overlap.** Berkshire reports its revenue several ways, and the members overlap: its
"Insurance and Other" contains the insurance group, and the manufacturing, McLane, and service and retailing businesses,
all of which are also members. `three-statement-model` takes the segments that add up to the revenue **in every period**,
exactly if there are such (a set that is only close in the latest year may be an accident of double counting), and does not
use a member that is a total of the others ("Operating Segments"). For Berkshire that is *Insurance And Other* (87% of
revenue) and *Railroad, Utilities And Energy*; its business segments (the insurance group, BNSF, Berkshire Hathaway Energy,
manufacturing, McLane, Pilot, service and retailing) overlap and change from year to year, and so cannot be used.

#### Valuation: the DCF tab

An ordinary company's sheet (and an asset manager's) has a sixth tab, **DCF** (a REIT's does not: see above), that values the company by discounting the free
cash flow the forecast says it will make. It is the last step of the course the model comes from: the three statements
tell you what the company will earn, and the DCF tells you what that is worth today.

1. *Free cash flow* of each period is operating income less the taxes on it (the tax-rate assumption), plus depreciation and
   amortization, less capital expenditures, less the growth of working capital (receivables, inventory, payables): what the
   business throws off before it pays its lenders or its owners. Stock compensation is not added back, because it costs the
   shareholders. The reported periods' free cash flow is there too, for comparison.
2. *The discount rate* is the weighted average cost of capital (WACC): the **cost of equity** -- a risk-free rate plus the stock's
   beta times the market's risk premium -- and the after-tax **cost of debt**, weighted by the share of the company's value that
   each is. The cost of debt and the tax rate start from the model's assumptions for the first forecast period. The risk-free
   rate (4.5%), the beta (1), the risk premium (5%), and the terminal growth rate (2.5%) are **placeholders**: the SEC's data
   has none of them, and the answer depends on them a great deal. If you gave `:price`, the debt weight is the debt over the debt and
   the market value of the shares; otherwise it is a guess of 20%. All are yellow cells, and the WACC itself can be typed over.
3. *Each period's free cash flow* is divided by (1 + WACC) raised to the number of years until it arrives, counted from the end
   of the last reported period. Set the "middle of the period" cell to 1 and each flow is half a period nearer.
4. *The terminal value* is the free cash flow of the year after the forecast, divided by the WACC less the terminal growth rate, and
   discounted with the last period's factor. By default that free cash flow is the **last forecast year's, grown**; for half years
   and quarters the last year's periods together stand for the year. If the last forecast year is still one of fast growth -- the capital
   expenditures and working capital it needs are those of a company growing 20%, not 2.5% -- that understates what is to come:
   set the method cell to 1 and the free cash flow is the year's operating income after taxes, grown, less the terminal growth
   rate times the **invested capital** (plant, goodwill, intangibles, receivables and inventory, less payables), which is what it
   takes to grow that much. (For Microsoft, whose growth is held at the 20% limit to the last year, the second method gives more than twice the first's value
   per share: the choice matters most where the forecast ends with growth still fast.)
5. *The value*: the present values of the free cash flows and of the terminal value are the **enterprise value**; less the
   debt, plus the cash and short-term investments, at the end of the last reported period, it is the **equity value**; over the diluted
   shares, the **value per share**. Rows under it say how much of the enterprise value is terminal value (usually three-quarters or
   more) and what multiple of the last year's operating income plus depreciation and amortization the terminal value is, as a check on
   the growth and the WACC. A table at the bottom works out the value per share for discount rates one and two points either side
   of the WACC and growth rates a half and one point either side of the assumed growth, each cell a formula.

6. *Returns on invested capital*, in a section of their own above the discounting: the **return on invested capital** (ROIC: a
   year's operating income after taxes over the invested capital at the start of the period), the **economic profit** (operating
   income after taxes less the WACC times that capital: above 0, growth adds value; below 0, it destroys it), the net investment
   and the **reinvestment rate** (net investment over operating income after taxes), the growth reinvestment buys (ROIC times the
   reinvestment rate), and the **incremental margin** (the growth of operating income over the growth of revenue, over a year).
   Under the value, the last forecast year's ROIC, the reinvestment rate the terminal growth needs at it (growth over ROIC), and
   the last year's own, to compare: a terminal growth that needs more reinvestment than the forecast makes is too high. (Invested
   capital here is plant, goodwill, intangibles, receivables and inventory, less payables, so for a company with large payables,
   such as Apple, it is small and the ROIC very large.)
7. *What the share price implies*, with `:price`: a **reverse DCF**. The enterprise value at the price (market value plus debt
   less cash), less the present value of the forecast's free cash flow, moved to the end of the forecast, is the terminal value the
   price pays for; the terminal growth that gives it (by the method chosen, worked out in closed form) is **the growth after the
   forecast the price implies**. And with no forecast at all, the growth forever of the last reported year's free cash flow that
   the price implies, (EV x WACC - FCF) / (EV + FCF). A price that implies more growth than seems possible is a price that has
   counted on it. (For Apple at $349, November 2026: 5.2% after this forecast, 6.6% from today's cash flow.)

The valuation is only as good as the forecast, which is the model's guess from the reported periods: five years at the
last year's growth, up to 20%, then 2.5% for ever. Look at the Assumptions tab first. Minority interests, leases, pensions, and
options are not taken off the equity, and the debt is the book value. A bank or an insurer has **no DCF tab**: its debt is its
raw material, not its financing, so free cash flow to the firm means nothing for it: each has the Valuation tab instead (next).
A forecast of less than a year (three quarters) is too short to value a company by, and has none.

#### Valuation of a bank or an insurer: the Valuation tab
A bank's Valuation tab ends with what house prices have done, and Zillow forecasts, where it lends ("House prices"), then jobs and
unemployment there ("Jobs and unemployment") and the share of all mortgages there that are late ("Mortgage delinquency"), each
beside the whole country's. None of them enters the value.

(In `lisp_financial_equity_valuation.py`.) What a bank's shareholders own is its **tangible common equity**, and an insurer's its
**tangible book value** (equity less goodwill and intangibles); what they are paid for is earning more on it than it costs them.
So a bank or an insurer is valued by its **excess returns** (the "residual income" model, which is the dividend discount model in
another form). For a bank, as below; for an insurer the same with its tangible book value and net income, and a beta of 0.8
(property and casualty insurers' are mostly 0.6 to 1):

1. *The cost of equity* is the risk-free rate (4.5%) plus beta (1.1; banks' are mostly 1 to 1.3) times the risk premium (5%):
   placeholders, in yellow, and the cost of equity itself can be typed over.
2. *Each forecast period's equity charge* is the cost of equity times the tangible common equity at its start (for the period's
   share of a year); its **excess return** is net income to common shareholders less the charge.
3. *After the forecast* the bank earns the **return on tangible common equity after the forecast** -- the last forecast year's,
   on the equity at its start, in yellow -- on the tangible common equity at the end of the forecast, growing at the terminal
   growth rate (3%): the excess return of the year after, over the cost of equity less the growth. Type the cost of equity over
   that return to say the bank's advantage fades (then it adds nothing after the forecast).
4. *The value of the common shares* is today's tangible common equity plus the present values (at the cost of equity) of the
   forecast's excess returns and of those after it; over the diluted shares, the **value per share**. Under it: tangible book
   value per share, the value over it, and the **price to tangible book** of a bank earning the return after the forecast forever,
   (return - growth) / (cost of equity - growth) -- how banks are priced: one earning its cost of equity is worth its tangible
   book. With `:price`: the price over tangible book, the return on tangible common equity the price implies (growth + price to
   tangible book times the cost of equity less growth), price to earnings, and the value against the price.
5. A table at the bottom works out the value per share for costs of equity one and two points either side, and returns after
   the forecast two and four points either side: the two numbers a bank's value depends on most.

The Sensitivity tab, for a bank, draws beta, the risk premium, the terminal growth, the return after the forecast, and the growth
of loans, the efficiency ratio, and the federal funds rate (for an insurer, the growth of premiums and the loss ratio); and records
the Valuation tab's results.

#### Quality and risk: the Quality and Risk tab

(In `lisp_financial_quality.py`.) An ordinary company's sheet (and an asset manager's) has a tab, after the Cash Flow, of
measures of how sound its earnings and balance sheet are: each a formula of the statements in every period, the forecast's too,
so a forecast that piles on debt or lets receivables grow faster than revenue shows here.

| Section | What |
|---|---|
| Debt and interest | EBITDA (operating income plus depreciation and amortization); net debt (debt less cash and short-term investments) and net debt over a year's EBITDA (above 3 or 4 is a lot); **interest coverage**, operating income over interest (below 2 or 3 is thin); debt over equity; current assets over current liabilities. |
| Quality of earnings | Free cash flow over net income (well under 100% for years is a warning: earnings that don't become cash); the **accruals ratio**, net income less cash from operations over average assets (high accruals are the earnings most often reversed); stock compensation over revenue, a real cost that "adjusted" earnings leave out; the growth of the share count over a year (dilution, or buybacks); the cash conversion cycle, days of receivables and inventory less days of payables; the **incremental margin**; and, where reported, compensation over revenue. |
| Altman Z'' score | Altman's distress score for any company (his first was for manufacturers, and needs the market value of the shares): 6.56 x working capital / assets + 3.26 x retained earnings / assets + 6.72 x a year's operating income / assets + 1.05 x equity / liabilities. Above 2.6 is **safe**, below 1.1 **distress**, between **grey**. Retained earnings are as reported, and in the forecast the period before's plus net income less dividends and repurchases (as a company that retires the shares it buys back records them; one that holds them as treasury stock does not, so its score in the forecast is a little low). A company that doesn't report retained earnings to the SEC has none. |
| Piotroski F-score | Nine tests against the same period a year before, 1 for each passed: profitable, cash from operations above 0, return on assets up, cash from operations above net income, long-term debt over assets down, current ratio up, no more shares, gross margin up, revenue over assets up. 8 or 9 is strong, 0 to 2 weak. (Assets are at the end of each period here; Piotroski used those at the start.) |

#### Sensitivity analysis: the Sensitivity tab and its macro

(In `lisp_financial_sensitivity.py` and `apps_script/sensitivity.gs`.) The DCF's answer depends on guesses -- growth, margins,
beta, the terminal growth rate -- and a table at the bottom of the DCF tab shows only two of them at a time. The **Sensitivity**
tab asks the other question: *if each of these is uncertain, what range of values should I expect?* It runs the whole
spreadsheet many times, each time with a random value for each input you chose, and records the inputs and the results of each run.

The tab has, from the top:

| Part | What you fill in |
|---|---|
| Number of runs, Random seed | How many runs (1000 to begin with). A seed makes a run repeatable: the same seed gives the same runs; leave it empty for new ones each time. |
| Inputs | A row for each cell to vary: **Input** (a named range -- see *Data > Named ranges* -- or an address such as `DCF!B9`), **Distribution** (a drop-down list of fourteen), **Low**, **Average**, **High**, **Shape** (for three of the distributions), and a note of what it is. |
| Custom values | For an input whose distribution is *custom*: a row for each value it can take (**Input**, **Value**, **Chance**). |
| Correlations | A row for each pair of inputs that move together: the two inputs (drop-down lists of the inputs above) and their **correlation**, from -1 to 1. |
| Outputs | A row for each cell to record: a named range or an address. |
| Results | Everything below this title is the macro's: a summary of each column (mean, standard deviation, lowest, the 5th, 25th, median, 75th, and 95th percentiles, highest) and then a row for each run: its number, the value of each input, and each output. |

The distributions are meant to be easy to understand, not to be right in any deeper sense. Whichever one an input has, **no value is
ever below Low or above High**, and **Average is the mean** (or, for triangular and pert, the likeliest value). The **Distributions** tab of
a model's workbook lists them with what each of Low, Average, High, and Shape means; here they are in brief.

| Distribution | Low | Average | High | Shape | What it is |
|---|---|---|---|---|---|
| **uniform** | smallest | (not used) | largest | | Every value from Low to High is equally likely. |
| **triangular** | smallest | likeliest | largest | | The chance rises in a straight line from Low to Average and falls in a straight line to High. |
| **pert** | smallest | likeliest | largest | | Like triangular but smoother, with more of the values near Average and fewer in the tails (a beta curve; the mean is (Low + 4 Average + High) / 6). |
| **normal** | 2 deviations below | mean | 2 deviations above | | The bell curve, with deviation (High - Low) / 4, cut off at Low and High. |
| **lognormal** | smallest (above 0) | mean | largest | | Never negative, skewed to the right: the logarithm of the value is a bell curve with deviation (ln High - ln Low) / 4. For prices, and anything that grows by percentages. |
| **exponential** | where it starts | mean | where the tail is cut off | | Waiting times: many small values, a few large ones. |
| **gamma** | where it starts | mean | where the tail is cut off | above 0 | Skewed to the right, like the size of a loss. Shape 1 is the exponential; the bigger the Shape the more bell-shaped (deviation (Average - Low) / the square root of Shape). |
| **weibull** | where it starts | mean | where the tail is cut off | above 0 | Lifetimes. Shape below 1: the chance of a value falls steeply at first; 1 is the exponential; above 1 it rises to a hump (things wear out). |
| **beta** | smallest | mean (strictly between) | largest | above 0 | A proportion or a value between two limits. Shape is how tightly the values bunch round Average: 2 is very spread out, 50 is tight. |
| **discrete uniform** | smallest whole number | (not used) | largest whole number | | Each whole number from Low to High is equally likely, like a die. |
| **bernoulli** | value if it doesn't happen | mean | value if it does | | Two values only. The chance of High is (Average - Low) / (High - Low); with Low 0 and High 1, Average is the chance of a 1. |
| **binomial** | smallest whole number | mean | largest whole number | | Low plus how many of (High - Low) tries succeed, each with the same chance (that gives the mean). |
| **poisson** | smallest whole number | mean | largest whole number | | Low plus a count of random events with mean (Average - Low); counts above High are left out. |
| **custom** | | | | | The values and chances you list in the Custom values table: a recession at 20%, a base case at 60%, a boom at 20%. The chances are relative, so 2, 7, 1 mean 20%, 70%, 10%. |

(Lognormal needs Low above 0; exponential, gamma, and weibull need Average above Low; beta needs Average strictly between Low and High; discrete
uniform, binomial, and poisson need whole numbers for Low and High; a binomial has at most 100,000 tries.) The curves are computed by the macro
itself, and its values at many probabilities were checked against SciPy's quantile functions. A cut-off distribution is the original curve with the
part outside Low and High removed and the rest scaled up, so cutting a tail moves the mean a little.

A **correlation** makes two inputs move together (above 0) or against each other (below 0). The bell curves behind the draws are
correlated, and each is turned into its input's own distribution, so the distributions are as you chose and the correlation of the
values (as ranks) is close to what you gave -- a little less for the discrete distributions, whose many equal values cannot be ranked apart. Inputs not in the table are independent. Correlations that cannot all be true at once -- A and B at
0.9, B and C at 0.9, A and C at -0.9 -- are refused with a message.

A model's tab starts with five inputs, each centered on the model's own number: the revenue growth (or each of the first three segments'), the
gross margin (an asset manager's assets-under-management growth and fee rate instead), the DCF's beta, the equity risk premium, and the terminal
growth rate; and the DCF's results as outputs. Average is a formula (`=beta`), and Low and High are formulas of it (`=D14-0.25`), so
the table follows the model; type numbers over them to choose your own. (An assumption cell is the first forecast period's, and the later periods follow
it, so varying it varies the whole forecast.) Any other cell can be added -- a Google sheet's named ranges, or addresses -- in an empty row.

**The macro.** A spreadsheet cannot run itself many times, so a macro (a Google Apps Script) does it: for each run it draws the inputs,
types them into their cells, lets the spreadsheet work out everything that depends on them, reads the outputs, and adds a row. When
it finishes (or stops) it puts each input cell back as it was -- a number as a number, a formula as a formula. The Sensitivity Macro tab has the script in a
single cell and the steps to install it once, in *Extensions > Apps Script* (Google asks to allow it the first time, and you do: it is your own).
After a reload there is a **Sensitivity** menu: *Run Monte Carlo*, *Continue a run that stopped*, and *Put the inputs back as they were* (if a
run was cut off). You can also draw a button (*Insert > Drawing*) and assign the script `runMonteCarlo`. Google stops a script after six minutes, so
the macro stops itself at four, says so in the Status cell, and sets a timer to go on a minute later; a run's draws depend only on the seed and its
number, so the result is the same however many pieces it comes in. Each run takes however long the spreadsheet takes to recalculate and the
macro to type and read cells -- a second or so for a model this size -- so a thousand runs take some minutes, and the macro leaves the spreadsheet
to itself meanwhile.

Each fresh run deletes everything below the Results title and adds the rows it needs, so an earlier run's results (or a different number of runs) never leave anything behind. The summary formulas count the runs from the column's heading -- `=AVERAGE(OFFSET(B$72,1,0,100,1))` is the 100 cells under B72 -- so they follow the heading if rows are inserted above it, and the macro writes them again at the end of every run.

The macro does not know about the three-statement model. It does Monte Carlo analysis of any spreadsheet that has a tab called Sensitivity laid out
like this one (the name is at the top of the script). To use it on your own: `(sensitivity-workbook creds "My analysis")` makes a spreadsheet with an
empty Sensitivity tab and the macro tab; copy your model's tabs into it (right-click a tab, *Copy to*), name the cells you vary and record, and fill
in the tables. Or copy the Sensitivity tab and install the script in the spreadsheet you have.

```lisp
(sensitivity-workbook creds "Loan model" :runs 500)    ; an empty Sensitivity tab and the macro tab, in a new spreadsheet
(display (sensitivity-macro))                          ; the macro's text, to save in a file or paste into Extensions > Apps Script
```

#### `(sensitivity-workbook creds title [:runs n])`
Makes a spreadsheet with an empty Sensitivity tab (`:runs` is its number of runs; 1000 if you don't say), the Distributions tab that
explains the distributions, and the Sensitivity Macro tab, and returns its address, as a string. You need to be signed in to Google: `(google-login creds)`.

#### `(sensitivity-macro)`
The macro's text, as a string: the same as the file `apps_script/sensitivity.gs`.

**What has not been tried.** The macro runs here against a stand-in for Google's `SpreadsheetApp`, with the distributions checked against sampled means and spreads and (all but the first three) against SciPy's quantile functions,
the correlations against sampled ones, and a whole run (including stopping and continuing, mistakes in the tab, and putting the inputs back); the tab has
been made in a real spreadsheet and its formulas checked there. Running the macro inside Google -- how fast a recalculation is, and the permissions it asks for -- has not
been.

### Screening companies

(In `lisp_company_screen.py`.) `compare-companies` looks closely at a few companies; `company-screen` is how to find the few. It is a
table of **every company whose stock trades**, down to the very smallest -- about 7,300, of which some 1,700 are worth less than $25
million -- with what each is priced at, what it earns, what it owes, and how it ranks in its own industry.

They are the stocks that Schwab knows of the database's table `ticker_industry` (about 4,600), and of the SEC's list of companies. One that only the
SEC lists -- most of the smallest, those that trade over the counter, foreign companies, and those new to the market -- has the industry `not
classified`, and no value rank or quality rank, since those are places within an industry. A few of Schwab's market values for shares over the
counter are far wrong (a foreign company's, mostly): look before you believe one. The stocks of blank-check companies are there too.
Before you buy a very small company, look at `dollar volume a day`: what you mean to buy should be a small part of it.

```lisp
(define stocks (company-screen creds))                       ; a minute or two the first time in a day, half a minute after
(define good-and-cheap
  (table-filter stocks
                (vector-and (vector> (table-column stocks "market cap ($M)") 500)
                            (vector> (table-column stocks "value rank") 80)
                            (vector> (table-column stocks "quality rank") 80)
                            (vector= (table-column stocks "income check") 1))))
(display-table (table-select good-and-cheap '("ticker" "name" "industry" "market cap ($M)" "value rank" "quality rank"
                                              "price/earnings" "EV/EBITDA" "free cash flow yield %" "debt/equity")))
(compare-companies creds '("SFM" "WMT" "COST" "KR"))         ; then look closely at one, beside others in its business
```

#### Making the filter with a form: `filter-builder`

(In `lib/filter_builder.lsp`; it works without loading it.) Rather than typing the `vector-and`, you can build it in a notebook:

<!-- not run by the tests -->
```lisp
(define builder (filter-builder stocks :name "good-and-cheap"))
builder                                          ; the form
(display-table (good-and-cheap stocks))          ; in a later cell, after pressing "Make the function"
```

#### `(filter-builder table [:name "my-filter"])`
A form for making a function that chooses rows of any table. Pick a column from the menu, `>`, `<` or `=`, type a number, and press
**Add clause**, as many times as you like. Under the menu are the column's lowest number, 25th percentile, median, 75th percentile and highest, to help you choose. The menu also
has the columns of text or dates that have fewer than 200 distinct values, such as the industry: for those, a menu of the column's values
takes the place of the box for a number, and for text the switch is `=` or `/=` (not equal). Each clause has a button that takes it away,
and to its right what its column has and how many rows pass that clause by itself. Under the clauses is how many rows pass them all.
**Make the function** defines a function with the name in the name box, and shows its code, which you can copy into a cell to keep:
`(good-and-cheap table)` gives the rows of a table that pass, so it works on tomorrow's screen too. A missing value passes no clause,
except `/=`.

#### `(filter-builder-function builder)`, `(filter-builder-code builder)`
The function that the form's clauses come to now, and its code as text.

#### `(company-screen creds [:industries i :least-market-cap m :most-market-cap m :database path])`
The table, the largest company first. `:industries` is the name of an industry, or a list of them, as `ticker_industry` has them (an
error lists them if one isn't there); `:least-market-cap` and `:most-market-cap` are in dollars; `:database` is as for
`compare-companies`. You need to be signed in to Schwab (`schwab-login`), and the credentials file needs `sec_user_agent`.

| Columns | What they are |
|---|---|
| `ticker`, `name`, `industry`, `statement template`, `FMP sector`, `FMP industry`, `exchange`, `OTC tier`, `market cap ($M)`, `price`, `last trade`, `recent price`, `dollar volume a day` | `industry` is the database's (`ticker_industry`), which the ranks are within; `statement template` is the kind of model `three-statement-model` uses: `"bank"` (banks and thrifts), `"insurer"` (property and casualty insurers and reinsurers), `"reit"` (a REIT that owns buildings), `"consumer-lender"` (a lender the SEC puts in an industry of lenders: FMP's "Financial - Credit Services" also has payment networks, so the SEC's industry code is looked up for them) or `"general"` (all others: life insurers, mortgage REITs, asset managers), by the database's industry, so a company the SEC classes differently may be modeled otherwise, and the model itself falls back to `"general"` for a company whose filings lack the lines its template needs; `FMP sector` and `FMP industry` are as Financial Modeling Prep names them. The rest are from Schwab: `OTC tier` is the tier of a stock traded over the counter (`"OTCQB"`, `"Pink Limited"`, `"Expert Market"` and so on; empty for a stock listed on an exchange, `"unknown"` if Schwab doesn't say; see `schwab-quote-details`), which screens saved before December 28, 2026 don't have; `last trade` is the day of the trade the price is of, and `recent price` is 1 if that was today or the trading day before, 0 if it is older, and empty if it isn't known (also not in the older screens); the market value is the whole company's, all its classes of shares; the volume is an average of 10 days |
| `value rank`, `quality rank` | Its place in its industry, 0 to 100, the best 100: see below |
| `momentum rank`, `momentum %`, `volatility %` | How much the price rose over a year, leaving out the latest month, and its place among **all** stocks, 0 to 100; and how much the price moves from week to week (the last 26 weeks, as a year's). See "How the price has moved" below |
| `price/earnings`, `price/book`, `price/tangible book`, `price/sales`, `EV ($M)`, `EV/EBITDA`, `EV/operating income` | Multiples (EV is enterprise value: the market value plus debt, less cash and short-term investments). Empty where what they are of isn't above 0. `price/tangible book` is only for banks and thrifts: see "The ranks" |
| `earnings yield %`, `free cash flow yield %`, `dividend yield %`, `buyback yield %` | Percentages of the market value. A yield isn't empty for a company that lost money: it is below 0 |
| `revenue ($M)`, `net income ($M)`, `revenue growth %`, `EPS growth %` | Income over the last four quarters; the growth is Schwab's, over the four before (that of earnings is empty after a loss) |
| `gross margin %`, `operating margin %`, `net margin %`, `return on equity %`, `return on assets %`, `operating return on capital %` | The last is operating income, before taxes, over equity and debt less cash |
| `debt/equity`, `net debt/EBITDA`, `interest coverage`, `current ratio` | Interest coverage is operating income over a year's interest |
| `beta`, `below 52-week high %`, `next ex-dividend`, `options` | `next ex-dividend` is the first day, today or later, that the stock trades without its next dividend: the day declared, or if none is yet, Schwab's estimate. `options` is 1 if options on the stock are listed, 0 if not |
| `analysts`, `usual analysts`, `analysts buying %`, `price/estimate`, `to price target %`, `price targets`, `targets from`, `next earnings`, `last earnings`, `beat estimates (last 4)` | How many analysts estimate the company's earnings for next year, how many estimate those of the companies of about its size (the median of the 50 just larger and the 50 just smaller), the part of the firms that rated it in the last year who rate it a buy, the price over next year's average estimate of earnings per share, how far the average of the price targets analysts set most recently is above the price, how many targets that is and when they were set, the days of its next earnings report and of its latest, and how many of its last four reports beat the estimate of earnings per share. From Financial Modeling Prep: see below |
| `debt from`, `SEC`, `income check`, `income to` | What to trust: see below. `income to` is the day the last four quarters end |

**Where the numbers come from, and what they are of.** Prices, growth, gross margin, the current ratio, and beta are Schwab's. The
rest is worked out from what the companies reported to the SEC, read a line at a time for every company at once. Income is of
**the last four quarters** reported, cash flows and interest of **the latest fiscal year** (the quarterly ones aren't to be had this
way), and cash, debt, and equity at the latest quarter. Schwab has ratios of its own, but many are wrong (its operating margin is
the net margin again for most companies), so they aren't used.

**What to trust.** A screen of thousands of companies finds mistakes as surely as bargains, so look at these columns first:

- `income check` is 1 if the net income agrees with Schwab's earnings per share (the same sign, and within a factor of 2), and 0 if
  not (about one company in ten). Some companies' filings have mistakes typed into their data -- a net income in the wrong units,
  a loss without its minus sign. The ones that their own quarters contradict are left out; this marks the rest. Many of the 0s are right,
  and Schwab's the older number: look into it.
- `debt from` is `"SEC"`; or, for a company whose debt isn't under the names looked for (about a third of those with debt), `"FMP"`: the
  total debt on its latest balance sheet as Financial Modeling Prep has it, less the leases FMP counts in it (the SEC's debt lines leave
  them out too); or, without that, `"Schwab"` for an **estimate**: Schwab's ratio of debt to capital, less the company's operating leases,
  which Schwab counts as debt for some. FMP's total counts the debt of a finance arm: Ford's is $163 billion, most of it Ford Credit's,
  and Deere's $61 billion. That debt is paid with the loans the finance arm makes, not with the EBITDA, so for such a company the enterprise
  value and the ratios of debt look worse than the business is (Ford's EV/EBITDA is about 20).
- `SEC` is 0 for a company the SEC hasn't in dollars: a foreign company that reports in its own currency, mostly. It has only
  Schwab's columns.

**What FMP says.** The sectors and industries, what analysts say, the earnings reports, and some debt come from Financial Modeling Prep
(a paid plan: see "Financial Modeling Prep" above), which the updater on Cloudflare (`cloudflare/schwab-updater`) asks about a share of the
stocks each day, so that each stock is asked every 28 days. It keeps the answers in the database: `analyst_estimates` (the estimates for
each fiscal year not over, and how many analysts made them), `analyst_ratings` (the firms that rated the stock in the year before, by
their latest rating, as a buy, a hold or a sell), `price_targets`, `price_target_summaries` (how many targets were set in the last month, quarter and
year, and the average of each), `earnings_reports`, `balance_sheets`, and `stock_profiles` (sector and industry); `fmp_asked` has the day each stock was last asked. The estimates, ratings and price targets of each time are kept, so in time
they show how they have changed. A database without these tables (the Mac's own) leaves the columns empty. The estimates `company-screen`
uses are of **next year**: the first fiscal year that ends at least six months from today. A company that few analysts follow may be one
the market has overlooked:

- `analysts` is 0 for a stock no analyst estimates, and empty for one the database hasn't asked about (or a database without the tables, such as the
  Mac's own). Small companies have few analysts (of companies under $300 million, the typical one has 1, and about a third none), so compare
  `analysts` with `usual analysts`, not with a fixed number.
- `to price target %` is of the targets analysts set lately: the average of those set in the last quarter, or if none were, in the last
  year (`price targets` is how many, `targets from` which), and empty if none was set in the last year. It is the `"recent"` of
  `fmp-price-target`, not its consensus, which mixes old targets with new. A stock the updater last asked about before it asked for these
  (before 2026-12-15) has the consensus, and `targets from` says `consensus (all ages)`, until it is asked again, within 28 days.
- `next earnings`, `last earnings` and `beat estimates (last 4)` are as `fmp-earnings` gives them, as of the day the stock was last asked about. A next
  report's day is an estimate until the company announces it, and can move.
- `price/estimate` is the price over the average estimate of next year's earnings per share: a price / earnings that looks past what the last four
  quarters had in them. Blue Bird is 4 times its last four quarters' earnings, which had a gain in them, and 19.5 times next year's estimate. It is
  empty if the estimate isn't above 0, or the company reports in another currency, since the estimates are in it too: Alibaba's are in yuan,
  though its stock trades here in dollars.
- **The studies disagree on whether few analysts means a bargain.** Early ones found neglected stocks did better; later ones found that was
  their small size, and one (Lee and So, 2017) found that stocks with *more* analysts than usual for their size did better, perhaps because
  analysts choose to follow stocks they think are cheap. It is a reason to look at a company that ranks well on the rest.

Banks, insurers, and other financial companies have no enterprise value, operating income, or debt here: debt is their raw material. Banks
have no revenue either; `small-bank-screen` has more of what matters for them.

**The ranks** are in the company's own industry -- among all its companies, whatever sizes you ask for -- since what is a high price or a
low margin depends on the business. Each is the average of the company's ranks by three measures (two, if one is missing):

| | An ordinary company | A financial company |
|---|---|---|
| `value rank`: the highest is the cheapest | Earnings yield, free cash flow yield, operating income over enterprise value | Earnings yield, book value over market value (a bank's or thrift's **tangible** book value) |
| `quality rank`: the highest is the best | Operating return on capital, operating margin, equity over equity and debt | Return on equity, return on assets |

A bank's tangible book value is its stockholders' equity less goodwill, other intangible assets, and preferred stock. Goodwill is what a bank paid for
other banks above what their books showed; it can't be sold, or lent, and a bank that has bought many others looks cheap by its book value and isn't. Prosperity
Bancshares, at 0.76 times its book value and 1.55 times its tangible book value, falls from the 56th place in a hundred to the 20th. A company that gives its
goodwill only at the end of the year has that amount taken off, and one that never gives it to the SEC as a number of its own (Cullen/Frost) has none taken
off, so look at a bank that interests you in `small-bank-screen`, which has the Call Reports too. (Screens saved before December 23, 2026 ranked banks by their whole book value.)

A net income that fails the income check is left out of them, and an industry with fewer than 5 companies has none.
A rank says nothing of the industry: where most companies lose money, one at 400 times its earnings ranks high for value, so look at the
multiples too. A company that is cheap
and good by these is where to begin to look, not the end: a price is often low for a reason that last year's numbers don't show.

**How the price has moved** (`momentum %`, `momentum rank`, `volatility %`) is worked out from the database's weekly prices, without
dividends. Momentum goes with the value rank: a cheap stock that is still falling is often cheap for a reason that last year's earnings don't
show. Stocks that rose over a year have, on the whole, gone on rising for some months; but not always, and after the market itself has fallen a long
way it has often been the stocks that fell most that rose most. The latest month is left out because moves over one month tend to turn around. The
columns are empty for a stock listed less than a year, and for one whose prices in the database are from before and after a split (or a spin-off):
the updater doesn't go back and change old prices, so `company-screen` checks them against Schwab's range of the last 52 weeks.

#### `(rank-in-groups column groups [:lowest-best #t])`
Ranks of your own: each number's rank among those of its group, from 0 (the worst) to 100 (the best), as a vector. The highest number is the
best, or with `:lowest-best #t` the lowest; equal numbers share a rank; and it is NaN for a NaN, and in a group with fewer than 5.

```lisp
(rank-in-groups (vector 10 20 30 40 50 7) (vector "a" "a" "a" "a" "a" "b"))          ; => #(0.0 25.0 50.0 75.0 100.0 nan)
(define growth-rank (rank-in-groups (table-column stocks "revenue growth %") (table-column stocks "industry")))
(define debt-rank (rank-in-groups (table-column stocks "net debt/EBITDA") (table-column stocks "industry") :lowest-best #t))
```

### Choosing companies, and checking the choice

(In `lib/company_screens.lsp`; its functions work without loading it.) `company-screen` has every company; these choose from it, and keep copies
of it, so that in time you can see whether the choice was any good.

<!-- not run by the tests: it needs a Schwab sign-in -->
```lisp
(define stocks (company-screen creds))
(define candidates (company-screen-candidates stocks))       ; cheap, good, and rising
(display-table (table-select candidates '("ticker" "industry" "value rank" "quality rank" "momentum rank" "price/earnings")) '() :max-rows 50)
(company-red-flags creds "SFM")                              ; then look into each one that interests you

(define screens (screens-database creds))                    ; the screens Cloudflare has saved, one a month
(saved-company-screens screens)                              ; their days
(show-company-screen-results (company-screen-results screens))
```

#### `(company-screen-candidates stocks [:least-value-rank r ...])`
The companies that are cheap, good, and rising, a few dozen of them: a place to begin reading, not a list to buy. Each limit can be changed:

| Keyword | Unless you say | |
|---|---|---|
| `:least-market-cap`, `:least-dollar-volume` | 1000, 10e6 | millions of dollars; dollars traded a day |
| `:least-value-rank`, `:least-quality-rank` | 75 | the top quarter of its industry by each |
| `:least-momentum-rank` | 50 | the upper half of all stocks; 0 for any, or none known |
| `:most-price-to-earnings`, `:most-price-to-estimate` | 25, 20 | a rank only compares a company with its industry: one at 400 times its earnings can rank high |
| `:least-free-cash-flow-yield` | 4 | percent |
| `:most-net-debt-to-ebitda` | 3 | |

It also leaves out a company that fails the income check. The limits on next year's estimate, free cash flow, debt, and the dollars traded, and the income
check, count only where they are known: a bank has no free cash flow here, and a screen of a day in the past (below) has no estimates, volume, or income
check, so an empty cell doesn't leave a company out.

#### `(save-company-screen stocks path [:day d])`
Keeps the table in a SQLite file, as the screen of today (or `:day`); a second one on a day replaces the first. Save the whole screen, not just the
candidates, since the rest are what they are compared with. `(saved-company-screens path)` is a table of the days saved, and
`(saved-company-screen path day)` is the screen of a day, as it was. (The screens on Cloudflare, below, are saved by its own updater, not by this.)

#### `(screens-database creds)`
The screens saved on Cloudflare, one a month: a value to give where the path of a file of screens goes, in `saved-company-screens`,
`saved-company-screen` and `company-screen-results`, so they can be read from any computer whose credentials file has `financial_database_url` and
`financial_database_key`. It is read-only.

The Worker in `cloudflare/schwab-updater` makes them by itself. After each morning's update it looks whether this month has a screen, and if not makes one, with
this same `company-screen`, as it is on GitHub that day. It needs the Schwab sign-in, so if that has run out on the first of the month the screen is of the first day
after you sign in again. A screen of fewer than 3,000 stocks is missing something, and isn't saved; the next morning tries again. The Worker's page has a line
in its log for each. To keep screens of your own as well, of other days, use `save-company-screen` with a file.

#### `(company-screen-results path [:choose f :among g])`
For each saved screen but the last, how the stocks chosen from it had done by the next one: a table of `from`, `to`, `chosen` (how many), `gone` (how
many of them aren't in the next screen), `chosen return %`, `all return %`, and `difference %`. `:choose` is a function of a screen's table that gives some of its
rows (`company-screen-candidates`, unless you say); `:among` is another, for what to compare with instead of every stock. To see whether
momentum adds anything, or to compare with large companies only:

<!-- not run by the tests: it needs screens saved over some months -->
```lisp
(company-screen-results "screens.db" :choose (lambda (screen) (company-screen-candidates screen :least-momentum-rank 0)))
(company-screen-results "screens.db" :among (lambda (screen) (table-filter screen (vector> (table-column screen "market cap ($M)") 1000))))
```

The returns are averages, each stock counting the same: the price's gain and the dividend yield for the time between. A stock whose number
of shares changed by 30% or more is taken to have split, and its return is of its market value. Costs and taxes are left out, and so are the stocks that
are gone, which were bought by another company, mostly, or failed: look at what became of them.

`show-company-screen-results` says what the periods come to, and how sure that is: the average difference a period, and its standard error (how much
that average would vary from one run of luck to another). An average less than two standard errors from 0 is one that luck alone could well have made.

**Why save them at all.** It is easy to find a rule that would have worked in the past, by trying rules until one does, and a screen of today's companies
tested on old prices leaves out the ones that failed. A saved screen has only what was known on its day. It takes patience: with returns as uneven
as stocks' are, two years of months only begins to tell skill from luck.

#### Screens of days in the past: `(past-screens-database creds)`
Until there are years of saved screens, a rule can be tested on screens of past days, made again from what was known then. Those of the first of each month
from January 2019 to December 2026, 96 of them, with companies of every size, are in a database on Cloudflare. `(past-screens-database creds)` is that
database, to give where the path of a file of screens goes:

<!-- not run by the tests: it reads the databases on Cloudflare -->
```lisp
(define past (past-screens-database creds))
(define results (add-benchmark-returns (company-screen-results past) creds "SPY"))
(show-company-screen-results results)
(show-company-screen-results (company-screen-results past :choose (lambda (screen) (company-screen-candidates screen :least-momentum-rank 0))))
```

The screens of 2019 have no momentum rank, since the prices begin in December 2018, so `company-screen-candidates` finds nobody by momentum before 2020.

No screens are added to this database. The prices in each are on the footing of the shares of the day they were made, December 25, 2026, and so is what
became of each stock, so a screen made in a later month wouldn't fit with them. From December 2026 on there are the screens that Cloudflare saves each month
(`screens-database`, above), which are better evidence: they have nothing in them that wasn't known on the day.

#### `(company-screen-backtest creds path [:from d :to d :months 1 :least-market-cap 0 :dividends #t :database db])`
Makes such screens yourself, in a file: after a change to `company-screen`, say, or of other days. It saves the screen of the first day of
every `:months`-th month from `:from` (January 1, 2020, the first such day with a year of weekly prices before it, for momentum) to `:to` (today), as
`company-screen-as-of` makes it. A day already in the file is skipped, so a stopped run carries on. The first run takes a few minutes a
screen, and about 45 more for the dividends and the splits; another the same day, much less. (EDGAR's index of the filings of a quarter that is over is kept
for a year.) Make all the screens you mean to compare in one go. `:database` is one with the weekly prices, if not the one on Cloudflare.

<!-- not run by the tests: it takes hours -->
```lisp
(company-screen-backtest creds "past.db" :from (date 2019 1 1))
(show-company-screen-results (company-screen-results "past.db"))
```

To put them on Cloudflare in place of those that are there, run `python3 load-past-screens.py past.db` in `cloudflare/schwab-updater`.

`(add-benchmark-returns results creds "SPY")` adds a column of what
a fund returned in each period, dividends and all, and `show-company-screen-results` compounds it with the rest.

`(company-screen-as-of creds date [:least-market-cap m :dividends #t :database path])` is the table `company-screen` would have made on the day, from
what was known then:

| | As of the day |
|---|---|
| The SEC's figures | Only the periods whose report had been filed before it: a period is known from the first quarterly or annual report (10-Q, 10-K, 20-F, 40-F) the company filed after it ended, by EDGAR's index of every filing. For a company not in the index, from a week after the deadline: 52 days after a quarter, 97 after a year |
| The price | The close of the last week that ended before it, from the database's weekly prices |
| The market value | Today's, moved by the price since, and by the change in the number of shares, allowing for the splits between, as Financial Modeling Prep lists them (only those after the filing that has the count: one filed after a split allows for it already). A company with more than 4 times as many shares now is valued at its shares then times the price then; one with more than 4 times as many then is left out, as a mistake. A count under 500,000 was filed in thousands. For a stock FMP has no splits for, a change of more than a third is taken for a split, and not counted |
| The number of shares | The count on the cover of the latest report. It is checked against the quarter's diluted shares, since companies make mistakes in both (ShockWave Medical gave a count a thousand times too big): if the values they give differ more than twice, and the cover's is more than 10 times the company's *public float* or less than half of it, the one nearer the float is used. (The float is what the shares that insiders don't own were worth, as its annual report says. It is moved by the price since; one far from the company's other years' is a mistake itself, and isn't used.) A value more than 50 times the float, or less than a tenth of it, can't be put right, and the stock is left out. So is a company that has just gone public, unless its cover has a count: its diluted shares are an average with the months when it had few |
| Foreign companies | The share that trades may stand for several ordinary ones, which the SEC has the count of. Schwab's market value of today allows for it. For the five that have stopped trading, a list in the program says how many (Shire 3, MiX Telematics 25, Verona Pharma 8, Orchard Therapeutics 10, Freeline 15) |
| `price` and `price as it traded` | `price` is on the footing of today's shares, to compare with other days'. What a share sold for that day is in the other: a stock that has done a reverse split of 1 for 10 since sold for a tenth of its `price` |
| Splits Schwab missed | When a week's move is about what a split FMP lists would make it, the prices before it are put on the footing of the shares after it, as the updater on Cloudflare does for the splits since September 2026 |
| Momentum and volatility | As `company-screen` has them, to the day |
| The dividend yield | The dividends of the year before it (Financial Modeling Prep's), over the price |
| `OTC tier` | Not known: `"unknown"` for a stock that trades over the counter now, and empty for the others |
| `last trade`, `recent price`, analysts, the next earnings, the volume, gross margin, current ratio, beta, the income check | Empty: there is no record of them then |

**The stocks that no longer trade.** A test of the stocks that trade now leaves out every company that failed since, and every one that was
bought, so its returns are of survivors, better than anyone could have had. The database on Cloudflare has the others too (about 1,750), in its table
`delisted_stocks`, with their weekly prices to their last day, and `company-screen-as-of` finds them there. A job on Cloudflare looks for more on the 20th
of each month, and looks again at those that stopped in the last year, since later filings tell better how a stock ended:

1. **Who.** Every company that filed a quarterly or annual report since January 1, 2018, by EDGAR's index, that isn't in the SEC's list of
   companies whose stock trades today.
2. **Which were stocks.** Financial Modeling Prep's profile of each, found by its SEC number: kept if its stock was on the New York Stock Exchange,
   Nasdaq, or the American Stock Exchange and no longer trades, and it wasn't a blank-check company, an ETF, or a fund. One whose old ticker has since been
   given to another stock is left out, and of several that had one ticker (a company put under a new one, say), the one whose stock stopped last is
   kept. Of a company that Financial Modeling Prep doesn't know, the ticker and the exchange are read from the
   cover of its last reports.
3. **Its prices** (FMP's, to its last day, as weekly closes) and **its industry**: the one the database's list gives most often to today's companies in
   the same FMP industry. A company that was bought has no prices after the day its exchange gave notice that its shares were no more: any under its
   ticker are of another company, which took it over. (Gannett's ended on November 20, 2019, and those of `GCI` after that are of the company that
   bought it, and took its name too.)
4. **How it ended**, from the filings of the year before and after its last day, by the first of these that fits:

| `how it ended` | Because | `value when it stopped` |
|---|---|---|
| `bankrupt` | It reported a bankruptcy (an 8-K's item 1.03) | 0: shareholders mostly get nothing |
| `bought` | It reported a change in control (item 5.01); or its exchange, in its notice that it was dropping the stock (Form 25-NSE), says that the shares were exchanged for cash or for other shares; or, with no notice, it filed the papers of a merger, a tender offer or going private, and its last price was at least 80% of its highest of its last two months (the price of a company whose merger failed falls) | Its last price, about what the buyer paid |
| `renamed` | It went on reporting for more than half a year, and nothing says that its stock left an exchange: only its ticker changed (Harsco, `HSC`, became Enviri, `NVRI`) | Its last price |
| `other` | None of these: dropped by its exchange, or it left it, or stopped reporting | 70% of its last price: such stocks have lost about 30% more after leaving an exchange, on average (Shumway, 1997) |

A screen of a day in the past then has each of them that still traded on the day, valued at the SEC's shares times its price, with those three columns,
which are hindsight, and not for choosing. (One whose old ticker has had a split since is left out: its prices have been adjusted for another company's
split.) `company-screen-results` counts a chosen stock that stopped trading at what its holders got. The endings are rough: a company that sold its
business and paid its shareholders out comes out as `other`, and so is counted at 70% of its price.

**What else makes such a test look better than it was.**
- **Restated figures.** The SEC's frames have each figure as it was last filed: one a company restated later is the new one.
- **Today's industries**, by which the ranks are worked out.
- **Rules fitted to the past.** Every rule tried on the same two years makes the best of them look better than it is. Choose the rule first,
  and try few.

**What it found, run on December 25, 2026.** The screens of the first of each month from January 2020 (the first with a year of prices
before it, for momentum) to December 2026, 83 months, from eight years of Schwab's weekly prices and the stocks that stopped trading
(above), each choice held a month, every stock counting the same, compared with every stock over $1 billion that the screen
could value (equally weighted, as the chosen are) and with SPY (dividends included):

| Chosen | Stocks | A year | Better a month than all over $1 billion | Better a month than SPY |
|---|---|---|---|---|
| `company-screen-candidates`: cheap, good, and rising | about 32 | 18.9% | +0.64 points (standard error 0.33) | +0.40 (0.44) |
| The candidates without the momentum rank | about 52 | 17.8% | +0.57 (0.26) | +0.32 (0.41) |
| Value rank 80 or more | about 321 | 12.7% | +0.18 (0.15) | -0.06 (0.36) |
| Quality rank 80 or more | about 190 | 11.9% | +0.11 (0.16) | -0.14 (0.31) |
| Momentum rank 80 or more | about 422 | 14.0% | +0.33 (0.29) | +0.08 (0.41) |
| Every stock over $1 billion | about 2,000 | 10.0% | | |

SPY made 14.2% a year. Year by year, the candidates, all over $1 billion, and SPY:

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| The candidates | 12.3% | 39.7% | -6.0% | 26.8% | 22.7% | 26.0% | 14.6% |
| All over $1 billion | 20.3% | 17.4% | -19.9% | 19.9% | 13.0% | 12.7% | 11.6% |
| SPY | 18.3% | 28.7% | -18.2% | 26.2% | 24.9% | 17.7% | 8.3% |

The table compares with companies over $1 billion because the candidates are all that large: that takes the `:among` shown above. Without it, `company-screen-results`
compares with every stock down to the smallest, which made 10.6% a year, but unevenly: the candidates did better by 0.55 points a month, with a standard error of
0.43, so the same choice looks less certain.

What it says, and how sure it is:

- **Against the average large stock**, the candidates did better by about 0.6 points a month, with the momentum rank or without it: about two
  standard errors from 0 (2.0 and 2.2), which luck makes now and then. Cheapness, quality, or momentum alone did less, none of them by two standard errors.
- **Against SPY**, they did better by a third of a point a month or a little more, but that is less than one standard error: luck could well have made it. SPY
  counts each company by its size, and the largest companies did best in these years, which no screen of cheap companies would have owned.
- **They fell far less in 2022** (-6% against SPY's -18%), and lagged in 2020's rebound from the crash.
- **The stocks that stopped trading** changed the returns only a little (without them the candidates made 18.9% a year too, and all over $1 billion 10.3%), since few
  companies over $1 billion fail in a month; but the earliest years' are the least complete (FMP has none of the companies that stopped trading before 2021,
  and the SEC's covers give only some of their tickers).
- **Five rules were tried.** The best of five looks better than it is: 2.2 standard errors from the best of five is weaker than from one rule
  chosen first.
- **Mistakes in the figures were corrected twice.** Until December 24 the screens left out the companies that later issued many more shares, most of which did
  badly: with them, the stocks over $1 billion made about 10% a year and not 10.5%. On December 25 the market values of about 570 companies
  changed by more than three times (share counts filed a thousand times too big, splits that nobody lists), and the endings of some forty stocks were put right.
  That moved the returns above by a point a year at most, and changed nothing that they say.

Left out of every screen, as data that can't be trusted: a stock the SEC has no share count of, then or now (mostly foreign companies, which the screen
can't rank anyway, and a few that report their shares by class, such as Visa); one that had more than 4 times as many shares then as now; one worth
less than a twentieth of its stockholders' equity (its price or its count is wrong); one that moved 5 times over in a week of the year before; and one whose prices don't fit Schwab's 52-week range today. Every stock's prices start on the same week,
so that the stocks that stopped trading, whose prices are older, don't have a momentum before the others. Costs and taxes are left out; a
month's 30 stocks bought and sold each month would cost something. Read it as some evidence for cheapness, and no proof of the rest.

### A brief on a company

(In `lisp_company_brief.py`.) When a screen turns up a company you have never heard of, `company-brief` says what it is, in a page: what it
does, how big it is and how much of its stock trades, its last four quarters, what it is priced at, what analysts and insiders are doing, and
the **red flags** found, each with why it may matter -- and what has happened around it: **actions by its regulators**, the headlines of
its **press releases**, its **8-Ks** by item, and the **news**. It needs a key from a paid plan of Financial Modeling Prep (`"fmp_api_key"`,
see "Financial Modeling Prep"), and `"sec_user_agent"` for the SEC's list of the company's filings. It works for any company; the regulators
matter most for banks and other financial companies.

<!-- not run by the tests: it needs FMP and the SEC -->
```lisp
(company-brief creds "HFFG")                       ; prints the brief
(company-red-flags creds "HFFG")                   ; just the red flags, a list of text
(company-events creds "KEY")                       ; regulators' actions, press releases, 8-Ks and news, a table, newest first
(map (lambda (ticker) (cons ticker (length (company-red-flags creds ticker)))) '("SFM" "HFFG" "BYND"))
```

#### `(company-brief creds ticker)`
Prints the brief, in sections:

| Section | What it has |
|---|---|
| (the heading) | The name, exchange, industry and sector, country, when it was listed, employees, chief executive, and website |
| What it does | FMP's description of the business |
| Size and trading | The price, market value, the last year's range and how far below the high it is, dollars traded a day, and beta |
| The last four quarters | Revenue and its growth on the four quarters before, gross and operating margins, net income; cash from operations, free cash flow, pay in stock, dividends and buybacks; cash, debt (leases left out), and equity at the end |
| What it is priced at | Times its last four quarters' earnings, times next year's estimated earnings, times EBITDA (counting debt less cash), and the dividend |
| Its bank, or banks | For a company that owns one: what its Call Reports to the FDIC say (see below) |
| Analysts | How many estimate next year's earnings, the firms that rated it in the last year and how, the average of the price targets set in the last quarter (or year), and the consensus of all of them and its range, the next earnings report, and how often it beat the estimate |
| Insiders | What its officers and directors bought and sold on the open market in the last year (Form 4) |
| Actions by regulators | The last three years' (see below): date, regulator, headline, link |
| Press releases | The headline of each press release filed as an 8-K's exhibit 99.1 in the last six months, linked to the exhibit |
| 8-Ks | Each 8-K of the last year by its item numbers and what they are, with a link; the serious ones marked `!` |
| Other filings | Late-filing notices (NT 10-K, NT 10-Q), notices of leaving an exchange or of deregistering, and comment letters from the SEC's staff |
| In the news | The last 45 days' headlines from FMP, Google News and The Motley Fool, without repeats. Of the stories Google News finds with the company's name, only those whose headline names it (or gives its ticker, as `NASDAQ:CZNC`): for a small company, most of the rest are about something else |
| Red flags | Each one found, and why it may matter |

**A bank's brief** has the figures a bank is judged by, from its latest Call Report, which every bank files, whether or not its stock is
registered with the SEC. Pontiac Bancorp's isn't, so without them its brief has no earnings and no book value. They are the same figures as
`small-bank-screen`'s (above): assets, loans and deposits; the earnings of four quarters, the return on assets and on tangible equity, and costs as a percent of revenue; capital,
and how much tangible book value has grown; what it pays for deposits, and the part of them that isn't insured; bad loans, and what is set aside for them; the real estate loans against capital;
and house prices and late mortgages where it lends.
What it is priced at then includes the price to its tangible book value, and to its earnings where there are no statements. The holding company's figures are used where the Federal Reserve or
the SEC has them, and the brief says whose they are. A `Careful` note tells you if FMP's market value and Schwab's are far apart, since one of them has the wrong number of shares: Bank of Utica looks
to be priced at 0.08 times its tangible book value by FMP's, which counts one of its two classes of shares. Statements more than 400 days old are left out
(FMP's of a bank that left the SEC may be of 2008).

The sections of what has happened are each from a free list or feed, read as anyone could read it: nothing past a paywall, and no sign-in. A source that is down,
or refuses, is a note at the end of those sections (`Not checked, or only partly: ...`); the rest of the brief is still there.

| Regulators | Where | What is read |
|---|---|---|
| SEC | sec.gov's lists of litigation releases, administrative proceedings and trading suspensions | the newest 300, 300 and 100: months, not years, for the first two |
| Federal Reserve | its feed of press releases about enforcement actions | the feed's recent ones |
| OCC | its enforcement actions search (apps.occ.gov) | every action against an institution named like the company, linked to its PDF where the OCC has one |
| CFPB | its list of enforcement actions | the list's first page |
| Department of Justice | its press releases whose title has the company's name and a word such as *agrees*, *settle*, *penalty*, *charged* | the newest 40 |
| FDIC, FINRA, the states | **no list a program can read**: orders.fdic.gov's certificate can't be verified, fdic.gov refuses programs, and FINRA's and the states' lists need a browser | the news search below, for the company's name and words such as "consent order" or "civil penalty" |

A regulator's list names a company in its own way, so a name is matched by its words: `Wells Fargo Bank, National Association` is found
for `Wells Fargo & Company`, and a company with a one-word name (Webster) is found only beside a word such as *Bank* or *Financial*, so that
a person named Webster isn't. A list that names only people (most of the SEC's litigation releases) will rarely have the company. Look at what
is shown before you conclude: **none found is not a clean bill of health**.

An 8-K's items are marked as serious (`!`) for 1.02 (a material agreement ended), 1.03 (bankruptcy), 1.05 (a cybersecurity incident), 2.04
(an event that makes a debt due early), 2.06 (an impairment), 3.01 (a notice of delisting), 4.01 (a change of auditor), 4.02 (earlier statements
can't be relied on), and 5.01 (a change in control); and for an item 5.02 that, read, has a chief executive or financial officer changing (a
successor named, or a resignation). The brief shows every serious 8-K and the newest of those that tell of a change (1.01, 2.01, 5.02...),
twelve in all; `company-events` has all of them.

#### `(company-events creds ticker)`
What the new sections find, as a table, newest first, for a notebook to sort or filter: `date`, `kind` (`regulator`, `press release`, `8-K`,
`other filing`, `SEC staff`, or `news`), `source`, `headline`, `link`, and `serious` (`"!"` or `""`).

#### `(company-red-flags creds ticker)`
The red flags alone, a list of text (`'()` if none), to check several stocks at once. The checks, and where each draws the line:

| Red flag | When |
|---|---|
| Losing money | a loss over the last four quarters; and if operations use cash, how many months its cash lasts at that rate (a flag of its own under a year) |
| Earnings without cash | net income above 0, but cash from operations under half of it (a one-time gain, or sales not yet paid for) |
| Falling revenue | down more than 10% on the four quarters before |
| Dilution | shares outstanding up more than 10% in two years; pay in stock above 10% of revenue |
| Debt | debt less cash more than 4 times EBITDA; operating profit less than twice the interest |
| A dividend it can't afford | dividends larger than the free cash flow |
| Insiders selling | open-market sales above 1% of the company's value in a year, and no purchases |
| Small and hard to trade | a market value under $50 million; under $1 million traded a day; a price under $1 |
| New or shrinking | listed less than two years ago; a reverse split in the last three years |
| The filings | a late 10-K or 10-Q (an NT 10-K or NT 10-Q), a restatement (an 8-K's item 4.02), or a change of auditor (item 4.01) in the last three years; no 10-K or 10-Q in over 200 days |
| No longer trading | FMP says it doesn't trade |
| A bank's warning signs | those of `small-bank-screen` (above), each with its number and what it can lead to: real estate and construction loans against capital, bad loans, uninsured and brokered deposits, thin capital, losses on bonds, a loss; and a tangible book value below 0 |

Banks, insurers, and other financial companies aren't judged by their debt or cash flow, since debt is what they lend. A red flag is a
reason to look harder, not a verdict: Beyond Meat's net income of $318 million over four quarters, a profit, was a gain on its debt, and its
cash from operations was -$89 million, which the flag of earnings without cash points to. Before buying, read the risk factors of the
latest 10-K (`sec-filing-text`).

### Insiders who are buying

(In `lisp_insider_purchases.py` and `lisp_insider_screen.py`.) The officers and directors of a company sell its shares for many reasons: to
pay a tax, to buy a house, not to have everything in one stock. They buy them in the market, with their own money, for one: they expect them to be
worth more. They must report it within two business days (Form 4). `sec-insider-trades` lists the trades of one company; these functions
look at every company at once, down to the smallest.

<!-- not run by the tests: it reads the database on Cloudflare, and asks Schwab -->
```lisp
(define creds "/path/to/credentials.json")
(define buying (insider-screen creds))                             ; the companies whose insiders bought in the last 90 days
(display-table (table-where buying "market cap ($M)" 100 :test >)) ; those worth less than $100 million

(define stocks (company-screen creds))                             ; beside how cheap and how good each company is
(define both (insider-screen creds :stocks stocks))
(display-table (table-where both "value rank" 75 :test <))         ; (above 75: :test is asked whether 75 is less than the rank)
```

#### `(insiders-database creds)`
The database of the purchases, on Cloudflare: those with the code `P` on every company's Form 4s since January 1, 2016, about 340,000. `insider-screen` and
`insider-screen-backtest` read it by themselves; this is for looking at it with `sqlite-open`:

<!-- not run by the tests: it reads the database on Cloudflare -->
```lisp
(define db (sqlite-open (insiders-database creds)))
(display-table (sqlite-query db "SELECT filed, insider, title, shares, price FROM insider_purchases WHERE ticker = 'DTI' ORDER BY filed DESC LIMIT 10"))
```

A job on Cloudflare brings it up to date every morning at 11:00 UTC (6 or 7 in New York), with the forms filed the day before; nothing runs on your computer.
Each quarter comes from the SEC's own file of it (https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets), some days after the
quarter ends; until then, each form that Financial Modeling Prep lists as a purchase is read at the SEC, for its footnotes, and the quarter's file takes their
place when it comes. How each day went is on the updater's page, and in `cloudflare/schwab-updater/README.md` is how to run it at once. The columns are described at
the top of `lisp_insider_purchases.py`. The credentials file needs `financial_database_url` and `financial_database_key`, as for `cloud-database`.

#### `(insider-screen creds [:stocks table :day d :days 90 :least-bought 10000 :purchases db])`
A table with a row for each company whose officers and directors bought, by the forms filed in the last `:days`; those with the most buyers first.

| Column | What it is |
|---|---|
| `insiders`, `routine` | how many different people bought, and how many of them are **routine** buyers: they bought in the same month of each of the three years before, which says little |
| `bought ($K)`, `of market cap %` | what they paid in all, in thousands of dollars, and as a percent of what the company is worth |
| `CEO or CFO` | whether the chief executive, or the chief financial officer, was among them |
| `last filed` | the day of the newest form |
| `average price`, `price`, `price over theirs %` | what they paid a share, the price now, and how far it is above what they paid. When the two are far apart, Financial Modeling Prep is asked for splits since; if it can't say, they are empty. If they are more than three times apart with no split, they are the prices of different shares (an ordinary share, and an ADS that stands for ten), and the last is left empty |
| `market cap ($M)`, `dollar volume a day` | what the company is worth, and how much of its stock trades in a day. For a very small company the second matters as much as anything here: if $5,000 trades in a day, buying $20,000 takes a week, or moves the price |
| `value rank`, `quality rank`, `momentum %` | from `:stocks`, a table from `company-screen`; empty without it |
| `who` | the three largest buyers, with their titles |

With no `:stocks`, every company that the SEC lists can be there, of any size, with Schwab's price, market value and volume. With it, only the table's
companies. `:day` gives the screen as it would have been on a day in the past, from the forms filed before it. `:purchases` gives another database of
purchases than Cloudflare's: the path of a SQLite file with the same table.

**What is left out**, because it says little about what the buyer thinks:

- purchases of anything but common shares (or units, or an ADS);
- those of people who are neither officers nor directors. An owner of a tenth of the company is often a fund, and so is left out, even if it has a
  director on the board;
- those under a plan set up in advance (a 10b5-1 plan), and those of plans that buy every month: dividend reinvestment, an employee stock purchase plan, a 401(k);
- those in an offering, a private placement, or a bank's conversion, where the price was fixed and the company often asked them to buy. This and
  the line above go by the form's footnotes, so one without a footnote isn't caught;
- those reported more than 30 days late, and buyers of less than `:least-bought` dollars in all;
- a total that can't be right (more than a quarter of the company, or a billion dollars): people type the total where the price should be.

#### `(insider-screen-backtest creds [:days 90 :least-price 1 :screens s :database db :purchases db])`
Whether this has foretold anything. On the first of each month it takes the companies whose insiders had bought, by the forms **filed** in the `:days`
before (nobody outside knows of a purchase until then), holds their stocks for a month, each counting the same, and compares each with the 100 stocks nearest
to it in market value. The companies of each month, with their market values and prices, are those of the past screens on Cloudflare
(`past-screens-database`, above); `:screens` gives others, such as a file that `company-screen-backtest` made, and `:database` the database with the weekly
prices they were made from, if not the one on Cloudflare. A stock that stopped trading counts at what its holders got, and one that isn't in the next
month's screen is followed in the database, so that companies that failed or shrank aren't forgotten.

The table has a row for each rule (one insider or more, two, three, the CEO or CFO, only routine buyers) and each size of company: how many months had five
such stocks or more, how many stocks a month, what they returned, what the stocks of the same size did, the difference and its standard error, and the
difference after an assumed cost of trading: 4% of the price each way under $25 million, 2% under $100 million, 1% under $300 million, 0.4% under $1
billion, 0.15% under $5 billion, and 0.05% above. Returns are of the price alone, without dividends, for the chosen and for the others alike. Stocks that
sold for less than `:least-price` that day are left out.

**What it found, run on December 25, 2026**: 95 months, from January 2019 to December 2026, about 3,300 to 3,900 companies a month down to the smallest, for companies
whose officers or directors (one or more) had bought $10,000 or more in the 90 days before:

| Company's size | Stocks a month | Better a month than others of the size, before costs | Standard error | After the assumed costs |
|---|---|---|---|---|
| All | 546 | +0.14 points | 0.12 | -0.20 |
| Under $25 million | 15 | +1.05 | 1.04 | -2.29 |
| $25 to $100 million | 64 | +0.62 | 0.38 | -0.73 |
| $100 to $300 million | 110 | +0.26 | 0.21 | -0.36 |
| $300 million to $1 billion | 127 | +0.09 | 0.19 | -0.16 |
| $1 to $5 billion | 134 | -0.05 | 0.17 | -0.14 |
| Over $5 billion | 97 | -0.15 | 0.15 | -0.17 |

- **Over $300 million it found nothing**: every difference in the table there is smaller than its own standard error, or no larger.
- **From $25 to $100 million there is a hint, and no more.** Those stocks did better by 0.62 points a month, 1.6 standard errors from 0, which luck alone makes often enough.
  It was there in 2019 to 2022 (+0.73) and since (+0.50), and doesn't rest on a few stocks that rose tenfold (+0.58, standard error 0.28, if no stock's month counts for
  more than +100%). But it is among the best of some thirty pairs of a rule and a size. (It was +0.81, two standard errors, before the market values in the past
  screens were corrected on December 25.)
- **Costs decide it.** The rule replaces about a third of its stocks each month. With a cost of more than 0.9% of the price each way, there is nothing left of the 0.62;
  at the 2% assumed here it loses. Somebody who buys a few such stocks patiently, at a price of their own choosing, pays less than somebody who must trade that day.
- **More buyers, or the chief executive, didn't clearly help.** With three insiders or more, the stocks from $100 to $300 million did better by 0.52 (standard error 0.48),
  and those from $25 to $100 million by 2.44 (1.73), which are too unsure to mean much. The CEO or CFO: +0.05 (0.18) over all sizes. Too few companies had only routine
  buyers to say anything of them.
- **Under $25 million nothing can be said**: fifteen stocks a month, moving so much that the standard error is a whole point a month. With the stocks that sold for less than a
  dollar (`:least-price 0`) the +1.05 becomes -0.32 (1.25).

What it can't tell you: how much of each stock traded (the past screens have no volume), so that some of the smallest couldn't have been bought at the price; the
companies that aren't in the industry list, which are many of the smallest; and stocks that were only traded over the counter and have died since, as the ones that
stopped trading are known only for the three large exchanges, and so the smallest sizes look a little better than they were, the chosen and the others alike.

### Special situations

(In `lisp_special_situations.py`.) Events that move a stock for reasons that have little to do with its business: a company buying back
its shares, being bought, splitting in two, converting from a mutual bank, winding up, or being pressed by a large holder. Most of the
large ones are watched by funds that do nothing else. The small ones often aren't, because a position big enough to matter to a fund
can't be bought, and a few are only open to small holders.

```lisp
(define creds "/path/to/credentials.json")
(define found (special-situations creds))                           ; all six kinds: some minutes the first time, seconds after that
(display-table found '() :max-rows #f)

(define offers (special-situations creds :kinds "tender offer"))    ; one kind
(display-table (table-where offers "odd lots first" "yes"))

(define deals (special-situations creds :kinds '("buyout" "liquidation") :days 90))
(display-table (table-sort (table-where deals "market cap ($M)" 500 :test >) "over the price %" #t))
```

#### `(special-situations creds [:kinds k :days n])`
A table with a row for each situation, by kind, the newest first. `:kinds` is one kind, or a list of them (all six, unless you say). `:days`
is how many days of filings are read: 60 for activists, 120 for tender offers, 180 for buyouts, and a year for the rest, unless you say. It
needs the credentials file's `sec_user_agent`; the prices and market values are Schwab's, and are left empty, with a note, if you aren't
signed in.

| Column | What it is |
|---|---|
| `kind`, `filed`, `form`, `link` | the kind, and the day, form and address of the filing it was read from |
| `ticker`, `company`, `market cap ($M)`, `price` | the company, its market value in millions, and its price now. A company that doesn't trade yet has no ticker |
| `dollar volume a day` | the dollars of the stock that trade in a day (the average of the last ten). What you mean to buy, or to sell, should be a small part of it |
| `offer from ($)`, `offer to ($)` | what a share gets: a range, or the same number twice. For a bank's conversion, what the new shares are sold at |
| `over the price %` | how far the most a share may get is above the price now. Empty when the two can't be compared: part of the payment is in shares, the offer is at net asset value, or the price may be in Canadian dollars; and for a buyout more than 50% away from the price, which is more likely a figure misread than a bargain |
| `date` | when the offer ends, the holders vote, or the new shares are given |
| `odd lots first` | whether a tender offer takes all the shares of holders of fewer than 100 before it takes the others' |
| `other party`, `stake %` | the buyer, the parent of a spin-off, or the activist, and how much of the company the activist has |
| `what it says` | the rest, in a few words |

**The figures are read from the words of the filings**, by the ways such filings are usually written. A figure that isn't written in one of
those ways is left empty, and never guessed. Some will still be wrong. **Open the link and read the filing before you do anything.**

What each kind is, why its price might be wrong, and how it commonly goes wrong:

| Kind | Why the price might be wrong | How it goes wrong |
|---|---|---|
| **Tender offer**: a company offers to buy some of its own shares, at a price or within a range, until a date (SC TO-I) | The offer is above the price, and with an **odd-lot** rule a holder of 1 to 99 shares has all of them bought, when a larger holder may have only part taken. No fund can do that with enough money to matter | In an offer with a range, the company pays the lowest price that gets it enough shares: often the bottom, and the table's percentage is of the top. It can be extended or withdrawn. The gain on 99 shares is small, and what isn't bought falls back when the offer ends |
| **Buyout**: a company is being bought for cash (DEFM14A, PREM14A, SC TO-T, SC 13E3) | The price stays a little under the offer until the deal closes, and whoever holds it is paid for waiting and for the chance that it fails | When a deal fails the price falls back to where it was before, which is many times the gap. A wide gap usually means that the market doubts it. A price **above** the offer means that a higher one is expected, or that the figure was misread |
| **Spin-off**: a company gives its holders the shares of a part of it (10-12B) | Holders sell the new shares without looking at them: it is too small for them, or not what they bought, or isn't in their index | The parent often leaves its debts or its worst business in the new company. The studies that found spin-offs doing better are of years up to about 2013, and the idea is widely known since |
| **Bank conversion**: a mutual bank sells shares for the first time, or a mutual holding company sells the rest of its bank (S-1, 424B3) | The new money goes into the bank and belongs to those who buy, so the shares are often sold for less than the bank's book value. Depositors come first, and most sales are too small for a fund | Only depositors on a day long past have the first right to buy. Many such banks earn little, and can't be bought by another for three years. The gains on the first day were found in studies that are old (one of 2009, of 34 second steps) |
| **Liquidation**: the holders vote to sell what the company owns and pay out the money (proxy statements with a plan of liquidation or dissolution) | The company's estimate of what it will pay out is above the price, and few want to hold a stock that will stop trading | The estimate is the company's own, and what is paid is often less, and later. The shares may stop trading, so that you can't sell while you wait. Once some has been paid out, the estimate no longer compares with the price, so it isn't compared after the vote |
| **Activist**: a new holder of more than 5% says that they want something: seats on the board, a sale, or only that the shares are undervalued (Schedule 13D) | They have done the work, and may get what they want | The price has usually moved by the day it is filed. Many get nothing. Some are the company's own investors or partners, with other purposes, and what they say is only what they say |

What is left out: offers for options, warrants, bonds and preferred shares; companies formed only to merge with another (SPACs), whose votes
to wind up pay back what was put in; funds that are closed (their shares are bought back at net asset value); deals paid in shares alone;
tender offers that are over; and activists who have half of the company or more, or who only say what they *might* do. A share that
trades as an ADS is compared with what an ADS gets, not the share that it stands for.

This is a list of things to read about, not of things to buy. None of the kinds has been tested here for whether it would have made
money.

### Comparing companies

(In `lisp_financial_compare.py`, with the models of `lisp_financial_model.py`, the valuation rows of
`lisp_financial_compare_valuation.py`, and the choice of peers in `lisp_financial_peers.py`.) The most recent period of several
companies, side by side in a Google Sheet -- a column for each company, **the same rows for all**: the income statement, the
balance sheet, the cash flow statement, some ratios, and, at the bottom, what the market pays for each -- so that what one does
differently from the others shows.

```lisp
(compare-companies creds '("ACN" "EFX" "CTSH"))                       ; the amounts, in millions
(compare-companies creds '("ACN" "EFX" "CTSH") :basis "revenue")      ; each as a percentage of the company's revenue
(compare-companies creds '("JPM" "BAC" "C" "USB") :basis "assets")    ; a bank's rows, as a percentage of assets
(compare-companies creds "KEY" :peers 5)       ; KeyCorp, and the five banks nearest to it in size: what it is worth beside them
```

#### `(compare-companies creds tickers [:basis b :period p :kind k :prices p :estimates e :peers n :industry i :database path :source s :title t])`
Makes the spreadsheet and returns its address, as a string. It needs what `three-statement-model` needs: the credentials file's
`sec_user_agent` entry and a Google sign-in.

- `tickers` is a list (or vector) of two or more companies, such as `'("ACN" "EFX")` -- or, with `:peers`, one company. A bank
  may also be an FDIC certificate number.
- `:source` is where the statements come from, as for `three-statement-model`: `"auto"` (the default) takes a bank's from
  its Call Reports when the SEC hasn't it -- a small bank that reports only to the FDIC (`small-bank-screen`'s column `SEC`
  is 0 for it) -- or when its SEC facts lack a bank's lines, or it is so new that it has filed no annual report with the SEC yet
  (quarters are worked out from a company's fiscal years), and the Notes tab says which; `"fdic"` takes every bank's from
  its Call Reports, so that all are on the same footing (the SEC's numbers are a holding company's, the Call Reports its
  banks'); `"sec"` only the SEC's.
- A company whose statements aren't found, or can't be used, is **left out**, and the others are compared: its column is blank, with
  the reason below its ticker (in a row "Left out"), and a line printed gives the reason too. A foreign company has no quarterly
  reports, for example, so it is left out of a comparison with `:period "quarterly"`. The medians are of the others. It is an error
  if fewer than two are left; the message names each company and says what is wrong with it. (If `:prices` is a list, give a
  price for each company all the same.)
- `:basis` makes the numbers comparable. `"none"` (the default) shows the amounts in millions, which is only a comparison if the
  companies are the same size and report in the same currency (it is an error if they don't). `"revenue"` shows every amount
  as a **percentage of the company's top line** -- its revenue; a bank's *net revenue*, net interest income plus noninterest income;
  an insurer's total revenues -- and `"assets"` as a percentage of its **balance sheet total**. Shares and earnings per share are
  left as they are.
- `:period` is `"annual"` (the default), `"semiannual"` or `"quarterly"`: each company's latest fiscal year, half year, or
  quarter. Fiscal years end at
  different times, so the date each ends is at the top.
- `:kind` is `"general"`, `"bank"`, or `"insurer"`, as for `three-statement-model`, and decides the rows. `"auto"` (the
  default) chooses for each company by the SEC's industry code, and **the companies must be all one kind**, because a bank's rows
  are not an industrial's: it is an error if they are not, and `:kind "general"` compares them all as ordinary companies
  (a bank's loans are then "other assets"). A company whose numbers lack its kind's lines is left out.
- `:prices` says where the **share prices** for the valuation rows (below) come from. By default, **while the market is open they
  are the ask prices** from Schwab (below: "The quotes"); when it is closed, or Schwab doesn't answer, the closing prices in the table
  `stock_returns` of the database (see "A database of market history" and `industry_returns.lsp`: the day of
  the prices is in the Notes), and Schwab's last price for any it hasn't (if you are signed in to Schwab: small banks' stocks
  are often not in the database); if a company has neither, there are no valuation rows, and the Notes say so. `#t` gets
  the latest from Alpha Vantage (`alpha-vantage-price`: a request for each company, and the free key allows 25 a day); `"database"`
  insists on the database's (an error if it lacks one); a list with a price for each company in the order given (`'(310 88 70)`)
  gives them; `#f` leaves the valuation out.
- `:estimates #t` adds what analysts expect each company to earn, from Alpha Vantage (`alpha-vantage-estimates`; a request for
  each company; annual periods only): the earnings per share expected for its next two fiscal years, the **forward price over
  earnings**, the growth expected, and the forward PEG.
- `:peers` chooses the companies to compare with, given one: `n` of them (1 to 15), or `#t` for 5. See "Choosing the peers" below.
  `:industry` (a name, or a list of names) looks for the peers in those industries of `ticker_industry` instead of the company's
  own; `:database` is the database, a path or `(cloud-database creds)`, which is used if it is not given.

**The quotes.** Run while the market is open (9:30 to 4, New York time, on a weekday), the sheet has a section at the top, just
below the companies' names, with each stock's **bid price, bid size, ask price, and ask size** from Schwab (the sizes are in
shares; the heading has the time). The share price in the valuation is then the **ask**, what buying the stock now would cost, so
every multiple, yield, and (with `:peers`) implied price against the share price is at the ask. The share price is a formula that
refers to the ask at the top: change the ask there and the valuation follows. For a small stock that matters: its ask can be
several percent above its last price, and the size says how few shares that ask is good for. A stock that nobody is quoting has
empty cells, and is valued at its last price; the Notes tab says which. If you gave `:prices`, the valuation is at those, with
the quotes above for comparison. You need to be signed in to Schwab (`schwab-login`): if you aren't, a line printed says
there are no quotes, and the sheet is made without them. The sheet doesn't update itself: run it again for new quotes.

**For banks,** two memo rows under the securities have the unrealized gain or loss on the bonds available for sale (already in the
securities and in equity) and on those held to maturity (in neither). They are in no total; an empty cell means the bank's data
doesn't say. "Banks, insurers, asset managers, REITs, and consumer lenders", above, has more about them. Rows near the bottom have what house prices have done over 1, 2 and 3 years, and Zillow's forecast, where each
bank lends ("House prices"), with their median.

**The valuation rows,** at the bottom of the sheet, are formulas of the rows above them, so a price or a share count can be
changed and everything follows. What a company earns, sells, and pays out is of **the last four quarters it has reported**,
whatever `:period` the statements above are of: the fiscal year, plus the year to date since, less the year to date a year before.
A section above the valuation, "The last four quarters reported", has the amounts, the day the four quarters end, the latest
quarter's diluted shares, and earnings per share; if the latest reports don't give a line (some companies report a few, such as
amortization, only once a year), the fiscal year's is used, and the Notes tab says so. What a company owns and owes -- book value,
debt, cash, deposits -- is at the end of the period at the top of the sheet, so `:period "quarterly"` gives the most recent
valuation of all, and `"semiannual"` the latest June or December (for a calendar year). A **multiple** is empty where its denominator is not above 0 (a company that lost money has no
price over earnings: a negative one means nothing); a **yield** is the inverse, and is not empty.

| For | The rows |
|---|---|
| Every company | The share price; the **market value** of the shares (price times the latest quarter's diluted shares); price over earnings, and the **earnings yield** (four quarters' earnings per share over the price) |
| An ordinary company | **Enterprise value** (market value plus debt, less cash and short-term investments: what the whole business is priced at, whoever finances it) over four quarters' EBITDA, operating income (EBIT), revenue, and free cash flow; **price over sales**, over **cash earnings** (net income plus depreciation and amortization: for a REIT, close to price over funds from operations, FFO); the **free cash flow yield**; the **dividend**, **buyback**, and **shareholder yield** (dividends and buybacks over market value); price over book value and over **tangible book value** (without goodwill and intangibles); the **return on invested capital** (four quarters' operating income after taxes over the plant, goodwill, intangibles, receivables, and inventory, less payables, that the business uses) and enterprise value over that capital; and, for annual periods, **PEG** |
| A bank | Price over book value and over **tangible book value** (its tangible common equity: without preferred stock, minority interests, goodwill, and intangibles); the **return on tangible common equity**; market value over four quarters' **profit before credit losses**, and over its **deposits**; the dividend, buyback, and shareholder yields. (Its debt is its raw material, so it has no enterprise value.) |
| An insurer | Price over book value and over tangible book value; market value over four quarters' **premiums earned**; the dividend, buyback, and shareholder yields |
| With `:estimates` | Earnings per share expected for the next two fiscal years; the growth they say; price over each (the forward price over earnings); the forward PEG |

A multiple is only as comparable as the companies: a company that grows faster, or earns more on its capital, deserves a higher
one, which is what the PEG and the return on invested capital are there to say.

**Checks of the numbers.** A company's figures come from the data in its filings, and some filings have mistakes typed into them that
aren't on the pages people read. Three checks are made, and the Notes tab, under "Checks of the numbers", says what they found:

- **An amount that contradicts the company's own quarters isn't used**: a year that is a hundredth of what its first three quarters say
  or less (the wrong units: Arista's net income for 2025 is $3,511 in its filing, not $3,511 million), or about minus it (a loss without its
  minus sign). The same line under another name is used, or, for net income, income before taxes less the taxes. If there is neither, an amount that
  seems to have the wrong sign is kept, since three good quarters and a very bad fourth look the same. `three-statement-model` and the
  `sec-` statements read the filings this way too.
- **Earnings are compared with Schwab's.** A row below the last four quarters' earnings per share has Schwab's, and if they have
  another sign, or one is more than twice the other, a line printed says so.
- **Debt that isn't in the debt lines is found.** Some companies, such as Ford and Deere, report their long-term debt only under
  names for each of their businesses. If Schwab's ratios say there is some, a memo line below the equity has the rest of it: the total debt on
  the same balance sheet as Financial Modeling Prep has it, less the debt lines (with an `"fmp_api_key"` in the credentials file), or else an
  estimate from Schwab's ratio of debt to capital, less operating leases. The enterprise value and the debt ratios use it. The estimate is far
  too low for a manufacturer with a finance business; FMP's total counts the finance arm's debt (Ford Credit's).

The last two need a sign-in to Schwab. A company that reports neither its operating income nor its cost of revenue (Deere, Lennar) has its
income before taxes and interest as its operating income.

**Choosing the peers.** Who a company is compared with decides what the comparison says: a bank held up against a software company says
nothing. `:peers` takes the stocks the user's own table `ticker_industry` (ticker, industry: 97 industries, with the names of Value
Line's) has in the **same industry** as the company, that **trade now** (the table `stock_returns` has a market capitalization and a
price for them: a delisted company has none), **nearest to it in market capitalization** first -- by the ratio of the two, so one a
third the size and one three times it are equally near, since multiples, margins, and growth depend on size. It then takes the
nearest of these in turn that the SEC's statements can be used for, and **skips** a stock that is **another stock of a company already
in the sheet** (First Citizens has two; they share an SEC number), **another kind of company** (a bank among the insurers), one that
**reports in another currency**, one whose **latest report is old** (more than 15 months for a year, 200 days for a quarter: it has
stopped reporting), and one the SEC has no statements for (a foreign company that does not file the same way); it looks at up to four
for each peer wanted. A bank may be in `"Bank"` or `"Bank (Regional)"`: `:industry (list "Bank" "Bank (Regional)")` looks in both.
The **Notes** tab says who was chosen, their market capitalizations (and how many times the company's), who was skipped, and why.

With peers, the company is the **first column** and the others follow, nearest first. The median column is **the peers' median**
(the company is left out of it), and beside it, for each multiple, a column says **how far above or below the peers' median the
company's multiple is**. At the very bottom is **what the company would be worth at its peers' median multiples**: the price per share
that each of its own numbers -- earnings, EBITDA, operating income, revenue, free cash flow, book value (a bank's, tangible book value, profit
before credit losses, deposits; an insurer's, tangible book value, premiums) -- gives at the peers' median multiple of it, the median of
those prices, and how far that is above or below the share price. It is a comparison, not a forecast: it says whether the market prices the
company above or below its peers, not whether it should.

```lisp
(compare-companies creds "KEY" :peers 5)                                   ; the banks nearest KeyCorp in size
(compare-companies creds "KEY" :peers 6 :industry (list "Bank" "Bank (Regional)"))
(compare-companies creds "AAPL" :peers 8 :estimates #t :prices #t)         ; with the latest prices, and what analysts expect
(compare-companies creds "ACN" :peers 4 :basis "revenue")                  ; a percentage of revenue, with peers
```

**The sheet.** With `:basis "none"` the `Comparison` tab has the numbers themselves, in blue. With a basis it has **formulas**
-- each amount over the basis, such as `='As reported'!B9/'As reported'!B$8` -- and a second tab, `As reported`, has the
numbers in millions (in blue) and the ratios; change a number there and the comparison follows. Either way the last column is the
**median** of the companies: what is typical, in every row of percentages and ratios. The last rows are:

- the days in the period, which the ratios use to make a quarter's flows a year's;
- **Listed options**: "yes" if options on the stock trade on an exchange, "no" if they don't;
- **Shares traded** on the last full business day (the one before today, even in the evening), and the **average shares traded a
  day** over the last 10 business days. A day without a trade counts as 0 in the average, which matters for a small bank's stock:
  Schwab's own 10-day average (`average-volume` in `schwab-quote-details`) leaves those days out, and can be many times too high;
- for banks, the **FDIC certificate number**, or several, separated by commas, if the company has more than one bank.

The options and the shares traded are from Schwab, whether or not the market is open: empty for a stock it doesn't know, and, if you
aren't signed in, the shares' rows aren't there. The `Notes` tab lists the companies, their
industries and periods, where the share prices came from, and (with `:peers`) how the peers were chosen.

**The rows.** The ordinary company's: revenue, cost of revenue, gross profit, research, selling, general and administrative,
other operating expenses, operating income, interest, taxes, net income, shares and earnings per share; the balance sheet down to
equity; the cash flow statement; and gross, operating, and net margin, the tax rate, free cash flow over revenue, return on equity
and assets, debt to equity, net debt to operating income, the current ratio, receivable days, and capital spending over revenue.
The lines a company reports that have no row of their own are in the *other* rows, as in `three-statement-model`, so every
subtotal is the company's. A bank's rows are its net interest income, provision, noninterest income and expense, loans, deposits,
and credit-loss lines, with the efficiency ratio, net interest margin, rates on loans and deposits, return on equity and assets,
loans to deposits, equity to assets, the allowance, and the charge-off rate (and its goodwill and intangibles, preferred stock and
minority interests, and net income to common shareholders, which its valuation rows use). An insurer's are premiums, investment income, losses,
expenses, reserves, unearned premiums, and investments, with the loss, expense, and combined ratios, the investment yield, and
the leverage ratios. The ratios use the period's end balances and a year's flows (a quarter's times 365 over its days).

#### `(comparable-companies ticker [:count n :industry i :database path])`
(In `lisp_financial_peers.py`.) The stocks the table `ticker_industry` of the database of market history has in the same industry as
the ticker, nearest to it in size first: a table with a row for each of `ticker`, `industry`, `market-cap` (in millions of dollars),
`relative-size` (its market capitalization over the ticker's: 1.1 is a tenth bigger, 0.5 half the size), `price`, and `price-date`,
from the tables `ticker_industry` and `stock_returns` (see `stock-returns-update` in `industry_returns.lsp`). `:count` is how many (10,
unless you say). `:industry`, a name or a list of names, looks in those industries instead of the ticker's own. Only stocks that trade
now are listed: those with a market capitalization and a price. It does not look at the SEC: `compare-companies` with `:peers` takes
the nearest of these that the SEC's statements can be used for. The database is the one on
Cloudflare (`use-cloud-database`), unless `:database` gives another, such as a file's path; it is only read.

```lisp
(display-table (comparable-companies "KEY" :count 6))
; ticker  industry  market-cap  relative-size   price  price-date
; ------  --------  ----------  -------------  ------  ----------
; RF      Bank           24310           1.08   29.03  2026-11-04
; CIB     Bank           24501           1.09   94.38  2026-11-04
; ...
```

### Reports with control breaks

(In `lib/report.lsp`, with `lib/template.lsp`.) A table, possibly a large one, written as a text report: the rows are in
**groups**, one inside another (by state, then by zip code within the state; or by client), and each group has a header
before its rows and a footer after them, with the group's totals. The report has a header and a footer of its own, with the
grand totals, and, if you ask for pages, each page has a header and a footer, with its page number and its own totals. What
each of these says, and what each row says, is a **template** with `{{name}}` where a value goes; and which columns the
groups are of is in the same **spec**, one value that holds it all. Pages can say "page X of Y", carry running totals, and
repeat a group's header when it goes over a page; and the report can be written as a web page, to go through a page at a time.
A report of mortgages, with subtotals for each zip code,
for each state, and a grand total:

```lisp
(load "report.lsp")
(define loans (make-table
  "loan-id" (vector "L1" "L2" "L3" "L4" "L5")
  "state"   (vector "NY" "CA" "CA" "CA" "NY")
  "zip"     (vector "10001" "90001" "90002" "90001" "10001")
  "balance" (vector 100.0 200.0 300.0 400.0 500.0)))

(define spec
  (make-report-spec
    :report-header "Mortgages ({{loans}} loans)"
    :detail "{{loan-id:<4}} {{zip:<6}} {{balance:>8,.2f}}"
    :summaries (list (list "loans" 'count) (list "total" 'sum "balance"))
    :breaks (list (make-report-break :field "state" :header "State {{state}}"
                                     :footer "  {{state}} total: {{loans}} loans {{total:>9,.2f}}")
                  (make-report-break :field "zip" :footer "    {{zip}}: {{total:>9,.2f}}"))
    :report-footer "All: {{loans}} loans {{total:>9,.2f}}"))

(display (report-text loans spec))       ; the report as a string: write-report writes it to a file
```
prints:
```
Mortgages (5 loans)
State CA
L2   90001    200.00
L4   90001    400.00
    90001:    600.00
L3   90002    300.00
    90002:    300.00
  CA total: 3 loans    900.00
State NY
L1   10001    100.00
L5   10001    500.00
    10001:    600.00
  NY total: 2 loans    600.00
All: 5 loans  1,500.00
```

The rows were not in order: the table is sorted by the break columns first (`"state"`, then `"zip"`), and not changed.
The groups' `:footer`s come out innermost first, and a group's `:header` outermost first. A letter to each client, with a list
of the client's transactions and a total, on a page of its own with its own page numbers, is the same with one break, on
`"client"`, that says `:new-page #t` and `:restart-page-numbers #t`: see `examples/report_example.lsp`, which makes this
report and the mortgage report below it, on pages, from made-up tables.

#### `(write-report table path spec)`, `(report-text table spec)`
`write-report` writes the report of `table`, as `spec` says, to the text file at `path`, replacing what was there, and gives
back the number of pages (1, if the spec has no `:page-lines`). It writes a thousand lines at a time, so a table of any size
is written without the report being held: a table of 50,000 rows takes about five seconds, and its pages are in the file.
`write-report-html`, below, writes it as a web page. `report-text` gives the report as one string, which is for a short one (to look at, or to test a spec on the first rows of a
table: `(table-head loans 20)`). Neither changes `table`. They stop, before anything is written, if a template says a name that
isn't there, or the spec says a column that isn't in the table.

#### `(make-report-spec :slot value ...)`
The spec of a report: a value whose slots are the templates and the choices of the report. Every slot is optional; a template
that is `'()` (the default) writes nothing, and one that is `""` writes a blank line. A template is a string, which is what
`template-render` takes (see `template.lsp`: `{{name}}`; `{{name:spec}}`, laid out as `format` lays a value out, such as
`{{balance:>12,.2f}}`; `{{#each item in list}}`; `{{#if name}}`), and may be several lines (`\n`). The slots:

| Slot | What it is |
|---|---|
| `:detail` | the template of each row of the table |
| `:breaks` | a list of `make-report-break`s, the outermost group first |
| `:summaries` | what is added up for each group, the whole report, and each page: a list of `(name function column)`, with the functions of `table-group-by` (`count`, `sum`, `mean`, `min`, `max`, `weighted-mean`, `median`, ...; see "Tables", in the language manual), such as `("total" sum "balance")` and `("wac" weighted-mean "rate" "balance")`. Each is a name in the templates: `{{total}}` |
| `:running` | running totals: a list of `(name sum column [scope])` and `(name count [scope])`, such as `("so-far" sum "balance")`: what has been added up to a point in the report, from the start of the report, or, if the scope is a break's column (`"state"`) from the start of the group of that break, or, if it is `page`, from the start of the page. Each is a name in the templates: `{{so-far}}`; see "Running totals", below |
| `:report-header`, `:report-footer` | the templates at the start and at the end of the report; they have the totals of the whole report |
| `:page-header`, `:page-footer` | the templates at the top and at the bottom of each page |
| `:page-lines` | how many lines a page is, header and footer included; `'()` (the default) for no pages: the page header is then at the top of the report, and the page footer at the bottom |
| `:page-separator` | a string written after each page: `"\f"`, a form feed, for a printer; `""` (the default), none |
| `:detail-order` | a list of columns to sort the rows of the innermost group by, after the break columns: `'("date")` |
| `:presorted` | `#t` if the table is already in the order of the break columns (and `:detail-order`), and need not be sorted: for a large table that is, or that you sorted yourself |
| `:variables` | a list of `(name value)`, such as `(list (list 'title "Mortgages") (list 'month "March"))`, for any template to use |
| `:markdown` | `#t` to write the rows as Markdown tables instead of with a `:detail` template; see "A report in Markdown", below |
| `:formats` | with `:markdown`, how the table's columns are laid out, as `display-table` takes them: `'(("balance" ",.2f") ("rate" ".3%") ("zip" hide))` |

#### `(make-report-break :field column [:header template] [:footer template] [:new-page #t] [:restart-page-numbers #t] [:repeat-header #t])`
One level of grouping: the rows with the same value of the column `:field` (a string, the name of a column of the table) are a
group, within the group of the break before it. `:header` is written before a group's first row and `:footer` after its last.
`:new-page #t` starts each of its groups on a new page (a letter to each client), and `:restart-page-numbers #t` too makes
the first page of each group page 1. `:repeat-header #t` writes the group's header again at the top of each page that the
group goes over onto, with `{{continued}}` true in it (and false when the header is first written), so a header can say
`State {{state}}{{#if continued}} (continued){{/if}}`. A group ends when the value of its column, or of a column of a break before it,
changes in the sorted table. A break column may not have missing values (it is an error: which group would
they be in?), and a table `:presorted` that is not in the order of its break columns is an error too.

#### What a template can use
A template may say only the names it has, and one that says another is an error, naming it and listing what it could have said:

| Template | Its names |
|---|---|
| `:detail` | the columns of the table; `row-number` (the row's place in the report, from 1); `page` and `pages`; the running totals; the variables |
| a break's `:header` and `:footer` | the columns of this break and of those before it (the group's values: `{{state}}`); the summaries, **of the group** (in a header, too: they are worked out before the report is written); `page` and `pages`; the running totals; the variables; and, in a header only, `continued` |
| `:report-header`, `:report-footer` | the summaries of the whole report; `page` and `pages`; the running totals; the variables |
| `:page-header` | the columns of every break, as of the first row on the page (the page's group); `page` and `pages`; the running totals; the variables |
| `:page-footer` | the same, as of the last row, and the summaries **of the rows on the page** |

Give the columns, the summaries and the variables different names: a template that says a name that is two of them
gets one, and which is not something to depend on.

#### Page X of Y
`{{page}}` is the number of the page, and `{{pages}}` the number of pages: `Page {{page}} of {{pages}}`. Any template may say
either. A group that says `:restart-page-numbers` starts a new run of page numbers, and `{{pages}}` is the number of pages in
the run: each letter of a report of letters can say "page 2 of 2", though the report has more pages. A report that says
`{{pages}}` is laid out twice, the first time to count the pages and write nothing: it takes twice as long.

#### Running totals
A running total is what has been added up to a point in the report. The `:running` slot lists them, each with a name:
`("so-far" sum "balance")` adds the column up from the first row of the report, `("in-state" sum "balance" "state")` from the
first row of each state, `("on-page" sum "balance" page)` from the first row of each page, and `("n" count "state")` counts the
rows. A **row** says the total through itself, so a detail of `{{balance}} {{in-state}}` shows a statement's running
balance. Everywhere else it is the total at that point, before what comes after: a **group header** says the total before the
group (0, if the total is of that group's break, or one inside it), a **group footer** through its last row, a **page header**
what was brought forward from the pages before (and 0, if the total is of the page), a **page footer** what is carried forward,
and the **report footer** the total of all. A missing value adds nothing to a sum.

#### How the pages are laid out
A page has a header and a footer, and a row, a group header or a group footer goes where it fits: if the page does not have
room for it and the page footer, the page ends, and the next page begins with its header. A group's header goes with its
first row: the page ends before both. A page footer is at the bottom of the page: when what is on a page is shorter than the page (at the end of the
report, before a group that starts a new page, or when the next thing is taller than what is left), blank lines are
written before the footer. A template taller than a page goes on a page of its own. The footer of a page that ends in the middle of a group is that page's, with
its totals (`{{total}}` in a page footer is the page's). A break that says `:repeat-header` has its header written again at the
top of the next page, after the page header, if its group goes on there: when the page begins with a row of it, or with the
footer of a group inside it. A page that begins with the group's own footer, or with a new group, does not repeat it.

The first page starts when the report does, with the page header, then the report header; the page of a break that says
`:new-page` starts before its group, except at the start of a page that has nothing yet but its header.

#### `(write-report-html table path spec [:title "Report"])`
Writes the report as a web page, to the file at `path`, replacing what was there, and gives back the number of pages. The
page shows one page of the report at a time, in a fixed-width font, with a bar at the bottom: **First**, **Previous**, the
number of the page, to type a page's number in, **of** the number of pages, **Next** and **Last**. The arrow keys, Page Up
and Page Down, Home and End work too, and the address of the page says which page (`report.html#p3`), so a link or a bookmark
goes to it. The pages are those of the text report, line for line, with `{{page}}`, `{{pages}}`, the running totals and the
repeated headers: the spec's `:page-lines` says how long a page is (50, if it has none), and `:page-separator` is not
written. The page is one file, with nothing to load, and fits a phone, a dark mode and, printed, every page in turn; where
the browser cannot run its script, it shows all the pages, one after another. The text is made safe for the web: `&`, `<`
and `>` in the data are shown as themselves. It is written ten pages at a time, as `write-report` writes a thousand lines.
`:title` is the title of the web page. `examples/report_example.lsp` writes the mortgage report both ways.

```lisp
(write-report-html loans "mortgages.html" spec :title "Mortgages, October")
```

#### A report in Markdown
With `:markdown #t` the rows are not written by a `:detail` template but as **Markdown tables**, laid out as `display-table`
lays out a table: a heading for each column of the table, numbers right-aligned and text left-aligned, a blank cell for a
missing value, and the characters that Markdown would read as something else (`|`, `*`, `_`, `$`, ...) shown as themselves.
`:formats` says how the columns are laid out, as `display-table` takes them, and a column whose format is `hide` (or just
`("state")`) is left out: the break columns, usually, since a group's header says them.

Each run of rows is a table: the rows of a group between its header and its footer. Where nothing is written between one group
and the next, they are one table. A blank line is written before and after each table, as Markdown needs. The headers and
footers are templates as before, and are Markdown as you write them (`"## State {{state}}"`; `"**{{state}}**: {{loans}} loans"`);
the values in them are written as they are. The summaries and the running totals are in them, but not in the tables.

A Markdown report has no pages: `:page-lines`, `:page-header` and `:page-footer` are errors. A break's `:new-page #t` writes
the `:page-separator` (`"---"`, a horizontal rule) between its groups. The report is a file for `write-report` (`.md`), or the string
`report-text` gives, which a notebook shows with `(display-markdown ...)`. `write-report-html` does not take one. A group is
formatted whole when it ends, so it has to fit in memory.

```lisp
(define markdown-spec
  (make-report-spec
    :markdown #t
    :formats '(("state" hide) ("balance" ",.2f") ("rate" ".3%"))
    :summaries (list (list "loans" 'count) (list "total" 'sum "balance"))
    :breaks (list (make-report-break :field "state" :header "## State {{state}}"
                                     :footer "{{loans}} loans, {{total:,.2f}}\n"))))
(write-report loans "mortgages.md" markdown-spec)
```

#### What it comes to
Each row is rendered once, at about a tenth of a millisecond when its template is only text and `{{name}}`s (which are
compiled, before the rows are written); a template with `{{#each}}` or `{{#if}}` takes several times as long. The group
totals are worked out first, by `table-group-by` on the whole table (a pass for each level of break), so a group's
header can say them. Sorting is `table-sort`. A report that says `{{pages}}` takes twice as long, and running totals add
a little to each row.

## Dates and cash flows

For dates themselves, and the clock, see "Dates" and "The clock", in the
[language manual](lisp_interpreter_reference.md#dates).

### Monthly time series

(In `lisp_time_series.py`.) Mortgages work by the month, so the month is
the basic unit of time here.

**Month numbers.** A month is represented by a **month number**, the
integer `year × 12 + (month − 1)`: January 2020 is `24240`, February 2020
is `24241`, and January 2021 is `24252`. Because month numbers are plain
integers, month arithmetic is ordinary arithmetic — three months later is
`(+ m 3)`, a loan's age in months is `(- m first-payment-month)`, and
`vector-lag` by 1 is the previous month — and joining tables on them is
fast. The functions below convert dates, and the `YYYYMM` values loan-level
data uses for reporting periods (e.g. `202301`), to and from month
numbers. Each takes a single value or a whole vector.

**Series.** A time series is a table with a column of dates and columns of
numbers, as `fred-table`, `schwab-price-history`, and `bls-series` make. Its
dates are its column named `date`, or, if it has none, its one column of
dates. Its values are its other columns of numbers (but a `month`
column).

#### `(date->month-number d)`, `(month-number->date m)`
A date's month number (the day of the month is ignored), and the first day
of a month number's month.

```lisp
(date->month-number (date 2020 1 15))        ; => 24240
(month-number->date 24241)                   ; => 2020-02-01
(date->month-number (vector (date 2020 1 1) (date 2020 3 9)))   ; => #(24240 24242)
```

#### `(yyyymm->month-number n)`, `(month-number->yyyymm m)`
Convert between `YYYYMM` values, as loan-level data records reporting
periods, and month numbers. A month outside 01–12 is an error.

```lisp
(yyyymm->month-number 202301)                ; => 24276
(yyyymm->month-number #(202212 202301))      ; => #(24275 24276)
(month-number->yyyymm 24276)                 ; => 202301
```

#### `(date-add-months d n)`
The date `n` months after `d` (before, if `n` is negative), for one date or
a vector of dates. A day past the end of the new month becomes its last
day.

```lisp
(date-add-months (date 2020 1 31) 1)         ; => 2020-02-29
(date-add-months (date 2020 3 15) -3)        ; => 2019-12-15
```

#### `(months-between d1 d2)`
How many calendar months from `d1` to `d2` (the day of the month is
ignored). Either may be a vector.

```lisp
(months-between (date 2020 1 31) (date 2021 3 1))   ; => 14
```

#### `(month-range first last)`
A vector of every month number from `first` to `last`, inclusive; `first`
and `last` may be dates or month numbers.

```lisp
(month-range (date 2020 11 1) (date 2021 2 1))      ; => #(24250 24251 24252 24253)
```

#### `(series-monthly table [:how h])`
A daily or weekly series made monthly: a table of `month` (month numbers),
`date` (the first of the month), and each of the table's columns of
numbers, with a row for each month that has data. `:how` chooses which of
a month's values: `'mean` (the default), `'last`, `'first`, `'sum`,
`'min`, or `'max`. Missing values are left out. With `:how 'last`, a table
of daily prices becomes one of month-end prices.

```lisp
(define weekly (make-table "date" (vector (date 2023 1 5) (date 2023 1 12) (date 2023 2 2))
                           "rate" #(6.5 6.25 6.0)))
(table-column (series-monthly weekly) "rate")              ; => #(6.375 6.0)
(table-column (series-monthly weekly :how 'last) "rate")   ; => #(6.25 6.0)
(table-column (series-monthly weekly) "date")              ; => #(2023-01-01 2023-02-01)
```

#### `(series-values-at table months [:column name] [:fill-forward #t])`
A column of a series in each of the given months (a vector of month
numbers, or of dates). `:column` says which, if the table has more than
one column of numbers. Several values in one month are averaged. A month
with no data gives `nan`, or, with `:fill-forward #t`, the latest earlier
month's value. This is the simplest way to attach a market series to every
loan-month row:

```lisp
(define weekly (make-table "date" (vector (date 2023 1 5) (date 2023 1 12) (date 2023 3 2))
                           "rate" #(6.5 6.25 6.0)))
(define months (month-range (date 2023 1 1) (date 2023 4 1)))
(series-values-at weekly months)                   ; => #(6.375 nan 6.0 nan)
(series-values-at weekly months :fill-forward #t)  ; => #(6.375 6.375 6.0 6.0)
```

#### `(series-table tables [:fill-forward #t])`
Several series, a list of tables, lined up by month in one table: `month`
(month numbers), `date` (the first of each month), and every column of
numbers of the tables, under its own name (two tables can't have a column
of the same name: `table-rename-column` one of them). The months run from
the earliest month any of them has data to the latest, every month
included. Several values in one month are averaged; a month with no data
is `nan`, or, with `:fill-forward #t`, that column's latest earlier value.

```lisp
(define mortgage (make-table "date" (vector (date 2023 1 5) (date 2023 1 12) (date 2023 3 2))
                             "mortgage" #(6.5 6.25 6.0)))
(define cpi (make-table "date" (vector (date 2023 1 1) (date 2023 2 1)) "cpi" #(300.5 301.1)))
(series-table (list mortgage cpi))   ; => (("month" . #(24276 24277 24278)) ("date" . #(2023-01-01 2023-02-01 2023-03-01)) ("mortgage" . #(6.375 nan 6.0)) ("cpi" . #(300.5 301.1 nan)))
```

**Putting it together** — attach the 30-year mortgage rate and the
10-year Treasury yield, month by month, to loan-level rows (this needs a
FRED API key):

```lisp
(define market (series-table (list (fred-table creds '("MORTGAGE30US" "DGS10"))) :fill-forward #t))
(define loans (sqlite-query conn "SELECT loan_id, monthly_reporting_period, current_interest_rate FROM loan_performance"))
(define loans (table-add-column loans "month"
                (yyyymm->month-number (table-column loans "monthly_reporting_period"))))
(define loans (table-join loans market "month" 'left))
(define loans (table-add-column loans "incentive"
                (vector-sub (table-column loans "current_interest_rate")
                            (table-column loans "MORTGAGE30US"))))
```

### Trading days (the NYSE's calendar)

(In `lisp_calendar.py`.) Which days the stock market is open, and counting
them. A **trading day** is a Monday through Friday that isn't a holiday of
the New York Stock Exchange. The NYSE publishes its holidays for the next
few years (https://www.nyse.com/trade/hours-calendars), but they follow
rules, so these functions work them out for any year:

- New Year's Day (January 1), Juneteenth (June 19, a holiday since 2022),
  Independence Day (July 4), and Christmas (December 25). One that falls on
  a Saturday is kept on the Friday before, and one on a Sunday on the
  Monday after. The exception is New Year's Day on a Saturday, which isn't
  kept at all: the market is open the Friday before.
- Martin Luther King Jr. Day (since 1998), the third Monday of January;
  Washington's Birthday, the third Monday of February; Memorial Day, the
  last Monday of May; Labor Day, the first Monday of September; and
  Thanksgiving, the fourth Thursday of November.
- Good Friday, the Friday before Easter.

A day the market closes early, such as the day after Thanksgiving, is a
trading day. Closings that weren't planned, for a funeral, a storm, or
September 11, 2001, are not known.

#### `(trading-day? date)`
`#t` if the market is open that day.

```lisp
(trading-day? (date 2026 10 7))      ; => #t
(trading-day? (date 2026 10 10))     ; => #f
(trading-day? (date 2026 11 26))     ; => #f
```

#### `(next-trading-day date)`
The date, if the market is open that day, and if not the first day after
it that it is.

```lisp
(next-trading-day (date 2026 11 14))     ; => 2026-11-16
(next-trading-day (date 2026 11 26))     ; => 2026-11-27
```

#### `(add-trading-days date n)`
The date `n` trading days after `date` (before it, if `n` is negative).
With `n` of 0, it is the date itself, a trading day or not.

```lisp
(add-trading-days (date 2026 11 20) 1)     ; => 2026-11-23
(add-trading-days (date 2026 11 20) 4)     ; => 2026-11-27
(add-trading-days (date 2026 11 30) -2)    ; => 2026-11-25
```

#### `(trading-days-between start end)`
How many trading days there are after `start`, up to and including `end`:
1 from a Friday to the Monday after it. Negative if `end` is before
`start`. Either can be a vector of dates -- the expirations of an option
chain, say -- and the answer is then a vector, with the other date used for
each.

```lisp
(trading-days-between (date 2026 11 20) (date 2026 11 23))    ; => 1
(trading-days-between (date 2026 11 20) (date 2026 11 30))    ; => 5
(trading-days-between (date 2025 12 31) (date 2026 12 31))    ; => 251
(trading-days-between (date 2026 11 20) (vector (date 2026 11 23) (date 2026 11 30)))    ; => #(1 5)
```

#### `(market-open?)`
`#t` if the stock market is open now: from 9:30 am to 4:00 pm on a trading
day. The computer's clock is taken to be on New York time. The functions that
fetch quotes (`option-spreads`, `option-positions`, `option-methods`) use it to
say that the bids and asks are the last close's.

#### `(nyse-holidays year)`
A vector of the dates in a year when the market is closed on a weekday.
For 2026 through 2028 they are the ones the NYSE publishes.

```lisp
(nyse-holidays 2028)
; => #(2028-01-17 2028-02-21 2028-04-14 2028-05-29 2028-06-19 2028-07-04 2028-09-04 2028-11-23 2028-12-25)
```

### Day counts and cash flows

(In `lisp_finance.py`.) How long a period is under a day count basis, and
the standard measures of a stream of cash flows: net present value,
internal rate of return, yield, duration, and convexity, and the level
payment on a loan. The math is done in double precision, however the cash
flows are stored.

**Day count bases.** A basis is written as a string or a symbol, in upper
or lower case — `"30/360"`, `'act/360`, ...:

| Basis | Days | Year | Used for |
|---|---|---|---|
| `30/360` | every month counts as 30 days: a 31st counts as the 30th, and so does the second date's 31st when the first date is the 30th or 31st | 360 | US corporate bonds, mortgages, agency MBS |
| `30E/360` | the same, except that any 31st counts as the 30th | 360 | Eurobonds |
| `ACT/360` | actual | 360 | money markets, SOFR |
| `ACT/365` | actual | 365 | sterling; Excel's `XNPV` and `XIRR` |
| `ACT/ACT` | actual | the actual length of each calendar year the period touches, 365 or 366 | ISDA swaps; Treasuries are close to it |

**Cash flows** are a list or a vector of amounts, one per period, the
periods equally spaced (`xnpv` and `xirr` take a date for each amount
instead). `npv` and `irr` count the first amount as now; `present-value`,
`bond-yield`, `duration`, and `convexity` count the first as one period from
now, as a bond's cash flows are. A **rate** is per period; a **yield** is
per year, compounded `periods-per-year` times a year.

#### `(day-count d1 d2 basis)`
The number of days from `d1` to `d2` under `basis`. Either date may be a
vector of dates.

```lisp
(day-count (date 2024 1 31) (date 2024 3 1) "30/360")    ; => 31
(day-count (date 2024 1 31) (date 2024 3 1) "ACT/360")   ; => 30
(day-count (date 2024 1 29) (date 2024 3 31) "30/360")   ; => 62
(day-count (date 2024 1 29) (date 2024 3 31) "30E/360")  ; => 61
```

#### `(year-fraction d1 d2 basis)`
The fraction of a year from `d1` to `d2` under `basis`: the fraction of a
year's interest that accrues between them. Either date may be a vector of
dates.

```lisp
(year-fraction (date 2024 1 15) (date 2024 7 15) "30/360")    ; => 0.5
(year-fraction (date 2024 1 15) (date 2024 7 15) "ACT/360")   ; => 0.5055555555555555
(year-fraction (date 2024 1 15) (date 2024 7 15) "ACT/365")   ; => 0.4986301369863014
(year-fraction (date 2023 7 1) (date 2024 7 1) "ACT/ACT")     ; => 1.0013773486039375
(* 1000000 0.05 (year-fraction (date 2024 1 15) (date 2024 7 15) 'act/360))   ; => 25277.777777777777
```

The last line is the interest on $1,000,000 at 5% for that half year,
ACT/360.

#### `(npv rate cashflows)`
The net present value, at `rate` per period, of cash flows one period
apart, the first of them now (so it isn't discounted). Excel's `NPV`
counts the first cash flow as one period away instead.

```lisp
(npv 0.1 (list -100 60 60))    ; => 4.132231404958667
```

#### `(irr cashflows [low high])`
The internal rate of return: the rate per period at which the `npv` of
the cash flows is 0. It's found by bisection: first two rates between
which the npv changes sign — trying -99%, every 1% from -95% to 100%, and
a few higher rates, and taking the pair nearest 0 — then halving that
interval until the rate is known to 12 decimal places. Cash flows that
change sign more than once can have more than one IRR; give `low` and
`high` to look for one between them. An error if there's none.

The answers are exact to about 12 decimal places, which is why 10% prints
as 0.10000000000029105.

```lisp
(irr (list -100 60 60))                    ; => 0.13066238629195137
(irr (list -100 230 -132))                 ; => 0.10000000000029105
(irr (list -100 230 -132) 0.15 0.5)        ; => 0.20000000000022736
```

#### `(xnpv rate dates cashflows [basis])`, `(xirr dates cashflows [basis])`
`npv` and `irr` for cash flows on the given dates, which needn't be evenly
spaced. `rate` is per year; each cash flow is discounted to the first date
by its `year-fraction` from it, under `basis` — `ACT/365` unless given,
as in Excel's `XNPV` and `XIRR`.

```lisp
(define dates (list (date 2008 1 1) (date 2008 3 1) (date 2008 10 30)
                    (date 2009 2 15) (date 2009 4 1)))
(define amounts (list -10000 2750 4250 3250 2750))
(xnpv 0.09 dates amounts)      ; => 2086.647602031535
(xirr dates amounts)           ; => 0.3733625335191027
```

#### `(payment rate periods principal)`
The level payment each period that pays off `principal`, with interest
at `rate` per period, in `periods` payments — for a mortgage, the monthly
payment, with `rate` the annual rate divided by 12, and `periods` the
number of months. At a rate of 0 it's `principal / periods`.

```lisp
(payment (/ 0.065 12) 360 300000)          ; => 1896.2040704788958
(* 12 (irr (cons -300000 (loop repeat 360 collect (payment (/ 0.065 12) 360 300000)))))
                                           ; => 0.06499999999883582
```

The second line checks the first: the loan's cash flows, as the lender
sees them, have an IRR of 6.5% a year.

#### `(bond-cashflows coupon-rate years periods-per-year [face])`
A bond's cash flows from now to maturity, as a vector: a coupon of
`face * coupon-rate / periods-per-year` each period, and the face value
with the last coupon. `face` is 100 unless given, so prices come out per
100 of face value. `years * periods-per-year` must be a whole number.

```lisp
(bond-cashflows 0.06 5 2)      ; => #(3.0 3.0 3.0 3.0 3.0 3.0 3.0 3.0 3.0 103.0)
```

#### `(present-value yield periods-per-year cashflows)`
What cash flows one period apart, the first one period from now, are
worth at an annual `yield`, compounded `periods-per-year` times a year:
for a bond, its price.

```lisp
(define flows (bond-cashflows 0.06 5 2))
(present-value 0.05 2 flows)   ; => 104.37603196548555
```

#### `(bond-yield price periods-per-year cashflows)`
The annual yield, compounded `periods-per-year` times a year, at which
the cash flows' `present-value` is `price` — found as `irr` finds a rate.

```lisp
(define flows (bond-cashflows 0.06 5 2))
(bond-yield 104.376 2 flows)   ; => 0.050000071207177824
```

#### `(duration yield periods-per-year cashflows)`, `(modified-duration yield periods-per-year cashflows)`, `(convexity yield periods-per-year cashflows)`
`duration` is the Macaulay duration, in years: the average time until the
cash flows arrive, each weighted by its present value. `modified-duration`
is that divided by `1 + yield / periods-per-year`: how much the price
changes, as a fraction of itself, for a change of 1 (that is, 100%) in the
yield — so a rise of 0.0001 (1bp) lowers the price by about
`modified-duration / 10000` of itself. `convexity`, in years squared, is
how much the duration itself changes with the yield. Together, a change
`dy` in the yield changes the price by about
`price * (- (* modified-duration dy)) + price * convexity * dy * dy / 2`.

```lisp
(define flows (bond-cashflows 0.06 5 2))
(duration 0.05 2 flows)            ; => 4.4084075904925575
(modified-duration 0.05 2 flows)   ; => 4.300885454139081
(convexity 0.05 2 flows)           ; => 22.079043263522394
```

## Statistical models

For the statistics of a vector -- mean, standard deviation, quantiles,
correlation -- see "Vector math and statistics", in the
[language manual](lisp_interpreter_reference.md#vector-math-and-statistics).

### Yield curves and paths of rates

The Treasury's, the Fed's and SOFR futures' yield curves, and paths of interest rates made from them with
a two-factor model fitted to option prices, are in their own manual, [lisp_paths_manual.md](lisp_paths_manual.md):
what you do to make paths, from the very beginning, what the program does, and every function. The
functions: `treasury-par-curve`, `latest-treasury-points`, `par-curve-zeros`, `treasury-zero-curve`,
`curve-forward-rates`, `forward-rates-table`, `curve-discount-factors`, `bond-cash-flows`, `bond-z-spread`, `bond-key-rate-durations`,
`bond-accrued-interest`, `bond-flows-by-month`, `gsw-curve`, `gsw-parameters`, `svensson-zero-rates`,
`svensson-forward-rates`, `gsw-zero-curve`, `sofr-forward-curve`, `extend-forward-curve`, `tips-curve`;
`term-premium-decomposition`, `yield-slope-decomposition`, `yield-slope-inflation`;
`simulate-rate-paths`, `simulate-mortgage-rate-paths`, `simulate-rate-factors`, `rate-curve-on-date`,
`curve-par-yield`, `path-present-values`, `callable-bond-value`, `callable-bond-oas`; `calibrate-rate-model`,
`calibrate-to-note-options`, `note-option-comparison`, `note-option-rows`, `note-option-volatilities`, `note-option-rate-volatility`, `sofr-calibration-data`.

### Regression models

Regression has its own manual, [lisp_regression_manual.md](lisp_regression_manual.md): the kinds of fit
(least squares, least absolute deviation, a quantile, logistic, Poisson, ridge and lasso, and a formula of
your own), splines that bend at knots, standard errors for rows that come in groups or in time order, the
functions that report, predict with, and evaluate a model, the measures of fit, and cross-validation. The
functions: `linear-regression`, `lad-regression`, `quantile-regression`, `logistic-regression`,
`poisson-regression`, `ridge-regression`, `lasso-regression`, `nonlinear-regression`; `spline-regression`,
`spline-lad`, `spline-quantile`, `spline-logistic`, `spline-poisson`, `suggest-knots`; `model-report`,
`model-coefficient-table`, `model-predict`, `model-evaluate`, `model-residuals`, `model-lift-table`,
`model-coefficients`, `model-intercept`, `model-slope`, `model-floor`, `model-ceiling`, `model-kind`,
`model?`; `cross-validate`.

### Models fitted to Freddie Mac's loans

Three libraries fit models to a sample of Freddie Mac's 30-year fixed-rate loans: a SQLite database, made by the scripts in `load_freddie_data/`
(its `README.md` says how), with every month of each loan.

- [`freddie_prepayment.lsp`](../lisp_interp/lib/freddie_prepayment.lsp): how fast loans prepay ([`notebooks/freddie_prepayment_model.ipynb`](../lisp_interp/notebooks/freddie_prepayment_model.ipynb));
- [`freddie_default.lsp`](../lisp_interp/lib/freddie_default.lsp): how many default, what is lost when they are sold, and what became of them
  ([`notebooks/freddie_default_model.ipynb`](../lisp_interp/notebooks/freddie_default_model.ipynb));
- [`freddie_loans.lsp`](../lisp_interp/lib/freddie_loans.lsp): what the two share.

**What they share.** Most of the models are of a **monthly rate**: the share of a loan's balance that something happened to in a month (that it prepaid, the
smm; that defaulted, the mdr), a `spline-logistic` of it, with each row weighted by the balance, so that over a pool it is the pool's rate. `(annual-rate monthly)`
is twelve months of it in percent, 1 - (1 - monthly)^12: the CPR of an smm, the CDR of an mdr; `(monthly-rate annual)` is the other way. (Both are in
`lib/prepayment_speed.lsp`, with the deal's prepayment speeds.) A model looks at a list of `predictor`s, each a name, what it is in
SQL, and its knots; a knot without data on both sides of it, from the 1st to the 99th percentile, is left out (`knots-within`): its hinge would be a column of
zeros, or one that a few rows could make as steep as they liked.

What a model is fitted to is a `loan-data` (the periods, the outcomes, the weights, and the predictors). A model is tried on loans it was not fitted to (a
`sample_bucket` of 80 or more): `(rate-by-month model data label)` is a table of the annual rate (`label`, `"CPR"` or `"CDR"`) of all the rows of a month together,
and what the model says it was; `(plot-rate-by-month (list (list name model data) ...) label)` draws it for several models; `(rate-misses (list (list name model data)
...) split label)` is a table of how far each model is from its data, on average over the months, before the date `split` and from it on. `(model-curve model predictors
loan name values)` is what a model says of a loan as one of its predictors takes each of the values.

**Prepayments.** A `spline-logistic` of the smm, the share of a loan's scheduled balance that it prepaid in a month (1 for a loan paid off, and a part for a loan paid
down early). The predictors are `prepayment-predictors`: the incentive (the loan's rate over the survey rate of new mortgages, in basis points), the age, the loan size,
the credit score, the loan-to-value now, the spread at origination, burnout, the shares on investment properties and second homes and of cash-out and other
refinances, and two seasons. It can be fitted two ways, on the same predictors, so that the two can be compared: `(freddie-loan-months conn where)`, every month of
every loan that is `where` (an SQL condition, such as `"sample_bucket < 80"`), and `(freddie-groups conn where)`, the months of loans that are alike put together,
each group's smm and the averages of its loans (the averages of groups are closer together than the loans, so the groups can lose a knot that the loans keep).
`(fit-prepayment-model data)` fits either. `(prepayment-s-curve model)` is the CPR of `typical-prepayment-loan` for each incentive from -200 to 400 basis points, and
`(plot-prepayment-s-curves (list (list name model) ...))` draws them.

**The simplest model: incentive and age.** `(freddie-rate-age-groups conn where)` puts the months of loans together by the loan's rate, its age and
the month (all the loans of a group have the same incentive, as the survey rate is the month's): each group's smm, all that its loans prepaid over all of
their scheduled balances, weighted by that balance. `(fit-rate-age-model data)` fits a `spline-logistic` of it on the incentive and the age alone
(`rate-age-predictors`), `(rate-age-s-curve model [:age 36])` is its S-curve for a loan of that age, and `(actual-s-curve data [:step 25 :youngest 0
:oldest 360])` is what the loans of those ages did, for each incentive rounded to the nearest `step` basis points: the CPR of all of them together, and
their balance. Over the whole database (37 million loan months, 1.6 million groups) it takes about a minute and a half.

```lisp
(define conn (sqlite-open "/Users/morris/freddie_data/freddie_loans.db"))
(define groups (freddie-rate-age-groups conn "1 = 1"))
(define simple (fit-rate-age-model groups))
(display-table (rate-age-s-curve simple :age 36))
(display-table (actual-s-curve groups :youngest 24 :oldest 60))     ; loans two to five years old
```

**For a deal.** `(freddie-prepayment-model [:home-price-growth 3.0 :mortgage-spread 1.75 :fit model])` is a prepayment model of the kind that a deal is given,
`(model piece path)` (see "The prepayment model" in [lisp_cmo_manual.md](lisp_cmo_manual.md)): for a `collateral-piece` and a path of rates, the CPR of each month of
the piece, from what the fitted model looks at in each month, `(prepayment-model-columns piece path)`. The incentive is the wac less the rate of a new mortgage, the
path's 10-year yield plus `:mortgage-spread` (percent); the age goes on from the piece's; the loan size and the loan-to-value are paid down by the scheduled payments,
and the loan-to-value falls as home prices grow by `:home-price-growth` (percent a year); burnout counts the months in the money; the seasons are of the months from
the path's first payment. What a piece does not say is taken from `unknown-piece`. The fitted model is the one that comes with the library,
`lib/freddie_prepayment_fit.json`, which `(freddie-prepayment-fit)` reads, unless `:fit` is another; the prepayment notebook makes it, with
`(save-freddie-prepayment-fit model path)`. In the same way `(freddie-default-model [:home-price-growth :mortgage-spread :fit])` gives the CDR of each month of a piece
(from `(default-model-columns piece path)`), and `(freddie-severity-model [:home-price-growth :mortgage-spread :lag 18 :fit])` the severity, from 0 to 1, of the loans that
default in each month, sold `:lag` months later (from `(severity-model-columns piece path)`); they read `lib/freddie_default_fit.json` and
`lib/freddie_severity_fit.json`, which the default notebook makes with `(save-freddie-default-fits default-model severity-model directory)`. A deal uses them when it is
told that its loans default (see "Defaults, from the default model" in the CMO manual). What the three models share, the piece along the path of rates, is
`(piece-on-path piece path home-price-growth mortgage-spread)`, in `freddie_loans.lsp`.

**Defaults.** A loan defaults in the first month that it is six months delinquent, unless it is in forbearance or delinquent because of a disaster (as most loans that
were, in 2020 and 2021, were), or that the home is taken, or that the loan ends in a short sale, a third-party sale, an REO sale or a sale of the note while it is not
being paid; it defaults once. `(freddie-default-months conn where)` is the months of the loans that have not defaulted yet, the outcome 1 in the month of the default,
weighted by the balance, and `(fit-default-model data)` a `spline-logistic` of it: the mdr. The predictors are `default-predictors`: the credit score, the
loan-to-value now, the age, the debt-to-income, the spread at origination, the incentive, the loan size, an investment property, a second home, a cash-out refinance,
another refinance, and one borrower. `(default-ltv-curves model)` is the CDR of `typical-default-loan` against its loan-to-value now, a column for each of three
credit scores, and `(plot-default-ltv-curves model)` draws it.

**Losses.** `(freddie-liquidations conn where)` is the sales of defaulted loans that Freddie reports a loss for (short sales, third-party sales and REO sales): the
severity of each, the loss (the balance, the unpaid interest and the costs, less what the home sold for and what mortgage insurance and others paid) over the balance,
weighted by the balance, by the year of the sale. `(fit-severity-model data)` is a `spline-regression` of it on `severity-predictors`: the loan-to-value at the default,
the balance, the mortgage insurance, the months from the default to the sale, and an investment property. `(severity-by-year model data)` is the severity of each year's
sales together, and what the model says, in percent; `(severity-ltv-curve model)` is the severity of `typical-liquidation` against the loan-to-value at the default.
`(default-outcomes conn)` is a table of what became of the loans that defaulted each year: the share of their balance sold at a loss, sold as a note, paid off, sold as
a note after it was being paid again, and not over yet; the severity, the months to the sale, and the **loss given default**, the losses over all that defaulted, which
is less than the severity, as not every default is sold at a loss.

```lisp
(define conn (sqlite-open "/Users/morris/freddie_data/freddie_loans.db"))
(define by-loan (fit-prepayment-model (freddie-loan-months conn "sample_bucket < 80 AND period < '2019-01-01'")))
(plot-rate-by-month (list (list "loan by loan" by-loan (freddie-loan-months conn "sample_bucket >= 80"))) "CPR")   ; on loans it was not fitted to
(define defaults (fit-default-model (freddie-default-months conn "sample_bucket < 80 AND period < '2019-01-01'")))
(plot-default-ltv-curves defaults)
(display-table (default-outcomes conn))
```

### Clustering by e-means

(In `lib/e_means.lsp`.) **Clustering** divides the rows of a table into `k` groups of rows that are alike. Each row is a
point, whose coordinates are its values in the columns you name; each cluster has a center; and the aim is a low
**loss**, the average squared distance from a point to its nearest center. The usual way, *k-means* (Lloyd's
algorithm), gives every point to its nearest center, moves each center to the average of its points, and
repeats, looking at every point (an *epoch*) for each move of the centers, often 25 times.

**e-means**, from Meta's FAIR laboratory ([arXiv 2611.09501](https://arxiv.org/abs/2611.09501), November 2026), moves the centers after each
small batch of points instead. It keeps a moving average of each cluster's points, counts each new batch for less as it goes,
so that the centers settle, and, every 5 batches, moves any center that is nearly useless into the cluster that is the most
spread out, to divide it. The size of a batch, and how much the first one counts, come from formulas the
authors fitted to many clusterings, so there's nothing to tune. The library's header explains each step.

What to expect, from `examples/e_means_example.lsp` (20,000 points with 24 coordinates, 100 clusters):

| Data | Lloyd's k-means | e-means, 1 epoch | 2 epochs | 3 epochs |
|---|---|---|---|---|
| 100 groups, well apart | 12.660 (19 epochs) | 11.720 | 11.693 | 11.693 |
| 400 groups, blurred together | 31.316 (25 epochs) | 32.101 | 31.399 | 31.300 |

So it's much better where the usual way gets stuck, with two centers in one group and one center between two others, and
about as good, in three epochs, where it doesn't. The gain in time is smaller here than the gain in epochs, since a small
batch has the overhead of a large one; the paper's times are for a program on a GPU. **For a few thousand rows**, the builtin
[`table-cluster`](lisp_interpreter_reference.md#tables), which is Lloyd's way from 10 different starts, is the one to use.

Not here: the paper's versions for even-sized clusters and for approximate nearest centers (for millions of clusters), and its
other way of finishing (a slower moving average, for a lower loss on points it hasn't seen).

#### `(e-means table columns k [:epochs 3] [:seed 0] [:batch-size b] [:peak-step a] [:revive #t])`
The rows of `table` in `k` clusters: a **clustering**. `columns` is a list of the names of the columns to compare the rows by.
They're compared as they are, so put columns in different units on the same scale first. A missing value is an error.
`:epochs` is how many times to look at every row. `:batch-size` and `:peak-step` (from 0 to 1) replace the formulas'
choices, and `:revive #f` leaves a useless center where it is, to see what moving them does. The same `:seed` gives the same clusters
again; it is given to `random-seed`, so it also decides the random numbers drawn afterward.

- `(clustering-centers c)`: a table with a row for each cluster: `cluster` (its number, from 1), `size`, and its center, in the columns' own names
- `(clustering-labels c)`: a vector with the number of each row's cluster, to put in the table with `table-add-column`
- `(clustering-losses c)`: the loss in each epoch, measured while the centers were moving
- `(clustering-revivals c)`: how many times a center was moved to divide another cluster
- `(clustering-epochs c)`, `(clustering-batch-size c)`, `(clustering-peak-step c)`, `(clustering-columns c)`: how it was made

```lisp
(define loans (make-table "balance" #(1.0 1.1 1.05 9.0 9.5 9.2 9.4)        ; in $100,000s
                          "rate"    #(3.0 3.1 2.9 7.0 7.2 6.9 7.1)))
(define found (e-means loans '("balance" "rate") 2))
(sort (table-column (clustering-centers found) "size"))                    ; => #(3 4)
(define labels (clustering-labels found))
(= (vector-ref labels 0) (vector-ref labels 2))                            ; => #t
(= (vector-ref labels 0) (vector-ref labels 3))                            ; => #f
```

#### `(lloyd-k-means table columns k [:epochs 25] [:seed 0])`
The same by the usual way, to compare with. With the same `:seed` it starts from the same centers. It stops early if no row
changes cluster; `clustering-epochs` says when.

#### `(clustering-loss clustering table)`
The average squared distance from the rows of `table` to the nearest of the clustering's centers: the lower, the better. The
table may hold rows that the clustering wasn't made from, to see how well the centers fit new data.

### Linear programming

(In `lisp_simplex.py`, which uses the simplex solver in
`simplex/simplex_solver.py`, next to `lisp_interp/`.) These solve linear
programming problems: find the values of the variables `x1, x2, ...` that
**minimize** (or **maximize**) `c1·x1 + c2·x2 + ...`, subject to
constraints of the form `a1·x1 + a2·x2 + ... <= b` (or `>=`, or `=`), with
every variable at least 0. The variables can have names of your choosing,
such as `gnma_30`, so a problem with many variables stays readable.

**A problem** is an association list of six lists (the six things
`simplex_solver.py`'s `parse_lp_file` returns):

| Part | Holds |
|---|---|
| `"objective"` | the objective's coefficients, one per variable |
| `"constraints"` | one list per constraint, holding its coefficients, one per variable |
| `"relations"` | one per constraint: `"<="`, `">="`, or `"="` |
| `"rhs"` | one per constraint: its right-hand side |
| `"variables"` | the variables' names, one per variable (optional in `lp-solve`) |
| `"goal"` | `"minimize"` or `"maximize"` (optional in `lp-solve`: the default is `"minimize"`) |

`"objective"` and each list in `"constraints"` have one number for every
variable, in the same order as `"variables"`, with a `0.0` for a variable a
formula doesn't use. You don't have to write those zeros: `lp-read-file`
fills them in from a file that uses variable names. You can also build a
problem in Lisp; see `lp-solve`.

`examples/linear_programming_example.lsp` is a worked example. It reads a problem
from `linear_programming_example.txt`: invest $100 million in four mortgage
pools for the most yield, within limits on concentration, average
duration, and credit risk. It solves the problem and prints the
allocation. Then it changes the problem in Lisp to see how the income
depends on the duration limit, and shows how an impossible limit is
reported. Run it from `lisp_interp/examples/`, where the problem file is:

```bash
python3 ../lisp_interpreter.py linear_programming_example.lsp
```

#### `(lp-read-file path)`
Reads a problem from a text file, and returns it as a problem list. The
file has this shape:

```
maximize
<the objective>
subject to
<constraint 1>
<constraint 2>
...
```

- The first line is `minimize` or `maximize` (in any mix of upper and
  lower case), and then a line with the objective. Maximizing is solved
  by minimizing the negative, and the optimal value is still reported as
  the maximum: see `lp-solve`.
- `subject to` starts the constraints, one per line. Each is a
  left-hand side, then a relation (`<=`, `>=`, or `=`), then the
  right-hand side, which is a single number.
- Blank lines, and lines starting with `#`, are ignored.
- All the numbers are read as floats.

The objective and the left-hand sides can be written either of two ways.
The objective decides which way the whole file uses.

**1. With variable names.** Write each as a formula, a sum of terms. A term
is a number and then a variable's name (`3 x`, `0.5 rate`), or just the
name (which means 1 times it). A file like this, the same problem as the
one in the second form below:

```
# Maximize 3x1 + 5x2
maximize
3 x1 + 5 x2
subject to
x1 <= 4
2 x2 <= 12
3 x1 + 2 x2 <= 18
```

The rules:

- **Spaces around everything.** Write `3 x1 + 5 x2`, not `3x1+5x2`: put a
  space between a number and a name, and around each `+` and `-`.
  (Something like `3x1` is an error that says so.)
- **Names** start with a letter or underscore, and have only letters,
  digits, and underscores (`gnma_30`, `rate2`, `_x`). Upper and lower case
  are different names. Use `_` where you'd use a space or a hyphen.
- **Order.** The variables are numbered in the order they first appear,
  starting with the objective, then the constraints. That's the order of
  `"variables"`, of the coefficients, and of the solution. A variable that
  appears only in a constraint costs nothing in the objective (its
  coefficient there is 0), and a variable a constraint doesn't mention has
  coefficient 0 in it.
- **A formula** can start with a `-` (`- x + 2 y`), and a name can appear
  more than once (`x + x` is `2 x`).

**2. With coefficients only.** Write a coefficient for every variable, in the
same order in every line, zeros included. The variables are named `x1`,
`x2`, and so on. A file for the same problem (`simplex/example_problem.txt`
is this file):

```
# Maximize 3x1 + 5x2, which is the same as minimizing -3x1 - 5x2
minimize
-3 -5
subject to
1 0 <= 4
0 2 <= 12
3 2 <= 18
```

Use this form for a problem with few variables. With many, the rows of
zeros are long, and easy to get wrong. Constraint lines here must all have
as many numbers as the objective does.

A file that doesn't follow the format is an error that names the problem
and shows the line. For the second file above:

```lisp
(define problem (lp-read-file "../simplex/example_problem.txt"))
problem
; => (("objective" -3.0 -5.0)
;     ("constraints" (1.0 0.0) (0.0 2.0) (3.0 2.0))
;     ("relations" "<=" "<=" "<=")
;     ("rhs" 4.0 12.0 18.0)
;     ("variables" "x1" "x2")
;     ("goal" "minimize"))
(lp-solve problem)     ; => (("solution" 2.0 6.0) ("optimal-value" . -36.0))
```

For the first file, saved as `problem.txt`, the problem is the same, except
that the objective is `(3.0 5.0)` and the goal is `("maximize")`, and
solving it gives `(("solution" 2.0 6.0) ("optimal-value" . 36.0))`: the
same values of `x1` and `x2`, and the maximum, 36, of `3x1 + 5x2`.

`linear_programming_example.txt` is a larger example of the first form.

#### `(lp-solve problem [max-iterations])`
Solves a problem, returning

```
(("solution" x1 x2 ...) ("optimal-value" . v))
```

the value of each variable, in the same order as the problem's
`"variables"` and `"objective"`, and the optimal value of the objective:
its minimum, or, if the problem's goal is `"maximize"`, its maximum. Use
`assoc` to get each one. Here's a problem built in Lisp: minimize `x1 + x2`
subject to `x1 + 2x2 >= 4` and `3x1 + x2 >= 6`:

```lisp
(define problem
  (list (cons "objective"   (list 1 1))
        (cons "constraints" (list (list 1 2) (list 3 1)))
        (cons "relations"   (list ">=" ">="))
        (cons "rhs"         (list 4 6))))
(define result (lp-solve problem))
result                                 ; => (("solution" 1.6 1.2) ("optimal-value" . 2.8))
(cdr (assoc "solution" result))        ; => (1.6 1.2)
(cdr (assoc "optimal-value" result))   ; => 2.8
```

A quoted list works too. In it, the relations and the goal can be symbols
(`<=`, `maximize`) rather than strings (`"<="`, `"maximize"`), which
`lp-solve` also accepts:

```lisp
; Minimize 2x1 + 3x2 subject to x1 + x2 = 10 and x1 <= 6.
(lp-solve '(("objective" 2 3)
            ("constraints" (1 1) (1 0))
            ("relations" = <=)
            ("rhs" 10 6)))     ; => (("solution" 6.0 4.0) ("optimal-value" . 24.0))

; Maximize 3x1 + 5x2 subject to x1 <= 4, 2x2 <= 12, and 3x1 + 2x2 <= 18.
(lp-solve '(("objective" 3 5)
            ("constraints" (1 0) (0 2) (3 2))
            ("relations" <= <= <=)
            ("rhs" 4 12 18)
            ("goal" maximize)))  ; => (("solution" 2.0 6.0) ("optimal-value" . 36.0))
```

To print each value beside its variable's name, go through the two lists
together. For a problem that names its variables, as one read from a file does:

```lisp
(define problem '(("objective" 3 5) ("constraints" (1 0) (0 2) (3 2)) ("relations" <= <= <=) ("rhs" 4 12 18)
                  ("goal" maximize) ("variables" "x1" "x2")))
(define result (lp-solve problem))
(do ((names (cdr (assoc "variables" problem)) (cdr names))
     (values (cdr (assoc "solution" result)) (cdr values)))
    ((null? names))
  (display (format "{:<4}{:>8.2f}\n" (car names) (car values))))
```

prints

```
x1      2.00
x2      6.00
```

**The iteration limit.** The solver works in steps (pivots). Give
`max-iterations`, a whole number of at least 1, to stop it after that many
steps; if it isn't done by then, it's an error. If you don't, the limit
is **three times the number of variables the solver works with**. That's the
problem's own variables, plus the ones the solver adds: a slack variable
for each `<=` constraint, a surplus variable and an artificial variable for
each `>=` constraint, and an artificial variable for each `=` constraint.
A problem with 4 variables and 3 `<=` constraints has 7, so the limit is
21. Ordinary problems finish in far fewer steps than that.

It's an error, with a message saying why, if:

- the problem has no solution: "Problem is infeasible" (the constraints
  contradict each other), or "Problem is unbounded" (the objective can
  go down forever, or up forever if maximizing);
- the solver doesn't finish within the iteration limit ("did not
  converge within 21 iterations", say). This can also happen, though
  rarely, when a problem makes the solver go around in a circle, which
  no limit would cure;
- the problem is malformed: a missing part, a constraint with the wrong
  number of coefficients, a count of relations or right-hand sides that
  doesn't match the constraints, a relation other than `<=`, `>=`, or
  `=`, a `"goal"` that isn't `"minimize"` or `"maximize"`, or a
  `"variables"` list that doesn't have one name for each variable.

Two things to know about the answers:

- **Rounding.** They're floats, so a value can come out as, say,
  `5.999999999999999` instead of `6`. Use `format` to show them rounded.
- **Large numbers are fine.** Costs and balances in dollars, even in the
  hundreds of millions, don't need to be scaled down. The solver uses the
  Big-M method, but it keeps M symbolic (as larger than any number)
  rather than choosing a particular big number that real costs could
  exceed. And it decides what counts as zero relative to the size of the
  problem's numbers.

```lisp
; Costs above a million: minimize 5,000,000 x1 subject to x1 >= 1.
(lp-solve '(("objective" 5000000) ("constraints" (1)) ("relations" >=) ("rhs" 1)))
                               ; => (("solution" 1.0) ("optimal-value" . 5000000.0))
```

### Stratification tables

(In `lisp_stratify.py`.) A **stratification** of a big table — loans,
say — is a small table with a row for each **bucket** of one column:
coupons under 4.0, 4.0 to 5.0, 5.0 to 6.0, ...; ten buckets of loan age
with the same number of loans in each; one row per state. Each row shows
how many loans are in the bucket, their total balance and its share of
the whole, and a summary of each other column — usually its
balance-weighted average. A last row, `total`, shows the same for the
whole table. It's like `table-group-by`, except that a group can be a
range of values, not just one value. `stratify` makes one such table, and
`stratify-all` makes a whole set of them from the same big table, each
bucketed a different way.

```lisp
(define loans
  (make-table "rate"    #(3.25 4.5 5.125 5.75 6.25 6.5 7.0 7.25 3.99 6.0)
              "balance" #(100000 250000 175000 300000 125000 90000 400000 60000 210000 50000)
              "age"     #(12 24 36 6 48 60 3 72 18 30)
              "state"   (vector "CA" "NY" "CA" "TX" "CA" "NY" "FL" "TX" "CA" "WA")))
(define summaries '(("rate" weighted-mean "WAC") ("age" weighted-mean "WALA")))
(define formats '(("total_balance" ",.0f") ("percent" ".1%") ("WAC" ".3f") ("WALA" ".1f")))

(display-table (stratify loans '("rate" (4.0 5.0 6.0 7.0)) summaries :weight "balance")
               formats)
```

prints

```
rate          count  total_balance  percent    WAC  WALA
------------  -----  -------------  -------  -----  ----
under 4.0         2        310,000    17.6%  3.751  16.1
4.0 to 5.0        1        250,000    14.2%  4.500  24.0
5.0 to 6.0        2        475,000    27.0%  5.520  17.1
6.0 to 7.0        3        265,000    15.1%  6.288  48.7
7.0 and over      2        460,000    26.1%  7.033  12.0
total            10      1,760,000   100.0%  5.574  21.3
```

#### `(stratify table by summaries [:weight column] [:total #f])`
One stratification table. **`by`** is `(column how)`: which column to
bucket, and how —

| `how` | The buckets |
|---|---|
| `(4.0 5.0 6.0 7.0)` | breakpoints: `under 4.0`, `4.0 to 5.0` (4.0 or more, but under 5.0), ..., `7.0 and over`. Dates work as breakpoints too, for a column of dates. |
| `(equal-count n)` | `n` buckets with the same number of rows in each |
| `(equal-weight n)` | `n` buckets with the same total weight in each (needs `:weight`) |
| `(top n)` | the `n` values with the most weight (or the most rows, without `:weight`), biggest first, then all the rest as `other` |
| `each` | one bucket per distinct value, in order |
| `year` | one bucket per calendar year, for a column of dates |
| `hide` | no table: `stratify-all` leaves the column out (`stratify-plan` marks a column this way when it has nothing to show) |

With `equal-count` and `equal-weight`, the cuts fall between values, so
rows with the same value are always in the same bucket — which can leave
fewer buckets than asked for, when many rows share a value — and each
bucket is labelled with its smallest and largest value. A row whose value
is missing (`nan`, or `'()`) goes in a last bucket, `missing`. A bucket
with no rows isn't shown. `by` can also be a list of `(column how)`, to
bucket by several columns at once, with a row for each combination of
buckets that has rows in it.

**`summaries`** is a list of `(column function [heading])`, one per
summary column. `function` is any of `table-group-by`'s (see the table
there): `sum`, `mean`, `weighted-mean`, `median`, `weighted-median`,
`(percentile p)`, `(weighted-percentile p)`, `min`, `max`, `stdev`, `mode`,
`weighted-mode`, `representative`, `first`, or `last`. The weighted ones
are weighted by the `:weight` column. `representative` is for a column
like a state, which can't be averaged: a value from the bucket that stands
for it. Missing values are skipped. The heading is `column (function)`
unless you give one, e.g. `("fico" (percentile 10) "FICO 10th")`.

```lisp
(define pool (make-table "rate"  #(3.25 4.5 3.99 5.75 7.0)
                         "fico"  #(700 720 730 750 710)
                         "state" (vector "CA" "NY" "CA" "TX" "FL")
                         "balance" #(100 250 210 300 400)))
(define by-rate
  (stratify pool '("rate" (5.0))
            '(("state" representative "a state") ("state" weighted-mode "biggest state")
              ("fico" weighted-median "FICO") ("fico" (percentile 10) "FICO 10th"))
            :weight "balance"))
(table-column by-rate "biggest state")   ; => #("CA" "FL" "FL")
(table-column by-rate "FICO")            ; => #(720.0 710.0 720.0)
(table-column by-rate "FICO 10th")       ; => #(704.0 714.0 704.0)
```

The table's columns are: the bucket, named after the column; `count`;
with `:weight`, the total weight — `total_balance`, for
`:weight "balance"` — and its share of the whole, `percent` (without
`:weight`, `percent` is the share of the rows); then the summaries. The
last row is the `total`, unless `:total` is `#f`. The numbers in a
stratification table are kept in full (double) precision, unlike a big
vector's, so a total balance is exact to the cent.

```lisp
(define pool (make-table "rate" #(3.25 4.5 6.25 7.0 nan) "balance" #(100 200 300 400 50)))
(define by-rate (stratify pool '("rate" (4.0 6.0)) '(("rate" weighted-mean "WAC")) :weight "balance"))
(table-column-names by-rate)       ; => ("rate" "count" "total_balance" "percent" "WAC")
(table-column by-rate "rate")      ; => #("under 4.0" "4.0 to 6.0" "6.0 and over" "missing" "total")
(table-column by-rate "count")     ; => #(1 1 2 1 5)
(table-column by-rate "total_balance")   ; => #(100.0 200.0 700.0 50.0 1050.0)
(table-column (stratify pool '("rate" (equal-count 2)) '()) "rate")
                                   ; => #("3.25 to 4.5" "6.25 to 7.0" "missing" "total")
```

Two columns at once — each state's loans, split at a 5.0 coupon:

```lisp
(display-table (stratify loans '(("state" (top 2)) ("rate" (5.0))) summaries
                         :weight "balance" :total #f)
               formats)
```

prints

```
state  rate          count  total_balance  percent    WAC  WALA
-----  ------------  -----  -------------  -------  -----  ----
CA     under 5.0         2        310,000    17.6%  3.751  16.1
CA     5.0 and over      2        300,000    17.0%  5.594  41.0
FL     5.0 and over      1        400,000    22.7%  7.000   3.0
other  under 5.0         1        250,000    14.2%  4.500  24.0
other  5.0 and over      4        500,000    28.4%  6.090  26.0
```

#### `(stratify-all table bys summaries [:weight column] [:total #f])`
A list of stratification tables, one for each `by` in the list `bys`, all
with the same summaries — the usual way to make a whole report at once,
then show each table:

```lisp
(define loans
  (make-table "rate"    #(3.25 4.5 5.125 5.75 6.25 6.5 7.0 7.25 3.99 6.0)
              "balance" #(100000 250000 175000 300000 125000 90000 400000 60000 210000 50000)
              "age"     #(12 24 36 6 48 60 3 72 18 30)
              "state"   (vector "CA" "NY" "CA" "TX" "CA" "NY" "FL" "TX" "CA" "WA")))
(define tables
  (stratify-all loans
    '(("rate" (4.0 5.0 6.0 7.0))
      ("age" (equal-count 3))
      ("balance" (100000 200000 300000))
      ("state" (top 3)))
    '(("rate" weighted-mean "WAC") ("age" weighted-mean "WALA"))
    :weight "balance"))
(dolist (table tables)
  (display-table table '(("total_balance" ",.0f") ("percent" ".1%") ("WAC" ".3f") ("WALA" ".1f")))
  (newline))
(map (lambda (t) (car (table-column-names t))) tables)   ; => ("rate" "age" "balance" "state")
```

#### `(stratify-plan table [:weight column])`
A first look at a table you have not seen before, without choosing the
buckets yourself. It returns a list of three things, `(bys summaries
formats)`, which are the arguments `stratify-all` and `display-table`
take. Each column, but the weight column, gets a way of bucketing:

| The column | Its `by` |
|---|---|
| empty, or with one distinct value | `hide` (no table) |
| 10 distinct values or fewer | `each` |
| dates | `year` |
| text, with more than 10 values | `(top 5)` |
| numbers, with a `:weight` | `(equal-weight 5)` |
| numbers, without | `(equal-count 5)` |

Each numeric column that is not hidden also gets a summary, its average
(`weighted-mean` with a `:weight`, `mean` without), headed `avg rate` for
a column `rate`, and a format that suits its numbers: `",.0f"` if any are
above 10,000 or below -10,000 (dollars, or people, perhaps); `".1%"` if
all are from 0 to 1; `".3f"` if all are under 20 (interest rates,
perhaps); `",.2f"` otherwise. `count`, `percent` and the `total_` column get formats too.
Change any of it before you use it: it is only a list.

```lisp
(define pool (make-table "balance" #(100000 250000 175000 300000 125000 90000 400000 60000 210000 50000 70000 80000)
                         "rate"    #(3.25 4.5 5.125 5.75 6.25 6.5 7.0 7.25 3.99 6.0 5.5 5.0)
                         "state"   (vector "CA" "NY" "CA" "TX" "CA" "NY" "FL" "TX" "CA" "WA" "OR" "NV")
                         "version" #(1 1 1 1 1 1 1 1 1 1 1 1)))
(define plan (stratify-plan pool :weight "balance"))
(first plan)    ; => (("rate" (equal-weight 5)) ("state" each) ("version" hide))
(second plan)   ; => (("rate" weighted-mean "avg rate"))
(third plan)    ; => (("count" ",d") ("percent" ".1%") ("total_balance" ",.0f") ("avg rate" ".3f"))

(destructuring-bind (bys summaries formats) plan
  (dolist (table (stratify-all pool bys summaries :weight "balance"))
    (display-table table formats)
    (newline)))
```

#### `(plot-stratification table [:formats formats] [:column heading])`
(In `lib/stratify_plot.lsp`.) A chart of one stratification table: a bar
for each bucket's share of the whole, and a line over the bars, on the
secondary axis, for what the buckets average, so that a change from
bucket to bucket is seen at once. The line is the table's first summary
unless `:column` names another column of the table. `:formats` is a list
of formats such as `display-table` takes, which write the axes' numbers.
The `total` row is left out, and a table with no summaries has only bars.
A table of several columns labels each bar with the buckets, joined by
` / `. It draws as `plot-chart` does, so it is a chart in a notebook cell.

```lisp
(destructuring-bind (bys summaries formats) (stratify-plan pool :weight "balance")
  (dolist (table (stratify-all pool bys summaries :weight "balance"))
    (display-table table formats)
    (plot-stratification table :formats formats)))
```

#### `(stratify-explorer table [:weight column] [:name text] [:plan saved])`
(In `lib/stratify_explorer.lsp`.) A **form in a notebook** for choosing how to stratify a table, instead of writing the
lists of `stratify-all` by hand. It is an *accordion*: a section for each column, which opens when its title is clicked.
In a column's section:

- a line about the column, from `table-profile`: its kind, how many values are distinct and missing, and its range;
- **Stratify by this column**: `hide` (no table of it), `each`, `top`, `equal-count`, `equal-weight` (with an `n` for
  those three), `year`, or `breakpoints`, typed as numbers (`4.0 5.0 6.0`) or, for a column of dates, dates
  (`2022-01-01 2024-01-01`);
- **+ and by another column**: what else its table is split by, as many columns as you like, each bucketed *as in its
  section* or in a way of its own -- a table of state, and by rate (under 5 and over) within each state, and by year
  within that. It is `stratify`'s list of `(column how)`;
- **Summarize it in the other tables**: a row for each summary, as many as you like -- **+ add a summary** adds one,
  and the **x** at the end of a row takes it away -- so a column can be summarized several ways: an average and a
  weighted average, the min, the average and the max, or the 10th, 50th and 90th percentiles. Each row is a function
  (any of `stratify`'s), the percentile (for the percentile functions), the heading of its column in the tables, and the
  format it is shown in (`".3f"`, `",.0f"`, `".1%"`). Choosing a function fills in a heading (`mean rate`, `wavg rate`,
  `rate p90`) and the format that suits the column's numbers, unless you have typed your own. A column begins with the
  summary `stratify-plan` suggests, or with one row of none;
- **Make this table**: its table alone, which is quicker than all of them, on a big table.

A section's title says what is chosen (`state: top 5, and by rate; representative`). Everything starts from what
`stratify-plan` suggests. Above the sections:

- the **weight** column (for the weighted functions and `equal-weight` buckets: none, or one of the table's numeric
  columns); the **chart line**, the summary the charts draw as a line over their bars (`plot-stratification`'s
  `:column`: the first summary, or any of the headings the form has now, which the choice follows as summaries are added
  and renamed); and boxes for **charts**, the **total row** (`stratify`'s `:total`), and **grids** (each table as a grid
  that sorts, `table-grid`, instead of as text);
- **The rows to use**: conditions, as many as you like (**+ add a condition**, and an **x** on each), which a row must
  all meet: a column, a test (`=`, `not =`, `<`, `<=`, `>`, `>=`, `one of`, `missing`, `not missing`), and a value -- a
  number, for a column of numbers; a date (`2025-01-01`), for one of dates; and for `one of`, values with commas between
  them (`CA, NY, TX`). With none, every row is used;
- **Make the tables**, which runs `stratify-all` on the rows to use and shows each table under the form (and its chart,
  if charts is ticked), and **Show the code**, which shows the code that does the same -- the `table-filter` of the rows,
  the `stratify-all` call, and `display-table` and `plot-stratification` for each table -- with `:name` for the table, to
  copy into a cell;
- a **name** (`"loans strata"`, from `:name`), and buttons that write the tables out under it: **Write CSV files**, a file
  for each table (`loans_strata-rate.csv`, `loans_strata-state-rate.csv`, in the notebook's folder); **Write a Google
  Sheet**, a spreadsheet of that name with a tab for each table, in their formats (`google-sheet`, with `creds`; sign in
  with `google-login` first); and **Write a report**, a Markdown file (`loans_strata.md`) with a heading and a table for
  each, after a line that says which rows were used and the weight.

Two summaries with the same heading are warned of above the sections at once. A weighted function or `equal-weight`
without a weight column, a breakpoint or a condition's value that isn't a number, or a split by a column that its own
section hides, is an error that says which column, shown under the form.

```lisp
(define explorer (stratify-explorer loans :weight "balance" :name "loans"))
explorer                                 ; the form: the value of a cell shows it
```

What Show the code shows for a form with a condition (balances of 60,000 or more), a table of state split by rate too,
and `mean` as a second summary of `rate`:

```
(define rows
  (table-filter loans
    (>= (table-column loans "balance") 60000)))
(define strats
  (stratify-all rows
    '(("rate" each)
      ("age" each)
      (("state" each) ("rate" (5.0))))
    '(("rate" weighted-mean "avg rate")
      ("rate" mean "mean rate")
      ("age" weighted-mean "avg age"))
    :weight "balance"))
(define formats
  '(("count" ",d")
    ...))
(dolist (table strats)
  (display-table table formats))
```

**Saving what is chosen.** Setting up the form for a table of thirty columns is work, and a new kernel forgets it.
`(stratify-explorer-save explorer "loans_strats.lsp")` writes everything the form says -- the boxes, the conditions,
and for each column how it is stratified, what it is split by, and its summaries -- to a file, as a Lisp list you can
read. `(stratify-explorer table :plan "loans_strats.lsp")` makes a form that starts from it, another day, or for
another table of the same columns (a column it hasn't is passed over). `:plan` takes the list itself too, from
`(stratify-explorer-settings explorer)`.

The form can also be read from a cell:

- `(stratify-explorer-plan explorer)` is what is chosen, as `(bys summaries formats)`: the arguments of `stratify-all`
  and the formats of `display-table`, as `stratify-plan` gives them.
- `(stratify-explorer-weight explorer)` is the weight column chosen, or `'()`.
- `(stratify-explorer-chart-column explorer)` is the heading of the summary the charts draw as a line, or `'()` for the
  first summary.
- `(stratify-explorer-rows explorer)` is the rows the conditions say to use: the table, filtered.
- `(stratify-explorer-tables explorer)` is the list of tables, as Make the tables makes them.
- `(stratify-explorer-code explorer)` is the code that Show the code shows, as text.
- `(stratify-explorer-settings explorer)` is everything the form says, as the list `stratify-explorer-save` writes.

`examples/stratify_example.lsp` makes a report of eight tables from a
pool of 5,000 made-up loans, and shows how to load real loan data from
SQLite instead. The tables are ordinary tables, so `write-columns-csv`
writes one to a CSV file, and `table-filter` and the rest work on them.

### Hand-drawn charts

(In `lib/hand_drawn_chart.lsp`.) `hand-drawn-chart` makes a simple chart that
looks drawn by hand, as an SVG string, of any number of series of numbers,
each drawn as bars or as a symbol (a square, triangle, star and the like).
Each end of each line (the axes, the sides of the bars, each stroke of a
symbol) is moved a small random distance, and all the text is in the
Architects Daughter font.

```lisp
(display-svg (hand-drawn-chart '("Jan" "Feb" "Mar")
               '(("sales" (3 5 4) "bar")
                 ("target" (4 4 5))
                 ("last year" (2 6 3) "triangle"))
               :title "Sales"))
(write-text-file "sales.svg" (hand-drawn-chart '("Jan" "Feb" "Mar") '(("sales" (3 5 4) "bar")) :seed 7))
```

The labels go under the horizontal axis. Each series is `(name values)` or
`(name values shape)`, with a value for each label, and the shape is `"bar"`,
`"stacked-bar"`, `"square"`, `"triangle"`, `"diamond"`, `"circle"`, `"cross"`
or `"star"`. The series with no shape get `"square"`, `"star"`, `"cross"`,
`"circle"`, `"triangle"` and `"diamond"` in turn; a bar is only drawn when
asked for. Several series of `"bar"` stand side by side. The series of
`"stacked-bar"` stand one on top of another, in the order of the list, in one
more bar, and the axis then starts at zero and ends at the highest stack. That
suits a loan's payments, to show that the principal and the interest add up to
the same amount while the interest falls and the principal rises:

```lisp
(display-svg (hand-drawn-chart '("1" "2" "3" "4" "5")
               '(("interest" (8 7 6 4 2) "stacked-bar")
                 ("principal" (2 3 4 6 8) "stacked-bar"))))
```

A series can be drawn against a second vertical axis, on the right, with its
own scale, written at its top and bottom, by adding `:axis 2` to it: for
numbers of very different sizes, such as housing starts and mortgage rates.
The key says `(right)` after the names of those series, and `:alt-y-min` and
`:alt-y-max` are the right axis's ends, as `:y-min` and `:y-max` are the left's.

```lisp
(display-svg (hand-drawn-chart '("2019" "2020" "2021" "2022" "2023")
               '(("housing starts" (1290 1380 1600 1550 1420) "bar")
                 ("mortgage rate %" (3.9 3.1 3.0 5.3 6.8) "star" :axis 2))
               :y-min 0))
```

A bar series can be filled with a scribble (a line going back and forth, as
if with a pencil) instead of a solid color, by adding `:scribble #t` to it;
`:scribble #t` among the chart's own keys does it for every bar, and a
series' own `:scribble #f` then keeps that one solid. The small bar in the
key is always solid.

```lisp
(display-svg (hand-drawn-chart '("1" "2" "3" "4" "5")
               '(("interest" (8 7 6 4 2) "stacked-bar" :scribble #t)
                 ("principal" (2 3 4 6 8) "stacked-bar"))))
```

Every series has its own color. The names are in a key under the labels. The vertical axis runs from
the lowest to the highest of all the numbers, written at its bottom and top;
`:y-min 0` makes the bars start from zero. The other keys are `:title`,
`:wobble` (the largest move of a point, in pixels; 4), `:seed` (a number, to
draw the same picture again), `:width` and `:height` (600 and 400), and
`:y-max`, and `:end-labels-only` (`#t` writes only the first and last labels,
when there are too many to fit). The saved file can be inserted into a Google Slide. The font is
fetched from Google Fonts when the picture is shown; without a connection a
cursive font stands in.

### Vega charts

(In `lib/vega.lsp`.) `vega-plot` draws a [Vega](https://vega.github.io/vega/)
or [Vega-Lite](https://vega.github.io/vega-lite/) specification in a notebook,
with its interactivity working: tooltips, selections, zooming and panning, and
the signals (Vega) or params (Vega-Lite) that the specification defines, such
as sliders and drop-down lists. The specification is Lisp data that is the
same as its JSON (an object is a hash table, an array a list: see
`parse-json`), or a string of JSON, so a `.vg` or `.json` file can be drawn
as it is.

<!-- not run by the tests: it needs a notebook and a connection to the internet -->
```lisp
(vega-plot (read-text-file "chart.vg"))
(vega-plot (parse-json "{\"data\": {\"values\": [{\"a\": 1, \"b\": 3}, {\"a\": 2, \"b\": 5}]},
                        \"mark\": \"line\",
                        \"encoding\": {\"x\": {\"field\": \"a\"}, \"y\": {\"field\": \"b\"}}}"))
(vega-plot spec :signals '(("cutoff" 50)))   ; start the signal cutoff at 50
```

The chart is drawn by the vega-embed JavaScript library, which the notebook's
browser loads from the internet, in a frame of its own so that the notebook's
styles do not change it. Keys: `:signals`, a list of `(name value)` that start
signals at values other than the specification's; `:frame-height`, the
frame's height in pixels until the chart is drawn (450; then the frame is made
as tall as the chart and its controls). `vega-html` takes the same arguments
and gives the HTML as a string, to save with `write-text-file`. On the
console, where nothing can be drawn, `vega-plot` writes the specification's
JSON.

## Games

### Backgammon

(In `lib/backgammon.lsp` and `lib/backgammon_net.lsp`; the example programs that use
them are `examples/backgammon_train.lsp` and `examples/backgammon_play.lsp`, and
"Backgammon, learned by self-play" in lisp_example_programs.md says how they work.)

A position is a vector of 26 numbers from the point of view of the player to move:
index 0 is that player's checkers on the bar, 1 to 24 the points (positive for its
checkers, negative for the opponent's), and 25 the opponent's checkers on the bar as
a negative count. Checkers borne off are not stored: `backgammon-off` counts them.
A **play** has its `board` (the position after the play, from the same point of view)
and its `steps`, each `(from to die)`, where from 0 is the bar and to 0 is bearing off.

- `(backgammon-start)` -- the opening position.
- `(backgammon-flip board)` -- the same position from the other player's point of view.
- `(backgammon-plays board dice)` -- every play with these dice (a list such as `(3 1)`
  or `(4 4 4 4)`), one for each distinct resulting position, following the rules: as
  many dice as possible must be used, and only one can be used, it must be the higher.
  A position with no legal move gives the one play that stays put.
- `(backgammon-roll)` and `(backgammon-opening-roll)` -- random dice; the opening
  roll is two different dice, the higher played first.
- `(backgammon-pips board)` and `(backgammon-opponent-pips board)` -- the pip counts;
  `(backgammon-off board)` and `(backgammon-opponent-off board)` -- the checkers borne
  off; `(backgammon-game-over? board)` -- whether the mover has borne them all off.
- `(backgammon-play-text play)` -- a play's steps in the usual notation, `13/7 8/5`;
  `(backgammon-parse-steps "24/18 bar/20 3/off")` reads the notation back, and
  `(backgammon-find-play plays steps)` gives the play with those moves, in any order.
- `(backgammon-show board)` -- draws the board from the mover's point of view: its
  checkers are X and the opponent's O.

```lisp
(backgammon-pips (backgammon-start))                 ; => 167
(equal? (backgammon-flip (backgammon-flip (backgammon-start))) (backgammon-start)) ; => #t
(length (backgammon-plays (backgammon-start) '(6 5))) ; => 7
(backgammon-play-text (backgammon-find-play (backgammon-plays (backgammon-start) '(6 5)) '((13 8) (24 18)))) ; => "24/18 13/8"
```

The network (`lib/backgammon_net.lsp`) follows TD-Gammon (Tesauro, 1995), with gammons
and the doubling cube. One hidden layer of sigmoid units, and five sigmoid outputs, each
the chance of an event for the player who just moved: wins (a single game or more), wins
a gammon or better, wins a backgammon, loses a gammon or worse, loses a backgammon. From
them, `backgammon-value` is the expected score in points, `2 * o0 + o1 + o2 - 1 - o3 - o4`,
from -3 to 3. Its 216 inputs (`backgammon-features`) are the board as TD-Gammon encodes it
(198: for each point and side, one unit each for at least one checker, at least two,
exactly three, and the checkers beyond three, halved; then the bar, the checkers off, and
whose turn is next), 6 crafted features for each side (blots, points made, points made
in its home board, advanced anchors and the longest prime, which are zero in a race, and
the pip count), a race flag (1 when no checker can hit another, `backgammon-contact?`), 4
race features that are zero in a contact position (each side's crossovers, the quarters of
the board its checkers still have to travel to be borne off, divided by 75, and each
side's wastage: checkers beyond two on its first two points, divided by 15), and a
constant 1.

- `(backgammon-new-net &key (hidden 40))` -- a network with small random weights
  (`random-seed` makes them repeatable). A network is a struct: `backgammon-net-hidden`,
  `backgammon-net-hidden-weights` (one row of 216 per unit, flat) and
  `backgammon-net-output-weights` (one row of a weight per unit and the bias, for each of
  the five outputs, flat).
- `(backgammon-value net board)` -- the expected score, in points, for the player who
  just moved to this position. `(backgammon-outcomes net board)` gives the five outputs,
  and `(backgammon-expected-points net board)` the score for the player on roll, who has
  not moved yet.
- `(backgammon-bearoff-chance board)` -- the exact chance that the player on roll wins an end
  game, or `#f` if the position is not one: nothing can be hit, and each side has either at most 6
  checkers (on any of its points) or any number up to 14 all on its 1 point. Both sides have
  borne off a checker, so there are no gammons. The chances are worked out, for the player on
  roll's best play at every roll, the first time one is asked for (a couple of seconds; `lisp_backgammon.py`).
  In these positions `backgammon-outcomes` (and so `backgammon-value`, and the network's play and cube
  decisions) gives the exact outputs, and never the network's; `(backgammon-use-exact-endgames! #f)`
  turns that off, and `(backgammon-network-outcomes net board)` always gives the network's own outputs.
  A self-play training game stops at the first of these positions: the move before it learns from the exact
  chance, and the rest of the game has nothing left to teach.
- `(backgammon-widen-net net extra)` -- a new network with `extra` more hidden units that plays almost as
  `net` does: the new units have random hidden weights but weights to the outputs of only 0.01, so training
  can start using them. `net` is not changed.
- `(backgammon-outcome result)` and `(backgammon-mirror outputs)` -- the outputs a winner
  should have, for a game worth 1, 2 or 3 (see `backgammon-result`, which gives the result
  of a finished game), and the outputs of the other player, which swap each side's
  gammons.
- `(backgammon-train! net games &key (learning-rate 0.1) (trace-decay 0.7))` -- trains the
  network by playing it against itself, with TD(lambda) and an eligibility trace for every
  weight of every output; returns the average number of moves a game took. It changes
  `net`. A game that runs past `backgammon-stall-limit` (300) moves has stalled, with neither
  side making progress; it is scored as a loss for both players, and `backgammon-stalled-games`
  is the number of such games in the last call, `backgammon-stalled-races` how many of them
  ended in a race (which should never happen), and `backgammon-stalled-borne-off` the checkers
  both sides had borne off in them altogether. Training does not use the cube, as in TD-Gammon: the cube is decided by the
  policies below.
- `(backgammon-train-against-heuristic! net games &key (learning-rate 0.1) (trace-decay 0.7))`
  -- the same training, but each game is the network against the heuristic player below, and
  the network learns only from its own moves. Returns the average number of moves a game took.
  Training against a fixed opponent first and then against itself is one way to start learning
  from a position that is not random (`backgammon_train.lsp` takes the number of such games as
  its fourth argument).
- `(backgammon-network-policy net &key (double-at 0.6) (too-good 1.2))`,
  `(backgammon-random-policy)` and `(backgammon-heuristic-policy)` -- ways of choosing
  plays and the cube. A policy is a struct, `backgammon-policy-choose` (the play to make),
  `backgammon-policy-double` (whether to double, before the roll) and
  `backgammon-policy-take` (whether to take a double, from the doubler's point of view).
  The network's policy plays the best position by its score, doubles when its expected
  score is at least `double-at` and below `too-good` (above that it plays on for the
  gammon), and takes unless the doubler's score is above 0.5. The random policy never
  doubles and always takes; the heuristic counts hits, points and blots.
- `(backgammon-match policy-a policy-b games)` -- the average points per game that policy
  A wins against B, with the cube and gammons, A moving first in alternate games. Afterward
  `backgammon-games-ended-by-drop` and `backgammon-games-ended-by-bear-off` say how many of the
  games ended each way (`backgammon-reset-game-endings!` sets them to 0).
- `(backgammon-save-net net file)` and `(backgammon-load-net file)` -- the network in a
  text file, as one Lisp list with its numbers exactly. A file saved before the cube and
  gammons were added has one output, and is refused.
- `(play-backgammon &key (file "backgammon_net.txt") (human-first #t) (log-file #f))` -- plays a game
  against the saved network. You type moves as `24/18 13/11`, `?` lists your plays and
  `quit` stops. Before each roll you may type `double`, and the computer takes or drops
  by its network; when the computer doubles, you are asked to take or drop. Returns
  `'human`, `'computer` or `'quit`. With `:log-file "games.txt"` each move, double and result
  is added to that file, one tab-separated line each: the game's start time, the kind of line
  (`game`, `move`, `cube` or `result`), then for a move its number, who made it, the dice,
  the cube, the position before it (26 numbers, yours positive), the play, the network's
  expected score for the mover after the play, and the play the network would have chosen
  with that play's score. The docstring has the details.

```lisp
(define net (backgammon-new-net :hidden 8))
(length (backgammon-features (backgammon-start)))    ; => 216
(length (backgammon-outcomes net (backgammon-start))) ; => 5
(backgammon-equity-of #(1 1 0 0 0))                   ; => 2
(backgammon-result (vector 0 0 0 0 0 0 0 -15 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0)) ; => 2
```

Training is slow in this interpreter: a game of the network against itself takes one to
three seconds, so the example program's default of 1000 games takes a long while, and
it saves the network after every 100 games.

## Investments

### Option prices

(In `lisp_options.py`.) Black-Scholes-Merton for European options on a
stock, Black's formula for them on a forward price, implied volatility, the
Greeks, the chance of ending in the money, and American options by a
binomial tree.

Every argument can be a number or a vector, with an element for each
option, so a whole option chain is priced at once, and the answer is then a
vector. `type` is `"call"` or `"put"`, in any case (tastytrade's `"Call"`
works), or `#t` or 1 for a call and `#f` or 0 for a put. `time` and `T` are
in years (30 days is 30/365.0), `rate` is the interest rate, continuously
compounded (0.04 for 4%), and `vol` is a year's volatility (0.2 for 20%).

#### `(bsm-price type spot strike time rate vol [:dividend-yield q])`
The Black-Scholes-Merton price of a European option on a stock at `spot`
that pays a continuous dividend yield `q` (0 unless given). For dividends
that are known amounts on known dates, see `american-price`, or Black's
formula on the forward.

```lisp
(format "{:.4f}" (bsm-price "call" 100 100 1 0.05 0.2))         ; => "10.4506"
(format "{:.4f}" (bsm-price "put" 100 100 1 0.05 0.2))          ; => "5.5735"
(vector-round (bsm-price (vector "call" "put") 100 #(95 105) 0.5 0.04 0.25) 4)   ; => #(10.7854 8.7008)
```

#### `(implied-vol price type spot strike time rate [:dividend-yield q])`
The volatility at which `bsm-price` gives `price`. It is found by
bisection: the range 0.1% to 500% is halved 50 times, each time keeping
the half the answer is in, since the price rises with volatility. `nan`
where no volatility gives the price, such as a price below what the option
would pay now.

```lisp
(format "{:.4f}" (implied-vol 10.4506 "call" 100 100 1 0.05))    ; => "0.2000"
```

#### `(bsm-delta ...)`, `(bsm-gamma ...)`, `(bsm-vega ...)`, `(bsm-theta ...)`, `(bsm-rho ...)`
The Greeks, with `bsm-price`'s arguments: how much the price changes.

| Greek | For |
|---|---|
| delta | a change of 1 in the stock's price |
| gamma | how much delta changes, for a change of 1 in the stock's price |
| vega | a change of 1 point (0.01) in volatility, as tastytrade has it |
| theta | a calendar day passing (1/365 of a year); negative, as an option loses value as it nears expiration |
| rho | a change of 1 point (0.01) in the interest rate |

```lisp
(format "{:.4f}" (bsm-delta "call" 100 100 1 0.05 0.2))     ; => "0.6368"
(format "{:.4f}" (bsm-gamma "call" 100 100 1 0.05 0.2))     ; => "0.0188"
(format "{:.4f}" (bsm-vega "call" 100 100 1 0.05 0.2))      ; => "0.3752"
(format "{:.4f}" (bsm-theta "call" 100 100 1 0.05 0.2))     ; => "-0.0176"
(format "{:.4f}" (bsm-rho "call" 100 100 1 0.05 0.2))       ; => "0.5323"
```

#### `(bsm-probability-in-the-money type spot strike time rate vol [:dividend-yield q])`
The chance that the option ends in the money (the stock's price at
expiration above the strike, for a call, or below it, for a put) in the
Black-Scholes model: N(d2) for a call and N(-d2) for a put, where
d2 = (ln(spot / strike) + (rate - q - vol²/2) time) / (vol √time). It is a
*risk-neutral* chance: one in a model where the stock grows at the
interest rate (less q), not at what it is expected to earn. So it isn't a
forecast of how likely the option is to pay off; it's a step in the
formula, and what an option that pays 1 if it ends in the money would cost,
before discounting.

```lisp
(format "{:.4f}" (bsm-probability-in-the-money "call" 100 100 1 0.05 0.2))   ; => "0.5596"
(format "{:.4f}" (bsm-probability-in-the-money "put" 100 100 1 0.05 0.2))    ; => "0.4404"
(vector-round (bsm-probability-in-the-money (vector "call" "put") 100 #(95 105) 0.5 0.04 0.25) 4)   ; => #(0.6236 0.5992)
```

#### `(black-price type forward strike T discount vol)`, `(black-implied-vol type price forward strike T discount)`
Black's formula, from the forward price `F` and the discount factor:
`discount * (F N(d1) - K N(d2))` for a call and `discount * (K N(-d2) -
F N(-d1))` for a put, with `d1 = log(F/K) / (vol sqrt(T)) + vol sqrt(T) /
2` and `d2 = d1 - vol sqrt(T)`. It is the same formula as `bsm-price`,
since `F = spot e^((rate - q) T)` and `discount = e^(-rate T)`; and for a
stock that pays known dividends, `F` is its price less their present value,
grown at the interest rate. `black-implied-vol` finds the volatility as
`implied-vol` does.

```lisp
(format "{:.4f}" (black-price "call" 105.13 100 1 0.9512 0.2))   ; => "10.4520"
```

#### `(normal-cdf x)`, `(normal-quantile p)`
`normal-cdf` is the chance that a standard normal number is below `x`:
`0.5 (1 + erf(x / sqrt 2))`. `normal-quantile` goes the other way: the number
that a standard normal number is below with chance `p` (between 0 and 1).
Either can be given a vector.

```lisp
(normal-cdf 0)                 ; => 0.5
(normal-quantile 0.975)        ; => 1.9599639845400534
```

#### `(american-price type spot strike time rate vol [:dividend-yield q] [:dividends table] [:steps n] [:early-exercise #f])`
The price of an option that can be exercised before it expires, by a
binomial tree (Cox, Ross, and Rubinstein's). In each of `:steps` steps (200
unless given) the price goes up by a factor `u = e^(vol sqrt(dt))` or down
by `1/u`, with the chance of going up that makes the stock grow at the
interest rate, less `q`. Working back from expiration, the option is worth,
at each point, the larger of what it would pay if exercised then and what
keeping it is worth.

- `:dividends` is a table of `time` (in years from now) and `amount`
  columns, for dividends that are known amounts on known dates. The tree is
  of the price less the present value of the dividends still to come before
  expiration, and an option exercised early gets the whole price: the usual
  way to handle them ("escrowed dividends"). A dividend after the option
  expires counts for nothing.
- `:early-exercise #f` prices the European option with the same tree. The
  difference between the two is what the right to exercise early is worth,
  without the tree's own small error (about 0.01 on these examples): a
  tree's price is close to the formula's, not the same.
- An American call on a stock that pays no dividends is never worth
  exercising early, so it is worth what the European one is. An American put
  can be, and so can a call just before a dividend.

```lisp
(format "{:.4f}" (american-price "put" 100 100 1 0.05 0.2))                     ; => "6.0864"
(format "{:.4f}" (american-price "put" 100 100 1 0.05 0.2 :early-exercise #f))  ; => "5.5635"
(define dividend (make-table "time" #(0.5) "amount" #(5.0)))
(format "{:.4f}" (american-price "call" 100 100 1 0.05 0.2 :dividends dividend))                     ; => "7.9168"
(format "{:.4f}" (american-price "call" 100 100 1 0.05 0.2 :dividends dividend :early-exercise #f))  ; => "7.5802"
```

#### `(american-implied-vol price type spot strike time rate [american-price's options])`
The volatility at which `american-price` gives `price`, by bisection, as
`implied-vol` finds it; `nan` where none does. It prices a tree 50 times
for each option, so it takes a moment for a chain: fewer `:steps` make it
faster.

#### `(binomial-tree type spot strike time rate vol [american-price's options])`
Every node of the tree `american-price` prices one option with, to see how
it gets its answer: a table, from the first step to the last, with a row
for each node. It has 5 steps unless `:steps` says otherwise, so it can be
read. Its columns:

| Column | What it holds |
|---|---|
| `step` | the step, 0 for now |
| `ups` | how many of the steps to this node went up |
| `time` | in years |
| `price` | the stock's price there |
| `hold` | what keeping the option is worth there: the next step's values, weighted by the chances of going up and down, and discounted; `nan` at expiration |
| `exercise` | what exercising it there pays |
| `value` | the option's value there: the larger of `hold` and `exercise`, if it can be exercised early |
| `early` | 1 where exercising before expiration is worth more than keeping the option |
| `chance` | the chance of getting to the node: (its step choose `ups`) × *q*^`ups` × (1 − *q*)^downs, where *q* is the tree's chance of going up. Those of a step add up to 1 |

The first row's `value` is the option's price.

```lisp
(define tree (binomial-tree "put" 100 100 1 0.05 0.2 :steps 3))
(display-table tree)
(vector-round (table-column tree "value") 4)   ; => #(6.4996 2.1954 11.8691 0.0 4.893 20.6213 0.0 0.0 10.9053 29.2778)
(table-column tree "early")                    ; => #(0 0 0 0 0 1 0 0 0 0)
(vector-round (table-column tree "chance") 4)  ; => #(1.0 0.5438 0.4562 0.2957 0.4962 0.2081 0.1608 0.4047 0.3395 0.095)
```
After two steps down, at a price of 79.38, exercising the put pays
20.62, and keeping it is worth 18.97: it's exercised early.

#### `(binomial-probability-in-the-money type spot strike time rate vol [:dividend-yield q] [:dividends table] [:steps n])`
The chance that the option ends in the money in the tree `american-price`
uses (200 steps, unless `:steps` says): the `chance`s of the last step's
prices that are in the money, added up. It doesn't depend on whether the
option can be exercised early. Like `bsm-probability-in-the-money`, it is
a risk-neutral chance.

The tree's last step has only `steps` + 1 prices, so the chance jumps as
the strike passes each of them: it is near the formula's only to within the
chance of one of those prices, a few percent with 200 steps, and it gets
closer much more slowly than the tree's price does (a payoff changes
smoothly with the price at expiration; whether it is in the money doesn't).
With an even number of steps, one of the last prices is the stock's
price today, so for an option struck there, neither the call nor the put
is in the money at that price:

```lisp
(format "{:.4f}" (binomial-probability-in-the-money "put" 100 100 1 0.05 0.2 :steps 3))   ; => "0.4345"
(format "{:.4f}" (binomial-probability-in-the-money "call" 100 100 1 0.05 0.2))           ; => "0.5317"
(format "{:.4f}" (binomial-probability-in-the-money "call" 100 100 1 0.05 0.2 :steps 201)) ; => "0.5597"
```
(The 3-step put is in the money at the last two prices, 89.09 and 70.72:
0.3395 + 0.095 of the `chance` column above. The formula's call is
0.5596.)

### Implied volatility smiles: finding options out of line

`lib/vol_smile.lsp` fits a model of implied volatility to an option chain
from `tastytrade-option-chain`, to see which options are out of line with
the rest — which might be trading opportunities. For each option:

| | |
|---|---|
| `T` | the time to expiration in years: days / 365 |
| `F` | the forward price: the underlying's price, less the present value of any dividends before expiration, divided by the discount factor e^(−rT), for a fixed interest rate r |
| `K` | log(strike / F): how far the strike is from the forward |
| `Y` | T × implied volatility²: the total implied variance to expiration |

The implied volatilities are worked out from each option's bid, ask, and
mid with Black's formula on that same forward, rather than taken from
tastytrade, whose come from its own forward — far enough off, for BRK/B,
to put each call's implied volatility several points above the put's at
the same strike. Computing them here also gives the spread in volatility
terms (the volatility at the ask less that at the bid), the measure of
liquidity that matters for a model of volatility: a 1-cent spread on a
2-cent option is wide, and a 50-cent spread on a deep in-the-money
option can be wider still.

Only liquid options are fit: some volume today, some open interest, a bid,
and a spread no wider than `max-vol-spread` in volatility; and, unless
`:out-of-the-money-only` is `#f`, only out-of-the-money ones (calls above
the forward, puts below), since an in-the-money put's price includes
early exercise, which Black's formula leaves out. Then `Y` is fit by
least absolute deviation (`lad-regression`, so the options out of line
don't pull the fit toward themselves) to some of `T`, `sqrt(T)`, `K`,
`K*sqrt(T)`, and `K^2`. Within one expiration, `T` and `sqrt(T)` are the
same for every option, and `K*sqrt(T)` is `K` times a number, so each
expiration's fit is a parabola, `Y = a + b K + c K^2`; fit to all the
expirations at once (at least three), all five terms can be used.

#### `(fit-vol-smiles chain [:rate r :dividends table :max-vol-spread w :out-of-the-money-only flag :by-expiration flag :terms names])`
Fits the model. `:rate` (default `0.04`) is the interest rate; set it to
the current rate for the options' horizon. `:dividends` is a table of
`ex-date` and `amount` columns, as `alpha-vantage-dividends` and
`dividend-schedule` make; `'()`, none, by default. `:max-vol-spread` (default
`0.02`, 2 volatility points) is the widest spread an option can have and
be used. `:by-expiration` `#t` (the default) fits each expiration
separately, with the terms `("K" "K^2")` unless `:terms` gives others;
`#f` fits them all at once, with all five terms unless `:terms` gives
others. An expiration with fewer than twice as many options as the fit
has coefficients isn't fit. Returns a `vol-smile-fit` struct, whose
fields are:

- **`(vol-smile-fit-expirations fit)`**: a table with one row per expiration: `expiration-date`, `days`, `forward`, `parity-forward` (the forward that put-call parity implies, at the strike nearest the money — if it's far from `forward`, the rate is off, and calls will tend to look rich and puts cheap, or the other way around), `options` (how many were fit), `atm-vol` (the fit's volatility at the forward, K = 0), `intercept`, and a column for each term's coefficient.
- **`(vol-smile-fit-options fit)`**: a table of the options that were fit, with the chain's columns and `T`, `discount`, `forward`, `K`, `iv-bid`, `iv-mid`, `iv-ask`, `Y`, and what the model says about each: `fitted-iv`; `iv-residual`, `iv-mid` less `fitted-iv`; `model-price`, the option's price at `fitted-iv`; `signal`, `"rich"` if the bid is above `model-price` (it could be sold for more than the model says it's worth), `"cheap"` if the ask is below it, `""` otherwise; and `edge`, how far, in dollars per share: the bid less `model-price`, or `model-price` less the ask.
- **`(vol-smile-fit-models fit)`**: a list of `(expiration-date . model)`, for `model-report` and the other model functions.

#### `(show-vol-smiles fit [:count n])`
Shows the expirations table, the `n` (default 10) options furthest from
the fit, and every option marked rich or cheap, largest `edge` first.

#### `(plot-vol-smile fit expiration-date)`
Charts one expiration's implied volatilities against strike: at the bid,
at the ask, and the fit's.

The model uses `black-price` and `black-implied-vol`, which are built in:
see "Option prices".

```lisp
(load "vol_smile.lsp")
(define chain (tastytrade-option-chain creds "BRK/B" 4 25))
(define fit (fit-vol-smiles chain :rate 0.045))
(show-vol-smiles fit)
(plot-vol-smile fit (date 2026 11 20))

; one surface for all the expirations, with all five terms
(define surface (fit-vol-smiles chain :rate 0.045 :by-expiration #f))
(display (model-report (cdr (car (vol-smile-fit-models surface)))))
```

`examples/vol_smile_example.lsp` does all of this.

### Simulating investment prices

Paths of an investment's price, made from its own history (a block bootstrap), and started at the
market's volatility today with a volatility model, are in [lisp_paths_manual.md](lisp_paths_manual.md), Part 4.
The functions: `daily-returns`, `adjust-returns`, `dividend-schedule`, `bootstrap-path`, `bootstrap-days`,
`option-value`, `option-payoffs`, `volatility-model`, `volatility-history`, `volatility-forecast`.

### Checking option prices against simulated paths

`lib/option_check.lsp` finds the options in a chain whose prices are
furthest from what simulated paths of the underlying's price say they are
worth. `lib/vol_smile.lsp`, above, judges an option by the other options;
this judges it by the underlying's own history. It does all of it:

1. gets the option chain from tastytrade, the price history from Schwab,
   and the dividends from Alpha Vantage;
2. makes the returns, with the dividends in them, grown at the interest
   rate (see "Simulating investment prices");
3. makes a set of paths, as long as the longest option, with the last year's
   dividends supposed to go on;
4. values every option in the chain from those same paths, with
   `option-payoffs`, discounted at the interest rate; and
5. compares each option's price with its value, in volatility: the
   implied volatility of the price, `iv-mid`, and of the value, `model-iv`,
   as `vol_smile.lsp` works them out (Black's formula, on the forward that
   the dividends give).

```lisp
(load "option_check.lsp")
(define checked (check-option-prices creds "SPY" :rate 0.04))
(show-option-check checked)
```

#### `(check-option-prices creds symbol [options])`
The whole thing, for an underlying. `months` (3) is how many months ahead
to get expirations, and `strikes` (15) how many strikes nearest the price
to keep in each; its other options are `check-option-chain`'s, below. It
takes some seconds. The result is a table, with the options furthest out of
line first.

#### `(check-option-chain chain returns [options])`
The same, from a chain and returns you already have: `chain` is a table as
`tastytrade-option-chain` makes, and `returns` the underlying's table of
returns as `daily-returns` makes it, *with its dividends* if it pays any. It
is the function to use with a chain from another source, or for trying
other settings on one chain. Its options:

| Option | Default | What it does |
|---|---|---|
| `:start-date` | today | the date of the chain's prices. The time to each expiration is counted from it, in calendar days for the discounting and in trading days for the paths. (The rest of the day itself isn't counted: an option that expires today isn't checked.) |
| `:start-price` | the chain's `underlying-price` | the underlying's price at that time |
| `:rate` | 0.04 | the interest rate, continuously compounded: set it to the current one |
| `:dividends` | none | the table of the underlying's actual dividends, as `alpha-vantage-dividends` makes it, whose last year is supposed to go on (`dividend-schedule`); `'()` for none |
| `:paths` | 5000 | how many paths |
| `:block-size` | 10 | the days in a block of the history (see `bootstrap-path`: it changes the answer) |
| `:seed` | 1 | the paths' seeds are this one, and the next ones |
| `:max-vol-spread` | 0.02 | an option whose bid and ask are further apart than this in volatility isn't used |
| `:out-of-the-money-only` | `#t` | use only calls with strikes at or above the forward and puts at or below it: the paths' values leave out early exercise, which an option on a stock has, and an in-the-money option's price has more of it |
| `:min-paths-paid` | 50 | an option the paths pay something on in fewer paths than this is left out: they say too little about it |
| `:standard-errors` | 2 | a bid has to be above the value, or an ask below it, by this many standard errors of the paths' own noise to count as rich or cheap |
| `:forward-tolerance` | 0.002 | see below |
| `:match-volatility` | `#f` | `#t` multiplies the paths' volatility by the one number that makes the middle `iv-residual` 0: the market's overall level of volatility, in place of the history's (see below). The number is in the `volatility-scale` column, and `show-option-check` says it |
| `:expected-return` | none | the underlying's expected annual return, dividends included, 0.08 for 8%. It adds what each option is worth if the underlying does earn that: the last three columns below (see below) |
| `:volatility` | `#f` | `#t` fits a volatility model to the returns (`volatility-model`), or give one: the paths start at today's volatility and go back toward the history's (see "Starting paths from today's volatility"). The columns `start-volatility` and `long-run-volatility` have the two, and `show-option-check` says them |
| `:start-volatility` | the model's | with `:volatility`: the volatility the paths start at, for a year, such as the market's for the next month |
| `:early-exercise` | `#f` | `#t` allows for the right to exercise early: what it is worth (the American price less the European one, by `american-price`'s binomial tree at the option's own implied volatility) is taken off the bid, ask, and mid before they are compared with the paths' European values, and added to `model-price` after. Then in-the-money options can be checked too: give `:out-of-the-money-only #f` as well |

An option also has to be liquid, as `vol_smile.lsp` has it: traded today,
with open interest and a bid.

The result has the chain's own columns, and these:

| Column | What it holds |
|---|---|
| `iv-bid`, `iv-mid`, `iv-ask` | the implied volatility of the option's bid, mid, and ask |
| `model-price` | the option's value from the paths |
| `standard-error` | its error, from there being only so many paths |
| `paths-paid` | how many paths the option pays something on |
| `model-iv` | the implied volatility of `model-price` |
| `iv-residual` | `iv-mid` less `model-iv`: positive if the option is priced above the paths' value, negative if below. The options are in order of its distance from 0 |
| `iv-vs-expiration` | `iv-residual` less the middle (median) one of the options that expire the same day |
| `signal` | `"rich"` if the bid is above `model-price`, `"cheap"` if the ask is below it, `""` if neither |
| `edge` | how far: the bid less `model-price`, or `model-price` less the ask (0 for neither) |
| `volatility-scale` | with `:match-volatility`: the number the paths' volatility was multiplied by, the same in every row |
| `expected-value` | with `:expected-return`: the present value, at the interest rate, of what the option pays on average if the underlying earns that return |
| `favors` | with `:expected-return`: `"buying"` if `expected-value` is above the ask (by `:standard-errors` of its own error), `"selling"` if it is below the bid, `""` if neither |
| `expected-profit` | with `:expected-return`: how far: `expected-value` less the ask, or the bid less `expected-value` (0 for neither) |
| `start-volatility`, `long-run-volatility` | with `:volatility`: the volatility the paths started at, and the one they went back toward, the same in every row. With `:match-volatility`, both are scaled too (but not a `:start-volatility` that was given) |
| `early-exercise` | with `:early-exercise`: what the right to exercise early is worth. The implied volatilities are then of the prices without it, and `model-price` and `expected-value` have it in them |

#### `(show-option-check checked [:count n])`
Shows the middle `iv-residual` of each expiration, the `count` (10) options
furthest from the paths' values, the `count` furthest from the middle
`iv-residual` of their expiration, and every option that is rich or cheap;
and, with `:expected-return`, the `count` with the most `expected-profit`.
With `:match-volatility` it first says how much the volatility was scaled,
and with `:volatility`, where the paths' volatility started and what it
went back toward.

#### `(option-check-expirations checked)`
A table with a row for each expiration: its days, how many options were
checked, their middle `iv-residual`, and how many are rich and cheap.

**What "risk-neutral" means.** The paths grow at the interest rate, not at
the return the underlying is expected to earn. That is valuing as if
investors didn't charge for risk: every asset is supposed to earn the
interest rate on average, and an option is worth its discounted average
payoff. Nobody believes the stock earns the interest rate. It is a
calculation, and it works because an option can be copied. An example in one
step: a stock at 100 goes to 120 or 90, the interest rate is 5%, and a call
struck at 100 pays 20 or 0. Hold ⅔ of a share and borrow 57.14, and you owe
60 in either case, so you hold exactly what the call pays: 20 if the stock
rises, 0 if it falls. That costs 66.67 − 57.14 = 9.52, so the call must cost
9.52, whatever the chance of a rise. The probability that makes the stock
earn 5%, 100 × 1.05 = *q* × 120 + (1 − *q*) × 90, is *q* = 0.5, and
0.5 × 20 / 1.05 = 9.52 too. That *q* isn't a forecast: if the real chance of
a rise is 80%, the call still costs 9.52, though its real average payoff,
discounted, is 15.24. So the option's price depends on the stock's
volatility, not on how much it is expected to earn; and investors'
feelings about risk are in the stock's price already. Here only the drift
is changed: the paths keep the history's volatility, tails and skew, and
the market's own risk-neutral distribution also has a price for the risk of
a crash and of volatility in it, so an `iv-residual` is not all mistake in
the market's prices.

**What to make of it.** The paths know the history and nothing else, so:

- **The market's volatility is not the history's.** When the market expects
  more volatility than the history had, most of the options are rich; when
  less, most are cheap. And the difference is biggest for the options that
  expire soonest, since the history says the least about the next few days:
  it is the market's term structure of volatility, and the first table of
  `show-option-check` shows it. From the close of October 6, 2026, with SPY
  at 779.09 and the market calm:

  ```
  expiration-date  days-to-expiration  options  median-iv-residual  rich  cheap
  2026-10-07                        1       15               -8.9%     0     15
  2026-10-16                       10       15               -4.3%     0     15
  2026-11-20                       45       15               -2.6%     0     15
  2026-12-31                       86       15               -2.1%     0     15
  ```

  So the options "furthest from the paths' values" are the shortest ones,
  and say little. What is more telling is `iv-vs-expiration`: the options
  that are out of line with the rest of *their* expiration.
- **`:volatility #t` starts the paths at today's volatility.** On the
  afternoon of October 7, 2026, SPY's model put it at 9.6%, and the
  shortest options came into line. These are the middle `iv-residual`s of
  some of the expirations, without the model and with it:

  ```
  expiration-date  days-to-expiration  without  with
  2026-10-08                        1    -8.0%  -0.7%
  2026-10-09                        2    -7.0%  -0.4%
  2026-10-16                        9    -3.8%  +1.1%
  2026-10-30                       23    -3.1%  +2.1%
  2026-11-20                       44    -2.3%  +3.0%
  2026-12-31                       85    -2.0%  +2.8%
  ```

  The options one to three months out came out rich by 2 to 3 points
  instead. Part of that is what the market charges for volatility risk:
  options' implied volatility is usually above the volatility that
  follows. And part may be the model's: its paths are lopsided, and their
  volatility at the money is less than its forecast (see "The paths are
  lopsided", above).
- **The underlying's price and the options' must be from the same moment.**
  If the market is closed, the options' prices are the last close's, while
  the underlying's can be from after hours, and then calls look rich and
  puts cheap, or the other way around. So the check first sees that the
  forward from the underlying's price and the one from put-call parity
  agree for the first expiration, to `:forward-tolerance` (0.002 is 0.2%),
  and stops if they don't, saying what the underlying's price must have
  been. Give that as `:start-price` (and `:start-date`, if it was before
  today), or run it when the market is open. If the interest rate or the
  dividends are what's wrong, `:forward-tolerance` lets it go on, but the
  options are then out of line by that.
- **`:match-volatility` takes out the market's overall level.** It finds
  the number to multiply the paths' volatility by (it tries it, then
  multiplies it by the middle ratio of `iv-mid` to `model-iv`, up to 5 times
  or until that is within 0.2% of 1), so that the options left out of line
  are those out of line with the market's general level, not the history's.
  On the morning of October 7, 2026 it was 0.80 for SPY: the market was
  expecting 80% of the history's volatility, which had the crash of 2020 in
  it. One number can't remove the rest: the market's volatility rises with
  the time to expiration, and the history's doesn't, so the options that
  expire soonest come out cheap, and the ones that expire in months come
  out rich, by a point or two. The median `iv-residual` of each expiration,
  in `show-option-check`, shows it. (`:volatility` gives the paths a term
  structure of their own, and the two can be used together.)
- **`:expected-return` is not risk-neutral**, and is for a different
  question: not what an option should cost, but what it is expected to pay if
  the underlying earns that. The second paths are the first ones, with the
  same seeds and the same volatility, but growing at `:expected-return`, so
  the difference between the two values is only the growth. The result
  isn't adjusted for risk. When the expected return is above the interest
  rate, calls are expected to earn more than the interest rate and puts less:
  so calls tend to favor buying and puts selling, which is the underlying's
  risk premium (what investors are paid to bear its risk), and more for
  options that are more leveraged. A positive `expected-profit` is an
  expected value, and only worth having if you want the risk that comes with
  it.
- **Early exercise.** An option on a stock can be exercised before it
  expires, and the paths' values leave that out. It is worth little for an
  out-of-the-money option (and nothing for a call on a stock that pays no
  dividends), which is why only those are used by default. With
  `:early-exercise #t` it is worked out for each option, and in-the-money
  ones can be checked too. A put deep in the money may still be left out:
  its spread, in volatility, is wide.
- **An in-the-money option, or one the paths rarely pay on, says little**,
  which is why they're left out unless asked for.
- **Noise.** `standard-error` is the paths' own, and it makes a
  difference of about two standard errors the least that means anything.
  More `:paths` make it smaller (four times as many, half), but not the
  history's differences from the future.

### Valuing options three ways

`lib/option_methods.lsp` values the options listed on a stock three ways
-- Black-Scholes (`bsm-price`), a binomial tree (`american-price`), and
Monte Carlo paths copied from the stock's own history (`bootstrap-path`
and `option-payoffs`) -- next to the market's bids and asks, with the
chance each ends in the money by each (`bsm-probability-in-the-money`,
`binomial-probability-in-the-money`, and how many of the paths do). All
three use the history's volatility, count time in trading days, and grow
the price at the interest rate, so the differences between them are the
models' own: see "Paths with blocks of a day agree with Black-Scholes only
over long times", under `option-value`. The library's own comment says
more.

```lisp
(load "option_methods.lsp")
(define compared (option-methods creds "BRK/B"))       ; while the market is open
(show-option-methods compared)
(option-values-options compared)                        ; the table, to filter, sort, or chart
```

`examples/option_methods_example.lsp` does this for the symbol it's given
on the command line: `python3 ../lisp_interpreter.py
option_methods_example.lsp KO`.

#### `(option-methods creds symbol [options])`
Gets a stock's option chain (from tastytrade), its prices (from Schwab),
and its dividends (from Alpha Vantage), and values its liquid options three
ways. `:months` (3) is how many months ahead to look for expirations, and
`:strikes` (10) how many strikes nearest the price to keep in each; the
other options are `option-methods-for-chain`'s. If the market is closed,
it says so: the bids and asks are then the last close's, and the stock's
price may be from later.

#### `(option-methods-for-chain chain returns [options])`
The same, from a chain and returns you already have: `chain` as
`tastytrade-option-chain` makes it, and `returns` the stock's, as
`daily-returns` makes them (with its dividends, if it pays any). The
result is an `option-values` struct, with the slots `symbol`, `price` (the
stock's), `volatility` (the history's, for a year), `rate`, `paths`, and
`options`, a table with a row for each option compared. Its options:

| Option | Default | What it does |
|---|---|---|
| `:symbol` | `""` | the stock's, for `show-option-methods` to show |
| `:dividends` | none | the stock's actual dividends, as `alpha-vantage-dividends` makes them; the last year's are supposed to go on (`dividend-schedule`) |
| `:start-date` | today | the date of the chain's prices: the trading days to each expiration are counted from it (not counting it) |
| `:rate` | 0.04 | the interest rate, continuously compounded |
| `:max-vol-spread` | 0.02 | an option whose bid and ask are further apart than this, in volatility, isn't compared |
| `:paths` | 20000 | how many paths |
| `:seed` | 1000 | the paths' seeds are this one and the next ones |

The options compared are the liquid ones out of the money: traded today,
with open interest and a bid, a spread no wider than `:max-vol-spread`,
and calls struck at or above the stock's price and puts at or below it
(early exercise is worth little for those, and the formula and the paths
leave it out). The `options` table's columns:

| Column | What it holds |
|---|---|
| `expiration-date`, `type`, `strike`, `bid`, `ask` | the option's, from the chain |
| `days` | the trading days to expiration |
| `black-scholes`, `tree`, `monte-carlo` | each method's value. The tree allows for early exercise, as the listed options do |
| `mc-error` | the standard error of `monte-carlo` |
| `market-vol` | the volatility of the option's mid, by the formula |
| `bs-probability`, `tree-probability` | the formula's and the tree's chance that the option ends in the money |
| `paths-in-the-money`, `paths-probability` | how many of the paths it ends in the money on, and what share of them |

#### `(show-option-methods compared)`
Shows the stock's price and volatility, each option's value by each method
next to its bid and ask, the chance that each ends in the money by each,
the market's volatility (the middle of the options' `market-vol`), and
`option-methods-summary`.

#### `(option-methods-summary compared)`
A table with a row for each method, and how many of the options its value
is between the bid and the ask for, below the bid for (the market prices
the option higher), and above the ask for (the market prices it lower).

### Option spreads

(In `lib/option_spreads.lsp` and `lib/option_positions.lsp`; their functions
work without loading them.) Seventeen
kinds of position are ranked, one kind at a time: of a stock's options (or a future's: see "Options on
futures") that expire on one day, which spread,
single option, or position with shares of one kind is the best, if you
expect the stock to be at a certain price on that day? Every position that
can be made is ranked by the profit at the price you expect, as a share of the
most you could lose -- the **ratio** -- you can prepare the orders for the
best, and you can set the best of every kind side by side, with simply owning
the stock among them, to see what the options do for you.

**The kinds.** `(option-spread-kinds)` is a table of them. A position is some
options bought and some sold, and sometimes shares, all of one stock and
expiration. In the table, the strikes rise from the first leg to the last:

| Kind | Legs | Usually | It does well if the stock... |
|---|---|---|---|
| `bull-call` | buy a call, sell a higher one | costs you | rises |
| `bear-call` | sell a call, buy a higher one | pays you | stays below the strike sold |
| `bull-put` | buy a put, sell a higher one | pays you | stays above the strike sold |
| `bear-put` | sell a put, buy a higher one | costs you | falls |
| `call-butterfly` | buy a call, sell two at the middle strike, buy a call (the strikes equally far apart) | costs you | ends at the middle strike |
| `put-butterfly` | the same with puts | costs you | ends at the middle strike |
| `iron-condor` | buy a put, sell a higher put, sell a call above it, buy a higher call (the two wings the same width) | pays you | ends between the strikes sold |
| `iron-butterfly` | an iron condor whose put and call sold have one strike | pays you | ends at that strike |
| `long-straddle` | buy a call and a put at one strike | costs you | goes far, either way |
| `long-strangle` | buy a put, and a call at a higher strike | costs you | goes far, either way |
| `long-call` | buy a call | costs you | rises a lot |
| `long-put` | buy a put | costs you | falls a lot |
| `cash-secured-put` | sell a put, keeping the cash to buy the shares at its strike | pays you | stays above the strike (or you buy the shares there) |
| `long-stock` | buy 100 shares, and no options | costs you | rises |
| `covered-call` | buy shares, sell a call on them | costs you the shares, less the call | rises a little, or stays |
| `protective-put` | buy shares, buy a put on them | costs you the shares, and the put | rises (the put makes up a fall) |
| `collar` | buy shares, buy a put below the stock, sell a call above it | costs you the shares, and a little more or less | stays between the strikes |

The spreads that pay you (that have a *credit*: more is got for the options
sold than paid for those bought) make the most they can when they are opened,
and can lose the rest of their width; the ones that cost you (a *debit*) can
lose what they cost. A call sold alone, a short straddle or strangle, which
can lose without limit, spreads of several expirations (calendars, diagonals),
and those with uneven numbers of options (ratio spreads) are not here.

**Shares.** The kinds with shares have one for each share of each option: an
option contract is for 100 shares, so a covered call is 100 shares and one
call, and the numbers, here as everywhere, are for a share. They are bought at
the stock's price in the chain (`:stock-price` says another, such as the ask),
are worth the stock's price on the day, and are in the cost: a covered call
costs the shares' price less the call's. A stock can fall to 0, so shares can
lose all they cost, less what their options make up for. These kinds are for
stocks and ETFs, and for futures (see "Options on futures"), not for an index
such as SPX, which has nothing to buy. A
cash-secured put is a put sold with the cash to buy the shares at its strike
held back, so that it cannot lose without limit (the stock can only fall to 0);
that cash is your broker's to hold, and the ratio, like the others, is over the
most that can be lost, not over the money put up.

**The numbers.** With the stock at `S` on the day, an option is worth its
intrinsic value: a call `S` less its strike, or 0; a put its strike less `S`,
or 0. The position is **worth** the sum of its options' values, the ones bought
counted plus and the ones sold minus (a sold option is owed), and `S` for each
share. Its **cost** is what is paid for the ones bought (at their asks) and for
the shares, less what is got for the ones sold (at their bids), or at their
middles with `:prices 'mid`; a credit is a cost below 0. The **profit** is the
worth less the cost. As `S` changes, the profit is a line that bends only at the
strikes, so its extremes are at `S = 0` or at a strike (or it keeps rising
without limit: a straddle, a strangle, a long call, or shares with no call sold
against them, whose **max-profit** is missing). That is how the **max-loss** and
**max-profit** are found, exactly, and the **breakevens**, the prices where the
profit crosses 0, a line at a time. The ratio is the profit at the price you
expect over the max-loss.

For example, with the stock at 108 on the day, calls with bids and asks of 6.0
and 6.2 at 100, 3.0 and 3.2 at 105, 1.2 and 1.4 at 110, and 0.3 and 0.5 at
115, and puts with 1.4 and 1.6, 3.7 and 3.9, 6.8 and 7.0, and 11.0 and 11.2:
the iron condor that buys the 100 put at 1.6, sells the 105 put at 3.7, sells
the 110 call at 1.2, and buys the 115 call at 0.5 gets a credit of
3.7 + 1.2 - 1.6 - 0.5 = 2.8. At 108 everything expires worthless, so it
keeps the 2.8. It can lose the width of a wing less the credit, 5 - 2.8 =
2.2, if the stock ends at 100 or below or at 115 or above, and it breaks even
at 105 - 2.8 = 102.2 and at 110 + 2.8 = 112.8. The ratio is 2.8 / 2.2.

```lisp
(define day (date 2026 11 20))
(define chain (make-table "symbol" (vector "XYZ   261120C00100000" "XYZ   261120C00105000" "XYZ   261120C00110000" "XYZ   261120C00115000"
                                            "XYZ   261120P00100000" "XYZ   261120P00105000" "XYZ   261120P00110000" "XYZ   261120P00115000")
                          "type" (vector "Call" "Call" "Call" "Call" "Put" "Put" "Put" "Put")
                          "strike" (vector 100.0 105.0 110.0 115.0 100.0 105.0 110.0 115.0)
                          "expiration-date" (vector day day day day day day day day)
                          "underlying" (vector "XYZ" "XYZ" "XYZ" "XYZ" "XYZ" "XYZ" "XYZ" "XYZ")
                          "underlying-price" (vector 104.0 104.0 104.0 104.0 104.0 104.0 104.0 104.0)
                          "bid" (vector 6.0 3.0 1.2 0.3 1.4 3.7 6.8 11.0)
                          "ask" (vector 6.2 3.2 1.4 0.5 1.6 3.9 7.0 11.2)
                          "mid" (vector 6.1 3.1 1.3 0.4 1.5 3.8 6.9 11.1)
                          "volume" (vector 5 5 5 5 5 5 5 5) "open-interest" (vector 10 10 10 10 10 10 10 10)))
(define condors (option-spreads-for-chain chain 'iron-condor day 108))
(table-column (spread-search-spreads condors) "cost")          ; => #(-2.8000002)
(table-column (spread-search-spreads condors) "max-loss")      ; => #(2.1999998)
(table-column (spread-search-spreads condors) "ratio")         ; => #(1.2727275)
(table-column (spread-search-spreads condors) "breakeven-1")   ; => #(102.2)
(table-column (spread-search-spreads condors) "breakeven-2")   ; => #(112.8)
(define strangles (option-spreads-for-chain chain 'long-strangle day 108))
(table-column (spread-search-spreads strangles) "max-profit")  ; => #(nan nan nan nan nan nan)
(define covered (option-spreads-for-chain chain 'covered-call day 108))
(table-column (spread-search-spreads covered) "strike-1")      ; => #(110.0 115.0 105.0 100.0)
(table-column (spread-search-spreads covered) "cost")          ; => #(102.8 103.7 101.0 98.0)
(define owning (option-spreads-for-chain chain 'long-stock day 108))
(table-column (spread-search-spreads owning) "cost")           ; => #(104.0)
(table-column (spread-search-spreads owning) "ratio")          ; => #(0.03846154)
(define curve (option-profit-curve condors))                   ; the condor's profit at each price, to chart
(vector-ref (table-column curve "profit") 0)                   ; => -2.1999998
(vector-max (table-column curve "profit"))                     ; => 2.8000002
(vector-length (table-column curve "price"))                   ; => 206
```

With shares the same chain gives a covered call that buys a share at 104 and
sells the 110 call at 1.2: it costs 104 - 1.2 = 102.8, and at 108 the share is
worth 108 and the call nothing, a profit of 5.2, a ratio of 5.2 / 102.8, or
5.1%. The most it can make is 110 - 102.8 = 7.2, with the stock at 110 or more
(the call takes the rest); the most it can lose is all 102.8, if the stock
falls to 0; it breaks even at 102.8. Owning the stock alone (`long-stock`)
costs 104, makes 4 at 108, and can lose all 104: a ratio of 4 / 104, or
3.8%. Every search says how that compares.

#### The simplest spread, by hand

A *bull call spread* (the kind `bull-call`) is two of a stock's calls that expire on one day: **buy the one with the
lower strike, and sell the one with the higher.**

A call lets you buy the stock at its strike on the
expiration day, so at expiration it is worth the stock's price less the
strike, or nothing, if that's less. Buying the call at the lower strike
`K1` and selling the one at the higher `K2` costs less than the first alone,
and gives up what the stock gains beyond `K2`. With the stock at `S` on the
expiration day, the pair is worth

```
(S - K1, or 0)  -  (S - K2, or 0)
```

which is 0 for `S` at or below `K1`, rises dollar for dollar with the stock
from there, and stops at `K2 - K1` for `S` at or above `K2`. What you pay is
the spread's **cost**, or net debit: the price of the call you buy, less the
price you get for the call you sell. The **most you can lose** is the cost,
if the stock ends at `K1` or below and both calls expire worthless. At the
price you expect, the **profit** is what the spread is worth there, less the
cost, and the **ratio** is

```
profit  /  the most you can lose
```

For example, with the stock at 108 on the day, and calls whose bids and asks
are 6.0 and 6.2 at 100, 3.0 and 3.2 at 105, and 1.2 and 1.4 at 110: buying the
100 and selling the 110 costs 6.2 - 1.2 = 5.0; it is worth 8 at 108, a profit
of 3.0, a ratio of 0.6 -- 60% of the most you can lose; buying the 100 and
selling the 105 costs 3.2, is worth 5, a profit of 1.8, a ratio of 0.5625; and
the 105 and 110 cost 2.0, are worth 3, a profit of 1.0, a ratio of 0.5. The
first is the best.

```lisp
(define day (date 2026 11 20))
(define chain (make-table "symbol" (vector "XYZ   261120C00100000" "XYZ   261120C00105000" "XYZ   261120C00110000")
                          "type" (vector "Call" "Call" "Call")
                          "strike" (vector 100.0 105.0 110.0)
                          "expiration-date" (vector day day day)
                          "underlying" (vector "XYZ" "XYZ" "XYZ") "underlying-price" (vector 104.0 104.0 104.0)
                          "bid" (vector 6.0 3.0 1.2) "ask" (vector 6.2 3.2 1.4) "mid" (vector 6.1 3.1 1.3)
                          "volume" (vector 5 5 5) "open-interest" (vector 10 10 10)))
(define search (option-spreads-for-chain chain 'bull-call day 108))
(table-column (spread-search-spreads search) "strike-1")   ; => #(100.0 100.0 105.0)
(table-column (spread-search-spreads search) "strike-2")   ; => #(110.0 105.0 110.0)
(table-column (spread-search-spreads search) "ratio")      ; => #(0.6 0.5625001 0.5)
(table-column (spread-search-spreads search) "cost")       ; => #(5.0 3.1999998 2.0)
```

**The ratio favors cheap spreads.** A spread that costs a few cents has a
huge ratio if the stock gets to the higher strike, but there is almost no
chance it does: the price you expect is one price, and the stock can end
anywhere. The ratio ignores how likely things are, commissions, and that the
call you sold can be exercised before expiration (usually just before an
ex-dividend date, if it is in the money). `:min-risk` leaves out the very
cheap; looking at the next few spreads, not only the first, shows how the
ratio falls off.

#### `(option-spread-kinds)`
A table of the kinds: `kind` (the name to give the functions below), `label`,
`legs` (in words, lowest strike first, with the shares first), `schwab` (how
it is ordered: the name Schwab gives the kind of order; or `a plain order`, for
a single option or the long stock; or `an order for each part`, for shares with
options), and `about`.

#### `(option-spreads creds symbol kind expiration expected-price [:prices p :min-open-interest n :min-volume n :min-risk r :max-width w :stock-price s])`
Gets the stock's options that expire on `expiration` (a date, or
`"YYYY-MM-DD"`) from Schwab (`schwab-option-chain`) -- the calls, or the puts,
or both, as the kind needs (the calls, for the long stock, which needs none:
the chain says the stock's price) -- live bids and asks while the market is
open; it says so, and the quotes are the last close's, if it is closed -- and
ranks every position of the `kind`: see `option-spreads-for-chain`. Returns a
`spread-search`.

#### `(option-spreads-for-chain chain kind expiration expected-price [:prices p :min-open-interest n :min-volume n :min-risk r :max-width w :stock-price s :underlying u :contract-size n :unit w])`
The same for a chain you already have: a table as `schwab-option-chain` or
`tastytrade-option-chain` makes. Returns a `spread-search`, whose accessors
are `spread-search-kind`, `-stock`, `-stock-price`, `-expiration`,
`-expected-price`, `-prices`, `-contract-size`, `-unit`, and `-spreads`: the
table of positions, a row for each, the best first. For a position of *n* options (its legs, lowest strike
first; none, for the long stock) the columns are:

| Column | What it holds (prices are for a share) |
|---|---|
| `symbol-1` ... `symbol-n` | the options (the kind's legs say which are bought and which sold) |
| `strike-1` ... `strike-n` | their strikes |
| `price-1` ... `price-n` | the ask of each one bought, the bid of each one sold |
| `cost` | the net, with the shares if there are any: negative if the position pays you (a credit) |
| `max-loss` | the most that can be lost |
| `max-profit` | the most that can be made; missing if there is no limit |
| `worth` | what the position is worth at `expected-price` on the day |
| `profit` | `worth` less `cost` |
| `ratio` | `profit` as a share of `max-loss`: 1.5 is 150% |
| `breakeven-1`, `breakeven-2` | the stock's prices at which the position breaks even: the lower, and the higher if there are two; missing if there is none |

The options:

- `:prices` is `'bid-ask` (the default: you buy at the ask and sell at the bid)
  or `'mid` (the middle of each's bid and ask, which is what you'd get if you
  could trade in the middle; the shares are bought at the stock's price either
  way). Be careful with `'mid`: thin
  options have wide, ragged quotes, and their middles can make a pair look
  far cheaper than it can be traded. (On SPY, after the close, two deep
  in-the-money calls with open interest of 4 and 8 had middles only 0.38
  apart for strikes a dollar apart, so a spread worth 1.00 at expiration
  "cost" 0.38 and came out the best of all; at their asks and bids it is
  nowhere near.)
  A higher `:min-open-interest` guards against these.
- `:stock-price` is the price a share is bought at, for the kinds with shares:
  the chain's own price for the stock (its last trade), unless it is given --
  the ask, say, which is a cent or so more. A chain without the stock's price
  (tastytrade's may lack it) needs it for those kinds; the others don't.
- All the options of a spread must have a bid and an ask above 0, and open
  interest of at least `:min-open-interest` (1), and volume of at least
  `:min-volume` (1: the option has traded at least once today -- 0 for every
  option before the market opens, when you give `:min-volume 0`). A count the
  chain doesn't have is taken to be 0.
- All the options of a spread are of one *root*: a stock's own options, or its
  weeklies, or its minis. (SPX's options and SPXW's have the same strikes and
  expirations, and are not the same contract.) A future's options have the
  future and the kind of option on it for a root, `./CLZ6 LOZ6` for the monthly
  options on December crude oil. They are also all of one *underlying*; see
  `:underlying`, next.
- `:underlying`, `:contract-size`, and `:unit` are for a future's options; see
  "Options on futures", below. `:underlying` names the future (`"CLZ6"`), if the
  options that expire on the day are on more than one. `:contract-size` is how
  many of the underlying's units a contract covers (1000, for crude oil), the
  default being a stock's, 100, and `:unit` what to call one (`"barrel"`; the
  default, `"share"`). The search records them, and every "for a share" here
  is for one unit.
- A position that can lose nothing -- a credit as big as a spread's width, or
  a collar whose put is worth more than the stock and the collar cost, from
  quotes that don't agree -- is left out, as is one that can lose a tenth of a
  cent or less (the rounding of the numbers) or less than `:min-risk` (0).
- `:max-width` (in dollars) leaves out the spreads that are wider: a
  vertical spread whose strikes are farther apart, a butterfly or a condor
  whose wings are, a strangle or a collar whose strikes are. (A single option
  has no width.) It also makes the search of a big chain quicker.
- A kind that needs puts, or calls, when the chain has none that expire on
  `expiration`, is an error that says on which days it has them.

**What the ratio leaves out.** The ratio favors the positions that can lose
little: they make a lot for each dollar at risk if the stock gets where they
pay, and there is almost no chance it does. The price you expect is one price,
and the stock can end anywhere -- and the best butterfly or condor for a price
you expect to the penny is the most fragile of all. The ratio also ignores
commissions, margin (a position with an option sold needs some of your money
held back, and your broker's approval), the dividends that shares pay, and
that an option you sold can be exercised before expiration (usually to collect
a dividend). `:min-risk` leaves out the spreads that can lose very
little, and looking at the next few spreads, not only the first, shows how the
ratio falls off.

#### `(show-option-spreads search [:count n])`
Shows the best position in words -- what to buy and sell, what it costs, or
pays you, for a share and for a contract of 100 (and the 100 shares), what it
makes at the expected price, where it breaks even, and the most it can make --
how owning the stock instead would do (not for the long stock itself), and a
table of it and the next `:count` (10) best, and how to go on to the order (for
a stock's options: for a future's it says there are none). For a future's
options it says it with the search's `:contract-size` and `:unit`: a barrel for
a share, 1,000 for the 100.
For the condor above, up to its table:

```
XYZ is at 104.00. Iron condors expiring 2026-11-20, if it is at 108.00 then; bought and sold at the ask and bid prices. 1 spread.

The best: buy 1 100.00 put at 1.60, sell 1 105.00 put at 3.70, sell 1 110.00 call at 1.20, buy 1 115.00 call at 0.50.
  It pays you 2.80 a share: 280.00 for one contract of each option. The most you can lose is 2.20 a share (220.00).
  With XYZ at 108.00 on 2026-11-20, it is worth 0.00 a share, a profit of 2.80 (280.00): 127% of the most you can lose.
  The most it can make is 2.80 a share (280.00). It breaks even with XYZ at 102.20 and at 112.80.
  For comparison, owning the stock instead (100 shares at 104.00): a profit of 4.00 a share (400.00) with XYZ at 108.00, 3.8% of the 104.00 a share they could lose.
```

#### `(option-spread-order search [:row r :contracts c :price p :strategy s])`
An order for one of the positions, as a hash table in Schwab's form. For a
spread of several options (every kind but the single options and those with
shares) it is made by `schwab-multi-leg-order`: the options bought
(`BUY_TO_OPEN`) and sold (`SELL_TO_OPEN`), `:contracts` (1) of each -- two
times that for the middle of a butterfly -- as one order that fills all
together or not at all, with a limit on the net debit (`NET_DEBIT`) of
`:price`, or on the net credit (`NET_CREDIT`), if the spread pays you. The
price is the spread's `cost`, unless it is given. For a single option (a long
call or put, a cash-secured put) it is a plain limit order, made by
`schwab-order`, to buy or sell it to open `:contracts` of it at `:price`, the
price in the row unless it is given; and for the long stock a plain limit
order to buy 100 shares for each contract. `:row` picks the position: 0, the
best, is the default; 1 the next; and so on. `:strategy` is the name Schwab
gives the kind of spread order, which by default is the kind's own (the
`schwab` column of `(option-spread-kinds)`); a single order has none.
**It sends nothing.** With bids and asks, the order at the cost is likely to
fill at once; a better `:price` may fill at a better price, or not at all. The
orders are for a stock's options, Schwab's, whose symbols are OCC's and whose
contract is 100 shares: a search of a future's options, or of any other
`:contract-size`, is an error that says so.

#### `(option-position-orders search [:row r :contracts c])`
The orders for one of the positions, as a list, to preview and place one after
another. A spread, a single option, or the long stock is the one order
`option-spread-order` makes. A position with shares and options -- a covered
call, a protective put, a collar -- is **an order for each part**: the shares
first (a limit order for 100 to a contract, at the stock's price), then each
option (a limit order to buy it or to sell it, at its price in the row). They
are not one order, because Schwab's form for shares with options is not one
this has been able to check, and each of these is a plain order of a form
`schwab-order` makes. So place them in order, and let the shares fill first: a
call sold against shares you don't hold yet is a call sold naked, which your
broker may refuse. Because they are separate, the shares may be bought and an
option not fill. It sends nothing. (A future's options are refused, as above.)

#### `(show-spread-order order)`
Says in words what any of these orders would do: a day order to open so many
spreads (or butterflies, iron condors, straddles, strangles), with a limit on
the net debit or credit of so much a share (so much for each, and in all, at
most to pay or at least to get), and the options it buys and sells; or, for a
plain limit order, the limit a share and the most to pay or the least to get in
all, and what it buys or sells. Given a list of orders, as
`option-position-orders` makes, it says each in turn, numbered, in the order to
send them. Read it before previewing or placing an order. It sends nothing.

```lisp
(define search (option-spreads creds "SPY" 'iron-condor (date 2026 11 20) 765))
(show-option-spreads search)
(define order (option-spread-order search :contracts 2))
(show-spread-order order)                                        ; the order, in words
(schwab-preview-order creds "Brokerage" order)                   ; what Schwab makes of it
; (schwab-place-order creds "Brokerage" order :confirm #t)       ; places it, for real
```

`examples/option_spreads_example.lsp` does the first two lines for a stock, a
kind, a day, and a price from the command line: `python3 ../lisp_interpreter.py
option_spreads_example.lsp SPY iron-condor 2026-11-20 765`.

The reading of Schwab's chain was checked against its real answer (see
`schwab-option-chain`), and Schwab's preview accepted the spread order for a
SPY call spread (see `schwab-spread-order`). Even so, look at
`schwab-preview-order`'s answer for yours -- the commission and fees (here,
65 cents for each option, and a few cents in fees), and any warnings --
before placing anything.

For a covered call, or any position with shares and options, the orders are a
list:

```lisp
(define search (option-spreads creds "SPY" 'covered-call (date 2026 11 20) 765))
(show-option-spreads search)
(define orders (option-position-orders search :contracts 2))     ; the shares, then the call
(show-spread-order orders)                                        ; the orders, in words
(dolist (order orders) (schwab-preview-order creds "Brokerage" order))   ; places nothing
; (schwab-place-order creds "Brokerage" (first orders) :confirm #t)     ; places the shares, for real
```

For two contracts of the best covered call of the chain above, the orders read:

```
These 2 orders have not been sent. If they were, you would send them in this order, each one filled before the next:

1. a day order with a limit of 104.00 a share (20,800.00 in all, at most):
  BUY           200 x XYZ

2. a day order with a limit of 1.20 a share (240.00 in all, at least):
  SELL_TO_OPEN  2 x XYZ   261120C00110000
```

#### Options on futures

The same functions rank a future's options. `tastytrade-option-chain` makes
the chain -- crude oil's, with `(tastytrade-option-chain creds "CL" 2 12)` --
with the columns they need: the options' bids, asks, volume, and open interest,
and the future's price. Three things are not as they are for a stock, and the
functions take a keyword for each.

- **Which future.** Each delivery month is a future with a price of its own, and
  an option is on one of them -- one that goes on trading for some days after the
  option has expired. Crude oil's options that expire in the middle of November
  are on the December future (as are its weeklies from the middle of October on).
  What an option is worth on its expiration day is set by *that future's* price
  that day. So the price you expect, `expected-price`, is that future's price on
  the expiration day: not the price of oil, nor the front month's future's (which
  can be dollars away, when the months are priced apart), nor what the future
  will be at delivery. The search takes the underlying's name and price from the
  options it is of. If the options that expire on one day are on more than one
  future, it is an error that says which, with their prices;
  `:underlying "CLZ6"` chooses one, and the search is of that future's options
  alone. (A chain of stock's options has just the one underlying, and never
  needs it.)
- **How much a contract is.** A contract of crude oil's options is for 1,000
  barrels, not 100 shares. `:contract-size` says how many of the underlying's
  units, and `:unit` what to call one, so that what is said of a contract is in
  its dollars (the price times `:contract-size`) and in its words: `a barrel`,
  `1,000 barrels`, and the `profit, for a barrel` on a chart's axis. Some of the
  usual ones (check the exchange's specifications for the contract you trade):

  | Future | `:contract-size` | `:unit` |
  |---|---|---|
  | crude oil, `CL` | 1000 | `"barrel"` |
  | natural gas, `NG` | 10000 | `"MMBtu"` |
  | gold, `GC` | 100 | `"ounce"` |
  | silver, `SI` | 5000 | `"ounce"` |
  | corn, `ZC` | 50 (prices are in cents: a cent is $50 of 5,000 bushels) | `"bushel"` |

  For corn the words that count the units of the kinds with shares say 50
  bushels where the contract is 5,000, and its prices are in cents: the
  dollars are right. The displays show prices to the cent, so natural gas's,
  quoted to a tenth of a cent, are rounded there; the tables hold them exactly.
- **The future is not paid for.** In the kinds with shares the shares are the
  future, bought: its profit is the same as that of shares bought at its price,
  but you put up only margin, a part of the price, for it. The cost and the most
  to lose count all of its price, as they do for shares, so the ratio of these
  kinds (`long-stock`, `covered-call`, `protective-put`, `collar`) is for each
  dollar of that, not of the margin. The kinds of options alone have nothing of
  the sort to count.

The orders are Schwab's, for a stock's options; for a future's they are not made
(an error says so), and the displays leave out how to order. Analysis only:
`tastytrade-option-chain` and the functions here only read.

```lisp
(define day (date 2026 11 20))
(define crude
  (make-table "symbol" (vector "./CLZ6 LOZ6  261120C94" "./CLZ6 LOZ6  261120C96" "./CLZ6 LOZ6  261120C98"
                               "./CLZ6 LOZ6  261120P94" "./CLZ6 LOZ6  261120P96" "./CLZ6 LOZ6  261120P98"
                               "./CLX6 LOX6  261120C96" "./CLX6 LOX6  261120P96")
              "type" (vector "Call" "Call" "Call" "Put" "Put" "Put" "Call" "Put")
              "strike" (vector 94.0 96.0 98.0 94.0 96.0 98.0 96.0 96.0)
              "expiration-date" (vector day day day day day day day day)
              "underlying" (vector "CLZ6" "CLZ6" "CLZ6" "CLZ6" "CLZ6" "CLZ6" "CLX6" "CLX6")
              "underlying-price" (vector 96.0 96.0 96.0 96.0 96.0 96.0 97.5 97.5)
              "bid" (vector 2.9 1.9 1.0 0.8 1.7 3.0 3.2 1.4)
              "ask" (vector 3.1 2.1 1.2 1.0 1.9 3.2 3.4 1.6)
              "mid" (vector 3.0 2.0 1.1 0.9 1.8 3.1 3.3 1.5)
              "volume" (vector 5 5 5 5 5 5 5 5) "open-interest" (vector 10 10 10 10 10 10 10 10)))
; (option-spreads-for-chain crude 'bull-call day 99.0)   is an error: the options expiring on 2026-11-20 are on more
; than one underlying: CLX6 at 97.5, CLZ6 at 96.0. Say which one, with :underlying
(define spreads (option-spreads-for-chain crude 'bull-call day 99.0
                                          :underlying "CLZ6" :contract-size 1000 :unit "barrel"))
(spread-search-stock spreads)                                   ; => "CLZ6"
(table-column (spread-search-spreads spreads) "strike-1")       ; => #(94.0 96.0 94.0)
(table-column (spread-search-spreads spreads) "strike-2")       ; => #(98.0 98.0 96.0)
(table-column (spread-search-spreads spreads) "cost")           ; => #(2.1 1.0999999 1.1999999)
(table-column (spread-search-spreads spreads) "ratio")          ; => #(0.90476197 0.818182 0.66666675)
(define covered (option-spreads-for-chain crude 'covered-call day 99.0
                                          :underlying "CLX6" :contract-size 1000 :unit "barrel"))
(spread-search-stock-price covered)                             ; => 97.5
(table-column (spread-search-spreads covered) "cost")           ; => #(94.3)
(spread-search-contract-size covered)                           ; => 1000
(spread-search-unit covered)                                    ; => "barrel"
```

The bull call spread of the 94 and 98 calls costs 3.1 - 1.0 = 2.1 a barrel, which
is 2,100 for a contract of 1,000 barrels. The covered call, on the November
future's options, buys the future at 97.5 and sells the 96 call at 3.2. For the
whole of the picture, `(show-option-positions (option-positions-for-chain chain
day 99.0 :underlying "CLZ6" :contract-size 1000 :unit "barrel"))` ranks the best
position of each kind, and `plot-option-profit` and `plot-option-positions` draw
them, with the profit "for a barrel" up the side.

#### The profit charts

A position's profit on the expiration day -- up the side -- against the price
the stock might have then -- along the bottom -- is the standard picture of
what an option position is: a *payoff diagram*. These functions draw it, for any
position of a search, and `option-profit-curve` gives its numbers.

```text
profit
 +2.8 |                    _____
      |                   /     \
    0 |------------------/-------\------------------
      |                 /         \
 -2.2 |________________/           \________________
      +----------------+-----+-----+----------------  price of the stock
                      100   105   110 115
```

(A sketch of the condor above, not to scale.) Above 0 the position has made money
-- the chart is green there -- and below 0 it has lost money, red. The line bends
only at the strikes, and is straight between them, so it is drawn through every
strike and every breakeven (where it crosses 0) as well as through a grid of
prices: the corners are sharp, and the green and red meet exactly at 0. With one
position, the chart marks where it breaks even (circles) and the stock at the
price you expect (a diamond, with the profit or loss there), draws dashed lines at
the most it can make and the most it can lose when they are within the chart
(a long call has no limit to what it can make, and the long stock loses all it cost
only with the stock at 0, far off the chart), and at the stock's price now and the
price expected. The profits are for a share, as everywhere here: a contract is 100 times
them (`:contract-size` times, for a future's options, and the axis says "for a barrel"). `save-chart` saves the chart, as for any other (`(save-chart "condor.png")`).

#### `(option-profit-curve search [:row r :low l :high h :points n])`
The profit of one of a search's positions -- the best, unless `:row` says -- on
the expiration day, for each price the stock might have then, as a table of
`price` and `profit` (for a share): `:points` (200) prices evenly from `:low` to
`:high`, and the position's strikes and breakevens among them, in order. Unless
they are given, `:low` and `:high` are 15% below the lowest price that matters --
a strike, a breakeven, the stock's price now, the price expected -- and 15% above
the highest. The profit at a price is the position's worth there, with its
shares, less its cost: what `show-option-spreads` works out at the price you expect,
at every price. This is the data of the charts, for your own.

#### `(plot-option-profit search [:rows rows :low l :high h :points n])`
Draws the chart of one position -- the best, unless `:rows` (a list of row
numbers: `(list 0)`, the best, is the default; 1 is the next) says -- as above. Given
several rows, the positions are lines on one chart, with each one's legs in the
legend, to compare them: the best three bull call spreads, say, whose lines cross
at the prices where one starts to beat another. The options are those of
`option-profit-curve`. Returns nothing; the chart goes where any other does: a
Jupyter cell, or a summary at the console, which is why a script
follows it with `save-chart`.

```lisp
(plot-option-profit search)                         ; the best position of the kind, in detail
(save-chart "iron_condor.png")
(plot-option-profit search :rows (list 0 1 2))      ; the best three, on one chart
```

#### `(option-profit-panel search [:row r :low l :high h :points n])`
The chart of one position as a panel for `plot-panels`, with its kind and legs as its
title and no legend, to put the charts of several kinds one above another on the
same prices. Give them the same `:low` and `:high`, and the figure the same
`:x-min` and `:x-max`, so that they line up:

```lisp
(plot-panels (map (lambda (kind) (option-profit-panel (position-comparison-search comparison kind) :low 85 :high 140))
                  '(call-butterfly put-butterfly iron-condor iron-butterfly))
             :title "Butterflies and condors" :x-min 85 :x-max 140 :height 12)
(save-chart "butterflies.png")
```

`examples/option_payoffs_example.lsp` draws every kind this way, from a made-up chain
(so it needs no Schwab account): one position in detail, the best few options-only
positions on one chart, the stock with a covered call, a protective put, and a collar, and
a gallery of the seventeen kinds in three figures. The other examples chart what they
find: `option_spreads_example.lsp` and
`option_positions_example.lsp` save a chart or two of the best positions of the stock you
give them. The pictures they save are not kept in the repository.

#### The kinds side by side

`lib/option_positions.lsp` takes the best position of every kind, and ranks
those by the same ratio -- the long stock among them, as the simplest thing
to compare the rest with.

#### `(option-positions creds symbol expiration expected-price [:kinds k :prices p :min-open-interest n :min-volume n :min-risk r :max-width w :stock-price s])`
Gets the stock's options that expire on `expiration` from Schwab -- the calls
and the puts, or only those the `:kinds` need -- and ranks the best position of
each kind: see `option-positions-for-chain`. Returns a `position-comparison`.

#### `(option-positions-for-chain chain expiration expected-price [:kinds k :prices p ... :underlying u :contract-size n :unit w])`
The same for a chain you already have. `:kinds` is a list of the names of the
kinds you want (the default is all seventeen); the other options are those of
`option-spreads-for-chain`, which does the searching, `:underlying`,
`:contract-size`, and `:unit` among them. A kind that needs puts, or calls,
that the chain has none of on that day (on the underlying), and a kind of which
no position can be made, are left out. Returns a `position-comparison`, whose
accessors are `position-comparison-stock`, `-stock-price`, `-expiration`,
`-expected-price`, `-prices`, `-contract-size`, `-unit`, `-positions`, and
`-searches`. Its table of
positions has a row for each kind, the best ratio first, with the columns `kind`;
`position`, what it buys and sells in words; and `cost`, `max-loss`, `max-profit`,
`worth`, `profit`, `ratio`, `breakeven-1`, and `breakeven-2`, as in the
tables of positions above.

#### `(position-comparison-search comparison kind)`
All the positions of one kind in the comparison, as the `spread-search` that
found them -- the best first -- to show with `show-option-spreads`, or to make
orders from.

#### `(plot-option-positions comparison [:kinds k :count n :low l :high h :points n])`
Charts the profits, on the expiration day, of the best position of each of several
kinds of a comparison, as lines on one chart, with the stock's price along the bottom
and the profit for a share up the side -- the same picture as `plot-option-profit`'s,
of different kinds, to compare their shapes. `:kinds` is a list of the names of the
kinds to draw. Unless it is given, they are the `:count` (4) best, by the ratio of
the comparison, of the kinds that have no shares: the options alone, whose profits
are of a size that can be set side by side. The long stock and the kinds with shares
are on a scale of their own, since they gain and lose what the stock does, so they go in a chart of their own:
`:kinds '(long-stock covered-call protective-put collar)` is the stock, and what each of
the three does to it -- the covered call stops rising at its strike, the protective put
stops falling at its strike, the collar both -- with the stock's line dashed. The legend
says what each position makes or loses at the price expected. `:low`, `:high`, and
`:points` are those of `option-profit-curve`.

#### `(show-option-positions comparison [:count n])`
Shows the table of the first `:count` (20) kinds, and where owning the stock
comes among them. For the chain above, with the stock expected at 108:

```
XYZ is at 104.00. The best position of each kind expiring 2026-11-20, if it is at 108.00 then; options bought and sold at the ask and bid prices, shares at 104.00. 17 positions.

Ranked by the ratio of profit to the most that can be lost (prices are for a share):
kind              position                                                                      cost  max-loss  max-profit  profit   ratio  breakeven-1  breakeven-2
----------------  --------------------------------------------------------------------------  ------  --------  ----------  ------  ------  -----------  -----------
call-butterfly    buy 1 105.00 call, sell 2 110.00 calls, buy 1 115.00 call                     1.30      1.30        3.70    1.70  130.8%       106.30       113.70
iron-condor       buy 1 100.00 put, sell 1 105.00 put, sell 1 110.00 call, buy 1 115.00 call   -2.80      2.20        2.80    2.80  127.3%       102.20       112.80
iron-butterfly    buy 1 105.00 put, sell 1 110.00 put, sell 1 110.00 call, buy 1 115.00 call   -3.60      1.40        3.60    1.60  114.3%       106.40       113.60
put-butterfly     buy 1 105.00 put, sell 2 110.00 puts, buy 1 115.00 put                        1.50      1.50        3.50    1.50  100.0%       106.50       113.50
collar            buy 100 shares, buy 1 100.00 put, sell 1 105.00 call                        102.60      2.60        2.40    2.40   92.3%       102.60
bull-put          buy 1 100.00 put, sell 1 105.00 put                                          -2.10      2.90        2.10    2.10   72.4%       102.90
bull-call         buy 1 100.00 call, sell 1 110.00 call                                         5.00      5.00        5.00    3.00   60.0%       105.00
protective-put    buy 100 shares, buy 1 100.00 put                                            105.60      5.60                2.40   42.9%       105.60
long-call         buy 1 100.00 call                                                             6.20      6.20                1.80   29.0%       106.20
bear-call         sell 1 110.00 call, buy 1 115.00 call                                        -0.70      4.30        0.70    0.70   16.3%       110.70
bear-put          sell 1 110.00 put, buy 1 115.00 put                                           4.40      4.40        0.60    0.60   13.6%       110.60
covered-call      buy 100 shares, sell 1 110.00 call                                          102.80    102.80        7.20    5.20    5.1%       102.80
cash-secured-put  sell 1 110.00 put                                                            -6.80    103.20        6.80    4.80    4.7%       103.20
long-stock        buy 100 shares                                                              104.00    104.00                4.00    3.8%       104.00
long-straddle     buy 1 100.00 call, buy 1 100.00 put                                           7.80      7.80                0.20    2.6%        92.20       107.80
long-put          buy 1 115.00 put                                                             11.20     11.20      103.80   -4.20  -37.5%       103.80
long-strangle     buy 1 100.00 put, buy 1 105.00 call                                           4.80      4.80               -1.80  -37.5%        95.20       109.80

Owning the stock (long-stock) is number 14 of 17, with a ratio of 3.8%: 13 of the positions make more for each dollar they could lose, with XYZ at 108.00 on 2026-11-20.

For the best few of one kind, and an order for it:
  (define search (position-comparison-search comparison 'covered-call))
  (show-option-spreads search)
```

Reading it: each row is the best position of its kind for the price you
expect, so the butterflies and condors, which make the most from a stock that
ends where you expect it, come first -- and are the ones that make nothing, or
lose, if it doesn't (which is why the ratio needs the caution above). The
positions with shares are of two sorts. The collar and the protective put
limit the loss to a few dollars a share, and give up a little of the gain for
it. The covered call keeps the call's price whatever the stock does, but
gives up the stock's rise past its strike, and still loses nearly all the
shares' price if the stock collapses. Owning the stock alone, down the list,
is what the rest are measured against: the positions above it make more for
each dollar they could lose, if the stock is where you say, and many of them
make less than it, or lose, if it is not.

**How much has been tried with Schwab.** Schwab's preview accepted an order
for a SPY call spread (a debit, of the strategy `VERTICAL`: see
`schwab-spread-order`) on 2026-10-14. The orders for the other kinds of spread
-- the credit spreads, which are `NET_CREDIT` orders, the butterflies, condors,
straddles, and strangles -- have the forms in Schwab's documentation of its
Trader API, and the program's tests check their legs, quantities, and prices,
but none has been previewed with Schwab. The iron butterfly is sent as an
`IRON_CONDOR`, which is a guess; if Schwab doesn't take it, `:strategy` says
what to call it instead. The plain orders -- the shares, and the single
options, alone or as the parts of a position with shares -- are the forms
`schwab-order` makes for a stock and for an option, and have not been
previewed either. **Always preview** (that places nothing), and read Schwab's
answer for the commission and any warning, before placing an order.

### Covered calls

(In `lib/covered_calls.lsp`; its functions work without loading it.) Which stocks have calls worth selling against shares of them?

Someone who owns a stock and sells a call on it is paid a premium now. If the stock is above the strike when the call expires, the shares go at the
strike. So the seller keeps the stock's whole loss, less the premium, and gives up its gain above the strike.

**It is not extra income for nothing, and it has mostly cost return.** From January 2014 to December 2026, with dividends, the S&P 500 (SPY) returned 12.7% a
year, and a fund that owns it and sells calls on it each month at about its price (XYLD) 6.5%, and both fell about 34% at worst; for the Nasdaq 100, QQQ
returned 17.5% a year and QYLD, which does the same with it, 8.0%. Those sell calls on every share, at the money, whatever they fetch. The screen tries to do better by being choosy.

**A fat premium is mostly the sign of a stock that moves a lot**, so ranking by premium finds the riskiest stocks, not the best-paid calls. What can make
a call worth selling is that it is priced for more movement than the stock makes: its *implied volatility* is above the stock's *actual volatility*. That
is what `covered-call-screen` ranks by. (When it was first run, 13 of the 15 calls with the highest premiums were priced for *less* than their stocks had been
moving.) The actual volatility is of the past three months, and the next month may differ: it is an indication, not a price.

<!-- not run by the tests: it needs a Schwab sign-in -->
```lisp
(define stocks (company-screen creds))
(define calls (covered-call-screen creds (company-screen-candidates stocks)))
(show-covered-calls calls)
(show-covered-calls (covered-call-screen creds stocks :tickers '("MSFT" "KO") :allow-dividends #t))        ; on stocks you own
```

#### `(covered-call-screen creds stocks [:tickers list :expiration d :delta 0.3 ...])`
`stocks` is a table from `company-screen`, or some of its rows: choose stocks you would be content to own, and to sell at the strike. `:tickers` looks at only
those of them. It looks at one call for each stock: above the stock's price, with its *delta* nearest `:delta` (0.30: about a 30% chance of ending above
the strike), expiring on `:expiration` (the next monthly one at least three weeks away). The table has a row for each stock, the calls that pass first, from
the highest volatility ratio to the lowest. Run it **while the market is open**: after the close bids and asks are far apart, and little passes. It takes about a
second a stock, and no more than 500 at once.

| Columns | What they are |
|---|---|
| `price`, `strike`, `expiration`, `bid`, `ask`, `delta` | The stock's price, and the call |
| `premium %`, `premium % a year` | The bid over the stock's price; and that times the number of such periods in a year, to compare calls by. It is not what you would make: it leaves out what the stock does |
| `if called %`, `breakeven` | The most you can make, if the shares go at the strike; and the price below which you lose |
| `implied volatility %`, `actual volatility %`, `volatility ratio` | What the call is priced for, what the stock has done, and the one over the other |
| `bid-ask %`, `open interest` | The ask less the bid, over the middle; how many of the calls are outstanding |
| `next earnings`, `next ex-dividend`, `value rank`, `quality rank`, `momentum rank` | From `company-screen` |
| `fails` | Why it doesn't pass, or empty |

What fails a call, and what changes it:

| `fails` says | Because | Changed by |
|---|---|---|
| `not priced above how much it moves` | The volatility ratio is under 1.1 | `:least-volatility-ratio` |
| `earnings before it expires` | A call that spans a report is dear because the price may jump then | `:allow-earnings #t` |
| `ex-dividend before it expires` | If the call is in the money then, its owner may take the shares the day before, for the dividend. (You lose the dividend, not money on the call: allow it if that is all right) | `:allow-dividends #t` |
| `bid and ask far apart` | More than 15% of the middle: much of the premium goes to the dealer | `:most-spread` |
| `little open interest` | Under 100 | `:least-open-interest` |
| `no options`, `no calls that expire then`, `no call near that delta with a bid` | There is nothing to sell | `:expiration`, `:delta` |

`(covered-calls-that-pass calls)` is the table of those that pass, and `show-covered-calls` shows them, with how many of the others fail for each reason.
Nothing here sends an order: `option-spreads` with `'covered-call`, above, goes on from one stock to its orders.

Before selling one: check the day of the next earnings report, which companies move; and think of taxes. If the shares have a large gain, having them
called away makes it taxable, and the premium is a short-term gain when the call expires or is bought back. That is why covered calls suit a retirement account better, or shares with little gain.

#### `(covered-call-expiration [:least-days 21 :from d])`, `(covered-call-actual-volatility prices [:earnings d :moves 60])`
The monthly expiration: the third Friday of a month, or the day before it when that is a holiday, at least `:least-days` after `:from` (today).
And a stock's volatility over its last `:moves` daily moves, as a year's, from a table of `date` and `close`. The moves on the day of its earnings
report and the day after are left out: the jump of a report is in the past prices, but not in the price of a call that expires before the next one.

```lisp
(covered-call-expiration :from (date 2026 12 17))      ; => 2027-01-15
(covered-call-expiration :from (date 2025 3 25))       ; => 2025-04-17
```

(April 18, 2025, the third Friday, was Good Friday.) To see how selling calls on one stock for years might have gone, see `covered-call-backtest` under "Backtests",
and its caution.

### A scenario: every position, every expiration

(In `lib/trade_scenario.lsp`; its functions work without loading it.) "Crude oil will be at 70 on December 1."
"Apple will be at 380 on December 18." What is the best way to trade on it with options, if it comes to pass, and
what does each way risk if it doesn't? `trade-scenario` gets the options of a stock or a future from tastytrade,
makes every position of nineteen kinds out of those that expire on or after the date -- the seventeen of "Option
spreads", and two calendar spreads -- values each on the date, and ranks them in one table.

```lisp
(define scenario (trade-scenario creds "AAPL" 380.0 (date 2026 12 18)))
(show-trade-scenario scenario)
```

**What is different from "Option spreads".** There, the price you expect is on an expiration day, and only that
day's options count. Here the date can be any day, and every expiration on or after it is searched:

- An option that **expires on the date** is worth what it pays then: a call the price less its strike, or nothing; a
  put the strike less the price, or nothing. These positions' numbers are exactly those of `option-spreads-for-chain`.
- An option that **expires later** still has time to run on the date, and is worth more than what it would pay: what
  the Black-Scholes formula says it is worth (Black's, for a future's option), with the time it has left, at the
  volatility its own price implies today (the middle of its bid and ask, through `implied-vol`). Keeping each option's
  volatility as it is today is an assumption: a big move usually changes volatilities too.
- **Calendar spreads** sell an option that expires on or after the date and buy the same strike's option that
  expires later: `call-calendar` and `put-calendar`. On the date the near one is worth little, and the far one still
  has its time, so the spread does best with the price near the strike.

**The numbers of each position**, for one unit (a share, or a barrel), on the date:

| Column | What it holds |
|---|---|
| `profit` | what it is worth at the scenario's price less what it costs today: if you are right |
| `max-loss` | the most it can lose, at any price: if you are wrong. Exact for a position that expires on the date; for one that expires later, the worst of its profits at 300 prices from 0 to three times the higher of today's price and the scenario's |
| `if-unchanged` | the profit if the price on the date is today's: if nothing happens. Options that expire later have lost some of their time by then |
| `roi` | the profit over the **money committed**: the cost of a position that costs you (a debit); the most it can lose, for one that pays you (a credit), which is about what a broker holds as margin (for a cash-secured put, the cash to buy the shares). Shares are paid for in full |
| `ratio` | the profit over the most it can lose, as "Option spreads" ranks |
| `breakeven-1`, `breakeven-2` | the prices on the date where it breaks even |

The positions are ranked by `roi`, unless `:rank-by` says `ratio` or `profit`.

**Futures.** A future's options are on several futures, one for each delivery month, with prices of their own
(crude oil's December options are on the January future). The scenario's price is the price of one of them -- the
future of the options that expire first on or after the date, unless `:underlying` names another -- and each of the
others is taken to keep its difference from it, as today. The amounts are for one unit; `trade-scenario` knows the
contract size and unit of the common futures (the list `trade-scenario-futures-units` in `lib/trade_scenario.lsp`: crude oil 1,000 barrels, gold 100
ounces, the E-mini S&P 50 points, ...), and the display says what a contract's dollars are.

**Strikes.** tastytrade sends each expiration's strikes nearest today's price (`:strikes`, 40 of them). For a
scenario far from today's price, the best positions may use strikes further out: the display says when the scenario's
price is beyond the strikes there are, and `:strikes 80` asks for more.

For Apple at 380 on December 18, 2026, from 344 on October 30 (abridged):

```
The scenario: AAPL at 380.00 on 2026-12-18 (it is at 344.46 now). 4146 positions, from options expiring on 2026-12-18 or later; ...
kind            expires                  position                                                    cost  max-loss  profit   roi  if-unchanged
call-butterfly  2026-12-18               buy 1 375.00 call, sell 2 380.00 calls, buy 1 385.00 call   0.67      0.67    4.33  646%         -0.67
bull-call       2026-12-18               buy 1 375.00 call, sell 1 380.00 call                       1.09      1.09    3.91  359%         -1.09
call-calendar   2026-12-18 & 2027-01-15  sell 1 380.00 call (2026-12-18), buy 1 380.00 call (2027-01-15)   2.29   2.29    8.09  353%         -1.56
long-call       2026-12-18               buy 1 360.00 call                                           7.30      7.30   12.70  174%         -7.30
long-stock                               buy 100 shares                                            344.46    344.46   35.54   10%          0.00
```

The butterfly makes the most for what it costs, but only if Apple ends near 380: it breaks even at 375.67 and at
384.33. The calendar makes less of its cost, but over a wider range of prices (356.87 to 412.90), because the
January call it keeps is worth something wherever Apple is. The long call makes something above 367.30, and more
the higher Apple goes. The ranking is for the one price; look at `max-loss`, `if-unchanged` and the breakevens to
choose among them. What is left out: commissions; that the options would be sold on the date at their bids, not at
the formula's middle; early exercise; and how likely the scenario is.

#### `(trade-scenario creds symbol price date [:kinds k :strikes n :months m :rate r :rank-by b :prices p :min-open-interest n :min-volume n :min-risk r :max-width w :underlying u :contract-size n :unit w])`
Gets `symbol`'s options -- a stock's (`"AAPL"`), or a future's, by its code in `(tastytrade-products)` (`"CL"`) --
from tastytrade, and ranks every position that could be traded on the scenario that it is at `price` on `date` (a
date, or `"YYYY-MM-DD"`): see `trade-scenario-for-chain`. `:strikes` (40) is how many strikes nearest today's price
to get of each expiration; `:months` how many months of expirations (of a stock's) or of delivery months (of a
future's), by default three more than the months to the date; `:rate` the interest rate, continuously compounded, by
default the Treasury curve's to the date. A future's `:contract-size` and `:unit` are from
`trade-scenario-futures-units` unless they are given; a stock's are 100 and `"share"`. The other options are
`trade-scenario-for-chain`'s. Returns a `trade-scenario`.

#### `(trade-scenario-for-chain chain price date [:kinds k :rate r :rank-by b :today d :prices p :min-open-interest n :min-volume n :min-risk r :max-width w :underlying u :contract-size n :unit w])`
The same, for a chain you have: a table as `tastytrade-option-chain` makes (or `schwab-option-chain`'s, with
`:today`, the day of its prices, since it has no days to expiration). `:kinds` is a list of the names of the kinds
to search -- those of `(option-spread-kinds)`, and `call-calendar` and `put-calendar` -- by default all of them.
`:rate` is 0.04 unless it is given. `:rank-by` is `roi` (the default), `ratio`, or `profit`. `:min-volume` is 0 here,
since a scenario is often looked at when the market is closed; the rest are those of `option-spreads-for-chain`.
Returns a `trade-scenario`, whose accessors are `trade-scenario-symbol` (the underlying the price is of),
`-today-price`, `-price`, `-date`, `-rate`, `-prices`, `-contract-size`, `-unit`, `-underlyings` (a table of each
underlying's price today and in the scenario), `-strikes` (the lowest and highest searched), and `-trades`: the table
of positions, the best first, with the columns `kind`; `expires` (the expiration, or a calendar's two);
`underlying`; `shares` (1 if it buys the underlying); for each of up to four options, `type-1`, `quantity-1`
(negative: sold), `expiration-1`, `symbol-1`, `strike-1` and `price-1` (the ask paid, or the bid got), and so on,
empty past its last; and `cost`, `max-loss`, `worth`, `profit`, `roi`, `ratio`, `if-unchanged`, `breakeven-1` and
`breakeven-2`, as above.

#### `(show-trade-scenario scenario [:count n])`
Says what the scenario is (and, for futures, what each future's price is taken to be), warns if the scenario's price
is beyond the strikes searched, and shows the best `:count` (15) positions and the best of each kind, with the
positions in words.

#### `(trade-scenario-best-of-each-kind scenario)`, `(trade-scenario-position-in-words scenario row)`
The table of the best position of each kind, as `show-trade-scenario` shows it; and one row's position in words
(`"sell 1 380.00 call (2026-12-18), buy 1 380.00 call (2027-01-15)"`).

`examples/trade_scenario_example.lsp` does it from the command line: `python3 ../lisp_interpreter.py
trade_scenario_example.lsp CL 70 2026-12-01`.

### Portfolios

(In `lisp_portfolio.py`.) Several investments together: their returns
lined up by date, paths of all of them, a portfolio's value, and the
weights that Markowitz's mean-variance analysis says are best.

Weights, start prices, and expected returns are lists of `(name .
number)` pairs: `(list (cons "SPY" 0.6) (cons "TLT" 0.4))`.

#### `(combine-returns named-returns)`
Several investments' returns, a list of `(name . returns)`, each a table
as `daily-returns` makes it, lined up by date: a table of `date` and a
column of returns for each investment, named for it, with a row for each
date they all have. `adjust-returns` gives each its expected return, and
`covariance-matrix` and `bootstrap-paths` take it.

```lisp
(define a (make-table "date" (vector (date 2024 1 2) (date 2024 1 3) (date 2024 1 4) (date 2024 1 5))
                      "log-return" #(0.01 -0.02 0.03 0.0)))
(define b (make-table "date" (vector (date 2024 1 3) (date 2024 1 4) (date 2024 1 5) (date 2024 1 8))
                      "log-return" #(0.005 0.01 -0.01 0.02)))
(define both (combine-returns (list (cons "A" a) (cons "B" b))))
(table-column both "date")      ; => #(2024-01-03 2024-01-04 2024-01-05)
```

#### `(bootstrap-paths returns start-prices days block-size [:seed n] [:dividends schedules] [:volatility model] [:start-volatility x])`
A path for each of several investments, made from **the same days** of
the history: when one had a bad day in the history, the others have that
day too, so their correlation is kept. A table of `day` (1 for the first)
and a column of prices for each investment. `returns` is a table as
`combine-returns` makes (and `adjust-returns` adjusts); `start-prices` a
list of `(name . price)`; `:dividends` a list of `(name . schedule)`, as
`dividend-schedule` makes, for those that pay them. `:volatility` is a
volatility model with a row for each investment (`volatility-model` of the
same table): each one's volatility starts at its own today's and changes
as its own model says, and the paths copy the same days' shocks.
`:start-volatility` is then one volatility for all of them, or a list of
`(name . volatility)`. Otherwise it is `bootstrap-path`, and
`bootstrap-days` shows the days it copied.

```lisp
(define paths (bootstrap-paths both (list (cons "A" 100) (cons "B" 50)) 4 2 :seed 3))
(vector-round (table-column paths "A") 2)     ; => #(98.02 101.01 101.01 99.0)
```

#### `(portfolio-value prices weights [:start-prices p] [:rebalance n] [:start-value v])`
A portfolio's value along a table of prices (a column for each investment
and a row for each day: a price history, or `bootstrap-paths`' paths), as a
vector with a value for each row. `weights` must add to 1. The portfolio is
bought with `:start-value` (1 unless given), at `:start-prices` if they're
given, and otherwise at the first row's prices. `:rebalance n` puts it back
to the weights every `n` rows (21 is about a month of trading days); without
it, it is bought and held. The prices should have any dividends in them
(total returns, with no `:dividends` schedule): the portfolio doesn't get
them otherwise.

```lisp
(define prices (make-table "A" #(100.0 110.0 121.0) "B" #(100.0 100.0 100.0)))
(vector-round (portfolio-value prices (list (cons "A" 0.5) (cons "B" 0.5))) 4)              ; => #(1.0 1.05 1.105)
(vector-round (portfolio-value prices (list (cons "A" 0.5) (cons "B" 0.5)) :rebalance 1) 4) ; => #(1.0 1.05 1.1025)
```
Bought and held, A grows to 60.5% of the portfolio; put back to half and
half each day, it doesn't.

#### `(covariance-matrix returns [:days-per-year n])`, `(correlation-matrix returns)`
The covariance and the correlation of each pair of investments' returns,
as a table: an `investment` column with their names, and a column for each
of them, so `display-table` shows the matrix. The covariance is for a year:
the daily returns' covariance times the days in a year (252, unless
`:days-per-year` says). A correlation is from -1 to 1.

```lisp
(vector-round (table-column (covariance-matrix both) "A") 4)    ; => #(0.1596 0.0231)
(vector-round (table-column (correlation-matrix both) "B") 4)   ; => #(0.35 1.0)
(display-table (correlation-matrix both))
```

#### `(principal-components table [:count k] [:standardize b] [:rotate "varimax"] [:weights w])`
The few combinations of a table's columns that explain most of how they vary
together: principal component analysis. The table has a column of numbers
for each thing (each stock's returns, say) and a row for each observation
(each month); its other columns, such as the month, are carried along. The
first component is the combination of the columns that varies the most, the
second the one that varies the most of what is left, and so on. The answer
is a list of four tables, read with `assoc`:

| Table | Columns |
|---|---|
| `"variance"` | `component` (1, 2, ...), `variance-share` (the share of all the columns' variation it explains) and `cumulative-share` |
| `"loadings"` | `column` (each column's name), `pc1` ... (the weights: a component's value in a row is the columns times these; without rotation, their squares add up to 1 for each component) and `explained` (the share of that column's variation the components kept explain together) |
| `"correlations"` | `column`, then `pc1` ...: the correlation of each column with each component, from -1 to 1, the easiest way to say how closely a column moves with a component. Their squares add up to `explained` |
| `"scores"` | the other columns, then `pc1` ...: each component's value in each row |

`:count` is how many components to keep (5), and there are never more than
the rows less 1. With `:standardize #t` (the default) each column is first
put on the same scale, its standard deviation made 1, so that the components
explain how the columns move together rather than which columns move most;
`#f` leaves them as they are. A component's sign is chosen so that its
loadings add up to more than 0 (the first is then "everything going up").
Every number must be there. `:weights`, a list of `(name . weight)` with one
for each column, makes each column count in proportion to its weight (a
stock's market cap, say): its numbers are multiplied by the square root of
its weight, so that its variance, which is what the components explain, is in
proportion. The components are then those that explain the most of the
weighted variation; the `correlations` and `explained` are still each
column's own, so a column of weight 0 has them too.

```lisp
(define moves (make-table "month" #("a" "b" "c" "d")
                          "x" #(1.0 2.0 3.0 6.0) "y" #(2.0 4.0 6.0 12.0) "z" #(0.0 3.0 -4.0 1.0)))
(define pca (principal-components moves))
(vector-round (table-column (cdr (assoc "variance" pca)) "variance-share") 4)   ; => #(0.6667 0.3333 0.0)
(vector-round (table-column (cdr (assoc "loadings" pca)) "pc1") 4)              ; => #(0.7071 0.7071 0.0)
```

x and y move together exactly, so they are one component, two thirds of the
variation; z, unrelated to them, is the other third.

**Rotation.** The first component is the combination that explains the most, the
second the most of what is left, and so on, and that makes them hard to name: when
there is a market that everything moves with, the first is "everything", and each
after it is a contrast ("banks up, software down") that mixes several themes. With
`:rotate "varimax"` the components kept are turned to explain the same things in a
way that is easier to name. Picture each column as a point, placed by its
correlations with the components (with two, a point in a plane). The components are
the axes. Turning the axes together, at right angles to each other, moves no point,
so the components still explain the same in all, each column is explained just as
much, and the components are still unrelated to each other; only the share each one
explains changes. Varimax turns them until each axis runs through a cluster of
points, so that each column is near one axis and far from the others: each
component then goes strongly with a few columns and hardly at all with the rest.
In numbers, it makes the squared correlations of each component as spread out as
they can be (the "variance" of them, hence the name). Kaiser's way of doing it,
used here, takes the components two at a time and turns the pair by the angle a
formula gives as best, then the next pair, round and round until nothing turns.

```lisp
(define turned (principal-components moves :count 2 :rotate "varimax"))
(vector-round (table-column (cdr (assoc "variance" turned)) "cumulative-share") 4)   ; => #(0.6667 1.0)
```

#### `(minimum-variance-weights covariance [:long-only #t])`, `(mean-variance-weights expected-returns covariance risk-aversion [:long-only #t])`
The weights, adding to 1, that make a portfolio's variance least, or its
expected return less `risk-aversion` / 2 times its variance greatest,
as a list of `(name . weight)`. `covariance` is a table as
`covariance-matrix` makes; `expected-returns` a list of `(name . annual
return)`. The larger `risk-aversion`, the nearer the weights are to the
minimum-variance ones; the smaller, the more of the investments with the
highest expected returns.

- A weight can be below 0, selling the investment short, unless
  `:long-only #t`. Without it, the answer is a formula: a set of linear
  equations, solved.
- With `:long-only #t`, it is found by solving those equations for fewer
  and fewer of the investments: one that would have a weight below 0 is
  left out (its weight is 0), and one left out is let back in if the
  portfolio would be better with some of it, until neither happens. Then
  the answer meets the conditions for the best one.

```lisp
(define cov (make-table "investment" (vector "X" "Y" "Z")
                        "X" #(0.04 0.006 -0.01) "Y" #(0.006 0.09 0.02) "Z" #(-0.01 0.02 0.0225)))
(define (in-tenths-of-a-percent weights) (map (lambda (p) (cons (car p) (round (* 1000 (cdr p))))) weights))
(in-tenths-of-a-percent (minimum-variance-weights cov))                 ; => (("X" . 410) ("Y" . -70) ("Z" . 660))
(in-tenths-of-a-percent (minimum-variance-weights cov :long-only #t))   ; => (("X" . 394) ("Y" . 0) ("Z" . 606))
(in-tenths-of-a-percent (mean-variance-weights (list (cons "X" 0.06) (cons "Y" 0.12) (cons "Z" 0.04)) cov 4))
; => (("X" . 408) ("Y" . 206) ("Z" . 386))
```

#### `(portfolio-volatility weights covariance)`
The volatility of a portfolio with these weights, by the covariance matrix
(for a year, as `covariance-matrix` gives it): the square root of the sum
of `weight(i) × weight(j) × covariance(i, j)`.

```lisp
(format "{:.4f}" (portfolio-volatility (minimum-variance-weights cov) cov))   ; => "0.0968"
```

**Putting it together**: two ETFs' prices from Schwab, their returns lined
up, paths of a year that grow at the interest rate, and the value of a
60/40 portfolio rebalanced every month along each:

```lisp
(define spy (daily-returns (schwab-price-history creds "SPY") :dividends (alpha-vantage-dividends creds "SPY")))
(define tlt (daily-returns (schwab-price-history creds "TLT") :dividends (alpha-vantage-dividends creds "TLT")))
(define both (adjust-returns (combine-returns (list (cons "SPY" spy) (cons "TLT" tlt))) (- (exp 0.04) 1)))
(display-table (correlation-matrix both))
(define ends
  (map (lambda (i)
         (let ((paths (bootstrap-paths both (list (cons "SPY" 1) (cons "TLT" 1)) 252 10 :seed i)))
           (vector-ref (portfolio-value paths (list (cons "SPY" 0.6) (cons "TLT" 0.4))
                                        :start-prices (list (cons "SPY" 1) (cons "TLT" 1)) :rebalance 21)
                       251)))
       (iota 1000)))
(vector-quantile (list->vector ends) #(0.05 0.5 0.95))
```

### The risk of your holdings

(In `lib/holdings_risk.lsp`.) For each holding -- shares, ETFs, funds, and options on stocks -- how
much it gains or loses when its stock moves, when the market moves, when volatility changes, and as
a day passes; added up for each stock and for the whole account; and what everything gains or
loses if the market rises or falls by some amount.

- **share-delta**: how many shares of its stock a holding is like. 100 shares is 100; a short call
  on 100 shares whose delta is 0.54 is -54. The stock rises $1 and the holding gains share-delta
  dollars.
- **dollar-delta**: share-delta times the stock's price -- 100 times what the holding gains if
  the stock rises 1%.
- **beta**: how much the stock moves, on average, when the market (SPY) does: the slope of its
  weekly returns on the market's (`holdings-beta`). 1 for a stock with no beta given.
- **beta-dollar-delta**: dollar-delta times beta, which puts every holding in the market's terms, so
  that they add up: an account whose beta-dollar-delta is $50,000 gains about $500 if the market
  rises 1%.
- **gamma-1%**: how much share-delta changes if the stock rises 1%.
- **vega**: what the holding gains if volatility rises one point (20% to 21%), in dollars.
- **theta**: what it gains (usually loses) in a day with nothing else changing, in dollars.

Options are valued as European options by Black-Scholes, with no dividends, at their implied
volatility, the one that gives their price now. An American put, or a call before a dividend, is
worth a little more, so its Greeks here are close rather than exact. An option whose price is below
what Black-Scholes gives at any volatility (a deep in-the-money option with a stale price) is valued
at the lowest volatility, and its note says so. Holdings of other kinds (bonds, cash, options on
futures) are listed, with their market value, as kind `other`, and count as 0.

Schwab writes an option's symbol in the OCC's form: the stock's symbol padded to 6 letters, the
expiration as YYMMDD, C or P, and the strike in thousandths in 8 digits. `option-symbol-parts`
reads one:

```lisp
(option-symbol-parts "AAPL  261218C00200000")     ; => ("AAPL" "call" 200.0 2026-12-18)
(option-symbol-parts "AAPL")                      ; => #f
```

#### `(holdings-risk positions prices [:betas b :rate r :today d])`
A table with a row for each holding of `positions`: a table with `symbol`, `asset-type` and
`quantity` columns (and `market-value`, for holdings that are neither shares nor options), as
`schwab-positions` gives. `prices` has the price of each holding and of each option's stock: a
hash table, a table of `symbol` and `mark` (as `schwab-quotes` gives), or a list of `(symbol .
price)`. `:betas` is a list of `(symbol . beta)`, and `:rate` (0.04 unless given) the interest
rate for valuing options. Its columns: `symbol`, `kind` (`shares`, `call`, `put` or `other`),
`underlying`, `quantity`, `multiplier` (100 for an option), `price`, `underlying-price`,
`strike`, `expiration`, `years` (to expiration), `implied-vol`, `market-value`, `share-delta`,
`dollar-delta`, `beta`, `beta-dollar-delta`, `gamma-1%`, `vega`, `theta`, and `note`.

```lisp
(define positions (table-from-rows (list (list "AAPL" "EQUITY" 100)
                                         (list "AAPL  270115C00250000" "OPTION" -1)
                                         (list "MSFT  270115P00400000" "OPTION" 2))
                                   '("symbol" "asset-type" "quantity")))
(define prices '(("AAPL" . 250) ("AAPL  270115C00250000" . 12) ("MSFT" . 410) ("MSFT  270115P00400000" . 2.5)))
(define risk (holdings-risk positions prices :betas '(("AAPL" . 1.2) ("MSFT" . 0.9)) :today (date 2026 12 3)))
(vector-round (table-column risk "implied-vol") 4)                 ; => #(nan 0.3341 0.1241)
(vector-round (table-column risk "share-delta") 1)                 ; => #(100.0 -53.9 -47.7)
(display-table (table-select risk '("symbol" "kind" "share-delta" "dollar-delta" "beta-dollar-delta" "vega" "theta"))
               '(("share-delta" ".1f") ("dollar-delta" ",.0f") ("beta-dollar-delta" ",.0f") ("vega" ".1f") ("theta" ".2f")))
```

```text
symbol                 kind    share-delta  dollar-delta  beta-dollar-delta   vega   theta
---------------------  ------  -----------  ------------  -----------------  -----  ------
AAPL                   shares        100.0        25,000             30,000    0.0    0.00
AAPL  270115C00250000  call          -53.9       -13,480            -16,176  -34.1   14.58
MSFT  270115P00400000  put           -47.7       -19,548            -17,593   87.2  -10.38
```

The short AAPL call takes away more than half of the shares' delta, and earns $14.58 a day; the
two MSFT puts are like being short 48 shares of MSFT, and cost $10.38 a day.

#### `(holdings-risk-by-underlying risk)`
`risk` added up for each stock -- `share-delta` and `gamma-1%`, which are in that stock's shares,
and `market-value`, `dollar-delta`, `beta-dollar-delta`, `vega` and `theta` -- and then a row
named `total` with the dollar columns added up for everything.

```lisp
(display-table (holdings-risk-by-underlying risk)
               '(("share-delta" ".1f") ("gamma-1%" ".2f") ("market-value" ",.0f") ("dollar-delta" ",.0f")
                 ("beta-dollar-delta" ",.0f") ("vega" ".1f") ("theta" ".2f")))
```

```text
underlying  share-delta  gamma-1%  market-value  dollar-delta  beta-dollar-delta   vega   theta
----------  -----------  --------  ------------  ------------  -----------------  -----  ------
AAPL               46.1     -3.46        23,800        11,520             13,824  -34.1   14.58
MSFT              -47.7     14.54           500       -19,548            -17,593   87.2  -10.38
total                                    24,300        -8,028             -3,769   53.1    4.19
```

In all, the account gains about $38 if the market falls 1% (its beta-dollar-delta is -$3,769).

#### `(holdings-scenarios risk [:moves m :vol-changes v :days n :beta-weighted flag :rate r])`
What the holdings gain, in all, if the market moves by each of `:moves` (0.1 is up 10%; from -20%
to +20% unless given), volatility changes by each of `:vol-changes` (0.05 is up 5 points; only 0
unless given), and `:days` pass: a table with a `market-move` column and a column of gains for each
change of volatility. With `:beta-weighted #t` (the default) each stock moves by its beta times the
market's move; with `#f`, by the market's move. Shares gain their price times the move; an option
gains what Black-Scholes gives for it afterward less what it gives now, at the same implied
volatility -- so with no move, no change of volatility and no days, nothing is gained. `:rate`
should be the one `holdings-risk` used.

```lisp
(display-table (holdings-scenarios risk :moves '(-0.1 0 0.1) :vol-changes '(-0.05 0 0.05))
               '(("gain, vol -5" ",.0f") ("gain" ",.0f") ("gain, vol +5" ",.0f")))
(vector-round (table-column (holdings-scenarios risk :moves '(0) :days 7) "gain") 2)    ; => #(30.55)
```

```text
market-move  gain, vol -5   gain  gain, vol +5
-----------  ------------  -----  ------------
       -0.1         2,595  2,601         2,738
        0.0          -203      0           297
        0.1           441    348           282
```

The puts make a fall of 10% a gain; the short call keeps a rise of 10% from being worth much.

#### `(holdings-beta returns market-returns)`, `(holdings-betas creds symbols [:benchmark s :years n])`
`holdings-beta` is the slope of `returns` on `market-returns`, two vectors over the same periods
(NaNs left out). `holdings-betas` is a list of `(symbol . beta)` for each of `symbols`, from
Schwab's weekly prices over the last `:years` (2) against `:benchmark`'s ("SPY"); a symbol with
less than a year of prices has none.

```lisp
(holdings-beta (vector 0.02 -0.01 0.03 0.0) (vector 0.01 -0.005 0.015 0.0))    ; => 2.0
```

#### `(schwab-holdings-risk creds [:account a :benchmark s :years n :rate r])`
`holdings-risk` for what is in your Schwab accounts (or one, by `:account`): the positions from
`schwab-positions`, the prices (marks) from `schwab-quotes`, and the betas from `holdings-betas`.

<!-- not run by the tests: it needs a Schwab sign-in -->
```lisp
(define risk (schwab-holdings-risk creds))
(display-table (holdings-risk-by-underlying risk))
(display-table (holdings-scenarios risk :vol-changes '(-0.05 0 0.05)))
```

### Factor exposures

(In `lisp_factors.py` and `lib/factor_model.lsp`.) What a stock's (or a fund's, or a portfolio's)
returns have in common with the Fama-French factors, and what is left over, its alpha. A factor is
the return of a portfolio that is long one kind of stock and short another:

| Column | The factor |
|---|---|
| `market-excess` | all US stocks, less the one-month Treasury bill |
| `size` | small companies less big ones (SMB) |
| `value` | cheap stocks (high book value for the price) less expensive ones (HML) |
| `profitability` | very profitable companies less barely profitable ones (RMW; five-factor model) |
| `investment` | companies that invest little less those that invest a lot (CMA; five-factor model) |
| `momentum` | the past year's biggest gainers less its smallest (Mom) |
| `risk-free` | the one-month Treasury bill |

The regression is

```text
return - risk-free = alpha + b1 * market-excess + b2 * size + b3 * value + ... + miss
```

Each `b` is an exposure: a market exposure of 1.2 means the stock rose 1.2% more than Treasury bills,
on average, in a month the market did 1%; a size exposure above 0, that it moved with small
companies; a value exposure above 0, with cheap ones. Alpha is what it earned beyond what its
exposures account for, on average; r-squared, the share of the variance of its returns that the
factors account for.

#### `(fama-french-factors [:frequency f :five #t :momentum #t :cache-hours h])`
The factors from Kenneth French's data library at Dartmouth, as a table of `date` and the columns
above (`profitability` and `investment` with `:five #t`, `momentum` with `:momentum #t`), as
fractions (0.0123 for 1.23%), oldest first. `:frequency` is `"monthly"` (the default; a month's date
is its last day), `"weekly"`, or `"daily"`; the library has the five factors and momentum monthly
and daily only. It goes back to 1926 (1963 for the five factors), and is brought up to date
monthly, a couple of months behind. A download is kept for `:cache-hours` (24).

<!-- not run by the tests: the library changes every month -->
```lisp
(define factors (fama-french-factors :five #t :momentum #t))
(table-tail factors 3)
```

#### `(factor-exposures returns factors [:frequency f :column c :factor-names names :lags n])`
The regression of `returns`, less the risk-free rate, on the factors: a `factor-fit` struct, with
the slots `model` (the `linear-regression` model, for `model-report` and the rest), `exposures`
(its `model-coefficient-table`: `term` -- `intercept` is alpha --, `coefficient`, `std_error`,
`t_value`, `p_value`), `alpha` (a period's), `alpha-per-year`, `r-squared`, `periods`,
`first-date`, `last-date`, and `frequency`. `returns` is a table with a `date` column and a column
of returns as fractions (`:column`, `"return"` unless given); `factors` is from
`fama-french-factors` at the same `:frequency`. Returns and factors are matched by period -- by
month, by week (its Monday), or by day -- so a month's return can be dated on any day of it
(Schwab dates a month by its first day, the library by its last). `:factor-names` picks some of
the factors (all, unless given). `:lags n` allows for misses that go together over `n` periods in
the standard errors (Newey-West, as `linear-regression`'s `:lags`).

```lisp
(define factors (make-table "date" (vector (date 2026 1 31) (date 2026 2 28) (date 2026 3 31)
                                           (date 2026 4 30) (date 2026 5 31) (date 2026 6 30))
                            "market-excess" (vector 0.02 -0.01 0.03 -0.02 0.01 0.015)
                            "size" (vector 0.005 0.01 -0.004 0.002 -0.006 0.003)
                            "risk-free" (vector 0.003 0.003 0.003 0.003 0.003 0.003)))
(define returns (make-table "date" (vector (date 2026 1 1) (date 2026 2 1) (date 2026 3 1)
                                           (date 2026 4 1) (date 2026 5 1) (date 2026 6 1))
                            "return" (vector 0.0283 -0.0089 0.0398 -0.0181 0.0115 0.0230)))
(define fit (factor-exposures returns factors))
(vector-round (table-column (factor-fit-exposures fit) "coefficient") 3)    ; => #(0.0 1.203 0.183)
(format "{:.3f}" (factor-fit-r-squared fit))                                ; => "0.992"
```

#### `(stock-factor-exposures creds symbol [:years n :frequency f :five #t :momentum #t :lags n])`
`factor-exposures` for a stock, an ETF or a fund, from Schwab's prices over the last `:years` (5)
at the `:frequency` ("monthly"), against `fama-french-factors`. Schwab's prices leave out
dividends, so its returns are the price's alone, and alpha comes out lower than the stock's whole
return's by about its dividend yield.

#### `(show-factor-exposures fit)`
Shows a `factor-fit`: each exposure with its standard error, t value and p value, then alpha a
year, r-squared, and the periods.

<!-- not run by the tests: it needs a Schwab sign-in -->
```lisp
(show-factor-exposures (stock-factor-exposures creds "AAPL" :frequency "weekly" :years 3 :lags 2))
```

```text
term           coefficient  std_error  t_value  p_value
-------------  -----------  ---------  -------  -------
intercept           0.0003     0.0025     0.12    0.905
market-excess       1.0377     0.1543     6.72    0.000
size               -0.3146     0.1761    -1.79    0.076
value              -0.0251     0.2129    -0.12    0.906
alpha a year 1.52%, r-squared 0.29, 148 weekly periods from 2023-11-27 to 2026-09-21
```

Over three years of weeks, AAPL moved with the market (an exposure near 1), a little against small
companies, and not with cheap or expensive ones; its alpha is not told apart from 0, and the
factors account for less than a third of how it moved.

### Backtests

(In `lib/backtest.lsp`.) How a way of trading would have done on past prices. A **rule** says,
each time it is asked, what share of the money to have in each investment; the backtest buys and
sells to get there, pays a cost on what it trades, and keeps the rest in cash, earning interest.

**The rule** is a function of one argument, the prices so far -- the table of prices cut off after
today, so it can't look at a day that hasn't happened -- that returns the weights it wants, a list
of `(name . weight)`, the share of the whole portfolio for each investment it names (0 for the
others). What the weights don't add up to is cash. A weight below 0 is a short position, and
weights that add up to more than 1 borrow cash, at the same rate. A rule can also return `#f`, to
trade nothing that day.

**How it trades.** The prices are a table with a `date` column and a column for each investment
(see `backtest-prices`). On the first day, and every `:every` days after, the rule is asked, and
the portfolio is traded to its weights at that day's prices -- the closes, which the rule has just
seen, as if it could trade at the close. `:cost`, a share of what is traded both buying and
selling, comes out first, so the weights are of what is left. In between, the investments move
with their prices, and cash earns `:cash-rate`. Prices without dividends (as Schwab's are) leave
the dividends out of the backtest too.

#### `(backtest prices rule [:start-value v :cost c :every n :cash-rate r :periods-per-year p])`
Runs `rule` over `prices`, starting with `:start-value` (10,000) in cash: a `backtest-result`,
whose `days` (`backtest-result-days`) is a table of `date`, `value` (at the close), `cash`,
`turnover` (what was traded that day, as a share of the value), `cost`, and a `weight` column for
each investment. `:cost` is 0.0005 (5 basis points) unless given; `:every`, 1; `:cash-rate`, 0;
`:periods-per-year`, 252 (52 for weekly prices, 12 for monthly).

Bought and held, and put back to half and half every day, it gives what `portfolio-value` does:

```lisp
(define prices (make-table "date" (vector (date 2026 1 2) (date 2026 1 5) (date 2026 1 6) (date 2026 1 7))
                           "A" (vector 100.0 110.0 121.0 100.0)
                           "B" (vector 100.0 100.0 100.0 100.0)))
(table-column (backtest-result-days (backtest prices (buy-and-hold-rule '(("A" . 0.5) ("B" . 0.5)))
                                              :cost 0 :start-value 1))
              "value")                                     ; => #(1.0 1.05 1.105 1.0)
(vector-round (table-column (backtest-result-days (backtest prices (fixed-weights-rule '(("A" . 0.5) ("B" . 0.5)))
                                                            :cost 0 :start-value 1))
                            "value")
              4)                                           ; => #(1.0 1.05 1.1025 1.0068)
```

A rule that is in A while its price is above its average of the last 2 days, with the cost:

```lisp
(define trend (backtest prices (moving-average-rule "A" 2)))
(display-table (backtest-result-days trend)
               '(("value" ",.2f") ("cash" ",.2f") ("turnover" ".2f") ("cost" ".2f") ("weight A" ".2f") ("weight B" ".2f")))
```

```text
date            value       cash  turnover  cost  weight A  weight B
----------  ---------  ---------  --------  ----  --------  --------
2026-01-02  10,000.00  10,000.00      0.00  0.00      0.00      0.00
2026-01-05   9,995.00       0.00      1.00  5.00      1.00      0.00
2026-01-06  10,994.50       0.00      0.00  0.00      1.00      0.00
2026-01-07   9,081.82   9,081.82      1.00  4.54      0.00      0.00
```

On the first day there aren't yet 2 days to average, so it stays in cash; on the second, A is above
its average, and it buys, paying $5; it sells on the fourth, after A has fallen.

#### `(show-backtest result)`, `(backtest-summary result)`, `(plot-backtests results [:names n :title t])`
`backtest-summary` is a hash table of `start-value`, `end-value`, `total-return`, `annual-return`
(compounded), `volatility` (a year's, of the period returns), `worst-fall` (the most the value fell
from a high before it, as a share of the high), `turnover-per-year`, `costs`, and `periods`;
`show-backtest` shows them in three lines. `plot-backtests` charts the values of a backtest, or a
list of them, day by day, named by `:names`.

```lisp
(format "{:.4f}" (hash-table-ref (backtest-summary trend) "worst-fall"))    ; => "0.1740"
```

#### Rules to start from
- `(fixed-weights-rule weights)`: always the same weights; with `:every 21`, put back to them
  about once a month.
- `(buy-and-hold-rule weights)`: the weights on the first day, and never a trade after.
- `(moving-average-rule investment days)`: all in the investment while its price is above its
  average of the last `days` (today's included), and all in cash while it is below, or before
  there are `days` prices.

A rule of your own is a `lambda` of the prices so far. This one holds whichever of SPY and TLT rose
more over the last 63 days (about three months), and stays put until it has that many:

<!-- not run by the tests: it defines a rule for the Schwab example below -->
```lisp
(define (stronger-rule prices-so-far)
  (let ((days (table-row-count prices-so-far))
        (lookback 63))
    (if (<= days lookback)
        #f
        (let ((gain (lambda (name)
                      (let ((column (table-column prices-so-far name)))
                        (/ (vector-ref column (- days 1)) (vector-ref column (- days 1 lookback)))))))
          (if (> (gain "SPY") (gain "TLT")) '(("SPY" . 1)) '(("TLT" . 1)))))))
```

#### `(backtest-prices creds symbols [:start-date d :end-date d :frequency f])`
The closes of each of `symbols` from Schwab (`schwab-price-history`), side by side: a table with a
`date` column and a column for each symbol, a row for each day that all of them have a price.
The last 10 years unless `:start-date` says otherwise.

<!-- not run by the tests: it needs a Schwab sign-in -->
```lisp
(define prices (backtest-prices creds '("SPY" "TLT") :start-date (date 2016 1 1)))
(define balanced (backtest prices (fixed-weights-rule '(("SPY" . 0.6) ("TLT" . 0.4))) :every 21))
(define switching (backtest prices stronger-rule :every 21 :cash-rate 0.03))
(show-backtest balanced)
(show-backtest switching)
(plot-backtests (list balanced switching) :names '("60/40, monthly" "the stronger one"))
```

#### `(covered-call-backtest prices symbol [:out-of-the-money m :every n :vol-days d :vol-ratio r :price-cut c :rate r :cost c :start-value v])`
Owning a stock and selling a call on every share every `:every` days (21, about a month), at a
strike `:out-of-the-money` (0.05) above the price, expiring the day of the next sale. When a call
expires, what it is worth (the price less the strike, if above 0) is paid -- as if it were bought
back at the close, or the shares called away and bought again -- the money left is all put back
in the stock, and the next call is sold.

There are no old option prices to be had, so each call is priced by Black-Scholes at the stock's
volatility over the last `:vol-days` days (63, about three months) times `:vol-ratio` (1: options
priced at the volatility the stock has just had; more, if they are priced above it), and sold for
`:price-cut` (0.1, 10%) less, as selling at the bid does. The premium goes into cash, which earns
`:rate` (0.02, also the rate in Black-Scholes). In between, the value is the shares and the cash
less what the call is worth that day. The result is a `backtest-result`, for `show-backtest` and
the rest, whose `days` also has `strike`, `premium`, `payout` and `vol` (the volatility each call
was priced at). It starts `:vol-days` days into the prices, which are only for the first
volatility, so compare it with buy-and-hold over the same days. Taxes are left out: in a taxable
account, a call that ends in the money is bought back at a loss or the shares are sold.

**Don't take its result for what you would have made.** For SPY from 2006 to 2026 it says that selling calls 5% up beat holding the fund, 11.3% a year to 8.4% (both
without dividends), while the funds that really did sell calls fell far behind (see "Covered calls", above; they sold them nearer the price). One reason is that it prices every
strike at the same volatility, and the market prices an index's calls above its price at less: with `:vol-ratio 0.8` the two come out about even.

How much selling calls makes depends mostly on `:vol-ratio` -- whether options sell for more than
the stock's moves turn out to make them worth -- so try a few. For BRK.B, which pays no dividend,
so Schwab's prices leave nothing out:

<!-- not run by the tests: it needs a Schwab sign-in -->
```lisp
(define prices (backtest-prices creds '("BRK.B") :start-date (date 1996 1 1)))
(define held (backtest (table-slice prices 63 (table-row-count prices)) (buy-and-hold-rule '(("BRK.B" . 1)))))
(show-backtest held)
(for-each (lambda (ratio) (show-backtest (covered-call-backtest prices "BRK.B" :vol-ratio ratio))) '(0.9 1 1.2))
(plot-backtests (list held (covered-call-backtest prices "BRK.B"))
                :names '("buy and hold" "selling calls 5% up each month"))
```

## Taxes

### Income taxes in New York City

`lib/income_tax.lsp` figures the 2026 income taxes of someone who lives in New York City: federal, New York State, and New York
City. Its arguments are regular income (everything taxed at the ordinary rates: wages, interest, short-term gains), long-term
capital gains (less any losses), and whether the person is married (filing jointly) or single. The amounts are whole dollars.

```lisp
(nyc-income-taxes 250000 40000 #f)     ; => (("federal" . 54540) ("state" . 19317) ("city" . 10169))
(nyc-income-tax-details 250000 40000 #f)
```

`nyc-income-tax-details` is a table of every step, from income to each tax. How each tax is figured:

- **New York State.** Income less the state's standard deduction ($8,000 single, $16,050 married) is taxed at the state's rates,
  3.9% to 10.9%, where capital gains are ordinary income. Above an income of $107,650 the state **takes back the benefit of its
  lower brackets**, a step at a time, each step coming in over $50,000 of income; once it is all in, all of taxable income is taxed
  at the rate of the bracket it reaches. Above $25 million, all of it is at 10.9%. In the example, $282,000 of taxable income is
  taxed at 6.85%: $19,317.
- **New York City.** The same taxable income, at the city's rates (3.078% to 3.876%), less the school tax credit.
- **Federal.** Income less the larger of the standard deduction ($16,100 single, $32,200 married) and the state and city income
  taxes (the **SALT deduction**, at most $40,400, less 30% of income above $505,000, but not below $10,000) is taxable income.
  Its regular-income part is taxed at the ordinary rates (10% to 37%), and the capital gains, on top of it, at 0%, 15% or 20%.
  Then the net investment income tax (3.8% of the gains above an income of $200,000, or $250,000 married) and the alternative
  minimum tax, if any. Since the federal tax depends on the state and city taxes, they are figured first.

Left out: credits other than the city's school tax credit, itemized deductions other than the state and city income taxes
(mortgage interest, gifts, property taxes), the 0.9% additional Medicare tax on wages, dividends, and carried-over losses. New
York's tax table, which is used for incomes under $65,000, can differ from its rate schedule by a few dollars.

To try different incomes in a notebook, `(define-form tax-form nyc-income-taxes)` and then `(tax-form)` make a form with a box for
each argument (see "A form for a function" in the language reference).
