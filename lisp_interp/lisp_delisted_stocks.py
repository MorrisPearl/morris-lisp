"""The stocks that no longer trade, for screens of days in the past (company-screen-as-of, in lisp_company_screen_history.py), so that a test of a
way of choosing stocks counts the companies that failed or were bought, not just the survivors.

  (delisted-stocks-update creds path [:from date])

It finds them, and keeps them in a SQLite file (the one with the longer weekly prices, say: see "Screens of days in the past" in the library
manual):

  1. Who. Every company that filed a quarterly or annual report from :from (January 1, 2018) to now, by EDGAR's index of filings
     (lisp_sec.report_filing_days), but isn't in the SEC's list of companies whose stock trades today.
  2. Which had stock on an exchange. Financial Modeling Prep's profile of each, found by its SEC number: its ticker, its exchange, and
     whether it still trades. A company is kept if its stock was on the New York Stock Exchange, Nasdaq or the American Stock Exchange, no
     longer trades, and wasn't a shell (a blank-check company, which has no business until it buys one), an ETF or a fund. One whose old
     ticker has since been given to a stock in the database's list is left out, since their prices would be mixed.
  3. Its prices: FMP's daily closes from :from to its last day, as the close of each week (the table weekly_prices, as the updater keeps
     it). The prices stop at the stock's last day, or six months after the company's last report, if that is sooner: a ticker can be
     given to another company later.
  4. Its industry: the one the database's list (ticker_industry) gives most often to today's companies in the same FMP industry.
  5. How it ended, from the company's filings with the SEC (its 8-Ks of the year before and after its last day):
       "bankrupt"   it reported a bankruptcy (item 1.03): its shareholders are taken to have got nothing
       "bought"     it reported a change in control (item 5.01) and no bankruptcy: the buyer paid about its last price
       "other"      neither: it was dropped by the exchange, or went private, or stopped reporting. Such stocks have lost about 30% more after
                    their last price on an exchange, on average (Shumway, "The Delisting Bias in CRSP Data", 1997), so its value is 70% of it

The table delisted_stocks has, for each: ticker, cik, name, industry, fmp_industry, last_day, last_close, ended, and value_at_end (what a
holder got: 0, the last close, or 70% of it). delisted_asked has each SEC number looked at, and what became of it, so that a run that is stopped
carries on, and another later looks only at the companies new to the list.
"""

import datetime
import json
import sqlite3

import lisp_cloud_database
import lisp_fmp
import lisp_http
import lisp_sec
import lisp_sec_filings
from lisp_core import date_argument, keyword_options
from lisp_tables import table_from_tuples

EXCHANGES = {"NASDAQ", "NYSE", "AMEX"}
SHELL_INDUSTRIES = {"Shell Companies"}
DEFAULT_FROM = datetime.date(2018, 1, 1)
LONG_CACHE_HOURS = 24 * 90                      # what FMP and the SEC say of a company that no longer trades doesn't change
PRICES_AFTER_LAST_REPORT = datetime.timedelta(days=183)
ENDING_WINDOW = datetime.timedelta(days=365)    # the 8-Ks looked at: from a year before the last day to a year after
BANKRUPTCY_ITEM, CHANGE_IN_CONTROL_ITEM = "1.03", "5.01"
OTHER_ENDING_SHARE = 0.7                        # what an "other" ending is taken to leave of the last price
WEEKDAYS_TO_THE_CLOSE = 4

STOCKS_TABLE = """CREATE TABLE IF NOT EXISTS delisted_stocks (ticker TEXT PRIMARY KEY, cik INTEGER, name TEXT, industry TEXT, fmp_industry TEXT,
                  last_day TEXT, last_close REAL, ended TEXT, value_at_end REAL)"""
ASKED_TABLE = "CREATE TABLE IF NOT EXISTS delisted_asked (cik INTEGER PRIMARY KEY, note TEXT)"
PRICES_TABLE = "CREATE TABLE IF NOT EXISTS weekly_prices (ticker TEXT, period TEXT, close REAL, PRIMARY KEY (ticker, period))"
INDUSTRIES_SQL = """SELECT p.industry, t.industry FROM stock_profiles p JOIN ticker_industry t ON t.ticker = p.ticker
                     WHERE p.industry IS NOT NULL AND p.industry != ''"""


def day(text):
    return datetime.date.fromisoformat(str(text)[:len("YYYY-MM-DD")])


def monday_of(a_day):
    return a_day - datetime.timedelta(days=a_day.weekday())


def weekly_closes(daily):
    """{Monday: the close of the week's last trading day} from [(day, close)]."""
    weeks = {}
    for when, close in sorted(daily):
        weeks[monday_of(when)] = close
    return weeks


def industry_of_fmp_industry(rows):
    """{FMP industry: the database's industry most often given to companies in it} from [(FMP industry, the database's industry)]."""
    counts = {}
    for fmp_industry, industry in rows:
        counts.setdefault(fmp_industry, {}).setdefault(industry, 0)
        counts[fmp_industry][industry] += 1
    return {fmp_industry: max(sorted(found), key=lambda name: found[name]) for fmp_industry, found in counts.items()}


def ending(eight_ks, last_day):
    """How a stock ended ("bankrupt", "bought" or "other"), from its 8-Ks: [(the day filed, "1.03,3.03,...")]."""
    items = set()
    for filed, listed in eight_ks:
        if last_day - ENDING_WINDOW <= filed <= last_day + ENDING_WINDOW:
            items |= set(str(listed).split(","))
    if BANKRUPTCY_ITEM in items:
        return "bankrupt"
    if CHANGE_IN_CONTROL_ITEM in items:
        return "bought"
    return "other"


def value_at_end(ended, last_close):
    return {"bankrupt": 0.0, "bought": last_close}.get(ended, OTHER_ENDING_SHARE * last_close)


def eight_ks(credentials_path, cik, who):
    """The company's 8-Ks, from the SEC's list of its filings: [(the day filed, its items)]."""
    data = lisp_sec_filings.sec_download(lisp_sec_filings.SUBMISSIONS_URL % cik, credentials_path, LONG_CACHE_HOURS, who)
    recent = json.loads(lisp_http.as_text(data))["filings"]["recent"]
    return [(day(filed), items) for form, filed, items in zip(recent["form"], recent["filingDate"], recent["items"]) if form == "8-K"]


def profile(credentials_path, cik, who):
    """FMP's profile of the company with the SEC number, or None."""
    found = lisp_fmp.fmp_list(credentials_path, "/stable/profile-cik", {"cik": str(cik)}, who, cache_hours=LONG_CACHE_HOURS)
    return found[0] if found else None


def why_not(found, live_tickers):
    """Why a company's profile leaves it out, or "" if it doesn't."""
    if found is None or not found.get("symbol"):
        return "FMP has no stock for it"
    if found.get("isActivelyTrading"):
        return "it still trades"
    if found.get("exchange") not in EXCHANGES:
        return "not on an exchange: %s" % found.get("exchange")
    if found.get("isEtf") or found.get("isFund") or found.get("industry") in SHELL_INDUSTRIES:
        return "a shell, an ETF or a fund"
    if lisp_fmp.fmp_symbol(found["symbol"]).replace("-", ".") in live_tickers:
        return "its ticker is a stock's of today"
    return ""


def prices_of(credentials_path, symbol, start, end, who):
    """FMP's daily closes of the stock from start to end: [(day, close)]."""
    found = lisp_fmp.fmp_list(credentials_path, "/stable/historical-price-eod/light",
                              {"symbol": symbol, "from": start.isoformat(), "to": end.isoformat()}, who, cache_hours=LONG_CACHE_HOURS)
    return [(day(row["date"]), float(row["price"])) for row in found if row.get("date") and row.get("price")]


def delisted_stocks_update(credentials_path, path, *options):
    """(delisted-stocks-update creds path [:from date]) -- finds the stocks that no longer trade (companies that filed a quarterly or annual
    report since :from, January 1, 2018, whose stock was on an exchange and no longer trades), their weekly prices, industry, and how each
    ended (bankrupt, bought, or other), and keeps them in the SQLite file at path, in the tables delisted_stocks and weekly_prices; see
    lisp_delisted_stocks.py. company-screen-as-of then counts them, given the same file as :database. The first run takes an hour or more;
    one that is stopped carries on. Returns how many companies were looked at, by what became of them, as a table."""
    who = "delisted-stocks-update"
    given = keyword_options(options, ("from",), who)
    start = date_argument(given["from"], who, ":from") if "from" in given else DEFAULT_FROM
    today = datetime.date.today()
    cloud = lisp_cloud_database.database_from(credentials_path, who)
    industry_of = industry_of_fmp_industry(list(lisp_cloud_database.run(cloud, INDUSTRIES_SQL)))
    live_tickers = {str(row[0]) for row in lisp_cloud_database.run(cloud, "SELECT ticker FROM ticker_industry")}
    listed = lisp_sec.sec_download(lisp_sec.TICKERS_EXCHANGE_URL, credentials_path, who)
    listed_now = {int(row[0]) for row in listed["data"]}
    filings = lisp_sec.report_filing_days(credentials_path, start, today, who)
    connection = sqlite3.connect(str(path))
    try:
        for sql in (STOCKS_TABLE, ASKED_TABLE, PRICES_TABLE):
            connection.execute(sql)
        asked = {row[0] for row in connection.execute("SELECT cik FROM delisted_asked")}
        for cik in sorted(cik for cik in filings if cik not in listed_now and cik not in asked):
            note = look_at(credentials_path, connection, cik, filings[cik], start, industry_of, live_tickers, who)
            connection.execute("INSERT OR REPLACE INTO delisted_asked VALUES (?, ?)", (cik, note))
            connection.commit()
        rows = connection.execute("""SELECT CASE WHEN note LIKE 'not on an exchange%' THEN 'not on an exchange' ELSE note END AS what,
                                            COUNT(*) FROM delisted_asked GROUP BY what ORDER BY COUNT(*) DESC""").fetchall()
    finally:
        connection.close()
    return table_from_tuples(rows, ["what became of it", "companies"])


def look_at(credentials_path, connection, cik, report_days, start, industry_of, live_tickers, who):
    """Look at one company, keep it if it is a stock that no longer trades, and say what became of it."""
    found = profile(credentials_path, cik, who)
    reason = why_not(found, live_tickers)
    if reason:
        return reason
    symbol = found["symbol"]
    ticker = lisp_fmp.fmp_symbol(symbol).replace("-", ".")
    end = min(datetime.date.today(), max(report_days) + PRICES_AFTER_LAST_REPORT)
    daily = [(when, close) for when, close in prices_of(credentials_path, symbol, start, end, who) if close > 0]
    if not daily:
        return "FMP has no prices for it"
    last_day, last_close = max(daily)
    ended = ending(eight_ks(credentials_path, cik, who), last_day)
    industry = industry_of.get(found.get("industry"))
    if industry is None:
        return "no industry for its FMP industry"
    connection.execute("DELETE FROM weekly_prices WHERE ticker = ?", (ticker,))
    connection.executemany("INSERT INTO weekly_prices VALUES (?, ?, ?)",
                           [(ticker, week.isoformat(), close) for week, close in weekly_closes(daily).items()])
    connection.execute("INSERT OR REPLACE INTO delisted_stocks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (ticker, cik, found.get("companyName"), industry, found.get("industry"), last_day.isoformat(), last_close, ended,
                        value_at_end(ended, last_close)))
    return "kept: " + ended


BUILTINS = {
    "delisted-stocks-update": delisted_stocks_update,
}
