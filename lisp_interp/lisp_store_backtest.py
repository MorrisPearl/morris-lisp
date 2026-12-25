"""Where companies' stores are, over the years, and whether jobs, unemployment and house prices there foretell their sales, profits and share
prices, for the Lisp interpreter.

  (stores-database creds)                     the database on Cloudflare of companies' places by state, for sqlite-open
  (store-backtest creds [:stores s :database d :house-database h])
                                              for each signal and later result, how closely they go together
  (store-locations-update creds "stores.db")  read the 10-Ks that the database hasn't, of every consumer-facing company, for their tables of places by
                                              state (lisp_sec_locations.py), into a file, which cloudflare/schwab-updater/load-store-locations.py then
                                              adds to the database

The companies are those of INDUSTRIES (businesses that sell where they are), now listed or since delisted (the screen backtest's dead stocks, which
reach back to 2019, so earlier years have mostly survivors). For each year t, a company's weights are the counts by state of its latest 10-K filed by
December 31 of t (no older than two years), and the signals are as known then (as in lisp_bank_backtest.py). The results come after: in the fiscal
year ending in t+1 (April t+1 to March t+2), revenue growth and the changes in operating margin and return on assets (from the SEC's XBRL, so from
about 2009); and the share price's change over the calendar year t+1 (without dividends).

A company is compared with the others of its industry in the same year (industries with fewer than SMALLEST_GROUP companies are compared with all),
so neither the country's ups and downs nor an industry's drive the findings.
"""

import concurrent.futures
import datetime
import json
import multiprocessing
import sqlite3
import time

import numpy

import lisp_bank_backtest
import lisp_cloud_database
import lisp_company_screen
import lisp_fmp
import lisp_house_prices
import lisp_local_economy
import lisp_sec
import lisp_sec_locations
from lisp_bank_backtest import HOUSE_MONTH, JOBS_MONTH, LABOR_MONTH, SIGNALS, Finding, Panel, by_area, rounded, weighted_signals
from lisp_core import LispError, LispString, keyword_options
from lisp_house_prices import MONTHS_PER_YEAR, months_before, rows_of
from lisp_local_economy import AVERAGE_MONTHS, changes_of
from lisp_tables import table_from_tuples

DATABASE_NAME = "stores"            # what the Worker calls the database (src/api.js there)
INDUSTRIES = ("Restaurants", "Specialty Retail", "Apparel - Retail", "Grocery Stores", "Department Stores", "Discount Stores", "Home Improvement",
              "Auto - Dealerships", "Gambling, Resorts & Casinos", "Medical - Care Facilities", "Education & Training Services", "Leisure",
              "Residential Construction", "Waste Management", "Rental & Leasing Services", "Travel Lodging", "Personal Products & Services",
              "Entertainment", "REIT - Industrial", "REIT - Specialty", "REIT - Residential", "Regulated Electric", "Regulated Gas", "Regulated Water")
PROCESSES = 4                       # reading filings at once, each pausing this long before a request: at most 2 a second, well under
PAUSE_SECONDS = 2.0                 # the SEC's 10 (it blocks for going over, and counts other programs' requests too)
TRIES = 3
FIRST_FILING_YEAR = 2005
FIRST_SIGNAL_YEAR = 2008            # results come from XBRL, which starts about 2009
OLDEST_WEIGHTS_DAYS = 730
SMALLEST_STATE_COUNT = 5            # a company with places in fewer states than this is left out, unless its table adds up
SMALLEST_GROUP = 5                  # companies of an industry in a year compared among themselves
MINIMUM_COMPANIES = 40              # a year with fewer companies that have both a signal and a result is left out
FISCAL_YEAR_END_SHIFT = 90          # days: a fiscal year ending by March is the year before's
PRICE_SLACK_DAYS = 15
CONTROLS = ("revenue growth now", "operating margin now", "price change now")
RESULTS = ("revenue growth next year %", "operating margin change next year", "return on assets change next year", "share price change next year %")
PERCENT = 100.0


# ---------------------------------------------------------------------------
# The database
# ---------------------------------------------------------------------------

def stores_database(credentials_path, who, given=None):
    """The database of companies' places by state: the one given (a file's path, or a database on Cloudflare), or the one on Cloudflare that the
    credentials file names."""
    if given is not None:
        return given if isinstance(given, lisp_cloud_database.LispCloudDatabase) else str(given)
    market = lisp_cloud_database.database_from(credentials_path, who)
    return lisp_cloud_database.LispCloudDatabase(market.url, market.key, DATABASE_NAME)


def stores_database_fn(credentials_path):
    """(stores-database creds) -- the database on Cloudflare of how many stores (restaurants, hospitals, warehouses ...) companies have in each state, as
    their 10-Ks since 2005 say, to look at with sqlite-open: the tables companies (cik, ticker, name, industry, delisted) and filings (cik, filed,
    report_date, url, kind, counts, checked, states, note). store-backtest reads it by itself."""
    return stores_database(credentials_path, "stores-database")


# ---------------------------------------------------------------------------
# Reading the filings
# ---------------------------------------------------------------------------

# (The tables of the file, which are those of the database: cloudflare/schwab-updater/stores-schema.sql says what the columns are.)
SCHEMA = ("CREATE TABLE IF NOT EXISTS companies (cik INTEGER PRIMARY KEY, ticker TEXT, name TEXT, industry TEXT, delisted INTEGER)",
          "CREATE TABLE IF NOT EXISTS filings (cik INTEGER, filed TEXT, report_date TEXT, url TEXT PRIMARY KEY, kind TEXT, counts TEXT, "
          "checked INTEGER, states TEXT, note TEXT)")


def universe(credentials_path, who):
    """{cik: (ticker, name, industry, delisted)} of the companies of INDUSTRIES, from the latest saved company screen and the delisted stocks."""
    marks = ", ".join("?" * len(INDUSTRIES))
    screens = lisp_company_screen.screens_database(credentials_path)
    latest = rows_of(screens, who, "SELECT MAX(name) AS latest FROM sqlite_master WHERE type = 'table' AND name LIKE 'screen %'")[0][0]
    if latest is None:
        raise LispError("%s: no company screen has been saved on Cloudflare yet (its Worker saves one a month)" % who)
    listed = lisp_sec.sec_download(lisp_sec.TICKERS_URL, credentials_path, who)
    ciks = {entry["ticker"].upper(): int(entry["cik_str"]) for entry in listed.values()}
    found = {}
    for ticker, name, industry in rows_of(screens, who, 'SELECT ticker, name, "FMP industry" FROM "%s" WHERE "FMP industry" IN (%s)' % (latest, marks),
                                          INDUSTRIES):
        cik = ciks.get(ticker.upper().replace(".", "-"))
        if cik and cik not in found:
            found[cik] = (ticker, name, industry, 0)
    dead = rows_of(lisp_cloud_database.database_from(credentials_path, who), who,
                   "SELECT ticker, cik, name, fmp_industry FROM delisted_stocks WHERE fmp_industry IN (%s)" % marks, INDUSTRIES)
    for ticker, cik, name, industry in dead:
        found.setdefault(cik, (ticker, name, industry, 1))
    return found


def read_filing(job):
    """(Run in a process of its own.) The filing of a job (cik, filed, report date, url, agent) and what it says: a row of the table filings."""
    cik, filed, report_date, url, agent = job
    try:
        found = lisp_sec_locations.locations_in(lisp_sec_locations.fetch(url, agent, PAUSE_SECONDS, TRIES))
    except Exception as problem:                # (one filing that can't be read must not stop the rest; it is tried again next time)
        return (cik, filed, report_date, url, None, None, None, None, str(problem)[:200])
    if found is None:
        return (cik, filed, report_date, url, None, None, None, None, "")
    return (cik, filed, report_date, url, found.kind, found.counts, found.checked, json.dumps(found.states), "")


def store_locations_update(credentials_path, path):
    """(store-locations-update creds path) -- read the 10-Ks since 2005 of every company of the consumer-facing industries for their places by state,
    but for those that the database on Cloudflare has already, into a file (path). Then `python3 load-store-locations.py path`, in
    cloudflare/schwab-updater, adds what is in the file to the database. If it is stopped, it goes on from there the next time it is given the same
    file. Returns the number of filings read."""
    who = "store-locations-update"
    already = "SELECT url FROM filings WHERE note = ''"
    have = {url for url, in rows_of(stores_database(credentials_path, who), who, already)}
    database = sqlite3.connect(str(path))
    for statement in SCHEMA:
        database.execute(statement)
    have.update(url for url, in database.execute(already))
    companies = universe(credentials_path, who)
    database.executemany("INSERT OR REPLACE INTO companies VALUES (?, ?, ?, ?, ?)", [(cik, *about) for cik, about in companies.items()])
    database.commit()
    agent = lisp_sec.user_agent(credentials_path, who)
    jobs = []
    for cik, about in companies.items():
        try:
            jobs += [(cik, filed, report, url, agent)
                     for filed, report, url in lisp_sec_locations.ten_ks(credentials_path, cik, FIRST_FILING_YEAR, who) if url not in have]
        except LispError as problem:
            print("%s: no list of filings for %s: %s" % (who, about[0], problem))
    print("%s: %d companies, %d filings to read" % (who, len(companies), len(jobs)), flush=True)
    context = multiprocessing.get_context("spawn")
    with concurrent.futures.ProcessPoolExecutor(PROCESSES, mp_context=context) as pool:
        for number, row in enumerate(pool.map(read_filing, jobs), 1):
            database.execute("INSERT OR REPLACE INTO filings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", row)
            if number % 100 == 0:
                database.commit()
                print("%s: %d read" % (who, number), flush=True)
    database.commit()
    database.close()
    return len(jobs)


# ---------------------------------------------------------------------------
# The panel: a row for each company and year
# ---------------------------------------------------------------------------

def usable_weights(database, who):
    """{cik: [(filed date, {state: count}), ...] oldest first} of the filings whose table can be trusted: it names what it counts, does not fail to
    add up, and has SMALLEST_STATE_COUNT states or adds up."""
    found = {}
    sql = "SELECT cik, filed, counts, checked, states FROM filings WHERE states IS NOT NULL ORDER BY filed, url"
    for cik, filed, counts, checked, states in rows_of(database, who, sql):
        states = json.loads(states)
        if counts and checked != 0 and (checked == 1 or len(states) >= SMALLEST_STATE_COUNT):
            found.setdefault(cik, []).append((datetime.date.fromisoformat(filed), states))
    return found


def weights_at(filings, day):
    """The counts of the latest filing by day, if not older than OLDEST_WEIGHTS_DAYS; else None."""
    known = [(filed, states) for filed, states in filings if filed <= day]
    if known and (day - known[-1][0]).days <= OLDEST_WEIGHTS_DAYS:
        return known[-1][1]
    return None


class StateSignals:
    """The signals of each state for each year: of(year) = {abbreviation: {signal: value}}."""

    def __init__(self, economy, housing, years, who):
        jobs_months, labor_months, house_months = set(), set(), set()
        for year in years:
            for back in (0,) + lisp_local_economy.YEARS:
                jobs_months.add("%d-%s" % (year - back, JOBS_MONTH))
                house_months.add("%d-%s" % (year - back, HOUSE_MONTH))
                labor_months.update("%d-%02d" % (year - back, int(LABOR_MONTH) - i) for i in range(AVERAGE_MONTHS))
        months = lisp_bank_backtest.Places.months
        self.jobs = by_area(months(economy, who, "SELECT area, month, jobs FROM jobs WHERE month IN (%s)", jobs_months))
        self.labor = by_area(months(economy, who, "SELECT area, month, employed, unemployed FROM labor WHERE month IN (%s)", labor_months))
        self.areas = {state: area for area, state in rows_of(economy, who, "SELECT area, state FROM places WHERE level = 'state'")}
        self.houses = by_area(months(housing, who, "SELECT p.state, h.month, h.value FROM places p JOIN house_prices h ON h.place_id = p.place_id "
                                                   "WHERE p.level = 'state' AND h.month IN (%s)", house_months))

    def of(self, year):
        labor_months = ["%d-%02d" % (year, int(LABOR_MONTH) - i) for i in range(AVERAGE_MONTHS)]
        latest = "%d-%s" % (year, HOUSE_MONTH)
        found = {}
        for state, area in self.areas.items():
            changes = changes_of(self.jobs.get(area, {}), self.labor.get(area, {}), "%d-%s" % (year, JOBS_MONTH), labor_months)
            values = {"job growth 1yr": changes.jobs.get(1), "job growth 3yr": changes.jobs.get(3),
                      "employment growth 1yr": changes.employment.get(1), "employment growth 3yr": changes.employment.get(3),
                      "unemployment rate": changes.rate, "unemployment change 1yr": changes.rate_change}
            house = self.houses.get(state, {})
            for years in (1, 3):
                earlier = months_before(latest, years * MONTHS_PER_YEAR)
                values["house prices %dyr" % years] = (PERCENT * (house[latest] / house[earlier] - 1)
                                                       if house.get(latest) and house.get(earlier) else None)
            found[state] = values
        return found


def calendar_year_of(end):
    """The year a fiscal year ending on this day belongs to: one ending by March is the year before's."""
    return (end - datetime.timedelta(days=FISCAL_YEAR_END_SHIFT)).year


def fundamentals(credentials_path, cik, who):
    """{year: (revenue, operating margin, return on assets)} of a company's fiscal years, from the SEC's facts ({} if it has none)."""
    try:
        facts = lisp_sec.company_facts(credentials_path, cik, who)
        periods = lisp_sec.fiscal_years(facts)
        values = {item[0]: amounts for item, amounts, unit, sources in lisp_sec.line_item_values(facts, periods)}
    except LispError:
        return {}
    found = {}
    for index, period in enumerate(periods):
        revenue, operating, income, assets = (values.get(key, [None] * len(periods))[index]
                                              for key in ("revenue", "operating-income", "net-income", "total-assets"))
        found[calendar_year_of(period.end)] = (revenue if revenue and revenue > 0 else None,
                                               operating / revenue if operating is not None and revenue and revenue > 0 else None,
                                               income / assets if income is not None and assets else None)
    return found


def closes_by_date(credentials_path, ticker, delisted, who):
    """{date: close} of a stock's prices: the dead stocks' weekly closes on Cloudflare, or FMP's daily ones ({} if there are none)."""
    if delisted:
        rows = rows_of(lisp_cloud_database.database_from(credentials_path, who), who, "SELECT period, close FROM weekly_prices WHERE ticker = ?", [ticker])
        return {datetime.date.fromisoformat(period): close for period, close in rows if close}
    try:
        records = lisp_fmp.fmp_list(credentials_path, "/stable/historical-price-eod/light",
                                    {"symbol": lisp_fmp.fmp_symbol(ticker), "from": "%d-12-01" % (FIRST_SIGNAL_YEAR - 2)}, who)
    except LispError:
        return {}
    return {datetime.date.fromisoformat(r["date"]): r.get("price", r.get("close")) for r in records if r.get("price", r.get("close"))}


def close_at_end_of(closes, year):
    """The last close in the PRICE_SLACK_DAYS up to December 31 of a year, or None."""
    end = datetime.date(year, 12, 31)
    days = [day for day in closes if 0 <= (end - day).days <= PRICE_SLACK_DAYS]
    return closes[max(days)] if days else None


def outcomes(year, years, closes):
    """{control or result: value} of a company for signal year t, from its fundamentals and prices."""
    before, now, after = (years.get(y, (None, None, None)) for y in (year - 1, year, year + 1))

    def growth(new, old):
        return PERCENT * (new / old - 1) if new and old else None

    def change(new, old):
        return PERCENT * (new - old) if new is not None and old is not None else None

    last, this, following = (close_at_end_of(closes, y) for y in (year - 1, year, year + 1))
    return {"revenue growth now": growth(now[0], before[0]), "operating margin now": None if now[1] is None else PERCENT * now[1],
            "price change now": growth(this, last), "revenue growth next year %": growth(after[0], now[0]),
            "operating margin change next year": change(after[1], now[1]), "return on assets change next year": change(after[2], now[2]),
            "share price change next year %": growth(following, this)}


class CompanyPanel(Panel):
    """A Panel with each row's company and industry."""

    def __init__(self, years, ciks, industries, values):
        super().__init__(years, ciks, [1.0] * len(years), values)
        self.industries = numpy.array(industries)

    def within_industry(self):
        """The same, each value less the average of its industry in its year (of the year, for small industries)."""
        values = {}
        for name, column in self.values.items():
            column = column.copy()
            for year in numpy.unique(self.years):
                of_year = self.years == year
                adjusted = column[of_year] - numpy.nanmean(column[of_year]) if numpy.any(~numpy.isnan(column[of_year])) else column[of_year]
                industries = self.industries[of_year]
                for industry in numpy.unique(industries):
                    group = industries == industry
                    known = column[of_year][group]
                    if numpy.sum(~numpy.isnan(known)) >= SMALLEST_GROUP:
                        adjusted[group] = known - numpy.nanmean(known)
                column[of_year] = adjusted
            values[name] = column
        return CompanyPanel(list(self.years), list(self.certs), list(self.industries), values)


def build_panel(credentials_path, stores, economy, housing, who):
    companies = {cik: (ticker, industry, delisted) for cik, ticker, industry, delisted
                 in rows_of(stores, who, "SELECT cik, ticker, industry, delisted FROM companies")}
    weights = usable_weights(stores, who)
    last_year = datetime.date.today().year - 1
    years = list(range(FIRST_SIGNAL_YEAR, last_year + 1))
    signals = StateSignals(economy, housing, years, who)
    states_by_year = {year: signals.of(year) for year in years}
    print("%s: getting the sales, profits and share prices of %d companies" % (who, len(weights)), flush=True)

    def company(cik):
        ticker, _, delisted = companies[cik]
        time.sleep(lisp_sec_locations.SECONDS_BETWEEN_REQUESTS)
        return cik, fundamentals(credentials_path, cik, who), closes_by_date(credentials_path, ticker, delisted, who)

    names = SIGNALS + CONTROLS + RESULTS
    row_years, ciks, industries, values = [], [], [], {name: [] for name in names}
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        for cik, company_years, closes in pool.map(company, sorted(weights)):
            for year in years:
                counts = weights_at(weights[cik], datetime.date(year, 12, 31))
                if counts is None:
                    continue
                row = weighted_signals(counts, states_by_year[year])
                row.update(outcomes(year, company_years, closes))
                row_years.append(year)
                ciks.append(cik)
                industries.append(companies[cik][1])
                for name in names:
                    values[name].append(row[name])
    if not row_years:
        raise LispError("%s: no company has a usable table" % who)
    return CompanyPanel(row_years, ciks, industries, values)


# ---------------------------------------------------------------------------
# The builtin
# ---------------------------------------------------------------------------

BACKTEST_COLUMNS = ["signal", "result", "years", "companies a year", "rank correlation", "t", "effect", "effect t", "top less bottom fifth",
                    "top less bottom t", "correlation, all years"]


def findings(panel):
    rows = []
    for signal in SIGNALS:
        for result in RESULTS:
            f = Finding(panel, signal, result, 1, controls=CONTROLS, minimum=MINIMUM_COMPANIES)
            rows.append((LispString(signal), LispString(result), f.years, f.banks, rounded(f.rank, 3), rounded(f.rank_t, 2), rounded(f.effect, 4),
                         rounded(f.effect_t, 2), rounded(f.spread, 4), rounded(f.spread_t, 2), rounded(f.pooled, 3)))
    return rows


def store_backtest(credentials_path, *options):
    """(store-backtest creds [:stores s :database d :house-database h]) -- do jobs, unemployment and house prices where a company's stores are
    foretell its sales, profits and share price over the next year? A table as bank-economy-backtest's: signal, result, years, companies a year,
    rank correlation and t, effect of one standard deviation (holding fixed its revenue growth, operating margin and price change now) and t, top
    fifth less bottom fifth and t, correlation over all years. Each company is compared with its industry's others in the same year. It
    reads (stores-database creds) for where the stores are, or the file or database s."""
    who = "store-backtest"
    given = keyword_options(options, ("stores", "database", "house-database"), who)
    stores = stores_database(credentials_path, who, given.get("stores"))
    economy = lisp_local_economy.economy_database(credentials_path, who, given.get("database"))
    housing = lisp_house_prices.housing_database(credentials_path, who, given.get("house-database"))
    panel = build_panel(credentials_path, stores, economy, housing, who)
    return table_from_tuples(findings(panel.within_industry()), BACKTEST_COLUMNS)


BUILTINS = {
    "stores-database": stores_database_fn,
    "store-locations-update": store_locations_update,
    "store-backtest": store_backtest,
}
