"""compare-companies while the market is open: each stock's bid and ask, and their sizes, at the top of the sheet, and the
valuation at the ask. Made-up companies, with the SEC, Schwab, and Google faked -- no network."""

import datetime

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_fmp
import lisp_schwab
from test_compare_valuation import SOFTWARE, ValuationTestCase
from test_financial_compare import scaled
from test_financial_model import made_up_facts

NOW = datetime.datetime(2026, 12, 14, 10, 57, tzinfo=lisp_schwab.MARKET_TIME_ZONE)           # a Monday


def milliseconds(hour, minute=0, day=14):
    """Schwab's way of writing a time of this day, in New York."""
    when = datetime.datetime(2026, 12, day, hour, minute, tzinfo=lisp_schwab.MARKET_TIME_ZONE)
    return int(when.timestamp() * lisp_schwab.MILLISECONDS_PER_SECOND)


def quote(bid, bid_size, ask, ask_size, last, posted=None):
    return {"bidPrice": bid, "bidSize": bid_size, "askPrice": ask, "askSize": ask_size, "lastPrice": last,
            "quoteTime": milliseconds(10, 56) if posted is None else posted}


class QuotesTestCase(ValuationTestCase):
    """The market is open, and Schwab has the quotes in self.quotes."""

    market_open = True

    def setUp(self):
        super().setUp()
        self.quotes = {"ABC": quote(39.5, 300, 40.0, 1200, 39.8), "BIG": quote(89.0, 100, 90.0, 7000, 89.5)}
        self.fundamentals = {}                                                    # (what Schwab has of their earnings and debt)
        self.optionable = {"ABC": True, "BIG": False}
        self.volumes = {}                                                         # symbol -> {day of December 2026: shares traded}
        patcher = mock.patch.object(lisp_schwab, "new_york_now", lambda: NOW)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.add("ABC", made_up_facts())
        self.add("BIG", scaled(made_up_facts(), 2.0, "Big Co"))

    def schwab_answer(self, credentials_path, path, who, parameters):
        if path.endswith("/instruments"):
            return {"instruments": [{"symbol": symbol, "fundamental": self.fundamentals[symbol]}
                                    for symbol in parameters["symbol"].split(",") if symbol in self.fundamentals]}
        if path.endswith("/pricehistory"):
            symbol = parameters["symbol"]
            if symbol not in self.volumes:
                return {}
            return {"symbol": symbol, "candles": [{"datetime": milliseconds(1, day=day), "volume": volume}
                                                  for day, volume in self.volumes[symbol].items()]}
        return {symbol: {"quote": self.quotes[symbol], "reference": {"optionable": self.optionable.get(symbol)}}
                for symbol in parameters["symbols"].split(",") if symbol in self.quotes}

    def notes(self):
        return "\n".join(self.labels("Notes"))


class TestTheQuotesAtTheTop(QuotesTestCase):

    def test_the_section_is_just_below_the_companies_names(self):
        self.compare(["ABC", "BIG"])
        self.assertEqual(self.labels()[2:10],
                         ["Company", "Quotes (Schwab, 2026-12-14 10:57 New York time)", "Bid price", "Bid size, shares",
                          "Ask price", "Ask size, shares", "Period ends", "Fiscal period, currency"])
        for column, (bid, bid_size, ask, ask_size) in ((1, (39.5, 300, 40.0, 1200)), (2, (89.0, 100, 90.0, 7000))):
            self.assertEqual([self.value(label, column) for label in ("Bid price", "Bid size, shares", "Ask price", "Ask size, shares")],
                             [bid, bid_size, ask, ask_size])
        self.assertEqual(len({len(row) for row in self.tab()}), 1)                # every row is as wide as the header
        self.assertEqual(self.written[-1][1][0]["frozen_rows"], 3)                # (the names stay in sight)

    def test_with_a_basis_the_comparison_tab_links_to_the_quotes(self):
        self.compare(["ABC", "BIG"], ':basis "revenue"')
        self.assertEqual(self.value("Ask price", 2, "As reported"), 90.0)
        self.assertEqual(self.value("Ask price", 2), 90.0)
        ask_row = next(row for row in self.tab() if row and row[0] and row[0][0] == "Ask price")
        self.assertEqual(ask_row[2][0], "='As reported'!C7")
        self.assertEqual(self.value("Share price", 2, exact=False), 90.0)

    def test_the_days_in_the_period_and_the_listed_options_are_the_last_rows(self):
        for options in ("", ':basis "revenue"'):
            self.compare(["ABC", "BIG"], options)
            self.assertEqual(self.labels()[-2:], ["Days in the period", "Listed options"])
            self.assertEqual(self.value("Days in the period", 1), 365.0)
            self.assertEqual([self.value("Listed options", column) for column in (1, 2)], ["yes", "no"])


class TestTheValuationAtTheAsk(QuotesTestCase):

    def test_the_price_is_the_ask_and_the_multiples_follow(self):
        self.make_database([("ABC", "Software", 10e9, 50.0), ("BIG", "Software", 20e9, 70.0)])            # (not these prices)
        self.compare(["ABC", "BIG"])
        self.assertIn("Valuation (at the ask prices)", self.labels())
        for column, ask in ((1, 40.0), (2, 90.0)):
            market = ask * self.value("Diluted shares, millions", column)
            self.assertAlmostEqual(self.value("Share price", column, exact=False), ask)
            self.assertAlmostEqual(self.value("Market value of the shares", column, exact=False), market)
            self.assertAlmostEqual(self.value("Price / sales", column, exact=False), market / self.value("Revenue", column))
            self.assertAlmostEqual(self.value("Price / earnings per share of the last four quarters", column, exact=False),
                                   ask / self.value("Earnings per share, diluted", column))
        self.assertIn("Share prices: the ask prices at the top of the sheet", self.notes())

    def test_the_price_is_a_formula_so_changing_the_ask_changes_the_valuation(self):
        self.compare(["ABC", "BIG"])
        price = next(row for row in self.tab() if row and row[0] and row[0][0].startswith("Share price"))
        self.assertEqual([cell[0] for cell in price[1:3]], ["=B7", "=C7"])

    def test_a_stock_nobody_is_quoting_is_valued_at_its_last_price(self):
        self.quotes["BIG"] = quote(0.0001, 100, 2000.0, 100, 88.0)                # (the placeholders of before the open)
        self.compare(["ABC", "BIG"])
        self.assertEqual(self.value("Ask price", 1), 40.0)
        ask_row = next(row for row in self.tab() if row and row[0] and row[0][0] == "Ask price")
        self.assertIsNone(ask_row[2])
        self.assertEqual(self.value("Share price", 2, exact=False), 88.0)
        self.assertIn("Nobody was quoting BIG", self.notes())
        self.assertIn("The share price of BIG is Schwab's last price", self.notes())

    def test_a_stock_schwab_doesnt_know_gets_the_databases_price(self):
        del self.quotes["BIG"]
        self.make_database([("ABC", "Software", 10e9, 50.0), ("BIG", "Software", 20e9, 70.0)])
        self.compare(["ABC", "BIG"])
        self.assertEqual([self.value("Share price", column, exact=False) for column in (1, 2)], [40.0, 70.0])

    def test_a_stock_with_no_price_at_all_is_no_valuation_but_the_quotes_are_there(self):
        del self.quotes["BIG"]
        self.compare(["ABC", "BIG"])
        self.assertEqual(self.value("Ask price", 1), 40.0)
        self.assertNotIn("Valuation (at the ask prices)", self.labels())
        self.assertIn("No valuation rows", self.notes())
        self.assertNotIn("Share prices: the ask prices", self.notes())

    def test_prices_you_give_are_the_ones_used_beside_the_quotes(self):
        self.compare(["ABC", "BIG"], ":prices '(41 91)")
        self.assertEqual(self.value("Ask price", 1), 40.0)
        self.assertEqual(self.value("Share price", 1), 41.0)
        self.assertIn("Valuation (at the share prices given)", self.labels())

    def test_what_the_target_is_worth_is_compared_with_its_ask(self):
        self.make_database(SOFTWARE)
        for ticker, scale, ask in (("NEAR", 0.9, 54.0), ("UP", 1.2, 48.0)):
            self.add(ticker, scaled(made_up_facts(), scale, ticker + " Inc"))
            self.quotes[ticker] = quote(ask - 1, 100, ask, 100, ask - 0.5)
        self.compare(["ABC"], ":peers 2")
        self.assertAlmostEqual(self.value("That median against the share price", 1, exact=False),
                               self.value("Median of these prices", 1) / 40.0 - 1)


class TestAgainstSchwabsFigures(QuotesTestCase):

    def test_schwabs_earnings_are_beside_the_companys_and_a_disagreement_is_printed(self):
        self.compare(["ABC", "BIG"])
        ours = self.value("Earnings per share, diluted, of the four quarters", 1)
        self.fundamentals = {"ABC": {"epsTTM": ours * 1.1}, "BIG": {"epsTTM": -3.0}}
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.compare(["ABC", "BIG"])
        self.assertAlmostEqual(self.value("Schwab's earnings per share, to check that against", 1), ours * 1.1)
        self.assertIn("the earnings of BIG (", out.getvalue())
        self.assertIn("Schwab has -3.00) disagree with Schwab's: look into them", out.getvalue())
        self.assertNotIn("ABC", out.getvalue())
        self.assertIn("Checks of the numbers", self.notes())

    def test_debt_under_another_name_is_estimated_and_is_in_the_enterprise_value(self):
        del self.companies["ABC"][0]["facts"]["us-gaap"]["LongTermDebtNoncurrent"]
        self.fundamentals = {"ABC": {"totalDebtToCapital": 50.0, "ltDebtToEquity": 80.0}, "BIG": {"totalDebtToCapital": 50.0, "ltDebtToEquity": 80.0}}
        self.compare(["ABC", "BIG"])
        equity, current = self.value("Stockholders' equity (with minority interests)", 1), self.value("Current debt", 1)
        self.assertAlmostEqual(self.value("Memo: debt that isn't in the debt lines", 1, exact=False), equity - current)     # (debt is half)
        self.assertEqual(self.value("Memo: debt that isn't in the debt lines", 2, exact=False), 0)         # (BIG's debt lines have it)
        self.assertAlmostEqual(self.value("Debt / equity", 1), 1.0)
        cash = self.value("Cash and equivalents", 1) + self.value("Short-term investments", 1)
        self.assertAlmostEqual(self.value("Enterprise value, millions", 1, exact=False),
                               self.value("Market value of the shares", 1, exact=False) + equity - cash)
        self.assertIn("ABC: the long-term debt isn't under any of the names this looks for", self.notes())

    def test_debt_under_another_name_is_fmps_total_less_the_debt_lines_where_fmp_has_it(self):
        del self.companies["ABC"][0]["facts"]["us-gaap"]["LongTermDebtNoncurrent"]
        self.fundamentals = {"ABC": {"totalDebtToCapital": 50.0, "ltDebtToEquity": 80.0}}
        with mock.patch.object(lisp_fmp, "total_debt_at", lambda creds, ticker, day, slack, who: 5000e6 if ticker == "ABC" else None):
            self.compare(["ABC", "BIG"])
        self.assertAlmostEqual(self.value("Memo: debt that isn't in the debt lines", 1, exact=False), 5000 - self.value("Current debt", 1))
        self.assertIn("the total debt on the same balance sheet as Financial Modeling Prep has it", self.notes())

    def test_a_company_schwab_says_has_no_debt_has_none(self):
        del self.companies["ABC"][0]["facts"]["us-gaap"]["LongTermDebtNoncurrent"]
        self.fundamentals = {"ABC": {"totalDebtToCapital": 0.0, "ltDebtToEquity": 0.0}}
        self.compare(["ABC", "BIG"])
        self.assertEqual(self.value("Memo: debt that isn't in the debt lines", 1, exact=False), 0)


class TestWithoutQuotes(QuotesTestCase):

    def test_when_the_market_is_closed_there_is_no_section_but_the_listed_options_are_there(self):
        self.market_open = False
        self.make_database([("ABC", "Software", 10e9, 50.0), ("BIG", "Software", 20e9, 70.0)])
        self.compare(["ABC", "BIG"])
        self.assertEqual([self.value("Listed options", column) for column in (1, 2)], ["yes", "no"])
        self.assertNotIn("Ask price", self.labels())
        self.assertEqual(self.value("Share price", 1), 50.0)
        self.assertEqual(self.written[-1][1][0]["frozen_rows"], 5)

    def test_when_schwab_doesnt_answer_a_line_says_so_and_the_comparison_is_made(self):
        self.make_database([("ABC", "Software", 10e9, 50.0), ("BIG", "Software", 20e9, 70.0)])
        refused = lisp_core.LispError("compare-companies: sign in to Schwab again")
        with mock.patch.object(lisp_schwab, "api_get", side_effect=refused), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.compare(["ABC", "BIG"])
        self.assertIn("compare-companies: the sheet won't have the bids and asks, whether options are "
                      "listed, or the shares traded: sign in to Schwab again", out.getvalue())
        self.assertEqual(self.value("Share price", 1), 50.0)
        self.assertIn("Schwab didn't answer, so the sheet doesn't have the bids and asks", self.notes())


class TestSharesTraded(QuotesTestCase):
    """It is Monday, December 14, 2026: the last full business day is Friday the 11th, and ten of them go back to November 30."""

    LAST_DAY = "Shares traded on 2026-12-11, the last full business day"
    AVERAGE = "Average shares traded a day, last 10 business days"

    def test_the_last_full_day_and_the_average_in_which_a_day_without_a_trade_counts(self):
        self.volumes = {"ABC": {1: 700, 10: 200, 11: 100, 14: 5000},             # (today's 5,000 so far aren't counted)
                        "BIG": {9: 3000}}                                         # (no trade on the 11th)
        for market_open in (True, False):
            self.market_open = market_open
            for options in ("", ':basis "revenue"'):
                self.compare(["ABC", "BIG"], options)
                self.assertEqual(self.labels()[-3:], ["Listed options", self.LAST_DAY, self.AVERAGE])
                self.assertEqual([self.value(self.LAST_DAY, column) for column in (1, 2)], [100, 0])
                self.assertEqual([self.value(self.AVERAGE, column) for column in (1, 2)], [100, 300])
                self.assertIn("A day without a trade counts as 0 in the average", self.notes())

    def test_a_stock_schwab_has_no_history_of_has_empty_cells(self):
        self.volumes = {"ABC": {11: 100}}
        self.compare(["ABC", "BIG"])
        row = next(row for row in self.tab() if row and row[0] and row[0][0] == self.LAST_DAY)
        self.assertEqual((row[1][0], row[2]), (100, None))

    def test_without_any_history_there_are_no_rows(self):
        self.compare(["ABC", "BIG"])
        self.assertNotIn(self.AVERAGE, self.labels())


class TestWhichQuotesAreReal(unittest.TestCase):

    def setUp(self):
        patcher = mock.patch.object(lisp_schwab, "new_york_now", lambda: self.now)
        self.now = NOW
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_one_posted_today_though_before_the_open_with_shares_on_both_sides(self):
        stands = lisp_schwab.quote_stands
        self.assertTrue(stands(quote(27.32, 500, 27.40, 200, 27.4)))
        self.assertTrue(stands(quote(27.32, 500, 27.40, 200, 27.4, milliseconds(9, 21))))
        self.assertFalse(stands(quote(27.32, 500, 27.40, 200, 27.4, milliseconds(15, day=11))))      # (Friday's)
        self.assertFalse(stands(quote(27.32, 0, 27.40, 200, 27.4)))
        self.assertFalse(stands(quote(0.0001, 100, 2000.0, 100, 27.4)))
        self.assertFalse(stands({}))

    def test_the_market_is_open_from_nine_thirty_to_four_on_a_weekday(self):
        for day, hour, minute, is_open in ((14, 9, 29, False), (14, 9, 30, True), (14, 15, 59, True), (14, 16, 0, False),
                                           (12, 11, 0, False)):
            self.now = NOW.replace(day=day, hour=hour, minute=minute)
            self.assertEqual(lisp_schwab.market_is_open(), is_open, (day, hour, minute))


if __name__ == "__main__":
    unittest.main()
