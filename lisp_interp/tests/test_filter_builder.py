"""lib/filter_builder.lsp: a form in a notebook for making a function that chooses rows of a table, one clause (column,
test, value) at a time. The widgets are worked here as the user works them in the browser: by changing their values and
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
              "price" (vector 1.5 2.5 (/ 0.0 1) 4.0)
              "industry" (vector "Banks" "Retail" "Banks" "Food")
              "filed" (vector (date 2024 3 1) (date 2025 3 1) (date 2026 3 1) (date 2025 3 1))))"""


@unittest.skipIf(ipywidgets is None, "ipywidgets is needed")
class FilterBuilderTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "filter_builder.lsp")')
        self.run_lisp(STOCKS)
        self.run_lisp('(define builder (filter-builder stocks :name "good-and-cheap"))')
        self.form = self.run_lisp("builder")

    # The fields, by the names the application gives them; the other parts by their places on the page.
    FIELDS = {"column-menu": "column", "test-switch": "test", "number-box": "number", "value-menu": "value", "name-box": "name"}
    PLACES = {"hint": 2, "clause-rows": 3, "count": 4}

    def part(self, name):
        if name in self.FIELDS:
            return self.run_lisp("(app-widget (app-of builder \"test\") '%s)" % self.FIELDS[name])
        return self.run_lisp("builder").children[self.PLACES[name]]

    def add(self, column, test, number):
        """Choose a clause as the user does, and press Add clause."""
        self.part("column-menu").value = column
        self.part("test-switch").value = test
        self.part("number-box").value = number
        self.form.children[1].children[4].click()

    def add_value(self, column, test, value):
        """Choose a clause on a column of text or dates, its value from the menu."""
        self.part("column-menu").value = column
        self.part("test-switch").value = test
        self.part("value-menu").value = value
        self.form.children[1].children[4].click()

    def make(self):
        self.form.children[5].children[1].click()

    def said(self, clause):
        """The two texts of a clause's line: the clause, and what is said to its right."""
        row = self.part("clause-rows").children[clause]
        return row.children[1].value, row.children[2].value

    def tickers(self, expression):
        return self.show('(vector->list (table-column %s "ticker"))' % expression)

    def test_the_menu_has_numbers_and_columns_of_few_values(self):
        self.assertEqual(list(self.part("column-menu").options),
                         ["ticker", "market cap ($M)", "value rank", "price", "industry", "filed"])

    def test_a_column_of_very_many_values_is_left_out(self):
        self.run_lisp("""(define many (make-table "name" (list->vector (map number->string (vector->list (vector-range 0 200))))
                                                   "few" (list->vector (map (lambda (i) (number->string (mod i 199)))
                                                                            (vector->list (vector-range 0 200))))))""")
        self.run_lisp("(define builder (filter-builder many))")
        self.assertEqual(list(self.part("column-menu").options), ["few"])

    def test_text_has_a_menu_of_values(self):
        self.part("column-menu").value = "industry"
        self.assertEqual(list(self.part("value-menu").options), ["Banks", "Food", "Retail"])
        self.assertEqual(list(self.part("test-switch").options), ["=", "/="])
        self.assertEqual(self.part("value-menu").layout.display, None)
        self.assertEqual(self.part("value-menu").value, "Banks")
        self.assertEqual(self.part("number-box").layout.display, "none")
        self.part("column-menu").value = "price"
        self.assertEqual(list(self.part("test-switch").options), [">", "<", "="])
        self.assertEqual(self.part("value-menu").layout.display, "none")

    def test_clauses_on_text_and_dates(self):
        self.add_value("industry", "/=", "Banks")
        self.add_value("filed", ">", "2024-03-01")
        self.make()
        self.assertEqual(self.tickers("(good-and-cheap stocks)"), '("B" "D")')
        self.run_lisp(str(self.run_lisp("(filter-builder-code builder)")))
        self.assertEqual(self.tickers("(good-and-cheap stocks)"), '("B" "D")')

    def test_each_clause_says_what_it_passes_alone(self):
        self.add("value rank", ">", 80)
        self.add_value("industry", "=", "Banks")
        self.assertEqual(self.said(0), ("value rank > 80",
                                        "lowest 40; 25th percentile 73.75; median 87.5; 75th percentile 91.25; highest 95. 3 rows pass this one alone."))
        self.assertEqual(self.said(1), ("industry = Banks", "3 distinct values. 2 rows pass this one alone."))
        self.assertEqual(self.part("count").value, "1 of 4 rows pass all the clauses")

    def test_clauses_make_a_function(self):
        self.add("market cap ($M)", ">", 500)
        self.add("value rank", ">", 80)
        self.assertEqual(self.part("count").value, "2 of 4 rows pass all the clauses")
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
        self.assertEqual(self.part("count").value, "3 of 4 rows pass all the clauses")
        self.assertEqual(len(self.part("clause-rows").children), 1)

    def test_the_hint_follows_the_menu(self):
        self.part("column-menu").value = "value rank"
        self.assertEqual(self.part("hint").value, "value rank: lowest 40; 25th percentile 73.75; median 87.5; 75th percentile 91.25; highest 95")

    def test_a_bad_name_or_no_clause_makes_nothing(self):
        self.make()
        self.part("name-box").value = "two words"
        self.add("value rank", ">", 80)
        self.make()
        self.assertRaises(Exception, self.run_lisp, "good-and-cheap")

    def test_a_table_with_nothing_to_choose_from_is_refused(self):
        self.assertRaises(Exception, self.run_lisp, '(filter-builder (make-table "yes" (vector #t #f)))')


if __name__ == "__main__":
    unittest.main()
