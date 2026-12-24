"""The month's company-screen, as a container on Cloudflare makes it (job_server.py says how a container works).

It makes the table of every company with the same Python as (company-screen creds) in the Lisp interpreter, and the Worker (src/company-screen.js) puts it
in the database company-screens. When the state is "done", it says how many stocks there are, and the table is at

  /screen   {"columns": [{"name": "ticker", "type": "TEXT"}, ...], "rows": [["AAPL", ...], ...]}

It is told what it needs in its environment:

  SEC_USER_AGENT          who is asking, as the SEC wants every request to say
  DATABASE_URL            the Worker's address and the key to its API, which only reads
  DATABASE_KEY
  SCHWAB_ACCESS_TOKEN     good for 30 minutes at most, and when it runs out (seconds since 1970). It is never given the sign-in itself, so it can't get
  SCHWAB_ACCESS_EXPIRES   another.
"""

import tempfile

from job_server import serve, write_credentials           # (first: it says where the interpreter's modules are)

import lisp_cloud_database
import lisp_company_screen
import lisp_data_common
import lisp_sqlite
import lisp_tables

WHO = "the monthly company-screen"


def table_as_data(table):
    """A Lisp table as JSON can say it: its columns, with the types SQLite would give them, and its rows, with None for what is missing."""
    columns = lisp_tables.table_columns(table, WHO)
    values = [[lisp_sqlite.sql_value(value) for value in vector.items.tolist()] for _, vector in columns]
    return {"columns": [{"name": str(name), "type": lisp_sqlite.sql_type_of(vector)} for name, vector in columns],
            "rows": [list(row) for row in zip(*values)]}


def make_screen(job, environment):
    """The work: the screen of every company."""
    with tempfile.TemporaryDirectory() as folder:
        credentials = write_credentials(folder, {"sec_user_agent": environment["SEC_USER_AGENT"],
                                                 lisp_cloud_database.URL_ENTRY: environment["DATABASE_URL"],
                                                 lisp_cloud_database.KEY_ENTRY: environment["DATABASE_KEY"]})
        lisp_data_common.save_tokens(credentials, "Schwab", {"access_token": environment["SCHWAB_ACCESS_TOKEN"],         # (beside the credentials,
                                                             "access_expires": float(environment["SCHWAB_ACCESS_EXPIRES"])})      # as on the Mac)
        screen = table_as_data(lisp_company_screen.company_screen(credentials))
    job.publish("/screen", screen, stocks=len(screen["rows"]))


if __name__ == "__main__":
    serve(make_screen)
