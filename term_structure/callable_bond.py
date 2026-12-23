"""What a callable bond is worth, and its option-adjusted spread (OAS): the value of a bond that its company may buy back
at a stated price on any payment date from its first call date on.

The company calls when that is good for it, which depends on what rates may still do. So the value is worked out
backward, from maturity, on a tree of interest rates:

  The rates. At each payment date the short rate is today's forward rate, plus a random part, plus a small adjustment.
  The random part starts at 0; its shocks have a given volatility a year, and it is pulled back toward 0 at a given
  speed (reversion). It is kept on evenly spaced levels, and from each level it can move to any level by the next date,
  with the chances of a normal distribution: a tree with many branches at each node. (This is the Hull-White model.)
  The adjustment, one for each period, makes the tree price every zero-coupon bond exactly as today's curve does.

  The value. After the last payment the bond is worth nothing. Going back a date at a time, what it is worth is the
  average, over the next date's levels, of its value and payment there, discounted at the level's rate plus the spread.
  Two values are worked out this way, because calling costs the company more than the holder gets: it has to refinance
  (call_cost).
    what the bond costs the company    where leaving it outstanding costs more than the call price and the refinancing,
                                       the company calls, and that is its cost
    what the bond is worth to the holder     where the company calls, the holder gets the call price

The spread that gives the bond's market price is its OAS. Without the call that spread is the z-spread; the difference
between the two is what the option costs the holder, as a yield.

Only rates move here. The company's own spread stays as it is, though a company whose credit gets better calls too.
"""

import numpy as np

from term_structure_model import _continued_flat, _market_discount_factors, MONTHS_PER_YEAR

DEFAULT_VOLATILITY = 0.012       # how much the short rate moves in a year (one standard deviation)
DEFAULT_REVERSION = 0.03         # how fast the random part is pulled back: 3% of the way in a year
DEFAULT_CALL_COST = 0.03         # a new issue costs the company about 3% of it, so it calls only to gain more than that

LEVELS_PER_DEVIATION = 2         # levels of the rate in one standard deviation of a period's move
DEVIATIONS_COVERED = 5           # the levels reach this many standard deviations of the rate at maturity, each way

SEARCH_STEP = 0.001              # the OAS is looked for down from the z-spread, 0.1% at a time
SEARCH_BATCH = 50                # so many spreads at once
SEARCH_BATCHES = 6               # and no lower than 30% under the z-spread
REFINING_POINTS = 21             # then the step it is in is divided into 20
REFINING_ROUNDS = 4              # four times over
LOWEST_SPREAD, HIGHEST_SPREAD = -0.5, 2.0      # the z-spread is looked for between these
SPREAD_TOLERANCE = 1e-10
PRICE_TOLERANCE = 1e-9
SMALLEST_FALL = 1e-12            # (so as not to divide by 0 where the value is the same on two levels)


class RateTree:
    """The levels of the rate's random part, the chances of moving between them, and what a dollar at the end of each
    period is worth at its start on each level. `years` are the payment dates, in years from today, rising."""

    def __init__(self, forward_rates, years, volatility, reversion):
        self.years = np.asarray(years, dtype=float)
        self.lengths = np.diff(np.concatenate(([0.0], self.years)))           # of each period, the first from today
        curve = _continued_flat(forward_rates, int(np.ceil(self.years[-1] * MONTHS_PER_YEAR)))
        discounts = _market_discount_factors(curve, self.years)
        self.levels = self._rate_levels(volatility, reversion)
        self.start = len(self.levels) // 2                                    # the middle level, 0
        self.chances = self._chances_by_length(volatility, reversion)
        self.period_discounts = self._fit_to_curve(discounts)

    def _rate_levels(self, volatility, reversion):
        """Evenly spaced levels around 0, close enough together for a period's move and wide enough for maturity's."""
        if volatility == 0:
            return np.zeros(1)
        spacing = _deviation(volatility, reversion, self.lengths.max()) / LEVELS_PER_DEVIATION
        reach = DEVIATIONS_COVERED * _deviation(volatility, reversion, self.years[-1])
        each_way = int(np.ceil(reach / spacing))
        return spacing * np.arange(-each_way, each_way + 1)

    def _chances_by_length(self, volatility, reversion):
        """For each length of period, a table of the chance of going from each level (row) to each level (column)."""
        chances = {}
        for length in set(self.lengths):
            if volatility == 0:
                chances[length] = np.ones((1, 1))
                continue
            expected = self.levels[:, None] * np.exp(-reversion * length)
            deviations_away = (self.levels[None, :] - expected) / _deviation(volatility, reversion, length)
            # (measured from the nearest level, so that a period of a few days, whose moves are less than the space
            # between levels, still has a level to go to)
            nearest = np.min(np.abs(deviations_away), axis=1, keepdims=True)
            weights = np.exp(-(deviations_away ** 2 - nearest ** 2) / 2)
            chances[length] = weights / weights.sum(axis=1, keepdims=True)
        return chances

    def _fit_to_curve(self, discounts):
        """The discount factor of each period (a row) on each level, adjusted so that the tree gives today's curve."""
        state_prices = np.zeros(len(self.levels))         # today's worth of a dollar paid on this date at this level only
        state_prices[self.start] = 1.0
        rows = []
        for length, discount in zip(self.lengths, discounts):
            unadjusted = np.exp(-self.levels * length)
            row = unadjusted * discount / (state_prices @ unadjusted)
            rows.append(row)
            state_prices = (state_prices * row) @ self.chances[length]
        return rows

    def value(self, amounts, spreads, call_from=None, call_price=None, call_cost=DEFAULT_CALL_COST):
        """What the payments are worth today at each of `spreads` (an array). With call_from (years from today) the
        company may call at call_price on each payment date from then to the one before maturity."""
        spreads = np.asarray(spreads, dtype=float)
        last = len(amounts) - 1
        # both are values just after a date's payment, with a row for each level and a column for each spread
        cost_to_company = np.zeros((len(self.levels), len(spreads)))
        worth_to_holder = np.zeros((len(self.levels), len(spreads)))
        for date in range(last, -1, -1):
            if call_from is not None and date < last and self.years[date] >= call_from:
                cost_of_calling = call_price * (1 + call_cost)
                called = _share_above(cost_to_company, cost_of_calling)
                cost_to_company = np.minimum(cost_to_company, cost_of_calling)
                worth_to_holder = called * call_price + (1 - called) * worth_to_holder
            cost_to_company = self._one_period_earlier(cost_to_company + amounts[date], date, spreads)
            worth_to_holder = self._one_period_earlier(worth_to_holder + amounts[date], date, spreads)
        return worth_to_holder[self.start]

    def _one_period_earlier(self, values, date, spreads):
        """What values on a date's levels are worth at the date before, on each of its levels."""
        length = self.lengths[date]
        return (self.chances[length] @ values) * self.period_discounts[date][:, None] * np.exp(-spreads * length)


def _share_above(values, limit):
    """How much of each level (a row) has a value above limit, from 0 to 1. A level stands for the rates halfway to the
    levels beside it, and the values fall as the rate rises, so the level where they cross the limit is partly above
    it: counting all of it or none would make a bond's value jump as the spread changes."""
    if len(values) == 1:
        return (values > limit).astype(float)
    halfway = (values[:-1] + values[1:]) / 2
    at_low_rate = np.vstack([values[:1], halfway])
    at_high_rate = np.vstack([halfway, values[-1:]])
    fall = np.maximum(at_low_rate - at_high_rate, SMALLEST_FALL)
    return np.clip((at_low_rate - limit) / fall, 0, 1)


def _deviation(volatility, reversion, years):
    """The standard deviation of the rate's random part after this many years."""
    if reversion == 0:
        return volatility * np.sqrt(years)
    return volatility * np.sqrt((1 - np.exp(-2 * reversion * years)) / (2 * reversion))


def callable_bond_value(forward_rates, years, amounts, call_from, call_price, spread,
                        volatility=DEFAULT_VOLATILITY, reversion=DEFAULT_REVERSION, call_cost=DEFAULT_CALL_COST):
    """What a bond that pays `amounts` at `years` from today is worth, at a spread over the curve, if its company may
    call it at call_price on any payment date from call_from (years from today) on."""
    tree = RateTree(forward_rates, years, volatility, reversion)
    return float(tree.value(amounts, [spread], call_from, call_price, call_cost)[0])


def callable_bond_oas(forward_rates, years, amounts, call_from, call_price, price,
                      volatility=DEFAULT_VOLATILITY, reversion=DEFAULT_REVERSION, call_cost=DEFAULT_CALL_COST):
    """The option-adjusted spread: the spread at which callable_bond_value is `price`. NaN if there is none.

    A bond is worth more to hold until its value reaches the point where the company calls, and there it drops to the
    call price: so a price just above the call price can have two spreads. The higher is the one where the company
    doesn't call at once, and is the one given: hence the search downward from the z-spread, which it can't be above."""
    tree = RateTree(forward_rates, years, volatility, reversion)

    def first_reaching_price(spreads):
        """The place of the first of the (falling) spreads that makes the bond worth its price, or None."""
        enough = tree.value(amounts, spreads, call_from, call_price, call_cost) >= price - PRICE_TOLERANCE
        return int(np.argmax(enough)) if enough.any() else None

    highest = _z_spread(tree, amounts, price)
    if np.isnan(highest):
        return highest
    for batch in range(SEARCH_BATCHES):
        spreads = highest - SEARCH_STEP * (batch * SEARCH_BATCH + np.arange(SEARCH_BATCH + 1))
        place = first_reaching_price(spreads)
        if place is not None:
            break
    else:
        return float("nan")
    for _ in range(REFINING_ROUNDS):
        if place == 0:
            break
        spreads = np.linspace(spreads[place - 1], spreads[place], REFINING_POINTS)
        place = first_reaching_price(spreads)
    return float(spreads[place])


def _z_spread(tree, amounts, price):
    """The spread that makes the payments, never called, worth price: found by halving. NaN if there is none."""
    low, high = LOWEST_SPREAD, HIGHEST_SPREAD
    if not tree.value(amounts, [high])[0] <= price <= tree.value(amounts, [low])[0]:
        return float("nan")
    while high - low > SPREAD_TOLERANCE:
        middle = (low + high) / 2
        if tree.value(amounts, [middle])[0] > price:
            low = middle
        else:
            high = middle
    return high
