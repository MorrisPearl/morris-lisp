"""lib/filter_builder.lsp: a form in a notebook for making a function that chooses rows of a table, one clause (column,
test, number) at a time. The widgets are worked here as the user works them in the browser: by changing their values and
clicking their buttons."""

import unittest

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

try:
    import ipywidgets
except ImportError:
    ipywidgets = None

STOCKS = """(define stocks
  (make-table "ticker" (vector "A" "B" "C" "D")
              "market cap ($M)" #(100 600 900 5000)
              "value rank" (vector 90 85 40 95)
              "price" (vector 1.5 2.5 (/ 0.0 1) 4.0)))"""


@unittest.skipIf(ipywidgets is None, "ipywidgets is needed")
class FilterBuilderTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "filter_builder.lsp")')
        self.run_lisp(STOCKS)
        self.run_lisp('(define builder (filter-builder stocks :name "good-and-cheap"))')
        self.form = self.run_lisp("builder")

    def part(self, name):
        return self.run_lisp("(filter-builder--state-%s (widget-tag builder))" % name)

    def add(self, column, test, number):
        """Choose a clause as the user does, and press Add clause."""
        self.part("column-menu").value = column
        self.part("test-switch").value = test
        self.part("number-box").value = number
        self.form.children[1].children[3].click()

    def make(self):
        self.form.children[5].children[1].click()

    def tickers(self, expression):
        return self.show('(vector->list (table-column %s "ticker"))' % expression)

    def test_the_menu_has_only_the_columns_of_numbers(self):
        self.assertEqual(list(self.part("column-menu").options), ["market cap ($M)", "value rank", "price"])

    def test_clauses_make_a_function(self):
        self.add("market cap ($M)", ">", 500)
        self.add("value rank", ">", 80)
        self.assertEqual(self.part("count").value, "2 of 4 rows pass")
        self.make()
        self.assertEqual(self.tickers("(good-and-cheap stocks)"), '("B" "D")')
        self.assertEqual(self.tickers("((filter-builder-function builder) stocks)"), '("B" "D")')

    def test_the_code_reads_back_as_the_same_function(self):
        self.add("market cap ($M)", "<", 1000)
        self.add("value rank", "=", 85)
        code = self.run_lisp("(filter-builder-code builder)")
        self.assertIn('(vector< (table-column table "market cap ($M)") 1000)', str(code))
        self.run_lisp(str(code))
        self.assertEqual(self.tickers("(good-and-cheap stocks)"), '("B")')

    def test_a_clause_can_be_removed(self):
        self.add("market cap ($M)", ">", 500)
        self.add("value rank", ">", 80)
        self.part("clause-rows").children[1].children[0].click()
        self.assertEqual(self.part("count").value, "3 of 4 rows pass")
        self.assertEqual(len(self.part("clause-rows").children), 1)

    def test_the_hint_follows_the_menu(self):
        self.part("column-menu").value = "value rank"
        self.assertEqual(self.part("hint").value, "value rank goes from 40 to 95; half are below 87.5")

    def test_a_bad_name_or_no_clause_makes_nothing(self):
        self.make()
        self.part("name-box").value = "two words"
        self.add("value rank", ">", 80)
        self.make()
        self.assertRaises(Exception, self.run_lisp, "good-and-cheap")

    def test_a_table_without_numbers_is_refused(self):
        self.assertRaises(Exception, self.run_lisp, '(filter-builder (make-table "name" (vector "a")))')


if __name__ == "__main__":
    unittest.main()
