"""Jobs and unemployment where a bank lends, for the Lisp interpreter: the BLS's Quarterly Census of Employment and Wages (jobs where the employers are)
and Local Area Unemployment Statistics (people employed and unemployed where they live), from the database local-economy on Cloudflare (the Worker in
cloudflare/schwab-updater loads it on the 20th of each month).

  (local-jobs creds "Bergen County, NJ")           jobs, pay and employers every quarter from 2001, a table
  (local-unemployment creds "NJ")                  employed, unemployed and the unemployment rate every month from 2000, a table
  (bank-local-economy creds bank)                  jobs, employment and unemployment in the counties where a bank lends
  (economy-database creds)                         the database, for sqlite-open

A place is "US", a state ("NJ" or "New Jersey"), or a county ("Bergen County, NJ", or its 5 digit FIPS code). A bank's counties and their weights are
those of bank-house-prices (lisp_house_prices.py): its mortgages (HMDA), or else its branches' deposits.

Growth is over whole years, to the latest month: of jobs, a quarter against the same quarter before; of employment (not seasonally adjusted), the average
of the latest AVERAGE_MONTHS months against the same months before. Connecticut's counties were replaced by planning regions partway through, so a
Connecticut county is given the whole state's figures.
"""

import lisp_house_prices
from lisp_core import LispError, NIL, keyword_options
from lisp_house_prices import MILLION, MONTHS_PER_YEAR, months_before, rounded, rows_of, weighted
from lisp_tables import table_from_tuples

DATABASE_NAME = "economy"               # what the Worker calls it
YEARS = (1, 3)                          # growth over this many years
AVERAGE_MONTHS = 3                      # the months of employment and unemployment averaged, against noise
CONNECTICUT = "09"
US_AREA = "US000"
PERCENT = 100


def economy_database(credentials_path, who, given=None):
    """The database of jobs and unemployment: the one given (a path), or the one on Cloudflare the credentials file names."""
    if given is not None and given is not NIL:
        return given if not isinstance(given, str) else str(given)
    import lisp_cloud_database
    market = lisp_cloud_database.database_from(credentials_path, who)
    return lisp_cloud_database.LispCloudDatabase(market.url, market.key, DATABASE_NAME)


def area_of(database, place, who):
    """The one area (the BLS's code) a place's name or FIPS code means, as (area, level, its name)."""
    text = str(place).strip()
    lower = text.lower()
    name, comma, state = (part.strip() for part in text.partition(","))
    if lower in lisp_house_prices.NATIONAL_NAMES:
        condition, values = "level = 'us'", []
    elif text.isdigit() and len(text) == 2:
        condition, values = "area = ?", [text + "000"]
    elif text.isdigit():
        condition, values = "area = ?", [text]
    elif comma:
        condition, values = "level = 'county' AND name = ? COLLATE NOCASE AND state = ?", [name, state.upper()]
    elif len(text) == 2:
        condition, values = "level = 'state' AND state = ?", [text.upper()]
    else:
        condition, values = "level = 'state' AND name = ? COLLATE NOCASE", [text]
    found = rows_of(database, who, "SELECT area, level, name, state FROM places WHERE %s" % condition, values)
    if len(found) != 1:
        raise LispError('%s: there is no one place called "%s" -- "US", a state ("NJ"), or a county ("Bergen County, NJ", or its FIPS code)' % (who, text))
    area, level, found_name, found_state = found[0]
    return area, level, "%s, %s" % (found_name, found_state) if level == "county" else found_name


def local_jobs(credentials_path, place, *options):
    """(local-jobs creds place [:database d]) -- the BLS's count of jobs (QCEW: those of employers in the place) every quarter from 2001: a table of
    month (the quarter's last, a date), jobs (the average of its months), weekly-wage (dollars) and establishments."""
    who = "local-jobs"
    database = economy_database(credentials_path, who, keyword_options(options, ("database",), who).get("database"))
    area = area_of(database, place, who)[0]
    rows = rows_of(database, who, "SELECT month, jobs, weekly_wage, establishments FROM jobs WHERE area = ? ORDER BY month", [area])
    return table_from_tuples([(month + "-01", *rest) for month, *rest in rows], ["month", "jobs", "weekly-wage", "establishments"])


def unemployment_rate(employed, unemployed):
    return PERCENT * unemployed / (employed + unemployed) if employed + unemployed else None


def local_unemployment(credentials_path, place, *options):
    """(local-unemployment creds place [:database d]) -- the people of a place employed and unemployed (LAUS, not seasonally adjusted), every month
    from 2000: a table of month (a date), employed, unemployed and unemployment-rate (percent)."""
    who = "local-unemployment"
    database = economy_database(credentials_path, who, keyword_options(options, ("database",), who).get("database"))
    area = area_of(database, place, who)[0]
    rows = rows_of(database, who, "SELECT month, employed, unemployed FROM labor WHERE area = ? ORDER BY month", [area])
    return table_from_tuples([(month + "-01", employed, unemployed, round(unemployment_rate(employed, unemployed), 2))
                              for month, employed, unemployed in rows], ["month", "employed", "unemployed", "unemployment-rate"])


def economy_database_fn(credentials_path):
    """(economy-database creds) -- the database of jobs and unemployment on Cloudflare, to look at with sqlite-open: the tables places, jobs (area,
    month, jobs, weekly_wage, establishments) and labor (area, month, employed, unemployed)."""
    return economy_database(credentials_path, "economy-database")


# ---------------------------------------------------------------------------
# Every county's changes
# ---------------------------------------------------------------------------

class AreaChanges:
    """One area's: jobs {years: percent growth}, employment {years: percent growth}, rate (the unemployment rate, percent) and rate_change (its change
    over a year, points). Not known is None or left out."""

    def __init__(self):
        self.jobs, self.employment, self.rate, self.rate_change = {}, {}, None, None


def changes_of(jobs, labor, jobs_month, labor_months):
    """The AreaChanges of an area from its {month: jobs} and {month: (employed, unemployed)}; labor_months are the latest AVERAGE_MONTHS."""
    found = AreaChanges()
    for years in YEARS:
        earlier = months_before(jobs_month, years * MONTHS_PER_YEAR)
        if jobs.get(jobs_month) and jobs.get(earlier):
            found.jobs[years] = PERCENT * (jobs[jobs_month] / jobs[earlier] - 1)
        # (only the months both windows have: the BLS has none for October 2025)
        pairs = [(labor[month], labor[months_before(month, years * MONTHS_PER_YEAR)]) for month in labor_months
                 if month in labor and months_before(month, years * MONTHS_PER_YEAR) in labor]
        if pairs and sum(before[0] for _, before in pairs):
            found.employment[years] = PERCENT * (sum(now[0] for now, _ in pairs) / sum(before[0] for _, before in pairs) - 1)
    now = [labor[month] for month in labor_months if month in labor]
    if now:
        found.rate = unemployment_rate(sum(e for e, _ in now), sum(u for _, u in now))
    both = [(labor[month], labor[months_before(month, MONTHS_PER_YEAR)]) for month in labor_months
            if month in labor and months_before(month, MONTHS_PER_YEAR) in labor]
    if both:
        found.rate_change = (unemployment_rate(sum(n[0] for n, _ in both), sum(n[1] for n, _ in both))
                             - unemployment_rate(sum(b[0] for _, b in both), sum(b[1] for _, b in both)))
    return found


class CountyEconomy:
    """What has happened to jobs and unemployment in every county, state and the whole country: areas[area] = AreaChanges, names[area] = (name,
    state), jobs_month and labor_month (the latest month of each)."""

    def __init__(self, database, who):
        self.jobs_month = self.latest(database, who, "jobs")
        self.labor_month = self.latest(database, who, "labor")
        labor_months = [months_before(self.labor_month, i) for i in range(AVERAGE_MONTHS)]
        wanted_jobs = [self.jobs_month] + [months_before(self.jobs_month, y * MONTHS_PER_YEAR) for y in YEARS]
        wanted_labor = sorted({months_before(month, y * MONTHS_PER_YEAR) for month in labor_months for y in (0,) + YEARS})
        jobs, labor = {}, {}
        for area, month, count in self.months_of(database, who, "jobs", "jobs", wanted_jobs):
            jobs.setdefault(area, {})[month] = count
        for area, month, employed, unemployed in self.months_of(database, who, "labor", "employed, unemployed", wanted_labor):
            labor.setdefault(area, {})[month] = (employed, unemployed)
        self.areas = {area: changes_of(jobs.get(area, {}), labor.get(area, {}), self.jobs_month, labor_months) for area in set(jobs) | set(labor)}
        self.names = {area: (name, state) for area, name, state in rows_of(database, who, "SELECT area, name, state FROM places")}

    @staticmethod
    def latest(database, who, table):
        found = rows_of(database, who, "SELECT MAX(month) FROM %s WHERE area = ?" % table, [US_AREA])
        if not found or found[0][0] is None:
            raise LispError("%s: the database of jobs and unemployment has nothing in its table %s" % (who, table))
        return found[0][0]

    @staticmethod
    def months_of(database, who, table, columns, months):
        sql = "SELECT area, month, %s FROM %s WHERE month IN (%s)" % (columns, table, ", ".join("?" * len(months)))
        return rows_of(database, who, sql, months)

    def of_county(self, fips):
        area = CONNECTICUT + "000" if fips.startswith(CONNECTICUT) else fips
        return self.areas.get(area, AreaChanges())


class EconomyRow:
    """One county of a bank's (or all of them together, or the whole country): its share of the bank's dollars (percent) and its changes."""

    def __init__(self, county, state, share, changes):
        self.county, self.state, self.share, self.changes = county, state, share, changes


class EconomyReport:
    """A company's jobs and unemployment for a report: rows (its counties, largest first), overall (all of them, weighted by dollars), national (the
    whole country's), jobs_month, labor_month, and source (what the weights are)."""

    def __init__(self, lending, economy):
        self.source, self.jobs_month, self.labor_month = lending.source, economy.jobs_month, economy.labor_month
        total = sum(amount for _, amount in lending.counties.values())
        self.rows = []
        for county, (_, amount) in sorted(lending.counties.items(), key=lambda item: -item[1][1]):
            area = CONNECTICUT + "000" if county.startswith(CONNECTICUT) else county
            name, state = economy.names.get(area, ("county " + county, ""))
            self.rows.append(EconomyRow(name, state or "", PERCENT * amount / total if total else None, economy.of_county(county)))
        overall = AreaChanges()
        of = economy.of_county
        overall.jobs = {y: weighted(lending.counties, lambda c: of(c).jobs.get(y)) for y in YEARS}
        overall.employment = {y: weighted(lending.counties, lambda c: of(c).employment.get(y)) for y in YEARS}
        overall.rate = weighted(lending.counties, lambda c: of(c).rate)
        overall.rate_change = weighted(lending.counties, lambda c: of(c).rate_change)
        self.overall = EconomyRow("all", "", PERCENT if total else None, overall)
        self.national = EconomyRow("United States", "", None, economy.areas.get(US_AREA, AreaChanges()))


def report_for_lending(credentials_path, lending, who, given=None):
    """The EconomyReport of where a bank lends (a lisp_house_prices.Lending)."""
    return EconomyReport(lending, CountyEconomy(economy_database(credentials_path, who, given), who))


def report_for_company(credentials_path, lending_report, ticker, who):
    """(EconomyReport, "") for a bank in a report (three-statement-model, compare-companies) whose house prices are lending_report, or (None, why
    not): a report is made without it rather than not at all."""
    lending = getattr(lending_report, "lending", None)
    if lending is None:
        return None, ""
    try:
        return report_for_lending(credentials_path, lending, who), ""
    except LispError as problem:
        return None, "No jobs and unemployment for %s: %s" % (ticker, str(problem).split(": ", 1)[-1])


BANK_COLUMNS = (["county", "state", "share %"] + ["jobs %dyr %%" % y for y in YEARS] + ["employment %dyr %%" % y for y in YEARS]
                + ["unemployment %", "unemployment change 1yr", "weighted by"])


def bank_local_economy(credentials_path, bank, *options):
    """(bank-local-economy creds bank [:database d :house-database h]) -- the counties where a bank (as for bank-house-prices) lends, with the growth
    of jobs (QCEW) and of employment (LAUS) over 1 and 3 years, the unemployment rate, and its change over a year, largest first; then all of them,
    weighted by dollars, and the United States."""
    who = "bank-local-economy"
    given = keyword_options(options, ("database", "house-database"), who)
    certs = lisp_house_prices.bank_certs(credentials_path, bank, who)
    lending = lisp_house_prices.BankLocations(credentials_path, certs, who).lending(certs)
    if not lending.counties:
        raise LispError("%s: found no loans or branches for %s" % (who, bank))
    report = report_for_lending(credentials_path, lending, who, given.get("database"))

    def values(row):
        changes = row.changes
        return (row.county, row.state, rounded(row.share), *(rounded(changes.jobs.get(y)) for y in YEARS),
                *(rounded(changes.employment.get(y)) for y in YEARS), rounded(changes.rate), rounded(changes.rate_change), report.source)
    return table_from_tuples([values(row) for row in report.rows + [report.overall, report.national]], BANK_COLUMNS)


BUILTINS = {
    "local-jobs": local_jobs,
    "local-unemployment": local_unemployment,
    "economy-database": economy_database_fn,
    "bank-local-economy": bank_local_economy,
}
