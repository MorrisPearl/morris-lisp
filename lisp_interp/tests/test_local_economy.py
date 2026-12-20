"""Jobs and unemployment (lisp_local_economy.py) and the backtest (lisp_bank_backtest.py), from small databases made with the Worker's own schemas,
and a fake FDIC."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase
from lisp_core import LispError

import sqlite3

import numpy

import lisp_bank_backtest
import lisp_fdic
import lisp_house_prices
import lisp_local_economy
from test_house_prices import fake_fdic_records, fake_hmda

WORKER = os.path.join(os.path.dirname(__file__), "..", "..", "cloudflare", "schwab-updater")

# (area, level, name, state, {month: jobs}, {month: (employed, unemployed)})
AREAS = [
    ("US000", "us", "United States", None, {"2023-06": 1000, "2025-06": 1000, "2026-06": 1010}, {"2023-10": (900, 100), "2025-10": (950, 50), "2026-10": (960, 40)}),
    ("34000", "state", "New Jersey", "NJ", {"2025-06": 100, "2026-06": 101}, {}),
    ("34003", "county", "Bergen County", "NJ", {"2023-06": 80, "2025-06": 100, "2026-06": 110}, {"2025-10": (90, 10), "2026-10": (99, 1)}),
    ("34009", "county", "Cape County", "NJ", {"2025-06": 50, "2026-06": 45}, {"2025-10": (45, 5), "2026-10": (36, 4)}),
]


def make_database(folder):
    path = os.path.join(folder, "economy.db")
    connection = sqlite3.connect(path)
    with open(os.path.join(WORKER, "local-schema.sql")) as schema:
        connection.executescript(schema.read())
    for area, level, name, state, jobs, labor in AREAS:
        connection.execute("INSERT INTO places VALUES (?, ?, ?, ?)", (area, level, name, state))
        connection.executemany("INSERT INTO jobs VALUES (?, ?, ?, 1000, 5)", [(area, m, v) for m, v in jobs.items()])
        connection.executemany("INSERT INTO labor VALUES (?, ?, ?, ?)", [(area, m, e, u) for m, (e, u) in labor.items()])
    connection.commit()
    connection.close()
    return path


class TestLocalEconomy(LispTestCase):

    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        self.env["economy"] = lisp_core.LispString(make_database(folder))
        patcher = mock.patch.object(lisp_fdic, "fdic_records", fake_fdic_records)
        patcher.start()
        self.addCleanup(patcher.stop)
        fake_hmda(self)

    def columns(self, source):
        return {str(p.car): list(p.cdr.items) for p in lisp_core.pairs_to_list(self.run_lisp(source))}

    def test_the_history_of_a_place(self):
        jobs = self.columns('(local-jobs "c" "Bergen County, NJ" :database economy)')
        self.assertEqual(list(jobs["jobs"]), [80, 100, 110])
        labor = self.columns('(local-unemployment "c" "34003" :database economy)')
        self.assertEqual(list(labor["unemployment-rate"]), [10.0, 1.0])
        with self.assertRaisesRegex(LispError, "no one place"):
            self.run_lisp('(local-jobs "c" "Atlantis" :database economy)')

    def test_a_banks_counties_are_weighted_as_its_house_prices_are(self):
        table = self.columns('(bank-local-economy "c" 10 :database economy)')      # (branches: Bergen 3000, Cape 1000)
        self.assertEqual([str(c) for c in table["county"]], ["Bergen County", "Cape County", "all", "United States"])
        self.assertAlmostEqual(table["jobs 1yr %"][-2], 0.75 * 10.0 + 0.25 * -10.0)
        self.assertAlmostEqual(table["jobs 3yr %"][-2], 37.5)                      # (only Bergen has one)
        self.assertAlmostEqual(table["employment 1yr %"][0], 10.0)
        self.assertAlmostEqual(table["unemployment %"][-2], 0.75 * 1.0 + 0.25 * 10.0)
        self.assertAlmostEqual(table["unemployment change 1yr"][0], -9.0)
        self.assertAlmostEqual(table["jobs 1yr %"][-1], 1.0)

    def test_connecticut_counties_get_the_state(self):
        economy = lisp_local_economy.CountyEconomy(self.env["economy"], "test")
        economy.areas["09000"] = economy.areas["34000"]
        self.assertAlmostEqual(economy.of_county("09003").jobs[1], 1.0)


class TestBacktestStatistics(unittest.TestCase):

    def test_ranks_means_and_effects(self):
        self.assertEqual(list(lisp_bank_backtest.ranks(numpy.array([30.0, 10.0, 30.0]))), [1.5, 0.0, 1.5])
        mean, t = lisp_bank_backtest.mean_and_t([1.0, 2.0, 3.0, 2.0], 0)
        self.assertAlmostEqual(mean, 2.0)
        self.assertAlmostEqual(t, 2.0 / numpy.sqrt(0.5 / 3))
        x = numpy.arange(100.0)
        control = numpy.tile([0.0, 1.0], 50)
        y = 2.0 * (x - x.mean()) / x.std() + 5 * control
        self.assertAlmostEqual(lisp_bank_backtest.effect_of(x, [control], y), 2.0)

    def test_the_signals_use_only_what_was_known_and_results_only_what_came_after(self):
        later = {1: {7: (1, 0.5, 2.0, 1.0)}, 2: {7: (1, 1.5, 3.0, 0.0)}}
        found = lisp_bank_backtest.results_after(7, (1, 0.1, 1.0, 1.2), later, None, 2020)
        self.assertEqual(found["charge-offs next year"], 0.5)
        self.assertEqual(found["charge-offs next 2 years"], 1.0)
        self.assertEqual(found["noncurrent change 2 years"], 2.0)
        self.assertAlmostEqual(found["return on assets change"], -0.2)
        self.assertEqual(found["failed within 2 years %"], 0.0)
        gone = lisp_bank_backtest.results_after(8, (1, 0.1, 1.0, 1.2), later, 2022, 2020)
        self.assertIsNone(gone["charge-offs next year"])
        self.assertEqual(gone["failed within 2 years %"], 100.0)
        self.assertIsNone(lisp_bank_backtest.results_after(7, (1, 0.1, 1.0, 1.2), {1: later[1], 2: {}}, None, 2024)["failed within 2 years %"])

    def test_a_backtest_finds_a_relation_that_is_there(self):
        generator = numpy.random.default_rng(1)
        years, banks = range(2001, 2013), 200
        row_years = [y for y in years for _ in range(banks)]
        signal = generator.normal(size=len(row_years))
        names = lisp_bank_backtest.SIGNALS + lisp_bank_backtest.CONTROLS + tuple(n for n, _ in lisp_bank_backtest.RESULTS)
        values = {name: generator.normal(size=len(row_years)) for name in names}
        values["job growth 1yr"] = signal
        values["charge-offs next year"] = -0.5 * signal + generator.normal(size=len(row_years))
        panel = lisp_bank_backtest.Panel(row_years, list(range(len(row_years))), [1e9] * len(row_years), values)
        found = lisp_bank_backtest.Finding(panel, "job growth 1yr", "charge-offs next year", 1)
        self.assertEqual((found.years, found.banks), (12, banks))
        self.assertAlmostEqual(found.effect, -0.5, delta=0.05)
        self.assertLess(found.effect_t, -10)
        nothing = lisp_bank_backtest.Finding(panel, "house prices 1yr", "charge-offs next year", 1)
        self.assertLess(abs(nothing.effect_t), 4)


if __name__ == "__main__":
    unittest.main()
