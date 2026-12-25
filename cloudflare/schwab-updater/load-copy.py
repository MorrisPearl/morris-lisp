#!/usr/bin/env python3
"""Puts a copy of a table, from those that src/database-copies.js makes each month in Cloudflare's file storage (R2), into a D1 database.

    python3 load-copy.py                                              the copies there are
    python3 load-copy.py finance price_targets finance                the newest copy of that table of finance, into finance
    python3 load-copy.py finance price_targets finance 2027-01-05     the copy of that day
    python3 load-copy.py past-screens all past-screens                the newest copy of every table

The arguments are the database that was copied, its table (or all), the database to put it into, and the day. To look at a copy without touching the real
database, put it into a new one, made with: npx wrangler d1 create scratch

A table with a primary key keeps the rows written since the copy was made; one without (ticker_industry, the screens) is replaced as a whole. Before it writes, it
shows how to put the database back as it was. Needs wrangler, signed in to the Cloudflare account."""

import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BUCKET = "morris-lisp-database-copies"
EVERY_TABLE = "all"


def wrangler(*arguments):
    command = ["wrangler"] if shutil.which("wrangler") else ["npx", "--no-install", "wrangler"]
    subprocess.run(command + list(arguments), cwd=HERE, check=True)


def download(key, path):
    wrangler("r2", "object", "get", "%s/%s" % (BUCKET, key), "--file", path, "--remote")


def tables_copied(folder):
    """What there is, as last-run.json says it: [{"database", "table", "rows", "days": [the day of each copy, oldest first]}]."""
    path = os.path.join(folder, "last-run.json")
    download("last-run.json", path)
    with open(path) as f:
        return json.load(f)["tables"]


def load(copied, day, into, folder):
    """Puts one table's copy of a day into the database named into."""
    key = "%s/%s/%s.sql.gz" % (copied["database"], copied["table"], day)
    download(key, os.path.join(folder, "copy.sql.gz"))
    script = os.path.join(folder, "copy.sql")
    with gzip.open(os.path.join(folder, "copy.sql.gz")) as packed, open(script, "wb") as out:
        shutil.copyfileobj(packed, out)
    wrangler("d1", "execute", into, "--remote", "--yes", "--file", script)
    print("%s is in %s" % (key, into), flush=True)


def main():
    arguments = sys.argv[1:]
    if len(arguments) not in (0, 3, 4):
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as folder:
        there = tables_copied(folder)
        if not arguments:
            for one in there:
                print("%-16s %-24s %8d rows   %s" % (one["database"], one["table"], one["rows"], " ".join(one["days"])))
            return
        database, table, into = arguments[:3]
        wanted = [one for one in there if one["database"] == database and table in (one["table"], EVERY_TABLE)]
        if not wanted:
            sys.exit("there is no copy of %s of %s: python3 load-copy.py lists them" % (table, database))
        day = arguments[3] if len(arguments) == 4 else None
        for one in wanted:
            if day and day not in one["days"]:
                sys.exit("there is no copy of %s of that day; there are those of %s" % (one["table"], ", ".join(one["days"])))
        wrangler("d1", "time-travel", "info", into)              # (it says how to put the database back as it is now)
        for one in wanted:
            load(one, day or one["days"][-1], into, folder)


if __name__ == "__main__":
    main()
