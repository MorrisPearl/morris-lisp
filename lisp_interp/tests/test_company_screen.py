"""company-screen and rank-in-groups (lisp_company_screen.py), with a fake SEC, Schwab, and database -- no network.

It is December 14, 2026. The fake industry "Widgets" has six ordinary companies, W1 to W6, of $100 million of revenue a quarter in 2025
and $120 million in 2026; each earns more than the one before. "Bank" has one bank. Some of the companies are odd in one way each:
see COMPANIES.
"""

import datetime
import gzip
import math
import os
import sqlite3
import tempfile
import types

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_company_screen as screen
import lisp_company_screen_fmp
import lisp_company_screen_prices
import lisp_company_screen_history
import lisp_financial_peers
import lisp_schwab
import lisp_sec
from lisp_core import LispError

M = 1e6
PRICE, SHARES = 50.0, 20 * M                    # so each company's market value is $1 billion
QUARTER_ENDS = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}
QUARTER_STARTS = {1: "01-01", 2: "04-01", 3: "07-01", 4: "10-01"}
# ticker -> (SEC number, net income a quarter in 2025 and in 2026)
COMPANIES = {"W1": (1, 5 * M, 6 * M), "W2": (2, 7 * M, 8 * M), "W3": (3, 9 * M, 10 * M), "W4": (4, 11 * M, 12 * M),
             "W5": (5, 13 * M, 14 * M), "W6": (6, -3 * M, -4 * M), "BNK": (7, 10 * M, 10 * M)}
WRONG_UNITS, WRONG_SIGN, NO_DEBT_LINE, ONLY_LEASES, YEAR_END_DEBT = "W1", "W2", "W3", "W4", "W5"


def flow_frames(concept, a_quarter_by_year, cik, frames, quarters_too=True):
    """Put a flow of so much a quarter in the frames: 2025's year, and the quarters of both years to September 2026 (not the
    fourth of 2025, which no company reports alone)."""
    frames.setdefault((concept, "CY2025"), {})[cik] = {"cik": cik, "start": "2025-01-01", "end": "2025-12-31",
                                                       "val": 4 * a_quarter_by_year[2025]}
    for year in (2025, 2026) if quarters_too else ():
        for quarter in (1, 2, 3):
            frames.setdefault((concept, "CY%dQ%d" % (year, quarter)), {})[cik] = {
                "cik": cik, "start": "%d-%s" % (year, QUARTER_STARTS[quarter]), "end": "%d-%s" % (year, QUARTER_ENDS[quarter]),
                "val": a_quarter_by_year[year]}


def balance_frame(concept, value, cik, frames, period="CY2026Q3I", end="2026-09-30"):
    frames.setdefault((concept, period), {})[cik] = {"cik": cik, "end": end, "val": value}


def made_up_frames():
    frames = {}
    for ticker, (cik, before, since) in COMPANIES.items():
        flow_frames("NetIncomeLoss", {2025: before, 2026: since}, cik, frames)
        flow_frames("RevenueFromContractWithCustomerExcludingAssessedTax", {2025: 100 * M, 2026: 120 * M}, cik, frames)
        flow_frames("OperatingIncomeLoss", {2025: 1.5 * before, 2026: 1.5 * since}, cik, frames)
        flow_frames("NetCashProvidedByUsedInOperatingActivities", {2025: 2 * before}, cik, frames, quarters_too=False)
        flow_frames("PaymentsToAcquirePropertyPlantAndEquipment", {2025: 3 * M}, cik, frames, quarters_too=False)
        flow_frames("DepreciationDepletionAndAmortization", {2025: 2 * M}, cik, frames, quarters_too=False)
        flow_frames("InterestPaidNet", {2025: 1 * M}, cik, frames, quarters_too=False)
        balance_frame("Assets", 800 * M, cik, frames)
        balance_frame("StockholdersEquity", 400 * M, cik, frames)
        balance_frame("CashAndCashEquivalentsAtCarryingValue", 50 * M, cik, frames)
        if ticker not in (NO_DEBT_LINE, ONLY_LEASES, YEAR_END_DEBT):
            balance_frame("LongTermDebtNoncurrent", 100 * M, cik, frames)
    number = lambda ticker: COMPANIES[ticker][0]
    frames[("NetIncomeLoss", "CY2025")][number(WRONG_UNITS)]["val"] /= 1e6
    frames[("NetIncomeLoss", "CY2025")][number(WRONG_SIGN)]["val"] *= -1
    flow_frames("ProfitLoss", {2025: 7 * M, 2026: 8 * M}, number(WRONG_SIGN), frames)               # (another name, without the mistake)
    balance_frame("OperatingLeaseLiability", 100 * M, number(ONLY_LEASES), frames)
    frames[("InterestPaidNet", "CY2025")].pop(number(ONLY_LEASES))
    balance_frame("LongTermDebtNoncurrent", 150 * M, number(YEAR_END_DEBT), frames, "CY2025Q4I", "2025-12-31")
    return frames


class ScreenTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        self.frames = made_up_frames()
        self.fmp = {}                           # (what the database has from FMP: nothing, unless a test gives some)
        self.prices = {}                        # (nor weekly prices)
        self.range = (PRICE / 2, 2 * PRICE)     # (Schwab's lowest and highest prices of the last 52 weeks)
        self.dividend_days = {}
        self.earnings = {ticker: (before + 3 * since) / SHARES for ticker, (_, before, since) in COMPANIES.items()}
        industries = [(ticker, "Widgets") for ticker in COMPANIES if ticker != "BNK"] + [("BNK", "Bank"), ("GONE", "Widgets")]
        for target, name, fake in ((lisp_sec, "sec_download", self.sec_answer), (lisp_schwab, "api_get", self.schwab_answer),
                                   (lisp_financial_peers, "find_database", lambda given, who, creds: "the database"),
                                   (lisp_financial_peers, "read_tables", lambda database, who: (industries, [])),
                                   (lisp_company_screen_fmp, "fmp_facts", lambda database, today, who: self.fmp),
                                   (lisp_company_screen_prices, "price_facts", lambda database, today, who: self.prices),
                                   (screen, "today", lambda: datetime.date(2026, 12, 14))):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def sec_answer(self, url, credentials_path, who):
        if url == lisp_sec.TICKERS_EXCHANGE_URL:
            return {"fields": ["cik", "name", "ticker", "exchange"], "data": [[cik, t, t, "NYSE"] for t, (cik, _, _) in COMPANIES.items()]}
        concept, _, period = url.split("/frames/")[1][:-len(".json")].split("/")[1:]
        if (concept, period) not in self.frames:
            raise LispError("%s: returned HTTP 404" % who)
        return {"data": list(self.frames[(concept, period)].values())}

    def schwab_answer(self, credentials_path, path, who, parameters):
        if path.endswith("/instruments"):
            return {"instruments": [{"symbol": t, "fundamental": {
                "symbol": t, "marketCap": PRICE * SHARES, "epsTTM": self.earnings[t], "low52": self.range[0], "high52": self.range[1], "avg10DaysVolume": 1000,
                "beta": 1.1, "dividendYield": 2.0, "revChangeTTM": 20.0, "epsChangePercentTTM": 10.0,
                "totalDebtToCapital": 20.0, "ltDebtToEquity": 25.0, **self.dividend_days}}                                # (debt of a fourth of the equity)
                for t in parameters["symbol"].split(",") if t in COMPANIES]}
        return {t: {"quote": {"lastPrice": PRICE, "closePrice": PRICE}, "reference": {"description": t + " INC", "optionable": t != "W1"}}
                for t in parameters["symbols"].split(",")}

    def rows(self, options=""):
        table = self.run_lisp('(company-screen "creds.json" %s)' % options)
        columns = [(str(pair.car), pair.cdr.items) for pair in lisp_core.pairs_to_list(table)]
        return {str(dict(columns)["ticker"][i]): {name: values[i] for name, values in columns} for i in range(len(columns[0][1]))}


class TestTheCompaniesNotInTheList(ScreenTestCase):
    """Those that the SEC lists and the database's table ticker_industry hasn't: W1 is taken out of the table here."""

    def setUp(self):
        super().setUp()
        self.kind = "COE"
        industries = [(ticker, "Widgets") for ticker in COMPANIES if ticker != "W1"]
        real_answer = self.schwab_answer

        def with_the_kind(credentials_path, path, who, parameters):
            answer = real_answer(credentials_path, path, who, parameters)
            if "W1" in answer:
                answer["W1"]["assetSubType"] = self.kind
            return answer

        for target, name, fake in ((lisp_financial_peers, "read_tables", lambda database, who: (industries, [])), (lisp_schwab, "api_get", with_the_kind)):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_it_is_in_the_screen_without_ranks(self):
        row = self.rows()["W1"]
        self.assertEqual(row["industry"], "not classified")
        self.assertTrue(missing(row["value rank"]) and missing(row["quality rank"]))
        self.assertFalse(missing(row["market cap ($M)"]) or missing(row["dollar volume a day"]))

    def test_a_fund_is_not(self):
        self.kind = "ETF"
        self.assertNotIn("W1", self.rows())

    def test_by_industry(self):
        self.assertEqual(list(self.rows(""":industries "not classified\"""")), ["W1"])
        self.assertNotIn("W1", self.rows(""":industries "Widgets\""""))

    def test_one_ticker_for_a_company(self):
        listed = {"AA": 1, "AA.WS": 1, "BB": 2, "CC": 3, "CC.B": 3}
        self.assertEqual(screen.tickers_not_in_the_list(listed, {"CC.B": "Steel"}), ["AA", "BB"])


class TestTheOtcTier(ScreenTestCase):

    def test_the_tier_is_schwabs_and_empty_for_a_listed_stock(self):
        real_answer = self.schwab_answer

        def with_a_tier(credentials_path, path, who, parameters):
            answer = real_answer(credentials_path, path, who, parameters)
            if "W1" in answer:
                answer["W1"]["reference"].update(exchangeName="OTC Markets", otcMarketTier="Expert Market")
            return answer

        with mock.patch.object(lisp_schwab, "api_get", with_a_tier):
            rows = self.rows()
            stocks = '(company-screen "creds.json")'
            left = self.run_lisp('(table-row-count (table-filter %s (vector-not (vector= (table-column %s "OTC tier") "Expert Market"))))'
                                 % (stocks, stocks))
        self.assertEqual(rows["W1"]["OTC tier"], "Expert Market")
        self.assertEqual(rows["W2"]["OTC tier"], "")
        self.assertEqual(left, len(rows) - 1)


class TestTheLastTrade(ScreenTestCase):

    def test_whether_the_price_is_of_today_or_the_trading_day_before(self):
        real_answer = self.schwab_answer
        eleven_o_clock = {"W1": datetime.datetime(2026, 12, 11, 16, 0, tzinfo=datetime.timezone.utc),          # (the Friday before)
                          "W2": datetime.datetime(2026, 12, 10, 16, 0, tzinfo=datetime.timezone.utc)}

        def with_trades(credentials_path, path, who, parameters):
            answer = real_answer(credentials_path, path, who, parameters)
            for ticker, when in eleven_o_clock.items():
                if ticker in answer:
                    answer[ticker]["quote"]["tradeTime"] = 1000 * when.timestamp()
            return answer

        with mock.patch.object(lisp_schwab, "api_get", with_trades), \
                mock.patch.object(lisp_schwab, "new_york_now", lambda: datetime.datetime(2026, 12, 14, 11, 0)):
            rows = self.rows()
        self.assertEqual((str(rows["W1"]["last trade"]), rows["W1"]["recent price"]), ("2026-12-11", 1))
        self.assertEqual((str(rows["W2"]["last trade"]), rows["W2"]["recent price"]), ("2026-12-10", 0))
        self.assertTrue(missing(rows["W3"]["recent price"]))                    # (Schwab doesn't say when it traded)


class TestTheNumbers(ScreenTestCase):

    def test_income_is_of_the_last_four_quarters_and_cash_flow_of_the_year(self):
        row = self.rows()["W5"]
        income = 13 * M + 3 * 14 * M                                        # (the last quarter of 2025, and three of 2026)
        self.assertAlmostEqual(row["net income ($M)"], income / M)
        self.assertAlmostEqual(row["revenue ($M)"], 100 + 3 * 120)
        self.assertAlmostEqual(row["price/earnings"], round(1000 * M / income, 2))
        self.assertAlmostEqual(row["free cash flow yield %"], round(100 * 4 * (2 * 13 - 3) / 1000, 2))
        self.assertEqual(str(row["income to"]), "2026-09-30")
        self.assertAlmostEqual(row["below 52-week high %"], 50.0)
        self.assertEqual((row["options"], row["SEC"], row["income check"]), (1, 1, 1))

    def test_enterprise_value_and_what_is_over_it(self):
        row = self.rows()["W6"]
        self.assertAlmostEqual(row["EV ($M)"], 1000 + 100 - 50)
        self.assertAlmostEqual(row["debt/equity"], 0.25)
        self.assertEqual(row["debt from"], "SEC")
        self.assertTrue(math.isnan(row["price/earnings"]))                   # (it lost money: no multiple, but a yield below 0)
        self.assertLess(row["earnings yield %"], 0)
        self.assertTrue(math.isnan(row["EV/EBITDA"]))

    def test_a_bank_has_no_enterprise_value_or_revenue(self):
        row = self.rows()["BNK"]
        for column in ("EV ($M)", "EV/EBITDA", "revenue ($M)", "free cash flow yield %", "debt/equity"):
            self.assertTrue(math.isnan(row[column]), column)
        self.assertAlmostEqual(row["return on equity %"], 10.0)

    def test_a_banks_tangible_book_value(self):
        """The bank has $400 million of equity, and is priced at $1 billion. It gives its goodwill only at the end of the year."""
        bank = COMPANIES["BNK"][0]
        self.assertAlmostEqual(self.rows()["BNK"]["price/tangible book"], 2.5)                  # (no goodwill at the SEC: as its book value)
        balance_frame("Goodwill", 90 * M, bank, self.frames, "CY2025Q4I", "2025-12-31")
        balance_frame("IntangibleAssetsNetExcludingGoodwill", 10 * M, bank, self.frames)
        balance_frame("PreferredStockValue", 50 * M, bank, self.frames)
        row = self.rows()["BNK"]
        self.assertAlmostEqual(row["price/tangible book"], 1000 / (400 - 90 - 10 - 50))
        self.assertAlmostEqual(row["price/book"], 2.5)
        balance_frame("IntangibleAssetsNetIncludingGoodwill", 150 * M, bank, self.frames)       # (all of them as one amount, a larger one)
        self.assertAlmostEqual(self.rows()["BNK"]["price/tangible book"], 1000 / (400 - 150 - 50))
        self.assertTrue(math.isnan(self.rows()["W1"]["price/tangible book"]))                   # (only for banks)

    def test_a_banks_value_is_by_its_tangible_book_value(self):
        company = types.SimpleNamespace(trusted_income=40 * M, market_value=1000 * M, financial=True, equity=400 * M, tangible_book=250 * M)
        self.assertEqual(screen.Company.value_measures(company), [0.04, 0.25])
        company.tangible_book = None                                                            # (an insurer)
        self.assertEqual(screen.Company.value_measures(company), [0.04, 0.4])

    def test_a_stock_schwab_doesnt_know_is_left_out(self):
        self.assertNotIn("GONE", self.rows())

    def test_industries_and_sizes(self):
        self.assertEqual(list(self.rows(":industries '(\"Bank\")")), ["BNK"])
        self.assertEqual(self.rows(":least-market-cap 2e9"), {})
        self.assertLispError('(company-screen "creds.json" :industries "Wigets")', "the database has no industry Wigets: it has Bank, Widgets")


class TestMistakesInTheFilings(ScreenTestCase):

    def test_a_year_in_the_wrong_units_is_not_used(self):
        row = self.rows()["W1"]
        self.assertTrue(math.isnan(row["net income ($M)"]))
        self.assertTrue(math.isnan(row["price/earnings"]))
        self.assertEqual(row["SEC"], 1)

    def test_a_year_with_the_wrong_sign_is_taken_from_another_of_the_lines_names(self):
        self.assertAlmostEqual(self.rows()["W2"]["net income ($M)"], 7 + 3 * 8)

    def test_a_net_income_schwab_disagrees_with_is_marked_and_not_ranked(self):
        before = self.rows()["W5"]
        self.earnings["W5"] *= -1
        row = self.rows()["W5"]
        self.assertEqual(row["income check"], 0)
        self.assertEqual(row["price/earnings"], before["price/earnings"])
        self.assertLess(row["value rank"], before["value rank"] + 0.5)


class TestDebt(ScreenTestCase):

    def test_debt_under_no_name_looked_for_is_estimated_from_schwabs_ratio(self):
        row = self.rows()[NO_DEBT_LINE]
        self.assertEqual(row["debt from"], "Schwab")
        self.assertAlmostEqual(row["debt/equity"], 0.25)                     # (debt is 20% of debt and equity)

    def test_the_leases_schwab_counts_are_not_debt(self):
        row = self.rows()[ONLY_LEASES]                                       # (its leases are the 100 that Schwab calls debt)
        self.assertEqual((row["debt from"], row["debt/equity"]), ("Schwab", 0.0))

    def test_a_company_that_pays_interest_has_some_debt_so_none_found_is_empty(self):
        flow_frames("InterestPaidNet", {2025: 5 * M}, COMPANIES[ONLY_LEASES][0], self.frames, quarters_too=False)
        self.assertTrue(math.isnan(self.rows()[ONLY_LEASES]["debt/equity"]))

    def test_debt_given_only_at_the_end_of_the_year_is_that(self):
        row = self.rows()[YEAR_END_DEBT]
        self.assertEqual((row["debt from"], row["debt/equity"]), ("SEC", round(150 / 400, 2)))


class TestLastFourQuarters(unittest.TestCase):

    def amount(self, start, end, value):
        return screen.Amount({"start": start, "end": end, "val": value})

    def test_a_year_alone_if_a_quarter_between_is_missing(self):
        year = self.amount("2025-01-01", "2025-12-31", 40.0)
        second = self.amount("2026-04-01", "2026-06-30", 12.0)
        second_before = self.amount("2025-04-01", "2025-06-30", 10.0)
        self.assertEqual(screen.last_four_quarters([year], [second, second_before]), (40.0, datetime.date(2025, 12, 31)))

    def test_a_fiscal_year_of_weeks(self):
        year = self.amount("2025-09-28", "2026-09-26", 400.0)
        first = self.amount("2026-09-27", "2026-12-26", 120.0)
        first_before = self.amount("2025-09-28", "2025-12-27", 110.0)
        self.assertEqual(screen.last_four_quarters([year], [first, first_before]), (410.0, datetime.date(2026, 12, 26)))

    def test_the_quarters_contradict_a_year_that_is_tiny_or_of_the_other_sign(self):
        quarters = [self.amount("2025-%s" % QUARTER_STARTS[q], "2025-%s" % QUARTER_ENDS[q], 10.0) for q in (1, 2, 3)]
        for value, wrong in ((40.0, False), (5.0, False), (-10.0, False), (0.04, True), (-39.0, True)):
            self.assertEqual(screen.contradicted(self.amount("2025-01-01", "2025-12-31", value), quarters), wrong, value)


def facts(**given):
    """A StockFacts with the given values."""
    made = lisp_company_screen_fmp.StockFacts()
    for name, value in given.items():
        setattr(made, name, value)
    return made


class TestWhatFmpSays(ScreenTestCase):

    def test_analysts_and_the_usual_number_for_a_stocks_size(self):
        self.fmp = {"W1": facts(analysts=0), "W2": facts(analysts=2, estimate=2.5, buying_share=0.5), "W3": facts(analysts=4, estimate=-1.0),
                    "W4": facts(analysts=6, estimate=5.0, buying_share=0.0), "W5": facts(analysts=8, estimate=2.0, buying_share=0.25),
                    "W6": facts(analysts=10, estimate=4.0)}                           # (BNK: the database hasn't it)
        rows = self.rows()
        self.assertEqual(rows["W2"]["analysts"], 2)
        self.assertAlmostEqual(rows["W1"]["usual analysts"], 6.0)                         # (the median of 2, 4, 6, 8, 10)
        self.assertAlmostEqual(rows["W6"]["usual analysts"], 4.0)                         # (of 0, 2, 4, 6, 8)
        self.assertEqual((rows["W2"]["analysts buying %"], rows["W5"]["analysts buying %"]), (50.0, 25.0))
        self.assertEqual((rows["W2"]["price/estimate"], rows["W4"]["price/estimate"]), (PRICE / 2.5, PRICE / 5.0))
        self.assertTrue(math.isnan(rows["W3"]["price/estimate"]))                         # (a loss expected: no multiple)
        self.assertTrue(math.isnan(rows["W1"]["analysts buying %"]) and math.isnan(rows["W1"]["price/estimate"]))
        self.assertTrue(math.isnan(rows["BNK"]["analysts"]) and math.isnan(rows["BNK"]["usual analysts"]))

    def test_sector_industry_target_and_earnings(self):
        self.fmp = {"W2": facts(sector="Industrials", industry="Widgets & Gadgets", target=60.0, target_count=4, target_from="last quarter",
                                next_earnings=datetime.date(2027, 2, 1), beats=3)}
        row = self.rows()["W2"]
        self.assertEqual((str(row["FMP sector"]), str(row["FMP industry"]), str(row["industry"])), ("Industrials", "Widgets & Gadgets", "Widgets"))
        self.assertEqual(str(row["statement template"]), "general")
        self.assertAlmostEqual(row["to price target %"], 20.0)                            # (60 over a price of 50)
        self.assertEqual((row["price targets"], str(row["targets from"])), (4, "last quarter"))
        self.assertEqual((str(row["next earnings"]), row["beat estimates (last 4)"]), ("2027-02-01", 3))

    def test_an_estimate_in_another_currency_is_not_compared_with_the_price(self):
        self.fmp = {"W2": facts(analysts=2, estimate=25.0, currency="CNY"), "W3": facts(analysts=2, estimate=5.0, currency="USD")}
        rows = self.rows()
        self.assertTrue(math.isnan(rows["W2"]["price/estimate"]))
        self.assertEqual(rows["W3"]["price/estimate"], PRICE / 5.0)

    def test_without_fmp_in_the_database_the_columns_are_empty(self):
        rows = self.rows()
        self.assertTrue(all(math.isnan(row["analysts"]) and math.isnan(row["to price target %"]) for row in rows.values()))

    def test_debt_the_sec_figures_dont_show_is_fmps_before_schwabs_estimate(self):
        self.fmp = {NO_DEBT_LINE: facts(debt=300 * M, debt_on=datetime.date(2026, 9, 30))}
        rows = self.rows()
        self.assertEqual(rows[NO_DEBT_LINE]["debt from"], "FMP")
        self.assertAlmostEqual(rows[NO_DEBT_LINE]["debt/equity"], 300 / 400)              # (its equity is $400 million)
        self.assertEqual(rows["W6"]["debt from"], "SEC", "the SEC's lines first")

    def test_the_usual_number_is_of_the_companies_nearest_in_size(self):
        sizes = list(range(1, 2 * screen.NEARBY_IN_SIZE + 20))
        companies = [types.SimpleNamespace(market_value=float(size), fmp=facts(analysts=size)) for size in sizes]
        usual = screen.usual_analysts(companies)
        middle = screen.NEARBY_IN_SIZE + 5
        self.assertEqual(usual[middle], float(sizes[middle]))         # (as many larger as smaller, each one more or less)
        self.assertEqual(usual[0], float(np.median(sizes[1:1 + screen.NEARBY_IN_SIZE])))   # (the smallest: only larger ones)


def missing(value):
    """Whether a cell of a table is empty: NaN, or '() in a column without numbers."""
    return value is None or value is lisp_core.NIL or (isinstance(value, float) and math.isnan(value))


MONDAY = datetime.date(2026, 12, 7)             # (the last whole week before December 14, 2026)
WEEK = datetime.timedelta(days=7)


def weekly(close_of):
    """{Monday: close} for the 53 weeks to MONDAY, close_of being given how many weeks ago each is."""
    return {MONDAY - back * WEEK: close_of(back) for back in range(53)}


class TestStatementTemplates(unittest.TestCase):
    """The kind of model a stock gets: by its industry, and for a company in FMP's credit services, by the SEC's industry code."""

    def test_by_the_industry_of_the_database(self):
        template = screen.statement_template
        self.assertEqual(template("BK1", "Bank", None), "bank")
        self.assertEqual(template("BK2", "Bank (Regional)", None), "bank")
        self.assertEqual(template("TH", "Thrift", None), "bank")
        self.assertEqual(template("PC", "Insurance (Prop/Cas.)", None), "insurer")
        self.assertEqual(template("LF", "Insurance (Life)", None), "general")
        self.assertEqual(template("W", "Widgets", None), "general")

    def test_a_reinsurer_is_an_insurer_unless_it_insures_lives(self):
        self.assertEqual(screen.statement_template("RNR", "Reinsurance", None), "insurer")
        self.assertEqual(screen.statement_template("RGA", "Reinsurance", None), "general")

    def test_a_reit_of_buildings_is_a_reit_and_one_of_mortgages_is_not(self):
        self.assertEqual(screen.statement_template("O", "R.E.I.T.", "REIT - Retail"), "reit")
        self.assertEqual(screen.statement_template("O", "R.E.I.T.", None), "reit")
        self.assertEqual(screen.statement_template("AGNC", "R.E.I.T.", "REIT - Mortgage"), "general")

    def test_a_lender_is_found_by_the_sec_industry_code_of_the_companies_of_credit_services(self):
        class Fake:
            def __init__(self, ticker, fmp_industry, template="general"):
                self.ticker, self.template = ticker, template
                self.fmp = None if fmp_industry is None else types.SimpleNamespace(industry=fmp_industry)

        companies = [Fake("LEND", screen.CREDIT_SERVICES), Fake("NET", screen.CREDIT_SERVICES), Fake("W", "Widgets"),
                     Fake("NOFMP", None), Fake("BANK", screen.CREDIT_SERVICES, "bank")]
        codes = {"LEND": 6141, "NET": 7389, "W": 6141, "NOFMP": 6141, "BANK": 6141}
        asked = []

        def industry(credentials_path, ticker, who):
            asked.append(ticker)
            return codes[ticker], ""
        with mock.patch.object(screen.lisp_financial_model, "company_industry", industry):
            screen.lender_templates("creds", companies, "test")
        self.assertEqual([c.template for c in companies], ["consumer-lender", "general", "general", "general", "bank"])
        self.assertEqual(asked, ["LEND", "NET"])           # (only the companies of credit services that are not in a template yet)


class TestHowThePriceMoved(ScreenTestCase):

    TODAY = datetime.date(2026, 12, 14)

    def moved(self, close_of):
        return lisp_company_screen_prices.PriceFacts(weekly(close_of), self.TODAY)

    def test_momentum_leaves_out_the_latest_month(self):
        moved = self.moved(lambda back: 60.0 if back < 4 else (50.0 if back < 52 else 40.0))
        self.assertAlmostEqual(moved.momentum, 50 / 40 - 1)

    def test_volatility_is_of_the_weekly_moves(self):
        moved = self.moved(lambda back: 50.0 * (1.02 if back % 2 else 1.0))     # (up 2%, down 2%, ...)
        moves = [math.log(1.02) * (1 if i % 2 else -1) for i in range(26)]
        self.assertAlmostEqual(moved.volatility, float(np.std(moves, ddof=1)) * math.sqrt(52))
        self.assertIsNone(lisp_company_screen_prices.volatility([50.0] * 10))   # (too few weeks)

    def test_the_columns_and_the_rank_among_all_stocks(self):
        self.prices = {"W1": self.moved(lambda back: 50.0 + back / 10), "W2": self.moved(lambda back: 50.0 - back / 10),
                       "ELSEWHERE": self.moved(lambda back: 50.0 - back / 5)}
        rows = self.rows()
        self.assertEqual((rows["W1"]["momentum rank"], rows["W2"]["momentum rank"]), (0.0, 50.0), "one not in the table counts")
        self.assertAlmostEqual(rows["W2"]["momentum %"], round(100 * (49.6 / 44.8 - 1), 2))
        self.assertTrue(math.isnan(rows["W3"]["momentum %"]) and math.isnan(rows["W3"]["momentum rank"]))

    def test_prices_from_before_a_split_are_not_used(self):
        self.prices = {"W1": self.moved(lambda back: 50.0 if back < 10 else 150.0)}         # (split 3 for 1 ten weeks ago)
        row = self.rows()["W1"]
        self.assertTrue(math.isnan(row["momentum %"]) and math.isnan(row["volatility %"]) and math.isnan(row["momentum rank"]))
        self.range = (PRICE / 2, 160.0)                                                     # (but they really were that high)
        self.assertFalse(math.isnan(self.rows()["W1"]["momentum %"]))

    def test_the_next_ex_dividend_day_is_not_one_that_has_passed(self):
        self.dividend_days = {"dividendDate": "2026-12-01 00:00:00.0", "nextDividendDate": "2027-03-01 00:00:00.0"}
        self.assertEqual(str(self.rows()["W1"]["next ex-dividend"]), "2027-03-01")
        self.dividend_days["dividendDate"] = "2026-12-14 00:00:00.0"
        self.assertEqual(str(self.rows()["W1"]["next ex-dividend"]), "2026-12-14")


class TestReadingPricesFromTheDatabase(unittest.TestCase):

    def test_a_stock_that_stopped_trading_has_none_and_a_database_without_the_table_has_nothing(self):
        today = datetime.date(2026, 12, 14)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "prices.db")
            connection = sqlite3.connect(path)
            self.assertEqual(lisp_company_screen_prices.price_facts(path, today, "company-screen"), {})
            connection.execute("CREATE TABLE weekly_prices (ticker TEXT, period TEXT, close REAL)")
            closes = weekly(lambda back: 50.0 - back / 10)
            connection.executemany("INSERT INTO weekly_prices VALUES (?, ?, ?)",
                                   [("AAA", week.isoformat(), close) for week, close in closes.items()]
                                   + [("GONE", week.isoformat(), close) for week, close in closes.items() if week < MONDAY - 8 * WEEK])
            connection.commit()
            connection.close()
            found = lisp_company_screen_prices.price_facts(path, today, "company-screen")
        self.assertEqual(list(found), ["AAA"])
        self.assertAlmostEqual(found["AAA"].momentum, 49.6 / 44.8 - 1)


class TestScreenOfADayInThePast(ScreenTestCase):
    """It is December 14, 2026. A company not in EDGAR's index of filings (self.filed: none, unless a test gives some) has filed a quarter
    52 days after it ended, and a year 97 days after: the screen as of June 1, 2026 knows 2025's year and the first quarter of 2026 (filed
    May 22), and the screen as of May 15 knows only 2025's year."""

    THEN = "(date 2026 6 1)"

    def setUp(self):
        super().setUp()
        lisp_company_screen_history._today_cache.clear()
        self.addCleanup(lisp_company_screen_history._today_cache.clear)
        # every company's weekly closes: 40 to the end of May, and 50 since
        self.weekly = {ticker: {MONDAY - back * WEEK: (50.0 if MONDAY - back * WEEK >= datetime.date(2026, 6, 1) else 40.0)
                                for back in range(100)} for ticker in COMPANIES}
        self.filed = {}
        self.real_splits_of = lisp_company_screen_history.splits_of
        self.splits = {}                        # (FMP's splits of each stock: none, unless a test gives some)
        self.delisted = []                      # (the rows of delisted_stocks: none, unless a test gives some)
        self.filed_on = {"then": datetime.date(2026, 2, 20), "now": datetime.date(2026, 11, 5)}        # (the filings that have the shares)
        for ticker in COMPANIES:                # (each company's shares, then and now: as many as its market value says)
            self.shares(ticker, SHARES, SHARES)
        for target, name, fake in ((lisp_company_screen_history, "splits_of", lambda creds, ticker, who: self.splits.get(ticker, [])),
                                   (lisp_company_screen_prices, "rows_of", self.database_rows),
                                   (lisp_sec, "days_of_accessions", lambda creds, first, last, who: self.filed_on),
                                   (lisp_sec, "report_filing_days", lambda creds, first, last, who: self.filed)):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def database_rows(self, database, sql, parameters, who):
        if "delisted_stocks" in sql:
            return self.delisted
        return [(ticker, week.isoformat(), close) for ticker, weeks in self.weekly.items() for week, close in weeks.items()]

    def gone(self, ticker, last_day, ended, value):
        """A stock that no longer trades, of the company with W6's SEC number (W6 is left out of the stocks that trade): its weekly closes
        are 30 to its last day."""
        cik = COMPANIES["W6"][0]
        del self.weekly["W6"]
        self.weekly[ticker] = {week: 30.0 for week in self.weekly["W1"] if week <= last_day}
        self.shares("W6", 10 * M, 10 * M)
        self.delisted = [(ticker, cik, "GONE INC", "Widgets", last_day.isoformat(), ended, value)]

    def test_a_stock_that_no_longer_trades_is_in_the_screens_while_it_traded(self):
        self.gone("OLD", datetime.date(2026, 8, 24), "bankrupt", 0.0)
        row = self.rows_then()["OLD"]
        self.assertAlmostEqual(row["market cap ($M)"], 10 * 30)                                # (its shares then, times its price)
        self.assertEqual((str(row["stopped trading"]), str(row["how it ended"]), row["value when it stopped"]), ("2026-08-24", "bankrupt", 0.0))
        self.assertTrue(missing(self.rows_then()["W1"]["stopped trading"]), "one that trades")
        self.assertNotIn("OLD", self.rows_then("(date 2026 10 1)"), "after its last day")

    def test_a_stock_that_no_longer_trades_has_no_older_prices_than_the_others(self):
        self.gone("OLD", datetime.date(2026, 8, 24), "bought", 30.0)
        oldest = min(self.weekly["W1"])
        self.weekly["OLD"].update({oldest - back * WEEK: 20.0 for back in range(1, 60)})      # (a year more of prices than the others)
        rows = self.rows_then("(date 2025 12 1)")                  # (the SEC has the shares then, and the others haven't a year of prices)
        self.assertTrue(missing(rows["OLD"]["momentum %"]) and missing(rows["W1"]["momentum %"]), "neither has a year of prices")

    def test_a_stock_that_no_longer_trades_needs_the_secs_shares(self):
        self.gone("OLD", datetime.date(2026, 8, 24), "bought", 30.0)
        for period in ("CY2025Q3", "CY2025Q4", "CY2026Q3"):
            self.frames[("WeightedAverageNumberOfDilutedSharesOutstanding", period)].pop(COMPANIES["W6"][0])
        self.assertNotIn("OLD", self.rows_then())

    def rows_then(self, day=None):
        table = self.run_lisp('(company-screen-as-of "creds.json" %s :dividends #f)' % (day or self.THEN))
        columns = [(str(pair.car), pair.cdr.items) for pair in lisp_core.pairs_to_list(table)]
        return {str(dict(columns)["ticker"][i]): {name: values[i] for name, values in columns} for i in range(len(columns[0][1]))}

    def test_a_week_after_the_deadline_when_the_filings_arent_known(self):
        self.assertAlmostEqual(self.rows_then()["W5"]["net income ($M)"], 3 * 13 + 14)         # (2025's year and 2026's first quarter)
        self.assertAlmostEqual(self.rows_then("(date 2026 5 15)")["W5"]["net income ($M)"], 4 * 13)    # (2025's year alone)
        self.assertAlmostEqual(self.rows()["W5"]["net income ($M)"], 13 + 3 * 14)              # (today: with all three quarters of 2026)
        self.assertTrue(missing(self.rows_then("(date 2026 2 1)")["W5"]["net income ($M)"]), "2025's year wasn't filed yet")

    def test_the_day_a_report_was_filed(self):
        w5 = COMPANIES["W5"][0]
        self.filed = {w5: [datetime.date(2026, 1, 20), datetime.date(2026, 6, 10)]}            # (the year early, and the quarter late)
        self.assertAlmostEqual(self.rows_then("(date 2026 2 1)")["W5"]["net income ($M)"], 4 * 13)
        self.assertAlmostEqual(self.rows_then()["W5"]["net income ($M)"], 4 * 13, msg="the first quarter's report was filed after June 1")
        self.filed = {w5: [datetime.date(2026, 1, 20)]}
        self.assertAlmostEqual(self.rows_then("(date 2026 6 2)")["W5"]["net income ($M)"], 4 * 13, msg="a company in the index that hasn't filed")

    def test_the_price_and_market_value_then(self):
        row = self.rows_then()["W4"]
        self.assertEqual(row["price"], 40.0)                                                    # (the close of the week before)
        self.assertAlmostEqual(row["market cap ($M)"], 1000 * 40 / 50)                         # (today's, moved by the price)
        self.assertAlmostEqual(row["price/earnings"], round(800 / (3 * 11 + 12), 2))

    def shares(self, ticker, then, now):
        """The company's diluted shares: then, in the last quarters of 2025, and now, in the third quarter of 2026."""
        cik = COMPANIES[ticker][0]
        self.frames.setdefault(("WeightedAverageNumberOfDilutedSharesOutstanding", "CY2025Q3"), {})[cik] = {
            "cik": cik, "start": "2025-07-01", "end": "2025-09-30", "val": then, "accn": "then"}
        self.frames.setdefault(("WeightedAverageNumberOfDilutedSharesOutstanding", "CY2025Q4"), {})[cik] = {
            "cik": cik, "start": "2025-10-01", "end": "2025-12-31", "val": then, "accn": "then"}
        self.frames.setdefault(("WeightedAverageNumberOfDilutedSharesOutstanding", "CY2026Q3"), {})[cik] = {
            "cik": cik, "start": "2026-07-01", "end": "2026-09-30", "val": now, "accn": "now"}

    def test_the_number_of_shares_then_allowing_for_splits(self):
        self.shares("W2", 16 * M, 20 * M)                       # (buybacks)
        self.shares("W3", 7 * M, 21 * M)                        # (split 3 for 1 in March 2026)
        self.shares("W4", 2 * M, 20 * M)                        # (it has issued many times more: its shares then, times $40)
        self.shares("W5", 100 * M, 20 * M)                      # (many times more then: a mistake)
        self.splits = {"W3": [(datetime.date(2026, 3, 2), 3.0)]}
        rows = self.rows_then()
        self.assertAlmostEqual(rows["W2"]["market cap ($M)"], 800 * 16 / 20)
        self.assertAlmostEqual(rows["W3"]["market cap ($M)"], 800, msg="the split's shares aren't new shares")
        self.assertAlmostEqual(rows["W4"]["market cap ($M)"], 2 * 40)
        self.assertNotIn("W5", rows)

    def test_shares_filed_again_after_a_split_allow_for_it_already(self):
        self.filed_on["then"] = datetime.date(2026, 5, 10)                                      # (the quarter's shares are from a filing after the split)
        self.shares("W3", 21 * M, 21 * M)
        self.splits = {"W3": [(datetime.date(2026, 3, 2), 3.0)]}
        row = self.rows_then()["W3"]
        self.assertAlmostEqual(row["market cap ($M)"], 800)
        self.assertAlmostEqual(row["price as it traded"], 40, msg="the split was before the day")
        del self.filed_on["then"]
        self.assertNotIn("W3", self.rows_then(), "there was a split, and it can't be told whether the shares allow for it")

    def test_the_price_as_it_traded(self):
        self.splits = {"W1": [(datetime.date(2026, 3, 2), 3.0), (datetime.date(2026, 7, 1), 0.1)]}       # (before the day, and 1 for 10 after it)
        row = self.rows_then()["W1"]
        self.assertAlmostEqual(row["price"], 40)
        self.assertAlmostEqual(row["price as it traded"], 4)

    def test_shares_filed_in_thousands(self):
        self.shares("W2", 16_000, 20 * M)
        self.shares("W3", 700_000, 800 * M)                     # (too many to be told by themselves: a thousandth of today's)
        rows = self.rows_then()
        self.assertAlmostEqual(rows["W2"]["market cap ($M)"], 800 * 16 / 20)
        self.assertAlmostEqual(rows["W3"]["market cap ($M)"], 800 * 700 / 800)

    def test_a_value_that_is_a_small_part_of_the_equity_is_a_mistake(self):
        self.gone("OLD", datetime.date(2026, 8, 24), "bought", 30.0)
        for concept, amount in (("Assets", 500 * M), ("StockholdersEquity", 200 * M)):
            balance_frame(concept, amount, COMPANIES["W6"][0], self.frames, "CY2025Q4I", "2025-12-31")
        self.assertIn("OLD", self.rows_then())
        lisp_company_screen_history._today_cache.clear()
        self.weekly["OLD"] = {week: close / 1000 for week, close in self.weekly["OLD"].items()}     # (a price a thousandth of the right one)
        self.assertNotIn("OLD", self.rows_then())

    def test_a_split_that_is_only_announced_is_not_counted(self):
        listed = [{"date": "2026-12-29", "numerator": 1, "denominator": 12}, {"date": "2026-06-22", "numerator": 1, "denominator": 6}]
        with mock.patch.object(lisp_company_screen_history.lisp_fmp, "fmp_list", lambda creds, path, parameters, who: listed):
            self.assertEqual(self.real_splits_of("creds.json", "BOXL", "test"), [(datetime.date(2026, 6, 22), 1 / 6)])

    def test_shares_counted_as_after_every_split(self):
        history, quarter, filed = lisp_company_screen_history, datetime.date(2025, 12, 31), datetime.date(2026, 2, 20)
        before_the_filing, after_it = datetime.date(2026, 1, 15), datetime.date(2026, 3, 2)
        for count, splits, expected in [(10 * M, [], 10 * M), (10 * M, None, 10 * M),
                                        (10 * M, [(after_it, 0.1)], M), (10 * M, [(before_the_filing, 0.1)], 10 * M),
                                        (93_610, [(before_the_filing, 2.0)], 93_610_000), (44, [], 44 * M),
                                        (3_650, [(before_the_filing, 0.01)], 3_650)]:           # (a reverse split can leave so few)
            self.assertAlmostEqual(history.as_counted_now(history.Shares(count, quarter, filed), splits), expected)

    def test_a_stock_without_the_secs_shares_is_left_out(self):
        self.shares("W2", 16 * M, 20 * M)
        for period in ("CY2025Q3", "CY2025Q4", "CY2026Q3"):
            self.frames[("WeightedAverageNumberOfDilutedSharesOutstanding", period)].pop(COMPANIES["W2"][0])
        self.assertNotIn("W2", self.rows_then())

    def cover(self, ticker, concept, reported):
        """What the covers of the company's reports say: reported is [(the day it is of, the amount, the day it was filed)]."""
        cik = COMPANIES[ticker][0]
        for end, value, filed in reported:
            when = datetime.date.fromisoformat(end)
            accession = "%s %s %s" % (ticker, concept, end)
            self.filed_on[accession] = datetime.date.fromisoformat(filed)
            self.frames.setdefault((concept, "CY%dQ%dI" % (when.year, (when.month - 1) // 3 + 1)), {})[cik] = {
                "cik": cik, "end": end, "val": value, "accn": accession}

    def cover_shares(self, ticker, then, now):
        self.cover(ticker, "EntityCommonStockSharesOutstanding", [("2026-04-30", then, "2026-05-06"), ("2026-10-30", now, "2026-11-05")])

    def public_float(self, ticker, dollars):
        self.cover(ticker, "EntityPublicFloat", [("2025-06-30", dollars, "2026-02-20")])

    def test_the_shares_on_the_cover_are_used_if_the_two_counts_nearly_agree(self):
        self.cover_shares("W2", 24 * M, 20 * M)                 # (the diluted shares are 20 million then, too)
        self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 24 * 40)

    def test_shares_filed_a_thousand_times_too_big(self):
        self.shares("W2", 20 * 1000 * M, 20 * M)                # (the diluted count, as ShockWave's was)
        self.cover_shares("W2", 20 * M, 20 * M)
        self.cover_shares("W3", 20 * 1000 * M, 20 * M)          # (the cover's, as Chesapeake Utilities' was)
        for ticker in ("W2", "W3"):
            self.public_float(ticker, 500 * M)
            self.assertAlmostEqual(self.rows_then()[ticker]["market cap ($M)"], 20 * 40, msg=ticker)

    def test_a_company_that_has_just_gone_public(self):
        self.shares("W2", 5 * M, 20 * M)                        # (the average with the months when it had few shares)
        self.cover_shares("W2", 20 * M, 20 * M)
        self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 20 * 40, msg="it has no public float yet")

    def test_the_diluted_shares_of_before_a_company_went_public_are_not_used(self):
        for ticker in ("W2", "W3", "W4"):                       # (the quarter before the day is the first of 2026)
            self.shares(ticker, 5 * M, 20 * M)
        for ticker, first in (("W2", datetime.date(2026, 2, 16)), ("W3", datetime.date(2026, 2, 16)), ("W4", datetime.date(2025, 9, 8))):
            self.weekly[ticker] = {week: close for week, close in self.weekly[ticker].items() if week >= first}
        self.cover_shares("W3", 20 * M, 20 * M)
        rows = self.rows_then()
        self.assertNotIn("W2", rows)
        self.assertAlmostEqual(rows["W3"]["market cap ($M)"], 20 * 40, msg="its cover says")
        self.assertAlmostEqual(rows["W4"]["market cap ($M)"], 5 * 40, msg="it has traded all of the quarter")

    def test_a_correction_of_a_report_filed_months_later(self):
        self.cover("W2", "EntityCommonStockSharesOutstanding", [("2026-05-04", 24 * M, "2026-07-15"), ("2026-10-30", 20 * M, "2026-11-05")])
        self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 24 * 40, msg="the report itself was filed in May")

    def test_the_first_public_float_after_the_day_if_there_was_none(self):
        self.shares("W2", 5 * M, 20 * M)
        self.cover_shares("W2", 20 * M, 20 * M)
        self.cover("W2", "EntityPublicFloat", [("2026-06-30", 30 * M, "2026-09-20")])
        self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 5 * 40)

    def test_the_cover_is_believed_if_its_value_is_usual_for_the_public_float(self):
        self.shares("W2", 5 * M, 20 * M)
        self.cover_shares("W2", 20 * M, 20 * M)
        self.public_float("W2", 160 * M)                        # ($800 million is 5 times that, and $200 million 1.25 times)
        self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 20 * 40)

    def test_the_public_float_decides_between_two_counts(self):
        for ticker, dollars in (("W2", 700 * M), ("W3", 150 * M)):
            self.shares(ticker, 20 * M, 20 * M)
            self.cover_shares(ticker, 5 * M, 20 * M)
            self.public_float(ticker, dollars)
        rows = self.rows_then()
        self.assertAlmostEqual(rows["W2"]["market cap ($M)"], 20 * 40, msg="$800 million is nearer to a float of $700 million than $200 million is")
        self.assertAlmostEqual(rows["W3"]["market cap ($M)"], 5 * 40, msg="$200 million is nearer to $150 million")

    def test_a_value_unlike_the_public_float_is_a_mistake(self):
        self.public_float("W2", 10 * M)                         # ($800 million is 80 times that)
        self.public_float("W3", 700_000)                        # (filed in thousands: $700 million)
        self.public_float("W4", 30_000 * M)                     # ($800 million is a fortieth of that)
        self.public_float("W5", 700 * 1000 * M)                 # (filed a thousand times too big)
        rows = self.rows_then()
        self.assertNotIn("W2", rows)
        self.assertNotIn("W4", rows)
        for ticker in ("W3", "W5"):
            self.assertAlmostEqual(rows[ticker]["market cap ($M)"], 20 * 40, msg=ticker)

    def test_the_public_float_is_moved_by_the_price(self):
        # W4's float was $30 billion when a share was $1500: it has fallen to $40 since, and the float with it, to $800 million
        self.weekly["W4"] = {week: 1500.0 if week < datetime.date(2025, 7, 7) else close for week, close in self.weekly["W4"].items()}
        self.public_float("W4", 30_000 * M)
        with mock.patch.object(lisp_company_screen_history, "wild", lambda closes, day: False):
            self.assertAlmostEqual(self.rows_then()["W4"]["market cap ($M)"], 20 * 40)

    def test_a_public_float_of_a_day_with_a_price_is_preferred(self):
        # W2's float was $900 million before there are any prices, and $150 million since: by the first, 20 million shares would be the likelier count
        first = datetime.date(2025, 9, 1)
        self.weekly = {ticker: {week: close for week, close in weeks.items() if week >= first} for ticker, weeks in self.weekly.items()}
        self.shares("W2", 20 * M, 20 * M)
        self.cover_shares("W2", 5 * M, 20 * M)
        self.cover("W2", "EntityPublicFloat", [("2025-06-30", 900 * M, "2026-02-20"), ("2026-06-30", 150 * M, "2026-09-20")])
        self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 5 * 40)

    def test_a_mistyped_public_float_isnt_looked_at(self):
        for ticker, mistyped in (("W2", 0.7), ("W3", 320_000 * M)):
            self.cover(ticker, "EntityPublicFloat", [("2024-06-30", 600 * M, "2025-02-20"), ("2025-06-30", mistyped, "2026-02-20"), ("2026-06-30", 800 * M, "2026-09-20")])
        rows = self.rows_then()
        for ticker in ("W2", "W3"):
            self.assertAlmostEqual(rows[ticker]["market cap ($M)"], 20 * 40, msg=ticker)

    def test_a_few_founders_shares_were_not_filed_in_thousands(self):
        for ticker, dollars in (("W2", 10 * M), ("W3", 700 * M)):
            self.shares(ticker, 20_000, 20 * M)                 # (made whole, they are worth $800 million)
            self.public_float(ticker, dollars)
        rows = self.rows_then()
        self.assertNotIn("W2", rows)
        self.assertAlmostEqual(rows["W3"]["market cap ($M)"], 20 * 40)

    def test_a_traded_share_that_stands_for_several(self):
        self.gone("MIXT", datetime.date(2026, 8, 24), "bought", 30.0)
        self.shares("W6", 250 * M, 250 * M)
        self.splits = {"MIXT": [(datetime.date(2026, 7, 6), 1 / 25)]}         # (as FMP lists a change of how many it stands for)
        self.assertAlmostEqual(self.rows_then()["MIXT"]["market cap ($M)"], 250 / 25 * 30)

    def test_a_report_filed_after_the_day_isnt_used(self):
        self.cover("W2", "EntityCommonStockSharesOutstanding", [("2026-05-29", 30 * M, "2026-06-03"), ("2026-10-30", 20 * M, "2026-11-05")])
        self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 20 * 40)

    def test_a_reverse_split_that_fmp_doesnt_list(self):
        # W2 had 600 million shares, and has 20 million since a split of 1 for 30 in August, which the prices are adjusted for
        self.shares("W2", 600 * M, 20 * M)
        self.cover("W2", "EntityCommonStockSharesOutstanding", [(end, 600 * M, filed) for end, filed in (("2025-10-30", "2025-11-05"), ("2026-01-30", "2026-02-20"),
                                                                                                         ("2026-04-30", "2026-05-06"), ("2026-07-30", "2026-08-05"))]
                   + [("2026-10-30", 20 * M, "2026-11-05")])
        self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 20 * 40)

    def test_a_reverse_split_that_fmp_doesnt_list_of_a_stock_that_stopped_trading(self):
        # it had 200 million shares, and 10 million since a split of 1 for 20 in July; its buyer has 100 since it was bought
        self.gone("OLD", datetime.date(2026, 10, 26), "bought", 30.0)
        self.shares("W6", 200 * M, 10 * M)
        self.cover("W6", "EntityCommonStockSharesOutstanding",
                   [("2026-01-30", 200 * M, "2026-02-20"), ("2026-04-30", 200 * M, "2026-05-06"), ("2026-07-30", 10 * M, "2026-08-05"), ("2026-11-10", 100, "2026-11-12")])
        self.assertAlmostEqual(self.rows_then()["OLD"]["market cap ($M)"], 10 * 30)

    def test_a_split_that_fmp_and_the_covers_dont_show(self):
        self.shares("W2", 600 * M, 20 * M)
        with mock.patch.dict(lisp_company_screen_history.UNLISTED_SPLITS, {"W2": [(datetime.date(2026, 8, 10), 1 / 30)]}):
            self.assertAlmostEqual(self.rows_then()["W2"]["market cap ($M)"], 20 * 40)

    def test_a_ticker_with_a_later_split_of_another_company(self):
        self.gone("OLD", datetime.date(2026, 7, 27), "bought", 30.0)
        self.assertIn("OLD", self.rows_then())
        lisp_company_screen_history._today_cache.clear()
        self.splits = {"OLD": [(datetime.date(2026, 11, 2), 1 / 60)]}
        self.assertNotIn("OLD", self.rows_then())

    def test_without_fmps_splits_a_big_change_is_taken_for_a_split(self):
        self.shares("W2", 16 * M, 20 * M)
        self.shares("W3", 7 * M, 21 * M)
        self.splits = {"W2": None, "W3": None}
        rows = self.rows_then()
        self.assertAlmostEqual(rows["W2"]["market cap ($M)"], 800 * 16 / 20)
        self.assertAlmostEqual(rows["W3"]["market cap ($M)"], 800)

    def test_a_split_the_prices_dont_allow_for(self):
        # W1's closes: 80 to the end of April 2026, then 40 after a 2 for 1 split on May 4 that Schwab missed, and 50 from June
        self.weekly["W1"] = {week: (80.0 if week < datetime.date(2026, 5, 4) else close) for week, close in self.weekly["W1"].items()}
        self.splits = {"W1": [(datetime.date(2026, 5, 4), 2.0)]}
        self.range = (10.0, 200.0)
        row = self.rows_then()["W1"]
        self.assertAlmostEqual(row["momentum %"], 0.0, msg="40 a year before, and 40 a month before")

    def test_momentum_is_to_the_day(self):
        self.weekly["W1"] = {MONDAY - back * WEEK: 100.0 - back / 2 for back in range(100)}
        then = datetime.date(2026, 6, 1)
        last_week = max(week for week in self.weekly["W1"] if week + datetime.timedelta(days=4) < then)
        expected = self.weekly["W1"][last_week - 4 * WEEK] / self.weekly["W1"][last_week - 52 * WEEK] - 1
        self.range = (40.0, 110.0)
        self.assertAlmostEqual(self.rows_then()["W1"]["momentum %"], round(100 * expected, 2))

    def test_what_cant_be_known_and_who_isnt_there(self):
        del self.weekly["W6"]                                                                   # (no prices: not in it)
        self.weekly["W5"] = {week: close for week, close in self.weekly["W5"].items() if week >= datetime.date(2026, 6, 1)}   # (not trading then)
        rows = self.rows_then()
        self.assertNotIn("W6", rows)
        self.assertNotIn("W5", rows)
        for column in ("dollar volume a day", "analysts", "income check", "price/estimate"):
            self.assertTrue(missing(rows["W1"][column]), column)

    def test_a_stock_whose_price_jumped_wildly_in_a_week_is_left_out(self):
        jump = datetime.date(2026, 3, 2)
        self.weekly["W1"] = {week: (close if week >= jump else close / 10) for week, close in self.weekly["W1"].items()}   # (a reverse split)
        self.weekly["W2"] = {week: (close if week >= jump else close / 4) for week, close in self.weekly["W2"].items()}    # (four times: kept)
        self.range = (1.0, 200.0)
        rows = self.rows_then()
        self.assertNotIn("W1", rows)
        self.assertIn("W2", rows)

    def test_a_day_that_isnt_past(self):
        self.assertLispError('(company-screen-as-of "creds.json" (date 2026 12 14))', "isn't in the past")

    def test_the_dividends_of_the_year_before(self):
        paid = [{"date": "2026-05-01", "adjDividend": 0.5}, {"date": "2025-11-01", "adjDividend": 0.5}, {"date": "2025-05-01", "adjDividend": 9.0},
                {"date": "2026-06-15", "adjDividend": 9.0}]
        with mock.patch.object(lisp_company_screen_history.lisp_fmp, "fmp_list", lambda creds, path, parameters, who: paid):
            self.assertAlmostEqual(lisp_company_screen_history.dividend_yield("creds", "W1", datetime.date(2026, 6, 1), 40.0, "x"), 100 * 1.0 / 40)


class TestMissedSplits(unittest.TestCase):

    def test_only_a_move_like_the_splits_is_taken_for_it(self):
        allow = lisp_company_screen_history.allow_for_missed_splits
        weeks = [datetime.date(2026, 1, 5) + i * WEEK for i in range(4)]
        missed = dict(zip(weeks, [100.0, 102.0, 51.0, 52.0]))                    # (2 for 1 on January 20)
        split = [(datetime.date(2026, 1, 20), 2.0)]
        self.assertEqual(list(allow(missed, split).values()), [50.0, 51.0, 51.0, 52.0])
        allowed_for = dict(zip(weeks, [50.0, 51.0, 51.0, 52.0]))
        self.assertEqual(allow(allowed_for, split), allowed_for, "Schwab's prices allow for it already")
        self.assertEqual(allow(missed, [(datetime.date(2026, 1, 20), 1.05)]), missed, "a stock dividend isn't looked for")
        reverse = dict(zip(weeks, [2.0, 2.1, 20.0, 21.0]))                       # (1 for 10)
        self.assertEqual([round(v, 6) for v in allow(reverse, [(datetime.date(2026, 1, 20), 0.1)]).values()], [20.0, 21.0, 20.0, 21.0])


class TestEdgarsIndex(unittest.TestCase):

    def test_the_index_of_filings(self):
        lines = ["Description: Master Index of EDGAR Dissemination Feed", "CIK|Company Name|Form Type|Date Filed|Filename", "-" * 40,
                 "1750|AAR CORP|10-Q|2025-01-07|edgar/data/1750/a.txt", "1750|AAR CORP|8-K|2025-01-08|edgar/data/1750/b.txt",
                 "1750|AAR CORP|10-Q/A|2025-02-01|edgar/data/1750/c.txt", "20|OTHER|10-K|2025-03-01|edgar/data/20/d.txt"]
        asked = []

        def fake_download(url, hours, headers, who):
            asked.append((url, hours))
            return gzip.compress("\n".join(lines).encode("latin-1"))
        with mock.patch.object(lisp_sec.lisp_http, "download", fake_download), mock.patch.object(lisp_sec, "user_agent", lambda creds, who: "me"):
            days = lisp_sec.report_filing_days("creds", datetime.date(2025, 2, 1), datetime.date(2025, 4, 1), "x")
        self.assertEqual(days, {1750: [datetime.date(2025, 1, 7)] * 2, 20: [datetime.date(2025, 3, 1)] * 2})    # (the same index, twice)
        self.assertEqual([url[-len("2025/QTR1/master.gz"):] for url, _ in asked], ["2025/QTR1/master.gz", "2025/QTR2/master.gz"])
        self.assertEqual(asked[0][1], lisp_sec.FINISHED_INDEX_CACHE_HOURS)


class TestReadingFmpFromTheDatabase(unittest.TestCase):

    TODAY = datetime.date(2026, 12, 14)

    def test_next_years_estimate(self):
        estimate = lisp_company_screen_fmp.next_years_estimate
        years = [(datetime.date(2026, 12, 31), 12, 3.0), (datetime.date(2027, 12, 31), 10, 4.0)]
        self.assertEqual(estimate(years, self.TODAY), (10, 4.0), "the year ending in days is this year, not next")
        self.assertEqual(estimate([(datetime.date(2027, 6, 30), 3, 1.0), (datetime.date(2028, 6, 30), 2, 1.5)], self.TODAY), (3, 1.0))
        self.assertEqual(estimate([(datetime.date(2026, 12, 31), 4, 2.0)], self.TODAY), (4, 2.0), "only this year: that")
        self.assertEqual(estimate([], self.TODAY), (0, None))

    def test_the_next_report_and_how_many_beat(self):
        day = datetime.date
        reports = [(day(2025, 11, 1), 1.0, 0.9), (day(2026, 2, 1), 1.0, 1.1), (day(2026, 5, 1), 1.2, 1.0), (day(2026, 8, 1), 1.3, 1.2),
                   (day(2026, 11, 1), 1.0, 1.0), (day(2027, 2, 1), None, 1.1)]
        self.assertEqual(lisp_company_screen_fmp.earnings_facts(reports, self.TODAY), (day(2027, 2, 1), day(2026, 11, 1), 2), "an equal one doesn't beat")
        self.assertEqual(lisp_company_screen_fmp.earnings_facts(reports[-3:], self.TODAY), (day(2027, 2, 1), day(2026, 11, 1), None), "fewer than four")

    def test_the_tables_the_updater_makes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "financial_data.db")
            with sqlite3.connect(path) as connection:
                schema = open(os.path.join(os.path.dirname(__file__), "..", "..", "cloudflare", "schwab-updater", "schema.sql")).read()
                connection.executescript(schema)
                run = connection.executemany
                run("INSERT INTO fmp_asked VALUES (?, ?, ?)", [("AAA", "2026-12-14", ""), ("BBB", "2026-12-14", ""), ("CCC", "2026-12-14", "")])
                run("INSERT INTO analyst_estimates VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [("AAA", "2026-11-20", "2027-12-31", 7, 6, 2.0, 1.5, 2.5, 1e9),        # (asked before: not used)
                     ("AAA", "2026-12-14", "2027-12-31", 9, 8, 2.2, 1.6, 2.6, 1e9)])
                run("INSERT INTO analyst_ratings VALUES (?, ?, ?, ?, ?, ?, ?)", [("AAA", "2026-12-14", 4, 3, 1, 0, 0), ("BBB", "2026-12-14", 0, 0, 0, 0, 0)])
                run("INSERT INTO price_targets VALUES (?, ?, ?, ?, ?, ?)",
                    [("AAA", "2026-12-14", 30.0, 29.0, 40.0, 20.0), ("BBB", "2026-12-14", 50.0, 50.0, 50.0, 50.0), ("CCC", "2026-12-14", 12.0, 12.0, 15.0, 9.0)])
                run("INSERT INTO price_target_summaries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [("AAA", "2026-12-14", 0, None, 0, None, 3, 25.0, 8, 31.0),           # (none last quarter: the last year's)
                     ("BBB", "2026-12-14", 0, None, 0, None, 0, None, 1, 50.0)])          # (none in a year: no target)
                run("INSERT INTO earnings_reports VALUES (?, ?, ?, ?, ?, ?)", [("AAA", "2026-10-30", 0.5, 0.4, 2e8, 2e8), ("AAA", "2027-01-30", None, 0.6, None, 2e8)])
                run("INSERT INTO balance_sheets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [("AAA", "2026-06-30", "USD", 90.0, 0.0, 80.0, 10.0, 500.0, 200.0), ("AAA", "2026-09-30", "USD", 130.0, 30.0, 90.0, 10.0, 500.0, 200.0),
                     ("BBB", "2026-09-30", "TWD", 100.0, None, 90.0, 10.0, 500.0, 200.0)])
                run("INSERT INTO stock_profiles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [("AAA", "2026-12-14", "AAA Inc.", "Technology", "Software - Application", "NASDAQ", "US", "2010-01-01", 1)])
            connection.close()
            found = lisp_company_screen_fmp.fmp_facts(path, self.TODAY, "company-screen")
            a, b = found["AAA"], found["BBB"]
            self.assertEqual((a.analysts, a.estimate, a.buying_share), (9, 2.2, 0.75))
            self.assertEqual((a.target, a.target_count, a.target_from), (25.0, 3, "last year"))
            self.assertEqual((b.target, b.target_from), (None, None), "no target set in the last year")
            c = found["CCC"]
            self.assertEqual((c.target, c.target_count, c.target_from), (12.0, None, lisp_company_screen_fmp.CONSENSUS),
                             "asked before the summaries: the consensus")
            self.assertEqual((a.next_earnings, a.debt, a.debt_on), (datetime.date(2027, 1, 30), 100.0, datetime.date(2026, 9, 30)))
            self.assertEqual(a.last_earnings, datetime.date(2026, 10, 30))
            self.assertEqual((a.currency, b.currency, c.currency), ("USD", "TWD", None))
            self.assertEqual((a.sector, a.industry), ("Technology", "Software - Application"))
            self.assertEqual((b.analysts, b.buying_share, b.debt), (0, None, None), "no estimates, no ratings, and debt not in dollars")
            empty = os.path.join(folder, "empty.db")
            sqlite3.connect(empty).close()
            self.assertEqual(lisp_company_screen_fmp.fmp_facts(empty, self.TODAY, "company-screen"), {})


class TestRanks(ScreenTestCase):

    def test_the_quality_rank_is_higher_for_the_better_business(self):
        ranks = {ticker: row["quality rank"] for ticker, row in self.rows().items()}
        self.assertGreater(ranks["W3"], ranks["W1"])
        self.assertGreater(ranks["W1"], ranks["W6"])
        self.assertTrue(math.isnan(ranks["BNK"]))                            # (one bank is too few to rank)

    def test_rank_in_groups(self):
        self.env[lisp_core.Symbol("numbers")] = lisp_core.LispVector([1.0, 2.0, 3.0, 4.0, 5.0, float("nan"), 9.0])
        self.env[lisp_core.Symbol("groups")] = lisp_core.LispVector([lisp_core.LispString(g) for g in "aaaaaab"])
        ranks = list(self.run_lisp("(rank-in-groups numbers groups)").items)
        self.assertEqual(ranks[:5], [0.0, 25.0, 50.0, 75.0, 100.0])
        self.assertTrue(math.isnan(ranks[5]) and math.isnan(ranks[6]))       # (a missing number, and a group of one)
        self.assertEqual(list(self.run_lisp("(rank-in-groups numbers groups :lowest-best #t)").items)[:2], [100.0, 75.0])

    def test_equal_numbers_share_a_rank(self):
        self.assertEqual(screen.ranks_in_groups([1, 2, 2, 2, 3], ["a"] * 5), [0.0, 50.0, 50.0, 50.0, 100.0])

    def test_bad_arguments(self):
        self.env[lisp_core.Symbol("numbers")] = lisp_core.LispVector([1.0, 2.0])
        self.env[lisp_core.Symbol("words")] = lisp_core.LispVector([lisp_core.LispString(g) for g in "ab"])
        self.assertLispError("(rank-in-groups numbers (vector 1))", "2 numbers and 1 groups")
        self.assertLispError("(rank-in-groups words words)", "must be of numbers")
        self.assertLispError("(rank-in-groups 5 words)", "give two vectors")


if __name__ == "__main__":
    unittest.main()
