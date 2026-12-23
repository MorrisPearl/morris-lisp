"""company-screen as it would have been on a day in the past, for the Lisp interpreter: to see whether a way of choosing stocks from it would have
chosen well (company-screen-backtest, in lib/company_screens.lsp).

  (company-screen-as-of creds date [:least-market-cap m :dividends #t :database path])

The table has company-screen's columns, worked out only from what was known on the day:

  The SEC's figures: only the periods whose reports had been filed before the day: a period is known from the first quarterly or annual
      report the company filed after it ended, as EDGAR's index of filings has it. For a company not in the index, from a week after the
      deadline: 45 days after a quarter, 90 after a year (lisp_company_screen.AsOf). (The SEC's frames have each figure as it was last
      filed, so a figure restated since then is the new one.)
  The price: the close of the last week that ended before the day, from the database's weekly prices (which go back three years).
  The market value: today's, moved by the price since the day, and by the change in the number of shares (the SEC's diluted shares of the
      latest quarter known on the day, against the latest now, allowing for the splits since, as Financial Modeling Prep lists them). A
      stock the SEC has no diluted shares of, then or now (mostly foreign companies, whose figures it hasn't), or whose number of shares
      changed more than 4 times over (a mistake in the SEC's figures, a split FMP doesn't list, or a company
      that has issued shares by the billion) is left out of that day's screen, since its market value then can't be told; if FMP can't
      say what splits there were, a change of more than a third is taken for a split, and not counted.
  Splits Schwab missed: when a week's move is about what a split FMP lists would make it, the prices before it are put on the footing of
      the shares after it, as the updater on Cloudflare does for the last three years.
  Momentum and volatility: as company-screen has them, from the prices up to the day.
  The dividend yield: the dividends of the year before the day (Financial Modeling Prep's, adjusted for splits), over the price.

What it can't know, and leaves empty: what analysts said (estimates, ratings, targets) and when the company reported, the trading volume, the
gross margin, the current ratio and beta (Schwab's, of today), and the income check (Schwab's earnings per share of today).

The stocks that no longer trade: if the database has the table delisted_stocks (delisted-stocks-update, in lisp_delisted_stocks.py, makes it,
with their weekly prices), each of them that still traded on the day is in the table too, valued at the SEC's shares then times the price, and
three columns say what became of it: "stopped trading" (its last day), "how it ended" ("bankrupt", "bought", "renamed" or "other"), and "value when it
stopped" (what a holder got for a share). They are hindsight, for company-screen-results to count its return, and not for choosing. Without
the table, only today's stocks are in it: their returns are of the survivors, better than anyone could have had.

What it gets wrong, and how:
  The industries are as the database has them today.
  A stock whose weekly prices don't fit Schwab's range of the last 52 weeks today (a split the prices don't allow for: see
      lisp_company_screen_prices.py) is left out.
  A stock whose price rose WILD_WEEK times over in one week, or fell to 1 over that, in the year before the day, is left out of that day's
      screen: nearly always a reverse split the prices don't allow for (tiny companies do them again and again), or two companies' prices
      under one ticker; and if not, a stock this screen isn't for.
"""

import datetime

import lisp_company_screen as screen
import lisp_company_screen_prices as moves
import lisp_financial_peers
import lisp_fmp
import lisp_sec
from lisp_core import LispError, keyword_options
from lisp_core import date_argument
from lisp_tables import table_from_tuples

# The names a company's shares may be under, the first it has being used: diluted, or as many companies say, basic and diluted in one, or basic
SHARES_CONCEPTS = ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
                   "WeightedAverageNumberOfSharesOutstandingBasic")
SHARES_QUARTERS_READ = 12                       # the quarters looked in for a company's shares: three years
SHARES_CHANGE_AT_MOST = 1.33                    # without FMP's splits: a bigger change in the number of shares (up or down) is a split
SHARES_CHANGE_WITH_SPLITS_AT_MOST = 4.0         # with them: a stock whose shares changed more than this isn't valued
SPLIT_AT_LEAST = 1.25                           # a split this big (or 1 over it), not a small stock dividend, is looked for in the prices
WILD_WEEK = 5.0                                 # a week's move up (or down, to 1 over it) this big leaves a stock out, as above
MISSED_SPLIT_SLACK = 1.25                       # a week's move within this factor of what a split would make is the split's
WEEKDAYS_TO_THE_CLOSE = 4                       # a week's close is on its Friday, 4 days after the Monday it is kept under
A_YEAR = datetime.timedelta(days=365)
FILINGS_READ = datetime.timedelta(days=4 * 365)  # the filings read: from long enough before the day for the oldest figures read,
FILINGS_AFTER = datetime.timedelta(days=200)     # to long enough after it that a report filed late is seen to be late
EARLIEST_PRICES = datetime.timedelta(days=7 * (moves.WEEKS_IN_A_YEAR + 6))    # prices read before the earliest day, for its momentum
PERCENT = 100.0

ALL_PRICES_SQL = """
    SELECT ticker, period, close FROM weekly_prices WHERE period >= ?"""
DELISTED_SQL = """
    SELECT ticker, cik, name, industry, last_day, ended, value_at_end FROM delisted_stocks"""
ENDING_COLUMNS = ["stopped trading", "how it ended", "value when it stopped"]


class Delisted:
    """A stock that no longer trades, as delisted_stocks has it."""

    def __init__(self, row):
        self.ticker, self.cik, self.name, self.industry, last_day, self.ended, self.value_at_end = row
        self.ticker, self.cik, self.last_day = str(self.ticker), int(self.cik), moves.day(last_day)

# What doesn't change from one day in the past to another, kept for the rest of the day: today's market values, prices, and weekly prices.
_today_cache = {}


def close_before(closes, day):
    """The close of the last week that ended before the day, from {Monday: close}; None if there is none, or it is too old (lisp_company_screen_prices.
    MOST_OLD) for a stock that traded then."""
    weeks = [week for week in closes if week + datetime.timedelta(days=WEEKDAYS_TO_THE_CLOSE) < day]
    if not weeks or max(weeks) < day - moves.MOST_OLD:
        return None
    return closes[max(weeks)]


def wild(closes, day):
    """Whether the weekly closes ({Monday: close}) before the day moved WILD_WEEK times over, up or down, in one week of the year before it."""
    weeks = sorted(week for week in closes if day - A_YEAR <= week < day)
    return any(not 1 / WILD_WEEK < closes[after] / closes[before] < WILD_WEEK for before, after in zip(weeks, weeks[1:]))


def value_from_shares(shares, splits, price):
    """A company's market value from its shares (the SEC's: (shares, the day of the quarter's end)) and its price then, which is on the footing
    of the shares after any later split: the shares are counted as they would be after the splits since the quarter's end."""
    count, end = shares
    for day, ratio in splits or []:
        if day > end:
            count *= ratio
    return count * price


class Today:
    """What is known now, for every stock: its industry, Schwab's market value and price at the last close and its 52-week range, its weekly
    closes, and the SEC's latest shares."""

    def __init__(self, credentials_path, database, who):
        industry_rows, _ = lisp_financial_peers.read_tables(database, who)
        self.industry_of = {str(ticker): str(industry) for ticker, industry in industry_rows}
        self.fundamentals = screen.schwab_fundamentals(credentials_path, sorted(self.industry_of), who)
        self.quotes = screen.schwab_quotes(credentials_path, list(self.fundamentals), who)
        self.closes = {}
        for ticker, period, close in moves.rows_of(database, ALL_PRICES_SQL, ("2000-01-01",), who):
            if close is not None and close > 0:
                self.closes.setdefault(str(ticker), {})[moves.day(period)] = float(close)
        self.delisted = {str(row[0]): Delisted(row) for row in moves.rows_of(database, DELISTED_SQL, (), who)}
        # Every stock's prices start when those of the stocks that trade today do: the ones that stopped trading may have older ones
        # (FMP's), and with them alone would have a momentum in the first year, so that only they could be chosen by it.
        firsts = [min(weeks) for ticker, weeks in self.closes.items() if ticker in self.fundamentals]
        if firsts:
            start = max(set(firsts), key=firsts.count)          # (the week most of them start)
            self.closes = {ticker: {week: close for week, close in weeks.items() if week >= start} for ticker, weeks in self.closes.items()}
            self.closes = {ticker: weeks for ticker, weeks in self.closes.items() if weeks}
        self.splits = {ticker: splits_of(credentials_path, ticker, who) for ticker in list(self.fundamentals) + list(self.delisted)
                       if ticker in self.closes}
        for ticker, gone in self.delisted.items():          # (a ticker of a stock that stopped trading may be another company's since)
            if self.splits.get(ticker):
                self.splits[ticker] = [(when, ratio) for when, ratio in self.splits[ticker] if when <= gone.last_day]
        for ticker, splits in self.splits.items():
            self.closes[ticker] = allow_for_missed_splits(self.closes[ticker], splits or [])
        self.shares_now = latest_shares(credentials_path, screen.AsOf(), who)

    def price_now(self, ticker):
        return screen.positive((self.quotes.get(ticker) or {}).get("quote", {}).get("closePrice"))

    def fits_the_range(self, ticker):
        """Whether the weekly prices fit Schwab's range of the last 52 weeks (they are all of one footing: see lisp_company_screen_prices.py)."""
        weeks, fundamental = self.closes.get(ticker), self.fundamentals.get(ticker, {})
        if not weeks or max(weeks) < screen.today() - moves.MOST_OLD:
            return False
        return moves.PriceFacts(weeks, screen.today()).fit_the_range(screen.positive(fundamental.get("low52")),
                                                                      screen.positive(fundamental.get("high52")))


def today_for(credentials_path, database, who):
    key = (credentials_path, str(database), screen.today())
    if key not in _today_cache:
        _today_cache.clear()
        _today_cache[key] = Today(credentials_path, database, who)
    return _today_cache[key]


def latest_shares(credentials_path, as_of, who):
    """Each company's shares of the latest quarter known as of the day, and the day that quarter ended: {cik: (shares, day)}, under the first of
    SHARES_CONCEPTS it has."""
    quarters = ["CY%dQ%d" % quarter for quarter in as_of.calendar_quarters(SHARES_QUARTERS_READ)]
    shares = {}
    for concept in SHARES_CONCEPTS:
        found = screen.amounts_by_company(credentials_path, concept, quarters, who, as_of, unit="shares")
        for cik, amounts in found.items():
            if cik not in shares and amounts[0].value > 0:
                shares[cik] = (amounts[0].value, amounts[0].end)
    return shares


def splits_of(credentials_path, ticker, who):
    """The stock's splits, as Financial Modeling Prep lists them: [(day, how many shares for one)], oldest first; None if FMP can't say."""
    try:
        listed = lisp_fmp.fmp_list(credentials_path, "/stable/splits", {"symbol": lisp_fmp.fmp_symbol(ticker)}, who)
    except LispError as problem:
        if "doesn't cover" in str(problem):
            return None
        raise
    return sorted((moves.day(split["date"]), float(split["numerator"]) / float(split["denominator"])) for split in listed
                  if split.get("date") and split.get("numerator") and split.get("denominator"))


def allow_for_missed_splits(closes, splits):
    """The weekly closes ({Monday: close}), with those before each split whose week moved by about what the split would make it (the
    split's ratio, more or less MISSED_SPLIT_SLACK) put on the footing of the shares after it. Small stock dividends are left alone."""
    closes = dict(closes)
    for day, ratio in splits:
        if 1 / SPLIT_AT_LEAST < ratio < SPLIT_AT_LEAST:
            continue
        before = [week for week in closes if week + datetime.timedelta(days=WEEKDAYS_TO_THE_CLOSE) < day]
        after = [week for week in closes if week + datetime.timedelta(days=WEEKDAYS_TO_THE_CLOSE) >= day]
        if not before or not after:
            continue
        move = closes[min(after)] / closes[max(before)]
        if 1 / MISSED_SPLIT_SLACK < move * ratio < MISSED_SPLIT_SLACK:
            for week in before:
                closes[week] /= ratio
    return closes


def shares_change(then, now, splits):
    """How many times as many shares there were then as now: then is (shares, the day of the quarter's end), now the same, and splits the
    stock's splits (or None if they aren't known). None if either number of shares isn't known, or the change is too big to believe
    (SHARES_CHANGE_WITH_SPLITS_AT_MOST): the stock's market value then can't be told."""
    if not then or not now:
        return None
    shares_then, then_end = then
    if splits is None:
        change = shares_then / now[0]
        return change if 1 / SHARES_CHANGE_AT_MOST <= change <= SHARES_CHANGE_AT_MOST else 1.0
    for day, ratio in splits:
        if day > then_end:
            shares_then *= ratio                # (as many shares then, counted as they would be after the split)
    change = shares_then / now[0]
    return change if 1 / SHARES_CHANGE_WITH_SPLITS_AT_MOST <= change <= SHARES_CHANGE_WITH_SPLITS_AT_MOST else None


def dividend_yield(credentials_path, ticker, day, price, who):
    """The dividends paid on the stock in the year before the day (their ex-dates), over its price then, in percent: Financial Modeling Prep's,
    adjusted for splits as the prices are. 0 if it paid none."""
    try:
        paid = lisp_fmp.fmp_list(credentials_path, "/stable/dividends", {"symbol": lisp_fmp.fmp_symbol(ticker)}, who)
    except LispError as problem:
        if "doesn't cover" in str(problem):
            return 0.0
        raise
    total = sum(float(record.get("adjDividend") or 0) for record in paid
                if record.get("date") and day - A_YEAR <= moves.day(record["date"]) < day)
    return PERCENT * total / price


def company_screen_as_of(credentials_path, day, *options):
    """(company-screen-as-of creds date [:least-market-cap 0 :dividends #t :database path]) -- the table company-screen would have made on a day
    in the past, from what was known then (see lisp_company_screen_history.py): the SEC's figures of the periods whose reports had been filed
    before it (by EDGAR's index of filings; a week after the deadline, for a company not in it), the close of the week before it, and momentum and volatility to then; with the stocks that no longer trade, if the database has
    them (delisted-stocks-update), and three columns of how each ended, which are hindsight, for company-screen-results; and empty columns for what can't be known (analysts, the volume, and Schwab's ratios and income check). The
    momentum needs a year of the database's weekly prices before the day. :least-market-cap is in dollars, of the day; :dividends #f leaves out
    the dividend yields, which take a request to Financial Modeling Prep for each stock (kept for a day). You need to be signed in to Schwab."""
    who = "company-screen-as-of"
    given = keyword_options(options, ("least-market-cap", "dividends", "database"), who)
    day = date_argument(day, who, "the date")
    if day >= screen.today():
        raise LispError("%s: %s isn't in the past: for today, use company-screen" % (who, day))
    least = float(given.get("least-market-cap", 0.0))
    database = lisp_financial_peers.find_database(given.get("database"), who, credentials_path)
    now = today_for(credentials_path, database, who)
    as_of = screen.AsOf(day, lisp_sec.report_filing_days(credentials_path, day - FILINGS_READ, min(day + FILINGS_AFTER, screen.today()), who))
    sec = screen.SecFigures(credentials_path, who, as_of)
    shares_then = latest_shares(credentials_path, as_of, who)

    closes_then = {ticker: {week: close for week, close in weeks.items() if week + datetime.timedelta(days=WEEKDAYS_TO_THE_CLOSE) < day}
                   for ticker, weeks in now.closes.items()}
    price_facts = {ticker: moves.PriceFacts(weeks, day) for ticker, weeks in closes_then.items()
                   if weeks and max(weeks) >= day - moves.MOST_OLD}
    momentum_ranks = moves.momentum_ranks(price_facts)

    companies = []
    for ticker, fundamental in now.fundamentals.items():
        price_then = close_before(now.closes.get(ticker, {}), day)
        price_now, value_now = now.price_now(ticker), screen.positive(fundamental.get("marketCap"))
        if price_then is None or price_now is None or value_now is None or not now.fits_the_range(ticker) or wild(closes_then[ticker], day):
            continue
        cik = sec.cik_of.get(ticker)
        change = shares_change(shares_then.get(cik), now.shares_now.get(cik), now.splits.get(ticker))
        if change is None:
            continue
        value_then = value_now * price_then / price_now * change
        then = {"marketCap": value_then, "dividendYield": 0.0}
        answer = {"quote": {"lastPrice": price_then, "closePrice": price_then}, "reference": now.quotes[ticker].get("reference") or {}}
        answer["reference"] = {"description": answer["reference"].get("description"), "exchangeName": answer["reference"].get("exchangeName")}
        companies.append(screen.Company(ticker, now.industry_of[ticker], then, answer, sec, None, price_facts.get(ticker),
                                        momentum_ranks.get(ticker)))
    for ticker, gone in now.delisted.items():
        price_then = close_before(now.closes.get(ticker, {}), day)
        if gone.last_day < day or price_then is None or gone.cik not in shares_then or wild(closes_then[ticker], day):
            continue
        then = {"marketCap": value_from_shares(shares_then[gone.cik], now.splits.get(ticker), price_then), "dividendYield": 0.0}
        answer = {"quote": {"lastPrice": price_then, "closePrice": price_then}, "reference": {"description": gone.name}}
        company = screen.Company(ticker, gone.industry, then, answer, sec, None, price_facts.get(ticker), momentum_ranks.get(ticker), cik=gone.cik)
        company.gone = gone
        companies.append(company)
    companies.sort(key=lambda c: -c.market_value)
    value_ranks = screen.combined_ranks(companies, screen.Company.value_measures)
    quality_ranks = screen.combined_ranks(companies, screen.Company.quality_measures)
    chosen = [(c, value, quality) for c, value, quality in zip(companies, value_ranks, quality_ranks) if c.market_value >= least]
    if given.get("dividends", True) is not False:
        for c, _, _ in chosen:
            c.fundamental["dividendYield"] = dividend_yield(credentials_path, c.ticker, day, c.price, who)
    rows = [screen.screen_row(c, value, quality, None) + ending_of(c) for c, value, quality in chosen]
    return table_from_tuples(rows, screen.SCREEN_COLUMNS + ENDING_COLUMNS)


def ending_of(company):
    """The columns of how a stock that no longer trades ended (ENDING_COLUMNS); empty for one that trades."""
    gone = getattr(company, "gone", None)
    if gone is None:
        return (None, None, float("nan"))
    return (gone.last_day.isoformat(), gone.ended, float(gone.value_at_end))


BUILTINS = {
    "company-screen-as-of": company_screen_as_of,
}
