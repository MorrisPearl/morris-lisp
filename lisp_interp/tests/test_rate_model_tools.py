"""What is around the rate model (term_structure/): examples/rate_paths_example.lsp, the builtins' names, and the model's own
demo."""

import os
import re
import subprocess
import textwrap

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase
from test_yield_curves import NOW, TREASURY_1990, TREASURY_2025, TREASURY_2026, TREASURY_2027   # the Treasury's files, faked

TERM_STRUCTURE = os.path.join(HERE, "..", "term_structure")
sys.path.insert(0, TERM_STRUCTURE)
import term_structure_model as model  # noqa: E402

FORWARDS = 0.04 + 0.015 * (1 - np.exp(-np.arange(1, 361) / 60.0))


class TestTheRatePathsExample(LispTestCase):
    """examples/rate_paths_example.lsp, on the Treasury's curve of the yield-curve tests (its download faked)."""

    def setUp(self):
        super().setUp()
        files = {"par-yield-curve-rates-%s.csv" % ("1990-2023" if year <= 2023 else year): text
                 for year, text in ((1990, TREASURY_1990), (2025, TREASURY_2025), (2026, TREASURY_2026), (2027, TREASURY_2027))}

        def download(url, cache_hours, headers, name, *more, **keywords):
            for part, text in files.items():
                if part in str(url):
                    return text.encode()
            raise lisp_core.LispError("%s: couldn't download %s: HTTP 404" % (name, url))

        for target, replacement in ((lisp_http, ("download", download)), (lisp_clock, ("now", lambda: NOW))):
            patcher = mock.patch.object(target, replacement[0], replacement[1])
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_example(self):
        self.run_lisp('(load "autoloads.lsp")')          # (as the interpreter does when it starts)
        with in_a_temporary_folder() as folder:
            lisp_core.run_file(os.path.join(EXAMPLES, "rate_paths_example.lsp"), self.env)
            for chart in ("rate_paths_curve.png", "rate_paths_fan.png"):
                self.assertTrue(is_a_png(os.path.join(folder, chart)), chart)
        return self.printed()

    def percents(self, line):
        return [float(x) for x in re.findall(r"([-+]?\d+\.\d+)%", line)]

    def test_it_takes_a_path_apart_and_what_it_shows_agrees_with_itself(self):
        shown = self.run_example()
        lines = {line[:2]: line for line in shown.splitlines() if re.match(r"\d\. ", line)}
        self.assertEqual(sorted(lines), ["1.", "2.", "3.", "4.", "5.", "6."])
        # with no volatility, the short rate in two years is the curve's forward rate; and the yield is the curve's par yield then
        first, second = shown.split("2. ")[1].split("\n")[:2]
        short, forward = self.percents(first)
        self.assertEqual(short, forward)
        yield_in_2_years, par_yield = self.percents(second)
        self.assertEqual(yield_in_2_years, par_yield)
        # the short rate on the path in month 36 is the first month of the curve then
        short_on_path, first_month, ten_year = self.percents(lines["5."])
        self.assertEqual(short_on_path, first_month)
        # the paths' average discount factor is the curve's, to a few basis points
        curve_rate, paths_rate = self.percents(lines["6."])[:2]
        self.assertAlmostEqual(curve_rate, paths_rate, delta=0.1)
        self.assertIn("[chart] The curve 3 years from now", shown)

    def test_the_curve_it_starts_from_is_the_treasurys(self):
        shown = self.run_example()
        two, five, ten, thirty = self.percents(shown.split("1. ")[1].split("\n")[0])
        self.assertEqual((two, five, ten), (4.77, 4.91, 5.10))          # the par yields of the fake file's 2026-10-15
        self.assertAlmostEqual(thirty, 5.43, places=2)


class TestSofrForwardCurve(LispTestCase):
    """sofr-forward-curve, from either kind of row: tastytrade-futures-curve-rows's or sofr-calibration-data's."""

    def test_both_kinds_of_row_make_the_same_curve(self):
        # Two SR3 futures: the quarter ending 3 months out at 4% (a price of 96), the next one at 3.5% (96.5).
        self.run_lisp("""
          (define tastytrade-rows (list (list (date 2027 2 1) "SR3G7" 91 96.0) (list (date 2027 5 1) "SR3K7" 183 96.5)))
          (define calibration-rows (list (list "SR3G7" 0 3 0.04) (list "SR3K7" 3 6 0.035)))
          (define from-tastytrade (sofr-forward-curve tastytrade-rows))
          (define from-calibration (sofr-forward-curve calibration-rows))""")
        self.assertShows("(equal? from-tastytrade from-calibration)", "#t")
        self.assertShows("(table-column-names from-tastytrade)", '("months" "discount" "forward")')   # as curve-forward-rates
        self.assertShows("(table-row-count from-tastytrade)", "360")
        self.assertShows('(vector-ref (table-column from-tastytrade "months") 0)', "1")
        self.assertAlmostEqual(self.run_lisp('(vector-ref (table-column from-tastytrade "discount") 2)'), (1 + 0.04 / 12) ** -3,
                               places=12)
        forwards = self.run_lisp('(table-column from-tastytrade "forward")').items
        self.assertAlmostEqual(forwards[0], 0.04, places=10)       # the first quarter's rate, each month of it
        self.assertAlmostEqual(forwards[2], 0.04, places=10)
        self.assertAlmostEqual(forwards[3], 0.035, places=10)      # then the second's
        self.assertAlmostEqual(forwards[359], 0.035, places=10)    # and flat after the last future

    def test_errors(self):
        self.assertLispError("(sofr-forward-curve '())", "sofr-forward-curve: curve-rows is empty")
        self.assertLispError('(sofr-forward-curve (list (list "SR3G7" 0 3)))', "each row should be")


class TestWhatWasRemoved(LispTestCase):

    def test_the_builtins_that_the_curve_functions_replaced_are_gone(self):
        for name in ("sofr-simulate-rate-paths", "sofr-extend-curve-with-treasury",
                     "sofr-bootstrap-curve",          # sofr-forward-curve takes its rows now
                     "calibrate-to-sofr-options",     # calibrate-rate-model fits the SOFR options with the notes'
                     "sofr-calibrate-model"):
            self.assertLispError("(%s 1 2 3)" % name, name)

    def test_the_builtins_that_were_renamed_are_under_their_new_names_only(self):
        renamed = {"sofr-simulate-curve-paths": "simulate-rate-paths",
                   "sofr-simulate-factor-paths": "simulate-rate-factors", "sofr-curve-on-date": "rate-curve-on-date",
                   "sofr-par-yield": "curve-par-yield", "sofr-calibrate-jointly": "calibrate-rate-model",
                   "sofr-calibrate-note-options": "calibrate-to-note-options",
                   "sofr-note-option-comparison": "note-option-comparison"}
        for old, new in renamed.items():
            self.assertLispError("(%s 1 2 3)" % old, old)                       # no longer a name
            self.assertTrue(callable(self.run_lisp(new)), new)                  # the symbol is bound to the builtin


class TestTheModelsOwnDemo(unittest.TestCase):

    def test_the_demo_runs_and_its_paths_start_on_its_curve(self):
        done = subprocess.run([sys.executable, "term_structure_model.py"], cwd=TERM_STRUCTURE, capture_output=True, text=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])
        for expected in ("fitted sigma2", "Model price vs. market price", "The 10-year par yield starts at 4.300%"):
            self.assertIn(expected, done.stdout)
