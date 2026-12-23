"""What is done with company-screen's table: choosing from it, saving it, and seeing how the choice did (lib/company_screens.lsp), and the
calls to sell against its stocks (lib/covered_calls.lsp). A made-up table, option chains, and prices: no network."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

from lisp_core import LispVector, Symbol
from lisp_tables import table_from_tuples

NAN = float("nan")
# A company that passes every test of company-screen-candidates, and a call on whose stock can be sold
GOOD = {"ticker": "GOOD", "name": "GOOD INC", "market cap ($M)": 5000.0, "price": 100.0, "dollar volume a day": 50e6, "value rank": 90.0,
        "quality rank": 90.0, "momentum rank": 80.0, "price/earnings": 12.0, "price/estimate": 11.0, "free cash flow yield %": 8.0,
        "net debt/EBITDA": 1.0, "income check": 1, "dividend yield %": 0.0, "options": 1, "next earnings": "2027-02-01",
        "last earnings": "2026-11-02", "next ex-dividend": "2027-03-01"}


def stocks_table(*changes):
    """A table of stocks, each GOOD but for the changes given (which may add columns: each row must have them)."""
    rows = [dict(GOOD, **change) for change in changes]
    names = list(rows[0])
    return table_from_tuples([tuple(row[name] for name in names) for row in rows], names)


class ScreensTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        for library in ("company_screens.lsp", "covered_calls.lsp"):
            lisp_core.run_file(os.path.join(LIB, library), self.env)

    def define(self, name, value):
        self.env[Symbol(name)] = value

    def shown_by(self, source):
        """What running the source shows."""
        before = len(self.printed())
        self.run_lisp(source)
        return self.printed()[before:]

    def column(self, source, name):
        return [str(v) if isinstance(v, (str, lisp_core.LispDate)) else v
                for v in self.run_lisp('(table-column %s "%s")' % (source, name)).items.tolist()]


class TestCandidates(ScreensTestCase):

    def test_each_limit_leaves_out_the_company_that_breaks_it(self):
        broken = {"market cap ($M)": 900.0, "dollar volume a day": 1e6, "value rank": 70.0, "quality rank": 70.0, "momentum rank": 40.0,
                  "price/earnings": 30.0, "price/estimate": 25.0, "free cash flow yield %": 1.0, "net debt/EBITDA": 4.0, "income check": 0}
        self.define("stocks", stocks_table({}, *[{"ticker": column, column: value} for column, value in broken.items()]))
        self.assertEqual(self.column("(company-screen-candidates stocks)", "ticker"), ["GOOD"])
        self.assertEqual(self.column("(company-screen-candidates stocks :least-momentum-rank 0)", "ticker"), ["GOOD", "momentum rank"])

    def test_what_is_not_known(self):
        optional = ("price/estimate", "free cash flow yield %", "net debt/EBITDA", "dollar volume a day", "income check")
        needed = ("price/earnings", "value rank", "quality rank", "momentum rank")
        self.define("stocks", stocks_table(*[{"ticker": column, column: NAN} for column in optional + needed]))
        self.assertEqual(self.column("(company-screen-candidates stocks)", "ticker"), list(optional))


class TestSavedScreens(ScreensTestCase):

    def save(self, day, *changes):
        self.define("stocks", stocks_table(*changes))
        return self.run_lisp('(save-company-screen stocks "screens.db" :day "%s")' % day)

    def save_monthly(self, day, options=""):
        """What save-monthly-company-screen shows on a day when company-screen gives self.stocks."""
        return self.shown_by('(save-monthly-company-screen "creds" "screens.db" :day (string->date "%s") :fewest-stocks 2 %s)' % (day, options))

    def test_the_first_screen_of_each_month_is_kept(self):
        self.define("stocks", stocks_table({}, {"ticker": "B"}))
        self.run_lisp('(define times-made 0)')
        self.run_lisp('(define (company-screen creds) (set! times-made (+ times-made 1)) stocks)')
        with in_a_temporary_folder():
            self.assertIn("2026-11-03: saved the screen of 2 stocks in screens.db.", self.save_monthly("2026-11-03"))
            self.assertIn("2026-11-30: this month's screen is saved already, of 2026-11-03.", self.save_monthly("2026-11-30"))
            self.assertEqual(self.run_lisp("times-made"), 1)                                # (it wasn't made again only to be dropped)
            self.save_monthly("2026-12-01")
            self.save_monthly("2027-11-05")                                                 # (November of another year)
            self.assertEqual(self.column('(saved-company-screens "screens.db")', "day"), ["2026-11-03", "2026-12-01", "2027-11-05"])

    def test_a_screen_missing_most_of_its_stocks_is_not_kept(self):
        self.define("stocks", stocks_table({}))
        self.run_lisp("(define (company-screen creds) stocks)")
        with in_a_temporary_folder():
            self.assertLispError('(save-monthly-company-screen "creds" "screens.db" :day (date 2026 11 3))', "the screen has only 1 stocks")
            self.assertEqual(self.column('(saved-company-screens "screens.db")', "day"), [])
            self.define("stocks", stocks_table({}, {"ticker": "B"}))                        # (the next day it is whole)
            self.assertIn("saved the screen of 2 stocks", self.save_monthly("2026-11-04"))

    def test_a_screen_comes_back_as_it_was_saved(self):
        with in_a_temporary_folder():
            self.save("2026-11-16", {}, {"ticker": "EMPTY", "price/earnings": NAN})
            self.save("2026-12-16", {})
            self.save("2026-12-16", {}, {"ticker": "B"}, {"ticker": "C"})                   # (the second of a day is kept)
            self.assertEqual(self.column('(saved-company-screens "screens.db")', "day"), ["2026-11-16", "2026-12-16"])
            self.assertEqual(self.column('(saved-company-screens "screens.db")', "stocks"), [2, 3])
            self.assertEqual(self.column('(saved-company-screen "screens.db" (date 2026 11 16))', "ticker"), ["GOOD", "EMPTY"])
            self.assertTrue(math.isnan(self.column('(saved-company-screen "screens.db" "2026-11-16")', "price/earnings")[1]))

    def test_how_the_chosen_did(self):
        dear = {"price/earnings": 50.0}                                                     # (not chosen)
        with in_a_temporary_folder():
            self.save("2026-01-01", {"ticker": "UP", "dividend yield %": 3.65}, {"ticker": "SPLIT"}, {"ticker": "GONE"},
                      dict(dear, ticker="DEAR"))
            self.save("2026-01-11", {"ticker": "UP", "price": 110.0, "market cap ($M)": 5500.0},
                      {"ticker": "SPLIT", "price": 60.0, "market cap ($M)": 6000.0},        # (2 for 1, and up 20%)
                      dict(dear, ticker="DEAR", price=90.0, **{"market cap ($M)": 4500.0}), {"ticker": "NEW", "price": 500.0})
            self.run_lisp('(define results (company-screen-results "screens.db"))')
            self.assertEqual((self.column("results", "chosen"), self.column("results", "gone")), ([3], [1]))
            chosen = (10 + 3.65 * 10 / 365 + 20) / 2
            self.assertAlmostEqual(self.column("results", "chosen return %")[0], chosen)
            self.assertAlmostEqual(self.column("results", "all return %")[0], (2 * chosen - 10) / 3)
            shown = self.shown_by("(show-company-screen-results results)")
            self.assertIn("Over 1 period, the stocks chosen made 15.1% and all of them 6.7%", shown)
            self.assertIn("too few periods", shown)
            all_the_same = ('(company-screen-results "screens.db" :choose (lambda (s) (table-where s "ticker" "DEAR")) '
                            ':among (lambda (s) (table-where s "ticker" "DEAR")))')
            self.assertAlmostEqual(self.column(all_the_same, "difference %")[0], 0.0)

    def test_a_stock_that_stopped_trading_counts_at_what_its_holders_got(self):
        def ended(ticker, stopped, how, value):
            return {"ticker": ticker, "stopped trading": stopped, "how it ended": how, "value when it stopped": value}
        live = {"stopped trading": None, "how it ended": None, "value when it stopped": NAN}
        with in_a_temporary_folder():
            self.save("2026-01-01", dict(live, **{"market cap ($M)": 3000.0}), ended("BUST", "2026-01-20", "bankrupt", 0.0),
                      ended("BOUGHT", "2026-01-15", "bought", 130.0), ended("LATER", "2026-05-01", "other", 70.0),
                      dict(live, ticker="DEAR", **{"price/earnings": 50.0}))
            self.save("2026-02-01", dict(live, price=110.0, **{"market cap ($M)": 5500.0}), dict(live, ticker="LATER"),
                      dict(live, ticker="DEAR", **{"price/earnings": 50.0}))
            self.run_lisp('(define results (company-screen-results "screens.db"))')
            self.assertEqual((self.column("results", "chosen"), self.column("results", "gone")), ([4], [0]))
            self.assertAlmostEqual(self.column("results", "chosen return %")[0], (10 - 100 + 30 + 0) / 4)
            self.assertAlmostEqual(self.column("results", "all return %")[0], (10 - 100 + 30 + 0 + 0) / 5)

    def test_periods_are_compounded(self):
        with in_a_temporary_folder():
            for day, price in (("2026-01-01", 100.0), ("2026-02-01", 110.0), ("2026-03-01", 121.0)):
                self.save(day, {"price": price, "market cap ($M)": 50 * price})
            self.assertIn("Over 2 periods, the stocks chosen made 21.0%",
                          self.shown_by('(show-company-screen-results (company-screen-results "screens.db"))'))

    def test_how_sure_the_difference_is(self):
        with in_a_temporary_folder():
            for day, chosen, others in (("2026-01-01", 100.0, 100.0), ("2026-02-01", 110.0, 100.0), ("2026-03-01", 99.0, 100.0),
                                        ("2026-04-01", 108.9, 100.0)):
                self.save(day, {"price": chosen, "market cap ($M)": 50 * chosen},
                          {"ticker": "DEAR", "price/earnings": 50.0, "price": others, "market cap ($M)": 50 * others})
            shown = self.shown_by('(show-company-screen-results (company-screen-results "screens.db"))')
        # The chosen made 10, -10 and 10 points more than the average of both, which is half of what they made
        self.assertIn("On average the chosen did +1.67 points a period better, give or take 3.33 (a standard error): 0.5 standard errors from 0, "
                      "which luck alone could well make", shown)

    def test_one_screen_is_not_enough(self):
        with in_a_temporary_folder():
            self.save("2026-12-16", {})
            self.assertLispError('(company-screen-results "screens.db")', "there must be two saved screens or more")


class TestBacktest(ScreensTestCase):

    def setUp(self):
        super().setUp()
        self.made = []
        self.define("company-screen-as-of", self.fake_screen)
        self.define("today", lambda: self.run_lisp("(date 2025 3 15)"))

    def fake_screen(self, creds, day, *options):
        """The screen of a day: GOOD at 100, then 1% more each month."""
        self.made.append(str(day))
        months = (day.date.year - 2024) * 12 + day.date.month - 12
        return stocks_table({"price": 100.0 * 1.01 ** months, "market cap ($M)": 5000.0 * 1.01 ** months})

    def test_a_screen_for_the_first_of_each_month_and_none_twice(self):
        with in_a_temporary_folder():
            self.run_lisp('(company-screen-backtest "creds" "past.db" :from (date 2024 12 1) :to (date 2025 2 1))')
            self.assertEqual(self.made, ["2024-12-01", "2025-01-01", "2025-02-01"])
            days = self.column('(company-screen-backtest "creds" "past.db")', "day")
            self.assertEqual(days, ["2024-12-01", "2025-01-01", "2025-02-01", "2025-03-01"])
            self.assertEqual(self.made[3:], ["2025-03-01"], "only the day not saved yet, and none after today")
            self.assertEqual([round(r, 6) for r in self.column('(company-screen-results "past.db")', "chosen return %")], [1.0, 1.0, 1.0])

    def test_the_database_is_passed_on(self):
        given = []
        self.define("company-screen-as-of", lambda creds, day, *options: given.append([str(o) for o in options]) or stocks_table({}))
        with in_a_temporary_folder():
            self.run_lisp('(company-screen-backtest "creds" "past.db" :from (date 2025 3 1) :database "prices.db")')
        self.assertEqual(given, [[":least-market-cap", "300000000.0", ":dividends", "True", ":database", "prices.db"]])

    def test_every_few_months(self):
        with in_a_temporary_folder():
            self.run_lisp('(company-screen-backtest "creds" "past.db" :from (date 2024 12 20) :months 2)')
        self.assertEqual(self.made, ["2024-12-01", "2025-02-01"])

    def test_the_benchmark(self):
        prices = table_from_tuples([("2024-11-29", 100.0), ("2024-12-02", 101.0), ("2024-12-31", 110.0), ("2025-01-02", 120.0),
                                    ("2025-01-31", 121.0)], ["date", "close"])
        dividends = table_from_tuples([("2024-12-15", 1.0), ("2025-02-01", 5.0)], ["ex-date", "amount"])
        self.define("fmp-prices", lambda creds, symbol, *options: prices)
        self.define("fmp-dividends", lambda creds, symbol: dividends)
        with in_a_temporary_folder():
            self.run_lisp('(company-screen-backtest "creds" "past.db" :from (date 2024 12 1) :to (date 2025 2 1))')
            self.run_lisp('(define results (add-benchmark-returns (company-screen-results "past.db") "creds" "SPY"))')
            self.assertEqual([round(r, 6) for r in self.column("results", "SPY return %")], [11.0, 10.0])     # (110 + 1 over 100; 121 over 110)
            self.assertIn("and SPY 22.1%", self.shown_by("(show-company-screen-results results)"))


TODAY, EXPIRATION = "2026-12-16", "2027-01-15"
CHAIN_COLUMNS = ["symbol", "type", "strike", "expiration-date", "underlying", "underlying-price", "bid", "ask", "implied-volatility",
                 "delta", "open-interest"]


def chain_table(**changes):
    """Three calls on a stock at 100: the one at 105 has a delta of 0.31."""
    chosen = dict({"bid": 1.50, "ask": 1.60, "implied-volatility": 0.30, "delta": 0.31, "open-interest": 500}, **changes)
    rows = [("IN", "Call", 95.0, EXPIRATION, "GOOD", 100.0, 6.0, 6.2, 0.31, 0.30, 500),                  # (in the money: not to be sold)
            ("CHOSEN", "Call", 105.0, EXPIRATION, "GOOD", 100.0, *(chosen[c] for c in CHAIN_COLUMNS[6:])),
            ("FAR", "Call", 110.0, EXPIRATION, "GOOD", 100.0, 0.5, 0.6, 0.29, 0.16, 500)]
    return table_from_tuples(rows, CHAIN_COLUMNS)


def daily_prices(move=0.01, jump_on=None, jump=0.2):
    """Daily closes to TODAY that go up and down by a move; and by a jump, on one day."""
    days = [datetime.date(2026, 9, 1) + datetime.timedelta(days=i) for i in range(107)]
    days = [day for day in days if day.weekday() < 5]
    closes, close = [], 100.0
    for i, day in enumerate(days):
        close *= math.exp((move if i % 2 else -move) + (jump if day.isoformat() == jump_on else 0))
        closes.append(close)
    return table_from_tuples(list(zip([day.isoformat() for day in days], closes)), ["date", "close"])


class TestActualVolatility(ScreensTestCase):

    def test_of_moves_up_and_down_the_same(self):
        self.define("prices", daily_prices(move=0.01))
        self.assertAlmostEqual(self.run_lisp("(covered-call-actual-volatility prices)"), 0.01 * math.sqrt(60 / 59) * math.sqrt(252), places=6)

    def test_the_jump_on_earnings_is_left_out_on_the_day_or_the_day_after(self):
        calm = 0.01 * math.sqrt(252)
        for jump_day in ("2026-11-02", "2026-11-03"):
            self.define("prices", daily_prices(move=0.01, jump_on=jump_day))
            self.assertGreater(self.run_lisp("(covered-call-actual-volatility prices)"), 2 * calm)
            left_out = self.run_lisp("(covered-call-actual-volatility prices :earnings (date 2026 11 2))")
            self.assertAlmostEqual(left_out, calm, delta=0.03 * calm)

    def test_too_few_moves(self):
        self.define("prices", daily_prices())
        self.assertTrue(math.isnan(self.run_lisp("(covered-call-actual-volatility (table-head prices 20))")))


class TestExpiration(ScreensTestCase):

    def test_the_third_friday_or_the_day_before_a_holiday(self):
        for start, expiration in (("2026 12 17", "2027-01-15"), ("2026 12 26", "2027-02-19"), ("2027 2 20", "2027-03-19"),
                                  ("2025 3 25", "2025-04-17")):                             # (April 18, 2025 was Good Friday)
            self.assertEqual(str(self.run_lisp("(covered-call-expiration :from (date %s))" % start)), expiration, start)
        self.assertEqual(str(self.run_lisp("(covered-call-expiration :from (date 2026 12 26) :least-days 7)")), "2027-01-15")


class TestCoveredCalls(ScreensTestCase):

    def setUp(self):
        super().setUp()
        self.chains, self.asked = {}, []
        self.define("schwab-option-chain", self.fake_chain)
        self.define("schwab-price-history", lambda creds, ticker, *options: daily_prices(move=0.01))         # (a volatility of 0.16)
        self.define("market-open?", lambda: True)
        self.define("today", lambda: self.run_lisp("(date 2026 12 16)"))
        self.define("stock-returns--ask-schwab", lambda thing: lisp_core.apply_proc(thing, []))

    def fake_chain(self, creds, ticker, *options):
        self.asked.append(str(ticker))
        return self.chains.get(str(ticker), chain_table())

    def screen(self, *changes, options=""):
        self.define("stocks", stocks_table(*changes))
        self.run_lisp('(define calls (covered-call-screen "creds" stocks :expiration "%s" %s))' % (EXPIRATION, options))
        return dict(zip(self.column("calls", "ticker"), self.column("calls", "fails")))

    def test_the_numbers_of_a_call(self):
        self.assertEqual(self.screen({}), {"GOOD": ""})
        row = {name: self.column("calls", name)[0] for name in ("strike", "premium %", "premium % a year", "if called %", "breakeven",
                                                                "implied volatility %", "volatility ratio", "bid-ask %")}
        self.assertEqual((row["strike"], row["premium %"], row["breakeven"]), (105.0, 1.5, 98.5))
        self.assertAlmostEqual(row["premium % a year"], 1.5 * 365 / 30)
        self.assertAlmostEqual(row["if called %"], 6.5)
        self.assertAlmostEqual(row["implied volatility %"], 30.0)
        self.assertAlmostEqual(row["volatility ratio"], 0.30 / (0.01 * math.sqrt(252)), delta=0.05)
        self.assertAlmostEqual(row["bid-ask %"], 100 * 0.10 / 1.55)

    def test_what_is_known_already_is_not_asked_about(self):
        fails = self.screen({}, {"ticker": "NONE", "options": 0}, {"ticker": "EARN", "next earnings": EXPIRATION},
                            {"ticker": "DIV", "next ex-dividend": "2026-12-20"}, {"ticker": "UNKNOWN", "next earnings": None})
        self.assertEqual(fails, {"GOOD": "", "UNKNOWN": "", "NONE": "no options", "EARN": "earnings before it expires",
                                 "DIV": "ex-dividend before it expires"})
        self.assertEqual(self.asked, ["GOOD", "UNKNOWN"])
        allowed = self.screen({"ticker": "EARN", "next earnings": EXPIRATION}, {"ticker": "DIV", "next ex-dividend": "2026-12-20"},
                              options=":allow-earnings #t :allow-dividends #t")
        self.assertEqual(allowed, {"EARN": "", "DIV": ""})

    def test_what_is_wrong_with_a_call(self):
        self.chains = {"CHEAP": chain_table(**{"implied-volatility": 0.15}), "WIDE": chain_table(ask=2.50), "FEW": chain_table(**{"open-interest": 5}),
                       "NOBID": chain_table(bid=0.0), "EMPTY": self.run_lisp("(table-filter calls0 (vector 0 0 0))", calls0=chain_table())}
        fails = self.screen(*[{"ticker": ticker} for ticker in self.chains])
        self.assertEqual(fails, {"CHEAP": "not priced above how much it moves", "WIDE": "bid and ask far apart", "FEW": "little open interest",
                                 "NOBID": "no call near that delta with a bid", "EMPTY": "no calls that expire then"})

    def run_lisp(self, source, **values):
        for name, value in values.items():
            self.define(name, value)
        return super().run_lisp(source)

    def test_the_best_paid_for_its_risk_first_and_then_what_fails(self):
        self.chains = {"A": chain_table(**{"implied-volatility": 0.25}), "B": chain_table(**{"implied-volatility": 0.40}),
                       "C": chain_table(ask=3.0, **{"implied-volatility": 0.90})}
        self.assertEqual(list(self.screen({"ticker": "A"}, {"ticker": "B"}, {"ticker": "C"})), ["B", "A", "C"])

    def test_what_is_shown(self):
        self.define("stocks", stocks_table({}, {"ticker": "NONE", "options": 0}))
        self.assertIn("Asking Schwab about the calls of 1 stock that", self.shown_by('(define calls (covered-call-screen "creds" stocks :expiration "%s"))' % EXPIRATION))
        shown = self.shown_by("(show-covered-calls calls)")
        self.assertIn("1 of 2 stocks have a call that passes, expiring 2027-01-15", shown)
        self.assertIn("no options", shown)

    def test_the_tickers_asked_for(self):
        self.define("stocks", stocks_table({}, {"ticker": "B"}))
        shown = self.shown_by('(define calls (covered-call-screen "creds" stocks :tickers \'("B" "ZZZ") :expiration "%s"))' % EXPIRATION)
        self.assertIn("Not in the table of stocks, so left out: ZZZ", shown)
        self.assertEqual(self.column("calls", "ticker"), ["B"])
        self.assertLispError('(covered-call-screen "creds" stocks :tickers \'("ZZZ"))', "there are no stocks to look at")

    def test_a_saved_screen_has_its_dates_as_text_and_is_taken_too(self):
        self.define("stocks", stocks_table({}))
        with in_a_temporary_folder():
            self.run_lisp('(save-company-screen stocks "screens.db" :day "2026-12-16")')
            self.run_lisp('(define calls (covered-call-screen "creds" (saved-company-screen "screens.db" "2026-12-16") :expiration "%s"))' % EXPIRATION)
        self.assertEqual(self.column("calls", "fails"), [""])


if __name__ == "__main__":
    unittest.main()
