"""Where banks' mortgage loans are, from the Home Mortgage Disclosure Act data (the CFPB's, https://ffiec.cfpb.gov/data-browser/):
each loan a lender made, with the property's county. lisp_house_prices.py uses it to weight house prices by where a bank lends.

The loans counted are those of the latest LOAN_YEARS years that the lender made (action taken 1: originated) and still had at the end of the year
(purchaser type 0: not sold) -- the closest the data comes to what is on the bank's books. They are mortgages: home purchase, refinance, home equity and
multifamily. Not commercial real estate otherwise, construction lending to builders, or business loans. Banks too small, or with no office in a
metropolitan area, don't file.

A bank is found by its number at the Federal Reserve (RSSD, which the FDIC's Summary of Deposits gives) in HMDA's "public panel" of lenders, which also
says which lenders are a bank's own (its mortgage company). The panel is of the newest year that the FFIEC's files have; a bank that began filing
since is not found.

Downloads are saved for KEPT_HOURS (lisp_http's cache): a year's loans change little after they are published.
"""

import csv
import datetime
import io
import json
import zipfile

import lisp_http
from lisp_core import LispError

PANEL_URL = "https://files.ffiec.cfpb.gov/static-data/snapshot/%d/%d_public_panel_csv.zip"
FILERS_URL = "https://ffiec.cfpb.gov/v2/data-browser-api/view/filers?years=%d"
LOANS_URL = "https://ffiec.cfpb.gov/v2/data-browser-api/view/csv?years=%s&leis=%s&actions_taken=1"
KEPT_HOURS = 24 * 30
LOAN_YEARS = 3                  # the years of loans counted
YEARS_BACK = 5                  # how far back to look for the newest year published, and for a panel
NOT_SOLD = "0"                  # the purchaser type of a loan the lender did not sell


def download(url, who, check=None):
    return lisp_http.download(url, KEPT_HOURS, None, who, check=check)


def newest_first(who):
    """The years that could be the newest published, newest first."""
    this_year = datetime.date.today().year
    return range(this_year - 1, this_year - 1 - YEARS_BACK, -1)


def latest_year(who):
    """The newest year whose loans are published."""
    for year in newest_first(who):
        if json.loads(download(FILERS_URL % year, who)).get("institutions"):
            return year
    raise LispError("%s: found no year of HMDA data" % who)


def lenders_by_rssd(who):
    """{rssd: {lei, ...}} from the newest public panel there is: a lender is listed under its own number and its parent's."""
    problem = None
    for year in newest_first(who):
        try:
            data = download(PANEL_URL % (year, year), who, check=lambda raw: zipfile.ZipFile(io.BytesIO(raw)).close())
        except (LispError, zipfile.BadZipFile) as error:          # (not published: the site answers with a page)
            problem = error
            continue
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            text = archive.read(archive.namelist()[0]).decode("utf-8-sig", errors="replace")
        found = {}
        for lender in csv.DictReader(io.StringIO(text)):
            for field in ("respondent_rssd", "parent_rssd"):
                number = (lender.get(field) or "").strip()
                if number.isdigit() and int(number) > 0:
                    found.setdefault(int(number), set()).add(lender["lei"])
        return found
    raise LispError("%s: found no HMDA panel of lenders: %s" % (who, problem))


def loans_by_county(lei, last_year, who):
    """{county FIPS code: (loans, dollars)} of the loans lender lei made and kept in the LOAN_YEARS years to last_year."""
    years = ",".join(str(year) for year in range(last_year - LOAN_YEARS + 1, last_year + 1))
    text = download(LOANS_URL % (years, lei), who).decode("utf-8", errors="replace")
    counties = {}
    for loan in csv.DictReader(io.StringIO(text)):
        county = (loan.get("county_code") or "").strip()
        if loan.get("purchaser_type") != NOT_SOLD or not county.isdigit():
            continue
        count, amount = counties.get(county, (0, 0.0))
        counties[county] = (count + 1, amount + float(loan.get("loan_amount") or 0))
    return counties
