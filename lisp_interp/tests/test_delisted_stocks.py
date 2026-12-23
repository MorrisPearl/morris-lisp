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
import lisp_sec_filings

day = datetime.date


class TestThePieces(unittest.TestCase):

    def test_a_weeks_close_is_its_last_days(self):
        daily = [(day(2026, 3, 2), 10.0), (day(2026, 3, 6), 11.0), (day(2026, 3, 9), 12.0), (day(2026, 3, 12), 13.0)]
        self.assertEqual(delisted.weekly_closes(daily), {day(2026, 3, 2): 11.0, day(2026, 3, 9): 13.0})

    def test_the_industry_most_often_given(self):
        rows = [("Banks - Regional", "Bank (Regional)"), ("Banks - Regional", "Bank (Regional)"), ("Banks - Regional", "Bank"),
                ("Software", "Computer Software")]
        self.assertEqual(delisted.industry_of_fmp_industry(rows), {"Banks - Regional": "Bank (Regional)", "Software": "Computer Software"})

    def test_who_is_left_out(self):
        stock = {"symbol": "OLD", "exchange": "NYSE", "isActivelyTrading": False, "industry": "Banks - Regional"}
        self.assertEqual(delisted.why_not(stock, set()), "")
        for change, reason in (({"isActivelyTrading": True}, "it still trades"), ({"exchange": "OTC"}, "not on an exchange: OTC"),
                               ({"industry": "Shell Companies"}, "a shell, an ETF or a fund"), ({"isEtf": True}, "a shell, an ETF or a fund")):
            self.assertEqual(delisted.why_not(dict(stock, **change), set()), reason)
        self.assertEqual(delisted.why_not(dict(stock, symbol="BRK-B"), {"BRK.B"}), "its ticker is a stock's of today")
        self.assertEqual(delisted.why_not(None, set()), "FMP has no stock for it")


LAST_DAY = day(2024, 6, 3)
STEADY = [(day(2024, 4, 15), 20.0), (LAST_DAY, 19.8)]           # as a stock trades once its buyer's price is known
FALLING = [(day(2024, 4, 15), 20.0), (LAST_DAY, 2.0)]


def filing(form, filed, items="", accession="0001-24-000001"):
    return delisted.Filing(form, filed, items, accession)


class TestHowItEnded(unittest.TestCase):

    def ended(self, filings, notices=(), daily=STEADY):
        return delisted.ending(list(filings), list(notices), daily, LAST_DAY)

    def test_from_its_8_ks(self):
        self.assertEqual(self.ended([filing("8-K", day(2024, 9, 1), "1.03,3.03,5.01")]), "bankrupt", "a bankruptcy's plan changes control too")
        self.assertEqual(self.ended([filing("8-K", day(2024, 5, 30), "2.01,3.01,5.01,9.01")]), "bought")
        self.assertEqual(self.ended([filing("8-K", day(2024, 5, 30), "3.01,9.01")]), "other")
        self.assertEqual(self.ended([filing("8-K", day(2020, 1, 1), "1.03")]), "other", "a bankruptcy years before")

    def test_from_the_exchanges_notice(self):
        exchanged, dropped = delisted.Notice(day(2024, 6, 4), "12d2-2(a)(3)"), delisted.Notice(day(2024, 6, 20), "12d2-2(b)")
        self.assertEqual(self.ended([], [exchanged]), "bought", "a foreign company, with no 8-Ks")
        self.assertEqual(self.ended([], [dropped]), "other")
        self.assertEqual(self.ended([filing("DEFM14A", day(2024, 3, 1))], [dropped]), "other", "its merger failed")
        self.assertEqual(self.ended([], [dropped, exchanged]), "bought", "the one nearest the last day")
        self.assertEqual(self.ended([], [delisted.Notice(day(2021, 6, 4), "12d2-2(a)(3)")]), "other", "one of years before")

    def test_from_the_papers_of_a_merger_and_a_steady_price(self):
        for form in ("DEFM14A", "SC 14D9/A", "SC 13E3", "425"):
            self.assertEqual(self.ended([filing(form, day(2024, 3, 1))]), "bought", form)
        self.assertEqual(self.ended([filing("DEFM14A", day(2024, 3, 1))], daily=FALLING), "other", "the merger failed")
        self.assertEqual(self.ended([filing("DEF 14A", day(2024, 3, 1))]), "other", "an ordinary annual meeting")

    def test_a_company_that_only_changed_its_ticker(self):
        went_on = [filing("8-K", day(2024, 6, 3), "5.03,9.01"), filing("10-Q", day(2025, 5, 1))]
        self.assertEqual(self.ended(went_on), "renamed")
        self.assertEqual(self.ended(went_on[:1]), "other", "it stopped reporting")
        self.assertEqual(self.ended(went_on + [filing("8-K", day(2024, 5, 1), "3.01")]), "other", "its exchange dropped it")
        self.assertEqual(self.ended(went_on + [filing("25", day(2024, 6, 1))]), "other", "it left its exchange")
        self.assertEqual(self.ended([filing("20-F", day(2025, 5, 1))]), "other", "a foreign company has no 8-Ks to say it left")

    def test_what_a_holder_had(self):
        self.assertEqual([delisted.value_at_end(how, 20.0) for how in ("bankrupt", "bought", "renamed", "other")], [0.0, 20.0, 20.0, 14.0])


class TestTheExchangesNotice(unittest.TestCase):

    def notice(self, security, rule="17 CFR 240.12d2-2(a)(3)"):
        xml = ("<notificationOfRemoval><descriptionClassSecurity>%s</descriptionClassSecurity>\n<ruleProvision>%s</ruleProvision>"
               "</notificationOfRemoval>" % (security, rule))
        return delisted.notice_of(filing("25-NSE", day(2024, 6, 4)), xml)

    def test_its_rule(self):
        self.assertEqual(self.notice("Common Stock"), delisted.Notice(day(2024, 6, 4), "12d2-2(a)(3)"))
        self.assertEqual(self.notice("Common Stock", "17 CFR 240.12d2-2(b)").rule, "12d2-2(b)")
        self.assertIsNone(delisted.notice_of(filing("25-NSE", day(2024, 6, 4)), "<html>nothing of the kind</html>"))

    def test_a_notice_the_sec_hasnt_is_passed_over_but_not_one_the_network_failed_for(self):
        filings = [filing("25-NSE", day(2024, 6, 4))]
        for kind, raises in ((None, False), (lisp_core.NETWORK, True)):
            problem = mock.Mock(side_effect=lisp_core.lisp_error_of_kind("no such page", kind))
            with mock.patch.object(lisp_sec_filings, "sec_download", problem):
                if raises:
                    self.assertRaises(lisp_core.LispError, delisted.notices_of, "creds", 1, filings, day(2018, 1, 1), "test")
                else:
                    self.assertEqual(delisted.notices_of("creds", 1, filings, day(2018, 1, 1), "test"), [])

    def test_only_those_of_common_shares_count(self):
        for security in ("Class A Common Stock; Warrants, each whole warrant", "American Depositary Shares, each representing two Ordinary Shares",
                         "Common units representing limited partner interests", "Common Stock and Preferred Stock Purchase Rights"):
            self.assertIsNotNone(self.notice(security), security)
        for security in ("6 1/2% Series D Cumulative Convertible Preferred Stock", "Warrants exercisable for one Ordinary Share",
                         "5.00% Notes due 2026", "Rights, Units"):
            self.assertIsNone(self.notice(security), security)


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
        self.price_ends = {}                        # {symbol: the last day its prices were asked for}
        fakes = ((delisted, "profile", lambda creds, cik, who: self.asked_for_profiles.append(cik) or self.profiles.get(cik)),
                 (delisted, "prices_of", self.prices_until),
                 (delisted, "submissions", self.submissions),
                 (lisp_sec_filings, "sec_download", self.notice),
                 (delisted, "from_the_sec", lambda creds, cik, who: self.covers.get(cik)),
                 (lisp_cloud_database, "database_from", lambda creds, who: "cloud"),
                 (lisp_cloud_database, "run", lambda database, sql: [("Software", "Computer Software")] if "stock_profiles" in sql else [("NOW",)]),
                 (lisp_sec, "sec_download", lambda url, creds, who: {"data": [[4, "NOW INC", "NOW", "NYSE"]]}),
                 (lisp_sec, "report_filing_days", lambda creds, first, last, who: self.filings))
        for target, name, fake in fakes:
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def prices_until(self, creds, symbol, start, end, who):
        self.price_ends[symbol] = end
        return [(when, close) for when, close in self.prices.get(symbol, []) if when <= end]

    def submissions(self, creds, cik, who):
        """The SEC's list of filings: 1 was bought, by its exchange's notice; 2's 8-K says it is bankrupt, and 5's that its control changed."""
        form, filed, items = {1: ("25-NSE", "2024-06-20", ""), 2: ("8-K", "2024-01-10", "1.03"),
                              5: ("8-K", "2020-03-05", "2.01,5.01")}.get(cik, ("8-K", "2024-01-10", ""))
        return {"sic": "7372" if cik == 1 else "6022",
                "filings": {"recent": {"form": [form], "filingDate": [filed], "items": [items], "accessionNumber": ["0001-24-000007"]}}}

    def notice(self, url, creds, cache_hours, who):
        self.assertEqual(url, "https://www.sec.gov/Archives/edgar/data/1/000124000007/primary_doc.xml")
        return (b"<descriptionClassSecurity>Common Stock</descriptionClassSecurity>"
                b"<ruleProvision>17 CFR 240.12d2-2(a)(3)</ruleProvision>")

    def test_prices_go_on_to_the_exchanges_notice(self):
        # 1's last report was on November 1, 2023, so its prices would have stopped on May 2, seven weeks before it was bought
        self.prices["ONE"].append((day(2024, 6, 18), 30.0))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "prices.db")
            self.run_lisp('(delisted-stocks-update "creds" "%s")' % path)
            connection = sqlite3.connect(path)
            stock = connection.execute("SELECT last_day, ended, value_at_end FROM delisted_stocks WHERE ticker = 'ONE'").fetchone()
            connection.close()
        self.assertEqual(self.price_ends["ONE"], day(2024, 6, 20))
        self.assertEqual(self.price_ends["TWO"], day(2023, 11, 1) + delisted.PRICES_AFTER_LAST_REPORT)
        self.assertEqual(stock, ("2024-06-18", "bought", 30.0))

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
