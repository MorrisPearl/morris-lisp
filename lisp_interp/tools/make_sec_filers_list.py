"""Make a spreadsheet of every company that filed a 10-K or a 10-Q with the SEC in a year, with where its stock trades:

    python3 tools/make_sec_filers_list.py CREDENTIALS_FILE OUTPUT.xlsx [--year 2026] [--submissions submissions.zip]

It takes a few minutes, most of it one download of 1.6 gigabytes, which is deleted afterwards. (--submissions names a copy already
downloaded, which is kept.)

Where each part comes from:

  Which companies: EDGAR's index of every filing of the year. Amended reports (10-K/A) and those for a change of fiscal year (10-KT) count.
  About each company: the SEC's submissions.zip, which has a file for each company with its details and its latest filings.
  Which market of an exchange: Nasdaq's directories of listed stocks (nasdaqtrader.com). The SEC says only "Nasdaq" or "NYSE"; the
      directories tell the Nasdaq Global Select Market from the Capital Market, and the NYSE from NYSE American and NYSE Arca.
  Which tier over the counter: Schwab's quotes, asked for only the tickers that aren't in the directories.

The credentials file needs sec_user_agent, and a Schwab sign-in."""
import argparse
import collections
import datetime
import json
import os
import sys
import tempfile
import time
import urllib.request
import zipfile

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lisp_http
import lisp_schwab
import lisp_sec
import lisp_sec_filings

WHO = "make_sec_filers_list"
REPORTS_OF_A_YEAR = {"10-K", "10-K/A", "10-KT", "10-KT/A"}
REPORTS_OF_A_QUARTER = {"10-Q", "10-Q/A", "10-QT", "10-QT/A"}
DELISTING_FORMS = {"25", "25-NSE"}                      # a security is taken off an exchange
STOPPED_REPORTING_FORMS = {"15-12B", "15-12G", "15-15D"}    # a security's registration, or the duty to report, ends

SUBMISSIONS_URL = "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip"
DOWNLOAD_TIMEOUT_SECONDS = 120
DOWNLOAD_PIECE_BYTES = 2 ** 20
SECONDS_BETWEEN_REQUESTS = 0.25                         # the SEC allows 10 requests a second
COMPANY_PAGE = "https://www.sec.gov/edgar/browse/?CIK=%d"

NASDAQ_LIST_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt"
OTHER_LIST_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"
DIRECTORY_CACHE_HOURS = 12
# The codes of the two directories, as nasdaqtrader.com/trader.aspx?id=symboldirdefs explains them. (It doesn't explain F: its test
# stocks are named "TXSE Test Stk", and the SEC has the companies with it on the TXSE.)
NASDAQ_MARKETS = {"Q": "NASDAQ Global Select Market", "G": "NASDAQ Global Market", "S": "NASDAQ Capital Market"}
OTHER_EXCHANGES = {"N": "NYSE", "A": "NYSE American", "P": "NYSE Arca", "Z": "Cboe BZX", "F": "Texas Stock Exchange (TXSE)",
                   "M": "NYSE Texas", "V": "IEX"}
NASDAQ_STATUSES = {"N": "", "D": "Deficient", "E": "Delinquent", "Q": "Bankrupt", "G": "Deficient and bankrupt",
                   "H": "Deficient and delinquent", "J": "Delinquent and bankrupt", "K": "Deficient, delinquent and bankrupt"}

NO_TICKER = "No ticker"
NOT_LISTED_NOW = "Not on an exchange now (SEC still says %s)"
NO_MARKET_FOUND = "Has a ticker, but no market found"
NO_NUMBER = {"", "000000000"}                           # a company with no tax number

Listing = collections.namedtuple("Listing", "market security status")


# ---------------------------------------------------------------------------
# The SEC
# ---------------------------------------------------------------------------

def filers(credentials_path, year):
    """The companies that filed a 10-K or 10-Q in the year: {CIK number: the day of the year's latest filing of any form, "2026-12-23"}."""
    reporting, latest_day = set(), {}
    for cik, _, form, filed, _ in lisp_sec.filing_index(credentials_path, datetime.date(year, 1, 1), datetime.date(year, 12, 31), WHO):
        latest_day[cik] = max(filed, latest_day.get(cik, ""))
        if form in REPORTS_OF_A_YEAR | REPORTS_OF_A_QUARTER:
            reporting.add(cik)
    return {cik: latest_day[cik] for cik in sorted(reporting)}


def download_submissions(credentials_path, path):
    """Save the SEC's submissions.zip at the path, a piece at a time (it is too big to hold in memory)."""
    request = urllib.request.Request(SUBMISSIONS_URL, headers={"User-Agent": lisp_sec.user_agent(credentials_path, WHO)})
    with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response, open(path, "wb") as file:
        while piece := response.read(DOWNLOAD_PIECE_BYTES):
            file.write(piece)


def company_records(credentials_path, submissions_path, latest_days):
    """What the SEC has of each company of latest_days ({CIK number: the day of its latest filing}). submissions.zip lacks the latest filings
    of a few companies: their own pages, which have them, are asked for instead."""
    companies = []
    with zipfile.ZipFile(submissions_path) as submissions:
        for cik, latest_day in latest_days.items():
            company = json.loads(submissions.read("CIK%010d.json" % cik))
            if max(company["filings"]["recent"]["filingDate"], default="") < latest_day:
                time.sleep(SECONDS_BETWEEN_REQUESTS)
                company = lisp_sec_filings.sec_json(lisp_sec_filings.SUBMISSIONS_URL % cik, credentials_path, WHO)
            companies.append(company)
    return companies


def latest_filing(filings, forms, year=None):
    """The latest of the filings (dicts) of these forms, or of any form if forms is None, in the year if one is given; or None."""
    chosen = [filing for filing in filings if (forms is None or filing["form"] in forms)
              and (year is None or filing["filing-date"].startswith(str(year)))]
    return max(chosen, key=lambda filing: filing["filing-date"], default=None)


# ---------------------------------------------------------------------------
# Where a stock trades
# ---------------------------------------------------------------------------

def directory_rows(url):
    """The rows of one of Nasdaq's directories, as dicts. The last line is the time it was made."""
    lines = lisp_http.as_text(lisp_http.download(url, DIRECTORY_CACHE_HOURS, None, WHO)).splitlines()
    headings = lines[0].split("|")
    return [dict(zip(headings, line.split("|"))) for line in lines[1:-1]]


def exchange_listings():
    """Every security listed on an exchange: {symbol: Listing}."""
    listings = {}
    for row in directory_rows(NASDAQ_LIST_URL):
        listings[row["Symbol"]] = Listing(NASDAQ_MARKETS[row["Market Category"]], row["Security Name"],
                                          NASDAQ_STATUSES[row["Financial Status"]])
    for row in directory_rows(OTHER_LIST_URL):
        listings[row["ACT Symbol"]] = Listing(OTHER_EXCHANGES[row["Exchange"]], row["Security Name"], "")
    return listings


def split_ticker(ticker):
    """A ticker as the SEC writes it, as (stock, kind, class): BRK-B is ("BRK", "class", "B"), F-PB ("F", "preferred", "B"), and
    NE-WTA ("NE", "warrant", "A")."""
    stock, _, suffix = ticker.partition("-")
    if not suffix:
        return stock, "", ""
    if suffix.startswith("WT"):
        return stock, "warrant", suffix[2:]
    if suffix.startswith("P") and len(suffix) <= 2:
        return stock, "preferred", suffix[1:]
    if suffix in ("UN", "U"):
        return stock, "unit", ""
    if suffix in ("RI", "R"):
        return stock, "right", ""
    return stock, "class", suffix


def directory_symbols(ticker):
    """How Nasdaq's directories may write a ticker of the SEC's: BRK-B as BRK.B, F-PB as F$B, and a warrant, NE-WT, as NE.W."""
    stock, kind, letter = split_ticker(ticker)
    return {"": [stock],
            "warrant": [stock + ".W" + letter, stock + ".WS" + letter, stock + ".WS." + letter],
            "preferred": [stock + "$" + letter],
            "unit": [stock + ".U"],
            "right": [stock + ".R"],
            "class": [stock + "." + letter]}[kind]


def schwab_symbol(ticker):
    """How Schwab writes a ticker of the SEC's: BRK-B as BRK/B, and F-PB as F/PRB."""
    stock, kind, letter = split_ticker(ticker)
    return {"": stock,
            "warrant": stock + "/WS" + ("/" + letter if letter else ""),
            "preferred": stock + "/PR" + letter,
            "unit": stock + "/U",
            "right": stock + "/R",
            "class": stock + "/" + letter}[kind]


def listing_of(ticker, listings):
    """The ticker's Listing on an exchange, or None."""
    return next((listings[symbol] for symbol in directory_symbols(ticker) if symbol in listings), None)


def over_the_counter_tiers(credentials_path, tickers):
    """{ticker: its tier of OTC Markets}, for those of the tickers that Schwab says trade over the counter."""
    tiers = {}
    for start in range(0, len(tickers), lisp_schwab.QUOTES_AT_ONCE):
        asked = tickers[start:start + lisp_schwab.QUOTES_AT_ONCE]
        answer = lisp_schwab.api_get(credentials_path, "/marketdata/v1/quotes", WHO,
                                     {"symbols": ",".join(schwab_symbol(ticker) for ticker in asked), "fields": "quote,reference"}) or {}
        for ticker in asked:
            tier = lisp_schwab.otc_tier((answer.get(schwab_symbol(ticker)) or {}).get("reference") or {})
            if tier:
                tiers[ticker] = tier
    return tiers


def market_of(ticker, sec_exchange, listings, tiers):
    """(where the ticker trades, whether that is a market it trades on now)."""
    listing = listing_of(ticker, listings)
    if listing:
        return listing.market, True
    if ticker in tiers or sec_exchange == "OTC":
        tier = tiers.get(ticker, lisp_schwab.UNKNOWN_TIER)
        return "OTC: " + ("tier unknown" if tier == lisp_schwab.UNKNOWN_TIER else tier), ticker in tiers
    if sec_exchange in (None, "", "None"):
        return NO_MARKET_FOUND, False
    return NOT_LISTED_NOW % sec_exchange, False


# ---------------------------------------------------------------------------
# A row of the list
# ---------------------------------------------------------------------------

def to_date(text):
    return datetime.date.fromisoformat(text) if text else None


def address_text(address):
    """An address on one line."""
    parts = [address.get("street1"), address.get("street2"), address.get("city"), address.get("stateOrCountryDescription"),
             address.get("zipCode")]
    return ", ".join(part for part in parts if part)


def former_names_text(names):
    return "; ".join("%s (until %s)" % (name["name"], name["to"][:10]) if name.get("to") else name["name"] for name in names)


def company_row(company, year, listings, tiers):
    """The company's row: {heading: value, or (value, link)}."""
    cik = int(company["cik"])
    filings = lisp_sec_filings.filing_rows(cik, company["filings"]["recent"])
    last = latest_filing(filings, None)
    annual, quarterly = (latest_filing(filings, forms, year) for forms in (REPORTS_OF_A_YEAR, REPORTS_OF_A_QUARTER))
    delisting, stopped = (latest_filing(filings, forms, year) for forms in (DELISTING_FORMS, STOPPED_REPORTING_FORMS))

    # The SEC puts a company's main stock first, but may keep a ticker that is no longer used: take the first that trades now.
    tickers = [(ticker, exchange) + market_of(ticker, exchange, listings, tiers)
               for ticker, exchange in zip(company["tickers"], company["exchanges"])]
    ticker, sec_exchange, market, _ = next((t for t in tickers if t[3]), tickers[0] if tickers else (None, None, NO_TICKER, False))
    listing = listing_of(ticker, listings) if ticker else None
    business = company["addresses"]["business"]

    def day(filing):
        return (to_date(filing["filing-date"]), filing["url"]) if filing else None

    return {
        "Company": company["name"],
        "Ticker": ticker,
        "Where it trades": market,
        "Last SEC filing": day(last),
        "Form of last filing": last["form"],
        "Latest 10-K": day(annual),
        "10-K for period ended": to_date(annual["report-date"]) if annual else None,
        "Latest 10-Q": day(quarterly),
        "10-Q for period ended": to_date(quarterly["report-date"]) if quarterly else None,
        "Industry (SIC)": company["sicDescription"],
        "SIC code": int(company["sic"]) if company["sic"] else None,
        "SEC review office": company["ownerOrg"],
        "Filer category": "; ".join(part for part in company["category"].split("<br>") if part),
        "City": business["city"],
        "State or country": business["stateOrCountryDescription"],
        "Incorporated in": company["stateOfIncorporationDescription"],
        "Fiscal year ends": "%s-%s" % (company["fiscalYearEnd"][:2], company["fiscalYearEnd"][2:]) if company["fiscalYearEnd"] else None,
        "Delisting notice (Form 25)": day(delisting),
        "Stopped reporting (Form 15)": day(stopped),
        "NASDAQ status": listing.status if listing else None,
        "Security of the ticker": listing.security.strip() if listing else None,
        "All tickers": ", ".join(company["tickers"]),
        "Exchange per SEC": sec_exchange,
        "CIK": (cik, COMPANY_PAGE % cik),
        "Tax number (EIN)": None if (company["ein"] or "") in NO_NUMBER else company["ein"],
        "LEI": company["lei"],
        "Kind of entity": company["entityType"],
        "Phone": company["phone"],
        "Business address": address_text(business),
        "Mailing address": address_text(company["addresses"]["mailing"]),
        "Former names": former_names_text(company["formerNames"]),
    }


# ---------------------------------------------------------------------------
# The spreadsheet
# ---------------------------------------------------------------------------

COLUMN_WIDTHS = {"Company": 42, "Where it trades": 32, "Industry (SIC)": 36, "SEC review office": 30, "Filer category": 40, "City": 18,
                 "State or country": 16, "Incorporated in": 16, "Security of the ticker": 45, "All tickers": 24, "Phone": 16,
                 "Business address": 50, "Mailing address": 50, "Former names": 60}
USUAL_COLUMN_WIDTH = 13
HEADING_HEIGHT = 32
HEADING_FILL = PatternFill("solid", fgColor="1F3864")
HEADING_FONT = Font(bold=True, color="FFFFFF")
LINK_FONT = Font(color="0563C1", underline="single")
DATE_FORMAT = "yyyy-mm-dd"


def write_headings(sheet, headings):
    sheet.append(headings)
    for cell in sheet[1]:
        cell.fill, cell.font = HEADING_FILL, HEADING_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    sheet.row_dimensions[1].height = HEADING_HEIGHT


def write_companies(sheet, rows):
    headings = list(rows[0])
    write_headings(sheet, headings)
    for row_number, row in enumerate(rows, start=2):
        for column_number, heading in enumerate(headings, start=1):
            value, link = row[heading] if isinstance(row[heading], tuple) else (row[heading], None)
            if value in (None, ""):
                continue
            cell = sheet.cell(row_number, column_number, value)
            if link:
                cell.hyperlink, cell.font = link, LINK_FONT
            if isinstance(value, datetime.date):
                cell.number_format = DATE_FORMAT
    for column_number, heading in enumerate(headings, start=1):
        sheet.column_dimensions[get_column_letter(column_number)].width = COLUMN_WIDTHS.get(heading, USUAL_COLUMN_WIDTH)
    sheet.freeze_panes = "C2"                           # the headings, the company's name, and its ticker stay in view
    sheet.auto_filter.ref = sheet.dimensions


def write_counts(sheet, rows):
    """How many companies trade on each market, the most first."""
    write_headings(sheet, ["Where it trades", "Companies"])
    for market, count in collections.Counter(row["Where it trades"] for row in rows).most_common():
        sheet.append([market, count])
    sheet.append(["Total", len(rows)])
    for cell in sheet[sheet.max_row]:
        cell.font = Font(bold=True)
    sheet.column_dimensions["A"].width = 46
    sheet.column_dimensions["B"].width = USUAL_COLUMN_WIDTH


def notes(year):
    return [
        "Made %s." % datetime.date.today().isoformat(),
        "Which companies: every one that filed a 10-K or 10-Q in %d (amended reports, and those for a change of fiscal year, count), from "
        "EDGAR's index of filings. Foreign companies that file 20-F or 40-F instead are not here." % year,
        "Many are not operating companies: asset-backed securities trusts (industry \"Asset-Backed Securities\"), commodity and crypto funds, "
        "blank-check companies, and subsidiaries that report because of their bonds. Most of those have no ticker.",
        "Last SEC filing: the latest filing of any kind the SEC lists for the company, including ones that others made about it (Form 4 by its "
        "officers, Schedule 13G by its shareholders). The dates link to the filings, and the CIK number to the company's page at the SEC.",
        "Where it trades: the SEC says only the exchange (\"Exchange per SEC\"). The NASDAQ market, and which NYSE exchange, are from Nasdaq's "
        "directories of listed stocks; the over-the-counter tier is from Schwab, which has none for a few.",
        "\"Not on an exchange now\": the SEC still has the ticker on an exchange, but the exchanges' directories don't. Most of these companies "
        "were bought or delisted during the year; the Form 25 and Form 15 columns usually say when.",
        "Delisting notice (Form 25): one filed in %d. It may be for only one of the company's securities, such as a preferred stock or "
        "warrants, while its common stock is still listed. The same goes for Form 15." % year,
        "NASDAQ status: \"Deficient\" fails a rule for staying listed (often a price under $1), and \"Delinquent\" is late with a report. "
        "Empty if neither, or if it isn't on NASDAQ.",
        "Ticker: the first the SEC lists that trades now. \"All tickers\" has the rest: other classes, preferred stocks, warrants, and notes.",
    ]


def write_notes(sheet, year):
    sheet.column_dimensions["A"].width = 120
    for note in notes(year):
        sheet.append([note])
        sheet.cell(sheet.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")


def write_workbook(path, rows, year):
    workbook = openpyxl.Workbook()
    companies = workbook.active
    companies.title = "Companies"
    write_companies(companies, rows)
    write_counts(workbook.create_sheet("Counts by market"), rows)
    write_notes(workbook.create_sheet("Notes"), year)
    workbook.save(path)


# ---------------------------------------------------------------------------

def make_list(credentials_path, submissions_path, year):
    """The rows of the list, by the company's name."""
    companies = company_records(credentials_path, submissions_path, filers(credentials_path, year))
    listings = exchange_listings()
    unlisted = sorted({ticker for company in companies for ticker in company["tickers"] if not listing_of(ticker, listings)})
    tiers = over_the_counter_tiers(credentials_path, unlisted)
    rows = [company_row(company, year, listings, tiers) for company in companies]
    return sorted(rows, key=lambda row: row["Company"].upper())


def main():
    parser = argparse.ArgumentParser(description="A spreadsheet of the companies that filed a 10-K or 10-Q in a year.")
    parser.add_argument("credentials")
    parser.add_argument("output")
    parser.add_argument("--year", type=int, default=datetime.date.today().year)
    parser.add_argument("--submissions", help="a copy of the SEC's submissions.zip already downloaded")
    arguments = parser.parse_args()

    with tempfile.TemporaryDirectory() as folder:
        submissions_path = arguments.submissions or os.path.join(folder, "submissions.zip")
        if not arguments.submissions:
            download_submissions(arguments.credentials, submissions_path)
        rows = make_list(arguments.credentials, submissions_path, arguments.year)
    write_workbook(arguments.output, rows, arguments.year)
    print("%d companies, in %s" % (len(rows), arguments.output))


if __name__ == "__main__":
    main()
