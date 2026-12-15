"""Financial Modeling Prep (lisp_fmp.py): fmp-dividends, dividend-history, fmp-prices, fmp-earnings, fmp-price-target, fmp-profile, and the
total debt compare-companies uses -- with a fake FMP, no network."""

import datetime
import json
import os
import shutil
import tempfile
import urllib.parse

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_alpha_vantage
import lisp_fmp
from lisp_core import LispError

KEY = "THE-KEY"

ANSWERS = {
    "/stable/dividends": [
        {"symbol": "BRK-B", "date": "2026-08-25", "recordDate": "2026-08-25", "paymentDate": "2026-09-08", "declarationDate": "2026-07-15",
         "adjDividend": 1.3, "dividend": 1.3},
        {"symbol": "BRK-B", "date": "2026-11-24", "recordDate": "2026-11-24", "paymentDate": "", "declarationDate": "2026-10-13",
         "adjDividend": 1.34, "dividend": 1.34}],
    "/stable/historical-price-eod/full": [
        {"symbol": "X", "date": "2026-12-14", "open": 49.6, "high": 49.62, "low": 47.63, "close": 48.58, "volume": 2415726},
        {"symbol": "X", "date": "2026-12-11", "open": 50.49, "high": 51.29, "low": 49.02, "close": 49.04, "volume": 1789580}],
    "/stable/earnings": [
        {"symbol": "X", "date": "2027-02-18", "epsActual": None, "epsEstimated": 0.65, "revenueActual": None, "revenueEstimated": 2.36e9},
        {"symbol": "X", "date": "2026-10-28", "epsActual": 1.21, "epsEstimated": 1.23, "revenueActual": 2.30e9, "revenueEstimated": 2.33e9}],
    "/stable/price-target-consensus": [{"symbol": "X", "targetHigh": 103, "targetLow": 47, "targetConsensus": 72, "targetMedian": 69.5}],
    "/stable/price-target-summary": [{"symbol": "X", "lastMonthCount": 0, "lastMonthAvgPriceTarget": 0, "lastQuarterCount": 9,
                                      "lastQuarterAvgPriceTarget": 70.33, "lastYearCount": 27, "lastYearAvgPriceTarget": 85.63}],
    "/stable/profile": [{"symbol": "X", "companyName": "X Corp.", "sector": "Consumer Defensive", "industry": "Grocery Stores",
                         "exchange": "NASDAQ", "country": "US", "ipoDate": "2013-08-01", "fullTimeEmployees": "36000",
                         "website": "https://x.example", "description": "Sells groceries."}],
    "/stable/balance-sheet-statement": [
        {"symbol": "X", "date": "2026-09-30", "reportedCurrency": "USD", "totalDebt": 165e9, "capitalLeaseObligations": 2e9},
        {"symbol": "X", "date": "2026-06-30", "reportedCurrency": "USD", "totalDebt": 160e9}],
}


class FmpTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        self.credentials = os.path.join(folder, "credentials.json")
        self.use_credentials({"fmp_api_key": KEY})
        self.asked = []
        self.answers = dict(ANSWERS)
        patcher = mock.patch.object(lisp_fmp.lisp_http, "download", self.download)
        patcher.start()
        self.addCleanup(patcher.stop)

    def use_credentials(self, entries):
        with open(self.credentials, "w") as f:
            json.dump(entries, f)
        self.env[lisp_core.Symbol("creds")] = lisp_core.LispString(self.credentials)

    def download(self, url, cache_hours, headers, name, shown_url=None, check=None, wait=None):
        address = urllib.parse.urlparse(url)
        self.asked.append((address.path, dict(urllib.parse.parse_qsl(address.query)), shown_url))
        answer = self.answers.get(address.path)
        if answer == "refused":
            raise LispError("%s: %s returned HTTP 402 Payment Required" % (name, shown_url))
        data = json.dumps(answer if answer is not None else {"Error Message": "Invalid API KEY %s." % KEY}).encode()
        if check:
            check(data)
        return data


class TestTheBuiltins(FmpTestCase):

    def test_dividends_are_a_table_oldest_first_as_alpha_vantages_are(self):
        self.run_lisp('(define d (fmp-dividends creds "BRK/B"))')
        self.assertShows("(table-column-names d)", '("ex-date" "declaration-date" "record-date" "payment-date" "amount")')
        self.assertShows('(table-column d "ex-date")', "#(2026-08-25 2026-11-24)")
        self.assertShows('(table-column d "payment-date")', "#(2026-09-08 ())")              # ("" is missing)
        self.assertShows('(table-column d "amount")', "#(1.3 1.34)")
        path, parameters, shown = self.asked[0]
        self.assertEqual((path, parameters["symbol"], parameters["apikey"]), ("/stable/dividends", "BRK-B", KEY))
        self.assertNotIn(KEY, shown)

    def test_dividend_history_is_fmps_with_its_key_and_alpha_vantages_without(self):
        self.run_lisp('(define d (dividend-history creds "X"))')
        self.assertShows("(table-row-count d)", "2")
        self.use_credentials({"alpha_vantage_api_key": "AV"})
        with mock.patch.object(lisp_alpha_vantage, "alpha_vantage_dividends", lambda creds, symbol: "from Alpha Vantage"):
            self.assertEqual(lisp_fmp.dividend_history(self.credentials, "X"), "from Alpha Vantage")

    def test_prices_of_the_last_year_or_the_days_asked(self):
        self.run_lisp('(define p (fmp-prices creds "X"))')
        self.assertShows("(table-column-names p)", '("date" "open" "high" "low" "close" "volume")')
        self.assertShows('(table-column p "close")', "#(49.04 48.58)")                        # (oldest first)
        _, parameters, _ = self.asked[0]
        self.assertEqual(datetime.date.fromisoformat(parameters["to"]) - datetime.date.fromisoformat(parameters["from"]),
                         datetime.timedelta(days=lisp_fmp.DAYS_OF_PRICES))
        self.run_lisp('(fmp-prices creds "X" :from (date 2026 1 2) :to "2026-03-31")')
        _, parameters, _ = self.asked[1]
        self.assertEqual((parameters["from"], parameters["to"]), ("2026-01-02", "2026-03-31"))
        self.assertLispError('(fmp-prices creds "X" :from "soon")', "should be a date or YYYY-MM-DD text")

    def test_earnings_reports_past_and_to_come(self):
        self.run_lisp('(define e (fmp-earnings creds "X"))')
        self.assertShows("(table-column-names e)", '("date" "eps-actual" "eps-estimated" "revenue-actual" "revenue-estimated")')
        self.assertShows('(table-column e "date")', "#(2026-10-28 2027-02-18)")
        self.assertShows('(table-column e "eps-actual")', "#(1.21 nan)")                     # (a report to come)

    def test_price_target_and_profile_are_hash_tables(self):
        self.run_lisp('(define t (fmp-price-target creds "X"))')
        self.assertShows('(hash-table-ref t "consensus")', "72")
        self.assertShows('(hash-table-ref t "median")', "69.5")
        self.assertShows('(hash-table-ref t "recent")', "70.33")
        self.assertShows('(hash-table-ref t "recent count")', "9")
        self.assertShows('(hash-table-ref t "recent from")', '"last quarter"')
        self.run_lisp('(define p (fmp-profile creds "X"))')
        self.assertShows('(hash-table-ref p "industry")', '"Grocery Stores"')
        self.assertShows('(hash-table-ref p "sector")', '"Consumer Defensive"')
        self.answers["/stable/profile"] = []
        self.assertLispError('(fmp-profile creds "NOPE")', "FMP has no company NOPE")

    def test_what_fmp_wont_answer_says_why_without_the_key(self):
        self.answers["/stable/earnings"] = "refused"
        self.assertLispError('(fmp-earnings creds "TINY")', "FMP's plan doesn't cover TINY (/stable/earnings)")
        del self.answers["/stable/dividends"]
        with self.assertRaises(LispError) as raised:
            self.run_lisp('(fmp-dividends creds "X")')
        self.assertIn("FMP says: Invalid API KEY ...", str(raised.exception))
        self.assertNotIn(KEY, str(raised.exception))

    def test_it_needs_its_key_in_the_credentials_file(self):
        self.use_credentials({"fred_api_key": "x"})
        self.assertLispError('(fmp-dividends creds "X")', 'no "fmp_api_key" entry')


class TestTotalDebt(FmpTestCase):

    def test_the_balance_sheet_of_the_same_quarter_in_dollars(self):
        debt = lisp_fmp.total_debt_at
        self.assertEqual(debt(self.credentials, "F", datetime.date(2026, 9, 30), 7, "who"), 163e9)
        self.assertEqual(debt(self.credentials, "F", datetime.date(2026, 7, 2), 7, "who"), 160e9)
        self.assertIsNone(debt(self.credentials, "F", datetime.date(2025, 12, 31), 7, "who"), "no balance sheet of that quarter")
        self.answers["/stable/balance-sheet-statement"] = [{"date": "2026-09-30", "reportedCurrency": "TWD", "totalDebt": 1e12}]
        self.assertIsNone(debt(self.credentials, "TSM", datetime.date(2026, 9, 30), 7, "who"), "not in dollars")
        self.answers["/stable/balance-sheet-statement"] = "refused"
        self.assertIsNone(debt(self.credentials, "TINY", datetime.date(2026, 9, 30), 7, "who"), "the plan doesn't cover it")
        self.use_credentials({})
        self.assertIsNone(debt(self.credentials, "F", datetime.date(2026, 9, 30), 7, "who"), "no key")
        self.assertIsNone(debt("no-such-file.json", "F", datetime.date(2026, 9, 30), 7, "who"), "no credentials file")


if __name__ == "__main__":
    unittest.main()
