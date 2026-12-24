"""The companies whose officers and directors are buying their shares, and whether that has foretold anything, for the Lisp interpreter.

  (insider-screen creds [:stocks table :day d :days 90 :least-bought 10000 :purchases db])
  (insider-screen-backtest creds screens [:database db :days 90 :least-price 1 :purchases db])

Both read the database of purchases on Cloudflare (lisp_insider_purchases.py), which a job there brings up to date every day. An insider sells for
many reasons, and buys for one: they expect the shares to be worth more. But most purchases say little, and these are left out:

  - a purchase that isn't of common shares (or units, or an ADS)
  - one by somebody who is neither an officer nor a director. An owner of a tenth of the company is often a fund, with its own reasons; so a fund
    that has a director on the board, and owns a tenth, is left out too
  - one made under a plan set up in advance (a 10b5-1 plan), or by a plan that buys every month or quarter: dividend reinvestment, an employee
    stock purchase plan, a 401(k)
  - one in an offering: a public offering, a private placement, a bank's conversion, shares the company sold them. The price was fixed, and the
    company often asked them to buy
  - one reported more than MOST_DAYS_LATE days after it was made: whatever it said is old
  - all of an insider's purchases, if they come to less than :least-bought dollars

A "routine" buyer is one who bought the same company's shares in the same month of each of the three years before (Cohen, Malloy and Pomorski,
"Decoding Inside Information", 2012, who found that only the others' trades foretold anything). They are counted apart.

Everything goes by the day a purchase was FILED. Nobody outside knew of it before.

The backtest asks: on the first of each month, take the companies that a rule chooses from the purchases filed in the :days before; what did
their stocks do in the next month, beside the NEAREST_IN_SIZE stocks nearest to each in market value? The stocks, and their market values and
prices on the day, are those of the past screens that company-screen-backtest saves, which have the stocks that stopped trading since. A stock that
isn't in the next screen (it stopped trading, or became too small) is followed to the price its holders got, or to its price in the database.
"""

import bisect
import datetime
import math
import re
import sqlite3
import statistics

import lisp_company_screen
import lisp_sec
from lisp_company_screen_history import close_before, splits_of
from lisp_core import LispDate, LispError, date_argument, keyword_options
from lisp_house_prices import rows_of
from lisp_insider_purchases import insiders_database
from lisp_tables import column_values, table_columns, table_from_tuples

DAYS_BACK = 90
MOST_DAYS_BACK = 730
LEAST_BOUGHT = 10000.0                          # dollars, by one insider in those days: less than this may be a gesture
MOST_DAYS_LATE = 30
ROUTINE_YEARS = 3
SHOWN_BUYERS = 3                                # names in the "who" column
MOST_OF_THE_COMPANY = 0.25                      # an insider's purchases above this part of its market value are a mistake in the form, or a takeover
MOST_DOLLARS = 1e9                              # and so is one insider's above this: a total typed where the price should be, usually
MAYBE_A_SPLIT = 1.8                             # the price now is so many times what they paid, or that part of it: ask whether the stock has split
NOT_THE_SAME_SHARE = 3.0                        # and with no split to explain it, so far apart in a few months they are the prices of different shares
THOUSAND = 1e3
MILLION = 1e6
PERCENT = 100.0

SHARES_WORDS = re.compile(r"common|ordinary|\bunits?\b|beneficial|\bADSs?\b|\bADRs?\b|depositary shares|class [a-c]\b|capital stock|^shares?$|^stock$", re.I)
NOT_SHARES_WORDS = re.compile(r"preferred|preference|\bnotes?\b|warrants?|debentures?|\bbonds?\b|options?\b|rights?\b|convertible|series [a-z0-9]+ (?!common)", re.I)
A_PLAN_OR_AN_OFFERING = re.compile(
    r"dividend\s+reinvest|reinvest\w*\s+(?:of\s+)?dividend|\bDRIP\b|stock\s+purchase\s+plan|share\s+purchase\s+plan|\bESPP\b|401\s?\(k\)|deferred\s+compensation"
    r"|(?:public|private|registered|rights|direct|secondary|follow-on|concurrent|subscription|community|stock)\s+(?:direct\s+)?offering|private\s+placement|directed\s+share"
    r"|(?:securities|stock|share|unit)\s+purchase\s+agreement|subscription\s+agreement|underwrit|(?:from|by)\s+the\s+(?:issuer|company)\b|mutual[\s-]to[\s-]stock"
    r"|plan\s+of\s+conversion|\bPIPE\b|initial\s+public|business\s+combination|merger\s+agreement|tender\s+offer", re.I)
A_FUND = re.compile(r"\b(?:L\.?P\.?|LLC|L\.L\.C\.?|LLP|Ltd|Limited|Inc|Corp|Fund|Funds|Capital|Partners|Partnership|Holdings?|Investors?|Management|Advisors?|Advisers?|Ventures"
                    r"|Equity|Group|GmbH|S\.?A\.?|B\.?V\.?|Company|Co)\b\.?", re.I)
CHIEF_EXECUTIVE = re.compile(r"chief\s+exec|\bCEO\b|\bC\.E\.O|principal\s+executive", re.I)
CHIEF_FINANCIAL = re.compile(r"chief\s+fin|\bCFO\b|\bC\.F\.O|principal\s+financial", re.I)

PURCHASES_SQL = """SELECT filed, traded, cik, company, insider_cik, insider, role, title, security, shares, price, planned, footnotes FROM insider_purchases
                   WHERE filed >= ? AND filed < ? AND traded IS NOT NULL ORDER BY filed, accession, line"""
# The months ("2026-05") in which each of the buyers of those days has bought the shares of each company, as far back as the database goes
MONTHS_SQL = """SELECT DISTINCT insider_cik, cik, substr(traded, 1, 7) FROM insider_purchases WHERE filed < ? AND traded IS NOT NULL
                AND insider_cik IN (SELECT insider_cik FROM insider_purchases WHERE filed >= ? AND filed < ?)"""


# ---------------------------------------------------------------------------
# The purchases that count
# ---------------------------------------------------------------------------

class Purchase:
    """A purchase of a company's shares by one of its officers or directors, with their own money, in the market."""

    def __init__(self, filed, traded, cik, company, insider_cik, insider, title, shares, price):
        self.filed, self.traded, self.cik, self.company = filed, traded, cik, company
        self.insider_cik, self.insider, self.title = insider_cik, insider, title or ""
        self.shares, self.price, self.dollars = shares, price, shares * price
        self.routine = False                    # set by read_purchases, which knows the years before


def says_something(role, insider, security, shares, price, planned, footnotes, days_late):
    """Whether a purchase is of the kind that may say what an insider thinks: see the top of this file."""
    is_shares = SHARES_WORDS.search(security or "") and not NOT_SHARES_WORDS.search(security or "")
    is_insider = "officer" in role or "director" in role
    is_a_fund = "ten-percent owner" in role and A_FUND.search(insider or "")
    return bool(is_shares and is_insider and not is_a_fund and not planned and shares and price and shares > 0 and price > 0
                and 0 <= days_late <= MOST_DAYS_LATE and not A_PLAN_OR_AN_OFFERING.search(footnotes or ""))


def read_purchases(database, first, before, who):
    """The purchases that say something, filed from the first day to the day before the last, oldest first, each marked if its buyer is a routine one."""
    # (A corrected form repeats a purchase that may have been filed before the first day, but by no more than MOST_DAYS_LATE, or neither counts.)
    earliest, before = (first - datetime.timedelta(days=MOST_DAYS_LATE)).isoformat(), before.isoformat()
    rows = rows_of(database, who, PURCHASES_SQL, [earliest, before])
    months = {(insider_cik, cik, month) for insider_cik, cik, month in rows_of(database, who, MONTHS_SQL, [before, earliest, before])}
    purchases, seen = [], set()
    for filed, traded, cik, company, insider_cik, insider, role, title, security, shares, price, planned, footnotes in rows:
        filed, traded = datetime.date.fromisoformat(filed), datetime.date.fromisoformat(traded)
        trade = (insider_cik, cik, traded, shares, price)                   # (the same in a corrected form counts once)
        if trade not in seen and says_something(role or "", insider, security, shares, price, planned, footnotes, (filed - traded).days):
            seen.add(trade)
            purchases.append(Purchase(filed, traded, cik, company, insider_cik, insider, title, shares, price))
    for purchase in purchases:                                              # (a purchase through a plan makes a buyer routine too)
        purchase.routine = all((purchase.insider_cik, purchase.cik, "%d-%02d" % (purchase.traded.year - back, purchase.traded.month)) in months
                               for back in range(1, ROUTINE_YEARS + 1))
    return [purchase for purchase in purchases if purchase.filed >= first]


class Buying:
    """What a company's insiders bought in a period: each buyer's purchases, for the buyers who bought enough."""

    def __init__(self, purchases, least_bought, market_value=None):
        by_buyer = {}
        for purchase in purchases:
            by_buyer.setdefault(purchase.insider_cik, []).append(purchase)
        most = min(MOST_DOLLARS, MOST_OF_THE_COMPANY * market_value) if market_value else MOST_DOLLARS
        self.buyers = [theirs for theirs in by_buyer.values() if least_bought <= sum(one.dollars for one in theirs) <= most]
        self.buyers.sort(key=lambda theirs: -sum(one.dollars for one in theirs))
        kept = [one for theirs in self.buyers for one in theirs]
        self.dollars, self.shares = sum(one.dollars for one in kept), sum(one.shares for one in kept)
        self.routine_buyers = sum(all(one.routine for one in theirs) for theirs in self.buyers)
        self.other_buyers = len(self.buyers) - self.routine_buyers
        self.chief_executive = any(CHIEF_EXECUTIVE.search(one.title) for one in kept)
        self.chief_financial = any(CHIEF_FINANCIAL.search(one.title) for one in kept)
        self.last_filed = max((one.filed for one in kept), default=None)

    def who(self):
        """The largest buyers, with their titles."""
        named = ["%s%s" % (theirs[-1].insider, " (%s)" % theirs[-1].title if theirs[-1].title else "") for theirs in self.buyers[:SHOWN_BUYERS]]
        more = len(self.buyers) - len(named)
        return "; ".join(named) + (" and %d more" % more if more else "")


def purchases_by_company(purchases, filed_days, first, end):
    """The purchases filed from the first day to the day before the end, by company: {cik: [Purchase, ...]}. filed_days is the day each was filed."""
    companies = {}
    for purchase in purchases[bisect.bisect_left(filed_days, first):bisect.bisect_left(filed_days, end)]:
        companies.setdefault(purchase.cik, []).append(purchase)
    return companies


# ---------------------------------------------------------------------------
# The screen
# ---------------------------------------------------------------------------

COLUMNS = ["ticker", "company", "insiders", "routine", "bought ($K)", "of market cap %", "CEO or CFO", "last filed", "average price", "price",
           "price over theirs %", "market cap ($M)", "dollar volume a day", "value rank", "quality rank", "momentum %", "who"]


def average_price(buying, price, credentials_path, ticker, end, who):
    """What the buyers paid a share, on average, as the shares are now. If the price now is far from it, there may have been a split since: Financial Modeling Prep
    is asked, and each purchase made before one is counted as the shares it has become. None if it can't say."""
    paid = buying.dollars / buying.shares
    if not price or 1 / MAYBE_A_SPLIT < price / paid < MAYBE_A_SPLIT:
        return paid
    try:
        splits = splits_of(credentials_path, ticker, who)
    except LispError:
        splits = None
    if splits is None:
        return None
    shares = 0.0
    for purchase in (one for theirs in buying.buyers for one in theirs):
        shares += purchase.shares * math.prod(ratio for day, ratio in splits if purchase.traded < day < end)
    return buying.dollars / shares


def price_over(price, paid):
    """How far the price is above what they paid, in percent; None if it isn't known, or the two are so far apart that they can't be of the same share: a
    foreign company's insiders buy its ordinary shares, and an ADS here may stand for ten of them."""
    if not price or not paid or not 1 / NOT_THE_SAME_SHARE < price / paid < NOT_THE_SAME_SHARE:
        return None
    return PERCENT * (price / paid - 1)


def tickers_by_company(credentials_path, who):
    """{cik: [ticker, ...]} for the companies whose stock trades, as the SEC lists them, with a class of shares written as company-screen does (BRK.B)."""
    tickers = {}
    for entry in lisp_sec.sec_download(lisp_sec.TICKERS_URL, credentials_path, who).values():
        tickers.setdefault(int(entry["cik_str"]), []).append(str(entry["ticker"]).replace("-", "."))
    return tickers


def stocks_by_ticker(table, who):
    """The rows of a company-screen, {ticker: {column: value}}, an empty number as None."""
    columns = {str(name): column_values(vector) for name, vector in table_columns(table, who)}
    missing = [name for name in ("ticker", "market cap ($M)", "price") if name not in columns]
    if missing:
        raise LispError("%s: :stocks is a table from company-screen; this one has no column %s" % (who, missing[0]))
    return {str(row["ticker"]): {name: number_or_none(value) if name != "ticker" else value for name, value in row.items()}
            for row in (dict(zip(columns, values)) for values in zip(*columns.values()))}


def stocks_from_schwab(credentials_path, tickers, who):
    """The same, of what Schwab says alone, for when there is no company-screen: the price, the market value and the volume."""
    return {ticker: {"price": facts.price, "market cap ($M)": facts.market_value / MILLION if facts.market_value else None,
                     "dollar volume a day": facts.dollar_volume}
            for ticker, facts in lisp_company_screen.market_facts(credentials_path, tickers, who).items()}


def number_or_none(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def insider_screen(credentials_path, *options):
    """(insider-screen creds [:stocks table :day d :days 90 :least-bought 10000 :purchases db]) -- the companies whose officers and directors have bought its shares in
    the market with their own money, by the forms filed in the last :days: a table with a row for each company, those with the most buyers first.
    The purchases are in the database on Cloudflare, which is brought up to date every day (:purchases gives another, as the path of a file). Every size
    of company is there, down to the smallest. The price, market value and trading volume are Schwab's. :stocks, a table from company-screen, gives them
    instead, with the ranks and the momentum, and keeps its companies only. :day gives the screen as it would have been on a day in the past (then
    :stocks should be a company-screen-as-of that day, or there are no prices).

    The columns: ticker, company, insiders (how many different ones bought), routine (how many of those buy in the same month every year, which says little),
    bought ($K), of market cap %, CEO or CFO (which of them bought), last filed, average price (what they paid, allowing for splits since), price, price over theirs %, market
    cap ($M), dollar volume a day (how much of the stock trades: what you would buy should be a small part of it), value rank, quality rank, momentum %
    (from :stocks), and who (the largest buyers).

    Left out: purchases under plans set up in advance or that buy every month, purchases in offerings, those of funds and of owners who are neither
    officers nor directors, those reported more than 30 days late, and buyers of less than :least-bought dollars in all."""
    who = "insider-screen"
    given = keyword_options(options, ("stocks", "day", "days", "least-bought", "purchases"), who)
    days = days_argument(given.get("days", DAYS_BACK), who)
    least_bought = amount_argument(given.get("least-bought", LEAST_BOUGHT), who, ":least-bought")
    end = date_argument(given["day"], who, ":day") if "day" in given else datetime.date.today() + datetime.timedelta(days=1)
    stocks = stocks_by_ticker(given["stocks"], who) if "stocks" in given else None
    tickers = tickers_by_company(credentials_path, who)
    first = end - datetime.timedelta(days=days)
    purchases = read_purchases(insiders_database(credentials_path, who, given.get("purchases")), first, end, who)
    found = purchases_by_company(purchases, [one.filed for one in purchases], first, end)
    traded = {}                                 # {ticker: its company's purchases}
    for cik, theirs in found.items():
        ticker = next((one for one in tickers.get(cik, []) if stocks is None or one in stocks), None)
        if ticker is not None:
            traded[ticker] = theirs
    if stocks is None:
        stocks = {} if "day" in given else stocks_from_schwab(credentials_path, sorted(traded), who)
    rows = []
    for ticker, theirs in traded.items():
        stock = stocks.get(ticker, {})
        value = stock["market cap ($M)"] * MILLION if stock.get("market cap ($M)") else None
        buying = Buying(theirs, least_bought, value)
        if not buying.buyers:
            continue
        price = stock.get("price")
        paid = average_price(buying, price, credentials_path, ticker, end, who)
        chiefs = ", ".join(name for name, bought in (("CEO", buying.chief_executive), ("CFO", buying.chief_financial)) if bought)
        filed = buying.last_filed
        rows.append((ticker, theirs[-1].company, len(buying.buyers), buying.routine_buyers, buying.dollars / THOUSAND,
                     PERCENT * buying.dollars / value if value else None, chiefs, LispDate(filed.year, filed.month, filed.day), paid, price,
                     price_over(price, paid), stock.get("market cap ($M)"), stock.get("dollar volume a day"),
                     stock.get("value rank"), stock.get("quality rank"), stock.get("momentum %"), buying.who()))
    rows.sort(key=lambda row: (-(row[2] - row[3]), -row[4]))
    return table_from_tuples(rows, COLUMNS)


def amount_argument(amount, who, option):
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount < 0:
        raise LispError("%s: %s is a number of dollars, 0 or more" % (who, option))
    return float(amount)


def days_argument(days, who):
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= MOST_DAYS_BACK:
        raise LispError("%s: :days is a whole number of days, from 1 to %d" % (who, MOST_DAYS_BACK))
    return days


# ---------------------------------------------------------------------------
# Whether it would have helped
# ---------------------------------------------------------------------------

# The rules, each a question of a company's Buying. They were chosen before any was tried.
RULES = [("one insider or more", lambda buying: buying.other_buyers >= 1),
         ("two insiders or more", lambda buying: buying.other_buyers >= 2),
         ("three insiders or more", lambda buying: buying.other_buyers >= 3),
         ("the CEO or CFO", lambda buying: buying.other_buyers >= 1 and (buying.chief_executive or buying.chief_financial)),
         ("routine buyers only", lambda buying: buying.other_buyers == 0 and buying.routine_buyers >= 1)]
# Market values in millions of dollars, and what it is assumed to cost to buy, or to sell, a stock of that size, in percent of the price: half of the
# spread between bid and ask, and what your own order moves the price
SIZES = [("all", 0, math.inf), ("under $25M", 0, 25), ("$25M to $100M", 25, 100), ("$100M to $300M", 100, 300), ("$300M to $1B", 300, 1000), ("$1B to $5B", 1000, 5000),
         ("over $5B", 5000, math.inf)]
COSTS = [(25, 4.0), (100, 2.0), (300, 1.0), (1000, 0.4), (5000, 0.15), (math.inf, 0.05)]
NEAREST_IN_SIZE = 100
LEAST_PRICE = 1.0                               # dollars: below it, the step from the bid to the ask alone is a large return
FEWEST_CHOSEN = 5                               # a month with fewer stocks than this says nothing of a rule
FEWEST_MONTHS = 24
SCREEN_TABLE = re.compile(r"^screen (\d{4}-\d\d-\d\d)$")
# (Names in brackets, since SQLite takes one in double quotes that the table hasn't for a text.)
SCREEN_SQL = "SELECT ticker, [market cap ($M)], price, [price as it traded], [stopped trading], [value when it stopped] FROM [screen %s]"
RESULT_COLUMNS = ["rule", "size", "months", "stocks a month", "return a month %", "same size %", "better %", "standard error", "better after costs %",
                  "months better %"]


def cost_of(market_cap):
    """What buying, or selling, a stock of this market value (in millions) is assumed to cost, as a percent of its price."""
    return next(cost for below, cost in COSTS if market_cap < below)


class PastScreen:
    """The stocks of a past screen: each one's market value (in millions), price (on the footing of today's shares, as in every screen), price as it traded
    that day, and how it ended, if it has."""

    def __init__(self, day, rows):
        self.day = day
        self.stocks = {ticker: (market_cap, price, as_it_traded, datetime.date.fromisoformat(stopped[:10]) if stopped else None, value_at_end)
                       for ticker, market_cap, price, as_it_traded, stopped, value_at_end in rows if market_cap is not None and price}


def read_screens(path, who):
    """The screens that company-screen-backtest has saved in the file, oldest first."""
    conn = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        names = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        days = sorted(found.group(1) for found in map(SCREEN_TABLE.match, names) if found)
        screens = [PastScreen(datetime.date.fromisoformat(day),
                              conn.execute(SCREEN_SQL % day).fetchall())
                   for day in days]
    except sqlite3.OperationalError as problem:
        raise LispError("%s: %s was made by an older company-screen-backtest (%s). Make it again" % (who, path, problem))
    finally:
        conn.close()
    if len(screens) <= FEWEST_MONTHS:
        raise LispError("%s: %s has %d past screens, and it takes more than %d. Make them with company-screen-backtest" % (who, path, len(screens), FEWEST_MONTHS))
    return screens


def read_prices_and_gone(database):
    """The database's weekly closes, {ticker: {Monday: close}}, and the companies of the stocks that no longer trade, {cik: [ticker, ...]}."""
    closes, gone = {}, {}
    conn = sqlite3.connect("file:%s?mode=ro" % database, uri=True)
    try:
        for ticker, week, close in conn.execute("SELECT ticker, period, close FROM weekly_prices WHERE close > 0"):
            closes.setdefault(ticker, {})[datetime.date.fromisoformat(week)] = close
        for ticker, cik in conn.execute("SELECT ticker, cik FROM delisted_stocks"):
            gone.setdefault(int(cik), []).append(ticker)
    finally:
        conn.close()
    return closes, gone


def month_returns(screen, following, closes, least_price):
    """What each stock of a screen returned by the day of the next one, as percents, {ticker: percent}: by the two screens' prices; or, for one that
    isn't in the next, by what its holders got when it stopped trading, or its price in the database."""
    returns = {}
    for ticker, (_, price, as_it_traded, stopped, value_at_end) in screen.stocks.items():
        if as_it_traded < least_price:
            continue
        if ticker in following.stocks:
            after = following.stocks[ticker][1]
        elif stopped and stopped <= following.day and value_at_end is not None:
            after = value_at_end
        else:
            weeks = closes.get(ticker, {})
            then, later = close_before(weeks, screen.day), close_before(weeks, following.day)
            after = price * later / then if then and later else None       # (on the footing of the screen's price, if a split has moved it since)
        if after is not None:
            returns[ticker] = PERCENT * (after / price - 1)
    return returns


def same_size_returns(screen, returns):
    """What the stocks nearest to each in market value returned, on average, without itself: {ticker: percent}."""
    in_order = sorted(returns, key=lambda ticker: screen.stocks[ticker][0])
    sums = [0.0]
    for ticker in in_order:
        sums.append(sums[-1] + returns[ticker])
    width = min(NEAREST_IN_SIZE + 1, len(in_order))
    peers = {}
    for place, ticker in enumerate(in_order):
        first = min(max(place - width // 2, 0), len(in_order) - width)
        peers[ticker] = (sums[first + width] - sums[first] - returns[ticker]) / (width - 1)
    return peers


def insider_screen_backtest(credentials_path, screens_path, *options):
    """(insider-screen-backtest creds screens [:database db :days 90 :least-price 1 :purchases db]) -- whether the stocks whose insiders were buying did better than others of the same size:
    a table with a row for each rule (one insider or more who bought in the :days before, two, three, the CEO or CFO, routine buyers only) and each size of
    company. On the first of each month the rule chooses by the forms filed before it, and the stocks are held for a month, each counting the same. Stocks
    that sold for under :least-price dollars are left out: for them the step from the bid to the ask alone looks like a large return.
    screens is the file of past screens that company-screen-backtest makes; and :database, the file of long weekly prices that it used, for the stocks that
    left the screens. The purchases are in the database on Cloudflare, unless :purchases gives another.

    The columns: rule, size, months (those with 5 stocks or more), stocks a month, return a month % (what the price gained, without
    dividends), same size % (of the 100 stocks nearest to each in market value), better % (the difference), standard error (of the average
    difference; a difference of less than two of them may be luck), better after costs % (after an assumed cost of trading, from 0.05% of the price for a company over $5
    billion to 4% for one under $25 million, each way), and months better %."""
    who = "insider-screen-backtest"
    given = keyword_options(options, ("database", "days", "least-price", "purchases"), who)
    days = days_argument(given.get("days", DAYS_BACK), who)
    least_price = amount_argument(given.get("least-price", LEAST_PRICE), who, ":least-price")
    if "database" not in given:
        raise LispError("%s: :database is the file of weekly prices that company-screen-backtest used" % who)
    screens = read_screens(str(screens_path), who)
    closes, gone = read_prices_and_gone(str(given["database"]))
    tickers = tickers_by_company(credentials_path, who)
    for cik, theirs in gone.items():
        tickers.setdefault(cik, []).extend(theirs)
    purchases = read_purchases(insiders_database(credentials_path, who, given.get("purchases")), screens[0].day - datetime.timedelta(days=days),
                               screens[-1].day, who)
    filed_days = [one.filed for one in purchases]
    results = {(rule, size): RuleResults() for rule, _ in RULES for size, _, _ in SIZES}
    for screen, following in zip(screens, screens[1:]):
        returns = month_returns(screen, following, closes, least_price)
        peers = same_size_returns(screen, returns)
        found = purchases_by_company(purchases, filed_days, screen.day - datetime.timedelta(days=days), screen.day)
        buying_of = {}
        for cik, theirs in found.items():
            ticker = next((one for one in tickers.get(cik, []) if one in returns), None)
            if ticker:
                buying_of[ticker] = Buying(theirs, LEAST_BOUGHT, screen.stocks[ticker][0] * MILLION)
        for rule, chooses in RULES:
            chosen = [ticker for ticker, buying in buying_of.items() if chooses(buying)]
            for size, least, most in SIZES:
                of_the_size = {ticker: screen.stocks[ticker][0] for ticker in chosen if least <= screen.stocks[ticker][0] < most}
                results[rule, size].add_month(of_the_size, returns, peers)
    return table_from_tuples([(rule, size) + results[rule, size].row() for rule, _ in RULES for size, _, _ in SIZES], RESULT_COLUMNS)


class RuleResults:
    """How the stocks that a rule chose did, month by month."""

    def __init__(self):
        self.held = {}                          # the last month's stocks, {ticker: market value in millions}
        self.counts, self.returns, self.peers, self.costs = [], [], [], []

    def add_month(self, chosen, returns, peers):
        """chosen: {ticker: market value in millions}. A month with too few stocks isn't counted."""
        if len(chosen) >= FEWEST_CHOSEN:
            bought = [cost_of(value) for ticker, value in chosen.items() if ticker not in self.held]
            sold = [cost_of(value) for ticker, value in self.held.items() if ticker not in chosen]
            self.counts.append(len(chosen))
            self.returns.append(statistics.fmean(returns[ticker] for ticker in chosen))
            self.peers.append(statistics.fmean(peers[ticker] for ticker in chosen))
            self.costs.append((sum(bought) + sum(sold)) / len(chosen))
        self.held = chosen

    def row(self):
        """The table's figures: months, stocks, return, same size, better, standard error, better after costs, months better."""
        months = len(self.counts)
        if months < FEWEST_MONTHS:
            return (months,) + (None,) * 7
        better = [mine - theirs for mine, theirs in zip(self.returns, self.peers)]
        average = statistics.fmean(better)
        return (months, statistics.fmean(self.counts), statistics.fmean(self.returns), statistics.fmean(self.peers), average,
                statistics.stdev(better) / math.sqrt(months), average - statistics.fmean(self.costs), PERCENT * sum(one > 0 for one in better) / months)


BUILTINS = {
    "insider-screen": insider_screen,
    "insider-screen-backtest": insider_screen_backtest,
}
