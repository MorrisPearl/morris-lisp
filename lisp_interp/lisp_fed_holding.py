"""Bank holding companies' own figures, from their reports to the Federal Reserve (FR Y-9C, and FR Y-9SP for small
ones), for compare-companies and small-bank-screen.

The FDIC's Call Reports are of the banks alone: a holding company's own debt, costs and other businesses are not in them.
Its reports to the Fed have them. They are in the database fed-holding-companies on Cloudflare (the Worker in
cloudflare/schwab-updater serves it, with the address and key that the credentials file has for the database of market
history), loaded from the files of the FFIEC's download page by cloudflare/schwab-updater/load-fed-data.py. A small
holding company reports only as of June and December, a larger one every quarter.

(fed-database creds) is that database, to look at everything in it with sqlite-open."""

import datetime

import lisp_cloud_database
import lisp_fdic
from lisp_core import LispError

DATABASE_NAME = "fed"                   # what the Worker calls it
THOUSAND = 1000                         # the Fed gives amounts in thousands of dollars
DECEMBER = 12
MOST_MONTHS_BEHIND = 6                  # a report older than this, before the banks' latest, is not used
YEARS_READ = 2                          # how many years back reports are read: enough for four quarters

# A report's items: consolidated (FR Y-9C) first, then a small parent company's (FR Y-9SP)
INCOME_ITEMS = ("BHCK4340", "BHSP4340")             # net income, for the year to date
EQUITY_ITEMS = ("BHCK3210", "BHSP3210")             # stockholders' equity
PREFERRED_ITEMS = ("BHCK3283", "BHSP3283")          # perpetual preferred stock, with its surplus

_reports = {}                           # the database's address -> {rssd: HoldingCompany}, read once a session


def first_of(items):
    """The SQL of the first of these items that a report has."""
    return "coalesce(%s)" % ", ".join("json_extract(items, '$.%s')" % item for item in items)


class HoldingCompany:
    """A holding company's reports: {report date: (net income for the year to date, equity, preferred stock)}, in
    dollars, each None if the report hasn't it."""

    def __init__(self, reports):
        self.reports = reports

    def income(self, date):
        report = self.reports.get(date)
        return None if report is None else report[0]

    def equity_at(self, date):
        """(equity, preferred stock) in the report of a date, or None."""
        report = self.reports.get(date)
        return None if report is None or report[1] is None else (report[1], report[2] or 0.0)

    def recent_dates(self, as_of):
        """The report dates up to as_of and not too long before it, newest first."""
        def months(date):
            return date.year * 12 + date.month
        return sorted((d for d in self.reports if d <= as_of and months(as_of) - months(d) <= MOST_MONTHS_BEHIND),
                      reverse=True)

    def latest_equity(self, as_of):
        """(equity, preferred stock, date) of the newest report that has them, or None."""
        for date in self.recent_dates(as_of):
            if self.equity_at(date) is not None:
                return self.equity_at(date) + (date,)
        return None

    def four_quarters(self, as_of):
        """(net income of the four quarters, the date they end) from the newest report, or None: a December report's
        year, or a year to date with the year before's, less that year's to the same date."""
        for date in self.recent_dates(as_of):
            income = self.income(date)
            if income is None:
                continue
            if date.month == DECEMBER:
                return income, date
            last_year = self.income(datetime.date(date.year - 1, DECEMBER, 31))
            year_before = self.income(date.replace(year=date.year - 1))
            if last_year is not None and year_before is not None:
                return income + last_year - year_before, date
        return None


def fed_database(credentials_path, who, needed=False):
    """The database on Cloudflare of the Fed's reports, or None (with needed False) if the credentials file names none."""
    market = lisp_cloud_database.database_from(credentials_path, who, needed)
    return None if market is None else lisp_cloud_database.LispCloudDatabase(market.url, market.key, DATABASE_NAME)


def read_reports(database):
    """{rssd: HoldingCompany} from the database."""
    first = datetime.date(datetime.date.today().year - YEARS_READ, 1, 1)
    rows = lisp_cloud_database.run(database, "SELECT rssd, date, %s, %s, %s FROM filings WHERE date >= ?"
                                   % (first_of(INCOME_ITEMS), first_of(EQUITY_ITEMS), first_of(PREFERRED_ITEMS)),
                                   [first.isoformat()])
    reports = {}
    for rssd, date, *amounts in rows:
        reports.setdefault(int(rssd), {})[datetime.date.fromisoformat(date)] = tuple(
            None if amount is None else THOUSAND * float(amount) for amount in amounts)
    return {rssd: HoldingCompany(by_date) for rssd, by_date in reports.items()}


def holding_companies(credentials_path, who):
    """{rssd: HoldingCompany}: empty, with a line saying why, if the database can't be asked."""
    try:
        database = fed_database(credentials_path, who)
        if database is None:
            return {}
        if database.url not in _reports:
            _reports[database.url] = read_reports(database)
        return _reports[database.url]
    except LispError as problem:
        print("%s: the Fed's reports on holding companies weren't read, so the banks' own figures are used. (%s)"
              % (who, problem))
        return {}


def holding_of_banks(credentials_path, certs, who):
    """The HoldingCompany of banks (FDIC certificate numbers), or None: they must all have the same one."""
    companies = holding_companies(credentials_path, who)
    if not companies:
        return None
    banks = lisp_fdic.fdic_records(credentials_path, "institutions",
                                   {"filters": " OR ".join("CERT:%d" % c for c in certs), "fields": "CERT,RSSDHCR"}, who)
    numbers = {str(bank.get("RSSDHCR") or "") for bank in banks}
    number = numbers.pop() if len(numbers) == 1 else ""
    return companies.get(int(number)) if number.isdigit() else None


def fed_database_fn(credentials_path):
    """(fed-database creds) -- the database on Cloudflare of the Federal Reserve's reports on bank holding companies: its
    table filings has rssd, date, name and items (every value of the report, as JSON by the Fed's code for it). Use it
    where a database path goes, as with sqlite-open. It is read-only."""
    return fed_database(credentials_path, "fed-database", needed=True)


BUILTINS = {
    "fed-database": fed_database_fn,
}
