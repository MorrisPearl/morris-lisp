#!/usr/bin/env python3
"""Puts the places companies have in each state into the D1 database store-locations on Cloudflare (stores-schema.sql), from the SQLite file that
(store-locations-update creds "stores.db") makes in the Lisp interpreter.

    python3 load-store-locations.py stores.db

The file has only the reports that weren't on Cloudflare yet. They are added to those that are there, and a report or a company that is there already is
replaced, so it does no harm to load a file twice. Once it is loaded, the file isn't needed.
Needs wrangler, signed in to the Cloudflare account."""

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DATABASE = "store-locations"
SCHEMA = "stores-schema.sql"
COLUMNS = {"companies": ["cik", "ticker", "name", "industry", "delisted"],
           "filings": ["cik", "filed", "report_date", "url", "kind", "counts", "checked", "states", "note"]}
ROWS_PER_STATEMENT = 100                # (a statement may be no longer than 100 KB, and a row is at most some 800 characters)


def wrangler(*arguments):
    command = ["wrangler"] if shutil.which("wrangler") else ["npx", "--no-install", "wrangler"]
    subprocess.run(command + list(arguments), cwd=HERE, check=True)


def send(sql_file):
    wrangler("d1", "execute", DATABASE, "--remote", "--yes", "--file", sql_file)


def write_rows(out, stores, table):
    """Writes the statements that put a table's rows in, each value as SQLite itself writes it. Returns how many rows there are."""
    columns = COLUMNS[table]
    values = " || ', ' || ".join("quote(%s)" % column for column in columns)
    rows = [row[0] for row in stores.execute("SELECT %s FROM %s ORDER BY rowid" % (values, table))]
    for start in range(0, len(rows), ROWS_PER_STATEMENT):
        out.write("INSERT OR REPLACE INTO %s (%s) VALUES\n%s;\n"
                  % (table, ", ".join(columns), ",\n".join("(%s)" % row for row in rows[start:start + ROWS_PER_STATEMENT])))
    return len(rows)


def write_new_version(out):
    """The API's version of the data, one higher (src/store.js does the same)."""
    out.write("INSERT INTO cloud_settings (key, value) VALUES ('data_version', '1') "
              "ON CONFLICT (key) DO UPDATE SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT);\n")


def write_script(out, stores):
    """Writes the whole load of a file's rows."""
    for table in COLUMNS:
        print("%s: %d rows" % (table, write_rows(out, stores, table)), flush=True)
    write_new_version(out)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    stores = sqlite3.connect("file:%s?mode=ro" % os.path.abspath(sys.argv[1]), uri=True)
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "load.sql")
        with open(path, "w", encoding="utf-8") as out:
            write_script(out, stores)
        send(SCHEMA)
        send(path)


if __name__ == "__main__":
    main()
