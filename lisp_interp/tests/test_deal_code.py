"""deal-code (lib/deal_code.lsp): the Lisp code that makes a deal. Each test runs the code that is written for a deal, and the deal that it makes
is to be the same as the deal: everything that save-deal would save of the two is compared."""

from deal_support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, LispTestCase, and the deals the tests make

from test_deal_save import EVERY_KIND, LAST_FIRST


class DealCodeTest(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(require "deal_code.lsp")')

    def saved(self):
        """What save-deal saves of the deal, as name -> text; the prices sorted, and without the order of the names, which the code does not keep."""
        self.run_lisp("(define slots (deal-save--slots deal))")
        slots = {}
        for number in range(self.run_lisp("(length slots)")):
            name = self.show("(car (list-ref slots %d))" % number)
            slots[name] = self.show("(write-to-string (cdr (list-ref slots %d)))" % number)
        del slots["names"]
        slots["prices"] = self.show("(write-to-string (sort (cdr (assoc 'prices slots)) car))")
        return slots

    def check(self, deal):
        """Makes the deal, and then makes it again from its code; returns the code."""
        self.run_lisp(deal)
        code = self.run_lisp("(deal-code deal)")
        before = self.saved()
        self.run_lisp("(define deal #f)")
        self.run_lisp(code)
        self.maxDiff = None
        self.assertEqual(self.saved(), before)
        return code

    def test_a_deal_with_every_kind_of_split_settings_and_prices(self):
        code = self.check(EVERY_KIND)
        for builder in ("sequential", "pro-rata", "pac", "floater-inverse", "premium-discount", "io-po", "average-life"):
            self.assertIn("(deal-%s! deal " % builder, code)

    def test_a_plain_deal_is_written_as_a_person_would(self):
        code = self.check("""(define deal (new-deal "Demo" :first-payment (date 2026 12 25) :collateral '((100000000 6.5 6.0 360))))
                             (deal-sequential! deal "POOL" '(("A" 60000000) ("Z" 40000000 z)))""")
        self.assertEqual(code, '\n'.join(["(define deal",
                                          '  (new-deal "Demo"',
                                          "            :first-payment (date 2026 12 25)",
                                          "            :collateral '((100000000 6.5 6 360))))",
                                          """(deal-sequential! deal "POOL" '(("A" 60000000) ("Z" 40000000 z)))""", ""]))

    def test_an_empty_deal(self):
        self.assertEqual(self.check('(define deal (new-deal "Empty"))'), '(define deal\n  (new-deal "Empty"))\n')

    def test_options_that_are_not_what_a_deal_has_to_begin_with(self):
        self.check("""(define deal (new-deal "Options \\"quoted\\"" :collateral-name "LOANS" :shortfalls #t
                                               :speed (prepayment-speed 'cpr '((5 5 12) (5 20 24) (20 20)))
                                               :collateral '((100000000 6.5 6.0 360 7) (50000000.55 7 6 240))))
                      (deal-sequential! deal "LOANS" '(("A" 100000000) ("B" 50000000.55)) :losses 'pro-rata)
                      (deal-pac! deal "A" "P" "C" 150 250 :losses 'forward)
                      (deal-pro-rata! deal "B" '(("B1" 25000000) ("B2" 25000000.55)) :losses 'reverse)
                      (deal-floater-inverse! deal "B1" "F" "I" :cap 0.085 :index-name "SOFR")
                      (deal-io-po! deal "B2" "IO" "PO" :io-coupon 0.02)
                      (deal-io-po! deal "C" "CIO" "CPO")
                      (deal-pro-rata! deal "CIO" (let ((half (/ (vector-ref (node-balance (get-node deal "CIO")) 0) 2))) (list (list "X" half) (list "Y" half))))""")

    def test_collateral_that_says_what_its_loans_are_like(self):
        code = self.check("""(define deal (new-deal "Loans" :collateral (list (make-collateral-piece :balance 1000000 :wac 6.5 :coupon 6 :wam 350 :age 10
                                                                                 :credit-score 740 :ltv 80)
                                                                              '(2000000 7 6.5 300))))""")
        self.assertIn(":credit-score 740", code)

    def test_an_index_that_changes_from_month_to_month(self):
        self.check("""(define deal (new-deal "Short" :collateral '((1200000 6 5.5 12))))
                      (deal-floater-inverse! deal "POOL" "F" "I" :cap 0.08)
                      (deal-run! deal :index (list->vector (loop for month from 1 to 12 collect (+ 0.03 (* 0.001 month)))))""")

    def test_a_kind_of_split_of_your_own(self):
        code = self.check(LAST_FIRST + """(define deal (new-deal "Own" :collateral '((100000000 6.5 6.0 360))))
            (deal-add-plan! deal "POOL" (make-split-plan :tranches '(("A" 60000000.0) ("B" 40000000.0))
                                                         :split (make-last-first-split :children '("A" "B"))))""")
        self.assertIn("(make-last-first-split :children '(\"A\" \"B\"))", code)

    def test_functions_are_written_as_their_code_unless_they_are_closures(self):
        self.check("""(define deal (new-deal "Functions" :collateral '((100000000 6.5 6.0 360))))
                      (deal-set-index-function! deal (lambda (rates) (vector-add rates 0.001)))""")
        self.run_lisp("""(define (adding spread) (lambda (rates) (vector-add rates spread)))
                         (deal-set-index-function! deal (adding 0.002))""")
        self.assertIn("; The deal has a function that can't be written as code: give it again, with deal-set-index-function!.",
                      self.run_lisp("(deal-code deal)"))

    def test_an_oas_is_a_comment_since_the_paths_have_to_be_run_first(self):
        self.run_lisp("""(define deal (new-deal "OAS" :collateral '((100000000 6.5 6.0 360))))
                         (node-priced-by-set! (get-node deal "POOL") 'oas) (node-oas-set! (get-node deal "POOL") 50)""")
        self.assertIn('; After (deal-run-paths! deal): (deal-set-oas! deal "POOL" 50)', self.run_lisp("(deal-code deal)"))


if __name__ == "__main__":
    unittest.main()
