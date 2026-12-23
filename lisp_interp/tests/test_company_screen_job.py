"""The program that makes the month's company-screen in a container on Cloudflare (cloudflare/schwab-updater/screen-container/company_screen_job.py)."""

import importlib.util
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
import lisp_schwab
from lisp_core import LispDate, LispError
from lisp_tables import table_from_tuples

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cloudflare", "schwab-updater", "screen-container")
ENVIRONMENT = {"SEC_USER_AGENT": "someone", "DATABASE_URL": "https://worker.test", "DATABASE_KEY": "key", "SCHWAB_ACCESS_TOKEN": "token",
               "SCHWAB_ACCESS_EXPIRES": "9e9"}


def job_module():
    spec = importlib.util.spec_from_file_location("company_screen_job", os.path.join(FOLDER, "company_screen_job.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestCompanyScreenJob(unittest.TestCase):

    def setUp(self):
        self.program = job_module()
        self.job = self.program.Job()

    def run_with(self, screen):
        with mock.patch.object(lisp_company_screen, "company_screen", screen), mock.patch("traceback.print_exc"):
            self.job.run(ENVIRONMENT)

    def test_the_screen_as_the_worker_gets_it(self):
        table = table_from_tuples([("A", 12.5, 3, LispDate(2027, 1, 2)), ("B", float("nan"), 4, None)],
                                  ["ticker", "price/earnings", "analysts", "next earnings"])
        self.assertEqual(self.job.answer("/screen")[0], self.program.HTTP_NOT_FOUND)                   # (not done yet)
        self.assertEqual(self.job.answer("/state"), (200, {"state": "working"}))
        self.run_with(lambda credentials: table)
        server = self.program.server_for(self.job, 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def ask(path):
            with urllib.request.urlopen("http://127.0.0.1:%d%s" % (server.server_address[1], path)) as answer:
                return json.load(answer)
        self.assertEqual(ask("/state"), {"state": "done", "stocks": 2})
        self.assertEqual(ask("/screen"), {
            "columns": [{"name": "ticker", "type": "TEXT"}, {"name": "price/earnings", "type": "REAL"}, {"name": "analysts", "type": "INTEGER"},
                        {"name": "next earnings", "type": "TEXT"}],
            "rows": [["A", 12.5, 3, "2027-01-02"], ["B", None, 4, None]]})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            ask("/credentials.json")
        caught.exception.close()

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
        self.run_with(screen)
        self.assertEqual(self.job.state, {"state": "done", "stocks": 1})
        self.assertEqual(seen["credentials"], {"sec_user_agent": "someone", "financial_database_url": "https://worker.test", "financial_database_key": "key"})
        self.assertEqual((seen["readable by others"], seen["token"]), (0, "token"))
        self.assertFalse(os.path.exists(seen["path"]))

    def test_a_failure_is_told(self):
        def screen(credentials_path):
            raise LispError("company-screen: the SEC said no")
        self.run_with(screen)
        self.assertEqual(self.job.state, {"state": "failed", "error": "company-screen: the SEC said no"})
        self.assertEqual(self.job.answer("/screen")[0], self.program.HTTP_NOT_FOUND)

    def test_it_needs_only_the_packages_the_container_installs(self):
        """The container installs what requirements.txt names, and nothing else that this computer happens to have: so nothing that
        company-screen imports may need more."""
        with open(os.path.join(FOLDER, "requirements.txt")) as f:
            installed = re.findall(r"^([A-Za-z0-9_]+)==", f.read(), re.MULTILINE)
        self.assertEqual(installed, ["numpy"])
        check = ("import importlib.abc, importlib.machinery, sys\n"
                 "class OnlyInstalled(importlib.abc.MetaPathFinder):\n"
                 "    def find_spec(self, name, path, target=None):\n"
                 "        spec = importlib.machinery.PathFinder.find_spec(name, path)\n"
                 "        if '.' not in name and name not in %r and spec and 'site-packages' in (spec.origin or ''):\n"
                 "            raise ModuleNotFoundError('not in the container: ' + name, name=name)\n"
                 "sys.meta_path.insert(0, OnlyInstalled())\n"
                 "sys.path.insert(0, %r)\n"
                 "import company_screen_job\n"
                 "print('ready')\n" % (installed, FOLDER))
        result = subprocess.run([sys.executable, "-c", check], capture_output=True, text=True, timeout=60)
        self.assertEqual((result.stdout, result.returncode), ("ready\n", 0), result.stderr)


if __name__ == "__main__":
    unittest.main()
