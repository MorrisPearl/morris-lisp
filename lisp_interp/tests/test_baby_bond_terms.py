"""lisp_baby_bond_terms.py: a baby bond's calls, maturity, interest days, and deferral, read from the words of its
prospectus -- with sentences like those of real prospectuses (American Financial's, Atlanticus's, Associated
Banc-Corp's, Ford's, Oxford Lane's), and a fake SEC (no network) -- and the baby bond screen's use of them
(lib/baby_bonds.lsp)."""

import datetime

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase

import lisp_baby_bond_terms as terms_module
import lisp_sec
import lisp_sec_filings
from lisp_core import LispError


def read(text, due_year=None):
    return terms_module.read_terms(text, due_year)


SUBORDINATED = """The debentures will mature on March 30, 2059.
We will pay interest quarterly in arrears on March 30, June 30, September 30 and December 30 of each year, beginning on June 30, 2019, subject to our right to defer the payment of interest.
We may defer interest payments during one or more deferral periods for up to five consecutive years as described in this prospectus supplement.
On or after March 30, 2024, we may redeem the debentures, in whole at any time or in part from time to time, at their principal amount plus accrued and unpaid interest to, but excluding, the date of redemption.
We may redeem the debentures, in whole, but not in part, at any time prior to March 30, 2024, within 90 days of the occurrence of a “tax event”, at a redemption price equal to their principal amount plus accrued and unpaid interest.
We may redeem the debentures, in whole, but not in part, at any time prior to March 30, 2024, within 90 days of the occurrence of a “rating agency event”, at a redemption price equal to 102% of their principal amount.
"""

STEP_DOWN = """The Notes will mature on January 31, 2029.
Interest on the Notes will accrue from January 30, 2024 and will be paid quarterly in arrears on January 15, April 15, July 15, and October 15 of each year, commencing on April 15, 2024, and at maturity.
On or after January 31, 2026, we may redeem the Notes at a redemption price equal to the prices set forth below per $25.00 principal amount of Notes, plus accrued and unpaid interest on such Notes to, but excluding, the date of redemption:
Period
Amount
On or after January 31, 2026, but prior to January 31, 2027
$ 25.50
On or after January 31, 2027, but prior to January 31, 2028
$ 25.25
On or after January 31, 2028
$ 25.00
Prior to January 31, 2026, the redemption price will be $25.00 per $25.00 principal amount of Notes, plus a “make-whole” premium calculated as described herein, plus accrued and unpaid interest, if any, to, but excluding, the date of redemption.
"""

RESET = """The notes will bear interest from and including February 10, 2023 (the “Issue Date”) to, but excluding, March 1, 2028 (the “Reset Date”) at 6.625% per year.
The notes will mature on March 1, 2033.
Interest on the notes will be payable quarterly in arrears on March 1, June 1, September 1 and December 1 of each year, commencing on June 1, 2023.
We will have the option to redeem the notes (i) in whole or in part on the Reset Date, and on any interest payment date thereafter, (ii) in whole or in part, at any time and from time to time, on or after December 1, 2032 (three months prior to the maturity date), or (iii) in whole, but not in part, upon the occurrence of a Regulatory Capital Treatment Event (as defined herein). The redemption price for any redemption will be equal to 100% of the principal amount of the notes being redeemed, plus accrued and unpaid interest thereon.
"""

NO_PRICE_SAID = """6.20% Notes due June 1, 2059 (the “Notes”) will be issued.
We may choose to redeem your Notes at any time after June 1, 2024.
In such a case you would not be able to reinvest the redemption proceeds in a comparable security.
"""

OTHER_SECURITIES = """The 2028 Notes will mature on February 15, 2028.
The Notes will mature on March 31, 2031.
We may redeem the 2028 Notes in whole or in part at any time on or after February 15, 2025 at 100% of their principal amount.
At any time on or after the optional redemption date, we may redeem the Term Preferred Shares at a redemption price per share equal to the $25 liquidation preference.
The terms of the debt securities may include our ability, if any, to defer interest payments and any related restrictions during any interest deferral period.
We may also have to include in income other amounts, such as contractual PIK interest, and the amortization of deferred financing fees.
The Notes may be redeemed in whole or in part at any time or from time to time at our option on or after March 16, 2024, at 100% of their principal amount.
"""


class TestReading(unittest.TestCase):

    def test_a_call_from_a_date_at_par_event_calls_and_deferral(self):
        terms = read(SUBORDINATED, 2059)
        self.assertEqual(terms.maturity, datetime.date(2059, 3, 30))
        self.assertEqual(terms.frequency, 4)
        self.assertEqual(terms.payment_days, [(3, 30), (6, 30), (9, 30), (12, 30)])
        self.assertEqual(terms.calls, [(datetime.date(2024, 3, 30), 100.0)])
        self.assertEqual(terms.events, ["tax event", "rating agency event"])     # (not calls when the company likes)
        self.assertTrue(terms.deferrable)
        self.assertIsNone(terms.make_whole_until)

    def test_a_table_of_prices_that_step_down_and_a_make_whole_call_before_them(self):
        terms = read(STEP_DOWN, 2029)
        self.assertEqual(terms.maturity, datetime.date(2029, 1, 31))          # (not the day interest accrues from)
        self.assertEqual(terms.payment_days, [(1, 15), (4, 15), (7, 15), (10, 15)])
        self.assertEqual(terms.calls, [(datetime.date(2026, 1, 31), 102.0), (datetime.date(2027, 1, 31), 101.0),
                                       (datetime.date(2028, 1, 31), 100.0)])
        self.assertEqual(terms.make_whole_until, datetime.date(2026, 1, 31))
        self.assertFalse(terms.deferrable)

    def test_a_sentence_of_several_calls_a_named_date_and_the_next_sentences_price(self):
        terms = read(RESET, 2033)
        self.assertEqual(terms.calls, [(datetime.date(2028, 3, 1), 100.0), (datetime.date(2032, 12, 1), 100.0)])
        self.assertEqual(terms.events, ["regulatory capital event"])

    def test_a_call_from_a_date_with_no_price_said_is_at_par_and_says_so(self):
        terms = read(NO_PRICE_SAID, 2059)
        self.assertEqual(terms.calls, [(datetime.date(2024, 6, 1), 100.0)])
        self.assertIn("par assumed", dict(terms.lines)["call"])
        self.assertIsNone(terms.maturity)       # ("Notes" names the notes, not the date: no date is read as Notes)

    def test_other_securities_and_general_words_are_passed_over(self):
        terms = read(OTHER_SECURITIES, 2031)
        self.assertEqual(terms.maturity, datetime.date(2031, 3, 31))
        self.assertEqual(terms.calls, [(datetime.date(2024, 3, 16), 100.0)])
        self.assertFalse(terms.deferrable)

    def test_prices_said_as_percents_dollars_or_par(self):
        self.assertEqual(terms_module.price_in("at 101.000% of the principal amount"), 101.0)
        self.assertEqual(terms_module.price_in("at a price of $25.50 per note"), 102.0)
        self.assertEqual(terms_module.price_in("at their principal amount"), 100.0)
        self.assertEqual(terms_module.price_in("redeemed at par"), 100.0)
        self.assertIsNone(terms_module.price_in("in whole or in part"))       # ("part" isn't "par")
        self.assertIsNone(terms_module.price_in("a premium of $43.20 per share"))       # (more than any call)

    def test_sentences_are_not_split_inside_numbers(self):
        self.assertEqual(terms_module.sentences("It pays 9.25% a year. It costs $25.50 a note."),
                         ["It pays 9.25% a year.", "It costs $25.50 a note."])


class TestFirstCall(unittest.TestCase):

    def terms(self, calls, make_whole_until=None):
        terms = terms_module.Terms()
        terms.calls, terms.make_whole_until = calls, make_whole_until
        return terms

    def test_the_first_call_after_the_make_whole_at_the_price_then(self):
        steps = [(datetime.date(2026, 1, 31), 102.0), (datetime.date(2027, 1, 31), 101.0),
                 (datetime.date(2028, 1, 31), 100.0)]
        before = datetime.date(2025, 6, 1)
        self.assertEqual(terms_module.first_call(self.terms(steps, datetime.date(2026, 1, 31)), before),
                         (datetime.date(2026, 1, 31), 102.0))
        self.assertEqual(terms_module.first_call(self.terms(steps), datetime.date(2026, 12, 10)),
                         (datetime.date(2026, 12, 10), 102.0))     # (callable now, at the price of now)
        self.assertEqual(terms_module.first_call(self.terms(steps), datetime.date(2027, 6, 1)),
                         (datetime.date(2027, 6, 1), 101.0))
        self.assertIsNone(terms_module.first_call(self.terms([]), before))

    def test_a_call_from_the_start(self):
        today = datetime.date(2026, 12, 10)
        self.assertEqual(terms_module.first_call(self.terms([(None, 100.0)]), today), (today, 100.0))


class TestFinding(LispTestCase):

    def setUp(self):
        super().setUp()
        self.asked = []

        def fake_sec_download(url, credentials_path, who):
            self.asked.append(url)
            if "company_tickers_exchange" in url:
                return {"fields": ["cik", "name", "ticker", "exchange"],
                        "data": [[1042046, "AMERICAN FINANCIAL GROUP INC", "AFGB", "NYSE"],
                                 [37996, "FORD MOTOR CO", "F-PB", "NYSE"],
                                 [111, "Trinity Capital Inc.", "TRIN", "Nasdaq"]]}
            hits = [{"_id": "0001-24-000002:later_424b5.htm",
                     "_source": {"file_type": "424B5", "file_date": "2024-01-02", "ciks": ["0001042046"],
                                 "display_names": ["AMERICAN FINANCIAL GROUP INC (AFG, AFGB)"]}},
                    {"_id": "0001-19-000001:first_424b5.htm",
                     "_source": {"file_type": "424B5", "file_date": "2019-03-12", "ciks": ["0001042046"],
                                 "display_names": ["AMERICAN FINANCIAL GROUP INC (AFG, AFGB)"]}},
                    {"_id": "0001-19-000001:fees.htm",
                     "_source": {"file_type": "EX-FILING FEES", "file_date": "2019-01-01", "ciks": ["0001042046"],
                                 "display_names": ["AMERICAN FINANCIAL GROUP INC (AFG, AFGB)"]}}]
            return {"hits": {"hits": hits}}

        patcher = mock.patch.object(lisp_sec, "sec_download", fake_sec_download)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch.object(lisp_sec_filings, "sec_download",
                                    lambda url, creds, hours, who: SUBORDINATED.replace("\n", "<p>\n").encode())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_issuers_earliest_prospectus_is_found_by_the_bonds_ticker(self):
        note = terms_module.note_from_name("American Financial Group, Inc. 5.875% Subordinated Debentures due 2059",
                                           "AFGB")
        self.assertEqual(note.issuer, "American Financial Group, Inc.")
        self.assertEqual(note.title, "5.875% Subordinated Debentures due 2059")
        url = terms_module.find_prospectus("creds.json", note, "test")
        self.assertEqual(url, "https://www.sec.gov/Archives/edgar/data/1042046/000119000001/first_424b5.htm")
        search = [u for u in self.asked if "efts" in u][0]
        self.assertIn("ciks=0001042046", search)
        self.assertIn("%225.875%25%20Subordinated%20Debentures%20due%202059%22", search)

    def test_a_bond_listed_as_a_preferred_class_is_found_under_the_secs_spelling(self):
        self.assertEqual(terms_module.sec_ticker("F/PRB"), "F-PB")
        note = terms_module.note_from_name("Ford Motor Company 6.20% Notes due June 1, 2059", "F/PRB")
        self.assertEqual(terms_module.issuer_cik("creds.json", note, "test"), 37996)

    def test_baby_bond_terms_gives_what_it_read_and_the_lines(self):
        self.run_lisp('(define t (baby-bond-terms "creds.json" '
                      '"American Financial Group, Inc. 5.875% Subordinated Debentures due 2059" "AFGB"))')
        self.assertEqual(self.show('(hash-table-ref t "maturity")'), "2059-03-30")
        self.assertEqual(self.show('(hash-table-ref t "calls")'), "((2024-03-30 100.0))")
        self.assertEqual(self.show('(hash-table-ref t "event calls")'), '("tax event" "rating agency event")')
        self.assertEqual(self.run_lisp('(hash-table-ref t "interest deferrable")'), 1)
        self.assertEqual(self.run_lisp('(car (cdr (hash-table-ref t "first call")))'), 100.0)
        self.assertIn("call", self.show('(map car (hash-table-ref t "lines"))'))

    def test_a_name_without_a_coupon_is_an_error(self):
        with self.assertRaises(LispError):
            self.run_lisp('(baby-bond-terms "creds.json" "Brighthouse Financial, Inc. - Junior Subordinated Debentures due 2058")')


class TestScreenCallPrice(LispTestCase):

    def test_a_call_above_par_pays_back_its_price(self):
        self.run_lisp('(load "yield_curves.lsp") (load "baby_bonds.lsp")')
        # a 9.25% note at $26, paying quarterly from January 15, 2027, callable on April 15, 2027
        common = ("(baby-bond-measures 26 0.0925 (date 2029 1 31) 4 (date 2027 1 15) (date 2027 1 1) (date 2026 12 10)"
                  " (curve-forward-rates (make-table \"years\" (vector 1 30) \"zero\" (vector 0.04 0.04)) :months 840)"
                  " :call-date (date 2027 4 15)")
        at_par = self.run_lisp("(baby-bond-yields-if-called %s))" % common)
        at_premium = self.run_lisp("(baby-bond-yields-if-called %s :call-price 25.5))" % common)
        self.assertGreater(at_premium, at_par)          # (paid $25.50, not $25, the call yields more)
        above_price = self.run_lisp("(baby-bond-yields-if-called (baby-bond-measures 25.4 0.0925 (date 2029 1 31) 4 "
                                    "(date 2027 1 15) (date 2027 1 1) (date 2026 12 10) (curve-forward-rates "
                                    "(make-table \"years\" (vector 1 30) \"zero\" (vector 0.04 0.04)) :months 840) "
                                    ":call-date (date 2027 4 15) :call-price 25.5))")
        self.assertTrue(math.isnan(above_price))        # (priced under its call price: no call is the worse case)


if __name__ == "__main__":
    unittest.main()
