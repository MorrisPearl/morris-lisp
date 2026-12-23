"""lisp_schwab_worker.py: the Schwab sign-in that the Worker on Cloudflare keeps for the Lisp interpreter too. The Worker is the real one
(cloudflare/schwab-updater/src, run by Node on this computer, with the fake Schwab of its own tests: test/serve.js). What the interpreter itself asks Schwab
is answered by a fake here, which takes only the latest token. The tests are skipped where there is no Node (22 or later)."""

import io
import json
import shutil
import sqlite3
import subprocess
import tempfile
import urllib.error
import urllib.request

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_schwab
import lisp_schwab_worker

WORKER = os.path.join(HERE, "..", "cloudflare", "schwab-updater")
DATABASE_KEY = "the-key-to-the-database"
SIGN_IN_KEY = "the-key-to-the-sign-in"
PAGE_CELLS = "400"


class TestRefusedToken(LispTestCase):

    def test_only_http_401_says_that_schwab_did_not_take_the_token(self):
        for status, refused in [(401, True), (403, False), (500, False)]:
            answer = urllib.error.HTTPError("https://api.schwabapi.com/x", status, "no", {}, io.BytesIO(b"{}"))
            with mock.patch.object(urllib.request, "urlopen", side_effect=answer), self.assertRaises(lisp_core.LispError) as caught:
                lisp_schwab.schwab_request("GET", "https://api.schwabapi.com/x", "schwab-get", {})
            self.assertEqual(isinstance(caught.exception, lisp_schwab.SchwabRefusedToken), refused, status)


@unittest.skipUnless(shutil.which("node"), "needs Node, to run the Worker")
class TestSchwabWorker(LispTestCase):

    def setUp(self):
        super().setUp()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        database = os.path.join(self.folder, "finance.db")
        connection = sqlite3.connect(database)
        with open(os.path.join(WORKER, "schema.sql")) as schema:
            connection.executescript(schema.read())
        connection.close()
        self.server = subprocess.Popen(["node", os.path.join(WORKER, "test", "serve.js"), database, DATABASE_KEY, PAGE_CELLS, SIGN_IN_KEY],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(self.stop_server)
        self.url = "http://127.0.0.1:%d" % json.loads(self.server.stdout.readline())["port"]
        self.credentials = os.path.join(self.folder, "credentials.json")
        self.write_credentials()
        self.env[lisp_core.Symbol("creds")] = lisp_core.LispString(self.credentials)

        self.refused = set()            # the tokens the fake Schwab no longer takes
        self.used = []                  # the token of each request to it
        self.worker_requests = []       # the address of each request to the Worker
        self.patch(lisp_schwab, "schwab_request", self.fake_schwab)
        self.patch(lisp_schwab, "has_web_engine", lambda: True)
        self.patch(lisp_schwab, "login_in_window", lambda url, callback: callback + "/?code=good-code%40&session=s")
        real_request = lisp_schwab_worker.worker_request
        self.patch(lisp_schwab_worker, "worker_request",
                   lambda worker, path, body, who: self.worker_requests.append(path) or real_request(worker, path, body, who))

    def patch(self, module, name, value):
        patcher = mock.patch.object(module, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def stop_server(self):
        if self.server.poll() is None:
            self.server.stdin.close()
            self.server.wait(timeout=10)
        self.server.stdout.close()

    def write_credentials(self, **changes):
        entries = {"Schwab_Client_ID": "the-id", "Schwab_Client_Secret": "the-secret", "financial_database_url": self.url,
                   "financial_database_key": DATABASE_KEY, "schwab_sign_in_key": SIGN_IN_KEY, **changes}
        with open(self.credentials, "w") as f:
            json.dump({name: value for name, value in entries.items() if value is not None}, f)

    def fake_schwab(self, method, url, who, headers, body=None):
        self.assertNotIn("/oauth/", url, "the interpreter must leave the tokens to the Worker")
        token = headers["Authorization"].replace("Bearer ", "")
        self.used.append(token)
        if token in self.refused:
            raise lisp_schwab.SchwabRefusedToken("%s: Schwab says (HTTP 401): no" % who)
        return 200, {}, []

    def saved(self):
        with open(lisp_schwab.token_file(self.credentials)) as f:
            return json.load(f)

    def test_signing_in_here_signs_in_the_worker_and_nothing_of_it_is_kept_here(self):
        self.assertLispError("(schwab-accounts creds)", "not signed in to Schwab -- sign in again with (schwab-login creds), or on the page " + self.url)
        self.assertShows("(schwab-login creds)", "#t")
        self.assertFalse(os.path.exists(lisp_schwab.token_file(self.credentials)))
        self.run_lisp('(schwab-get creds "/trader/v1/accounts")')
        self.assertEqual(self.used, ["access-1"])
        self.assertEqual(sorted(self.saved()), ["access_expires", "access_token"])              # (no refresh token)
        self.assertEqual(oct(os.stat(lisp_schwab.token_file(self.credentials)).st_mode & 0o777), "0o600")

    def test_the_worker_is_asked_only_when_the_token_has_run_out(self):
        self.run_lisp("(schwab-login creds)")
        for _ in range(3):
            self.run_lisp('(schwab-get creds "/trader/v1/accounts")')
        self.assertEqual(self.worker_requests, ["/schwab/sign-in", "/schwab/token"])
        lisp_schwab.save_tokens(self.credentials, dict(self.saved(), access_expires=0))          # half an hour later
        self.run_lisp('(schwab-get creds "/trader/v1/accounts")')
        self.assertEqual(self.worker_requests[2:], ["/schwab/token"])

    def test_a_token_schwab_refuses_is_replaced_once(self):
        self.run_lisp("(schwab-login creds)")
        self.run_lisp('(schwab-get creds "/trader/v1/accounts")')
        self.refused = {"access-1"}                              # (a sign-in on the Worker's page ended it, say)
        self.run_lisp('(schwab-get creds "/trader/v1/accounts")')
        self.assertEqual(self.used, ["access-1", "access-1", "access-2"])
        self.refused = {"access-2", "access-3"}                  # (and if the next is refused too, it says so)
        self.assertLispError('(schwab-get creds "/trader/v1/accounts")', "HTTP 401")
        self.assertEqual(self.used[3:], ["access-2", "access-3"])

    def test_a_sign_in_made_here_before_is_not_used(self):
        lisp_schwab.save_tokens(self.credentials, {"access_token": "old", "refresh_token": "old-refresh", "access_expires": 9e9, "refresh_expires": 9e9})
        self.assertLispError("(schwab-accounts creds)", "not signed in")
        self.run_lisp("(schwab-login creds)")
        self.run_lisp('(schwab-get creds "/trader/v1/accounts")')
        self.assertEqual(self.used, ["access-1"])

    def test_without_the_key_the_interpreter_signs_in_by_itself(self):
        self.run_lisp("(schwab-login creds)")
        self.run_lisp('(schwab-get creds "/trader/v1/accounts")')
        self.write_credentials(schwab_sign_in_key=None)
        lisp_schwab.save_tokens(self.credentials, dict(self.saved(), access_expires=0))          # (once the Worker's last token has run out)
        asked = len(self.worker_requests)
        self.assertLispError("(schwab-accounts creds)", "not signed in to Schwab -- sign in with (schwab-login creds)")       # (the Worker's token is no sign-in)
        self.assertEqual(len(self.worker_requests), asked)

    def test_a_wrong_key_an_address_in_the_clear_and_no_worker(self):
        self.write_credentials(schwab_sign_in_key=DATABASE_KEY)
        with self.assertRaises(lisp_core.LispError) as caught:
            self.run_lisp("(schwab-accounts creds)")
        self.assertIn("did not accept the key", str(caught.exception))
        self.assertNotIn(DATABASE_KEY, str(caught.exception))
        self.write_credentials(financial_database_url="http://example.com")
        self.assertLispError("(schwab-accounts creds)", "must be an https:// address")
        self.write_credentials(financial_database_url=None)
        self.assertLispError("(schwab-accounts creds)", "financial_database_url")
        self.write_credentials()
        self.stop_server()
        with self.assertRaises(lisp_core.LispError) as caught:
            self.run_lisp("(schwab-accounts creds)")
        self.assertIn("couldn't reach the Worker", str(caught.exception))
        self.assertEqual(caught.exception.kind, lisp_core.NETWORK)


if __name__ == "__main__":
    unittest.main()
