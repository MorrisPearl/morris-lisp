"""The reading of a 10-K's tables of places by state (lisp_sec_locations.py) and the store backtest's pieces (lisp_store_backtest.py), on small
made-up filings."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase

import concurrent.futures
import contextlib
import datetime
import importlib.util
import io
import sqlite3
import tempfile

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


WORKER = os.path.join(HERE, "..", "cloudflare", "schwab-updater")
OLD_FILING = (1, "2025-02-20", "2024-12-31", "https://sec.example/old", "table", "store", 1, '{"OH": 4, "IA": 7}', "")
UNREAD_FILING = (1, "2024-02-20", "2023-12-31", "https://sec.example/unread", None, None, None, None, "the SEC did not answer")
STORES_PAGE = "<p>Our stores by state:</p>" + table(["State", "Stores"], ["Ohio", "5"], ["Iowa", "7"], ["Total", "12"])


def loading_program():
    """cloudflare/schwab-updater/load-store-locations.py, as a module."""
    spec = importlib.util.spec_from_file_location("load_store_locations", os.path.join(WORKER, "load-store-locations.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def opened(path):
    """A connection to a database, whose changes are kept, and which is closed at the end."""
    with contextlib.closing(sqlite3.connect(path)) as database, database:
        yield database


class ThreadsForProcesses(concurrent.futures.ThreadPoolExecutor):
    """A pool that runs in this process, where the stand-in for the SEC is."""

    def __init__(self, workers, mp_context):
        super().__init__(workers)


class TestTheDatabaseOfStores(LispTestCase):
    """The database on Cloudflare is played by a file with its tables (stores-schema.sql)."""

    def setUp(self):
        super().setUp()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.on_cloudflare = os.path.join(self.folder.name, "cloudflare.db")
        self.new = os.path.join(self.folder.name, "stores.db")
        with opened(self.on_cloudflare) as database, open(os.path.join(WORKER, "stores-schema.sql")) as schema:
            database.executescript(schema.read())
            database.execute("INSERT INTO companies VALUES (1, 'AAA', 'Triple A', 'Restaurants', 0)")
            database.executemany("INSERT INTO filings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [OLD_FILING, UNREAD_FILING])

    def update(self):
        """Runs store-locations-update, and returns the addresses of the filings it asked the SEC for."""
        asked = []

        def fetch(url, *pacing):
            asked.append(url)
            return STORES_PAGE

        filings = [(filed, report, url) for _, filed, report, url, *_ in (OLD_FILING, UNREAD_FILING)]
        filings.append(("2026-02-20", "2025-12-31", "https://sec.example/new"))
        with (mock.patch.object(lisp_store_backtest, "stores_database", return_value=self.on_cloudflare),
              mock.patch.object(lisp_store_backtest, "universe", return_value={1: ("AAA", "Triple A's", "Restaurants", 1)}),
              mock.patch.object(lisp_store_backtest.lisp_sec, "user_agent", return_value="tests"),
              mock.patch.object(lisp_sec_locations, "ten_ks", return_value=filings), mock.patch.object(lisp_sec_locations, "fetch", fetch),
              mock.patch.object(concurrent.futures, "ProcessPoolExecutor", ThreadsForProcesses), mock.patch("builtins.print")):
            read = self.run_lisp('(store-locations-update "creds" "%s")' % self.new)
        self.assertEqual(read, len(asked))
        return sorted(asked)

    def test_only_what_the_database_has_not_is_read_and_a_second_run_reads_nothing(self):
        self.assertEqual(self.update(), ["https://sec.example/new", "https://sec.example/unread"])
        self.assertEqual(self.update(), [])

    def test_what_was_read_is_added_to_the_database_by_the_loading_program(self):
        self.update()
        script = io.StringIO()
        with mock.patch("builtins.print"), opened(self.new) as stores:
            loading_program().write_script(script, stores)
        for loads in ("1", "2"):                                      # (a second load of the same file changes nothing but the version)
            with opened(self.on_cloudflare) as database:
                database.executescript(script.getvalue())
                self.assertEqual(database.execute("SELECT * FROM companies").fetchall(), [(1, "AAA", "Triple A's", "Restaurants", 1)])
                self.assertEqual(database.execute("SELECT * FROM filings ORDER BY filed").fetchall(), [
                    (1, "2024-02-20", "2023-12-31", "https://sec.example/unread", "table", "store", 1, '{"OH": 5, "IA": 7}', ""), OLD_FILING,
                    (1, "2026-02-20", "2025-12-31", "https://sec.example/new", "table", "store", 1, '{"OH": 5, "IA": 7}', "")])
                self.assertEqual(database.execute("SELECT value FROM cloud_settings WHERE key = 'data_version'").fetchall(), [(loads,)])

    def test_the_weights_come_from_the_filings_whose_table_can_be_trusted(self):
        with opened(self.on_cloudflare) as database:
            database.executemany("INSERT INTO filings VALUES (2, ?, '', ?, 'table', ?, ?, ?, '')", [
                ("2020-01-01", "does not add up", "store", 0, '{"OH": 5}'), ("2021-01-01", "counts nothing", "", 1, '{"OH": 6}'),
                ("2022-01-01", "too few states", "store", None, '{"OH": 7}')])
        self.assertEqual(lisp_store_backtest.usable_weights(self.on_cloudflare, "test"), {1: [(datetime.date(2025, 2, 20), {"OH": 4, "IA": 7})]})

    def test_the_database_is_the_one_on_cloudflare_unless_a_file_is_given(self):
        credentials = os.path.join(self.folder.name, "credentials.json")
        with open(credentials, "w") as out:
            out.write('{"financial_database_url": "https://updater.example", "financial_database_key": "the-key"}')
        self.assertEqual(repr(self.run_lisp('(stores-database "%s")' % credentials)), "#<cloud-database updater.example stores>")
        self.assertEqual(lisp_store_backtest.stores_database(credentials, "test", "stores.db"), "stores.db")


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
