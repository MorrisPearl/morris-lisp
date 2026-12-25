"""company-screen as it would have been on a day in the past, for the Lisp interpreter: to see whether a way of choosing stocks from it would have
chosen well (company-screen-backtest, in lib/company_screens.lsp).

  (company-screen-as-of creds date [:least-market-cap m :dividends #t :database path])

The table has company-screen's columns, worked out only from what was known on the day:

  The SEC's figures: only the periods whose reports had been filed before the day: a period is known from the first quarterly or annual
      report the company filed after it ended, as EDGAR's index of filings has it. For a company not in the index, from a week after the
      deadline: 45 days after a quarter, 90 after a year (lisp_company_screen.AsOf). (The SEC's frames have each figure as it was last
      filed, so a figure restated since then is the new one.)
  The price: the close of the last week that ended before the day, from the database's weekly prices (which go back to December 2018).
  The market value: today's, moved by the price since the day, and by the change in the number of shares since, allowing for the splits, as Financial
      Modeling Prep lists them: only those after the filing that the SEC has the count from, since a count filed after a split allows for it already.
      A company with more than 4 times as many shares now is valued at its shares then times the price then. (Leaving it out would be hindsight: it is
      mostly the companies that did badly that issue so many.) A count too small for a company that trades was filed in thousands, and is made whole.
      The shares are counted in two ways, since companies make mistakes in both: those on the cover of the latest report filed before the day, and the
      diluted shares of the latest quarter known on it. The cover's are used, unless the value they give is more than twice that of the diluted ones,
      or less than half, and is also more than 10 times the public float, or less than half of it. Then the value nearer the public float is used. The
      public float is what the shares that insiders don't own were worth, in dollars, which a company gives on the cover of its annual report, moved by the price since. (If it had given none by the day, the first one after it tells which is the mistake.
      One more than 20 times, or less than a twentieth of, the median of those the company has given is a mistake itself, and isn't looked at.
      The diluted shares of a quarter that began before the stock was first traded aren't used: they are an average with the months when it had few. The cover's count may be a thousand times too big, or be of one class of shares of two. The diluted count
      may be a thousand times too big too, and that of a company that has just gone public is an average with the months before, when it had few shares.)
      Left out of that day's screen, since its market value then can't be told: a stock the SEC has no diluted shares of, then or now (mostly
      foreign companies, whose figures it hasn't), one that had more than 4 times as many shares then (a mistake in the SEC's figures, nearly always),
      one worth less than a twentieth of its stockholders' equity (another mistake, nearly always), and one worth more than 50 times its public float or
      less than a tenth of it, unless it is the float that is a thousand or a million times too big or too small. If FMP can't say what splits there were, a change of more than a third is taken for a
      split, and not counted.
  Splits Schwab missed: when a week's move is about what a split FMP lists would make it, the prices before it are put on the footing of
      the shares after it, as the updater on Cloudflare does for the splits it has seen (since September 2026).
  Splits FMP doesn't list (FuelCell Energy's of 2024, 1 for 30): when the count on the covers falls to less than a third, and stays there, and the price
      hasn't risen to match, the prices have been adjusted for a reverse split, and it is counted as one. (UNLISTED_SPLITS has one that this doesn't find.)
  Foreign companies whose traded share (an American depositary share) stands for several ordinary ones, which are what the SEC has the count of: for
      a stock that trades, Schwab's market value today allows for it; for one that has stopped, ORDINARY_SHARES_PER_TRADED says how many.
  Momentum and volatility: as company-screen has them, from the prices up to the day.
  The dividend yield: the dividends of the year before the day (Financial Modeling Prep's, adjusted for splits), over the price.

What it can't know, and leaves empty: what analysts said (estimates, ratings, targets) and when the company reported, the trading volume, the
gross margin, the current ratio and beta (Schwab's, of today), and the income check (Schwab's earnings per share of today).

The prices are on the footing of today's shares, so that they can be compared with those of other days. What a share sold for on the day is in one more
column, "price as it traded": a stock that has done a reverse split since sold for much less than its "price".

The stocks that no longer trade: if the database has the table delisted_stocks (the one on Cloudflare has: see lisp_delisted_stocks.py), with their
weekly prices, each of them that still traded on the day is in the table too, valued at the SEC's shares then times the price, and
three columns say what became of it: "stopped trading" (its last day), "how it ended" ("bankrupt", "bought", "renamed" or "other"), and "value when it
stopped" (what a holder got for a share). One whose ticker has a split listed more than a month after its last day is left out: its prices are adjusted for
the split of another company, which has the ticker now (as SunPower's has). They are hindsight, for company-screen-results to count its return, and not for choosing. Without
the table, only today's stocks are in it: their returns are of the survivors, better than anyone could have had.

What it gets wrong, and how:
  The industries are as the database has them today.
  A stock whose weekly prices don't fit Schwab's range of the last 52 weeks today (a split the prices don't allow for: see
      lisp_company_screen_prices.py) is left out.
  A stock whose price rose WILD_WEEK times over in one week, or fell to 1 over that, in the year before the day, is left out of that day's
      screen: nearly always a reverse split the prices don't allow for (tiny companies do them again and again), or two companies' prices
      under one ticker; and if not, a stock this screen isn't for.
"""

import collections
import datetime
import statistics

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
SHARES_CHANGE_WITH_SPLITS_AT_MOST = 4.0         # with them: with a bigger change, today's value is no guide to the value then
IN_THOUSANDS = 1 / 250                          # with no split since, a count this small beside today's was filed in thousands
FEWEST_SHARES = 500_000                         # an exchange wants more than this in the public's hands: a smaller count was filed in thousands
THOUSAND = 1000
EARLIEST_SHARES = datetime.date(2015, 1, 1)     # the filings whose days are read, to tell which splits a count of shares allows for
FIRST_COVERS_YEAR = 2017                        # the covers of reports are read from here: two years before the earliest screens
MOST_OLD_COVER = datetime.timedelta(days=400)   # the count on an older cover isn't used, nor
MOST_OLD_FLOAT = datetime.timedelta(days=730)   # an older public float (it is of the middle of a year, and given early in the next)
COVER_FILED_WITHIN = datetime.timedelta(days=14)              # a cover's count is of a few days before the report was filed
SHARES_AGREE_WITHIN = 2.0                       # when the values by the cover and by the diluted shares differ more than this, the float may decide
VALUE_OF_FLOATS_AT_MOST = 5.0                   # most companies are worth between 1 and 5 times their public float; one worth
FEWEST_FLOATS, MOST_FLOATS = 0.1, 50.0          # fewer or more times than these is a mistake, unless it is the float that is wrong, by one of
SCALES_OF_MISTAKES = (1e-6, 1e-3, 1e3, 1e6)     # these: then the value is, by the float put right, between
USUAL_FLOATS = (0.5, 10.0)                      # this few and this many times the float
FLOAT_OF_ITS_MEDIAN_AT_MOST = 20.0              # a float this many times the median of the company's own (or 1 over it) was mistyped
FALL_OF_A_SPLIT = 3.0                           # a count that falls to less than 1 over this from one cover to the next, and stays there: a split
SMALLEST_SPLIT = 1 / 500                        # (but not to less than this: that is a count filed in thousands)
COVERS_COMPARED = 3                             # (how many covers before and after are looked at, to see that it stays)
A_SPLIT_NEAR = datetime.timedelta(days=120)     # with a split listed this near, it is that one
UNLISTED_SPLITS = {"SUNE": [(datetime.date(2025, 4, 21), 1 / 200)]}     # (SUNation issued so many shares before it that its covers don't show the fall)
ORDINARY_SHARES_PER_TRADED = {                  # of the stocks that have stopped trading, on their last day, as their reports to the SEC say:
    "SHPG": 3, "MIXT": 25, "VRNA": 8,           # Shire, MiX Telematics, Verona Pharma
    "ORTX": 10, "FRLN": 15}                     # Orchard and Freeline Therapeutics (1 until March 10 and May 12, 2023: FMP lists the change as a split)
LEAST_PRICE_TO_BOOK = 0.05                      # a market value under this part of the stockholders' equity is a mistake (a price a thousandth of the
EQUITY_WORTH_COMPARING = 5e6                    # right one, say), if the equity is more than this many dollars
SPLIT_AT_LEAST = 1.25                           # a split this big (or 1 over it), not a small stock dividend, is looked for in the prices
WILD_WEEK = 5.0                                 # a week's move up (or down, to 1 over it) this big leaves a stock out, as above
MISSED_SPLIT_SLACK = 1.25                       # a week's move within this factor of what a split would make is the split's
WEEKDAYS_TO_THE_CLOSE = 4                       # a week's close is on its Friday, 4 days after the Monday it is kept under
A_WEEK = datetime.timedelta(days=7)
A_MONTH = datetime.timedelta(days=30)
A_QUARTER = datetime.timedelta(days=92)
A_YEAR = datetime.timedelta(days=365)
FILINGS_READ = datetime.timedelta(days=4 * 365)  # the filings read: from long enough before the day for the oldest figures read,
FILINGS_AFTER = datetime.timedelta(days=200)     # to long enough after it that a report filed late is seen to be late
EARLIEST_PRICES = datetime.timedelta(days=7 * (moves.WEEKS_IN_A_YEAR + 6))    # prices read before the earliest day, for its momentum
PERCENT = 100.0

ALL_PRICES_SQL = """
    SELECT ticker, period, close FROM weekly_prices WHERE period >= ?"""
DELISTED_SQL = """
    SELECT ticker, cik, name, industry, last_day, ended, value_at_end FROM delisted_stocks"""
PAST_COLUMNS = ["price as it traded", "stopped trading", "how it ended", "value when it stopped"]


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


# A company's shares, as the SEC has them: how many, the end of the quarter they are of, and the day the filing that says so was filed (None if it isn't
# known). That may be a year or more later, since a quarter's figure is given again beside the next year's.
Shares = collections.namedtuple("Shares", "count end filed")

# A company's public float, from the cover of an annual report: what the shares that insiders don't own were worth, the day it is of, and the day it was filed.
Float = collections.namedtuple("Float", "dollars end filed")


def as_counted_now(shares, splits):
    """How many shares they would be after all the stock's splits ([(day, how many for one)]) since. A filing made after a split counts the shares of
    the quarters before it as if it had been already, so only the splits after the filing are left to allow for. A count too small for a company that
    trades (FEWEST_SHARES) was filed in thousands, or millions -- unless a reverse split has made it small. None if there was a split since the
    quarter, and the day of the filing isn't known."""
    since = [(day, ratio) for day, ratio in splits or [] if day > shares.end]
    if since and shares.filed is None:
        return None
    not_counted = [(day, ratio) for day, ratio in since if day > shares.filed]
    reverse_split_counted = any(ratio < 1 and day <= shares.filed for day, ratio in since)
    count = shares.count
    if not reverse_split_counted:
        while count < FEWEST_SHARES:
            count *= THOUSAND
    for _, ratio in not_counted:
        count *= ratio
    return count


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
        self.first_week = max(set(firsts), key=firsts.count) if firsts else datetime.date.min       # (the week most of them start)
        self.closes = {ticker: {week: close for week, close in weeks.items() if week >= self.first_week} for ticker, weeks in self.closes.items()}
        self.closes = {ticker: weeks for ticker, weeks in self.closes.items() if weeks}
        self.splits = {ticker: splits_of(credentials_path, ticker, who) for ticker in list(self.fundamentals) + list(self.delisted)
                       if ticker in self.closes}
        for ticker, gone in self.delisted.items():          # (a ticker of a stock that stopped trading may be another company's since)
            splits = self.splits.get(ticker) or []
            if any(when > gone.last_day + A_MONTH for when, _ in splits):
                del self.closes[ticker], self.splits[ticker]                # (the prices are adjusted for the other company's split)
            elif splits:
                self.splits[ticker] = [(when, ratio) for when, ratio in splits if when <= gone.last_day]
        self.filed_on = lisp_sec.days_of_accessions(credentials_path, EARLIEST_SHARES, screen.today(), who)
        self.shares_now = latest_shares(credentials_path, screen.AsOf(), self.filed_on, who)
        self.covers = {cik: [counted._replace(filed=min(counted.filed, counted.end + COVER_FILED_WITHIN)) for counted in covers] for cik, covers in
                       from_covers(credentials_path, "EntityCommonStockSharesOutstanding", "shares", Shares, self.filed_on, who).items()}
        # (The SEC's frames have the last filing that gives a count, which may be a correction of the report, filed months after it.)
        self.floats = {cik: without_mistypes(floats) for cik, floats in
                       from_covers(credentials_path, "EntityPublicFloat", "USD", Float, self.filed_on, who).items()}
        cik_of = screen.ciks_of_tickers(credentials_path, who)      # (of the stocks that trade)
        for ticker, splits in self.splits.items():
            if splits is not None:
                gone = self.delisted.get(ticker)
                covers = self.covers.get(gone.cik if gone else cik_of.get(ticker), [])
                if gone:
                    covers = [cover for cover in covers if cover.end <= gone.last_day]      # (its buyer may hold all of a few shares after it)
                splits = sorted(splits + UNLISTED_SPLITS.get(ticker, []))
                splits = sorted(splits + unlisted_splits(covers, splits, self.closes[ticker]))
                self.splits[ticker] = splits
            self.closes[ticker] = allow_for_missed_splits(self.closes[ticker], splits or [])

    def traded_before(self, ticker, day):
        """Whether the stock was already traded on the day, as far as the weekly prices say: they start then, or with the others'."""
        first = min(self.closes[ticker])
        return first < day or first < self.first_week + A_MONTH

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


def latest_shares(credentials_path, as_of, filed_on, who):
    """Each company's Shares of the latest quarter known as of the day, under the first of SHARES_CONCEPTS it has: {cik: Shares}. filed_on is
    {accession number: the day it was filed}."""
    quarters = ["CY%dQ%d" % quarter for quarter in as_of.calendar_quarters(SHARES_QUARTERS_READ)]
    shares = {}
    for concept in SHARES_CONCEPTS:
        found = screen.amounts_by_company(credentials_path, concept, quarters, who, as_of, unit="shares")
        for cik, amounts in found.items():
            if cik not in shares and amounts[0].value > 0:
                shares[cik] = Shares(amounts[0].value, amounts[0].end, filed_on.get(amounts[0].accession))
    return shares


def from_covers(credentials_path, concept, unit, kind, filed_on, who):
    """What companies say on the covers of their reports, their shares or their public float: {cik: [Shares or Float (the kind), oldest first]}."""
    found = {}
    for year in range(FIRST_COVERS_YEAR, screen.today().year + 1):
        for quarter in range(1, screen.QUARTERS_PER_YEAR + 1):
            for cik, record in lisp_sec.frame(credentials_path, concept, "CY%dQ%dI" % (year, quarter), who, unit=unit, taxonomy="dei").items():
                filed = filed_on.get(record["accn"])
                if record["val"] and record["val"] > 0 and filed is not None:
                    found.setdefault(cik, []).append(kind(record["val"], moves.day(record["end"]), filed))
    for reported in found.values():
        reported.sort(key=lambda one: one.end)
    return found


def latest_known(reported, day, most_old):
    """The latest of a company's Shares or Floats that had been filed before the day, or None if it has none, or it is older than most_old."""
    known = [one for one in reported if one.filed < day and one.end >= day - most_old]
    return known[-1] if known else None


def without_mistypes(floats):
    """A company's Floats without those far from the median of them all: SolarEdge gave its float of 2021 as 15.1 (in
    billions), and Universal Display its of 2022 as $4.4 trillion."""
    median = statistics.median(one.dollars for one in floats)
    return [one for one in floats if 1 / FLOAT_OF_ITS_MEDIAN_AT_MOST <= one.dollars / median <= FLOAT_OF_ITS_MEDIAN_AT_MOST]


def float_near(floats, day, closes):
    """The latest Float that a company had filed before the day, or else the first it filed after; None if there is none within MOST_OLD_FLOAT. If the stock
    has a price of the day of any of them, only those are looked at: the others can't be moved to the day."""
    floats = [one for one in floats if close_before(closes, one.end + A_WEEK)] or floats
    later = [one for one in floats if one.filed >= day and one.end <= day + MOST_OLD_FLOAT]
    return latest_known(floats, day, MOST_OLD_FLOAT) or (later[0] if later else None)


def unlisted_splits(covers, splits, closes):
    """The reverse splits that FMP doesn't list (see the top of this file), from a company's Shares on its covers, oldest first, the splits it does list, and
    the weekly closes: [(day, how many shares for one)]."""
    found = []
    for i in range(1, len(covers)):
        before, after = covers[i - 1], covers[i]
        ratio = after.count / before.count
        fewest_before = min(one.count for one in covers[max(0, i - COVERS_COMPARED):i])
        most_after = max(one.count for one in covers[i:i + COVERS_COMPARED])
        if ratio < SMALLEST_SPLIT or fewest_before < FALL_OF_A_SPLIT * most_after or any(before.end - A_SPLIT_NEAR < day < after.end + A_SPLIT_NEAR for day, _ in splits):
            continue
        price_before, price_after = close_before(closes, before.end), close_before(closes, after.end)
        if price_before and price_after and price_after * ratio * FALL_OF_A_SPLIT < price_before:
            found.append((after.end, ratio))
    return found


def splits_of(credentials_path, ticker, who):
    """The stock's splits so far, as Financial Modeling Prep lists them: [(day, how many shares for one)], oldest first; None if FMP can't say. (It
    lists those announced for the coming weeks too.)"""
    try:
        listed = lisp_fmp.fmp_list(credentials_path, "/stable/splits", {"symbol": lisp_fmp.fmp_symbol(ticker)}, who)
    except LispError as problem:
        if "doesn't cover" in str(problem):
            return None
        raise
    splits = [(moves.day(split["date"]), float(split["numerator"]) / float(split["denominator"])) for split in listed
              if split.get("date") and split.get("numerator") and split.get("denominator")]
    return sorted((day, ratio) for day, ratio in splits if day <= screen.today())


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


def value_then(then, now, splits, price_then, price_now, value_now):
    """A company's market value on a day in the past: then and now are its Shares, splits the stock's splits (None if they aren't known), and value_now
    Schwab's market value. That is moved by the price, and by the change in the number of shares; but a company with many times more shares now than then
    (it has issued them to stay alive, usually) is worth its shares then times their price. None if it can't be told: the shares aren't known, or there
    were many times more of them then, which is a mistake in the figures."""
    if not then or not now:
        return None
    moved = value_now * price_then / price_now
    if splits is None:
        change = then.count / now.count
        return moved * change if 1 / SHARES_CHANGE_AT_MOST <= change <= SHARES_CHANGE_AT_MOST else moved
    shares_then, shares_now = as_counted_now(then, splits), as_counted_now(now, splits)
    if shares_then is None or shares_now is None:
        return None
    change = shares_then / shares_now
    if change < IN_THOUSANDS and not any(day > then.end for day, _ in splits):
        shares_then, change = shares_then * THOUSAND, change * THOUSAND
    if change > SHARES_CHANGE_WITH_SPLITS_AT_MOST:
        return None
    return moved * change if change >= 1 / SHARES_CHANGE_WITH_SPLITS_AT_MOST else shares_then * price_then


def moved_float(public_float, closes, price_then):
    """The dollars of a Float, moved by the price from the day it is of to the one whose price is given (or as they are, if there is no price of its day)."""
    price = close_before(closes, public_float.end + A_WEEK)
    return public_float.dollars * price_then / price if price else public_float.dollars


def floats_away(value, public_float):
    """How far a market value is from what is usual for a company with the public float, in dollars: 1 if it is 1 to VALUE_OF_FLOATS_AT_MOST times the float, 2
    if it is twice as much as that, or half as little, and so on."""
    floats = value / public_float
    return max(1 / floats, floats / VALUE_OF_FLOATS_AT_MOST, 1.0)


def likelier_value(by_cover, by_diluted, public_float):
    """The market value to believe, of the one by the shares on the cover and the one by the diluted shares (either may be None, and so may the float)."""
    if not by_cover or not by_diluted:
        return by_cover or by_diluted
    if public_float is None or like_the_float(by_cover, public_float) or 1 / SHARES_AGREE_WITHIN < by_cover / by_diluted < SHARES_AGREE_WITHIN:
        return by_cover
    return min(by_cover, by_diluted, key=lambda value: floats_away(value, public_float))


def unlike_the_float(value, public_float):
    """Whether a market value is so many times the public float, or so little of it, that it must be a mistake, and not one in the float's scale."""
    if public_float is None or FEWEST_FLOATS <= value / public_float <= MOST_FLOATS:
        return False
    return not any(like_the_float(value, public_float * scale) for scale in SCALES_OF_MISTAKES)


def like_the_float(value, public_float):
    """Whether a market value is about what is usual for a company with the public float, in dollars."""
    fewest, most = USUAL_FLOATS
    return fewest < value / public_float < most


def traded_shares(ticker, shares, splits):
    """How many shares of a stock that has stopped trading a company had, as its prices count them, or None if it can't be told."""
    if ticker in ORDINARY_SHARES_PER_TRADED:                    # (a change of what one stands for is listed as a split, but the ordinary shares stay)
        return shares.count / ORDINARY_SHARES_PER_TRADED[ticker]
    return as_counted_now(shares, splits)


def market_value(now, ticker, cik, day, diluted_then, price_then):
    """What the company was worth on the day (see the top of this file), or None if it can't be told. now is Today, and diluted_then its diluted Shares then."""
    splits, covers = now.splits.get(ticker), now.covers.get(cik, [])
    if not now.traded_before(ticker, diluted_then.end - A_QUARTER):
        diluted_then = None                                                         # (an average with the months before it went public)
    counts = [(latest_known(covers, day, MOST_OLD_COVER), latest_known(covers, screen.today(), MOST_OLD_COVER)), (diluted_then, now.shares_now.get(cik))]
    if ticker in now.delisted:                                                      # (the price is on the footing of the shares after all its splits)
        values = [(traded_shares(ticker, then, splits) or 0) * price_then if then else None for then, _ in counts]
    else:
        price_now, value_now = now.price_now(ticker), screen.positive(now.fundamentals[ticker].get("marketCap"))
        values = [value_then(then, latest, splits, price_then, price_now, value_now) for then, latest in counts]
    nearest = float_near(now.floats.get(cik, []), day, now.closes[ticker])
    public_float = moved_float(nearest, now.closes[ticker], price_then) if nearest else None
    if values[1] and public_float and diluted_then.count < FEWEST_SHARES and not like_the_float(values[1], public_float):
        values[1] = None                                        # (it wasn't filed in thousands: a blank-check firm has so few of its founders' shares)
    value = likelier_value(values[0], values[1], public_float)
    return None if not value or unlike_the_float(value, public_float) else value


def worth_too_little(company):
    """Whether the company's market value is so small a part of its stockholders' equity that one of the two must be a mistake."""
    return company.equity is not None and company.equity > EQUITY_WORTH_COMPARING and company.market_value < LEAST_PRICE_TO_BOOK * company.equity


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
    them (the one on Cloudflare has), and three columns of how each ended, which are hindsight, for company-screen-results; and empty columns for what can't be known (analysts, the volume, and Schwab's ratios and income check). The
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
    shares_then = latest_shares(credentials_path, as_of, now.filed_on, who)

    closes_then = {ticker: {week: close for week, close in weeks.items() if week + datetime.timedelta(days=WEEKDAYS_TO_THE_CLOSE) < day}
                   for ticker, weeks in now.closes.items()}
    price_facts = {ticker: moves.PriceFacts(weeks, day) for ticker, weeks in closes_then.items()
                   if weeks and max(weeks) >= day - moves.MOST_OLD}
    momentum_ranks = moves.momentum_ranks(price_facts)

    companies = []
    for ticker, fundamental in now.fundamentals.items():
        if ticker in now.delisted:
            continue                                # (below)
        price_then = close_before(now.closes.get(ticker, {}), day)
        price_now, value_now = now.price_now(ticker), screen.positive(fundamental.get("marketCap"))
        if price_then is None or price_now is None or value_now is None or not now.fits_the_range(ticker) or wild(closes_then[ticker], day):
            continue
        cik = sec.cik_of.get(ticker)
        if cik not in shares_then or cik not in now.shares_now:
            continue
        value = market_value(now, ticker, cik, day, shares_then[cik], price_then)
        if value is None:
            continue
        then = {"marketCap": value, "dividendYield": 0.0}
        answer = {"quote": {"lastPrice": price_then, "closePrice": price_then}, "reference": now.quotes[ticker].get("reference") or {}}
        answer["reference"] = {"description": answer["reference"].get("description"), "exchangeName": answer["reference"].get("exchangeName")}
        companies.append(screen.Company(ticker, now.industry_of[ticker], then, answer, sec, None, price_facts.get(ticker),
                                        momentum_ranks.get(ticker)))
    for ticker, gone in now.delisted.items():
        price_then = close_before(now.closes.get(ticker, {}), day)
        if gone.last_day < day or price_then is None or gone.cik not in shares_then or wild(closes_then[ticker], day):
            continue
        value = market_value(now, ticker, gone.cik, day, shares_then[gone.cik], price_then)
        if value is None:
            continue
        then = {"marketCap": value, "dividendYield": 0.0}
        answer = {"quote": {"lastPrice": price_then, "closePrice": price_then}, "reference": {"description": gone.name}}
        company = screen.Company(ticker, gone.industry, then, answer, sec, None, price_facts.get(ticker), momentum_ranks.get(ticker), cik=gone.cik)
        company.gone = gone
        companies.append(company)
    companies = [c for c in companies if not worth_too_little(c)]
    companies.sort(key=lambda c: -c.market_value)
    value_ranks = screen.combined_ranks(companies, screen.Company.value_measures)
    quality_ranks = screen.combined_ranks(companies, screen.Company.quality_measures)
    chosen = [(c, value, quality) for c, value, quality in zip(companies, value_ranks, quality_ranks) if c.market_value >= least]
    if given.get("dividends", True) is not False:
        for c, _, _ in chosen:
            c.fundamental["dividendYield"] = dividend_yield(credentials_path, c.ticker, day, c.price, who)
    rows = [screen.screen_row(c, value, quality, None) + (price_as_it_traded(c.price, now.splits.get(c.ticker), day),) + ending_of(c)
            for c, value, quality in chosen]
    return table_from_tuples(rows, screen.SCREEN_COLUMNS + PAST_COLUMNS)


def price_as_it_traded(price, splits, day):
    """What a share sold for on the day, from its price on the footing of today's shares: before a split of 1 for 10 since, a tenth of that."""
    for when, ratio in splits or []:
        if when > day:
            price *= ratio
    return price


def ending_of(company):
    """The columns of how a stock that no longer trades ended (the last three of PAST_COLUMNS); empty for one that trades."""
    gone = getattr(company, "gone", None)
    if gone is None:
        return (None, None, float("nan"))
    return (gone.last_day.isoformat(), gone.ended, float(gone.value_at_end))


BUILTINS = {
    "company-screen-as-of": company_screen_as_of,
}
