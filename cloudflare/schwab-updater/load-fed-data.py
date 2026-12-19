#!/usr/bin/env python3
"""Loads the Federal Reserve's holding company files into the D1 database fed-holding-companies on Cloudflare.

    python3 load-fed-data.py ~/Downloads/BHCF*.ZIP

The files are downloaded by hand, one for each quarter, from
https://www.ffiec.gov/npw/FinancialReport/FinancialDataDownload (it refuses programs). A file loaded again replaces what it
gave before. Needs wrangler, signed in to the Cloudflare account, on the path (or as npx --no-install wrangler here)."""

import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

DATABASE = "fed-holding-companies"
HERE = os.path.dirname(os.path.abspath(__file__))
NO_VALUE = ("", "--------")
# A number as the file writes it, but not a code with a leading zero (a ZIP code), which stays text
NUMBER = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?$")


def lines_of(path):
    """The lines of the file in a BHCF zip, or of a text file already unzipped."""
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as archive:
            data = archive.read(archive.namelist()[0])
    else:
        with open(path, "rb") as file:
            data = file.read()
    return io.StringIO(data.decode("latin-1"))


def value_of(text):
    if not NUMBER.match(text):
        return text
    return float(text) if "." in text else int(text)


def reports(path):
    """The reports in a file: (rssd, date, name, {item: value}) for each."""
    csv.field_size_limit(10 ** 9)
    rows = csv.reader(lines_of(path), delimiter="^", quoting=csv.QUOTE_NONE)
    codes = next(rows)
    for row in rows:
        items = {code: value_of(value.strip()) for code, value in zip(codes, row) if value.strip() not in NO_VALUE}
        if "RSSD9001" not in items or "RSSD9999" not in items:
            continue                                            # (a line that isn't a report, such as a footer)
        date = str(items["RSSD9999"])
        yield int(items["RSSD9001"]), "%s-%s-%s" % (date[:4], date[4:6], date[6:]), str(items.get("RSSD9017", "")), items


def quoted(text):
    return "'" + text.replace("'", "''") + "'"


def write_sql(paths, out):
    """Writes the statements that load the files, and returns how many reports there are."""
    count = 0
    for path in paths:
        for rssd, date, name, items in reports(path):
            out.write("INSERT OR REPLACE INTO filings (rssd, date, name, items) VALUES (%d, %s, %s, %s);\n"
                      % (rssd, quoted(date), quoted(name), quoted(json.dumps(items, separators=(",", ":")))))
            count += 1
    out.write("INSERT INTO cloud_settings (key, value) VALUES ('data_version', '1') "
              "ON CONFLICT (key) DO UPDATE SET value = CAST(value AS INTEGER) + 1;\n")
    return count


def wrangler(*arguments):
    command = ["wrangler"] if shutil.which("wrangler") else ["npx", "--no-install", "wrangler"]
    subprocess.run(command + list(arguments), cwd=HERE, check=True)


def main(paths):
    if not paths:
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as folder:
        sql = os.path.join(folder, "load.sql")
        with open(sql, "w", encoding="utf-8") as out:
            count = write_sql(paths, out)
        print("%d reports from %d files" % (count, len(paths)))
        wrangler("d1", "execute", DATABASE, "--remote", "--yes", "--file", os.path.join(HERE, "fed-schema.sql"))
        wrangler("d1", "execute", DATABASE, "--remote", "--yes", "--file", sql)


if __name__ == "__main__":
    main(sys.argv[1:])
