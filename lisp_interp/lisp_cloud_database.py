"""The database of market history on Cloudflare, read from the Lisp interpreter: (cloud-database creds) is the database, and anything that takes a
database path -- sqlite-open, with-sqlite, industry-returns, periodic-returns, comparable-companies -- takes it in place of the path of a file.

The database is the one the Cloudflare Worker in cloudflare/schwab-updater keeps up to date every morning (the market data, and the stocks' prices,
dividends and returns from Schwab), and serves, read-only, over HTTPS (its api.js). This is the client. A query is sent to the Worker as text, with its
values to bind, and comes back a page at a time; the pages are put together here, and look to the rest of the interpreter like the rows of a cursor of
SQLite's own, so every function that reads the database works the same on this one as on a file. Writing is not served: the Worker's own update does that.

The credentials file has two entries for it:

    "financial_database_url": "https://schwab-updater.your-name.workers.dev"
    "financial_database_key": "the key the Worker was given (the secret DATABASE_KEY)"

(cloudflare/schwab-updater/set-database-key.sh makes a key, gives it to the Worker, and writes both entries.) The key is never shown: not in an error,
and not when the database is printed.
"""

import gzip
import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

from lisp_core import NETWORK, LispDate, LispError, LispString, NIL, lisp_error_of_kind
from lisp_data_common import credential
from lisp_tables import make_table_value
from lisp_tables import column_vector

URL_ENTRY = "financial_database_url"
KEY_ENTRY = "financial_database_key"
USER_AGENT = "morris-lisp (https://github.com/MorrisPearl/morris-lisp)"
TIMEOUT_SECONDS = 120               # a page of a big answer may take a while
TRIES = 3                           # of a request that fails in a way that may pass
RETRY_SECONDS = (2, 6)              # how long to wait before the second and the third try
READ_TRIES = 3                      # of a whole answer, if the data was changed (by the daily update) while its pages were being read
ERROR_BYTES = 2000                  # how much of an error's text is looked at
CHANGED_SECONDS = 5                 # how long to wait, then
HTTP_UNAUTHORIZED = 401
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")      # (a Worker run on this computer, for trying)
MAY_PASS = (408, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524)


class LispCloudDatabase:
    """The database on Cloudflare, from (cloud-database creds): where it is, and the key to it. A value in Lisp like a file's path."""

    def __init__(self, url, key, name=None):
        self.url = url
        self.key = key
        self.name = name            # None: the market history; "fed", "housing" ...: another (OTHER_DATABASES in the Worker's api.js)

    def __repr__(self):
        host = urllib.parse.urlparse(self.url).netloc or self.url                                  # (never the key)
        return "#<cloud-database %s>" % (host if self.name is None else "%s %s" % (host, self.name))

    def __eq__(self, other):
        return isinstance(other, LispCloudDatabase) and (other.url, other.name) == (self.url, self.name)

    def __hash__(self):
        return hash((self.url, self.name))


class LispCloudConnection:
    """An open connection to the database on Cloudflare, from (sqlite-open database). There is nothing to open: each query is a request."""

    def __init__(self, database):
        self.database = database

    def __repr__(self):
        return "#<sqlite-connection %r>" % (self.database,)


class CloudCursor:
    """The rows of an answer, as sqlite3's cursor has them: description (the names of the columns), iteration, and fetchone."""

    def __init__(self, columns, rows):
        self.description = [(name, None, None, None, None, None, None) for name in columns] if columns else None
        self.rows = rows
        self.position = 0

    def __iter__(self):
        while self.position < len(self.rows):
            self.position += 1
            yield tuple(self.rows[self.position - 1])

    def fetchone(self):
        if self.position >= len(self.rows):
            return None
        self.position += 1
        return tuple(self.rows[self.position - 1])


# ---------------------------------------------------------------------------
# The request
# ---------------------------------------------------------------------------

def host_of(database):
    return urllib.parse.urlparse(database.url).netloc or database.url


def error_text(problem):
    """What the Worker said was wrong, from an HTTP error: its "error" field, or the start of its answer."""
    try:
        raw = problem.read()
        if problem.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        body = raw[:ERROR_BYTES].decode("utf-8", errors="replace")
    except (OSError, EOFError):
        body = ""
    finally:
        problem.close()
    try:
        return str(json.loads(body)["error"])
    except (ValueError, KeyError, TypeError):
        return body.strip()[:300] or str(problem.reason)


def request(database, method, path, body=None):
    """The answer of the Worker to a request, as what its JSON says. A request that fails in a way that may pass (no answer, a dropped connection, the
    server's own trouble) is tried again, twice."""
    headers = {"Authorization": "Bearer " + database.key, "Accept": "application/json", "Accept-Encoding": "gzip", "User-Agent": USER_AGENT}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    for attempt in range(TRIES):
        last = attempt == TRIES - 1
        try:
            with urllib.request.urlopen(urllib.request.Request(database.url + path, data=data, headers=headers, method=method), timeout=TIMEOUT_SECONDS) as answer:
                raw = answer.read()
                if answer.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return json.loads(raw)
        except urllib.error.HTTPError as problem:
            status, detail = problem.code, error_text(problem)
            if status in MAY_PASS and not last:
                time.sleep(RETRY_SECONDS[attempt])
                continue
            if status == HTTP_UNAUTHORIZED:
                raise LispError("the database on Cloudflare (%s) did not accept the key: the credentials file's %s must be the Worker's DATABASE_KEY"
                                % (host_of(database), KEY_ENTRY))
            raise lisp_error_of_kind("sqlite: %s" % detail if status < 500 else "the database on Cloudflare (%s) answered HTTP %d: %s" % (host_of(database), status, detail),
                                     NETWORK if status in MAY_PASS else None)
        except (urllib.error.URLError, OSError, ValueError) as problem:
            if not last:
                time.sleep(RETRY_SECONDS[attempt])
                continue
            raise lisp_error_of_kind("couldn't reach the database on Cloudflare (%s): %s" % (host_of(database), getattr(problem, "reason", problem)), NETWORK)


def bound(value):
    """A value to bind to a "?", as JSON can say it: NULL for '() and for a number that is not one, a date as its YYYY-MM-DD text."""
    if value is NIL or value is None:
        return None
    if isinstance(value, LispDate):
        return value.date.isoformat()
    if isinstance(value, str):
        return str(value)
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


# Some functions that only read make sure first that the tables they read are there (CREATE TABLE IF NOT EXISTS ...). The database on Cloudflare has them all
# (the Worker's schema.sql), so there is nothing to make, and the request is not sent: it would be refused, as a write.
MAKES_A_TABLE_IF_MISSING = re.compile(r"^\s*CREATE\s+(TABLE|INDEX)\s+IF\s+NOT\s+EXISTS\b", re.IGNORECASE)


def run(database, sql, values=()):
    """The cursor of a SELECT on the database on Cloudflare: its whole answer, got a page at a time. If the data is changed while the pages come (the daily
    update), the answer is asked for again, from the start."""
    if MAKES_A_TABLE_IF_MISSING.match(str(sql)):
        return CloudCursor([], [])
    parameters = [bound(value) for value in values]
    for attempt in range(READ_TRIES):
        columns, rows, version, offset = [], [], None, 0
        while True:
            body = {"sql": str(sql), "params": parameters, "offset": offset}
            if database.name is not None:
                body["database"] = database.name
            answer = request(database, "POST", "/api/query", body)
            if version is None:
                columns, version = answer["columns"], answer["version"]
            elif answer["version"] != version:
                break                                                    # (changed: start again)
            rows.extend(answer["rows"])
            if answer["next"] is None:
                return CloudCursor(columns, rows)
            offset = answer["next"]                                      # (a number of rows, or a row number: whatever the Worker says, it is sent back)
        if attempt < READ_TRIES - 1:
            time.sleep(CHANGED_SECONDS)
    raise lisp_error_of_kind("the data on Cloudflare was changed while the answer was being read (the daily update): ask again in a few minutes", NETWORK)


# ---------------------------------------------------------------------------
# For Lisp
# ---------------------------------------------------------------------------

default_database = None             # what use-cloud-database chose: the database that functions with a :database option use when it is not given


def worker_address(credentials_path, who, needed=True):
    """The address of the Worker on Cloudflare, from the credentials file; with needed False, None if it does not say."""
    url = credential(credentials_path, URL_ENTRY, who, "the address of the database on Cloudflare" if needed else None)
    if not url:
        return None
    if "://" not in url:
        url = "https://" + url
    parts = urllib.parse.urlparse(url)
    if parts.scheme != "https" and parts.hostname not in LOCAL_HOSTS:         # (the key goes with every request: not in the clear)
        raise LispError("%s: the credentials file's %s must be an https:// address, not %s" % (who, URL_ENTRY, url.split("://")[0] + "://"))
    return url.rstrip("/")


def database_from(credentials_path, who, needed=True):
    """The database the credentials file names; with needed False, None if it does not say."""
    url = worker_address(credentials_path, who, needed)
    key = credential(credentials_path, KEY_ENTRY, who, "the key to it (the Worker's DATABASE_KEY)" if needed else None)
    return LispCloudDatabase(url, key) if url and key else None


def cloud_database_fn(credentials_path):
    """(cloud-database creds) -- the database of market history on Cloudflare (the Worker in cloudflare/schwab-updater, which brings it up to date every
    morning): a value to give where a database path goes -- sqlite-open, with-sqlite, industry-returns, periodic-returns, return-components,
    rate-changes, financial-data-summary, :database. It is read-only. The credentials file has its address and key (financial_database_url,
    financial_database_key)."""
    return database_from(credentials_path, "cloud-database")


def use_cloud_database_fn(credentials_path):
    """(use-cloud-database creds) -- makes the database on Cloudflare the one that functions with a :database option (comparable-companies,
    compare-companies) use when they are not given one. Returns the database, or #f if the credentials file does not name one (so that it is
    safe in init.lsp)."""
    global default_database
    try:
        database = database_from(credentials_path, "use-cloud-database", needed=False)
    except LispError:
        database = None
    if database is not None:
        default_database = database
    return database if database is not None else False


def cloud_database_tables_fn(database):
    """(cloud-database-tables database) -- what there is to ask a database on Cloudflare about, whichever of them it is (cloud-database, fed-database,
    housing-database, economy-database, screens-database, past-screens-database, insiders-database, stores-database): a table with a row for each column of
    each table, with its table, column and type."""
    if not isinstance(database, LispCloudDatabase):
        raise LispError("cloud-database-tables: not a cloud database, from (cloud-database creds): %r" % (database,))
    path = "/api/tables" if database.name is None else "/api/tables?" + urllib.parse.urlencode({"database": database.name})
    found = request(database, "GET", path)["tables"]
    rows = [(table["name"], column["name"], column["type"]) for table in found for column in table["columns"]]
    return make_table_value([(name, column_vector([LispString(row[index]) for row in rows]))
                             for index, name in enumerate(["table", "column", "type"])])


BUILTINS = {
    "cloud-database": cloud_database_fn,
    "use-cloud-database": use_cloud_database_fn,
    "cloud-database?": lambda x: isinstance(x, LispCloudDatabase),
    "cloud-database-tables": cloud_database_tables_fn,
}
