"""The stocks that no longer trade (lisp_delisted_stocks.py), as the monthly job on Cloudflare finds them, with FMP, the SEC and the database made up --
no network."""

import datetime
import os
import sqlite3
import tempfile

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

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
            with mock.patch.object(lisp_sec_filings, "sec_download", problem), mock.patch.object(delisted.time, "sleep"):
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

    def test_a_security_without_a_ticker(self):
        none = "<tr><td>Title of 12(b) Security</td><td>Notes due 2030</td></tr><tr><td>No Trading Symbol Flag</td><td>true</td></tr>"
        self.assertIsNone(delisted.cover_field(delisted.cover_text(none), "Trading Symbol"))
        self.assertEqual(delisted.cover_field(delisted.cover_text(none + "<tr><td>Trading Symbol</td><td>CELG</td></tr>"), "Trading Symbol"), "CELG")

    def test_industries_by_sic_code_and_by_its_first_two_digits(self):
        found = delisted.industry_of_sic([("2834", "Drug"), ("2834", "Drug"), ("2836", "Biotechnology")])
        self.assertEqual((found["2834"], found["2836"], found["28"]), ("Drug", "Biotechnology", "Drug"))


TODAY = day(2024, 7, 20)
SCHEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cloudflare", "schwab-updater", "schema.sql")


class TestTheMonthlyJob(unittest.TestCase):
    """Four companies filed reports and aren't listed now: 1 was bought, 2 went bankrupt, 3 never traded on an exchange, and 5, which FMP has no
    profile of, was bought, as its SEC filings say (its ticker from its report's cover, and its industry from its SIC code, which is 1's). 4 is
    listed now."""

    def setUp(self):
        self.profiles = {1: {"symbol": "ONE", "companyName": "ONE INC", "exchange": "NASDAQ", "isActivelyTrading": False, "industry": "Software"},
                         2: {"symbol": "TWO", "companyName": "TWO INC", "exchange": "NYSE", "isActivelyTrading": False, "industry": "Software"},
                         3: {"symbol": "THREE", "exchange": "OTC", "isActivelyTrading": False, "industry": "Software"}}
        self.prices = {"ONE": [(day(2024, 1, 2), 10.0), (day(2024, 1, 5), 12.0)], "TWO": [(day(2024, 1, 2), 5.0), (day(2024, 1, 9), 4.0)],
                       "FIVE": [(day(2020, 3, 2), 50.0)]}
        self.reports = {1: [day(2023, 11, 1)], 2: [day(2023, 11, 1)], 3: [day(2023, 11, 1)], 4: [day(2023, 11, 1)], 5: [day(2019, 11, 1)]}
        self.covers = {5: {"symbol": "FIVE", "companyName": "FIVE INC", "exchange": "NYSE", "sic": "7372", "isActivelyTrading": False}}
        self.filings = {1: ("25-NSE", "2024-06-20", ""), 2: ("8-K", "2024-01-10", "1.03"), 5: ("8-K", "2020-03-05", "2.01,5.01")}
        self.asked_for_profiles = []
        self.price_ends = {}                        # {symbol: the last day its prices were asked for}
        self.path = os.path.join(self.enterContext(tempfile.TemporaryDirectory()), "history.db")
        self.database = sqlite3.connect(self.path)
        self.addCleanup(self.database.close)
        with open(SCHEMA) as schema:
            self.database.executescript(schema.read())
        self.database.executescript("""INSERT INTO ticker_industry VALUES ('NOW', 'Computer Software');
                                       INSERT INTO stock_profiles (ticker, industry) VALUES ('NOW', 'Software');
                                       INSERT INTO weekly_prices VALUES ('NOW', '2024-07-08', 7.0)""")
        fakes = ((delisted, "profile", lambda creds, cik, who: self.asked_for_profiles.append(cik) or self.profiles.get(cik)),
                 (delisted, "prices_of", self.prices_until),
                 (delisted, "submissions", self.submissions),
                 (delisted, "sec_page", self.notice),
                 (delisted, "from_the_sec", lambda creds, cik, who: self.covers.get(cik)),
                 (delisted, "today", lambda: TODAY),
                 (lisp_sec, "sec_download", lambda url, creds, who: {"data": [[4, "NOW INC", "NOW", "NYSE"]]}),
                 (lisp_sec, "report_filing_days", lambda creds, first, last, who: self.reports))
        for target, name, fake in fakes:
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def prices_until(self, creds, symbol, start, end, who):
        self.price_ends[symbol] = end
        return [(when, close) for when, close in self.prices.get(symbol, []) if when <= end]

    def submissions(self, creds, cik, who):
        """The SEC's list of filings: 1 was bought, by its exchange's notice; 2's 8-K says it is bankrupt, and 5's that its control changed."""
        form, filed, items = self.filings.get(cik, ("8-K", "2024-01-10", ""))
        return {"sic": "7372" if cik == 1 else "6022",
                "filings": {"recent": {"form": [form], "filingDate": [filed], "items": [items], "accessionNumber": ["0001-24-000007"]}}}

    def notice(self, url, creds, who):
        self.assertEqual(url, "https://www.sec.gov/Archives/edgar/data/1/000124000007/primary_doc.xml")
        return ("<descriptionClassSecurity>Common Stock</descriptionClassSecurity>"
                "<ruleProvision>17 CFR 240.12d2-2(a)(3)</ruleProvision>")

    def run_job(self):
        """A run of the job: its parts, saved as the Worker saves them (delisted-stocks.js). Returns {cik: note} of what it sent."""
        self.asked_for_profiles.clear()
        sent = {}
        for part in delisted.new_parts("creds", self.path, "test"):
            sent.update({cik: note for cik, note in part["asked"]})
            marks = [(cik,) for cik, _ in part["asked"]]
            self.database.executemany("DELETE FROM weekly_prices WHERE ticker IN (SELECT ticker FROM delisted_stocks WHERE cik = ?)", marks)
            self.database.executemany("DELETE FROM delisted_stocks WHERE cik = ?", marks)
            self.database.executemany("INSERT OR REPLACE INTO delisted_asked VALUES (?, ?)", part["asked"])
            self.database.executemany("INSERT OR REPLACE INTO delisted_stocks VALUES (%s)" % ",".join("?" * len(delisted.STOCK_COLUMNS)), part["stocks"])
            self.database.executemany("INSERT OR REPLACE INTO weekly_prices VALUES (?, ?, ?)", part["prices"])
            self.database.commit()
        return sent

    def rows(self, sql):
        return self.database.execute(sql).fetchall()

    def test_the_stocks_their_prices_and_how_they_ended(self):
        notes = {1: "kept: bought", 2: "kept: bankrupt", 3: "not on an exchange: OTC", 5: "kept from the SEC: bought"}
        self.assertEqual(self.run_job(), notes)
        self.assertEqual(self.asked_for_profiles, [1, 2, 3, 5], "not the company listed now")
        self.assertEqual(self.rows("SELECT ticker, cik, industry, fmp_industry, last_day, last_close, ended, value_at_end, sic FROM delisted_stocks ORDER BY cik"),
                         [("ONE", 1, "Computer Software", "Software", "2024-01-05", 12.0, "bought", 12.0, "7372"),
                          ("TWO", 2, "Computer Software", "Software", "2024-01-09", 4.0, "bankrupt", 0.0, "6022"),
                          ("FIVE", 5, "Computer Software", "SIC 6022", "2020-03-02", 50.0, "bought", 50.0, "6022")])
        self.assertEqual(self.rows("SELECT ticker, period, close FROM weekly_prices WHERE ticker != 'NOW' ORDER BY ticker, period"),
                         [("FIVE", "2020-03-02", 50.0), ("ONE", "2024-01-01", 12.0), ("TWO", "2024-01-01", 5.0), ("TWO", "2024-01-08", 4.0)])

    def test_another_month_asks_only_what_may_have_changed_and_sends_only_what_has(self):
        self.profiles[3]["isActivelyTrading"] = True
        self.run_job()
        self.assertEqual(self.run_job(), {}, "nothing has changed")
        self.assertEqual(self.asked_for_profiles, [1, 2, 3], "those that stopped in the last year, and the one that still traded; not 5")
        self.profiles[3] = dict(self.profiles[3], isActivelyTrading=False, exchange="NYSE")          # it has stopped since
        self.prices["THREE"], self.reports[3] = [(day(2024, 7, 1), 3.0)], [day(2024, 5, 1)]
        self.filings[2] = ("8-K", "2024-07-10", "5.01")                                             # the bankrupt one was bought
        self.assertEqual(self.run_job(), {2: "kept: bought", 3: "kept: other"})
        self.assertEqual(self.rows("SELECT ticker, ended FROM delisted_stocks ORDER BY cik"),
                         [("ONE", "bought"), ("TWO", "bought"), ("THREE", "other"), ("FIVE", "bought")])

    def test_a_stock_found_before_goes_only_if_it_trades_after_all(self):
        self.run_job()
        self.profiles[1] = dict(self.profiles[1], isActivelyTrading=True)
        self.prices["TWO"] = []                                                     # (FMP has lost them)
        self.assertEqual(self.run_job(), {1: "it still trades"})
        self.assertEqual(self.rows("SELECT ticker FROM delisted_stocks ORDER BY cik"), [("TWO",), ("FIVE",)])

    def test_a_stock_with_no_profile_and_a_price_of_this_month_still_trades(self):
        self.prices["FIVE"], self.reports[5] = [(day(2024, 7, 18), 50.0)], [day(2024, 5, 1)]
        self.assertEqual(self.run_job()[5], "it still trades")

    def test_a_ticker_that_another_stock_has_now(self):
        self.database.executescript("""INSERT INTO ticker_industry VALUES ('ONE', 'Drug'), ('TWO', 'Drug');
                                       INSERT INTO weekly_prices VALUES ('ONE', '2024-07-08', 99.0), ('TWO', '2024-01-08', 4.0)""")
        self.database.commit()
        sent = self.run_job()
        self.assertEqual((sent[1], sent[2]), ("its ticker is a stock's of today", "kept: bankrupt"), "TWO has no price of the last month: it is the same stock")

    def test_of_two_companies_with_one_ticker_the_later_is_kept(self):
        # ONE's stock went on as that of 6, a company put over it; and 7, a partnership of TWO's, which FMP doesn't know, reports beside it
        self.prices["ONE"] += [(day(2024, 3, 1), 20.0)]
        self.reports.update({1: [day(2023, 8, 1)], 6: [day(2024, 2, 1)], 7: [day(2023, 11, 1)]})
        self.filings[1] = ("8-K", "2023-11-02", "5.01")
        self.prices["ONE"].insert(0, (day(2023, 12, 1), 9.0))
        self.profiles[6] = dict(self.profiles[1], companyName="ONE HOLDINGS")
        self.covers[7] = dict(self.covers[5], symbol="TWO", companyName="TWO PARTNERS")
        kept = "SELECT ticker, cik, last_day FROM delisted_stocks WHERE ticker IN ('ONE', 'TWO') ORDER BY ticker"
        for companies_per_part in (100, 1):             # (both of a ticker in one part, and in two)
            with mock.patch.object(delisted, "COMPANIES_PER_PART", companies_per_part):
                sent = self.run_job()
            self.assertEqual(sent[7], "another company's stock had its ticker later")
            self.assertEqual(self.rows(kept), [("ONE", 6, "2024-03-01"), ("TWO", 2, "2024-01-09")])
            self.assertEqual(self.run_job(), {}, "nothing has changed")
            self.database.execute("DELETE FROM delisted_asked")
            self.database.commit()

    def test_prices_go_on_to_the_exchanges_notice(self):
        # 1's last report was on November 1, 2023, so its prices would have stopped on May 2, seven weeks before it was bought
        self.prices["ONE"].append((day(2024, 6, 18), 30.0))
        self.run_job()
        self.assertEqual(self.price_ends["ONE"], day(2024, 6, 20))
        self.assertEqual(self.price_ends["TWO"], day(2023, 11, 1) + delisted.PRICES_AFTER_LAST_REPORT)
        self.assertEqual(self.rows("SELECT last_day, ended, value_at_end FROM delisted_stocks WHERE ticker = 'ONE'"), [("2024-06-18", "bought", 30.0)])

    def test_prices_stop_at_the_notice_that_the_shares_were_exchanged(self):
        # 1 was bought on November 20, 2023, and another company has had its ticker since; 5's notice comes before a report, so 5 went on
        self.prices["ONE"] = [(day(2023, 11, 17), 40.0), (day(2023, 12, 4), 2700.0), (day(2024, 2, 5), 2286.0)]
        self.filings[1] = ("25-NSE", "2023-11-20", "")
        self.run_job()
        self.assertEqual(self.rows("SELECT last_day, last_close, ended FROM delisted_stocks WHERE ticker = 'ONE'"), [("2023-11-17", 40.0, "bought")])
        self.assertEqual(self.rows("SELECT period, close FROM weekly_prices WHERE ticker = 'ONE'"), [("2023-11-13", 40.0)])
        self.prices["ONE"] = self.prices["ONE"][1:]                                 # (FMP has only the other company's)
        self.assertEqual(self.run_job(), {}, "a stock found before stays")
        self.database.execute("DELETE FROM delisted_asked WHERE cik = 1")           # (to have it looked at afresh)
        self.database.commit()
        self.assertEqual(self.run_job(), {1: "FMP has no prices for it"})
        self.assertEqual(self.rows("SELECT * FROM delisted_stocks WHERE cik = 1") + self.rows("SELECT * FROM weekly_prices WHERE ticker = 'ONE'"), [])

    def test_which_notice_says_that_the_shares_are_no_more(self):
        exchanged, dropped = delisted.Notice(day(2024, 6, 4), "12d2-2(a)(3)"), delisted.Notice(day(2024, 6, 4), "12d2-2(b)")
        self.assertEqual(delisted.end_of_the_shares([exchanged], [day(2024, 5, 1)]), day(2024, 6, 4))
        self.assertIsNone(delisted.end_of_the_shares([exchanged], [day(2024, 5, 1), day(2024, 8, 1)]), "it went on reporting: a blank-check firm's merger")
        self.assertIsNone(delisted.end_of_the_shares([dropped], [day(2024, 5, 1)]), "it may have gone on trading off the exchange")
        self.assertIsNone(delisted.end_of_the_shares([], [day(2024, 5, 1)]))

    def failing_for(self, tickers):
        """prices_of, but the network fails for these."""
        def prices(creds, symbol, start, end, who):
            if symbol in tickers:
                raise lisp_core.lisp_error_of_kind("couldn't reach FMP", lisp_core.NETWORK)
            return self.prices_until(creds, symbol, start, end, who)
        return mock.patch.object(delisted, "prices_of", prices)

    def test_a_company_the_network_failed_for_is_looked_at_again(self):
        with self.failing_for({"TWO"}):
            self.assertNotIn(2, self.run_job())
        self.assertEqual(self.run_job(), {2: "kept: bankrupt"})

    def test_a_network_that_keeps_failing_stops_the_job(self):
        with self.failing_for({"ONE", "TWO"}), mock.patch.object(delisted, "MOST_FAILURES_IN_A_ROW", 2):
            self.assertRaisesRegex(lisp_core.LispError, "couldn't reach FMP", self.run_job)

    def test_a_part_has_no_more_companies_than_it_may(self):
        with mock.patch.object(delisted, "COMPANIES_PER_PART", 3):
            parts = list(delisted.new_parts("creds", self.path, "test"))
        self.assertEqual([[cik for cik, _ in part["asked"]] for part in parts], [[1, 2, 3], [5]])


if __name__ == "__main__":
    unittest.main()
