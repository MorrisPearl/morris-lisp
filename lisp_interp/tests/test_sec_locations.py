"""The reading of a 10-K's tables of places by state (lisp_sec_locations.py) and the store backtest's pieces (lisp_store_backtest.py), on small
made-up filings."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase

import datetime

import numpy

import lisp_sec_locations
import lisp_store_backtest


def table(*rows):
    return "<table>%s</table>" % "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % cell for cell in row) for row in rows)


def found(*rows, before="Our restaurants are in these states."):
    return lisp_sec_locations.locations_in("<p>%s</p>%s" % (before, table(*rows)))


class TestTables(unittest.TestCase):

    def test_the_total_column_is_the_count_and_the_total_row_checks_it(self):
        answer = found(["State", "Company", "Franchise", "Total"], ["Alabama", "13", "—", "13"], ["Texas (1)", "90", "18", "108"],
                       ["Canada", "1", "1", "2"], ["Total", "104", "19", "123"])
        self.assertEqual(answer.states, {"AL": 13, "TX": 108})
        self.assertEqual((answer.checked, answer.counts), (True, "restaurant"))

    def test_states_side_by_side(self):
        answer = found(["State", "Stores", "State", "Stores"], ["Ohio", "4", "Iowa", "7"], ["Utah", "1,002", "Maine", "3"], before="Stores by state:")
        self.assertEqual(answer.states, {"OH": 4, "IA": 7, "UT": 1002, "ME": 3})
        self.assertIsNone(answer.checked)

    def test_the_latest_year_and_not_the_square_feet(self):
        answer = found(["", "2024", "2025", "Square feet"], ["NY", "5", "6", "90,000"], ["NJ", "2", "1", "20,000"], before="Our stores:")
        self.assertEqual(answer.states, {"NY": 6, "NJ": 1})

    def test_the_growth_column_is_not_the_count(self):
        answer = found(["", "2023", "2024 Net New Stores", "2024"], ["Location", "Count", "Growth", "Count"], ["Texas", "831", "19", "850"],
                       ["Ohio", "10", "1", "11"], before="Our stores:")
        self.assertEqual(answer.states, {"TX": 850, "OH": 11})

    def test_owned_and_leased_are_added(self):
        answer = found(["State", "Owned", "Leased"], ["Texas", "5", "2"], ["Kansas", "1", "1"], before="Our hospitals:")
        self.assertEqual(answer.states, {"TX": 7, "KS": 2})

    def test_a_table_that_does_not_add_up_says_so(self):
        answer = found(["State", "Stores"], ["Ohio", "4"], ["Iowa", "7"], ["Total", "50"])
        self.assertFalse(answer.checked)

    def test_a_list_in_words_and_a_table_of_other_things(self):
        text = "<p>We operate stores in Alabama (3), Florida (10), Georgia (4), Ohio (2), Texas (9), and Utah (1).</p>"
        answer = lisp_sec_locations.locations_in(text)
        self.assertEqual((answer.kind, sum(answer.states.values())), ("list", 29))
        self.assertIsNone(lisp_sec_locations.locations_in(table(["Year", "2025"], ["Sales", "$ 5"])))

    def test_places_in_tagged_segments(self):
        self.assertEqual(lisp_sec_locations.place_kind("TX"), "state")
        self.assertEqual(lisp_sec_locations.place_kind("HomebuildingSouthCentralSegmentMember"), "region")
        self.assertIsNone(lisp_sec_locations.place_kind("NorthAmericaSegmentMember"))
        self.assertIsNone(lisp_sec_locations.place_kind("US"))


class TestBacktestPieces(unittest.TestCase):

    def test_the_weights_are_the_latest_filed_by_then_and_not_too_old(self):
        filings = [(datetime.date(2018, 3, 1), {"TX": 1}), (datetime.date(2020, 3, 1), {"TX": 2})]
        self.assertEqual(lisp_store_backtest.weights_at(filings, datetime.date(2019, 12, 31)), {"TX": 1})
        self.assertEqual(lisp_store_backtest.weights_at(filings, datetime.date(2020, 12, 31)), {"TX": 2})
        self.assertIsNone(lisp_store_backtest.weights_at(filings, datetime.date(2017, 12, 31)))
        self.assertIsNone(lisp_store_backtest.weights_at(filings, datetime.date(2023, 12, 31)))

    def test_the_sales_and_profits_of_each_year(self):
        def amounts(value, instant=False):
            entry = {"end": "2023-12-31", "val": value, "fp": "FY", "form": "10-K", "filed": "2024-02-20", "fy": 2023, "accn": "1"}
            return {"units": {"USD": [entry if instant else dict(entry, start="2023-01-01")]}}

        facts = {"facts": {"us-gaap": {"Revenues": amounts(200.0), "OperatingIncomeLoss": amounts(30.0), "NetIncomeLoss": amounts(20.0),
                                       "Assets": amounts(400.0, instant=True)}}}
        with mock.patch.object(lisp_store_backtest.lisp_sec, "company_facts", return_value=facts):
            answer = lisp_store_backtest.fundamentals("creds", 1, "test")
        self.assertEqual(answer, {2023: (200.0, 0.15, 0.05)})

    def test_outcomes_are_of_the_year_after(self):
        years = {2019: (100.0, 0.10, 0.05), 2020: (110.0, 0.12, 0.06), 2021: (121.0, 0.09, 0.07)}
        closes = {datetime.date(2019, 12, 30): 10.0, datetime.date(2020, 12, 28): 12.0, datetime.date(2021, 12, 27): 9.0}
        answer = lisp_store_backtest.outcomes(2020, years, closes)
        self.assertAlmostEqual(answer["revenue growth now"], 10.0)
        self.assertAlmostEqual(answer["revenue growth next year %"], 10.0)
        self.assertAlmostEqual(answer["operating margin change next year"], -3.0)
        self.assertAlmostEqual(answer["price change now"], 20.0)
        self.assertAlmostEqual(answer["share price change next year %"], -25.0)
        self.assertEqual(lisp_store_backtest.calendar_year_of(datetime.date(2021, 1, 30)), 2020)

    def test_companies_are_compared_within_their_industry(self):
        panel = lisp_store_backtest.CompanyPanel([2020] * 10, list(range(10)), ["a"] * 5 + ["b"] * 5,
                                                 {"x": [1, 2, 3, 4, 5, 101, 102, 103, 104, 105]})
        self.assertEqual(list(panel.within_industry().values["x"]), [-2, -1, 0, 1, 2] * 2)


if __name__ == "__main__":
    unittest.main()
