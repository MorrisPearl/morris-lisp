"""The month's company-screen, as a container on Cloudflare makes it.

The Worker (src/company-screen.js) starts a container once a month, which fetches this repository from GitHub and runs this program. It makes the table of
every company with the same Python as (company-screen creds) in the Lisp interpreter, and holds it for the Worker, which asks for it and puts it in the
database company-screens. The container itself can't write to any database.

It answers two requests, on PORT:

  GET /state    {"state": "working"}, {"state": "failed", "error": "..."}, or {"state": "done", "stocks": 4593}
  GET /screen   {"columns": [{"name": "ticker", "type": "TEXT"}, ...], "rows": [["AAPL", ...], ...]}, once the state is "done"

It is told what it needs in its environment:

  SEC_USER_AGENT          who is asking, as the SEC wants every request to say
  DATABASE_URL            the Worker's address and the key to its API, which only reads
  DATABASE_KEY
  SCHWAB_ACCESS_TOKEN     good for 30 minutes at most, and when it runs out (seconds since 1970). It is never given the sign-in itself, so it can't get
  SCHWAB_ACCESS_EXPIRES   another.
"""

import http.server
import json
import os
import sys
import tempfile
import threading
import traceback

LISP_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lisp_interp")
sys.path.insert(0, LISP_FOLDER)

import lisp_cloud_database  # noqa: E402  (found by the line above)
import lisp_company_screen  # noqa: E402
import lisp_data_common  # noqa: E402
import lisp_sqlite  # noqa: E402
import lisp_tables  # noqa: E402

PORT = 8080
HTTP_OK = 200
HTTP_NOT_FOUND = 404
WHO = "the monthly company-screen"


def write_credentials(folder, environment):
    """A credentials file with only what the screen needs, and the Schwab token beside it, where the interpreter looks for them. Returns its path."""
    path = os.path.join(folder, "credentials.json")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)          # (readable only by this user)
    with os.fdopen(descriptor, "w") as f:
        json.dump({"sec_user_agent": environment["SEC_USER_AGENT"],
                   lisp_cloud_database.URL_ENTRY: environment["DATABASE_URL"],
                   lisp_cloud_database.KEY_ENTRY: environment["DATABASE_KEY"]}, f)
    lisp_data_common.save_tokens(path, "Schwab", {"access_token": environment["SCHWAB_ACCESS_TOKEN"],
                                                  "access_expires": float(environment["SCHWAB_ACCESS_EXPIRES"])})
    return path


def table_as_data(table):
    """A Lisp table as JSON can say it: its columns, with the types SQLite would give them, and its rows, with None for what is missing."""
    columns = lisp_tables.table_columns(table, WHO)
    values = [[lisp_sqlite.sql_value(value) for value in vector.items.tolist()] for _, vector in columns]
    return {"columns": [{"name": str(name), "type": lisp_sqlite.sql_type_of(vector)} for name, vector in columns],
            "rows": [list(row) for row in zip(*values)]}


def make_screen(environment):
    """The screen of every company, as data."""
    with tempfile.TemporaryDirectory() as folder:
        return table_as_data(lisp_company_screen.company_screen(write_credentials(folder, environment)))


class Job:
    """The one screen this container makes: how far it is, and the screen when it is done."""

    def __init__(self):
        self.state = {"state": "working"}
        self.screen = None

    def run(self, environment):
        try:
            self.screen = make_screen(environment)
            self.state = {"state": "done", "stocks": len(self.screen["rows"])}
        except Exception as problem:            # (whatever it was, the Worker has to be told, and writes it in its log)
            traceback.print_exc()
            self.state = {"state": "failed", "error": str(problem) or type(problem).__name__}

    def answer(self, path):
        """The answer to a request: its HTTP status, and what it says."""
        if path == "/state":
            return HTTP_OK, self.state
        if path == "/screen" and self.screen is not None:
            return HTTP_OK, self.screen
        return HTTP_NOT_FOUND, {"error": "there is nothing at that address"}


def server_for(job, port):
    """A web server that gives the job's answers."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            status, body = job.answer(self.path)
            data = json.dumps(body, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *arguments):          # (the Worker asks every half minute: not worth a line each)
            pass

    return http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)


def main():
    job = Job()
    threading.Thread(target=job.run, args=(dict(os.environ),), daemon=True).start()
    server_for(job, PORT).serve_forever()


if __name__ == "__main__":
    main()
