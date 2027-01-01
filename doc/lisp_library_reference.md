# morris-lisp — The library

The functions a program is built from, beyond the language itself: getting data (any web page, API, CSV
file or SQLite database; FRED, the SEC, the FDIC, the BLS, the BEA, the Census Bureau, the World Bank; prices, option chains
and accounts from Schwab and tastytrade; the databases on Cloudflare), drawing charts and maps, sending tables to Google
Sheets, writing reports, dates and cash flows, statistical models, and a framework for parsers. It is
written for someone writing a program. Most of the functions are builtins, written in Python; the rest are libraries in `lib/`,
written in Lisp.

There are ten documents. What is done with these functions is in the others:

- the **language manual**, [lisp_interpreter_reference.md](lisp_interpreter_reference.md): the language, and the general
  builtins these all work with -- tables, vectors and statistics, dates, and displaying and saving things;
- the **investment manual**, [lisp_investment_manual.md](lisp_investment_manual.md): choosing companies, their financial
  statements, banks, bonds, options, and portfolios;
- the **examples manual**, [lisp_example_programs.md](lisp_example_programs.md): the programs in `examples/`, and
  applications such as stratification tables, backgammon, and New York City's income taxes;
- [lisp_regression_manual.md](lisp_regression_manual.md), regression; [lisp_paths_manual.md](lisp_paths_manual.md), yield curves,
  and simulated paths of interest rates and investment prices; [lisp_cmo_manual.md](lisp_cmo_manual.md), structured
  deals; [lisp_forecasting_manual.md](lisp_forecasting_manual.md), forecasting questions; and
  [lisp_baseball_manual.md](lisp_baseball_manual.md), baseball;
- the **data guide**, [economic_data_guide.md](economic_data_guide.md): which agency publishes what, by topic, and which
  function gets it.

A section name in quotes is a section of this manual, unless it says it's in another.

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
  - [House prices](#house-prices)
  - [Jobs and unemployment](#jobs-and-unemployment)
  - [Mortgage delinquency](#mortgage-delinquency)
  - [Where a company's stores are](#where-a-companys-stores-are)
  - [Holding companies' reports to the Federal Reserve](#holding-companies-reports-to-the-federal-reserve)
  - [Census data](#census-data)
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
  - [Alpha Vantage (dividends, prices, analysts' estimates)](#alpha-vantage-dividends-prices-analysts-estimates)
  - [Financial Modeling Prep (dividends, prices, earnings, price targets, profiles)](#financial-modeling-prep-dividends-prices-earnings-price-targets-profiles)
  - [A parser framework](#a-parser-framework)
- [Charts and maps](#charts-and-maps)
  - [Charting](#charting)
  - [Hand-drawn charts](#hand-drawn-charts)
  - [Vega charts](#vega-charts)
  - [Maps](#maps)
  - [The rest of the world](#the-rest-of-the-world)
  - [Maps of your own layers, and maps to click](#maps-of-your-own-layers-and-maps-to-click)
  - [Population and economic statistics on maps](#population-and-economic-statistics-on-maps)
- [Reporting](#reporting)
  - [Google Sheets](#google-sheets)
  - [Reports with control breaks](#reports-with-control-breaks)
- [Dates and cash flows](#dates-and-cash-flows)
  - [Monthly time series](#monthly-time-series)
  - [Trading days (the NYSE's calendar)](#trading-days-the-nyses-calendar)
  - [Day counts and cash flows](#day-counts-and-cash-flows)
- [Statistical models](#statistical-models)
  - [Yield curves and paths of rates](#yield-curves-and-paths-of-rates)
  - [Regression models](#regression-models)
  - [Clustering by e-means](#clustering-by-e-means)
  - [Linear programming](#linear-programming)

## Where things are

1. **Data.** Everything in "Getting data" gives a **table**, so the data from all of them works the same way after that.
   - *Anything on the web*: "Downloading data from the web". *Files*: "SQLite", and `load-csv` (under "Input / output", in the
     language manual). *Text in a small language of its own*: "A parser framework".
   - *The economy*: "FRED (Federal Reserve Bank of St. Louis) data", "The New York Fed's reference rates (SOFR, EFFR, ...)",
     "BLS data", "BEA data", "Census data", "World Bank and IMF data", "House prices", "Jobs and unemployment", and "Mortgage delinquency".
   - *Companies and banks*: "SEC financial statements", "SEC filings: what companies write", "Where a company's stores are",
     "FDIC bank data", and "Holding companies' reports to the Federal Reserve".
   - *Prices, and your accounts*: "Schwab (your accounts)", "tastytrade (real broker data)", "FINRA (bond prices and market data)",
     "Alpha Vantage (dividends, prices, analysts' estimates)", and "Financial Modeling Prep (dividends, prices, earnings, price targets, profiles)".
   - *Already collected, to be asked with SQL*: "What is stored on Cloudflare".
2. **Charts and maps.** "Charting" (`plot-chart` and the rest), "Hand-drawn charts", "Vega charts", and "Maps".
3. **Reporting.** "Google Sheets" sends tables to a spreadsheet, and "Reports with control breaks" writes a table as a text
   report, with totals for each group. ("Displaying tables", in the language manual, shows one in a notebook.)
4. **Dates and cash flows.** "Monthly time series" (daily data made monthly, and several series lined up), "Trading days (the
   NYSE's calendar)", and "Day counts and cash flows" (`npv`, `irr`, `bond-yield`, `duration`, ...). Dates themselves are in the language
   manual.
5. **Statistical models.** "Clustering by e-means" and "Linear programming" are here; regression, and paths of rates and prices, have
   manuals of their own.

**Built in, or loaded.** The builtins are there whenever the interpreter is. The libraries in `lib/` are loaded with
`(load "name.lsp")`, but their functions can be called without loading them, too: every notebook, console, and script loads
`lib/autoloads.lsp`, which makes a stand-in for each (see `lazy-load`, in the language manual). The rule: what has to be fast, or talks
to the world outside, is a builtin, written in Python; a model made of those is a library, written in Lisp, to be read and
changed. Three libraries are described only in the comments at their tops: `lib/solver.lsp` (finding where a function is
zero, or least), `lib/template.lsp` (filling in a text template), and `lib/model_utils.lsp`. A fourth, `lib/column_engine.lsp`, a table of
formulas, is under [Models as columns of formulas](lisp_example_programs.md#models-as-columns-of-formulas), in the examples manual.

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
(["Three-statement models"](lisp_investment_manual.md#three-statement-models)) is made from the same numbers.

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
alongside `date?`/`vector?`/`struct?` and the rest (see ["Comparison /
equality / booleans"](lisp_interpreter_reference.md#comparison--equality--booleans)).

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
  nothing. `option-spread-order` (see ["Option spreads"](lisp_investment_manual.md#option-spreads)) makes these from a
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
"baby bonds" -- are priced as stocks are: see ["Baby bonds"](lisp_investment_manual.md#baby-bonds).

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

Functions that read it: [`insider-screen` and `insider-screen-backtest`](lisp_investment_manual.md#insiders-database-creds). The table `insider_purchases` has a row for each purchase in the open market, about 340,000:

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

Each screen is a table of its own, named by its day, such as `screen 2026-12-23`, with a row for each company and the columns that [`company-screen`](lisp_investment_manual.md#screening-companies) gives. `saved-company-screens`
lists the days, `saved-company-screen` gives one, and `company-screen-results` says how the companies chosen from each did. The first database has what `company-screen` really said on the day. The
second was made in December 2026 from what was known on each past day, and what couldn't be known is empty:
see [Screens of days in the past](lisp_investment_manual.md#screens-of-days-in-the-past-past-screens-database-creds). The market values in the second are worked out, not quoted.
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

Functions that read it: [`store-backtest`](lisp_investment_manual.md#do-jobs-and-house-prices-foretell-how-chains-of-stores-do). It has the places (stores, restaurants, hospitals, warehouses) that about 700 companies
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
`company-screen` shows what it got (see ["Screening companies"](lisp_investment_manual.md#screening-companies)); and these functions ask it about one stock, now. A share class is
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

## Charts and maps

### Charting

`plot-chart`, `plot-histogram`, `plot-panels`, and `plot-map` build a chart
and hand it to a Jupyter cell (drawn there) or the console (a plain text
summary). Only the most recently
plotted chart is remembered, which is what `save-chart` saves to a file.
`plot-chart` draws any number of series, each with its own X values, as
symbols, lines, bars, or filled areas, and with a line fitted to a series
by regression (`:fit`); `plot-histogram` and `plot-panels` are built on
it. (`plot-map` is under "Maps", in the [library manual](lisp_library_reference.md#maps).)

#### `(plot-chart series [options])`
Several series on one chart, each with its own X values, drawn with any
combination of symbols, a line, bars, and a filled area. `series` is a
list, with one entry for each series:

```text
(list name x y [series options])
```

- `name` is what the legend calls the series.
- `x` and `y` are vectors (or lists) of the same length.
- A point whose X or Y is missing (`'()` or NaN) is left out. A line goes
  from the point before it to the point after it, so a quarterly column in
  a monthly table (NaN in the other months) still draws as a line.

**How the X values line up.** All the series share one X axis, so their
X values must be of one kind:

- **Dates** are placed on a calendar. Monthly, quarterly, and annual series
  line up by date: a quarter dated April 1 sits under the April point of a
  monthly series.
- **Numbers** are placed on a number line, as in a scatter plot.
- **Text** values are categories, such as state names. They are placed
  evenly, in the order they first appear, across all the series. If there
  are more than 6, their labels are slanted.

A series' line connects its points from left to right.

**Series options.** Any combination of these. With none of `:symbol`,
`:line`, `:bars`, and `:fill`, a series is a line.

| Option | Values |
|---|---|
| `:symbol` | a name: `"circle"`, `"square"`, `"triangle"`, `"diamond"`, `"down-triangle"`, `"plus"`, `"x"`, `"star"`, `"thick-plus"`, `"thick-x"`, `"pentagon"`, `"left-triangle"`, `"right-triangle"`, `"four-point-star"`, `"hexagon"`, `"octagon"`, `"thin-diamond"`, `"dot"`. `#t` means the next one in that order, up to `"four-point-star"` (the first series gets a circle, the second a square, ...). `#f` (the default) means none. |
| `:line` | `#t` (solid), `"solid"`, `"dashed"`, `"dotted"`, `"dash-dot"`, or `#f` (none) |
| `:bars` | `#t` for bars from 0 to each Y: up and down, or across on a horizontal chart. A series with bars can have only one Y for each X. |
| `:fill` | `#t` fills the area between the series and 0 (an area chart). A vector or list of values, one for each X, fills the band between the series and those values: a high–low range, or a confidence band around a fitted line. A point is left out where one of these values is missing. The fill is see-through, so what's behind it shows. |
| `:labels` | `#t` prints each value on the chart: at the end of each bar (in the middle, for stacked bars), or above each point. They're written in the axis's `:y-format`, if it has one. Otherwise, numbers from 100 up are whole numbers with commas, and smaller ones have three significant digits. A format (see `:y-format`) writes them that way. |
| `:color` | any matplotlib color: `"red"`, `"navy"`, `"#1f77b4"`, ... The default is the next color in matplotlib's cycle. The series' symbols, line, bars, and fill are all this color. |
| `:line-width`, `:symbol-size` | this series' own, in place of the chart's |
| `:fit` | `"linear"` draws the straight line fitted to the series by least squares (`linear-regression`); `"lad"`, by least absolute deviation (`lad-regression`), which a few outliers barely move; and `"logistic"` the S-shaped curve of a logistic regression (for Y values between 0 and 1), as a dashed black line named for the series and the fit. The X values must be numbers or dates. For a model with more than one predictor, see `model-report` and `model-predict` |
| `:secondary` | `#t` puts the series on the secondary axis, which has its own scale. That axis is on the right, or at the top of a horizontal chart. Use it for a series whose values are on a very different scale from the others, such as a rate beside amounts in dollars. The legend adds "(right)" or "(top)" to the series' name. |

**Chart options**, after the series:

| Option | Default | What it does |
|---|---|---|
| `:title` | none | The chart's title |
| `:x-label`, `:y-label`, `:secondary-label` | none | Labels for the axis of X values, the axis of Y values, and the secondary axis. On a horizontal chart, they label the same values, which are then on the other sides. |
| `:legend` | `#t` | `#t` shows the series' names wherever they fit best. A place puts them there: `"upper left"`, `"upper right"`, `"lower left"`, `"lower right"`, `"upper center"`, `"lower center"`, `"center left"`, `"center right"`, `"center"`, `"right"`, or `"best"`. `#f` shows no legend. |
| `:bars` | `"grouped"` | How the bars of different series at the same X are arranged: side by side (`"grouped"`, in the order of the series), or on top of one another (`"stacked"`). A stack builds up from 0 with the positive values and down from 0 with the negative ones. |
| `:bar-width` | `0.8` | The share of the room between neighboring X values that the bars at one X take, together |
| `:line-width` | `1.8` | Lines' width, in points |
| `:symbol-size` | `6` | Symbols' size, in points |
| `:grid` | `#t` | Faint grid lines |
| `:horizontal` | `#f` | `#t` turns the chart on its side. The X values go down the side, the first at the top, and the Y values go across. Bars go across, which leaves room for many bars and long category names. |
| `:width`, `:height` | 6 by 4 in a notebook, 8 by 6 saved | The chart's size, in inches. A horizontal chart of categories is made tall enough for every label: 1.5 inches plus a quarter inch for each category, unless `:height` says otherwise. `save-chart` uses this size unless it's given one. |

**The axis of X values.**

| Option | What it does |
|---|---|
| `:x-min`, `:x-max` | Where the axis starts and ends: dates or numbers, like the X values. Give either one, or both. To show just part of a long series, such as the last five years, give `:x-min`. |
| `:x-format` | For X values that are numbers: how their ticks are written, as with `:y-format`. Without it, they're written as matplotlib writes them (so years stay 2024, not 2,024). |

**The axes of Y values.** These options set up the primary axis. The
same options starting `:secondary-` instead of `:y-` set up the secondary
axis.

| Option | Default | What it does |
|---|---|---|
| `:y-min`, `:y-max` | fit the data | Where the axis starts and ends. Give either one, or both. |
| `:y-log` | `#f` | `#t` gives the axis a log scale, on which equal ratios are equal distances. A series on that axis must have only values above 0. |
| `:y-ticks` | chosen to fit | A number: about that many ticks, at round numbers (multiples of 1, 2, 2.5, or 5 times a power of 10). A list: ticks at just those values. |
| `:y-format` | plain numbers | How the ticks are written: a template like `format`'s, with `{}` where the number goes, such as `"${:,.0f}"` for `$150,000`, `"{:.0%}"` for `5%`, or `"{:,.0f}k"`. Or just a spec, as `display-table` takes, such as `",.0f"` or `".1%"`. A spec for whole numbers (`",d"`) rounds the values. |

Without `:y-format`, ticks are labeled with plain numbers, with commas:
`1,500` and `0.25`, never `1.5e3`. On a log scale, the ticks are at
round numbers too. The first sequence that gives no more ticks than
wanted (8, unless `:y-ticks` says) is used:

1. 1, 2, 3, 5, 10, 20, 30, 50, ...
2. 1, 2, 5, 10, ...
3. 1, 3, 10, 30, ...
4. powers of 10, or every second or third power of 10, and so on.

When the range is too narrow for three of these (such as 130 to 335),
the ticks are ordinary round numbers: 150, 200, 250, 300.

**Reference lines, shading, and notes.** These options mark the chart. A
label is optional; it's written in small print beside the line, or at the
top of the shading. A color is optional too: lines are dark gray and
dashed, and shading is light gray.

| Option | What it does |
|---|---|
| `:x-lines` | Lines across the chart at X values: an event, such as a policy change. A list of entries, each an X value or a list (x [label [color]]). |
| `:y-lines`, `:secondary-lines` | Lines across the chart at Y values: a target, a threshold, or an average. A list of entries, each a number or a list (y [label [color]]). |
| `:shade` | Shaded spans of X: recessions, or a forecast period. A list of entries, each a list (from to [label [color]]). For categories, the shading covers every category from `from` to `to`, inclusive. |
| `:notes` | Text with an arrow pointing at a point. A list of entries, each a list (x y text), with y on the primary axis. The text goes toward the middle of the chart from its point, so it stays inside. |

Every entry list here holds a list, even if there's only one entry:
`:y-lines (list (list 2 "target"))`. Written `:y-lines (list 2 "target")`,
it would be two lines, at 2 and at `"target"` (which isn't a number).

**Bars and lines.** The room for the bars at one X is the smallest gap
between neighboring X values that have bars. Quarterly bars are as wide
as a quarter allows, even with monthly points on the same chart.

- Grouped bars sit side by side, even when some are on the secondary axis.
- Stacked bars stack separately on each axis.
- A line is drawn at 0 on an axis with bars, unless the axis has a log scale.
- When the secondary axis has bars, the primary axis is drawn in front, so
  its lines aren't hidden behind them.

Returns `'()`.

```lisp
; A monthly line over grouped quarterly bars, from one BLS table
(define t (bls-series creds '("unemployment-rate" "productivity" "employment-cost-index")))
(define dates (table-column t "date"))
(plot-chart (list (list "unemployment rate" dates (table-column t "unemployment-rate") :symbol "dot")
                  (list "productivity growth" dates (table-column t "productivity") :bars #t))
            :title "Jobs and productivity" :y-label "percent")

; Stacked bars by category, labeled in dollars, with their total as a dashed line
(define states #("New York" "Texas" "California"))
(plot-chart (list (list "wages" states #(60000 50000 70000) :bars #t :labels #t)
                  (list "other income" states #(15000 12000 20000) :bars #t :labels #t)
                  (list "total" states #(75000 62000 90000) :line "dashed" :symbol "diamond" :color "black"))
            :bars "stacked" :legend "upper left" :y-format "${:,.0f}")

; Two scales: payrolls in thousands, the unemployment rate in percent
(define jobs (bls-series creds '("nonfarm-payrolls" "unemployment-rate") :start-year 2019))
(plot-chart (list (list "payrolls" (table-column jobs "date") (table-column jobs "nonfarm-payrolls"))
                  (list "unemployment rate" (table-column jobs "date") (table-column jobs "unemployment-rate")
                        :secondary #t))
            :y-label "thousands" :secondary-label "percent" :secondary-min 0)

; An area chart with a recession shaded, a line at 4%, and a note
(plot-chart (list (list "unemployment" (table-column jobs "date") (/ (table-column jobs "unemployment-rate") 100)
                        :fill #t :line #t))
            :shade (list (list (date 2020 2 1) (date 2020 4 30) "recession"))
            :y-lines (list (list 0.04 "4%")) :y-format "{:.0%}"
            :notes (list (list (date 2020 4 1) 0.148 "14.8% in April 2020")) :legend #f)

; A fitted line with a band around it
(define x #(1 2 3 4 5 6))
(define fit #(2.0 3.1 4.0 5.2 5.9 7.1))
(plot-chart (list (list "range" x (- fit 0.8) :fill (+ fit 0.8) :color "gray")
                  (list "fit" x fit :line #t :symbol #t)))

; Fifty states, across, richest at the top; a log scale for prices since 1950
(define states (table-sort (census-profile creds "state:*") "median-household-income" #t))
(plot-chart (list (list "median income" (table-column states "name")
                        (table-column states "median-household-income") :bars #t))
            :horizontal #t :y-ticks 5 :y-format "${:,.0f}" :legend #f)
(define cpi (bls-series creds "cpi-nsa" :start-year 1950 :annual #t))
(plot-chart (list (list "CPI" (table-column cpi "date") (table-column cpi "cpi-nsa"))) :y-log #t)
```

#### `(plot-histogram data [options])`
How many values fall in each range ("bin") of values, drawn as a bar for
each bin. `data` is a vector or list of numbers, for one histogram. Or it
is a list of groups to compare, each a list (name values [series
options]); their bars share the bins, side by side, or stacked with
`:bars "stacked"`. Missing values are left out.

| Option | Default | What it does |
|---|---|---|
| `:bins` | chosen by numpy | How many bins, of equal width, from the smallest value to the largest. Or a list of the bins' edges: `(list 0 10 20 50)` is 0 to 10, 10 to 20, and 20 to 50. (Bars of unequal bins are as wide as the narrowest bin.) |
| `:percent` | `#f` | `#t` gives each bin's share of the group's values, in percent, in place of its count |
| `:x-min`, `:x-max` | the values' range | The range the bins cover. Values outside it aren't counted, though they still count toward `:percent`'s total. |

It takes every `plot-chart` chart option too, such as `:title`,
`:x-label`, `:x-format`, `:y-log`, `:horizontal`, and `:x-lines`. The
bars touch (`:bar-width` is 1), the legend is shown only when there are
groups, and the Y axis is labeled `count` or `percent`. Returns `'()`.

```lisp
(define counties (census-profile creds "county:*" :within "state:*"))
(plot-histogram (table-column counties "median-household-income") :bins 30
                :x-format "${:,.0f}" :x-lines (list (list 80000 "US median")))
(plot-histogram (list (list "2023" returns-2023) (list "2024" returns-2024))
                :bins (list -0.1 -0.05 0 0.05 0.1) :percent #t)
```

#### `(plot-panels panels [options])`
Several charts, one above another, sharing one X axis: a price over its
volume, or several economic series over the same years. `panels` is a
list with one entry for each panel, from the top. Each entry is a list
(series [options]), just as `plot-chart` takes them. A panel can have
anything a `plot-chart` can (its own `:title`, `:y-label`, `:y-log`,
`:secondary` series, `:y-lines`, `:notes`, ...), except what belongs to
the shared X axis or the whole figure. A panel's option given to
`plot-panels` is every panel's, unless a panel says otherwise:
`:legend #f` there means no panel has a legend. These are `plot-panels`'
own options:

| Option | Default | What it does |
|---|---|---|
| `:title` | none | The figure's title, above every panel |
| `:x-label` | none | The X axis's label, under the bottom panel |
| `:x-min`, `:x-max`, `:x-format` | | As for `plot-chart`, for every panel |
| `:x-lines`, `:shade` | none | As for `plot-chart`, drawn on every panel (a panel can add its own) |
| `:heights` | equal | The panels' heights, relative to one another: `(list 2 1)` makes the top panel twice as tall as the bottom one |
| `:width`, `:height` | 2.5 inches a panel, plus 1 | The figure's size, in inches |

The panels' X values must all be the same kind; for categories, every
panel has every panel's categories, in the same places. The X axis's
labels are shown once, under the bottom panel. Returns `'()`.

```lisp
(define t (bls-series creds '("cpi-nsa" "unemployment-rate" "nonfarm-payrolls") :start-year 2005))
(define dates (table-column t "date"))
(plot-panels (list (list (list (list "CPI" dates (table-column t "cpi-nsa"))) :y-log #t :title "Prices")
                   (list (list (list "unemployment" dates (table-column t "unemployment-rate") :fill #t))
                         :y-label "percent")
                   (list (list (list "payrolls" dates (table-column t "nonfarm-payrolls"))) :y-label "thousands"))
             :heights (list 2 1 1) :legend #f
             :shade (list (list (date 2007 12 1) (date 2009 6 30) "recession")
                          (list (date 2020 2 1) (date 2020 4 30))))
```

#### `(save-chart filename [width height dpi])`
Renders the most recently plotted chart to a standalone image file. Format
is inferred from `filename`'s extension (`.png`, `.pdf`, `.svg`, and
anything else matplotlib recognizes). `width`/`height` default to the
chart's own size (`plot-chart`'s `:width` and `:height`) or else `8.0`/
`6.0` (inches); give `'()` for either to keep its default while giving
`dpi`, which defaults to `150.0`. Needs matplotlib. Raises `LispError` if nothing
has been plotted yet this session, if matplotlib isn't installed, or on any
file-write failure. Returns `'()`.

```lisp
(plot-chart (list (list "squares" prices squares)))
(save-chart "chart.png")
(save-chart "chart.pdf" 10.0 7.5 300)   ; larger, higher-DPI PDF
```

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

### Maps

(In `lisp_maps.py`.) `census-shapes` gets places' outlines, and
`plot-map` draws maps of them:

- each place colored by a value (a *choropleth* map);
- a symbol on each place, sized by a value (a *proportional symbol* map);
- or both.

`plot-county-map` draws one or more lists of amounts by county, such as several banks' deposits.
For places outside the United States, `world-shapes` gets countries, provinces, and districts, and `world-lines` roads,
railroads, and rivers (in `lisp_world_maps.py`; see "The rest of the world" below). Any other shapefile can be a layer of a map,
and a map in a notebook can call your functions when a place is clicked: see "Maps of your own layers, and maps to click", below.

A map goes where every chart goes: inline in a notebook, or a one-line
summary at the console. `save-chart` saves it.

**The outlines** come from the Census Bureau's cartographic boundary
files (https://www.census.gov/geographies/mapping-files.html). These are
its boundaries simplified for maps and clipped to the shoreline. Each is a
zipped *shapefile*: a `.shp` file of outlines and a `.dbf` file of each
place's codes and name. `lisp_shapefiles.py` reads them itself, so no other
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

With `:insets #f`, Alaska, Hawaii, and Puerto Rico are instead drawn at the
scale of the rest, and where they are on the earth:

- The projection is the usual one for North America (Albers, with standard
  parallels 20° and 60° north), so areas compare truly everywhere, and
  Alaska is as big as it is: more than twice the size of Texas.
- The map reaches from the Aleutian Islands to Puerto Rico, so the
  contiguous states are smaller on it. A `clickable-map` can be zoomed.
- `plot-map`, `plot-county-map`, `plot-map-layers`, and `clickable-map` all
  have the option. It changes nothing on a map that has no insets anyway.

```lisp
(plot-map (census-shapes "state") :insets #f :names #t)
```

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
`census-shapes` is better: it has Alaska and Hawaii, in insets or (with `:insets #f`) where they are.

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
| `:color`, `:symbol` | The list's color and shape (any of `plot-chart`'s symbols: `"circle"`, `"square"`, `"thick-plus"`, ...). By default each list gets the next of 12 colors and 12 shapes. After 12 lists the shapes start over with different colors, so no two of the first 144 lists look the same. |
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
| `:insets` | `#f` draws Alaska, Hawaii, and Puerto Rico at the scale of the rest, and where they are on the earth (see above) |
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
| `:insets` | `#f` draws Alaska, Hawaii, and Puerto Rico at the scale of the rest, and where they are on the earth (see above) |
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

### Maps of your own layers, and maps to click

(In `lisp_shapefiles.py`, `lisp_map_layers.py`, and `lisp_map_classes.py`.) Most maps that cities, states, and federal agencies publish are
*shapefiles*. `read-shapefile` makes a table of any of them, and `map-layer` makes a layer of a map from any table with a
`shape` column: `read-shapefile`'s, `census-shapes`', `world-shapes`', or `world-lines`'. `clickable-map` draws the layers in a
notebook, and calls a function of yours when you click a place:

<!-- not run by the tests: it needs the Census's files, and a shapefile -->
```lisp
(define counties (census-shapes "county" :state "NY"))
(define stations (read-shapefile "stations.zip"))               ; or a web address, "https://..."

(clickable-map
  (list (map-layer counties
                   :fill "ALAND"                                                          ; colored by a column
                   :tooltip "NAME"                                                        ; shown when the mouse rests on one
                   :click (lambda (county) (format "You clicked {}" (row-ref county "NAME"))))
        (map-layer stations :color "crimson" :label "stations"
                   :tooltip (lambda (station) (format "{}\n{:,} riders" (row-ref station "name") (row-ref station "riders")))))
  :title "New York")
```

The first layer is at the bottom, and the map is fitted to it. Each layer is all places, all lines, or all points.

**What a click does.** The function gets the place's row of the table, so `row-ref` has everything that is known about it. Under
the map goes, until the next click:

- what the function displays (`display`, `display-table`, a chart);
- what it returns, if that is text or a widget. Anything else it returns is ignored.

So a function that returns a widget brings up a menu. `widget-menu` makes a little one: a heading, and a button for each choice, a
list of its label and a function of no arguments. What a choice displays or returns is shown under the buttons, in the same way:

<!-- not run by the tests: it goes with the map above -->
```lisp
(define (county-menu county)
  (widget-menu (row-ref county "NAME")
    (list "Land area" (lambda () (display (format "{:,.0f} square meters" (row-ref county "ALAND")))))
    (list "Its tracts" (lambda ()
                         (clickable-map (map-layer (table-where (census-shapes "tract" :state "NY")
                                                                "COUNTYFP" (row-ref county "COUNTYFP"))
                                                   :tooltip "NAME"))))))
(clickable-map (map-layer counties :tooltip "NAME" :click county-menu))
```

**Two kinds of tooltip.** `:tooltip` is a column's name or a function:

- **A column's** text is in the page from the start. It costs nothing to show, and is shown even while a cell is running. A place
  with no value has no tooltip, and numbers of the column that colors the places (`:fill`) are written in the layer's `:format`.
- **A function** is called, with the place's row, only when the mouse rests on a place, and returns the text (`\n` starts another
  line), or `'()` for none. So it can look something up, in a database say, for the one place you are interested in, and it
  always tells of things as they are now. It is called in the kernel, which does one thing at a time, so while a cell is running
  the tooltip has to wait.

**Coloring places by your own data.** Put the data in the table of places with `table-join`, and use `:fill`. The functions then
find the data in the row, too:

<!-- not run by the tests: it goes with the map above -->
```lisp
(define with-income (table-join counties income "GEOID" 'left))       ; 'left keeps the places that have no data
(clickable-map (map-layer with-income :fill "income" :format "${:,.0f}" :tooltip "income"))
```

**A color for each kind of place, or for classes of a number.** `:fill` draws a color bar for a column of numbers. For anything else
the legend, beside the map, lists what each color means:

- **Categories.** A column of words has a color for each of them: the bank that leads in a county, say. `:categories #t` does the same
  for numbers that are really names, such as districts. There are 18 colors; if there are more categories than that, the commonest have
  them, and the rest are gray, "other". To choose which are colored, in what order, and how, give a list: each is a value,
  `(value color)`, or `(value color "words for the legend")`.
- **Classes.** `:classes 5` puts numbers in five classes, with as many places in each (quantiles), or with `:class-method "equal"`,
  equally wide ones. The limits are rounded so that they can be read. To choose them, give a list of the limits between the classes:
  `'(50000 75000 100000)` makes four. A number that is just a limit is in the class above it.

Classes show differences that a color bar hides when a few places have far more than the rest. But with quantiles, two places with
different colors may have nearly the same number: look at the limits in the legend.

<!-- not run by the tests: it goes with the map above -->
```lisp
(clickable-map (map-layer with-income :fill "income" :classes 5 :colors "YlGnBu" :format "${:,.0f}" :tooltip "income"))
```

**Turning layers on and off.** `:checkboxes #t` puts a checkbox over a clickable map for each layer that has a `:label`. A layer with
`:shown #f` is off to begin with. The same part of the map stays in view, zoomed or not. A layer that is turned off is out of the
mouse's way, and out of the legend, so the map may grow into the room that its legend or color bar had.

**Streets.** They are a layer of lines, from a shapefile like any other, so they can be clicked and have tooltips, and are as sharp
as the rest at any zoom. The Census publishes every street of each county, in a file named for the year and the county's `GEOID` (New
York County, which is Manhattan, is 36061). `MTFCC` says what kind of road each is:

<!-- not run by the tests: it needs the Census's files -->
```lisp
(define streets (read-shapefile "https://www2.census.gov/geo/tiger/TIGER2025/ROADS/tl_2025_36061_roads.zip"))
(define tracts (table-where (census-shapes "tract" :state "NY") "COUNTYFP" "061"))

(clickable-map
  (list (map-layer tracts :label "tracts" :tooltip "NAME")
        (map-layer streets :label "streets" :tooltip "FULLNAME" :line-width 0.5
                   :fill "MTFCC" :fill-label "kind"
                   :categories '(("S1100" "crimson" "highways") ("S1200" "darkorange" "main roads") ("S1400" "gray" "streets"))))
  :checkboxes #t)
```

A big county has 50,000 streets or more. Such a map takes a few seconds to draw, and about half a second after each zoom. For a whole
state, the Census has a file of only the highways and main roads: `TIGER2025/PRISECROADS/tl_2025_36_prisecroads.zip` (36 is New York).

**Changing the map.** `(clickable-map-set! map layers)` draws other layers in the same widget, so a menu, or a slider beside the map,
can color it by something else. In an application (see "An application of your own" in the
[language manual](lisp_interpreter_reference.md#an-application-of-your-own)), call it from `app-watch!`.

**On a map of the whole country**, with Alaska, Hawaii, and Puerto Rico in its corners, what the other layers have in those places
is drawn in the corners, and what is in other countries is kept out of them. Lines are cut where they leave the country, and places
that are partly outside it aren't drawn. With `:insets #f` there are no corners, and everything is where it is on the earth, so a
layer of Canada or of Mexico fits beside the states:

<!-- not run by the tests: it needs the Census's files and Natural Earth's -->
```lisp
(clickable-map (list (map-layer (census-shapes "state") :tooltip "NAME")
                     (map-layer (world-shapes "admin0" :in "North America") :edge-color "gray"))
               :insets #f)
```

**Places of two countries.** Every layer goes through the same projection, so places from different sources fit together at the
border. The map shows only as much as the first layer needs, so use `:area "all"` to make room for both:

<!-- not run by the tests: it needs the Census's files and Natural Earth's -->
```lisp
(define texas (census-shapes "county" :state "TX"))
(define north (table-where (world-shapes "admin1" :in "Mexico") "NAME" '("Chihuahua" "Coahuila" "Nuevo León" "Tamaulipas")))
(clickable-map (list (map-layer texas :tooltip "NAMELSAD") (map-layer north :color "wheat" :tooltip "NAME"))
               :area "all" :cities 15)
```

(The first layer is the default because the others often reach much farther: the world's airports, say, on a map of New York. To fit
the map to some of the layers, give a list: `:area (list texas north)`.)

Two publishers' outlines of the same border are not quite the same: zoomed in, there are thin gaps and overlaps along it.

**Zooming and panning.**

| To | Do this |
|---|---|
| Zoom in or out | Press **+** or **−** beside the map; or pinch on a trackpad; or turn the mouse's wheel with Ctrl or Cmd held down. The last two keep what is under the mouse where it is. |
| Move the map | Drag it, once it is zoomed in |
| See all of it again | Press the little house |

The wheel alone scrolls the notebook, as it does everywhere else. The map is stretched at once, and a moment later it is drawn over
again, sharp, with names of places and cities that there was no room for before; symbols and lines stay the size they were. It is the
kernel that draws it, so while a cell is running the map can be zoomed and moved, but stays blurred until the cell is done. Places can
be clicked, and have their tooltips, at any zoom, up to 1,000 times.

What can be seen depends on the file: the whole country's counties are at the resolution `"20m"` unless you ask for more, and look
angular close up. Use `(census-shapes "county" :resolution "500k")` for a map to zoom far into. It takes a few seconds to draw.

The clicks, tooltips, and zooming come through small scripts that are shown with the map, so a page that was closed and opened again
shows the map, but needs its cell run again before it does anything.

#### `(read-shapefile source [:name n :cache-hours h])`
A shapefile as a table: a row for each place, line, or point, with the file's own columns, and its `shape`. `source` is

- a `.zip` file, as they usually come;
- a `.shp` file, with its `.dbf` (and `.prj`) beside it;
- or the web address of a zip file, which is downloaded, and kept for `:cache-hours` (24) before it is downloaded again.

If a zip file has several shapefiles, `:name` says which one; the error without it lists them.

**Coordinates.** Many are not in degrees but in feet or meters on a flat map, such as a State Plane or UTM zone: the `.prj` file says
which. They are turned into longitude and latitude, so that layers from different places fit together. It knows the Lambert conformal
conic, transverse Mercator, Albers, and Mercator projections, and the web's (Web Mercator), which are nearly all of those used in the
United States. For any other, the error names it: ask the publisher for the file in "WGS 84". The difference between NAD 83 and WGS 84,
a meter or two, is left alone; files in NAD 27, from before 1983, can be off by a hundred meters or so.

`plot-map` draws the places of any shapefile too. Its `:data` matches codes in a `GEOID` column, which another publisher's file may
not have: use `table-join` and `:fill` then.

#### `(shape-points shape)`
Every corner of a shape, as numbers. Each cell of a `shape` column, whether from `read-shapefile`, `census-shapes`, `world-shapes`, or
`world-lines`, holds all the corners that the file has for that place, though it prints only as `#<shape: 2 rings>`. This returns them
as a list of rings, each a list of points, `(longitude latitude)`:

| A shape of | Is |
|---|---|
| A place | A ring for each piece of it, and for each hole. A ring ends with the point that it starts with. The outside of a piece goes clockwise, and a hole counterclockwise, if the file keeps to the rules. |
| A line | A list for each of its parts, which aren't closed |
| A point | One list of one point; or of several, if they are one record of the file |

So a program can measure things. This finds the length of a street, or of a county's border, with its holes:

<!-- not run by the tests: it needs a shapefile of streets -->
```lisp
(define miles-per-degree 69.1)          ; of latitude; a degree of longitude is shorter, the farther from the equator it is

(define (miles-between a b)
  (let ((north (- (cadr b) (cadr a)))
        (east (* (- (car b) (car a)) (cos (* (cadr a) (/ pi 180))))))
    (* miles-per-degree (sqrt (+ (* north north) (* east east))))))

(define (miles-along line)
  (apply + (map miles-between line (cdr line))))          ; each point, with the one after it

(define (shape-miles shape)
  (apply + (map miles-along (shape-points shape))))

(shape-miles (row-ref (table-row streets 0) "shape"))
```

That is for points close together, as a street's are: it takes the earth between two of them to be flat.

#### `(map-layer table [options])`
| Option | What it does |
|---|---|
| `:click` | A function that is called with the row of the place that was clicked (on a `clickable-map`) |
| `:tooltip` | A column to show when the mouse rests on a place, or a function of its row that returns the text |
| `:color` | A color (`"steelblue"`, `"#b58863"`), `"none"`, or a function of a row that returns one (`'()` for none). By default the first layer's places are light gray, and those of a layer over it are outlines. |
| `:fill` | A column to color by: numbers, with a color bar, or words, with a color for each. `:colors`, `:log`, `:fill-min`, `:fill-max`, `:fill-label`, and `:format` are as for `plot-map`. |
| `:categories` | `#t` for a color for each value of `:fill`, though they are numbers; or a list of those to color: a value, `(value color)`, or `(value color words)` |
| `:classes` | How many classes to put the numbers of `:fill` in, each with a color; or a list of the limits between them |
| `:class-method` | How `:classes` finds the limits: `"quantiles"` (as many places in each), or `"equal"` (as wide) |
| `:colors` | With categories or classes, also a list of colors, `'("navy" "gold")` |
| `:edge-color`, `:edge-width` | The places' outlines, the width in points |
| `:line-width` | The lines' width, in points (1) |
| `:symbol`, `:symbol-size` | The symbols' shape (`"circle"`, `"triangle"`, `"star"`, ... as for `plot-chart`), and its width in points (6) |
| `:size` | A column that sizes the symbols: a symbol's area is in proportion to its value. `:symbol-size` is then the largest one's width (20). The legend shows what three of the sizes mean. |
| `:size-label`, `:size-format` | What the legend calls the sizes (the column's name), and a format for their values, such as `"${:,.0f}"` |
| `:size-max` | The value whose symbol is `:symbol-size` wide, instead of the largest in the table: give two layers the same one, and their symbols can be compared |
| `:symbol-color` | The color of the symbols on places (red), or a function of a row that returns one (`'()` for no symbol) |
| `:opacity` | From 0, which can't be seen, to 1, which is solid |
| `:names` | `#t` to write each one's `NAME` on the map, or another column. A name that would cover another is left out. |
| `:label` | The layer's name, for the legend and its checkbox |
| `:shown` | `#f` to leave the layer off the map, until its checkbox is checked. The map is fitted to it all the same. |

A layer with neither `:click` nor `:tooltip` isn't in the way of those under it.

**A symbol on each place.** On a layer of places, any of `:symbol`, `:symbol-size`, `:symbol-color`, and `:size` puts a symbol on the
middle of each one, as `plot-map` and `plot-county-map` do, over whatever colors it. A place with no value for `:size`, or 0 or less,
has none. To the mouse, a symbol is its place, even where it reaches over the next one. All the layers' symbols are drawn over all of
their areas and lines. This colors counties by one column, and sizes a circle on each by another:

<!-- not run by the tests: it goes with the map above -->
```lisp
(clickable-map (list (map-layer with-income :fill "income" :colors "YlGnBu" :size "deposits" :size-format "${:,.0f}"
                                            :tooltip "NAME" :click county-menu)
                     (map-layer (census-shapes "state"))))
```

For several lists of amounts, as `plot-county-map` has, give a layer for each, with the same `:size-max` and `:size-label`: the legend
then has the sizes once, in gray. A symbol covers as much whatever its shape is, so a square and a circle compare truly. The places of the later ones
are only outlines, and `:edge-width 0` leaves those out.

#### `(clickable-map layers [options])`
A widget with the map: the value of a cell shows it. `layers` is a list of layers, or just one; a table is a layer with no options.
`save-chart` saves the map as an image: the part of it that is seen, if it is zoomed in.

| Option | What it does |
|---|---|
| `:title`, `:legend` | The title, and `#f` for no legend or color bars |
| `:width`, `:height` | The map's size in inches. The default is 8 wide, and as tall as the map needs. |
| `:area` | What to fit the map to, instead of the first layer: `"all"` the layers, or a table of places, a layer, or a list of them, which needn't be on the map |
| `:cities` | `#t` or how many: name the major cities, as `plot-map` does. Zoomed in, that many are named in the part that is seen. |
| `:insets` | `#f` draws Alaska, Hawaii, and Puerto Rico at the scale of the rest, and where they are on the earth |
| `:checkboxes` | `#t` for a checkbox over the map for each layer that has a `:label`, which turns it on and off |
| `:output` | An Output widget for what the clicks display, instead of under the map |

#### `(clickable-map-set! map layers [options])`
Draws other layers in a widget that `clickable-map` made. Its options stay as they were, but for those given here. What is under the
map stays, and so does the zoom, unless the new map is fitted to other places. With `:checkboxes`, a layer whose `:label` was there
before stays on or off, as you left it.

#### `(plot-map-layers layers [options])`
The same map as an ordinary chart, which can't be clicked: inline in a notebook, or a summary at the console. The options are
`clickable-map`'s, without `:output` and `:checkboxes`.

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
