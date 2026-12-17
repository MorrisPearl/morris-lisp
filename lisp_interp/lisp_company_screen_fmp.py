"""What Financial Modeling Prep (FMP) says of each stock, as the database has it, for company-screen (lisp_company_screen.py).

The updater on Cloudflare (cloudflare/schwab-updater/src/fmp.js) asks FMP about a share of the stocks each day, so that each is asked every 28
days, and keeps the answers in the database's tables:

  fmp_asked           the day each stock was last asked about
  analyst_estimates   each time a stock is asked, its estimates for each fiscal year not over: how many analysts made them (eps_analysts), and
                      their average estimate of earnings per share (eps_average)
  analyst_ratings     each time, the firms that rated it in the year before, by their latest rating: buy, hold, sell
  price_targets       each time, the analysts' price targets: consensus (their average), median, high, low
  price_target_summaries  each time, how many targets were set in the last quarter and the last year, and the average of each
  earnings_reports    each earnings report, past and to come: the earnings per share reported and what was estimated
  balance_sheets      the latest quarter's balance sheet: its currency, total debt, and the lease obligations FMP counts in it, among others
  stock_profiles      the company's sector and industry, as FMP has them

fmp_facts reads them into a StockFacts for each stock. A database without the tables (the Mac's own, or one the updater hasn't filled yet) has
none, and company-screen's columns of them are empty.
"""

import datetime
import sqlite3

import lisp_cloud_database
import lisp_fmp
from lisp_cloud_database import LispCloudDatabase
from lisp_core import LispError

NEXT_YEAR_AT_LEAST = datetime.timedelta(days=182)   # "next year" is the first fiscal year that ends at least this long from today
REPORTS_FOR_BEATS = 4                               # "beat estimates" is of this many of the latest reports
DEBT_AT_MOST_OLD = datetime.timedelta(days=365)     # a balance sheet older than this isn't used for debt
DOLLARS = "USD"

# Each query is of what was got the last time the stock was asked about (fmp_asked), or of each stock's latest balance sheet, or its reports.
ESTIMATES_SQL = """
    SELECT a.ticker, e.fiscal_year_end, e.eps_analysts, e.eps_average
      FROM fmp_asked a LEFT JOIN analyst_estimates e ON e.ticker = a.ticker AND e.asked = a.asked"""
RATINGS_SQL = """
    SELECT r.ticker, r.buy, r.hold, r.sell FROM fmp_asked a JOIN analyst_ratings r ON r.ticker = a.ticker AND r.asked = a.asked"""
TARGETS_SQL = """
    SELECT t.ticker, t.consensus FROM fmp_asked a JOIN price_targets t ON t.ticker = a.ticker AND t.asked = a.asked"""
TARGET_SUMMARIES_SQL = """
    SELECT s.ticker, s.last_quarter_count, s.last_quarter_average, s.last_year_count, s.last_year_average
      FROM fmp_asked a JOIN price_target_summaries s ON s.ticker = a.ticker AND s.asked = a.asked"""
CONSENSUS = "consensus (all ages)"     # where the targets are from, for a stock last asked about before the summaries were
EARNINGS_SQL = """
    SELECT ticker, date, eps_actual, eps_estimated FROM earnings_reports WHERE date >= ? ORDER BY ticker, date"""
DEBT_SQL = """
    SELECT b.ticker, b.date, b.reported_currency, b.total_debt - COALESCE(b.lease_obligations, 0)
      FROM balance_sheets b WHERE b.date = (SELECT MAX(date) FROM balance_sheets WHERE ticker = b.ticker)"""
PROFILES_SQL = """
    SELECT ticker, sector, industry FROM stock_profiles"""
EARNINGS_READ = datetime.timedelta(days=2 * 365)       # the reports of the last two years are read


class StockFacts:
    """What FMP says of one stock, as company-screen uses it (None for what it hasn't):
      analysts       how many analysts estimate its earnings for next year (0 if none does)
      estimate       their average estimate of next year's earnings per share
      buying_share   the part of the firms that rated it in the last year who rate it a buy
      target         the average of the price targets analysts set most recently: in the last quarter, or if none were, in the last year
                     (lisp_fmp.recent_target); None if none was set in the last year. A stock last asked about before the updater asked
                     for the summaries has FMP's consensus, of targets of all ages, until it is asked again (within 28 days).
      target_count   how many targets that is of (None for the consensus)
      target_from    "last quarter", "last year", or CONSENSUS
      next_earnings  the day of its next earnings report
      last_earnings  the day of its latest one
      beats          of its last REPORTS_FOR_BEATS reports, how many beat the estimate of earnings per share
      debt, debt_on  its debt (in dollars) at the end of its latest quarter, and that day: FMP's total debt less the leases FMP counts in it (as
                     the SEC's debt lines and Schwab's estimate leave them out)
      currency       the currency the company reports in, as its balance sheet says ("USD"), or None: analysts estimate its earnings in that, even
                     when the stock trades in dollars
      sector, industry  as FMP has them"""

    def __init__(self):
        self.analysts, self.estimate = 0, None
        self.buying_share = self.target = self.target_count = self.target_from = self.beats = None
        self.next_earnings = self.last_earnings = self.currency = None
        self.debt = self.debt_on = None
        self.sector = self.industry = None


def day(text):
    return datetime.date.fromisoformat(str(text)[:len("YYYY-MM-DD")])


def rows_of(database, sql, parameters, who):
    """The rows a query finds in the database (a file's path, or the database on Cloudflare); none if a table isn't there."""
    if isinstance(database, LispCloudDatabase):
        try:
            return list(lisp_cloud_database.run(database, sql, parameters))
        except LispError as problem:
            if "no such table" in str(problem):
                return []
            raise
    try:
        connection = sqlite3.connect("file:%s?mode=ro" % database, uri=True)
    except sqlite3.Error as problem:
        raise LispError("%s: can't open %s: %s" % (who, database, problem))
    try:
        return connection.execute(sql, parameters).fetchall()
    except sqlite3.OperationalError:
        return []                           # (the database hasn't the table)
    finally:
        connection.close()


def next_years_estimate(years, today):
    """(analysts, average estimate) of "next year", the first fiscal year that ends NEXT_YEAR_AT_LEAST after today (or, if none is that far
    off, the last there is), from (year end, analysts, estimate) of each year; (0, None) if there are none."""
    years = sorted(years)
    later = [year for year in years if year[0] >= today + NEXT_YEAR_AT_LEAST]
    chosen = later[0] if later else (years[-1] if years else None)
    if chosen is None:
        return 0, None
    return (int(chosen[1]) if chosen[1] is not None else 0), (float(chosen[2]) if chosen[2] is not None else None)


def earnings_facts(reports, today):
    """(the day of the next report, the day of the latest, how many of the last REPORTS_FOR_BEATS beat the estimate) from (day, eps reported,
    eps estimated) of each report, oldest first. The next report is the first not before today, and the latest the one before it (which FMP
    may not have the numbers of yet); beats is None with fewer reports than that."""
    coming = [report[0] for report in reports if report[0] >= today]
    past = [report[0] for report in reports if report[0] < today]
    reported = [report for report in reports if report[0] < today and report[1] is not None and report[2] is not None]
    last = reported[-REPORTS_FOR_BEATS:]
    beats = sum(1 for _, actual, estimate in last if actual > estimate) if len(last) == REPORTS_FOR_BEATS else None
    return (coming[0] if coming else None), (past[-1] if past else None), beats


def fmp_facts(database, today, who):
    """{ticker: StockFacts} for each stock FMP has been asked about, from the database; {} if it hasn't the tables."""
    facts = {}

    def of(ticker):
        return facts.setdefault(str(ticker), StockFacts())

    years = {}
    for ticker, year_end, analysts, estimate in rows_of(database, ESTIMATES_SQL, (), who):
        found = years.setdefault(str(ticker), [])
        of(ticker)
        if year_end is not None:
            found.append((day(year_end), analysts, estimate))
    for ticker, found in years.items():
        facts[ticker].analysts, facts[ticker].estimate = next_years_estimate(found, today)
    for ticker, buy, hold, sell in rows_of(database, RATINGS_SQL, (), who):
        rated = (buy or 0) + (hold or 0) + (sell or 0)
        of(ticker).buying_share = (buy or 0) / rated if rated else None
    for ticker, consensus in rows_of(database, TARGETS_SQL, (), who):
        if consensus is not None:
            of(ticker).target, of(ticker).target_from = float(consensus), CONSENSUS
    for ticker, quarter_count, quarter_average, year_count, year_average in rows_of(database, TARGET_SUMMARIES_SQL, (), who):
        recent = lisp_fmp.recent_target(quarter_count, quarter_average, year_count, year_average)
        stock = of(ticker)
        if recent is None:
            stock.target = stock.target_from = None
        else:
            stock.target, stock.target_count, stock.target_from = recent.average, recent.count, recent.period
    since = today - EARNINGS_READ
    reports = {}
    for ticker, report_day, actual, estimate in rows_of(database, EARNINGS_SQL, (since.isoformat(),), who):
        reports.setdefault(str(ticker), []).append((day(report_day), actual, estimate))
    for ticker, found in reports.items():
        stock = of(ticker)
        stock.next_earnings, stock.last_earnings, stock.beats = earnings_facts(found, today)
    for ticker, sheet_day, currency, debt in rows_of(database, DEBT_SQL, (), who):
        of(ticker).currency = currency
        if currency == DOLLARS and debt is not None and today - day(sheet_day) <= DEBT_AT_MOST_OLD:
            of(ticker).debt, of(ticker).debt_on = float(debt), day(sheet_day)
    for ticker, sector, industry in rows_of(database, PROFILES_SQL, (), who):
        of(ticker).sector, of(ticker).industry = sector, industry
    return facts
