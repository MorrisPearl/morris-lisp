"""What the officers and directors of every company have bought of its shares in the open market, for the Lisp interpreter: a file of the
purchases (insider-purchases-update), from which lisp_insider_screen.py finds the companies whose insiders are buying.

  (insider-purchases-update creds path [:from date])

An insider must report a purchase on a Form 4 within two business days. The SEC publishes every Form 3, 4 and 5 of a quarter as one zip file of
tables, some days after the quarter ends (https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets): a purchase is a row
of NONDERIV_TRANS with the code P. The update reads the quarters the file at path doesn't have yet, and keeps the purchases only.

For the days since the last of those files, Financial Modeling Prep's list of purchases says which Form 4s to read, and each is read from the
SEC, since only the form has the footnotes. When the quarter's file comes, it takes the place of those.

The table insider_purchases has a row for each purchase:

  accession, line     the SEC's number for the filing, and which of its purchases this is
  filed, traded       the days it was filed and made. Nobody outside knew of it before the day it was filed
  cik, company, ticker
  insider_cik, insider, role, title     who bought: the first person of the filing, with every role that any of its people has
  owners              the names of everyone the filing is for (a fund, its manager, ...), with ; between them
  security, shares, price, owned_after
  planned             1 if it was made under a plan set up in advance (a 10b5-1 plan), as the form says since 2023, or its footnotes do
  footnotes           what the filing's notes on the purchase say: that it was in an offering, or through a purchase plan
"""

import csv
import datetime
import io
import re
import sqlite3
import time
import xml.etree.ElementTree as ElementTree
import zipfile

import lisp_fmp
import lisp_http
from lisp_core import LispError, date_argument, keyword_options
from lisp_sec_filings import sec_download
from lisp_sec_insiders import number_of, text_of
from lisp_tables import table_from_tuples

SETS_PAGE = "https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets"
SETS_LINK = re.compile(r'href="([^"]*/(\d{4})q([1-4])_form345\.zip)"')
SEC_SITE = "https://www.sec.gov"
PAGE_CACHE_HOURS = 12
NOT_KEPT = 0                                    # the zip files (9 MB each) aren't kept: what matters in them is in the database
FIRST_DAY = datetime.date(2016, 1, 1)           # purchases from this day on are read, unless :from says otherwise
SECONDS_BETWEEN_REQUESTS = 0.25                 # to the SEC, which allows 10 a second
PURCHASE_CODE = "P"
RECENT_PATH = "/stable/insider-trading/search"
RECENT_ROWS_A_PAGE = 100
RECENT_MOST_PAGES = 200
FILING_ADDRESS = re.compile(r"(https://www\.sec\.gov/Archives/edgar/data/\d+/)(?:\d{18}/)?(\d{10}-\d\d-\d{6})")
SECONDS_A_FORM = 0.35                           # with the wait between requests
SECONDS_A_MINUTE = 60
PLAN_WORDS = re.compile(r"10b5-?1", re.I)
NOT_A_PLAN_WORDS = re.compile(r"not (?:made |effected |purchased )?(?:pursuant to|under) (?:a |any )?(?:rule )?10b5-?1", re.I)

COLUMNS = ["accession", "line", "filed", "traded", "cik", "company", "ticker", "insider_cik", "insider", "role", "title", "owners", "security",
           "shares", "price", "owned_after", "planned", "footnotes"]
TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS insider_purchases (
        accession TEXT, line INTEGER, filed TEXT, traded TEXT, cik INTEGER, company TEXT, ticker TEXT, insider_cik INTEGER, insider TEXT,
        role TEXT, title TEXT, owners TEXT, security TEXT, shares REAL, price REAL, owned_after REAL, planned INTEGER, footnotes TEXT,
        PRIMARY KEY (accession, line));
    CREATE INDEX IF NOT EXISTS insider_purchases_filed ON insider_purchases (filed);
    CREATE TABLE IF NOT EXISTS insider_quarters (quarter TEXT PRIMARY KEY, purchases INTEGER, last_filed TEXT);
    CREATE TABLE IF NOT EXISTS insider_forms_read (accession TEXT PRIMARY KEY, filed TEXT);"""
INSERT_SQL = "INSERT OR REPLACE INTO insider_purchases (%s) VALUES (%s)" % (", ".join(COLUMNS), ", ".join("?" * len(COLUMNS)))

ROLE_NAMES = {"Officer": "officer", "Director": "director", "TenPercentOwner": "ten-percent owner", "Other": "other"}


def is_planned(says_so, footnotes):
    """Whether a purchase was made under a 10b5-1 plan: the form's box, or a footnote that says so."""
    return int(says_so or bool(PLAN_WORDS.search(footnotes) and not NOT_A_PLAN_WORDS.search(footnotes)))


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# A quarter's file
# ---------------------------------------------------------------------------

def file_day(text):
    """A day as the SEC's files have it ("31-JUL-2026"), as "2026-07-31"; None if it is empty or isn't one."""
    try:
        return datetime.datetime.strptime(text.strip().title(), "%d-%b-%Y").date().isoformat()
    except ValueError:
        return None


def file_rows(archive, name):
    """The rows of one of the zip file's tables, as dicts."""
    with archive.open(name + ".tsv") as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)


def purchases_of_file(data):
    """The purchases in a quarter's zip file: a list of dicts of COLUMNS."""
    archive = zipfile.ZipFile(io.BytesIO(data))
    trades = {}                                 # accession -> its purchases
    for row in file_rows(archive, "NONDERIV_TRANS"):
        if row["TRANS_CODE"] == PURCHASE_CODE and row["TRANS_ACQUIRED_DISP_CD"] != "D":
            trades.setdefault(row["ACCESSION_NUMBER"], []).append(row)
    owners, notes = {}, {}
    for row in file_rows(archive, "REPORTINGOWNER"):
        if row["ACCESSION_NUMBER"] in trades:
            owners.setdefault(row["ACCESSION_NUMBER"], []).append(row)
    for row in file_rows(archive, "FOOTNOTES"):
        if row["ACCESSION_NUMBER"] in trades:
            notes.setdefault(row["ACCESSION_NUMBER"], {})[row["FOOTNOTE_ID"]] = row["FOOTNOTE_TXT"] or ""
    purchases = []
    for filing in file_rows(archive, "SUBMISSION"):
        accession = filing["ACCESSION_NUMBER"]
        if accession not in trades or not owners.get(accession):
            continue
        people = owners[accession]
        roles = {role.strip() for person in people for role in (person["RPTOWNER_RELATIONSHIP"] or "").split(",")}
        for line, trade in enumerate(trades[accession]):
            marks = {mark.strip() for column, value in trade.items() if column and column.endswith("_FN") for mark in (value or "").split(",")}
            footnotes = " ".join(text for mark, text in notes.get(accession, {}).items() if mark in marks)
            purchases.append({
                "accession": accession, "line": line, "filed": file_day(filing["FILING_DATE"] or ""), "traded": file_day(trade["TRANS_DATE"] or ""),
                "cik": int(filing["ISSUERCIK"]), "company": filing["ISSUERNAME"], "ticker": (filing["ISSUERTRADINGSYMBOL"] or "").strip().upper(),
                "insider_cik": int(people[0]["RPTOWNERCIK"]), "insider": people[0]["RPTOWNERNAME"],
                "role": ", ".join(name for key, name in ROLE_NAMES.items() if key in roles),
                "title": next((person["RPTOWNER_TITLE"] for person in people if person["RPTOWNER_TITLE"]), ""),
                "owners": "; ".join(person["RPTOWNERNAME"] or "" for person in people), "security": trade["SECURITY_TITLE"],
                "shares": number(trade["TRANS_SHARES"]), "price": number(trade["TRANS_PRICEPERSHARE"]),
                "owned_after": number(trade["SHRS_OWND_FOLWNG_TRANS"]),
                "planned": is_planned((filing.get("AFF10B5ONE") or "").lower() in ("1", "true"), footnotes), "footnotes": footnotes})
    return purchases


def update_quarters(conn, credentials_path, first_day, who):
    """Reads the quarters' files that the database hasn't, from first_day's on, saying so."""
    page = lisp_http.as_text(sec_download(SETS_PAGE, credentials_path, PAGE_CACHE_HOURS, who))
    links = {"%sQ%s" % (year, quarter): link for link, year, quarter in SETS_LINK.findall(page)}
    if not links:
        raise LispError("%s: the SEC's page of insider files has no links to them: %s" % (who, SETS_PAGE))
    have = {row[0] for row in conn.execute("SELECT quarter FROM insider_quarters")}
    first = "%dQ%d" % (first_day.year, (first_day.month - 1) // 3 + 1)
    for quarter in sorted(set(links) - have):
        if quarter < first:
            continue
        link = links[quarter] if links[quarter].startswith("http") else SEC_SITE + links[quarter]
        purchases = purchases_of_file(sec_download(link, credentials_path, NOT_KEPT, who))
        save_quarter(conn, quarter, purchases)
        print("%s: %s purchases" % (quarter, format(len(purchases), ",")), flush=True)
        time.sleep(SECONDS_BETWEEN_REQUESTS)


def quarter_days(quarter):
    """The first day of a quarter ("2026Q3"), and the first day of the next, as text."""
    year, number_in_year = int(quarter[:4]), int(quarter[-1])
    first = datetime.date(year, 3 * number_in_year - 2, 1)
    after = datetime.date(year + 1, 1, 1) if number_in_year == 4 else datetime.date(year, 3 * number_in_year + 1, 1)
    return first.isoformat(), after.isoformat()


def save_quarter(conn, quarter, purchases):
    """Puts a quarter's purchases in the database, in place of any read one form at a time."""
    first, after = quarter_days(quarter)
    with conn:
        conn.execute("DELETE FROM insider_purchases WHERE filed >= ? AND filed < ?", (first, after))
        conn.executemany(INSERT_SQL, [[purchase[name] for name in COLUMNS] for purchase in purchases])
        last_filed = max((purchase["filed"] for purchase in purchases if purchase["filed"]), default=first)
        conn.execute("INSERT OR REPLACE INTO insider_quarters VALUES (?, ?, ?)", (quarter, len(purchases), last_filed))


# ---------------------------------------------------------------------------
# The days since the last quarter's file: one form at a time
# ---------------------------------------------------------------------------

def purchases_of_form(text, accession, filed):
    """The purchases in one Form 4 (the filing's whole text, with the form's XML in it): a dictionary of the COLUMNS for each, as
    purchases_of_file gives them."""
    xml_text = re.search(r"<ownershipDocument>.*?</ownershipDocument>", text, re.S)
    if not xml_text:
        return []
    document = ElementTree.fromstring(xml_text.group(0))
    notes = {note.get("id"): (note.text or "").strip() for note in document.findall("footnotes/footnote")}
    people = document.findall("reportingOwner")
    said = {name: any((text_of(person, "reportingOwnerRelationship/is" + key) or "").lower() in ("1", "true") for person in people)
            for key, name in ROLE_NAMES.items()}
    names = [text_of(person, "reportingOwnerId/rptOwnerName") or "" for person in people]
    titles = [text_of(person, "reportingOwnerRelationship/officerTitle") for person in people]
    purchases = []
    for trade in document.findall("nonDerivativeTable/nonDerivativeTransaction"):
        if text_of(trade, "transactionCoding/transactionCode") != PURCHASE_CODE \
                or text_of(trade, "transactionAmounts/transactionAcquiredDisposedCode") == "D":
            continue
        marks = dict.fromkeys(mark.get("id") for mark in trade.iter("footnoteId"))
        footnotes = " ".join(notes.get(mark, "") for mark in marks)
        purchases.append({
            "accession": accession, "line": len(purchases), "filed": filed, "traded": (text_of(trade, "transactionDate") or "")[:10] or None,
            "cik": int(text_of(document, "issuer/issuerCik")), "company": text_of(document, "issuer/issuerName"),
            "ticker": (text_of(document, "issuer/issuerTradingSymbol") or "").upper(),
            "insider_cik": int(text_of(people[0], "reportingOwnerId/rptOwnerCik")), "insider": names[0],
            "role": ", ".join(name for name in ROLE_NAMES.values() if said[name]), "title": next(filter(None, titles), ""),
            "owners": "; ".join(names), "security": text_of(trade, "securityTitle"),
            "shares": number_of(trade, "transactionAmounts/transactionShares"),
            "price": number_of(trade, "transactionAmounts/transactionPricePerShare"),
            "owned_after": number_of(trade, "postTransactionAmounts/sharesOwnedFollowingTransaction"),
            "planned": is_planned((text_of(document, "aff10b5One") or "").lower() in ("1", "true"), footnotes), "footnotes": footnotes})
    return purchases


def forms_with_purchases(credentials_path, since, who):
    """The Form 4s filed since a day ("2026-10-01") that have purchases, as Financial Modeling Prep lists them: {accession: (day filed, address
    of the filing's whole text)}."""
    forms = {}
    for page in range(RECENT_MOST_PAGES):
        rows = lisp_fmp.fmp_list(credentials_path, RECENT_PATH, {"transactionType": "P-Purchase", "page": page, "limit": RECENT_ROWS_A_PAGE}, who)
        for row in rows:
            address = FILING_ADDRESS.search(row.get("url") or "")
            if address and row["filingDate"][:10] >= since:
                forms[address.group(2)] = (row["filingDate"][:10], address.group(1) + address.group(2) + ".txt")
        if not rows or min(row["filingDate"][:10] for row in rows) < since:
            break
    return forms


def update_recent(conn, credentials_path, first_day, who):
    """Reads the Form 4s with purchases filed since the last quarter's file, those that haven't been read yet."""
    last_quarter = conn.execute("SELECT MAX(quarter) FROM insider_quarters").fetchone()[0]
    since = max(quarter_days(last_quarter)[1], first_day.isoformat()) if last_quarter else first_day.isoformat()
    have = {row[0] for row in conn.execute("SELECT accession FROM insider_forms_read")}
    forms = sorted((filed, accession, address) for accession, (filed, address) in forms_with_purchases(credentials_path, since, who).items()
                   if accession not in have)
    if forms:
        print("Reading %s Form 4s filed since %s: about %d minutes" % (
            format(len(forms), ","), since, max(1, round(len(forms) * SECONDS_A_FORM / SECONDS_A_MINUTE))), flush=True)
    for filed, accession, address in forms:
        purchases = purchases_of_form(lisp_http.as_text(sec_download(address, credentials_path, NOT_KEPT, who)), accession, filed)
        with conn:
            conn.executemany(INSERT_SQL, [[purchase[name] for name in COLUMNS] for purchase in purchases])
            conn.execute("INSERT OR REPLACE INTO insider_forms_read VALUES (?, ?)", (accession, filed))
        time.sleep(SECONDS_BETWEEN_REQUESTS)


def insider_purchases_update(credentials_path, path, *options):
    """(insider-purchases-update creds path [:from date]) -- brings the file of insiders' purchases at path up to today, making it if it isn't there:
    every purchase in the open market (code P) that the officers, directors and large owners of every company have reported to the SEC since the
    day :from (2016-01-01, unless you say), for insider-screen and insider-screen-backtest. The quarters come from the SEC's own files (some
    seconds each); the days since the last one, from the Form 4s that Financial Modeling Prep lists (about three a second, so some minutes the
    first time). Returns a table of how many purchases there are by year. If it is stopped, run it again: it carries on."""
    who = "insider-purchases-update"
    given = keyword_options(options, ("from",), who)
    first_day = date_argument(given["from"], who, ":from") if "from" in given else FIRST_DAY
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(TABLE_SQL)
        update_quarters(conn, credentials_path, first_day, who)
        update_recent(conn, credentials_path, first_day, who)
        counts = conn.execute("""SELECT CAST(substr(filed, 1, 4) AS INTEGER), COUNT(*), COUNT(DISTINCT cik), MAX(filed) FROM insider_purchases
                                 GROUP BY 1 ORDER BY 1""").fetchall()
    finally:
        conn.close()
    return table_from_tuples(counts, ["year", "purchases", "companies", "last filed"])


BUILTINS = {
    "insider-purchases-update": insider_purchases_update,
}
