#!/usr/bin/env python3
"""Loads the history of jobs and unemployment into the D1 database local-economy on Cloudflare (local-schema.sql), and keeps a copy on this computer.
After this, the Worker (src/local-economy.js) keeps it up to date, once a month.

    python3 load-local-economy.py ~/credentials.json              download what is missing, and send all of it to Cloudflare
    python3 load-local-economy.py ~/credentials.json --no-upload  download only

The copy is data/local_economy.db. What is in it is not downloaded again, so a run that stops can be run again. The jobs are the BLS's Quarterly Census
of Employment and Wages: the finished years from the zip file of each year (of which only the one file of all industries together is read, about 1 MB of
500), and the newest from its open data address. The unemployment is the Local Area Unemployment Statistics, from the BLS's API, with the key
"bureau_of_labor_statistics_api_key" of the credentials file (it allows 500 requests a day; a first load is about 265).
Needs wrangler, signed in to the Cloudflare account."""

import csv
import datetime
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
COPY = os.path.join(HERE, "..", "..", "data", "local_economy.db")
DATABASE = "local-economy"
FIRST_YEAR = 2000
QCEW_FIRST_YEAR = 2001                  # the first year the BLS has by industry (NAICS)
ZIP_URL = "https://data.bls.gov/cew/data/files/%d/csv/%d_qtrly_by_industry.zip"
API_URL = "https://data.bls.gov/cew/data/api/%d/%d/industry/10.csv"
AREA_TITLES_URL = "https://data.bls.gov/cew/doc/titles/area/area_titles.csv"
BLS_API_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
USER_AGENT = "morris-lisp local economy"
SERIES_PER_REQUEST = 50
MOST_YEARS = 20                         # that the BLS gives in one request
MONTHS_PER_QUARTER = 3
QUARTERS = 4
THOUSAND = 1000
BLOCK_BYTES = 1 << 20                   # how much of a zip file one request asks for
ROWS_PER_STATEMENT = 500
ALL_INDUSTRIES = re.compile(r" 10 (10 )?Total, all industries\.csv$")     # industry 10 in a year's zip (two ways of naming it)
# QCEW's levels: the United States, a state, a county, each for all owners together (own_code 0)
LEVELS = {"10": "us", "50": "state", "70": "county"}
US_SERIES = {"employed": "LNU02000000", "unemployed": "LNU03000000"}        # (the Current Population Survey's, in thousands)
MEASURES = {"employed": "05", "unemployed": "04"}
STATE_ABBREVIATIONS = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
    "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
    "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
    "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ",
    "New Mexico": "NM", "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR",
    "Pennsylvania": "PA", "Puerto Rico": "PR", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX",
    "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Virgin Islands": "VI", "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI",
    "Wyoming": "WY",
}
COLUMNS = {"places": ["area", "level", "name", "state"], "jobs": ["area", "month", "jobs", "weekly_wage", "establishments"],
           "labor": ["area", "month", "employed", "unemployed"]}


def fetch(url, data=None, headers=None):
    request = urllib.request.Request(url, data, {"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read(), response.headers


class WebFile(io.RawIOBase):
    """A file on the web, read a block at a time, as zipfile reads a file: only the blocks asked for are downloaded."""

    def __init__(self, url):
        _, headers = fetch(url, headers={"Range": "bytes=0-0"})
        self.url, self.size = url, int(headers["Content-Range"].split("/")[1])
        self.position, self.blocks = 0, {}

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        start = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        self.position = start + offset
        return self.position

    def block(self, number):
        if number not in self.blocks:
            last = min(self.size, (number + 1) * BLOCK_BYTES) - 1
            self.blocks[number], _ = fetch(self.url, headers={"Range": "bytes=%d-%d" % (number * BLOCK_BYTES, last)})
        return self.blocks[number]

    def readinto(self, buffer):
        if self.position >= self.size:
            return 0
        number, offset = divmod(self.position, BLOCK_BYTES)
        part = self.block(number)[offset:offset + len(buffer)]
        buffer[:len(part)] = part
        self.position += len(part)
        return len(part)


def job_rows(lines):
    """The rows of the table jobs of a QCEW file of all industries."""
    for row in csv.DictReader(lines):
        level = LEVELS.get(row["agglvl_code"])
        if row["own_code"] != "0" or level is None or row["disclosure_code"] == "N" or row["area_fips"][2:] == "999":
            continue
        months = [float(row["month%d_emplvl" % n]) for n in range(1, MONTHS_PER_QUARTER + 1)]
        yield (row["area_fips"], "%s-%02d" % (row["year"], int(row["qtr"]) * MONTHS_PER_QUARTER), round(sum(months) / len(months)),
               float(row["avg_wkly_wage"]),
               int(row.get("qtrly_estabs") or row["qtrly_estabs_count"]))       # (the yearly files call it the second)


def insert(copy, table, rows):
    columns = COLUMNS[table]
    copy.executemany("INSERT OR REPLACE INTO %s (%s) VALUES (%s)" % (table, ", ".join(columns), ", ".join("?" * len(columns))), rows)
    copy.commit()


def load_places(copy):
    text, _ = fetch(AREA_TITLES_URL)
    rows = [("US000", "us", "United States", None)]
    states = {}                                     # {its 2 digits: abbreviation}
    for row in csv.DictReader(io.StringIO(text.decode("utf-8-sig"))):
        code, title = row["area_fips"], row["area_title"]
        if re.fullmatch(r"\d\d000", code):
            name = title.split(" -- ")[0]
            if name in STATE_ABBREVIATIONS:
                states[code[:2]] = STATE_ABBREVIATIONS[name]
                rows.append((code, "state", name, STATE_ABBREVIATIONS[name]))
        elif re.fullmatch(r"\d{5}", code) and code[2:] != "999" and code[:2] in states:
            rows.append((code, "county", title.rsplit(", ", 1)[0], states[code[:2]]))
    insert(copy, "places", rows)


def load_jobs(copy):
    this_year = datetime.date.today().year
    for year in range(QCEW_FIRST_YEAR, this_year + 1):
        have = copy.execute("SELECT COUNT(DISTINCT month) FROM jobs WHERE month LIKE ?", ["%d-%%" % year]).fetchone()[0]
        if have == QUARTERS:
            continue
        try:
            with zipfile.ZipFile(io.BufferedReader(WebFile(ZIP_URL % (year, year)), BLOCK_BYTES)) as archive:
                names = [name for name in archive.namelist() if ALL_INDUSTRIES.search(name)]
                if len(names) != 1:
                    raise SystemExit("%d: expected one file of all industries, found %s" % (year, names))
                with archive.open(names[0]) as member:
                    rows = list(job_rows(io.TextIOWrapper(member, "utf-8-sig")))
        except urllib.error.HTTPError as problem:
            if problem.code != 404:
                raise
            rows = []                               # (no file of the whole year yet: quarter by quarter)
            for quarter in range(1, QUARTERS + 1):
                try:
                    text, _ = fetch(API_URL % (year, quarter))
                except urllib.error.HTTPError as missing:
                    if missing.code != 404:
                        raise
                    continue
                rows += job_rows(io.StringIO(text.decode("utf-8-sig")))
        insert(copy, "jobs", rows)
        print("jobs %d: %d rows" % (year, len(rows)), flush=True)


def series_of(area, level):
    if level == "us":
        return {US_SERIES[measure]: (area, measure, THOUSAND) for measure in MEASURES}
    if level == "state":
        return {"LAUST%s00000000000%s" % (area[:2], code): (area, measure, 1) for measure, code in MEASURES.items()}
    return {"LAUCN%s00000000%s" % (area, code): (area, measure, 1) for measure, code in MEASURES.items()}


def load_labor(copy, key):
    """The labor force of every place, MOST_YEARS at a time. asked remembers the requests made."""
    copy.execute("CREATE TABLE IF NOT EXISTS asked (start INTEGER, first_area TEXT)")
    places = copy.execute("SELECT area, level FROM places ORDER BY area").fetchall()
    this_year = datetime.date.today().year
    per_request = SERIES_PER_REQUEST // len(MEASURES)
    for start_year in range(FIRST_YEAR, this_year + 1, MOST_YEARS):
        for start in range(0, len(places), per_request):
            part = places[start:start + per_request]
            if copy.execute("SELECT 1 FROM asked WHERE start = ? AND first_area = ?", [start_year, part[0][0]]).fetchone():
                continue
            series = {}
            for area, level in part:
                series.update(series_of(area, level))
            body = {"seriesid": list(series), "startyear": str(start_year), "endyear": str(min(this_year, start_year + MOST_YEARS - 1)),
                    "registrationkey": key}
            text, _ = fetch(BLS_API_URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
            answer = json.loads(text)
            if answer["status"] != "REQUEST_SUCCEEDED":
                raise SystemExit("the BLS refused: %s" % "; ".join(answer.get("message") or [answer["status"]]))
            values = {}
            for one in answer["Results"]["series"]:
                area, measure, scale = series[one["seriesID"]]
                for point in one["data"]:
                    if re.fullmatch(r"M(0[1-9]|1[0-2])", point["period"]) and point["value"] != "-":
                        month = "%s-%s" % (point["year"], point["period"][1:])
                        values.setdefault((area, month), {})[measure] = float(point["value"]) * scale
            insert(copy, "labor", [(area, month, both["employed"], both["unemployed"]) for (area, month), both in values.items() if len(both) == 2])
            copy.execute("INSERT INTO asked VALUES (?, ?)", [start_year, part[0][0]])
            copy.commit()
            print("labor from %d: places %d to %d of %d, %d rows" % (start_year, start + 1, start + len(part), len(places), len(values)), flush=True)


def quoted(value):
    if value is None:
        return "NULL"
    return "'%s'" % value.replace("'", "''") if isinstance(value, str) else repr(value)


def wrangler(*arguments):
    command = ["wrangler"] if shutil.which("wrangler") else ["npx", "--no-install", "wrangler"]
    subprocess.run(command + list(arguments), cwd=HERE, check=True)


def upload(copy):
    wrangler("d1", "execute", DATABASE, "--remote", "--yes", "--file", "local-schema.sql")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "load.sql")
        with open(path, "w") as out:
            for table, columns in COLUMNS.items():
                rows = copy.execute("SELECT %s FROM %s" % (", ".join(columns), table)).fetchall()
                for start in range(0, len(rows), ROWS_PER_STATEMENT):
                    values = ",\n".join("(%s)" % ", ".join(quoted(value) for value in row) for row in rows[start:start + ROWS_PER_STATEMENT])
                    out.write("INSERT OR REPLACE INTO %s (%s) VALUES\n%s;\n" % (table, ", ".join(columns), values))
                print("%s: %d rows to send" % (table, len(rows)), flush=True)
            out.write("INSERT INTO cloud_settings (key, value) VALUES ('data_version', '1') "
                      "ON CONFLICT (key) DO UPDATE SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT);\n")
        wrangler("d1", "execute", DATABASE, "--remote", "--yes", "--file", path)


def main():
    arguments = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(arguments) != 1:
        sys.exit(__doc__)
    with open(arguments[0]) as file:
        key = json.load(file)["bureau_of_labor_statistics_api_key"]
    copy = sqlite3.connect(COPY)
    with open(os.path.join(HERE, "local-schema.sql")) as schema:
        copy.executescript(schema.read())
    load_places(copy)
    load_jobs(copy)
    load_labor(copy, key)
    if "--no-upload" not in sys.argv:
        upload(copy)


if __name__ == "__main__":
    main()
