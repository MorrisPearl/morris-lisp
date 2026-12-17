"""One Schwab sign-in for two computers: the Worker on Cloudflare keeps it, and the Lisp interpreter asks the Worker for a token when it needs one.

Schwab keeps only the latest sign-in of an app. The Worker in cloudflare/schwab-updater, which brings the database up to date every morning, and the
functions of lisp_schwab.py use the same app, so if each had a sign-in of its own, whichever signed in last would lock the other out. Instead there is one,
and the Worker has it (its handout.js):

  - (schwab-login creds) shows Schwab's sign-in page here, as ever. The code it ends with, which can be used once, is sent to the Worker, which trades it
    for the tokens. Signing in on the Worker's own page does the same.
  - A function that needs Schwab asks the Worker for an access token, good for 30 minutes at most, and keeps it (in schwab_tokens.json) until it runs out.

So the refresh token, which is good for the 7 days, is never on this computer. The credentials file has these entries:

    "financial_database_url": "https://schwab-updater.your-name.workers.dev"
    "schwab_sign_in_key": "the key the Worker was given (the secret SCHWAB_SIGN_IN_KEY)"

(cloudflare/schwab-updater/set-schwab-sign-in-key.sh makes a key, gives it to the Worker, and writes the second.) Without a schwab_sign_in_key, lisp_schwab.py
signs in by itself and keeps the tokens here. WHOEVER HAS THE KEY CAN TRADE IN THE SCHWAB ACCOUNTS, from anywhere: it is not the key to the database, and only
a computer that uses Schwab should have it. It is never shown in an error.
"""

import collections
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from lisp_cloud_database import HTTP_UNAUTHORIZED, USER_AGENT, error_text, worker_address
from lisp_core import NETWORK, LispError, lisp_error_of_kind
from lisp_data_common import credential, load_tokens, save_tokens, token_file
from lisp_http import unavailable

KEY_ENTRY = "schwab_sign_in_key"
TIMEOUT_SECONDS = 60                # (the Worker may have to ask Schwab first)
HTTP_SIGN_IN_NEEDED = 409           # the Worker's answer when its sign-in is missing, has run out, or was refused

SignInWorker = collections.namedtuple("SignInWorker", ["url", "key"])


def sign_in_worker(credentials_path, who):
    """The Worker that keeps the Schwab sign-in, if the credentials file has a key to it, or None."""
    key = credential(credentials_path, KEY_ENTRY, who)
    if not key:
        return None
    return SignInWorker(worker_address(credentials_path, who), key)


def worker_request(worker, path, body, who):
    """The Worker's answer to a request, as what its JSON says."""
    request = urllib.request.Request(worker.url + path, data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"Authorization": "Bearer " + worker.key, "Content-Type": "application/json", "User-Agent": USER_AGENT})
    host = urllib.parse.urlparse(worker.url).netloc
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as answer:
            return json.loads(answer.read())
    except urllib.error.HTTPError as problem:
        status, detail = problem.code, error_text(problem)
        if status == HTTP_SIGN_IN_NEEDED:
            raise LispError("%s: %s -- sign in again with (schwab-login creds), or on the page %s" % (who, detail, worker.url))
        if status == HTTP_UNAUTHORIZED:
            raise LispError("%s: the Worker on Cloudflare (%s) did not accept the key: the credentials file's %s must be its SCHWAB_SIGN_IN_KEY"
                            % (who, host, KEY_ENTRY))
        raise lisp_error_of_kind("%s: the Worker on Cloudflare (%s), which keeps the Schwab sign-in, says (HTTP %d): %s" % (who, host, status, detail),
                                 NETWORK if unavailable(status) else None)
    except (urllib.error.URLError, OSError, ValueError) as problem:
        raise lisp_error_of_kind("%s: couldn't reach the Worker on Cloudflare (%s), which keeps the Schwab sign-in: %s"
                                 % (who, host, getattr(problem, "reason", problem)), NETWORK)


def saved_token(credentials_path, who):
    """The access token the Worker gave before, with when it runs out, or None. (A file with a refresh token is of a sign-in made before the Worker kept
    it, which is over: it is not used, and the next token takes its place.)"""
    try:
        tokens = load_tokens(credentials_path, "Schwab", who)
    except LispError:
        return None
    return None if tokens.get("refresh_token") else tokens


def access_token(worker, credentials_path, who, refused=None):
    """A current access token: the saved one, or -- if it has run out, or is the one Schwab has refused -- another from the Worker."""
    saved = saved_token(credentials_path, who)
    if saved and time.time() < saved["access_expires"] and saved["access_token"] != refused:
        return saved["access_token"]
    tokens = worker_request(worker, "/schwab/token", {"refused": refused} if refused else {}, who)
    save_tokens(credentials_path, "Schwab", tokens)
    return tokens["access_token"]


def finish_sign_in(worker, credentials_path, code, callback, who):
    """Sends the Worker the code that Schwab's sign-in page ended with. The tokens saved here before are of no more use."""
    worker_request(worker, "/schwab/sign-in", {"code": code, "callback": callback}, who)
    path = token_file(credentials_path, "Schwab")
    if os.path.exists(path):
        os.remove(path)
