"""lisp_fed_holding.py: holding companies' own earnings and equity from their reports to the Federal Reserve. The
database on Cloudflare is stood in for: nothing here uses the network."""

import datetime
import unittest
from unittest import mock

from support import *  # noqa: F401,F403 -- the interpreter's modules, and LispTestCase

import lisp_cloud_database
import lisp_fed_holding as fed

JUNE_25, SEPT_25, DEC_25 = datetime.date(2025, 6, 30), datetime.date(2025, 9, 30), datetime.date(2025, 12, 31)
JUNE_26, SEPT_26 = datetime.date(2026, 6, 30), datetime.date(2026, 9, 30)

# First Bankers Trustshares, every quarter; and Madison County Financial, small, June and December only (thousands)
QUARTERLY = fed.HoldingCompany({SEPT_25: (5127e3, 79309e3, 0.0), DEC_25: (6721e3, 81600e3, 0.0),
                                SEPT_26: (6453e3, 79733e3, 0.0)})
SEMIANNUAL = fed.HoldingCompany({JUNE_25: (2957e3, 96838e3, 0.0), DEC_25: (6503e3, 100681e3, 0.0),
                                 JUNE_26: (4011e3, 103240e3, 0.0)})


class TestFourQuarters(unittest.TestCase):

    def test_a_year_to_date_with_the_year_befores(self):
        self.assertEqual(QUARTERLY.four_quarters(SEPT_26), (8047e3, SEPT_26))

    def test_a_december_report_is_the_year(self):
        self.assertEqual(QUARTERLY.four_quarters(DEC_25), (6721e3, DEC_25))

    def test_a_small_company_has_its_june_report_when_the_banks_are_at_september(self):
        self.assertEqual(SEMIANNUAL.four_quarters(SEPT_26), (7557e3, JUNE_26))
        self.assertEqual(SEMIANNUAL.latest_equity(SEPT_26), (103240e3, 0.0, JUNE_26))

    def test_an_old_report_is_not_used(self):
        self.assertIsNone(SEMIANNUAL.four_quarters(datetime.date(2027, 3, 31)))

    def test_without_the_year_befores_there_are_no_four_quarters(self):
        self.assertIsNone(fed.HoldingCompany({SEPT_26: (10.0, 20.0, 0.0)}).four_quarters(SEPT_26))


class TestReading(unittest.TestCase):

    def test_the_amounts_are_in_dollars_and_by_company(self):
        rows = [(1404632, "2026-09-30", 6453, 79733, None), (4441414, "2026-06-30", 4011, None, 0)]
        asked = []
        with mock.patch.object(lisp_cloud_database, "run", lambda database, sql, values: asked.append(sql) or iter(rows)):
            companies = fed.read_reports(lisp_cloud_database.LispCloudDatabase("https://x", "key", "fed"))
        self.assertEqual(companies[1404632].equity_at(SEPT_26), (79733e3, 0.0))
        self.assertEqual(companies[4441414].income(JUNE_26), 4011e3)
        self.assertIsNone(companies[4441414].equity_at(JUNE_26))
        self.assertIn("json_extract(items, '$.BHCK4340'), json_extract(items, '$.BHSP4340')", asked[0])

    def test_the_query_names_the_other_database(self):
        sent = []
        answer = {"columns": ["a"], "rows": [], "next": None, "version": "1"}
        with mock.patch.object(lisp_cloud_database, "request",
                               lambda database, method, path, body=None: sent.append(body) or answer):
            lisp_cloud_database.run(lisp_cloud_database.LispCloudDatabase("https://x", "key", "fed"), "SELECT 1")
            lisp_cloud_database.run(lisp_cloud_database.LispCloudDatabase("https://x", "key"), "SELECT 1")
        self.assertEqual(sent[0]["database"], "fed")
        self.assertNotIn("database", sent[1])


if __name__ == "__main__":
    unittest.main()
