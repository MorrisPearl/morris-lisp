"""lisp_cloud_database.py: the database on Cloudflare, read through (cloud-database creds). The Worker is the real one (cloudflare/schwab-updater/src, run by Node
on this computer with a fake D1 made of SQLite, test/serve.js), so what is tried is the whole way: the Lisp, the client, the HTTP, the checking of the SQL, the
pages, and the answers. The tests are skipped where there is no Node (22 or later)."""

import gzip
import json
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_cloud_database
import lisp_financial_peers

WORKER = os.path.join(HERE, "..", "cloudflare", "schwab-updater")
KEY = "a-long-secret-key-for-the-tests"
PAGE_CELLS = 400                      # a page is 133 rows of three columns: a few hundred rows is several pages
WEEKS = 300


def make_database(path):
    """The Worker's own tables (schema.sql), with a little data: prices of two stocks for many weeks, time series, industries and returns."""
    connection = sqlite3.connect(path)
    with open(os.path.join(WORKER, "schema.sql")) as schema:
        connection.executescript(schema.read())
    first_monday = datetime.date(2020, 12, 28)
    for number in range(WEEKS):
        week = (first_monday + datetime.timedelta(days=7 * number)).isoformat()
        connection.execute("INSERT INTO weekly_prices VALUES ('AAA', ?, ?)", (week, 100.0 + number))             # (whole numbers: reals that look like integers)
        connection.execute("INSERT INTO weekly_prices VALUES ('BBB', ?, ?)", (week, 50.5 + number * 0.25))
    connection.executemany("INSERT INTO time_series VALUES (?, ?, ?, ?)", [
        ("2026-12-01", "treasury-par", "10Y", 4.0), ("2026-12-02", "treasury-par", "10Y", 4.05), ("2026-12-01", "sofr", "ON", 3.9)])
    connection.executemany("INSERT INTO ticker_industry VALUES (?, ?)", [("AAA", "Banks"), ("BBB", "Banks"), ("CCC", "Oil")])
    connection.executemany("INSERT INTO stock_returns (ticker, year_end, return, market_cap, end_price, note) VALUES (?, '2026-11-29', ?, ?, ?, ?)",
                           [("AAA", 0.10, 100.0, 11.0, ""), ("BBB", 0.30, 300.0, 22.0, ""), ("CCC", None, None, None, "Schwab has no prices for it")])
    connection.execute("INSERT INTO cloud_settings VALUES ('schwab_tokens', 'the-encrypted-tokens')")
    connection.commit()
    connection.close()


@unittest.skipUnless(shutil.which("node"), "needs Node, to run the Worker")
class CloudDatabaseTestCase(LispTestCase):

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.database_file = os.path.join(cls.folder, "financial_data.db")
        make_database(cls.database_file)
        cls.server = subprocess.Popen(["node", os.path.join(WORKER, "test", "serve.js"), cls.database_file, KEY, str(PAGE_CELLS)],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        cls.port = json.loads(cls.server.stdout.readline())["port"]
        cls.credentials = os.path.join(cls.folder, "credentials.json")
        cls.write_credentials(KEY)

    @classmethod
    def write_credentials(cls, key):
        with open(cls.credentials, "w") as f:
            json.dump({"financial_database_url": "http://127.0.0.1:%d" % cls.port, "financial_database_key": key}, f)

    @classmethod
    def tearDownClass(cls):
        cls.server.stdin.close()
        cls.server.wait(timeout=10)
        shutil.rmtree(cls.folder, True)

    def setUp(self):
        super().setUp()
        self.write_credentials(KEY)
        self.env[lisp_core.Symbol("creds")] = lisp_core.LispString(self.credentials)
        self.env[lisp_core.Symbol("local")] = lisp_core.LispString(self.database_file)
        self.run_lisp("(define cloud (cloud-database creds))")
        lisp_cloud_database.default_database = None
        self.addCleanup(setattr, lisp_cloud_database, "default_database", None)

    def both(self, query, params="'()"):
        """What a query gives from the database file and from the one on Cloudflare, as printed."""
        sql = json.dumps(query)
        return [self.show("(with-sqlite (conn %s) (sqlite-query conn %s '() '() %s))" % (database, sql, params)) for database in ("local", "cloud")]


class TestReading(CloudDatabaseTestCase):

    def test_a_query_gives_what_the_file_gives_the_same_kinds_of_numbers_too(self):
        for query in ["SELECT ticker, period, close FROM weekly_prices ORDER BY ticker, period",
                      "SELECT date, instrument, term, value FROM time_series ORDER BY date, instrument",
                      "SELECT ticker, industry FROM ticker_industry ORDER BY ticker",
                      "SELECT ticker, return, market_cap, end_price, note FROM stock_returns ORDER BY ticker",
                      "SELECT COUNT(*) AS n, MAX(close) AS top, MIN(period) AS first FROM weekly_prices",
                      "SELECT ticker FROM weekly_prices WHERE ticker = 'nobody'"]:
            local, cloud = self.both(query)
            self.assertEqual(cloud, local, query)

    def test_a_real_that_is_a_whole_number_is_still_a_real_and_an_integer_an_integer(self):
        self.assertEqual(self.show('(with-sqlite (conn cloud) (sqlite-query conn "SELECT 7 AS whole, 7.0 AS real"))'), '(("whole" . #(7)) ("real" . #(7.0)))')
        self.assertEqual(self.show('(with-sqlite (conn cloud) (vector-ref (table-column (sqlite-query conn "SELECT close FROM weekly_prices WHERE ticker = \'AAA\' LIMIT 1") "close") 0))'), "100.0")

    def test_a_long_answer_comes_in_pages_and_in_order(self):
        calls = []
        real = lisp_cloud_database.request
        with mock.patch.object(lisp_cloud_database, "request", lambda *arguments: calls.append(arguments[2]) or real(*arguments)):
            local, cloud = self.both("SELECT ticker, period, close FROM weekly_prices ORDER BY period, ticker")
        self.assertEqual(cloud, local)
        self.assertGreater(len(calls), 4, "several pages")
        self.assertEqual(self.run_lisp('(with-sqlite (conn cloud) (table-row-count (sqlite-query conn "SELECT * FROM weekly_prices")))'), 2 * WEEKS)

    def test_a_whole_table_is_paged_by_its_row_numbers_and_is_the_same_as_the_files(self):
        starts = []
        real = lisp_cloud_database.request
        with mock.patch.object(lisp_cloud_database, "request", lambda database, method, path, body: starts.append(body["offset"]) or real(database, method, path, body)):
            for query, params in [("SELECT ticker, period, close FROM weekly_prices", "'()"), ("SELECT * FROM weekly_prices", "'()"),
                                  ("SELECT ticker, period, close FROM weekly_prices WHERE period >= ?", '(list "2021-06-01")')]:
                starts.clear()
                local, cloud = self.both(query, params)
                self.assertEqual(cloud, local, query)
                self.assertGreater(len(starts), 4, "several pages")
                self.assertEqual(starts[0], 0)
                self.assertTrue(all(list(start) == ["after"] for start in starts[1:]), starts)

    def test_values_to_bind_nil_dates_and_text(self):
        for params in ["(list \"AAA\" \"2021-01-04\" \"2021-02-01\")", "(list \"AAA\" (date 2021 1 4) (date 2021 2 1))", "(list \"BBB\" '() \"2021-02-01\")",
                       "(list \"BBB\" 7 1.5)"]:
            local, cloud = self.both("SELECT ticker, period, close FROM weekly_prices WHERE ticker = ? AND (period = ? OR period < ?)", params)
            self.assertEqual(cloud, local, params)
        self.assertIn('"AAA"', self.both("SELECT ticker FROM weekly_prices WHERE ticker = ? AND (period = ? OR period < ?)",
                                         "(list \"AAA\" (date 2021 1 4) (date 2021 2 1))")[1])

    def test_an_answer_with_no_rows_still_has_its_columns(self):
        self.assertEqual(self.show('(with-sqlite (conn cloud) (sqlite-query conn "SELECT ticker, close FROM weekly_prices WHERE ticker = \'nobody\'"))'),
                         '(("ticker" . #()) ("close" . #()))')

    def test_sqlite_execute_and_fetch_row_read_it_a_row_at_a_time(self):
        self.assertEqual(self.show('(with-sqlite (conn cloud) (let ((cursor (sqlite-execute conn "SELECT ticker, industry FROM ticker_industry ORDER BY ticker"))) '
                                   '(list (sqlite-fetch-row cursor) (sqlite-fetch-row cursor) (sqlite-fetch-row cursor) (sqlite-fetch-row cursor))))'),
                         '(("AAA" "Banks") ("BBB" "Banks") ("CCC" "Oil") ())')

    def test_the_tables_there_are_without_the_workers_own(self):
        shown = self.show("(cloud-database-tables cloud)")
        self.assertIn('"weekly_prices"', shown)
        self.assertIn('"stock_returns"', shown)
        self.assertNotIn("cloud_settings", shown)

    def test_the_tables_are_those_of_the_database_asked_about(self):
        asked = []
        answer = {"tables": [{"name": "t", "columns": [{"name": "c", "type": "TEXT"}]}]}
        with mock.patch.object(lisp_cloud_database, "request", lambda database, method, path, body=None: asked.append(path) or answer):
            for opener in ["cloud-database", "fed-database", "housing-database", "economy-database", "screens-database", "past-screens-database", "insiders-database"]:
                self.assertEqual(self.show("(table-row-count (cloud-database-tables (%s creds)))" % opener), "1")
        self.assertEqual(asked, ["/api/tables"] + ["/api/tables?database=" + name for name in ["fed", "housing", "economy", "screens", "past-screens", "insiders"]])

    def test_the_tables_of_a_database_the_worker_does_not_have_are_an_error_not_another_databases(self):
        self.run_lisp("(define fed (fed-database creds))")           # (the Worker of these tests has only the market history)
        with self.assertRaisesRegex(lisp_core.LispError, "no database called fed"):
            self.run_lisp("(cloud-database-tables fed)")

    def test_the_connection_and_the_database_are_values_and_the_key_is_not_in_them(self):
        self.assertEqual(self.show("(cloud-database? cloud)"), "#t")
        self.assertEqual(self.show("(sqlite-connection? (sqlite-open cloud))"), "#t")
        self.assertNotIn(KEY, self.show("cloud"))
        self.assertIn("127.0.0.1", self.show("cloud"))


class TestTheLibraryOnIt(CloudDatabaseTestCase):

    def test_the_functions_that_read_the_database_give_the_same_answers_from_either(self):
        for call in ["(financial-data-summary %s)", "(industry-returns %s)", "(with-sqlite (conn %s) (time-series conn \"treasury-par\" \"10Y\"))",
                     "(with-sqlite (conn %s) (time-series-table conn '((\"treasury-par\" \"10Y\") (\"sofr\" \"ON\"))))",
                     "(periodic-returns %s :years 1)", "(stock-dividend-history %s)"]:
            self.run_lisp('(load "financial_data.lsp")')
            self.run_lisp('(load "industry_returns.lsp")')
            answers = []
            for database in ("local", "cloud"):
                answers.append(self.show(call % database))
            self.assertEqual(answers[1], answers[0], call)

    def test_a_function_that_would_write_is_refused_and_nothing_is_changed(self):
        self.run_lisp('(load "financial_data.lsp")')
        self.assertLispError('(with-sqlite (conn cloud) (sqlite-execute conn "DELETE FROM weekly_prices"))', "only SELECT")
        self.assertLispError('(with-sqlite (conn cloud) (sqlite-write-table conn "x" (make-table "a" #(1))))', "read-only")
        self.assertLispError('(time-series--replace (sqlite-open cloud) "sofr" (date 2026 1 1) (make-table "date" #("x") "value" #(1.0)))', "only SELECT")
        self.assertEqual(self.run_lisp('(with-sqlite (conn cloud) (table-row-count (sqlite-query conn "SELECT * FROM weekly_prices")))'), 2 * WEEKS)

    def test_the_updaters_own_tables_are_not_served(self):
        self.assertLispError('(with-sqlite (conn cloud) (sqlite-query conn "SELECT * FROM cloud_settings"))', "not served")
        everything = self.show('(with-sqlite (conn cloud) (sqlite-query conn "SELECT * FROM sqlite_master"))')
        self.assertNotIn("the-encrypted-tokens", everything)


class TestPeers(CloudDatabaseTestCase):

    def test_comparable_companies_reads_the_industries_and_market_caps_from_it(self):
        from_file = self.show('(comparable-companies "AAA" :database local)')
        self.assertEqual(self.show('(comparable-companies "AAA" :database cloud)'), from_file)
        self.assertIn("#(BBB)", from_file)

    def test_it_is_the_default_once_use_cloud_database_has_chosen_it(self):
        self.assertLispError('(comparable-companies "AAA")', "no database of market history is set up")
        self.run_lisp("(use-cloud-database creds)")
        self.assertIn("#(BBB)", self.show('(comparable-companies "AAA")'))

    def test_the_credentials_file_alone_names_it_for_compare_companies(self):
        self.assertEqual(lisp_financial_peers.locate_database(None, self.credentials), lisp_cloud_database.cloud_database_fn(self.credentials))
        self.assertIsNone(lisp_financial_peers.locate_database(None, os.path.join(self.folder, "no_such_credentials.json")))

    def test_a_ticker_it_does_not_have_is_an_error_as_with_a_file(self):
        self.assertLispError('(comparable-companies "NOSUCH" :database cloud)', "NOSUCH")


class TestSettingUp(CloudDatabaseTestCase):

    def test_a_sql_mistake_is_sqlites_message(self):
        self.assertLispError('(with-sqlite (conn cloud) (sqlite-query conn "SELECT x FROM nowhere"))', "no such table: nowhere")

    def test_a_wrong_key_is_refused_and_not_shown(self):
        self.write_credentials("not-the-key-at-all")
        try:
            self.run_lisp("(define wrong (cloud-database creds))")
            with self.assertRaises(lisp_core.LispError) as raised:
                self.run_lisp('(with-sqlite (conn wrong) (sqlite-query conn "SELECT 1"))')
        finally:
            self.write_credentials(KEY)
        self.assertIn("did not accept the key", str(raised.exception))
        self.assertNotIn("not-the-key-at-all", str(raised.exception))
        self.assertNotIn(KEY, str(raised.exception))

    def test_the_credentials_must_have_the_address_and_the_key_and_an_https_address(self):
        for entries, message in [({}, "financial_database_url"), ({"financial_database_url": "https://x.example"}, "financial_database_key"),
                                 ({"financial_database_url": "http://x.example", "financial_database_key": "k"}, "must be an https://")]:
            path = os.path.join(self.folder, "other.json")
            with open(path, "w") as f:
                json.dump(entries, f)
            with self.assertRaises(lisp_core.LispError) as raised:
                lisp_cloud_database.cloud_database_fn(path)
            self.assertIn(message, str(raised.exception))
        with open(path, "w") as f:
            json.dump({"financial_database_url": "x.example/", "financial_database_key": "k"}, f)
        self.assertEqual(lisp_cloud_database.cloud_database_fn(path).url, "https://x.example")

    def test_use_cloud_database_sets_the_default_and_is_safe_without_one(self):
        empty = os.path.join(self.folder, "empty.json")
        with open(empty, "w") as f:
            f.write("{}")
        self.assertEqual(lisp_cloud_database.use_cloud_database_fn(empty), False)
        self.assertIsNone(lisp_cloud_database.default_database)
        self.assertEqual(self.show("(cloud-database? (use-cloud-database creds))"), "#t")
        self.assertEqual(lisp_cloud_database.default_database, lisp_cloud_database.cloud_database_fn(self.credentials))

    def test_a_server_that_cannot_be_reached_is_a_network_error_after_three_tries(self):
        sleeps = []
        down = lisp_cloud_database.LispCloudDatabase("http://127.0.0.1:1", "k")
        with mock.patch.object(lisp_cloud_database.time, "sleep", sleeps.append):
            with self.assertRaises(lisp_core.LispError) as raised:
                lisp_cloud_database.run(down, "SELECT 1")
        self.assertEqual(raised.exception.kind, lisp_core.NETWORK)
        self.assertIn("couldn't reach", str(raised.exception))
        self.assertEqual(sleeps, list(lisp_cloud_database.RETRY_SECONDS))

    def test_data_changed_while_the_pages_were_read_is_read_again(self):
        real = lisp_cloud_database.request
        versions = iter(["1", "2", "5", "5", "5", "5", "5", "5", "5"])        # the second page has another version: start again, with the new one

        def changing(database, method, path, body=None):
            answer = real(database, method, path, body)
            if path == "/api/query":
                answer["version"] = next(versions)
            return answer
        with mock.patch.object(lisp_cloud_database, "request", changing), mock.patch.object(lisp_cloud_database.time, "sleep", lambda seconds: None):
            self.assertEqual(self.run_lisp('(with-sqlite (conn cloud) (table-row-count (sqlite-query conn "SELECT * FROM weekly_prices")))'), 2 * WEEKS)

    def test_data_that_keeps_changing_is_an_error(self):
        real = lisp_cloud_database.request
        counter = iter(range(1000))

        def changing(database, method, path, body=None):
            answer = real(database, method, path, body)
            answer["version"] = str(next(counter))
            return answer
        with mock.patch.object(lisp_cloud_database, "request", changing), mock.patch.object(lisp_cloud_database.time, "sleep", lambda seconds: None):
            with self.assertRaises(lisp_core.LispError) as raised:
                self.run_lisp('(with-sqlite (conn cloud) (sqlite-query conn "SELECT * FROM weekly_prices"))')
        self.assertIn("was changed while the answer was being read", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
