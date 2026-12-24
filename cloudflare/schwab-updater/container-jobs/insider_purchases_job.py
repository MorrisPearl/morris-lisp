"""The day's new purchases by insiders, as a container on Cloudflare reads them (job_server.py says how a container works).

It reads what the SEC has and the database insider-purchases hasn't, with lisp_insider_purchases.py: the file of each quarter, once the SEC has published it,
and each Form 4 since. It has them ready a part at a time, and the Worker (src/insider-purchases.js) saves each part as it comes. The state says how many
"parts" there are so far, and they are at /parts/0, /parts/1 and so on:

  {"columns": ["accession", "line", ...],     the columns of the table insider_purchases
   "blocks": ["[[...], ...]", ...],           the purchases: rows of values, in blocks. Each block is itself JSON, as text, no longer than one statement of
                                              the database may be given, so the Worker hands it on as it is
   "count": 8123,                             how many purchases that is
   "quarter": "2026Q3", "first": "2026-07-01", "after": "2026-10-01", "last_filed": "2026-09-30"}        of a quarter's file
   or "forms": [["0001234567-26-000123", "2026-12-23"], ...], "unreadable": []}                          of the forms read one at a time

It is told what it needs in its environment:

  SEC_USER_AGENT     who is asking, as the SEC wants every request to say
  FMP_API_KEY        Financial Modeling Prep's list says which forms have purchases
  DATABASE_URL       the Worker's address and the key to its API, which only reads
  DATABASE_KEY
"""

import json
import tempfile

from job_server import serve, write_credentials           # (first: it says where the interpreter's modules are)

import lisp_cloud_database
import lisp_insider_purchases

WHO = "the daily insider purchases"
MOST_BLOCK_CHARACTERS = 1_000_000               # D1 takes no more than 2 MB as one value


def blocks_of(rows):
    """The rows as JSON lists of no more than MOST_BLOCK_CHARACTERS each."""
    blocks, block, length = [], [], 0
    for text in (json.dumps(row, allow_nan=False) for row in rows):
        if block and length + len(text) > MOST_BLOCK_CHARACTERS:
            blocks.append("[%s]" % ",".join(block))
            block, length = [], 0
        block.append(text)
        length += len(text) + 1                 # (and a comma)
    if block:
        blocks.append("[%s]" % ",".join(block))
    return blocks


def part_for_the_worker(part):
    """A part from lisp_insider_purchases.new_parts, as the Worker takes it."""
    columns = lisp_insider_purchases.COLUMNS
    purchases = part.pop("purchases")
    return {**part, "columns": columns, "count": len(purchases), "blocks": blocks_of([purchase[name] for name in columns] for purchase in purchases)}


def read_purchases(job, environment):
    """The work: every part the database hasn't."""
    with tempfile.TemporaryDirectory() as folder:
        credentials = write_credentials(folder, {"sec_user_agent": environment["SEC_USER_AGENT"],
                                                 "fmp_api_key": environment["FMP_API_KEY"],
                                                 lisp_cloud_database.URL_ENTRY: environment["DATABASE_URL"],
                                                 lisp_cloud_database.KEY_ENTRY: environment["DATABASE_KEY"]})
        database = lisp_insider_purchases.insiders_database(credentials, WHO)
        for number, part in enumerate(lisp_insider_purchases.new_parts(credentials, database, WHO)):
            job.publish("/parts/%d" % number, part_for_the_worker(part), parts=number + 1)


if __name__ == "__main__":
    serve(read_purchases)
