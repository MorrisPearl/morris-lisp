"""lib/baby_bonds.lsp (the list of baby bonds from Nasdaq's directory, their payments, yields, and spreads, and the
screen) and schwab-quote-details (lisp_schwab.py) -- with a fake Nasdaq directory and a fake Schwab, no network. The
yields are checked against the same sums done in plain Python."""

import datetime
import math

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase

import lisp_schwab

DIRECTORY = "\n".join([
    "Nasdaq Traded|Symbol|Security Name|Listing Exchange|Market Category|ETF|Round Lot Size|Test Issue|Financial Status|CQS Symbol|NASDAQ Symbol|NextShares",
    "Y|F$B|Ford Motor Company 6.20% Notes due June 1, 2059|N| |N|100|N||FpB|F-B|N",
    "Y|CMSD|CMS Energy Corporation 5.875% Junior Subordinated Notes due 2079|N| |N|100|N||CMSD|CMSD|N",
    "Y|TMUSI|T-Mobile US, Inc. - 5.500% Senior Notes due June 2070|Q| |N|100|N|||TMUSI|N",
    "Y|ASBA|Associated Banc-Corp 6.625% Fixed-Rate Reset Subordinated Notes due 2033|N| |N|100|N||ASBA|ASBA|N",
    "Y|EAI|Entergy Arkansas, LLC First Mortgage Bonds, 4.875% Series due September 1, 2066|N| |N|100|N||EAI|EAI|N",
    "Y|CCID|Carlyle Credit Income Fund 7.375% Series D Term Preferred Shares due 2028|N| |N|100|N||CCID|CCID|N",
    "Y|AAPL|Apple Inc. - Common Stock|Q|Q|N|100|N|N||AAPL|N",
    "Y|ZTST|Test Notes due 2030|Q| |N|100|Y|||ZTST|N",
    "File Creation Time: 1210202606:00|||||||||||"])

TODAY = datetime.date(2026, 12, 10)


# 11 am in New York on Wednesday, December 9, 2026 (a quote of market hours), and 7 am (before the market opens)
def milliseconds(hour_utc, day=9):
    return int(datetime.datetime(2026, 12, day, hour_utc, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)


SCHWAB = {
    "F/PRB": {"assetSubType": "PRF",
              "reference": {"description": "FORD MOTOR CO 6.2% 0 6.2% 06/01/2059 PFD Callable"},
              "quote": {"lastPrice": 19.24, "bidPrice": 19.2, "askPrice": 19.25, "bidSize": 300, "askSize": 500,
                        "quoteTime": milliseconds(16)},
              "fundamental": {"avg10DaysVolume": 50000.0, "divFreq": 4, "divAmount": 1.55,
                              "divExDate": "2026-11-16T00:00:00Z", "divPayDate": "2026-12-01T00:00:00Z",
                              "nextDivExDate": "2027-02-16T00:00:00Z", "nextDivPayDate": "2027-03-01T00:00:00Z"}},
    "CMSD": {"assetSubType": "PRF",
             "reference": {"description": "CMS ENERGY CORP 5.875% 03/01/2079 PFD"},
             "quote": {"lastPrice": 26.0, "bidPrice": 0.0001, "askPrice": 2000.0, "bidSize": 0, "askSize": 0,
                       "quoteTime": milliseconds(12)},
             "fundamental": {"avg10DaysVolume": 20000.0, "divFreq": 4, "divAmount": 1.46875,
                             "divExDate": "2026-12-15T00:00:00Z", "divPayDate": "2027-01-02T00:00:00Z"}},
}


def fake_api_get(credentials_path, path, who, params=None):
    return {symbol: SCHWAB[symbol] for symbol in params["symbols"].split(",") if symbol in SCHWAB}


class BabyBondTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        for target, name, fake in ((lisp_schwab, "api_get", fake_api_get),
                                   (lisp_http, "download", lambda url, *rest, **options: DIRECTORY.encode())):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.run_lisp('(load "yield_curves.lsp") (load "baby_bonds.lsp")')
        self.run_lisp('(define creds "creds.json")')

    def column(self, table_source, name):
        table = self.run_lisp(table_source)
        for pair in lisp_core.pairs_to_list(table):
            if str(pair.car) == name:
                return [str(x) if isinstance(x, lisp_core.LispString) else x for x in pair.cdr.items]
        raise AssertionError("no column %s" % name)


class TestNames(BabyBondTestCase):

    def test_rank_kind_issuer_and_coupon(self):
        self.assertEqual(self.show('(baby-bond-rank "CMS Energy Corporation 5.875% Junior Subordinated Notes due 2079")'),
                         '"junior subordinated"')
        self.assertEqual(self.show('(baby-bond-rank "Assurant, Inc. 5.25% Subordinated Notes due 2061")'), '"subordinated"')
        self.assertEqual(self.show('(baby-bond-rank "Ford Motor Company 6.20% Notes due June 1, 2059")'), '"senior"')
        self.assertEqual(self.show('(baby-bond-rank "Entergy Arkansas, LLC First Mortgage Bonds, 4.875% Series due 2066")'),
                         '"senior secured"')
        self.assertEqual(self.show('(baby-bond-kind "Associated Banc-Corp 6.625% Fixed-Rate Reset Subordinated Notes")'),
                         '"reset"')
        self.assertEqual(self.show('(baby-bond-kind "Allstate 5.100% Fixed-to-Floating Rate Subordinated Debentures")'),
                         '"fixed-to-floating"')
        self.assertEqual(self.show('(baby-bond-issuer "T-Mobile US, Inc. - 5.500% Senior Notes due June 2070")'),
                         '"T-Mobile US, Inc."')
        self.assertEqual(self.show('(baby-bond-issuer "Entergy Arkansas, LLC First Mortgage Bonds, 4.875% Series due 2066")'),
                         '"Entergy Arkansas, LLC"')
        self.assertAlmostEqual(self.run_lisp('(baby-bond-coupon "Ford Motor Company 6.20% Notes due 2059")'), 0.062)
        self.assertTrue(math.isnan(self.run_lisp('(baby-bond-coupon "Brighthouse - Junior Subordinated Debentures due 2058")')))

    def test_when_it_is_due(self):
        self.assertEqual(self.show('(baby-bond-due "Ford 6.20% Notes due June 1, 2059")'), "(2059 . 2059-06-01)")
        self.assertEqual(self.show('(baby-bond-due "T-Mobile 5.500% Senior Notes due June 2070")'), "(2070)")
        self.assertEqual(self.show('(baby-bond-due "CMS 5.875% Notes due 2079")'), "(2079)")
        self.assertEqual(self.show('(baby-bond-due "Common Stock")'), "()")

    def test_a_preferred_stock_due_on_a_date_isnt_a_baby_bond(self):
        self.assertFalse(self.run_lisp('(baby-bond-debt-name? "Fund 7.375% Series D Term Preferred Shares due 2028")'))
        self.assertTrue(self.run_lisp('(baby-bond-debt-name? "Ford Motor Company 6.20% Notes due June 1, 2059")'))

    def test_the_list_is_the_directorys_notes_and_debentures(self):
        self.assertEqual(self.column("(baby-bond-list)", "ticker"), ["F/PRB", "CMSD", "TMUSI", "ASBA", "EAI"])
        self.assertEqual(self.column("(baby-bond-list)", "due-year"), [2059, 2079, 2070, 2033, 2066])
        self.assertEqual(self.column("(baby-bond-list)", "exchange"), ["N", "N", "Q", "N", "N"])


class TestYields(BabyBondTestCase):

    def payments(self, source):
        value = self.run_lisp(source)
        return [(p.slots[0].date if hasattr(p, "slots") else None, None) for p in lisp_core.pairs_to_list(value)]

    def test_the_payment_declared_is_the_buyers_only_before_its_ex_date(self):
        # quarterly, 6%: $0.375 a quarter; declared payment January 2 with its ex-date December 15
        before = '(baby-bond-payments (date 2028 1 2) 0.06 4 (date 2027 1 2) (date 2026 12 15) (date 2026 12 10))'
        after = '(baby-bond-payments (date 2028 1 2) 0.06 4 (date 2027 1 2) (date 2026 12 15) (date 2026 12 15))'
        self.assertEqual(self.run_lisp("(length %s)" % before), 5)         # January 2, ..., and January 2, 2028
        self.assertEqual(self.run_lisp("(length %s)" % after), 4)
        self.assertEqual(self.show("(baby-bond-payment-day (car %s))" % after), "2027-04-02")
        self.assertAlmostEqual(self.run_lisp("(baby-bond-payment-amount (car (last %s)))" % before), 25.375)

    def test_a_call_between_payments_pays_the_interest_up_to_it(self):
        # called February 1, a month after the January 2 payment: a third of a quarter's interest
        last = self.run_lisp('(baby-bond-payment-amount (car (last (baby-bond-payments (date 2027 2 1) 0.06 4 '
                             '(date 2027 1 2) (date 2026 12 15) (date 2026 12 10)))))')
        self.assertAlmostEqual(last, 25 + 0.375 * 30 / 90)

    def test_yield_to_maturity_against_plain_python(self):
        trade = datetime.date(2026, 12, 10)
        settlement = trade + datetime.timedelta(days=1)
        days = [datetime.date(2027, 1, 2), datetime.date(2027, 4, 2), datetime.date(2027, 7, 2),
                datetime.date(2027, 10, 2), datetime.date(2028, 1, 2)]
        amounts = [0.375] * 4 + [25.375]
        price = 24.5

        def worth(y):
            return sum(a * (1 + y / 4) ** (-4 * (d - settlement).days / 365.25) for a, d in zip(amounts, days))
        low, high = -0.5, 2.0
        while high - low > 1e-12:
            middle = (low + high) / 2
            low, high = (middle, high) if worth(middle) > price else (low, middle)
        got = self.run_lisp('(baby-bond-yield (baby-bond-payments (date 2028 1 2) 0.06 4 (date 2027 1 2) (date 2026 12 15) '
                            '(date 2026 12 10)) 24.5 (date 2026 12 11) 4)')
        self.assertAlmostEqual(got, low, places=7)

    def test_above_par_the_call_is_the_worst_case_below_it_maturity(self):
        self.run_lisp("""(define curve (curve-forward-rates (make-table "years" (vector 1 30) "zero" (vector 0.04 0.04))
                                                            :months 840))
                         (define (measures price) (baby-bond-measures price 0.06 (date 2059 6 1) 4 (date 2027 3 1)
                                                                      (date 2027 2 16) (date 2026 12 10) curve))""")
        above = self.run_lisp("(measures 26)")
        self.assertLess(self.run_lisp("(baby-bond-yields-to-worst (measures 26))"),
                        self.run_lisp("(baby-bond-yields-to-maturity (measures 26))"))
        self.assertEqual(self.show("(baby-bond-yields-worst-date (measures 26))"), "2027-03-01")
        self.assertEqual(self.show("(baby-bond-yields-worst-date (measures 19))"), "2059-06-01")
        self.assertTrue(math.isnan(self.run_lisp("(baby-bond-yields-if-called (measures 19))")))
        self.assertAlmostEqual(self.run_lisp("(baby-bond-yields-current (measures 20))"), 0.06 * 25 / 20)
        # a call date given: the call is then, not at the next payment
        self.assertEqual(self.show("(baby-bond-yields-worst-date (baby-bond-measures 26 0.06 (date 2059 6 1) 4 "
                                   "(date 2027 3 1) (date 2027 2 16) (date 2026 12 10) curve :call-date (date 2029 6 1)))"),
                         "2029-06-01")
        self.assertIsNotNone(above)

    def test_the_spread_over_a_flat_curve_is_the_continuous_yield_less_the_curves(self):
        # a bond priced on a flat 4% curve plus 2%: its z-spread is 2%
        self.run_lisp("""(define curve (curve-forward-rates (make-table "years" (vector 1 30) "zero" (vector 0.04 0.04))))
                         (define flows (baby-bond-payments (date 2036 1 2) 0.06 4 (date 2027 1 2) (date 2026 12 15)
                                                           (date 2026 12 10)))
                         (define price (bond-curve-value curve (make-table "years" (baby-bond--years flows (date 2026 12 11))
                                                                          "amount" (list->vector (map baby-bond-payment-amount flows)))
                                                         :spread 0.02))""")
        self.assertAlmostEqual(self.run_lisp("(baby-bond-z-spread curve flows price (date 2026 12 11))"), 0.02, places=7)

    def test_the_maturity_is_from_schwabs_description_or_the_name_or_the_payment_dates(self):
        self.assertEqual(self.show('(baby-bond-maturity "CMS ENERGY CORP 5.875% 03/01/2079 PFD" 2079 \'() (date 2027 1 2) 4)'),
                         "2079-03-01")
        self.assertEqual(self.show('(baby-bond-maturity "X" 2059 (date 2059 6 1) (date 2027 3 1) 4)'), "2059-06-01")
        self.assertEqual(self.show('(baby-bond-maturity "X" 2079 \'() (date 2027 1 2) 4)'), "2079-10-02")


def binomial_callable_value(coupon, years, first_call, spread, volatility, curve_rate, call_cost):
    """A $25 bond paying quarterly, callable at $25 from first_call years on, by another method than the library's: a
    binomial tree of the short rate with no pull back (Ho and Lee's), fitted to a flat curve."""
    period = 0.25
    periods = int(years / period)
    move = volatility * math.sqrt(period)
    state_prices, rates = [1.0], []
    for i in range(periods):
        offsets = [(2 * j - i) * move for j in range(i + 1)]
        unadjusted = sum(q * math.exp(-x * period) for q, x in zip(state_prices, offsets))
        adjustment = math.log(unadjusted / math.exp(-curve_rate * (i + 1) * period)) / period
        rates.append([adjustment + x for x in offsets])
        halves = [q * math.exp(-r * period) / 2 for q, r in zip(state_prices, rates[i])]
        state_prices = [low + high for low, high in zip(halves + [0.0], [0.0] + halves)]
    interest = 25 * coupon * period
    cost_of_calling = 25 * (1 + call_cost)
    costs = values = [25 + interest] * (periods + 1)              # to the company, and to the holder
    for i in range(periods - 1, -1, -1):
        discounts = [math.exp(-(rate + spread) * period) for rate in rates[i]]
        costs = [(costs[j] + costs[j + 1]) / 2 * discounts[j] for j in range(i + 1)]
        values = [(values[j] + values[j + 1]) / 2 * discounts[j] for j in range(i + 1)]
        if i * period >= first_call:
            values = [25.0 if cost > cost_of_calling else value for cost, value in zip(costs, values)]
            costs = [min(cost, cost_of_calling) for cost in costs]
        if i > 0:
            costs = [cost + interest for cost in costs]
            values = [value + interest for value in values]
    return values[0]


class TestCallableBonds(BabyBondTestCase):
    """callable-bond-value, callable-bond-oas (term_structure/callable_bond.py), and baby-bond-oas."""

    def setUp(self):
        super().setUp()
        # a flat curve, 4.5% continuously compounded, and a 30-year 6.5% bond that pays quarterly
        self.run_lisp("""(define curve (curve-forward-rates (make-table "years" (vector 1 30) "zero" (vector 0.045 0.045))
                                                            :months 840))
                         (define years (/ (+ 1 (vector-range 120)) 4))
                         (define flows (make-table "years" years "amount" (+ (* 25 0.065 0.25) (* 25 (= years 30)))))""")

    def value(self, options="", call_years=5, call_price=25, spread=0.02):
        return self.run_lisp("(callable-bond-value curve flows %s %s %s %s)" % (call_years, call_price, spread, options))

    def test_against_another_tree(self):
        for volatility in (0.007, 0.011):
            for call_cost in (0, 0.03):
                expected = binomial_callable_value(0.065, 30, 5, 0.02, volatility, 0.045, call_cost)
                got = self.value(":volatility %s :reversion 0 :call-cost %s" % (volatility, call_cost))
                self.assertLess(abs(got - expected), 0.03)

    def test_a_bond_never_called_is_worth_its_payments_on_the_curve(self):
        self.assertAlmostEqual(self.value(call_price=100000), self.run_lisp("(bond-curve-value curve flows :spread 0.02)"),
                               places=6)

    def test_with_no_volatility_the_company_calls_only_if_todays_curve_says_to(self):
        straight = self.run_lisp("(bond-curve-value curve flows :spread 0.02)")
        self.assertAlmostEqual(self.value(":volatility 0"), straight, places=6)
        # at a spread of 0 the bond is worth far more than $25: it is called at 5 years, and is worth its payments to then
        to_call = sum(25 * 0.065 / 4 * math.exp(-0.045 * k / 4) for k in range(1, 21)) + 25 * math.exp(-0.045 * 5)
        self.assertAlmostEqual(self.value(":volatility 0", spread=0), to_call, places=6)

    def test_the_call_costs_more_with_volatility_and_less_with_protection(self):
        self.assertLess(self.value(":volatility 0.012"), self.value(":volatility 0.008"))
        self.assertLess(self.value(call_years=1), self.value(call_years=15))

    def test_the_oas_gives_the_price_back_and_is_below_the_z_spread(self):
        for price in (20, 24, 26):
            oas = self.run_lisp("(callable-bond-oas curve flows 5 25 %s)" % price)
            self.assertAlmostEqual(self.value(spread=oas), price, places=3)
            self.assertAlmostEqual(self.run_lisp("(callable-bond-oas curve flows 5 100000 %s)" % price),
                                   self.run_lisp("(baby-bond--solve (lambda (s) (bond-curve-value curve flows :spread s)) %s)"
                                                 % price), places=6)
            self.assertLess(oas, self.run_lisp("(callable-bond-oas curve flows 5 100000 %s)" % price))

    def test_a_price_no_spread_gives_is_nan(self):
        self.assertTrue(math.isnan(self.run_lisp("(callable-bond-oas curve flows 5 25 1000000000)")))

    def test_a_baby_bonds_oas_at_a_payment_date_at_odd_days(self):
        oas = "(baby-bond-oas %s 0.06 (date 2059 6 1) 4 (date 2027 3 1) (date 2027 2 16) (date 2026 12 10) curve (date %s 6 1))"
        spread = self.run_lisp("""(baby-bond-yields-spread-to-maturity
                                    (baby-bond-measures 23 0.06 (date 2059 6 1) 4 (date 2027 3 1) (date 2027 2 16)
                                                        (date 2026 12 10) curve))""")
        soon, late = (self.run_lisp(oas % (23, year)) for year in (2024, 2045))
        self.assertLess(soon, late)
        self.assertLess(late, spread)

    def test_what_isnt_a_table_of_payments_is_an_error(self):
        self.assertLispError("(callable-bond-value curve 5 5 25 0.02)", "years and amount")
        self.assertLispError("(callable-bond-value curve flows 5 25 0.02 :volatility -1)", "below 0")


class TestQuoteDetails(BabyBondTestCase):

    def test_bid_and_ask_only_from_a_quote_of_market_hours(self):
        table = '(schwab-quote-details creds (list "F/PRB" "CMSD" "NOPE"))'
        self.assertEqual(self.column(table, "symbol"), ["F/PRB", "CMSD"])             # (one Schwab doesn't know: left out)
        bids = self.column(table, "bid")
        self.assertEqual(bids[0], 19.2)
        self.assertTrue(math.isnan(bids[1]))                                          # a placeholder, before the open
        self.assertEqual(self.column(table, "payments-a-year"), [4, 4])
        self.assertEqual(self.show('(row-ref (table-row %s 0) "next-pay-date")' % table), "2027-03-01")
        self.assertEqual(self.column(table, "asset-type"), ["PRF", "PRF"])
        self.assertEqual(self.column(table, "otc-tier"), ["", ""])                    # (listed on an exchange)

    def test_a_price_is_recent_if_its_trade_was_today_or_the_trading_day_before(self):
        def recent(now, trade_day):
            with mock.patch.object(lisp_schwab, "new_york_now", lambda: datetime.datetime(*now, 11, 0)):
                return lisp_schwab.recent_price(datetime.date(*trade_day))

        monday = (2026, 12, 28)                                       # (the Friday before it was Christmas)
        self.assertEqual([recent(monday, day) for day in (monday, (2026, 12, 24), (2026, 12, 23))], [1, 1, 0])
        self.assertEqual([recent((2026, 12, 9), day) for day in ((2026, 12, 8), (2026, 12, 7))], [1, 0])
        saturday = (2026, 12, 12)
        self.assertEqual([recent(saturday, day) for day in ((2026, 12, 11), (2026, 12, 10), (2026, 12, 9))], [1, 1, 0])   # (Friday counts as today)
        self.assertTrue(math.isnan(lisp_schwab.recent_price(None)))

    def test_the_day_of_the_last_trade_is_new_yorks(self):
        late_evening = milliseconds(1, day=9)                         # (1 am on the 9th in London is 8 pm on the 8th in New York)
        self.assertEqual(lisp_schwab.last_trade_day({"lastPrice": 5.0, "tradeTime": late_evening}), datetime.date(2026, 12, 8))
        self.assertIsNone(lisp_schwab.last_trade_day({"lastPrice": 5.0, "tradeTime": 0}))
        self.assertIsNone(lisp_schwab.last_trade_day({"lastPrice": 0, "tradeTime": late_evening}))

    def test_the_day_of_the_last_trade_is_in_the_table(self):
        answer = {"UFCP": {"quote": {"lastPrice": 2.51, "tradeTime": milliseconds(16, day=7)}},
                  "FNMA": {"quote": {"lastPrice": 3.42, "tradeTime": milliseconds(16, day=8)}}}
        with mock.patch.object(lisp_schwab, "api_get", lambda *arguments: answer), \
                mock.patch.object(lisp_schwab, "new_york_now", lambda: datetime.datetime(2026, 12, 9, 11, 0)):
            table = '(schwab-quote-details creds (list "UFCP" "FNMA"))'
            self.assertEqual(self.column(table, "recent-price"), [0, 1])
            self.assertEqual(self.show('(row-ref (table-row %s 0) "last-trade")' % table), "2026-12-07")

    def test_the_tier_of_a_stock_traded_over_the_counter(self):
        self.assertEqual(lisp_schwab.otc_tier({"exchangeName": "OTC Markets", "otcMarketTier": "Expert Market"}), "Expert Market")
        self.assertEqual(lisp_schwab.otc_tier({"exchangeName": "OTC"}), "unknown")
        self.assertEqual(lisp_schwab.otc_tier({"exchangeName": "Nasdaq"}), "")
        self.assertEqual(lisp_schwab.otc_tier({"exchangeName": "Nasdaq", "otcMarketTier": "Expert Market"}), "")      # (before it was listed)
        answer = {"UFCP": {"quote": {"lastPrice": 2.51}, "reference": {"exchangeName": "OTC Markets", "otcMarketTier": "Expert Market"}}}
        with mock.patch.object(lisp_schwab, "api_get", lambda *arguments: answer):
            self.assertEqual(self.column('(schwab-quote-details creds "UFCP")', "otc-tier"), ["Expert Market"])


class TestScreen(BabyBondTestCase):

    def test_the_screen_prices_those_schwab_knows_highest_spread_first(self):
        self.run_lisp("""(define (baby-bond-treasury-curve)
                           (curve-forward-rates (make-table "years" (vector 1 30) "zero" (vector 0.04 0.04)) :months 840))
                         (define (today) (date 2026 12 10))
                         (define s (baby-bond-screen creds))""")
        self.assertEqual(self.column("s", "ticker"), ["F/PRB", "CMSD"])
        ford = self.run_lisp('(table-row s 0)')
        self.assertEqual(self.show('(row-ref (table-row s 0) "maturity")'), "2059-06-01")
        self.assertEqual(self.show('(row-ref (table-row s 0) "dollar volume a day")'), str(round(50000 * 19.24)))
        self.assertAlmostEqual(self.run_lisp('(row-ref (table-row s 0) "spread %")'),
                               round(10000 * 0.05 / 19.225) / 100)
        # Ford's prospectus call isn't known here, so there is no OAS; with a call given, there is
        self.assertTrue(math.isnan(self.run_lisp('(row-ref (table-row s 0) "OAS")')))
        self.run_lisp("""(define called (table-row (baby-bond-screen creds :calls '(("F/PRB" . 2024-06-01))) 0))""")
        oas, option_cost, spread = [self.run_lisp('(row-ref called "%s")' % name)
                                    for name in ("OAS", "option cost", "spread to maturity")]
        self.assertGreater(option_cost, 0)
        self.assertLess(abs(spread - option_cost - oas), 1.5)                          # (each is rounded)
        calmer = self.run_lisp("""(row-ref (table-row (baby-bond-screen creds :calls '(("F/PRB" . 2024-06-01))
                                                                        :volatility 0.006) 0) "option cost")""")
        self.assertLess(calmer, option_cost)
        # CMS's notes at $26 may be called: the worst case is a call at the next payment
        self.assertEqual(self.show('(row-ref (table-row s 1) "worst date")'), "2027-01-02")
        self.assertIsNotNone(ford)
        self.assertEqual(self.column('(baby-bond-screen creds :ranks \'("junior subordinated"))', "ticker"), ["CMSD"])
        self.assertEqual(self.column('(baby-bond-screen creds :least-volume 600000)', "ticker"), ["F/PRB"])


if __name__ == "__main__":
    unittest.main()
