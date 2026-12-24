"""What the officers and directors of every company have bought of its shares in the open market, for the Lisp interpreter: the database of the
purchases, on Cloudflare, from which lisp_insider_screen.py finds the companies whose insiders are buying.

  (insiders-database creds)               the database, for sqlite-open

A job on Cloudflare brings it up to date every day (cloudflare/schwab-updater/src/insider-purchases.js). The job runs the functions here, in a container:
new_parts reads what the database hasn't yet, a part at a time, and the Worker saves each part.

An insider must report a purchase on a Form 4 within two business days. The SEC publishes every Form 3, 4 and 5 of a quarter as one zip file of
tables, some days after the quarter ends (https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets): a purchase is a row
of NONDERIV_TRANS with the code P. Each quarter from 2016 on is a part, with its purchases only.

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
import math
import re
import time
import xml.etree.ElementTree as ElementTree
import zipfile

import lisp_cloud_database
import lisp_fmp
import lisp_http
from lisp_core import LispError
from lisp_house_prices import rows_of
from lisp_sec_filings import sec_download
from lisp_sec_insiders import number_of, text_of

SETS_PAGE = "https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets"
SETS_LINK = re.compile(r'href="([^"]*/(\d{4})q([1-4])_form345\.zip)"')
SEC_SITE = "https://www.sec.gov"
PAGE_CACHE_HOURS = 12
NOT_KEPT = 0                                    # the zip files (9 MB each) aren't kept: what matters in them is in the database
DATABASE_NAME = "insiders"                      # what the Worker's API calls the database
FIRST_QUARTER = "2016Q1"                        # the oldest that is read
SECONDS_BETWEEN_REQUESTS = 0.25                 # to the SEC, which allows 10 a second
PURCHASE_CODE = "P"
RECENT_PATH = "/stable/insider-trading/search"
RECENT_ROWS_A_PAGE = 100
RECENT_MOST_PAGES = 200
FILING_ADDRESS = re.compile(r"(https://www\.sec\.gov/Archives/edgar/data/\d+/)(?:\d{18}/)?(\d{10}-\d\d-\d{6})")
FORMS_PER_PART = 200
MOST_FAILURES_IN_A_ROW = 5                      # of forms the SEC doesn't give: after these, it is not the forms that are the trouble
PLAN_WORDS = re.compile(r"10b5-?1", re.I)
NOT_A_PLAN_WORDS = re.compile(r"not (?:made |effected |purchased )?(?:pursuant to|under) (?:a |any )?(?:rule )?10b5-?1", re.I)

COLUMNS = ["accession", "line", "filed", "traded", "cik", "company", "ticker", "insider_cik", "insider", "role", "title", "owners", "security",
           "shares", "price", "owned_after", "planned", "footnotes"]
ROLE_NAMES = {"Officer": "officer", "Director": "director", "TenPercentOwner": "ten-percent owner", "Other": "other"}


def is_planned(says_so, footnotes):
    """Whether a purchase was made under a 10b5-1 plan: the form's box, or a footnote that says so."""
    return int(says_so or bool(PLAN_WORDS.search(footnotes) and not NOT_A_PLAN_WORDS.search(footnotes)))


def number(text):
    """A number from its text; None if it is empty or isn't one."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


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


def published_quarters(credentials_path, who):
    """The quarters whose files the SEC has published, from FIRST_QUARTER on: {"2026Q3": the file's address}."""
    page = lisp_http.as_text(sec_download(SETS_PAGE, credentials_path, PAGE_CACHE_HOURS, who))
    links = {"%sQ%s" % (year, quarter): link if link.startswith("http") else SEC_SITE + link for link, year, quarter in SETS_LINK.findall(page)}
    if not links:
        raise LispError("%s: the SEC's page of insider files has no links to them: %s" % (who, SETS_PAGE))
    return {quarter: link for quarter, link in links.items() if quarter >= FIRST_QUARTER}


def quarter_days(quarter):
    """The first day of a quarter ("2026Q3"), and the first day of the next, as text."""
    year, number_in_year = int(quarter[:4]), int(quarter[-1])
    first = datetime.date(year, 3 * number_in_year - 2, 1)
    after = datetime.date(year + 1, 1, 1) if number_in_year == 4 else datetime.date(year, 3 * number_in_year + 1, 1)
    return first.isoformat(), after.isoformat()


def quarter_part(quarter, purchases):
    """A quarter, for the database: its purchases, which take the place of any read one form at a time from its first day to the day before "after"."""
    first, after = quarter_days(quarter)
    last_filed = max((purchase["filed"] for purchase in purchases if purchase["filed"]), default=first)
    return {"quarter": quarter, "first": first, "after": after, "last_filed": last_filed, "purchases": purchases}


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


def forms_part(credentials_path, forms, who):
    """Some of the forms, [(day filed, accession, address), ...], for the database: which were read, and their purchases. One that the SEC doesn't give
    is left out, to be asked for again another day. One that isn't laid out as a Form 4 should be counts as read, and is named in "unreadable": the
    quarter's file will have it."""
    read, unreadable, purchases = [], [], []
    failures_in_a_row = 0
    for filed, accession, address in forms:
        time.sleep(SECONDS_BETWEEN_REQUESTS)
        try:
            text = lisp_http.as_text(sec_download(address, credentials_path, NOT_KEPT, who))
        except LispError:
            failures_in_a_row += 1
            if failures_in_a_row == MOST_FAILURES_IN_A_ROW:
                raise
            continue
        failures_in_a_row = 0
        try:
            purchases += purchases_of_form(text, accession, filed)
        except (ElementTree.ParseError, TypeError, ValueError, IndexError):          # (broken XML, or without its company or its buyer)
            unreadable.append(accession)
        read.append([accession, filed])
    return {"forms": read, "unreadable": unreadable, "purchases": purchases}


# ---------------------------------------------------------------------------
# The database, and what it hasn't yet
# ---------------------------------------------------------------------------

def new_parts(credentials_path, database, who):
    """What the SEC has and the database hasn't, a part at a time: the quarters it hasn't (quarter_part), oldest first, and then the forms filed since
    the last of the SEC's files (forms_part). Each part can be saved as it comes, and if the rest never does, the next time begins after it."""
    saved = {quarter for quarter, in rows_of(database, who, "SELECT quarter FROM insider_quarters")}
    published = published_quarters(credentials_path, who)
    for quarter in sorted(set(published) - saved):
        time.sleep(SECONDS_BETWEEN_REQUESTS)
        yield quarter_part(quarter, purchases_of_file(sec_download(published[quarter], credentials_path, NOT_KEPT, who)))
    _, since = quarter_days(max(set(published) | saved))
    read = {accession for accession, in rows_of(database, who, "SELECT accession FROM insider_forms_read WHERE filed >= ?", [since])}
    forms = sorted((filed, accession, address) for accession, (filed, address) in forms_with_purchases(credentials_path, since, who).items()
                   if accession not in read)
    for start in range(0, len(forms), FORMS_PER_PART):
        yield forms_part(credentials_path, forms[start:start + FORMS_PER_PART], who)


def insiders_database(credentials_path, who, given=None):
    """The database of insiders' purchases: the one given (a path), or the one on Cloudflare that the credentials file names."""
    if given is not None:
        return given if isinstance(given, lisp_cloud_database.LispCloudDatabase) else str(given)
    market = lisp_cloud_database.database_from(credentials_path, who)
    return lisp_cloud_database.LispCloudDatabase(market.url, market.key, DATABASE_NAME)


def insiders_database_fn(credentials_path):
    """(insiders-database creds) -- the database on Cloudflare of what every company's officers, directors and large owners have bought of its shares in
    the open market since 2016, to look at with sqlite-open: the table insider_purchases (accession, line, filed, traded, cik, company, ticker,
    insider_cik, insider, role, title, owners, security, shares, price, owned_after, planned, footnotes). A job there brings it up to date every day,
    from the SEC's files and forms. insider-screen and insider-screen-backtest read it by themselves."""
    return insiders_database(credentials_path, "insiders-database")


BUILTINS = {
    "insiders-database": insiders_database_fn,
}
