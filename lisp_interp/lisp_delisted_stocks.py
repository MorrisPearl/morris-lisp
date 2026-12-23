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
     FMP has no profile of many companies that stopped trading before 2021 (Celgene, Allergan, Tiffany). For those, the ticker and exchange
     are read from the cover of one of the company's last reports, as the SEC shows it (R1.htm: since 2019 the cover's ticker and exchange
     are tagged, and many companies tagged the ticker before), and the industry is worked out from the SEC's industry code (SIC), below.
  3. Its prices: FMP's daily closes from :from to its last day, as the close of each week (the table weekly_prices, as the updater keeps
     it). The prices stop at the stock's last day, or six months after the company's last report, if that is sooner: a ticker can be
     given to another company later. (A foreign company reports once a year, so its stock may trade for longer after its last report:
     if its exchange gave notice later than those six months that it was taking the stock off its list, the prices go on to that day.)
  4. Its industry: the one the database's list (ticker_industry) gives most often to today's companies in the same FMP industry. For a
     company FMP has no profile of, the one most often given to the companies with the same SIC code that FMP has (or, failing that, the
     same first two digits of it).
  5. How it ended, from the filings with the SEC of the year before and after its last day. The first of these that fits:
       "bankrupt"   the company reported a bankruptcy (an 8-K's item 1.03): its shareholders are taken to have got nothing
       "bought"     it reported a change in control (item 5.01); or its exchange's notice that it was taking the stock off its list (Form
                    25-NSE) is under the rule for shares that have been exchanged for cash or for other shares (12d2-2(a)(3)), as in a
                    merger; or, with no such notice, there are the papers of a merger, a tender offer, or going private (MERGER_PAPERS),
                    and the stock ended near its highest price of its last two months, as one does whose buyer's price is known (the
                    price of one whose merger failed falls). Its holders got about its last price
       "renamed"    it went on reporting for more than half a year, and nothing says that its stock left an exchange: only its ticker
                    changed (Harsco, HSC, became Enviri, NVRI). Its holders kept what they had, worth its last price
       "other"      none of these: it was dropped by its exchange, or left it, or stopped reporting. Such stocks have lost about 30% more
                    after their last price on an exchange, on average (Shumway, "The Delisting Bias in CRSP Data", 1997), so its value is
                    70% of it

The table delisted_stocks has, for each: ticker, cik, name, industry, fmp_industry, last_day, last_close, ended, and value_at_end (what a
holder had: 0, the last close, or 70% of it). delisted_asked has each SEC number looked at, and what became of it, so that a run that is stopped
carries on, and another later looks only at the companies new to the list.
"""

import collections
import datetime
import json
import re
import sqlite3

import lisp_cloud_database
import lisp_fmp
import lisp_http
import lisp_sec
import lisp_sec_filings
from lisp_core import NETWORK, LispError, date_argument, keyword_options
from lisp_tables import table_from_tuples

EXCHANGES = {"NASDAQ", "NYSE", "AMEX"}
SHELL_INDUSTRIES = {"Shell Companies"}
BLANK_CHECK_SIC = "6770"
SEC_EXCHANGES = {"NASDAQ": "NASDAQ", "NYSE": "NYSE", "NYSEAMER": "AMEX", "NYSE AMERICAN": "AMEX", "NYSEMKT": "AMEX", "AMEX": "AMEX"}
COVERS_TRIED = 2                                # the reports whose covers are read for a ticker, latest first
COVER_URL = "https://www.sec.gov/Archives/edgar/data/%d/%s/R1.htm"
PRICES_BEFORE_FIRST_REPORT = datetime.timedelta(days=400)     # a ticker read from the SEC is used from a little before the company's reports
NO_PROFILE = "FMP has no stock for it"
DEFAULT_FROM = datetime.date(2018, 1, 1)
LONG_CACHE_HOURS = 24 * 90                      # what FMP and the SEC say of a company that no longer trades doesn't change
PRICES_AFTER_LAST_REPORT = datetime.timedelta(days=183)
ENDING_WINDOW = datetime.timedelta(days=365)    # the filings looked at: from a year before the last day to a year after
BANKRUPTCY_ITEM, LEAVING_EXCHANGE_ITEM, CHANGE_IN_CONTROL_ITEM = "1.03", "3.01", "5.01"
NOTICE_FORM, COMPANYS_NOTICE_FORM = "25-NSE", "25"      # the stock is leaving the exchange, says the exchange, or the company
NOTICE_URL = "https://www.sec.gov/Archives/edgar/data/%d/%s/primary_doc.xml"
MOST_NOTICES = 20                               # the notices read, latest first (a bank may have one for each of many notes)
EXCHANGED_RULE = "12d2-2(a)(3)"                 # the rule a notice is under if the shares were exchanged for cash or other shares
COMMON_SHARES = ("COMMON", "ORDINARY", "DEPOSITARY", "DEPOSITORY", "SHARE", "STOCK", "UNIT", "ADS")
OTHER_SECURITIES = r"PREFERRED|PREFERENCE|WARRANT|RIGHTS|NOTES|DEBENTURE"
MERGER_PAPERS = {"DEFM14A", "DEFM14C",          # what shareholders are sent to vote on a merger, or to tell them of one
                 "425",                         # what is said to them of an exchange of shares
                 "SC TO-T", "SC 14D9",          # an offer to buy their shares, and what the company thinks of it
                 "SC 13E3"}                     # going private
STEADY_DAYS, STEADY_SHARE = datetime.timedelta(days=60), 0.8        # near its highest price of its last two months: at least 80% of it
STILL_REPORTING = datetime.timedelta(days=200)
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


Filing = collections.namedtuple("Filing", ["form", "filed", "items", "accession"])     # items: an 8-K's, such as "1.03,3.03"
Notice = collections.namedtuple("Notice", ["filed", "rule"])                          # an exchange's, that it was dropping a stock


def ending(filings, notices, daily, last_day):
    """How a stock ended ("bankrupt", "bought", "renamed" or "other"; see the top of this file), from the company's filings [Filing],
    the exchange's notices about its shares [Notice], and its prices [(day, close)]."""
    near = [filing for filing in filings if abs(filing.filed - last_day) <= ENDING_WINDOW]
    items = {item for filing in near if filing.form == "8-K" for item in filing.items.split(",")}
    if BANKRUPTCY_ITEM in items:
        return "bankrupt"
    if CHANGE_IN_CONTROL_ITEM in items:
        return "bought"
    near_notices = [notice for notice in notices if abs(notice.filed - last_day) <= ENDING_WINDOW]
    if near_notices:
        nearest = min(near_notices, key=lambda notice: abs(notice.filed - last_day))
        return "bought" if nearest.rule == EXCHANGED_RULE else "other"
    forms = {filing.form.split("/")[0] for filing in near}          # ("SC 13E3/A" is a change to an "SC 13E3")
    if forms & MERGER_PAPERS and ended_steady(daily, last_day):
        return "bought"
    if "8-K" in forms and LEAVING_EXCHANGE_ITEM not in items and COMPANYS_NOTICE_FORM not in forms and went_on_reporting(filings, last_day):
        return "renamed"
    return "other"


def ended_steady(daily, last_day):
    """Whether a stock's last close is near its highest of its last two months."""
    closes = dict(daily)
    return closes[last_day] >= STEADY_SHARE * max(close for when, close in daily if when >= last_day - STEADY_DAYS)


def went_on_reporting(filings, last_day):
    """Whether a company filed a quarterly or annual report long after its stock's last day."""
    return any(filing.form in lisp_sec.REPORT_FORMS and filing.filed > last_day + STILL_REPORTING for filing in filings)


def value_at_end(ended, last_close):
    return {"bankrupt": 0.0, "bought": last_close, "renamed": last_close}.get(ended, OTHER_ENDING_SHARE * last_close)


def submissions(credentials_path, cik, who):
    """The SEC's list of the company's filings, with its name and SIC code."""
    data = lisp_sec_filings.sec_download(lisp_sec_filings.SUBMISSIONS_URL % cik, credentials_path, LONG_CACHE_HOURS, who)
    return json.loads(lisp_http.as_text(data))


def filings_of(credentials_path, cik, who):
    """The company's filings, latest first, from the SEC's list of them."""
    recent = submissions(credentials_path, cik, who)["filings"]["recent"]
    return [Filing(form, day(filed), items or "", accession)
            for form, filed, items, accession in zip(recent["form"], recent["filingDate"], recent["items"], recent["accessionNumber"])]


def is_common(security):
    """Whether what a notice is about ("Class A Common Stock; Warrants", "8% Series A Preferred Stock") begins with common shares."""
    before_others = re.split(OTHER_SECURITIES, security.upper())[0]
    return any(word in before_others for word in COMMON_SHARES)


def notice_of(filing, xml):
    """The Notice in an exchange's Form 25-NSE, or None if it is about something other than the company's common shares."""
    security = re.search(r"<descriptionClassSecurity>(.*?)</descriptionClassSecurity>", xml, re.DOTALL)
    rule = re.search(r"<ruleProvision>.*?(12d2-2\S*)\s*</ruleProvision>", xml, re.DOTALL)
    if security is None or rule is None or not is_common(security.group(1)):
        return None
    return Notice(filing.filed, rule.group(1))


def notices_of(credentials_path, cik, filings, since, who):
    """The exchanges' notices since a day that they were taking the company's common shares off their lists."""
    found = []
    for filing in [f for f in filings if f.form == NOTICE_FORM and f.filed >= since][:MOST_NOTICES]:
        url = NOTICE_URL % (cik, filing.accession.replace("-", ""))
        try:
            xml = lisp_http.as_text(lisp_sec_filings.sec_download(url, credentials_path, LONG_CACHE_HOURS, who))
        except LispError as problem:
            if getattr(problem, "kind", None) == NETWORK:
                raise                               # (so that the company is looked at again)
            continue                                # (the SEC has no such page)
        notice = notice_of(filing, xml)
        if notice is not None:
            found.append(notice)
    return found


def cover_text(html):
    """The words of a report's cover page (R1.htm), without its markup."""
    return re.sub(r"\s+", " ", re.sub(r"&#160;|&nbsp;", " ", re.sub(r"<[^>]+>", " ", html)))


def cover_field(text, name):
    """A field of the cover, such as "Trading Symbol": the word after its name, or None."""
    found = re.search(re.escape(name) + r" ([A-Za-z][A-Za-z0-9.\-]*)", text)
    return found.group(1) if found else None


def from_the_sec(credentials_path, cik, who):
    """What the SEC says of a company FMP has no profile of, as a profile: symbol, companyName, exchange (SEC_EXCHANGES', or "" if the
    cover doesn't say), and sic; None if no cover of its last reports has a ticker."""
    listed = submissions(credentials_path, cik, who)
    recent = listed["filings"]["recent"]
    reports = [accession for form, accession in zip(recent["form"], recent["accessionNumber"]) if form in lisp_sec.REPORT_FORMS]
    for accession in reports[:COVERS_TRIED]:
        try:
            html = lisp_http.as_text(lisp_sec_filings.sec_download(COVER_URL % (cik, accession.replace("-", "")), credentials_path,
                                                                     LONG_CACHE_HOURS, who))
        except LispError:
            continue                                # (an old filing may have no R1.htm)
        text = cover_text(html)
        symbol = cover_field(text, "Trading Symbol")
        if symbol:
            exchange = cover_field(text, "Security Exchange Name") or ""
            return {"symbol": symbol.upper(), "companyName": listed.get("name"), "exchange": SEC_EXCHANGES.get(exchange.upper(), exchange),
                    "sic": str(listed.get("sic") or ""), "isActivelyTrading": False}
    return None


def industry_of_sic(rows):
    """{SIC code, and its first two digits: the database's industry most often given to companies with it} from [(SIC code, industry)]."""
    by_code = industry_of_fmp_industry(rows)
    by_group = industry_of_fmp_industry([(code[:2], industry) for code, industry in rows if code])
    return dict(by_group, **by_code)


def profile(credentials_path, cik, who):
    """FMP's profile of the company with the SEC number, or None."""
    found = lisp_fmp.fmp_list(credentials_path, "/stable/profile-cik", {"cik": str(cik)}, who, cache_hours=LONG_CACHE_HOURS)
    return found[0] if found else None


def why_not(found, live_tickers):
    """Why a company's profile (FMP's, or from_the_sec's) leaves it out, or "" if it doesn't. A ticker from the SEC whose cover doesn't name
    its exchange is kept: the prices say whether it traded."""
    if found is None or not found.get("symbol"):
        return NO_PROFILE
    if found.get("isActivelyTrading"):
        return "it still trades"
    if found.get("exchange") not in EXCHANGES and not ("sic" in found and found.get("exchange") == ""):
        return "not on an exchange: %s" % found.get("exchange")
    if found.get("isEtf") or found.get("isFund") or found.get("industry") in SHELL_INDUSTRIES or found.get("sic") == BLANK_CHECK_SIC:
        return "a shell, an ETF or a fund"
    if lisp_fmp.fmp_symbol(found["symbol"]).replace("-", ".") in live_tickers:
        return "its ticker is a stock's of today"
    return ""


def prices_of(credentials_path, symbol, start, end, who):
    """FMP's daily closes of the stock from start to end: [(day, close)]; none if FMP's plan doesn't cover it (units of a share and a
    warrant, say)."""
    try:
        found = lisp_fmp.fmp_list(credentials_path, "/stable/historical-price-eod/light",
                                  {"symbol": symbol, "from": start.isoformat(), "to": end.isoformat()}, who, cache_hours=LONG_CACHE_HOURS)
    except LispError as problem:
        if "doesn't cover" in str(problem):
            return []
        raise
    return [(day(row["date"]), float(row["price"])) for row in found if row.get("date") and row.get("price")]


def delisted_stocks_update(credentials_path, path, *options):
    """(delisted-stocks-update creds path [:from date]) -- finds the stocks that no longer trade (companies that filed a quarterly or annual
    report since :from, January 1, 2018, whose stock was on an exchange and no longer trades), their weekly prices, industry, and how each
    ended (bankrupt, bought, renamed, or other), and keeps them in the SQLite file at path, in the tables delisted_stocks and weekly_prices; see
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
            record(connection, cik, lambda: look_at(credentials_path, connection, cik, filings[cik], start, industry_of, live_tickers, who))
        # Then the companies FMP has no profile of, from the SEC, with industries from the SIC codes of those FMP has
        kept = connection.execute("SELECT cik, industry FROM delisted_stocks").fetchall()
        industry_of_code = industry_of_sic([(str(submissions(credentials_path, cik, who).get("sic") or ""), industry) for cik, industry in kept])
        no_profile = [row[0] for row in connection.execute("SELECT cik FROM delisted_asked WHERE note = ?", (NO_PROFILE,))]
        for cik in sorted(cik for cik in no_profile if cik in filings):
            record(connection, cik, lambda: look_at(credentials_path, connection, cik, filings[cik], start, industry_of_code, live_tickers, who,
                                                    from_sec=True))
        rows = connection.execute("""SELECT CASE WHEN note LIKE 'not on an exchange%' THEN 'not on an exchange' ELSE note END AS what,
                                            COUNT(*) FROM delisted_asked GROUP BY what ORDER BY COUNT(*) DESC""").fetchall()
    finally:
        connection.close()
    return table_from_tuples(rows, ["what became of it", "companies"])


def record(connection, cik, look):
    """Look at a company (look, a function, says what became of it) and keep what it says. If the network fails, it isn't kept, so the next
    run looks again."""
    try:
        note = look()
    except LispError as problem:
        if getattr(problem, "kind", None) == NETWORK:
            connection.rollback()
            return
        raise
    connection.execute("INSERT OR REPLACE INTO delisted_asked VALUES (?, ?)", (cik, note))
    connection.commit()


def look_at(credentials_path, connection, cik, report_days, start, industry_of, live_tickers, who, from_sec=False):
    """Look at one company, keep it if it is a stock that no longer trades, and say what became of it. Its profile is FMP's, or with
    from_sec, what the SEC says (from_the_sec), and its industry is then from industry_of by its SIC code, not its FMP industry."""
    found = from_the_sec(credentials_path, cik, who) if from_sec else profile(credentials_path, cik, who)
    reason = why_not(found, live_tickers)
    if reason:
        return ("no ticker on its reports" if from_sec and reason == NO_PROFILE else reason)
    symbol = found["symbol"]
    ticker = lisp_fmp.fmp_symbol(symbol).replace("-", ".")
    if from_sec:
        start = max(start, min(report_days) - PRICES_BEFORE_FIRST_REPORT)        # (an older company may have had the ticker before)
    filings = filings_of(credentials_path, cik, who)
    notices = notices_of(credentials_path, cik, filings, start, who)
    end = min(datetime.date.today(), max([max(report_days) + PRICES_AFTER_LAST_REPORT] + [notice.filed for notice in notices]))
    daily = [(when, close) for when, close in prices_of(credentials_path, symbol, start, end, who) if close > 0]
    if not daily:
        return "FMP has no prices for it"
    last_day, last_close = max(daily)
    ended = ending(filings, notices, daily, last_day)
    if from_sec:
        industry = industry_of.get(found["sic"]) or industry_of.get(found["sic"][:2])
    else:
        industry = industry_of.get(found.get("industry"))
    if industry is None:
        return "no industry for its %s" % ("SIC code" if from_sec else "FMP industry")
    connection.execute("DELETE FROM weekly_prices WHERE ticker = ?", (ticker,))
    connection.executemany("INSERT INTO weekly_prices VALUES (?, ?, ?)",
                           [(ticker, week.isoformat(), close) for week, close in weekly_closes(daily).items()])
    connection.execute("INSERT OR REPLACE INTO delisted_stocks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (ticker, cik, found.get("companyName"), industry, found.get("industry") or ("SIC " + found.get("sic", "")),
                        last_day.isoformat(), last_close, ended, value_at_end(ended, last_close)))
    return ("kept from the SEC: " if from_sec else "kept: ") + ended


BUILTINS = {
    "delisted-stocks-update": delisted_stocks_update,
}
