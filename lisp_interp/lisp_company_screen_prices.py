"""How each stock's price has moved, from the database's weekly prices, for company-screen (lisp_company_screen.py).

The updater on Cloudflare (cloudflare/schwab-updater) keeps the closing price of each stock at the end of each week of the last three years, in the
table weekly_prices (ticker, period -- the Monday the week began -- and close). price_facts reads the last year of them into a PriceFacts for each
stock:

  momentum     how much the price rose over a year, leaving out the latest month: from 52 weeks before the latest week to 4 weeks before it. The
               latest month is left out, as the studies of momentum do, because a stock's move over one month tends to turn around.
  volatility   the standard deviation of its weekly moves over the latest 26 weeks, as a year's

Both are of the price alone, without dividends.

Splits. When a stock splits, the updater does not go back and change the prices before the split, so a stock that split 2 for 1 looks as if it had
fallen by half. Schwab's highest and lowest prices of the last 52 weeks ARE changed for a split, so a stock with a weekly close outside them has
prices from before a split (fit_the_range), and company-screen leaves its momentum and volatility empty. A spin-off does the same. This misses a
stock that has doubled since it split 2 for 1, and one that split 48 to 52 weeks ago; both are rare.

A database without the table gives nothing, and the columns are empty.
"""

import datetime

import numpy as np

from lisp_company_screen_fmp import day, rows_of

WEEK = datetime.timedelta(days=7)
WEEKS_IN_A_YEAR = 52
WEEKS_LEFT_OUT = 4                      # momentum leaves out the latest month
VOLATILITY_WEEKS = 26                   # the weekly moves that volatility is of,
LEAST_MOVES = 20                        # and the fewest of them it can be worked out from
MOST_OLD = datetime.timedelta(days=28)  # a stock whose latest week began longer ago than this has stopped trading, or been left behind
RANGE_WEEKS = 48                        # the weeks whose closes are compared with that range (the first weeks of Schwab's 52 are uncertain)
RANGE_SLACK = 0.02                      # a close this much outside Schwab's range of the last 52 weeks is from before a split
PERCENT = 100.0

PRICES_SQL = """
    SELECT ticker, period, close FROM weekly_prices WHERE period >= ?"""


class PriceFacts:
    """How a stock's price has moved (None for what there aren't the prices for): its momentum and volatility, as fractions, and the lowest and
    highest weekly closes of the last RANGE_WEEKS."""

    def __init__(self, closes, today):
        """closes: {the Monday of a week: the close at its end}."""
        latest = max(closes)
        year_ago, month_ago = closes.get(latest - WEEKS_IN_A_YEAR * WEEK), closes.get(latest - WEEKS_LEFT_OUT * WEEK)
        self.momentum = month_ago / year_ago - 1 if year_ago and month_ago else None
        self.volatility = volatility([closes.get(latest - back * WEEK) for back in range(VOLATILITY_WEEKS, -1, -1)])
        within = [close for week, close in closes.items() if week > today - RANGE_WEEKS * WEEK]
        self.lowest, self.highest = min(within), max(within)

    def fit_the_range(self, low, high):
        """Whether the closes are inside Schwab's lowest and highest prices of the last 52 weeks. If not, some are from before a split."""
        return (low is None or self.lowest >= low * (1 - RANGE_SLACK)) and (high is None or self.highest <= high * (1 + RANGE_SLACK))


def volatility(closes):
    """The standard deviation of the moves from each week's close to the next, as a year's; None if fewer than LEAST_MOVES are known. closes are
    oldest first, None for a week without one."""
    moves = [np.log(after / before) for before, after in zip(closes, closes[1:]) if before and after]
    return float(np.std(moves, ddof=1) * np.sqrt(WEEKS_IN_A_YEAR)) if len(moves) >= LEAST_MOVES else None


def price_facts(database, today, who):
    """{ticker: PriceFacts} for each stock with prices up to now in the database; {} if it hasn't the table."""
    since = today - (WEEKS_IN_A_YEAR + 1) * WEEK - MOST_OLD
    closes = {}
    for ticker, period, close in rows_of(database, PRICES_SQL, (since.isoformat(),), who):
        if close is not None and close > 0:
            closes.setdefault(str(ticker), {})[day(period)] = float(close)
    return {ticker: PriceFacts(weeks, today) for ticker, weeks in closes.items() if max(weeks) >= today - MOST_OLD}


def momentum_ranks(facts):
    """{ticker: its momentum's place among all the database's stocks, from 0 (the lowest) to 100}, for those that have a momentum."""
    known = {ticker: f.momentum for ticker, f in facts.items() if f.momentum is not None}
    if len(known) < 2:
        return {}
    in_order = np.sort(list(known.values()))
    return {ticker: PERCENT * float(np.searchsorted(in_order, momentum)) / (len(in_order) - 1) for ticker, momentum in known.items()}
