"""The programs that run in containers on Cloudflare (cloudflare/schwab-updater/container-jobs): what they have in common (job_server.py), the month's
company-screen, the day's new purchases by insiders, and the month's look for stocks that no longer trade."""

import json
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_company_screen
import lisp_data_common
import lisp_delisted_stocks
import lisp_insider_purchases
import lisp_schwab
from lisp_core import LispDate, LispError
from lisp_tables import table_from_tuples

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cloudflare", "schwab-updater", "container-jobs")
sys.path.insert(0, FOLDER)

import company_screen_job  # noqa: E402  (found by the line above)
import delisted_stocks_job  # noqa: E402
import insider_purchases_job  # noqa: E402
import job_server  # noqa: E402

ENVIRONMENT = {"SEC_USER_AGENT": "someone", "DATABASE_URL": "https://worker.test", "DATABASE_KEY": "key", "SCHWAB_ACCESS_TOKEN": "token",
               "SCHWAB_ACCESS_EXPIRES": "9e9", "FMP_API_KEY": "fmp-key"}


def answer(job, path):
    """What the job answers to a request: its status, and what its JSON says."""
    status, data = job.answer(path)
    return status, json.loads(data)


def run_quietly(job):
    with mock.patch("traceback.print_exc"):
        job.run(ENVIRONMENT)


class TestTheServer(unittest.TestCase):

    def test_results_are_there_as_soon_as_they_are_published(self):
        seen = []

        def work(job, environment):
            seen.append(answer(job, "/state"))
            job.publish("/parts/0", {"a": 1}, parts=1)
            seen.append(answer(job, "/state"))
            seen.append(answer(job, "/parts/0"))
            raise LispError("the SEC said no")
        job = job_server.Job(work)
        run_quietly(job)
        self.assertEqual(seen, [(200, {"state": "working"}), (200, {"state": "working", "parts": 1}), (200, {"a": 1})])
        self.assertEqual(answer(job, "/state"), (200, {"state": "failed", "error": "the SEC said no", "parts": 1}))
        self.assertEqual(answer(job, "/parts/0"), (200, {"a": 1}))
        self.assertEqual(answer(job, "/parts/1")[0], job_server.HTTP_NOT_FOUND)

    def test_over_http(self):
        job = job_server.Job(lambda job, environment: job.publish("/screen", [1, None], stocks=2))
        run_quietly(job)
        server = job_server.server_for(job, 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def ask(path):
            with urllib.request.urlopen("http://127.0.0.1:%d%s" % (server.server_address[1], path)) as response:
                return json.load(response)
        self.assertEqual(ask("/state"), {"state": "done", "stocks": 2})
        self.assertEqual(ask("/screen"), [1, None])
        with self.assertRaises(urllib.error.HTTPError) as caught:
            ask("/credentials.json")
        caught.exception.close()

    def test_no_block_is_longer_than_the_database_takes(self):
        rows = [[number, "x" * 40] for number in range(100)]
        with mock.patch.object(job_server, "MOST_BLOCK_CHARACTERS", 300):
            blocks = job_server.blocks_of(rows)
        self.assertGreater(len(blocks), 10)
        self.assertLessEqual(max(map(len, blocks)), 302)                                             # (and the two brackets)
        self.assertEqual([row for block in blocks for row in json.loads(block)], rows)

    def test_the_jobs_need_only_the_packages_the_container_installs(self):
        """The container installs what requirements.txt names, and nothing else that this computer happens to have: so nothing that the jobs import may
        need more."""
        with open(os.path.join(FOLDER, "requirements.txt")) as f:
            installed = re.findall(r"^([A-Za-z0-9_]+)==", f.read(), re.MULTILINE)
        self.assertEqual(installed, ["numpy"])
        check = ("import importlib, importlib.abc, importlib.machinery, sys\n"
                 "class OnlyInstalled(importlib.abc.MetaPathFinder):\n"
                 "    def find_spec(self, name, path, target=None):\n"
                 "        spec = importlib.machinery.PathFinder.find_spec(name, path)\n"
                 "        if '.' not in name and name not in %r and spec and 'site-packages' in (spec.origin or ''):\n"
                 "            raise ModuleNotFoundError('not in the container: ' + name, name=name)\n"
                 "sys.meta_path.insert(0, OnlyInstalled())\n"
                 "sys.path.insert(0, %r)\n"
                 "importlib.import_module(sys.argv[1])\n"
                 "print('ready')\n" % (installed, FOLDER))
        for program in ("company_screen_job", "insider_purchases_job", "delisted_stocks_job"):
            result = subprocess.run([sys.executable, "-c", check, program], capture_output=True, text=True, timeout=60)
            self.assertEqual((result.stdout, result.returncode), ("ready\n", 0), result.stderr)


class TestCompanyScreenJob(unittest.TestCase):

    def run_with(self, screen):
        job = job_server.Job(company_screen_job.make_screen)
        with mock.patch.object(lisp_company_screen, "company_screen", screen):
            run_quietly(job)
        return job

    def test_the_screen_as_the_worker_gets_it(self):
        table = table_from_tuples([("A", 12.5, 3, LispDate(2027, 1, 2)), ("B", float("nan"), 4, None)],
                                  ["ticker", "price/earnings", "analysts", "next earnings"])
        job = self.run_with(lambda credentials: table)
        self.assertEqual(answer(job, "/state"), (200, {"state": "done", "stocks": 2}))
        self.assertEqual(answer(job, "/screen"), (200, {
            "columns": [{"name": "ticker", "type": "TEXT"}, {"name": "price/earnings", "type": "REAL"}, {"name": "analysts", "type": "INTEGER"},
                        {"name": "next earnings", "type": "TEXT"}],
            "rows": [["A", 12.5, 3, "2027-01-02"], ["B", None, 4, None]]}))

    def test_what_the_screen_is_given(self):
        seen = {}

        def screen(credentials_path):
            with open(credentials_path) as f:
                seen["credentials"] = json.load(f)
            seen["readable by others"] = os.stat(credentials_path).st_mode & 0o077
            seen["token"] = lisp_schwab.access_token(credentials_path, "test")
            seen["path"] = credentials_path
            lisp_data_common.save_tokens(credentials_path, "Schwab", {"access_token": "token", "access_expires": 0})
            with self.assertRaisesRegex(LispError, "not signed in to Schwab"):                       # (it can't get another)
                lisp_schwab.access_token(credentials_path, "test")
            return table_from_tuples([("A",)], ["ticker"])
        job = self.run_with(screen)
        self.assertEqual(job.state, {"state": "done", "stocks": 1})
        self.assertEqual(seen["credentials"], {"sec_user_agent": "someone", "financial_database_url": "https://worker.test", "financial_database_key": "key"})
        self.assertEqual((seen["readable by others"], seen["token"]), (0, "token"))
        self.assertFalse(os.path.exists(seen["path"]))

    def test_a_failure_is_told(self):
        def screen(credentials_path):
            raise LispError("company-screen: the SEC said no")
        job = self.run_with(screen)
        self.assertEqual(job.state, {"state": "failed", "error": "company-screen: the SEC said no"})
        self.assertEqual(answer(job, "/screen")[0], job_server.HTTP_NOT_FOUND)


def a_purchase(**changes):
    """A purchase as lisp_insider_purchases reads it, with changes."""
    purchase = dict.fromkeys(lisp_insider_purchases.COLUMNS)
    purchase.update({"accession": "A-1", "line": 0, "filed": "2026-12-23", "company": 'Acme "A" Corp', "shares": 1000.0, "footnotes": "An average price."})
    purchase.update(changes)
    return purchase


def names_in(file, before, after):
    """What a file of the Worker has between two texts."""
    with open(os.path.join(FOLDER, "..", file)) as f:
        return f.read().split(before)[1].split(after)[0]


class TestInsiderPurchasesJob(unittest.TestCase):

    def test_the_parts_as_the_worker_gets_them(self):
        seen = {}

        def new_parts(credentials_path, database, who):
            with open(credentials_path) as f:
                seen["credentials"] = json.load(f)
            seen["database"] = (database.url, database.name)
            yield lisp_insider_purchases.quarter_part("2026Q3", [a_purchase(filed="2026-07-02"), a_purchase(filed="2026-09-30", line=1)])
            yield {"forms": [["A-9", "2026-12-23"]], "unreadable": [], "purchases": []}
        job = job_server.Job(insider_purchases_job.read_purchases)
        with mock.patch.object(lisp_insider_purchases, "new_parts", new_parts):
            run_quietly(job)
        self.assertEqual(job.state, {"state": "done", "parts": 2})
        self.assertEqual(seen, {"credentials": {"sec_user_agent": "someone", "fmp_api_key": "fmp-key", "financial_database_url": "https://worker.test",
                                                "financial_database_key": "key"}, "database": ("https://worker.test", "insiders")})
        _, quarter = answer(job, "/parts/0")
        rows = json.loads(quarter.pop("blocks")[0])
        columns = lisp_insider_purchases.COLUMNS
        self.assertEqual(quarter, {"quarter": "2026Q3", "first": "2026-07-01", "after": "2026-10-01", "last_filed": "2026-09-30", "count": 2, "columns": columns})
        self.assertEqual(rows, [[a_purchase(filed="2026-07-02")[name] for name in columns], [a_purchase(filed="2026-09-30", line=1)[name] for name in columns]])
        self.assertEqual(answer(job, "/parts/1"), (200, {"forms": [["A-9", "2026-12-23"]], "unreadable": [], "count": 0, "columns": columns, "blocks": []}))

    def test_the_worker_has_the_same_columns(self):
        """What the container sends, what the Worker expects, and what the database's table has."""
        self.assertEqual(re.findall(r'"(\w+)"', names_in("src/insider-purchases.js", "const COLUMNS = [", "]")), lisp_insider_purchases.COLUMNS)
        table = names_in("insiders-schema.sql", "CREATE TABLE IF NOT EXISTS insider_purchases (", "PRIMARY KEY")
        self.assertEqual(re.findall(r"(\w+) (?:TEXT|INTEGER|REAL)", table), lisp_insider_purchases.COLUMNS)


class TestDelistedStocksJob(unittest.TestCase):

    def test_the_parts_as_the_worker_gets_them(self):
        stock = ["ONE", 1, "ONE INC", "Drug", "Biotechnology", "2026-12-18", 10.5, "bought", 10.5, "2834"]
        seen = {}

        def new_parts(credentials_path, database, who):
            seen["database"] = (database.url, database.name)
            yield {"asked": [[1, "kept: bought"], [3, "it still trades"]], "stocks": [stock], "prices": [["ONE", "2026-12-14", 10.5]]}
        job = job_server.Job(delisted_stocks_job.find_stocks)
        with mock.patch.object(lisp_delisted_stocks, "new_parts", new_parts):
            run_quietly(job)
        self.assertEqual(job.state, {"state": "done", "parts": 1})
        self.assertEqual(seen["database"], ("https://worker.test", None), "the market history")
        self.assertEqual(answer(job, "/parts/0"), (200, {"asked": [[1, "kept: bought"], [3, "it still trades"]], "columns": lisp_delisted_stocks.STOCK_COLUMNS,
                                                         "stocks": [stock], "blocks": ['[["ONE", "2026-12-14", 10.5]]']}))

    def test_the_worker_has_the_same_columns(self):
        self.assertEqual(re.findall(r'"(\w+)"', names_in("src/delisted-stocks.js", "const COLUMNS = [", "]")), lisp_delisted_stocks.STOCK_COLUMNS)
        table = names_in("schema.sql", "CREATE TABLE IF NOT EXISTS delisted_stocks (", ");")
        self.assertEqual(re.findall(r"(\w+) (?:TEXT|INTEGER|REAL)", table), lisp_delisted_stocks.STOCK_COLUMNS)


if __name__ == "__main__":
    unittest.main()
