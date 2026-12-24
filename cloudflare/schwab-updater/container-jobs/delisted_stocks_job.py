"""The stocks that no longer trade, as a container on Cloudflare looks for them once a month (job_server.py says how a container works).

It finds what has changed since the market history was last told, with lisp_delisted_stocks.py (which says how), and has it ready a part at a time; the
Worker (src/delisted-stocks.js) saves each part as it comes. The state says how many "parts" there are so far, and they are at /parts/0, /parts/1 and so on:

  {"asked": [[320193, "it still trades"], ...],     the companies looked at, and what became of each
   "columns": ["ticker", "cik", ...],               the columns of the table delisted_stocks
   "stocks": [["XYZ", 1234567, ...], ...],          those of the companies that are stocks that no longer trade
   "blocks": ["[[...], ...]", ...]}                 their weekly prices, [ticker, week, close], in blocks, each itself JSON, as text (job_server.blocks_of)

It is told what it needs in its environment:

  SEC_USER_AGENT     who is asking, as the SEC wants every request to say
  FMP_API_KEY        Financial Modeling Prep has the companies' profiles and prices
  DATABASE_URL       the Worker's address and the key to its API, which only reads
  DATABASE_KEY
"""

import tempfile

from job_server import blocks_of, serve, write_credentials           # (first: it says where the interpreter's modules are)

import lisp_cloud_database
import lisp_delisted_stocks

WHO = "the monthly look for delisted stocks"


def part_for_the_worker(part):
    """A part from lisp_delisted_stocks.new_parts, as the Worker takes it."""
    return {"asked": part["asked"], "columns": lisp_delisted_stocks.STOCK_COLUMNS, "stocks": part["stocks"], "blocks": blocks_of(part["prices"])}


def find_stocks(job, environment):
    """The work: every part."""
    with tempfile.TemporaryDirectory() as folder:
        credentials = write_credentials(folder, {"sec_user_agent": environment["SEC_USER_AGENT"],
                                                 "fmp_api_key": environment["FMP_API_KEY"],
                                                 lisp_cloud_database.URL_ENTRY: environment["DATABASE_URL"],
                                                 lisp_cloud_database.KEY_ENTRY: environment["DATABASE_KEY"]})
        database = lisp_cloud_database.database_from(credentials, WHO)
        for number, part in enumerate(lisp_delisted_stocks.new_parts(credentials, database, WHO)):
            job.publish("/parts/%d" % number, part_for_the_worker(part), parts=number + 1)


if __name__ == "__main__":
    serve(find_stocks)
