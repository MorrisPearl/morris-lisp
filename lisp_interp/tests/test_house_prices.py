"""The house price functions (lisp_house_prices.py), from a small database made with the Worker's own house-schema.sql, and a fake FDIC."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase
from lisp_core import LispError

import sqlite3

import lisp_fdic
import lisp_hmda
import lisp_house_prices

SCHEMA = os.path.join(os.path.dirname(__file__), "..", "..", "cloudflare", "schwab-updater", "house-schema.sql")

# (place_id, level, name, state, fips, metro_id, {month: value})
PLACES = [
    (1, "us", "United States", None, None, None, {"2023-11": 300, "2025-11": 320, "2026-11": 330}),
    (2, "state", "New Jersey", "NJ", "34", None, {"2025-11": 400, "2026-11": 410}),
    (3, "metro", "New York, NY", "NY", None, None, {"2025-11": 500, "2026-11": 510}),
    (4, "county", "Bergen County", "NJ", "34003", 3, {"2023-11": 500, "2024-11": 560, "2025-11": 600, "2026-11": 630}),
    (5, "county", "Cape County", "NJ", "34009", None, {"2023-11": 250, "2024-11": 240, "2025-11": 220, "2026-11": 198}),
]
FORECASTS = [(1, "2026-11", 12, 0.5), (3, "2026-11", 1, 0.1), (3, "2026-11", 12, 2.0), (3, "2026-10", 12, 9.0)]
# (cert, county, deposits in thousands)
BRANCHES = [(10, 34003, 3000), (10, 34003, 0), (10, 34009, 1000), (11, 34009, 500), (12, 72001, 100)]
# HMDA: the lenders by the banks' RSSD numbers (a bank's is its certificate number plus 1000), and each one's loans by county
LENDERS = {1011: {"LEI11"}, 1012: {"FEW"}}
LOANS = {"LEI11": {"34003": (30, 9e6), "34009": (10, 1e6)}, "FEW": {"34003": (2, 1e6)}}


def make_database(folder):
    path = os.path.join(folder, "houses.db")
    connection = sqlite3.connect(path)
    with open(SCHEMA) as schema:
        connection.executescript(schema.read())
    for place_id, level, name, state, fips, metro_id, values in PLACES:
        connection.execute("INSERT INTO places VALUES (?, ?, ?, ?, ?, ?)", (place_id, level, name, state, fips, metro_id))
        connection.executemany("INSERT INTO house_prices VALUES (?, ?, ?)", [(place_id, m, v) for m, v in values.items()])
    connection.executemany("INSERT INTO house_price_forecasts VALUES (?, ?, ?, ?)", FORECASTS)
    connection.commit()
    connection.close()
    return path


def fake_fdic_records(credentials_path, dataset, params, who):
    assert dataset == "sod", dataset
    if params.get("limit") == 1:
        return [{"YEAR": 2026}]
    wanted = params["filters"]
    chosen = BRANCHES
    if wanted.startswith("CERT:("):
        certs = {int(c) for c in wanted[len("CERT:("):wanted.index(")")].split(" OR ")}
        chosen = [b for b in BRANCHES if b[0] in certs]
    return [{"CERT": c, "RSSDID": c + 1000, "STCNTYBR": county, "DEPSUMBR": d} for c, county, d in chosen]


def fake_hmda(test):
    """Patch lisp_hmda to give LENDERS and LOANS, for a test case."""
    for name, fake in (("lenders_by_rssd", lambda who: LENDERS), ("latest_year", lambda who: 2025),
                       ("loans_by_county", lambda lei, year, who: LOANS[lei])):
        patcher = mock.patch.object(lisp_hmda, name, fake)
        patcher.start()
        test.addCleanup(patcher.stop)


class TestHousePrices(LispTestCase):

    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        self.env["houses"] = lisp_core.LispString(make_database(folder))
        patcher = mock.patch.object(lisp_fdic, "fdic_records", fake_fdic_records)
        patcher.start()
        self.addCleanup(patcher.stop)
        fake_hmda(self)

    def ask(self, source):
        return self.run_lisp(source)

    def test_appreciation_between_months_and_a_year(self):
        self.assertAlmostEqual(self.ask('(house-price-appreciation "c" "Bergen County, NJ" "2025-11" (date 2026 11 30) :database houses)'), 5.0)
        self.assertAlmostEqual(self.ask('(house-price-appreciation "c" "34003" "2023-11" "2026-11-30" :annual #t :database houses)'),
                               100 * ((630 / 500) ** (1 / 3) - 1))
        for place, change in (("NJ", 2.5), ("new jersey", 2.5), ("US", 3.125), ("new york, ny", 2.0)):
            self.assertAlmostEqual(self.ask('(house-price-appreciation "c" "%s" "2025-11" "2026-11" :database houses)' % place), change)

    def test_what_is_not_there_says_so(self):
        for source, message in (('(house-price-appreciation "c" "Atlantis" "2025-11" "2026-11" :database houses)', "no one place"),
                                ('(house-price-appreciation "c" "NJ" "1999-01" "2026-11" :database houses)', "2025-11 to 2026-11"),
                                ('(house-price-appreciation "c" "NJ" "soon" "2026-11" :database houses)', "a month is"),
                                ('(expected-house-price-appreciation "c" "NJ" :database houses)', "no 12 month forecast")):
            with self.assertRaisesRegex(LispError, message):
                self.ask(source)

    def test_the_forecast_is_the_latest_and_a_countys_is_its_metros(self):
        self.assertEqual(self.ask('(expected-house-price-appreciation "c" "Bergen County, NJ" :database houses)'), 2.0)
        self.assertEqual(self.ask('(expected-house-price-appreciation "c" "New York, NY" :months 1 :database houses)'), 0.1)
        self.assertEqual(self.ask('(expected-house-price-appreciation "c" "United States" :database houses)'), 0.5)

    def test_history_and_places(self):
        self.assertEqual(self.ask('(table-row-count (house-prices "c" "Bergen County, NJ" :database houses))'), 4)
        self.assertEqual(self.ask('(table-row-count (house-price-places "c" "county" :database houses))'), 2)

    def test_a_banks_house_prices_are_weighted_by_deposits(self):
        table = self.ask('(bank-house-prices "c" 10 :database houses)')
        columns = {str(p.car): list(p.cdr.items) for p in lisp_core.pairs_to_list(table)}
        self.assertEqual([str(c) for c in columns["county"]], ["Bergen County", "Cape County", "all"])
        self.assertEqual(list(columns["number"]), [2, 1, 3])
        self.assertAlmostEqual(columns["house prices 1yr %"][-1], 0.75 * 5.0 + 0.25 * -10.0)
        self.assertAlmostEqual(columns["house prices 2yr %"][-1], round(0.75 * 12.5 + 0.25 * -17.5, 2))
        self.assertAlmostEqual(columns["house prices 3yr %"][-1], round(0.75 * 26.0 + 0.25 * -20.8, 2))
        self.assertAlmostEqual(columns["forecast 1yr %"][-1], 2.0)        # (only Bergen has one)
        self.assertEqual({str(x) for x in columns["weighted by"]}, {"branches"})

    def test_a_banks_hmda_loans_are_used_where_there_are_enough(self):
        table = self.ask('(bank-house-prices "c" 11 :database houses)')
        columns = {str(p.car): list(p.cdr.items) for p in lisp_core.pairs_to_list(table)}
        self.assertEqual({str(x) for x in columns["weighted by"]}, {"HMDA loans"})
        self.assertEqual(list(columns["number"]), [30, 10, 40])
        self.assertAlmostEqual(columns["house prices 1yr %"][-1], 0.9 * 5.0 + 0.1 * -10.0)
        few = self.ask('(bank-house-prices "c" 12 :database houses)')         # (too few loans: its branch, in Puerto Rico)
        self.assertIn("branches", str(dict((str(p.car), list(p.cdr.items)) for p in lisp_core.pairs_to_list(few))["weighted by"][0]))


class TestConnecticut(unittest.TestCase):

    def test_a_planning_region_is_given_its_county(self):
        def records(credentials_path, dataset, params, who):
            return [{"YEAR": 2026}] if params.get("limit") == 1 else [{"CERT": 1, "STCNTYBR": 9110, "DEPSUMBR": 5}]
        with mock.patch.object(lisp_fdic, "fdic_records", records):
            self.assertEqual(lisp_house_prices.branches("c", None, "test")[1], [(1, "09003", 5000)])


if __name__ == "__main__":
    unittest.main()
