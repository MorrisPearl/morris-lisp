"""delisted-stocks-update (lisp_delisted_stocks.py): the stocks that no longer trade, with FMP, the SEC and the database on Cloudflare made up -- no
network."""

import datetime
import os
import sqlite3
import tempfile

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_cloud_database
import lisp_delisted_stocks as delisted
import lisp_sec

day = datetime.date


class TestThePieces(unittest.TestCase):

    def test_a_weeks_close_is_its_last_days(self):
        daily = [(day(2026, 3, 2), 10.0), (day(2026, 3, 6), 11.0), (day(2026, 3, 9), 12.0), (day(2026, 3, 12), 13.0)]
        self.assertEqual(delisted.weekly_closes(daily), {day(2026, 3, 2): 11.0, day(2026, 3, 9): 13.0})

    def test_the_industry_most_often_given(self):
        rows = [("Banks - Regional", "Bank (Regional)"), ("Banks - Regional", "Bank (Regional)"), ("Banks - Regional", "Bank"),
                ("Software", "Computer Software")]
        self.assertEqual(delisted.industry_of_fmp_industry(rows), {"Banks - Regional": "Bank (Regional)", "Software": "Computer Software"})

    def test_how_it_ended(self):
        last = day(2024, 6, 1)
        self.assertEqual(delisted.ending([(day(2024, 9, 1), "1.03,3.03,5.01")], last), "bankrupt", "a bankruptcy's plan changes control too")
        self.assertEqual(delisted.ending([(day(2024, 5, 30), "2.01,3.01,5.01,9.01")], last), "bought")
        self.assertEqual(delisted.ending([(day(2024, 5, 30), "3.01,9.01")], last), "other")
        self.assertEqual(delisted.ending([(day(2020, 1, 1), "1.03")], last), "other", "a bankruptcy years before")
        self.assertEqual([delisted.value_at_end(how, 20.0) for how in ("bankrupt", "bought", "other")], [0.0, 20.0, 14.0])

    def test_who_is_left_out(self):
        stock = {"symbol": "OLD", "exchange": "NYSE", "isActivelyTrading": False, "industry": "Banks - Regional"}
        self.assertEqual(delisted.why_not(stock, set()), "")
        for change, reason in (({"isActivelyTrading": True}, "it still trades"), ({"exchange": "OTC"}, "not on an exchange: OTC"),
                               ({"industry": "Shell Companies"}, "a shell, an ETF or a fund"), ({"isEtf": True}, "a shell, an ETF or a fund")):
            self.assertEqual(delisted.why_not(dict(stock, **change), set()), reason)
        self.assertEqual(delisted.why_not(dict(stock, symbol="BRK-B"), {"BRK.B"}), "its ticker is a stock's of today")
        self.assertEqual(delisted.why_not(None, set()), "FMP has no stock for it")


class TestTheCover(unittest.TestCase):

    def test_the_ticker_and_exchange_on_a_reports_cover(self):
        html = ("<table><tr><td>Trading Symbol</td><td>CELG</td></tr><tr><td>Security Exchange Name</td><td>NASDAQ&#160;</td></tr>"
                "<tr><td>Entity Registrant Name</td><td>CELGENE CORP</td></tr></table>")
        text = delisted.cover_text(html)
        self.assertEqual((delisted.cover_field(text, "Trading Symbol"), delisted.cover_field(text, "Security Exchange Name")), ("CELG", "NASDAQ"))
        self.assertIsNone(delisted.cover_field(delisted.cover_text("<td>Entity Registrant Name</td><td>RED HAT</td>"), "Trading Symbol"))

    def test_industries_by_sic_code_and_by_its_first_two_digits(self):
        found = delisted.industry_of_sic([("2834", "Drug"), ("2834", "Drug"), ("2836", "Biotechnology")])
        self.assertEqual((found["2834"], found["2836"], found["28"]), ("Drug", "Biotechnology", "Drug"))


class TestTheUpdate(LispTestCase):
    """Four companies filed reports and aren't listed now: 1 was bought, 2 went bankrupt, 3 never traded on an exchange, and 5, which FMP has no
    profile of, was bought, as its SEC filings say (its ticker from its report's cover, and its industry from its SIC code, which is 1's). 4 is
    listed now."""

    def setUp(self):
        super().setUp()
        self.profiles = {1: {"symbol": "ONE", "companyName": "ONE INC", "exchange": "NASDAQ", "isActivelyTrading": False, "industry": "Software"},
                         2: {"symbol": "TWO", "companyName": "TWO INC", "exchange": "NYSE", "isActivelyTrading": False, "industry": "Software"},
                         3: {"symbol": "THREE", "exchange": "OTC", "isActivelyTrading": False, "industry": "Software"}}
        self.prices = {"ONE": [(day(2024, 1, 2), 10.0), (day(2024, 1, 5), 12.0)], "TWO": [(day(2024, 1, 2), 5.0), (day(2024, 1, 9), 4.0)]}
        self.prices["FIVE"] = [(day(2020, 3, 2), 50.0)]
        self.filings = {1: [day(2023, 11, 1)], 2: [day(2023, 11, 1)], 3: [day(2023, 11, 1)], 4: [day(2023, 11, 1)], 5: [day(2019, 11, 1)]}
        self.covers = {5: {"symbol": "FIVE", "companyName": "FIVE INC", "exchange": "NYSE", "sic": "7372", "isActivelyTrading": False}}
        self.asked_for_profiles = []
        fakes = ((delisted, "profile", lambda creds, cik, who: self.asked_for_profiles.append(cik) or self.profiles.get(cik)),
                 (delisted, "prices_of", lambda creds, symbol, start, end, who: self.prices.get(symbol, [])),
                 (delisted, "eight_ks", lambda creds, cik, who: [(day(2024, 1, 10) if cik != 5 else day(2020, 3, 5), "1.03" if cik == 2 else "2.01,5.01")]),
                 (delisted, "submissions", lambda creds, cik, who: {"sic": "7372" if cik == 1 else "6022"}),
                 (delisted, "from_the_sec", lambda creds, cik, who: self.covers.get(cik)),
                 (lisp_cloud_database, "database_from", lambda creds, who: "cloud"),
                 (lisp_cloud_database, "run", lambda database, sql: [("Software", "Computer Software")] if "stock_profiles" in sql else [("NOW",)]),
                 (lisp_sec, "sec_download", lambda url, creds, who: {"data": [[4, "NOW INC", "NOW", "NYSE"]]}),
                 (lisp_sec, "report_filing_days", lambda creds, first, last, who: self.filings))
        for target, name, fake in fakes:
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_a_company_the_network_failed_for_is_looked_at_again(self):
        failing = [True]

        def prices(creds, symbol, start, end, who):
            if symbol == "TWO" and failing[0]:
                raise lisp_core.lisp_error_of_kind("couldn't reach FMP", lisp_core.NETWORK)
            return self.prices.get(symbol, [])
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(delisted, "prices_of", prices):
            path = os.path.join(folder, "prices.db")
            self.run_lisp('(delisted-stocks-update "creds" "%s")' % path)
            asked = lambda: dict(sqlite3.connect(path).execute("SELECT cik, note FROM delisted_asked").fetchall())
            self.assertNotIn(2, asked())
            failing[0] = False
            self.run_lisp('(delisted-stocks-update "creds" "%s")' % path)
            self.assertEqual(asked()[2], "kept: bankrupt")

    def test_the_stocks_their_prices_and_how_they_ended(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "prices.db")
            self.run_lisp('(define summary (delisted-stocks-update "creds" "%s"))' % path)
            connection = sqlite3.connect(path)
            stocks = connection.execute("SELECT ticker, cik, industry, last_day, last_close, ended, value_at_end FROM delisted_stocks ORDER BY cik").fetchall()
            prices = connection.execute("SELECT ticker, period, close FROM weekly_prices ORDER BY ticker, period").fetchall()
            asked = dict(connection.execute("SELECT cik, note FROM delisted_asked").fetchall())
            connection.close()
            self.assertEqual(stocks, [("ONE", 1, "Computer Software", "2024-01-05", 12.0, "bought", 12.0),
                                      ("TWO", 2, "Computer Software", "2024-01-09", 4.0, "bankrupt", 0.0),
                                      ("FIVE", 5, "Computer Software", "2020-03-02", 50.0, "bought", 50.0)])
            self.assertEqual(prices, [("FIVE", "2020-03-02", 50.0), ("ONE", "2024-01-01", 12.0), ("TWO", "2024-01-01", 5.0), ("TWO", "2024-01-08", 4.0)])
            self.assertEqual(asked, {1: "kept: bought", 2: "kept: bankrupt", 3: "not on an exchange: OTC", 5: "kept from the SEC: bought"})
            self.assertEqual(self.asked_for_profiles, [1, 2, 3, 5], "not the company listed now")
            self.run_lisp('(delisted-stocks-update "creds" "%s")' % path)
            self.assertEqual(self.asked_for_profiles, [1, 2, 3, 5], "nor, on another run, those already looked at")


if __name__ == "__main__":
    unittest.main()
