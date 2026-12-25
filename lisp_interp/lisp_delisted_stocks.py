"""The stocks that no longer trade, for screens of days in the past (company-screen-as-of, in lisp_company_screen_history.py), so that a test of a
way of choosing stocks counts the companies that failed or were bought, not just the survivors.

They are in the database of market history on Cloudflare: the table delisted_stocks, and their prices in weekly_prices, with those of the stocks that
trade. A job on Cloudflare brings them up to date every month (cloudflare/schwab-updater/src/delisted-stocks.js). The job runs the functions here, in a
container: new_parts finds what is new, a part at a time, and the Worker saves each part. How the stocks are found:

  1. Who. Every company that filed a quarterly or annual report from FIRST_DAY (January 1, 2018) to now, by EDGAR's index of filings
     (lisp_sec.report_filing_days), but isn't in the SEC's list of companies whose stock trades today.
  2. Which had stock on an exchange. Financial Modeling Prep's profile of each, found by its SEC number: its ticker, its exchange, and
     whether it still trades. A company is kept if its stock was on the New York Stock Exchange, Nasdaq or the American Stock Exchange, no
     longer trades, and wasn't a shell (a blank-check company, which has no business until it buys one), an ETF or a fund. One whose old
     ticker is another stock's now is left out, since their prices would be mixed. Of several that had one ticker, the one whose stock stopped last is
     kept: a company may be put under a new one, which files the reports from then on, and a partnership may report beside the company that owns it.
     FMP has no profile of many companies that stopped trading before 2021 (Celgene, Allergan, Tiffany). For those, the ticker and exchange
     are read from the cover of one of the company's last reports, as the SEC shows it (R1.htm: since 2019 the cover's ticker and exchange
     are tagged, and many companies tagged the ticker before), and the industry is worked out from the SEC's industry code (SIC), below. One
     that has a price of the last four weeks still trades.
  3. Its prices: FMP's daily closes from FIRST_DAY to its last day, as the close of each week (as the updater keeps those of the stocks that
     trade). The prices stop at the stock's last day, or six months after the company's last report, if that is sooner: a ticker can be
     given to another company later. (A foreign company reports once a year, so its stock may trade for longer after its last report:
     if its exchange gave notice later than those six months that it was taking the stock off its list, the prices go on to that day.)
     They stop sooner, at the exchange's notice, if that says the shares came to an end (rule 12d2-2(a): they were exchanged in a merger, say) and the
     company has filed no report since: any prices after it are another company's. Gannett's shares ended on November 20, 2019, but the prices under
     its ticker, GCI, went on: they are of the company that bought it, and took its name and its ticker.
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

The table delisted_stocks has, for each: ticker, cik, name, industry, fmp_industry, last_day, last_close, ended, value_at_end (what a holder had: 0,
the last close, or 70% of it), and sic. delisted_asked has each SEC number looked at, and what became of it. A company is looked at once, but for the ones
whose answer may change: those that FMP said still traded, or whose ticker another stock seemed to have (it may have been their own, not yet known to
have stopped), and those that stopped trading in the last year, since how a company ended shows in what it files afterwards.
"""

import collections
import datetime
import json
import re
import time

import lisp_fmp
import lisp_http
import lisp_sec
import lisp_sec_filings
from lisp_company_screen_fmp import rows_of
from lisp_core import NETWORK, LispError

EXCHANGES = {"NASDAQ", "NYSE", "AMEX"}
SHELL_INDUSTRIES = {"Shell Companies"}
BLANK_CHECK_SIC = "6770"
SEC_EXCHANGES = {"NASDAQ": "NASDAQ", "NYSE": "NYSE", "NYSEAMER": "AMEX", "NYSE AMERICAN": "AMEX", "NYSEMKT": "AMEX", "AMEX": "AMEX"}
COVERS_TRIED = 2                                # the reports whose covers are read for a ticker, latest first
COVER_URL = "https://www.sec.gov/Archives/edgar/data/%d/%s/R1.htm"
PRICES_BEFORE_FIRST_REPORT = datetime.timedelta(days=400)     # a ticker read from the SEC is used from a little before the company's reports
NO_PROFILE = "FMP has no stock for it"
STILL_TRADES = "it still trades"
TICKER_IN_USE = "its ticker is a stock's of today"
TICKER_ANOTHERS_LATER = "another company's stock had its ticker later"
MAY_CHANGE = (STILL_TRADES, TICKER_IN_USE)      # what was said of a company that is looked at again
FIRST_DAY = datetime.date(2018, 1, 1)
CACHE_HOURS = 24
SECONDS_BETWEEN_REQUESTS = 0.25                 # to the SEC, which allows 10 a second
MOST_FAILURES_IN_A_ROW = 5                      # requests that fail: after this many, something is wrong
COMPANIES_PER_PART = 100
STILL_PRICED = datetime.timedelta(days=28)      # a stock whose latest week began longer ago than this has stopped trading
PRICES_AFTER_LAST_REPORT = datetime.timedelta(days=183)
ENDING_WINDOW = datetime.timedelta(days=365)    # the filings looked at: from a year before the last day to a year after
BANKRUPTCY_ITEM, LEAVING_EXCHANGE_ITEM, CHANGE_IN_CONTROL_ITEM = "1.03", "3.01", "5.01"
NOTICE_FORM, COMPANYS_NOTICE_FORM = "25-NSE", "25"      # the stock is leaving the exchange, says the exchange, or the company
NOTICE_URL = "https://www.sec.gov/Archives/edgar/data/%d/%s/primary_doc.xml"
MOST_NOTICES = 20                               # the notices read, latest first (a bank may have one for each of many notes)
EXCHANGED_RULE = "12d2-2(a)(3)"                 # the rule a notice is under if the shares were exchanged for cash or other shares
SHARES_ENDED_RULES = "12d2-2(a)"                # and how the rules begin that say the shares are no more: exchanged, redeemed, or cancelled
REPORT_AFTER_THE_END = datetime.timedelta(days=14)            # a report filed later than this after the notice: the company went on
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

STOCK_COLUMNS = ["ticker", "cik", "name", "industry", "fmp_industry", "last_day", "last_close", "ended", "value_at_end", "sic"]
FROM_SIC = "SIC "                               # the fmp_industry of a stock FMP has no profile of: "SIC 2834"
INDUSTRIES_SQL = """SELECT p.industry, t.industry FROM stock_profiles p JOIN ticker_industry t ON t.ticker = p.ticker
                     WHERE p.industry IS NOT NULL AND p.industry != ''"""
TICKERS_WITH_PRICES_SQL = """SELECT DISTINCT p.ticker FROM weekly_prices p JOIN ticker_industry t ON t.ticker = p.ticker
                              WHERE p.period >= ? AND p.ticker NOT IN (SELECT ticker FROM delisted_stocks)"""


def today():
    return datetime.date.today()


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


def sec_page(url, credentials_path, who):
    """The text at an SEC address, asked for no faster than the SEC allows."""
    time.sleep(SECONDS_BETWEEN_REQUESTS)
    return lisp_http.as_text(lisp_sec_filings.sec_download(url, credentials_path, CACHE_HOURS, who))


def submissions(credentials_path, cik, who):
    """The SEC's list of the company's filings, with its name and SIC code."""
    return json.loads(sec_page(lisp_sec_filings.SUBMISSIONS_URL % cik, credentials_path, who))


def filings_in(listed):
    """The company's filings, latest first, from the SEC's list of them (submissions)."""
    recent = listed["filings"]["recent"]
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
            xml = sec_page(url, credentials_path, who)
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
    """A field of the cover, such as "Trading Symbol": the word after its name, or None. (A security without one may say "No Trading Symbol Flag true".)"""
    found = re.search(r"(?<!No )" + re.escape(name) + r" ([A-Za-z][A-Za-z0-9.\-]*)", text)
    return found.group(1) if found else None


def from_the_sec(credentials_path, cik, who):
    """What the SEC says of a company FMP has no profile of, as a profile: symbol, companyName, exchange (SEC_EXCHANGES', or "" if the
    cover doesn't say), and sic; None if no cover of its last reports has a ticker."""
    listed = submissions(credentials_path, cik, who)
    recent = listed["filings"]["recent"]
    reports = [accession for form, accession in zip(recent["form"], recent["accessionNumber"]) if form in lisp_sec.REPORT_FORMS]
    for accession in reports[:COVERS_TRIED]:
        try:
            html = sec_page(COVER_URL % (cik, accession.replace("-", "")), credentials_path, who)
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
    found = lisp_fmp.fmp_list(credentials_path, "/stable/profile-cik", {"cik": str(cik)}, who)
    return found[0] if found else None


def why_not(found, live_tickers):
    """Why a company's profile (FMP's, or from_the_sec's) leaves it out, or "" if it doesn't. A ticker from the SEC whose cover doesn't name
    its exchange is kept: the prices say whether it traded."""
    if found is None or not found.get("symbol"):
        return NO_PROFILE
    if found.get("isActivelyTrading"):
        return STILL_TRADES
    if found.get("exchange") not in EXCHANGES and not ("sic" in found and found.get("exchange") == ""):
        return "not on an exchange: %s" % found.get("exchange")
    if found.get("isEtf") or found.get("isFund") or found.get("industry") in SHELL_INDUSTRIES or found.get("sic") == BLANK_CHECK_SIC:
        return "a shell, an ETF or a fund"
    if lisp_fmp.fmp_symbol(found["symbol"]).replace("-", ".") in live_tickers:
        return TICKER_IN_USE
    return ""


def end_of_the_shares(notices, report_days):
    """The day that an exchange gave notice that the company's shares were no more, if the company has filed no report since; or None."""
    days = [notice.filed for notice in notices if notice.rule.startswith(SHARES_ENDED_RULES)]
    return max(days) if days and max(report_days) <= max(days) + REPORT_AFTER_THE_END else None


def prices_of(credentials_path, symbol, start, end, who):
    """FMP's daily closes of the stock from start to end: [(day, close)]; none if FMP's plan doesn't cover it (units of a share and a
    warrant, say)."""
    try:
        found = lisp_fmp.fmp_list(credentials_path, "/stable/historical-price-eod/light",
                                  {"symbol": symbol, "from": start.isoformat(), "to": end.isoformat()}, who)
    except LispError as problem:
        if "doesn't cover" in str(problem):
            return []
        raise
    return [(day(row["date"]), float(row["price"])) for row in found if row.get("date") and row.get("price")]


# What became of a company: its SEC number, a note in words, and if it is a stock that no longer trades, the stock (in the order of STOCK_COLUMNS) and its
# weekly prices, {Monday: close}
Looked = collections.namedtuple("Looked", ["cik", "note", "stock", "prices"])


def look_at(credentials_path, cik, found, report_days, industry_of, live_tickers, who):
    """What became of a company, a Looked. found is its profile: FMP's, or the SEC's (from_the_sec), which has a SIC code. industry_of gives the
    database's industry by FMP's, or by the SIC code."""
    reason = why_not(found, live_tickers)
    if reason:
        return Looked(cik, reason, None, {})
    from_sec = "sic" in found
    start = FIRST_DAY
    if from_sec:
        start = max(start, min(report_days) - PRICES_BEFORE_FIRST_REPORT)        # (an older company may have had the ticker before)
    listed = submissions(credentials_path, cik, who)
    filings, sic = filings_in(listed), str(listed.get("sic") or "")
    notices = notices_of(credentials_path, cik, filings, start, who)
    end = end_of_the_shares(notices, report_days) or max([max(report_days) + PRICES_AFTER_LAST_REPORT] + [notice.filed for notice in notices])
    end = min(end, today())
    daily = [(when, close) for when, close in prices_of(credentials_path, found["symbol"], start, end, who) if close > 0]
    if not daily:
        return Looked(cik, "FMP has no prices for it", None, {})
    last_day, last_close = max(daily)
    if from_sec and last_day >= today() - STILL_PRICED:
        return Looked(cik, STILL_TRADES, None, {})              # (FMP's profile would have said so)
    ended = ending(filings, notices, daily, last_day)
    industry = (industry_of.get(sic) or industry_of.get(sic[:2])) if from_sec else industry_of.get(found.get("industry"))
    if industry is None:
        return Looked(cik, "no industry for its %s" % ("SIC code" if from_sec else "FMP industry"), None, {})
    ticker = lisp_fmp.fmp_symbol(found["symbol"]).replace("-", ".")
    stock = (ticker, cik, found.get("companyName"), industry, found.get("industry") or FROM_SIC + sic, last_day.isoformat(), last_close, ended,
             value_at_end(ended, last_close), sic)
    return Looked(cik, ("kept from the SEC: " if from_sec else "kept: ") + ended, stock, weekly_closes(daily))


def each_look(ciks, look):
    """What look, a function of a company's SEC number, says of each of the companies. One that the network fails for is left out, to be looked at another
    day; if it fails for several in a row, that is an error."""
    failures_in_a_row = 0
    for cik in ciks:
        try:
            looked = look(cik)
        except LispError as problem:
            failures_in_a_row += 1
            if getattr(problem, "kind", None) != NETWORK or failures_in_a_row == MOST_FAILURES_IN_A_ROW:
                raise
            continue
        failures_in_a_row = 0
        yield looked


# ---------------------------------------------------------------------------
# The database, and what is new for it
# ---------------------------------------------------------------------------

def how_late(stock):
    """What to compare two stocks (rows of STOCK_COLUMNS) by, to tell which had a ticker last: its last day, and then whether FMP has a profile of it."""
    return stock[STOCK_COLUMNS.index("last_day")], not stock[STOCK_COLUMNS.index("fmp_industry")].startswith(FROM_SIC)


class InTheDatabase:
    """What the database has: the companies looked at before, the stocks found, and which of today's stocks have prices."""

    def __init__(self, database, who):
        self.today = today()
        self.notes = {int(cik): note for cik, note in rows_of(database, "SELECT cik, note FROM delisted_asked", (), who)}
        stocks = rows_of(database, "SELECT %s FROM delisted_stocks" % ", ".join(STOCK_COLUMNS), (), who)
        self.stocks = {int(stock[STOCK_COLUMNS.index("cik")]): tuple(stock) for stock in stocks}
        self.stock_with_ticker = {stock[STOCK_COLUMNS.index("ticker")]: stock for stock in self.stocks.values()}
        self.industries = rows_of(database, INDUSTRIES_SQL, (), who)               # (FMP's industry of a stock, and the database's)
        self.tickers_with_prices = {str(row[0]) for row in rows_of(database, TICKERS_WITH_PRICES_SQL, ((self.today - STILL_PRICED).isoformat(),), who)}

    def should_look_at(self, cik):
        """Whether a company that isn't listed now is to be looked at: it never was, or the answer may change (see the top of this file)."""
        note, stock = self.notes.get(cik), self.stocks.get(cik)
        stopped_lately = stock is not None and day(stock[STOCK_COLUMNS.index("last_day")]) >= self.today - ENDING_WINDOW
        return note is None or note in MAY_CHANGE or stopped_lately

    def last_with_its_ticker(self, looked):
        """What was found of a company, but without its stock if another company's had the ticker later (or to the same day, if FMP has a profile of that
        one and not of this). If this one's is the later, it takes the other's place, in the database too: a ticker has one stock there."""
        if looked.stock is None:
            return looked
        ticker = looked.stock[STOCK_COLUMNS.index("ticker")]
        other = self.stock_with_ticker.get(ticker)
        if other is not None and other[STOCK_COLUMNS.index("cik")] != looked.cik and how_late(other) >= how_late(looked.stock):
            return Looked(looked.cik, TICKER_ANOTHERS_LATER, None, {})
        self.stock_with_ticker[ticker] = looked.stock
        return looked

    def is_new(self, looked):
        """Whether what was found changes anything. A stock found before stays, whatever is found now, unless it trades after all; but to have one looked
        at afresh, delete its row of delisted_asked: then what is found now stands."""
        if looked.cik not in self.notes:
            return True
        if looked.cik in self.stocks:
            return looked.note == STILL_TRADES or (looked.stock is not None and looked.stock != self.stocks[looked.cik])
        return looked.note != self.notes.get(looked.cik)

    def industries_by_sic(self):
        """[(SIC code, industry)] of the stocks whose industry is from FMP's."""
        return [(sic, industry) for _, _, _, industry, fmp_industry, _, _, _, _, sic in self.stocks.values()
                if sic and not fmp_industry.startswith(FROM_SIC)]


def looks(credentials_path, ciks, filings, had, live_tickers, who):
    """A Looked for each of the companies: first those FMP has a profile of, and then the others, from the SEC. had is what the database has."""
    industry_of = industry_of_fmp_industry(had.industries)
    industries_by_sic = had.industries_by_sic()
    no_profile = []

    def from_fmp(cik):
        return look_at(credentials_path, cik, profile(credentials_path, cik, who), filings[cik], industry_of, live_tickers, who)

    for looked in each_look(ciks, from_fmp):
        if looked.note == NO_PROFILE:
            no_profile.append(looked.cik)
            continue
        if looked.stock is not None and looked.stock[STOCK_COLUMNS.index("sic")]:
            industries_by_sic.append((looked.stock[STOCK_COLUMNS.index("sic")], looked.stock[STOCK_COLUMNS.index("industry")]))
        yield looked
    industry_of_code = industry_of_sic(industries_by_sic)

    def from_sec(cik):
        found = from_the_sec(credentials_path, cik, who)
        if found is None:
            return Looked(cik, "no ticker on its reports", None, {})
        return look_at(credentials_path, cik, found, filings[cik], industry_of_code, live_tickers, who)

    yield from each_look(no_profile, from_sec)


def part_of(found):
    """Some of what was found, [Looked, ...], for the database: what was said of each company, the stocks (rows of STOCK_COLUMNS), and their prices."""
    ticker = STOCK_COLUMNS.index("ticker")
    stocks = list({looked.stock[ticker]: looked for looked in found if looked.stock is not None}.values())    # (of two with one ticker, the last found)
    return {"asked": [[looked.cik, looked.note] for looked in found], "stocks": [list(looked.stock) for looked in stocks],
            "prices": [[looked.stock[ticker], week.isoformat(), close] for looked in stocks for week, close in looked.prices.items()]}


def new_parts(credentials_path, database, who):
    """What there is to change in the database about the stocks that no longer trade, COMPANIES_PER_PART companies at a time (part_of). Each part can be saved
    as it comes, and if the rest never does, the next time finds it again."""
    had = InTheDatabase(database, who)
    listed = lisp_sec.sec_download(lisp_sec.TICKERS_EXCHANGE_URL, credentials_path, who)["data"]         # (rows of cik, name, ticker, exchange)
    listed_now = {int(cik) for cik, _, _, _ in listed}
    live_tickers = had.tickers_with_prices | {str(ticker).replace("-", ".") for _, _, ticker, _ in listed}
    filings = lisp_sec.report_filing_days(credentials_path, FIRST_DAY, had.today, who)
    ciks = sorted(cik for cik in filings if cik not in listed_now and had.should_look_at(cik))
    found = []
    for looked in looks(credentials_path, ciks, filings, had, live_tickers, who):
        looked = had.last_with_its_ticker(looked)
        if had.is_new(looked):
            found.append(looked)
        if len(found) == COMPANIES_PER_PART:
            yield part_of(found)
            found = []
    if found:
        yield part_of(found)
