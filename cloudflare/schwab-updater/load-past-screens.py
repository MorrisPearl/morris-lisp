#!/usr/bin/env python3
"""Puts the screens of days in the past into the D1 database past-screens on Cloudflare (past-screens-schema.sql), from the SQLite file that
(company-screen-backtest creds path) makes in the Lisp interpreter.

    python3 load-past-screens.py past.db

A screen takes the place of the one of the same day. Load all of them from one file, made in one go: the prices in a screen are on the footing of the shares
of the day it was made, and it says how each stock had ended by then, so screens made months apart don't fit together. Once they are on Cloudflare, the file
isn't needed.
Needs wrangler, signed in to the Cloudflare account."""

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DATABASE = "past-screens"
SCREENS = "SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name LIKE 'screen %' ORDER BY name"
ROWS_PER_STATEMENT = 100                # (a statement may be no longer than 100 KB, and a row is some 600 characters)
SCREENS_PER_FILE = 12                   # a year of them: about 30 MB


def wrangler(*arguments):
    command = ["wrangler"] if shutil.which("wrangler") else ["npx", "--no-install", "wrangler"]
    subprocess.run(command + list(arguments), cwd=HERE, check=True)


def send(sql_file):
    wrangler("d1", "execute", DATABASE, "--remote", "--yes", "--file", sql_file)


def write_screen(out, screens, name, create):
    """Writes the statements that make one screen's table again, with its rows, as SQLite itself writes each value."""
    columns = [row[1] for row in screens.execute('PRAGMA table_info("%s")' % name)]
    values = ' || \', \' || '.join('quote("%s")' % column for column in columns)
    rows = [row[0] for row in screens.execute('SELECT %s FROM "%s"' % (values, name))]
    out.write('DROP TABLE IF EXISTS "%s";\n%s;\n' % (name, create))
    for start in range(0, len(rows), ROWS_PER_STATEMENT):
        out.write('INSERT INTO "%s" VALUES\n%s;\n' % (name, ",\n".join("(%s)" % row for row in rows[start:start + ROWS_PER_STATEMENT])))
    print("%s: %d stocks" % (name, len(rows)), flush=True)


def write_new_version(out):
    """The API's version of the data, one higher (src/store.js does the same)."""
    out.write("INSERT INTO cloud_settings (key, value) VALUES ('data_version', '1') "
              "ON CONFLICT (key) DO UPDATE SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT);\n")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    screens = sqlite3.connect("file:%s?mode=ro" % os.path.abspath(sys.argv[1]), uri=True)
    found = screens.execute(SCREENS).fetchall()
    if not found:
        sys.exit("%s has no screens" % sys.argv[1])
    send("past-screens-schema.sql")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "load.sql")
        for start in range(0, len(found), SCREENS_PER_FILE):
            with open(path, "w") as out:
                for name, create in found[start:start + SCREENS_PER_FILE]:
                    write_screen(out, screens, name, create)
                write_new_version(out)
            send(path)


if __name__ == "__main__":
    main()
