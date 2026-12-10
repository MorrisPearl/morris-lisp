"""lib/kalshi.lsp: Kalshi's markets and their ranges, Open-Meteo's forecasts, the chance of each range from a forecast
and its past errors, the comparison with the market's prices, and the backtest -- with a fake Kalshi and a fake
Open-Meteo (no network).

The fake series is KXHIGHNY. Each of the 30 days before DAY was settled on its forecast plus an error from ERRORS, in
turn; DAY's forecast is FORECAST, and its markets are the ranges 48 or below, 49 to 50, 51 to 52, and 53 or above.
"""

import datetime
import json
import urllib.parse

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase
from lisp_core import NETWORK, LispError, lisp_error_of_kind

DAY = datetime.date(2026, 3, 20)
HISTORY_DAYS = 30
ERRORS = [-2.0, -1.0, 0.0, 1.0, 2.0]
FORECAST = 50.2
PAST_FORECAST = 60.0                  # the forecast of each of the days before
EST = -5                              # New York's hours from UTC in standard time
SECONDS_PER_DAY = 86400


def kalshi_day(day):
    """A day as Kalshi writes it in an event's ticker: 26MAR20."""
    return day.strftime("%y%b%d").upper()


def market(day, suffix, strike_type, floor=None, cap=None, bid="0.0000", ask="0.0000", result="", value=""):
    event = "KXHIGHNY-" + kalshi_day(day)
    record = {"ticker": event + "-" + suffix, "event_ticker": event, "strike_type": strike_type,
              "yes_sub_title": suffix, "yes_bid_dollars": bid, "yes_ask_dollars": ask, "last_price_dollars": bid,
              "volume_fp": "100.00", "result": result, "expiration_value": value}
    if floor is not None:
        record["floor_strike"] = floor
    if cap is not None:
        record["cap_strike"] = cap
    return record


def days_markets(day, bids_asks=None, actual=None):
    """The four markets of a day, with prices (a list of (bid, ask) text) and, if settled, results."""
    ranges = [("T49", "less", None, 49, -1e9, 48.5), ("B49.5", "between", 49, 50, 48.5, 50.5),
              ("B51.5", "between", 51, 52, 50.5, 52.5), ("T52", "greater", 52, None, 52.5, 1e9)]
    markets = []
    for i, (suffix, kind, floor, cap, low, high) in enumerate(ranges):
        bid, ask = bids_asks[i] if bids_asks else ("0.0000", "0.0000")
        result = "" if actual is None else ("yes" if low <= actual < high else "no")
        markets.append(market(day, suffix, kind, floor, cap, bid, ask, result,
                              "" if actual is None else "%.2f" % actual))
    return markets


def past_days():
    """The days before DAY, each settled on PAST_FORECAST plus an error from ERRORS, in turn."""
    return [(DAY - datetime.timedelta(days=n), PAST_FORECAST + ERRORS[n % len(ERRORS)])
            for n in range(1, HISTORY_DAYS + 1)]


OPEN_PRICES = [("0.1000", "0.1200"), ("0.3000", "0.3300"), ("0.5000", "0.5300"), ("0.0500", "0.0700")]
VOLUMES = ["500.00", "7.00", "500.00", "500.00"]        # contracts traded in the hour before noon, the day before DAY


def order_fee(price, contracts):
    """Kalshi's fee on an order, as it charges it: 0.07 x contracts x price x (1 - price), rounded up to the cent."""
    return math.ceil(round(100 * 0.07 * contracts * price * (1 - price), 9)) / 100


class FakeWeb:
    """Answers the requests the library makes, by their URL, and keeps the URLs asked for."""

    def __init__(self):
        self.urls = []
        self.refusals = 0             # how many requests to refuse as too many (HTTP 429) first
        self.candles = {}             # event -> (prices of its markets: (bid, ask) text), for the backtest
        self.settled_today = False    # whether DAY's own markets have been settled (for the backtest)

    def download(self, url, cache_hours, headers, name, *rest, **options):
        self.urls.append(url)
        if self.refusals:
            self.refusals -= 1
            raise lisp_error_of_kind("%s: %s returned HTTP 429 Too Many Requests" % (name, url), NETWORK)
        parts = urllib.parse.urlsplit(url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        return json.dumps(self.answer(parts.netloc, parts.path, query)).encode()

    def answer(self, host, path, query):
        if host == "previous-runs-api.open-meteo.com":
            return self.hourly(query, [(day, PAST_FORECAST) for day, _ in past_days()] + [(DAY, FORECAST)])
        if host == "api.open-meteo.com":
            return self.hourly(query, [(DAY, FORECAST)])
        if path.endswith("/historical/markets"):
            old = [m for day, actual in past_days()[10:] for m in days_markets(day, actual=actual)]
            return {"markets": old, "cursor": ""}
        if path.endswith("/markets") and query.get("status") == "settled":
            recent = [m for day, actual in past_days()[:10] for m in days_markets(day, actual=actual)]
            if self.settled_today:
                recent += days_markets(DAY, actual=FORECAST + 1.0)
            return {"markets": recent, "cursor": ""}
        if path.endswith("/markets") and query.get("status") == "open":
            # two pages: the first two markets, and then the cursor's page with the other two
            markets = days_markets(DAY, OPEN_PRICES)
            if query.get("cursor") == "page2":
                return {"markets": markets[2:], "cursor": ""}
            return {"markets": markets[:2], "cursor": "page2"}
        if path.endswith("/candlesticks") and "/events/" in path:
            event = path.split("/events/")[1].split("/")[0]
            self.windows.append((event, int(query["start_ts"]), int(query["end_ts"])))
            prices = self.candles.get(event, [])
            tickers = [m["ticker"] for m in days_markets(DAY)][:len(prices)]
            candles = [[{"yes_bid": {"close_dollars": bid}, "yes_ask": {"close_dollars": ask}, "volume_fp": volume}]
                       for (bid, ask), volume in zip(prices, VOLUMES)]
            return {"market_tickers": tickers, "market_candlesticks": candles}
        raise AssertionError("unexpected request: %s %s %s" % (host, path, query))

    def hourly(self, query, highs):
        """Open-Meteo's hourly answer for the days asked for: each day 40 degrees at 6 am and its high at 3 pm."""
        start, end = datetime.date.fromisoformat(query["start_date"]), datetime.date.fromisoformat(query["end_date"])
        variable = query["hourly"]
        times, temperatures = [], []
        for day, high in sorted(highs):
            if start <= day <= end:
                times += [day.isoformat() + "T06:00", day.isoformat() + "T15:00", day.isoformat() + "T18:00"]
                temperatures += [40.0, high, None]
        return {"hourly": {"time": times, variable: temperatures}}

    windows = []


class KalshiTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        self.web = FakeWeb()
        self.web.windows = []
        patcher = mock.patch.object(lisp_http, "download", self.web.download)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.run_lisp('(load "forecasting.lsp") (load "kalshi.lsp")')
        self.run_lisp("(define day (date %d %d %d))" % (DAY.year, DAY.month, DAY.day))

    def numbers(self, source):
        value = self.run_lisp(source)
        items = lisp_core.pairs_to_list(value) if isinstance(value, lisp_core.Pair) else list(value.items)
        return [float(x) for x in items]

    def column(self, table_source, name):
        table = self.run_lisp(table_source)
        for pair in lisp_core.pairs_to_list(table):
            if str(pair.car) == name:
                return [str(x) if isinstance(x, lisp_core.LispString) else x for x in pair.cdr.items]
        raise AssertionError("no column %s" % name)


class TestMarkets(KalshiTestCase):

    def test_a_range_covers_the_numbers_that_round_into_it(self):
        self.assertEqual(self.show('(kalshi--range "between" 51 52 1)'), "(50.5 . 52.5)")
        self.assertEqual(self.show('(kalshi--range "greater" 56 nan 1)'), "(56.5 . inf)")
        self.assertEqual(self.show('(kalshi--range "less" nan 49 1)'), "(-inf . 48.5)")
        self.assertEqual(self.show('(kalshi--range "greater" 0.3 nan 0.1)'), "(0.35 . inf)")

    def test_the_day_of_an_event_is_at_the_end_of_its_ticker(self):
        self.assertEqual(self.show('(kalshi--event-day "KXHIGHNY-26DEC10")'), "2026-12-10")
        self.assertEqual(self.show('(kalshi--event-day "HIGHNY-21AUG06")'), "2021-08-06")
        self.assertEqual(self.show('(kalshi--event-day "KXFED-SOMETHING")'), "()")

    def test_text_that_isnt_a_number_is_nan(self):
        self.assertEqual(self.run_lisp('(kalshi--number "0.6900")'), 0.69)
        self.assertTrue(math.isnan(self.run_lisp('(kalshi--number "No")')))
        self.assertTrue(math.isnan(self.run_lisp('(kalshi--number "70° to 71°")')))
        self.assertTrue(math.isnan(self.run_lisp("(kalshi--number '())")))

    def test_the_fee_on_an_order_is_rounded_up_to_the_cent(self):
        self.assertAlmostEqual(self.run_lisp("(kalshi-order-fee 0.5 1)"), 0.02)
        self.assertAlmostEqual(self.run_lisp("(kalshi-order-fee 0.5 100)"), 1.75)
        self.assertAlmostEqual(self.run_lisp("(kalshi-order-fee 0.5 4)"), 0.07)      # (exactly 7 cents: not 8)
        self.assertAlmostEqual(self.run_lisp("(kalshi-order-fee 0.12 10)"), 0.08)    # (7.392 cents)

    def test_the_fee_is_largest_at_fifty_cents(self):
        self.assertAlmostEqual(self.run_lisp("(kalshi-fee 0.5)"), 0.0175)
        self.assertAlmostEqual(self.run_lisp("(kalshi-fee 0.1)"), 0.0063)

    def test_the_open_markets_come_a_page_at_a_time(self):
        self.assertEqual(self.column('(kalshi-markets "KXHIGHNY")', "range"), ["T49", "B49.5", "B51.5", "T52"])
        self.assertEqual(self.column('(kalshi-markets "KXHIGHNY")', "yes-ask"), [0.12, 0.33, 0.53, 0.07])
        self.assertTrue(any("cursor=page2" in url for url in self.web.urls))

    def test_settled_markets_are_the_historical_ones_and_the_recent_ones(self):
        self.assertEqual(self.run_lisp('(length (kalshi-settled-markets "KXHIGHNY"))'), 4 * HISTORY_DAYS)
        values = self.run_lisp('(kalshi-settled-values (kalshi-settled-markets "KXHIGHNY"))')
        first_day, first_value = past_days()[0]
        self.assertEqual(values.table[lisp_core.LispDate(first_day.year, first_day.month, first_day.day)], first_value)

    def test_a_request_refused_for_coming_too_fast_is_tried_again(self):
        self.run_lisp("(set! kalshi--first-wait-seconds 0)")
        self.web.refusals = 2
        self.assertEqual(len(self.column('(kalshi-markets "KXHIGHNY")', "ticker")), 4)
        self.web.refusals = 10
        with self.assertRaises(LispError):
            self.run_lisp('(kalshi-markets "KXHIGHNY")')


class TestForecasts(KalshiTestCase):

    def test_the_days_high_is_the_highest_hour_and_its_low_the_lowest(self):
        self.assertEqual(self.run_lisp('(weather-forecast "KXHIGHNY" day)'), FORECAST)
        self.assertEqual(self.run_lisp('(weather-forecast "KXLOWTNYC" day)'), 40.0)

    def test_the_forecast_is_for_the_markets_station(self):
        self.run_lisp('(weather-forecast "KXHIGHCHI" day)')
        self.assertIn("latitude=41.786", self.web.urls[-1])
        with self.assertRaises(LispError) as raised:
            self.run_lisp('(weather-forecast "KXRAIN" day)')
        self.assertIn("KXHIGHNY", str(raised.exception))

    def test_a_forecast_made_a_day_ahead_is_asked_for_by_its_name(self):
        self.run_lisp('(weather-forecast-history "KXHIGHNY" (date 2026 3 1) (date 2026 3 5) :lead 1)')
        self.assertIn("hourly=temperature_2m_previous_day1", self.web.urls[-1])

    def test_the_errors_are_what_it_turned_out_to_be_less_the_forecast(self):
        errors = self.numbers('(table-column (weather-forecast-errors "KXHIGHNY" :day day :days 30) "error")')
        expected = [ERRORS[n % len(ERRORS)] for n in range(HISTORY_DAYS, 0, -1)]      # (oldest first)
        self.assertEqual(errors, expected)

    def test_the_chance_of_a_range_is_the_share_of_the_past_errors_that_put_it_there(self):
        # 50.2 plus -2, -1, 0, 1, 2 is 48.2, 49.2, 50.2, 51.2, 52.2
        self.assertEqual(self.run_lisp("(weather-chance 48.5 50.5 50.2 '(-2 -1 0 1 2))"), 0.4)
        self.assertEqual(self.run_lisp("(weather-chance (- inf) 48.5 50.2 '(-2 -1 0 1 2))"), 0.2)
        self.assertEqual(self.run_lisp("(weather-chance 52.5 inf 50.2 '(-2 -1 0 1 2))"), 0)


class TestEnsemble(KalshiTestCase):
    """Two models over the 30 days before DAY: "steady" is always 2 degrees low (its errors don't spread), "wild" is
    right on average but off by 3 either way, in turn."""

    def setUp(self):
        super().setUp()
        self.run_lisp("""
          (define settled (make-hash-table))
          (define steady (make-hash-table))
          (define wild (make-hash-table))
          (define histories (make-hash-table))
          (dotimes (i 30)
            (let ((d (date-add-days day (- -1 i))))
              (hash-table-set! settled d 60)
              (hash-table-set! steady d 58)
              (hash-table-set! wild d (if (even? i) 63 57))))
          (hash-table-set! histories "steady" steady)
          (hash-table-set! histories "wild" wild)
          (define first-day (date-add-days day -30))
          (define last-day (date-add-days day -1))
          (define fits (weather--model-fits '("steady" "wild") histories settled first-day last-day))""")

    def test_each_model_has_its_bias_and_the_spread_of_its_errors(self):
        self.assertEqual(self.numbers("(map weather-model-fit-bias fits)"), [2.0, 0.0])
        # steady's errors don't spread at all: taken to spread by the least there is, half a degree
        self.assertEqual(self.numbers("(map weather-model-fit-spread fits)"), [0.5, 3.0])
        self.assertEqual(self.numbers("(map weather-model-fit-weight fits)"), [4.0, 1 / 9])

    def test_the_combined_forecast_is_the_weighted_average_of_the_corrected_ones(self):
        # steady says 68 (70 once corrected), wild 73: weights 4 and 1/9
        combined = self.run_lisp("""(weather--combined fits (lambda (m) (if (equal? m "steady") 68 73)))""")
        self.assertAlmostEqual(combined, (4 * 70 + 73 / 9) / (4 + 1 / 9))
        alone = self.run_lisp("""(weather--combined fits (lambda (m) (if (equal? m "steady") '() 73)))""")
        self.assertAlmostEqual(alone, 73)          # (a model without a forecast is left out)
        self.assertEqual(self.show("(weather--combined fits (lambda (m) '()))"), "()")

    def test_the_ensembles_errors_are_those_of_the_combined_forecast_on_the_days_before(self):
        self.run_lisp("""(define today (make-hash-table))
                         (hash-table-set! today "steady" 68)
                         (hash-table-set! today "wild" 73)
                         (define e (weather--ensemble today histories settled first-day last-day '("steady" "wild")))""")
        w = 4 / (4 + 1 / 9)
        self.assertAlmostEqual(self.run_lisp("(car e)"), w * 70 + (1 - w) * 73)
        # each day before: steady corrected is 60 (right), wild 63 or 57
        expected = [-(1 - w) * 3 if i % 2 == 0 else (1 - w) * 3 for i in range(29, -1, -1)]
        for got, want in zip(self.numbers("(cdr e)"), expected):
            self.assertAlmostEqual(got, want)

    def test_with_one_model_it_is_the_models_forecast_plus_its_past_errors(self):
        self.run_lisp("""(define today (make-hash-table))
                         (hash-table-set! today "wild" 73)
                         (define e (weather--ensemble today histories settled first-day last-day '("wild")))""")
        chances = self.run_lisp("(car e)"), sorted(self.numbers("(map (lambda (x) (+ (car e) x)) (cdr e))"))
        self.assertEqual(chances[0], 73)
        self.assertEqual(chances[1], [70.0] * 15 + [76.0] * 15)

    def test_the_models_are_asked_for_by_name_and_read_from_their_own_columns(self):
        self.run_lisp('(weather-model-forecasts "KXHIGHNY" day :models (list "gfs_global" "icon_seamless"))')
        self.assertIn("models=gfs_global%2Cicon_seamless", self.web.urls[-1])
        self.assertEqual(self.show('(weather--model-temperatures #H(("t_a" . (1 2)) ("t" . (3))) "t" "a")'), "(1 2)")
        self.assertEqual(self.show('(weather--model-temperatures #H(("t" . (3))) "t" "a")'), "(3)")


class TestCompare(KalshiTestCase):

    def test_each_market_beside_its_chance_and_the_edge_after_the_fee(self):
        table = '(kalshi-weather-compare "KXHIGHNY" :day day :days 30 :lead 0)'
        self.assertEqual(self.column(table, "chance %"), [20.0, 40.0, 40.0, 0.0])
        bids_asks = [(float(b), float(a)) for b, a in OPEN_PRICES]
        chances = [0.2, 0.4, 0.4, 0.0]
        buy_yes = [round(1000 * (p - a - order_fee(a, 1))) / 10 for p, (b, a) in zip(chances, bids_asks)]
        buy_no = [round(1000 * (b - p - order_fee(b, 1))) / 10 for p, (b, a) in zip(chances, bids_asks)]
        self.assertEqual(self.column(table, "buy yes edge %"), buy_yes)
        self.assertEqual(self.column(table, "buy no edge %"), buy_no)
        self.assertIn("forecast 50.2 degrees", self.printed())

    def test_the_latest_forecasts_of_each_hour_are_not_used_they_had_hindsight(self):
        self.run_lisp('(kalshi-weather-compare "KXHIGHNY" :day day :days 30 :lead 0)')
        self.assertTrue(all("temperature_2m_previous_day1" in url
                            for url in self.web.urls if "previous-runs-api" in url))
        with self.assertRaises(LispError):
            self.run_lisp('(weather-forecast-history "KXHIGHNY" (date 2026 3 1) (date 2026 3 5) :lead 0)')

    def test_too_few_past_days_is_an_error(self):
        with self.assertRaises(LispError) as raised:
            self.run_lisp('(kalshi-weather-compare "KXHIGHNY" :day day :days 10 :lead 1)')
        self.assertIn("give more :days", str(raised.exception))


class TestBacktest(KalshiTestCase):

    def test_trades_at_the_prices_of_noon_the_day_before(self):
        self.web.settled_today = True                      # DAY settled at 51.2: "51 to 52" won
        self.web.candles["KXHIGHNY-" + kalshi_day(DAY)] = OPEN_PRICES
        self.run_lisp('(define b (kalshi-weather-backtest "KXHIGHNY" :from day :to day :days 25 :edge 0.03 '
                      ':contracts 10))')
        # the prices asked for: those of the 3 hours up to noon in New York (standard time) the day before
        noon = (DAY - datetime.timedelta(days=1) - datetime.date(1970, 1, 1)).days * SECONDS_PER_DAY + (12 - EST) * 3600
        self.assertEqual(self.web.windows, [("KXHIGHNY-" + kalshi_day(DAY), noon - 3 * 3600, noon)])
        # the forecast of DAY made the day before is FORECAST; the errors are of the 25 days before the day before
        trades = "(weather-backtest-trades b)"
        chances = self.column("(weather-backtest-markets b)", "chance")
        self.assertEqual(chances, [0.2, 0.4, 0.4, 0.0])
        # 48 or below: 20% against an ask of 12 cents -- buy yes, and lose it; 49 to 50: 40% against 33 cents -- buy,
        # but only the 7 contracts that traded in the hour; 51 to 52: 40% against a bid of 50 cents -- buy no at 50,
        # and lose it; 53 or above: 0% against 5 -- buy no
        self.assertEqual(self.column(trades, "side"), ["buy yes", "buy yes", "buy no", "buy no"])
        self.assertEqual(self.column(trades, "contracts"), [10, 7, 10, 10])
        expected = [10 * (0 - 0.12) - order_fee(0.12, 10), 7 * (0 - 0.33) - order_fee(0.33, 7),
                    10 * (0.50 - 1) - order_fee(0.50, 10), 10 * (0.05 - 0) - order_fee(0.05, 10)]
        for got, want in zip(self.column(trades, "profit"), expected):
            self.assertAlmostEqual(got, want)
        self.assertAlmostEqual(self.column(trades, "price")[2], 0.5)
        summary = dict(zip(self.column("(weather-backtest-summary b)", "measure"),
                           self.column("(weather-backtest-summary b)", "value")))
        self.assertEqual(summary["trades"], 4)
        self.assertEqual(summary["contracts bought"], 37)
        self.assertAlmostEqual(summary["profit, dollars"], sum(expected))
        self.assertAlmostEqual(summary["profit a contract, dollars"], sum(expected) / 37)
        outcomes = [0, 0, 1, 0]
        middles = [(float(b) + float(a)) / 2 for b, a in OPEN_PRICES]
        self.assertAlmostEqual(summary["Brier score of the market's (middle of bid and ask)"],
                               sum((m - o) ** 2 for m, o in zip(middles, outcomes)) / 4)
        self.assertAlmostEqual(summary["Brier score of the forecast's chances"],
                               sum((p - o) ** 2 for p, o in zip([0.2, 0.4, 0.4, 0.0], outcomes)) / 4)

    def test_a_backtest_can_be_traded_again_with_another_order_size(self):
        self.web.settled_today = True
        self.web.candles["KXHIGHNY-" + kalshi_day(DAY)] = OPEN_PRICES
        self.run_lisp('(define b (kalshi-weather-backtest "KXHIGHNY" :from day :to day :days 25 :contracts 10))')
        asked = len(self.web.urls)
        self.run_lisp("(define one (weather-backtest-again b :contracts 1))")
        self.assertEqual(len(self.web.urls), asked)              # (nothing asked for again)
        self.assertEqual(self.column("(weather-backtest-trades one)", "contracts"), [1, 1, 1, 1])
        self.assertEqual(self.column("(weather-backtest-trades (weather-backtest-again b :edge 0.07 :contracts 10))",
                                     "range"), ["T49", "B51.5"])

    def test_no_trade_without_enough_edge_or_without_contracts_traded(self):
        row = "(list day \"t\" \"r\" 0.30 0.33 %s 1 %s)"
        self.assertEqual(self.show("(kalshi--trade %s 0.03 1)" % (row % (0.36, 100))), "()")
        self.assertEqual(self.show("(fourth (kalshi--trade %s 0.03 1))" % (row % (0.40, 100))), '"buy yes"')
        self.assertEqual(self.show("(kalshi--trade %s 0.03 1)" % (row % (0.40, 0))), "()")
        # one contract at 33 cents pays a fee of 2 cents (1.55 rounded up), a hundred 1.55 cents each: 4.8 cents of edge
        # less the fee is too little for one, and enough for a hundred
        self.assertEqual(self.show("(kalshi--trade %s 0.03 1)" % (row % (0.378, 100))), "()")
        self.assertEqual(self.show("(fourth (kalshi--trade %s 0.03 100))" % (row % (0.378, 100))), '"buy yes"')


if __name__ == "__main__":
    unittest.main()
