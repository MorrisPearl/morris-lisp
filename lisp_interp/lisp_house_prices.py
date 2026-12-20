"""House prices, for the Lisp interpreter: Zillow's Home Value Index and its forecast for the year ahead, from the database house-prices on
Cloudflare (the Worker in cloudflare/schwab-updater loads it on the 20th of each month), and the house prices where a bank has its branches.

  (house-price-appreciation creds "Bergen County, NJ" "2021-11" "2026-11" [:annual #t])   the change in percent between two months
  (expected-house-price-appreciation creds "New York, NY" [:months 12])                   Zillow's forecast, percent
  (house-prices creds place)                                                              every month's value, a table
  (house-price-places creds "bergen")                                                     the places whose names have that in them
  (bank-house-prices creds bank)                                                          the counties of a bank's branches
  (housing-database creds)                                                                the database, for sqlite-open

A place is "United States" (or "US"), a state ("NJ" or "New Jersey"), a county ("Bergen County, NJ", or its 5 digit FIPS code), or a metropolitan
area, named by its main city as Zillow names it ("New York, NY"). A month is a date, or text "2026-11" or "2026-11-30".

The value is the typical home's (all homes, the middle third of the market, smoothed and seasonally adjusted). Zillow revises its past values as it goes,
so the whole history is as of the last load. Its forecasts are only of the United States and of metropolitan areas: a county's is its metropolitan
area's, and a state has none.

A bank's branches and their deposits are the FDIC's Summary of Deposits (as of June 30 of each year). A bank's house prices are those of the counties its
branches are in, each county weighted by the deposits of the bank's branches there. That is where the bank gathers deposits, which for a small bank is
near where it lends, but not for every bank (deposits booked at the head office, loans made far away).
"""

import datetime
import sqlite3

import lisp_cloud_database
import lisp_fdic
from lisp_core import LispDate, LispError, NIL, Pair, keyword_options, pairs_to_list
from lisp_tables import table_from_tuples

DATABASE_NAME = "housing"               # what the Worker calls it
MONTHS_PER_YEAR = 12
FORECAST_MONTHS = 12                    # the forecast used unless :months says otherwise
BANK_YEARS = (1, 2, 3)                    # bank-house-prices: the changes over this many years, to the latest month
COUNTY_DIGITS = 5
STATE_DIGITS = 2
THOUSAND = 1000                         # the FDIC gives deposits in thousands of dollars
MILLION = 1e6
BANKS_PER_REQUEST = 50                  # how many certificate numbers one request to the FDIC names
BRANCH_FIELDS = "CERT,STCNTYBR,DEPSUMBR,YEAR"
NATIONAL_NAMES = ("us", "usa", "united states")

# Connecticut replaced its counties with planning regions, which the FDIC uses; Zillow still has the counties. Each region is given the county that
# has most of it, so a Connecticut branch's house prices are only approximately those where it is.
CONNECTICUT_REGIONS = {
    "09110": "09003",       # Capitol: Hartford
    "09120": "09001",       # Greater Bridgeport: Fairfield
    "09130": "09007",       # Lower Connecticut River Valley: Middlesex
    "09140": "09009",       # Naugatuck Valley: New Haven
    "09150": "09015",       # Northeastern Connecticut: Windham
    "09160": "09005",       # Northwest Hills: Litchfield
    "09170": "09009",       # South Central Connecticut: New Haven
    "09180": "09011",       # Southeastern Connecticut: New London
    "09190": "09001",       # Western Connecticut: Fairfield
}


# ---------------------------------------------------------------------------
# The database
# ---------------------------------------------------------------------------

def housing_database(credentials_path, who, given=None):
    """The house price database: the one given (a path, for one of your own), or the one on Cloudflare the credentials file names."""
    if given is not None and given is not NIL:
        if isinstance(given, lisp_cloud_database.LispCloudDatabase):
            return given
        return str(given)
    market = lisp_cloud_database.database_from(credentials_path, who)
    return lisp_cloud_database.LispCloudDatabase(market.url, market.key, DATABASE_NAME)


def rows_of(database, who, sql, values=()):
    """The rows of a query, of the database on Cloudflare or of a file."""
    if isinstance(database, lisp_cloud_database.LispCloudDatabase):
        return list(lisp_cloud_database.run(database, sql, values))
    try:
        connection = sqlite3.connect("file:%s?mode=ro" % database, uri=True)
        try:
            return connection.execute(sql, list(values)).fetchall()
        finally:
            connection.close()
    except sqlite3.Error as problem:
        raise LispError("%s: %s: %s" % (who, database, problem))


class Place:
    """A row of the table places."""

    def __init__(self, place_id, level, name, state, fips, metro_id):
        self.id, self.level, self.name, self.state, self.fips, self.metro_id = place_id, level, name, state, fips, metro_id

    def __str__(self):
        return self.name if self.level != "county" else "%s, %s" % (self.name, self.state)


PLACE_COLUMNS = "place_id, level, name, state, fips, metro_id"


def places_where(database, who, condition, values):
    return [Place(*row) for row in rows_of(database, who, "SELECT %s FROM places WHERE %s" % (PLACE_COLUMNS, condition), values)]


def place_conditions(text):
    """The ways a place's name may be read, as (condition, values) on the table places, the likeliest first."""
    lower = text.lower()
    if lower in NATIONAL_NAMES:
        return [("level = 'us'", [])]
    if text.isdigit() and len(text) in (STATE_DIGITS, COUNTY_DIGITS):
        return [("fips = ? AND level = ?", [text, "county" if len(text) == COUNTY_DIGITS else "state"])]
    name, comma, state = (part.strip() for part in text.partition(","))
    if comma:
        return [("level = 'county' AND name = ? COLLATE NOCASE AND state = ?", [name, state.upper()]),
                ("level = 'metro' AND name = ? COLLATE NOCASE", ["%s, %s" % (name, state.upper())])]
    if len(text) == STATE_DIGITS:
        return [("level = 'state' AND state = ?", [text.upper()])]
    return [("level = 'state' AND name = ? COLLATE NOCASE", [text])]


def find_place(database, place, who):
    """The one Place a name (or FIPS code) means."""
    text = str(place).strip()
    for condition, values in place_conditions(text):
        found = places_where(database, who, condition, values)
        if len(found) == 1:
            return found[0]
    raise LispError('%s: there is no one place called "%s" -- a state ("NJ"), a county ("Bergen County, NJ"), a metropolitan area ("New York, NY"), '
                    'or "United States"; (house-price-places creds "part of a name") lists places' % (who, text))


# ---------------------------------------------------------------------------
# Months and changes
# ---------------------------------------------------------------------------

def month_of(value, who):
    """A date, or text "2026-11" or "2026-11-30", as the month "2026-11"."""
    if isinstance(value, LispDate):
        return value.date.isoformat()[:7]
    text = str(value).strip()
    try:
        return datetime.date.fromisoformat(text if len(text) > 7 else text + "-01").isoformat()[:7]
    except ValueError:
        raise LispError('%s: a month is a date or text like "2026-11", not %s' % (who, text))


def months_before(month, months):
    """The month that many months before "2026-11"."""
    count = int(month[:4]) * MONTHS_PER_YEAR + int(month[5:7]) - 1 - months
    return "%04d-%02d" % (count // MONTHS_PER_YEAR, count % MONTHS_PER_YEAR + 1)


def value_in(database, place, month, who):
    found = rows_of(database, who, "SELECT value FROM house_prices WHERE place_id = ? AND month = ?", [place.id, month])
    if found:
        return found[0][0]
    first, last = rows_of(database, who, "SELECT MIN(month), MAX(month) FROM house_prices WHERE place_id = ?", [place.id])[0]
    raise LispError("%s: no value for %s in %s -- it has %s to %s" % (who, place, month, first, last))


def house_price_appreciation(credentials_path, place, start, end, *options):
    """(house-price-appreciation creds place from to [:annual #f :database d]) -- the change, in percent, of the typical home's value in place (a
    state, county, metropolitan area or "United States") between two months (dates, or text like "2021-11"), from Zillow's Home Value Index. :annual #t
    gives the change a year, compounded."""
    who = "house-price-appreciation"
    given = keyword_options(options, ("annual", "database"), who)
    database = housing_database(credentials_path, who, given.get("database"))
    found = find_place(database, place, who)
    first, last = month_of(start, who), month_of(end, who)
    ratio = value_in(database, found, last, who) / value_in(database, found, first, who)
    if given.get("annual") not in (None, False, NIL):
        months = (int(last[:4]) - int(first[:4])) * MONTHS_PER_YEAR + int(last[5:]) - int(first[5:])
        if months == 0:
            raise LispError("%s: :annual needs two different months" % who)
        ratio = ratio ** (MONTHS_PER_YEAR / months)
    return 100 * (ratio - 1)


def forecasts(database, who, place_ids, months):
    """{place_id: percent} of the latest forecast `months` months ahead, for those of the places that have one."""
    sql = ("SELECT place_id, percent FROM house_price_forecasts WHERE months = ? AND base_month = "
           "(SELECT MAX(base_month) FROM house_price_forecasts)")
    wanted = set(place_ids)
    return {place_id: percent for place_id, percent in rows_of(database, who, sql, [months]) if place_id in wanted}


def expected_house_price_appreciation(credentials_path, place, *options):
    """(expected-house-price-appreciation creds place [:months 12 :database d]) -- the change, in percent, that Zillow forecasts in the typical home's
    value in place over the next 1, 3 or 12 months (from the latest month it has). For the United States and metropolitan areas; a county's is its
    metropolitan area's. A state has none."""
    who = "expected-house-price-appreciation"
    given = keyword_options(options, ("months", "database"), who)
    database = housing_database(credentials_path, who, given.get("database"))
    found = find_place(database, place, who)
    months = int(given.get("months", FORECAST_MONTHS))
    asked = found.metro_id if found.level == "county" else found.id
    percent = forecasts(database, who, [asked], months).get(asked)
    if percent is None:
        raise LispError("%s: Zillow has no %d month forecast for %s (it forecasts the United States and metropolitan areas 1, 3 and 12 months ahead)"
                        % (who, months, found))
    return percent


def house_prices(credentials_path, place, *options):
    """(house-prices creds place [:database d]) -- Zillow's Home Value Index of a place, every month: a table of month (the first of the month, a
    date) and value (dollars)."""
    who = "house-prices"
    given = keyword_options(options, ("database",), who)
    database = housing_database(credentials_path, who, given.get("database"))
    found = find_place(database, place, who)
    rows = rows_of(database, who, "SELECT month, value FROM house_prices WHERE place_id = ? ORDER BY month", [found.id])
    return table_from_tuples([(month + "-01", value) for month, value in rows], ["month", "value"])


def house_price_places(credentials_path, part, *options):
    """(house-price-places creds "part of a name" [:database d]) -- the places whose names have that in them: a table of name, level ("us", "state",
    "metro" or "county"), state, and fips (a county's or state's Census code)."""
    who = "house-price-places"
    given = keyword_options(options, ("database",), who)
    database = housing_database(credentials_path, who, given.get("database"))
    rows = rows_of(database, who, "SELECT name, level, state, fips FROM places WHERE name LIKE ? ORDER BY level, state, name",
                   ["%%%s%%" % str(part).strip()])
    return table_from_tuples(rows, ["name", "level", "state", "fips"])


def housing_database_fn(credentials_path):
    """(housing-database creds) -- the database of house prices on Cloudflare, to look at with sqlite-open: the tables places, house_prices and
    house_price_forecasts."""
    return housing_database(credentials_path, "housing-database")


# ---------------------------------------------------------------------------
# A bank's branches
# ---------------------------------------------------------------------------

class CountyPrices:
    """What has happened to the house prices of every county, and what is forecast: changes[fips] = {years: percent}, forecast[fips] = percent (its
    metropolitan area's, a year ahead), names[fips] = (county, state), and latest (the month the changes end with)."""

    def __init__(self, database, who):
        latest = rows_of(database, who, "SELECT MAX(month) FROM house_prices WHERE place_id IN (SELECT place_id FROM places WHERE level = 'us')")
        if not latest or latest[0][0] is None:
            raise LispError("%s: the house price database has nothing in it" % who)
        self.latest = latest[0][0]
        earlier = {years: months_before(self.latest, years * MONTHS_PER_YEAR) for years in BANK_YEARS}
        months = [self.latest] + list(earlier.values())
        sql = ("SELECT p.fips, p.name, p.state, p.metro_id, h.month, h.value FROM places p JOIN house_prices h ON h.place_id = p.place_id "
               "WHERE p.level = 'county' AND h.month IN (%s)" % ", ".join("?" * len(months)))
        values, self.names, metros = {}, {}, {}
        for fips, name, state, metro_id, month, value in rows_of(database, who, sql, months):
            values.setdefault(fips, {})[month] = value
            self.names[fips], metros[fips] = (name, state), metro_id
        self.changes = {fips: {years: 100 * (by_month[self.latest] / by_month[month] - 1) for years, month in earlier.items() if month in by_month}
                        for fips, by_month in values.items() if self.latest in by_month}
        ahead = forecasts(database, who, set(metros.values()), FORECAST_MONTHS)
        self.forecast = {fips: ahead[metro_id] for fips, metro_id in metros.items() if metro_id in ahead}


def latest_deposit_year(credentials_path, who):
    newest = lisp_fdic.fdic_records(credentials_path, "sod", {"fields": "YEAR", "sort_by": "YEAR", "sort_order": "DESC", "limit": 1}, who)
    if not newest:
        raise LispError("%s: the FDIC sent no Summary of Deposits" % who)
    return int(newest[0]["YEAR"])


def branches(credentials_path, certs, who):
    """The branches of the banks with these certificate numbers (None: every bank's), from the latest Summary of Deposits: (year, [(cert, county FIPS
    code, deposits in dollars)])."""
    year = latest_deposit_year(credentials_path, who)
    if certs is None:
        filters = ["YEAR:%d" % year]
    else:
        certs = sorted(certs)
        filters = ["CERT:(%s) AND YEAR:%d" % (" OR ".join(str(c) for c in certs[start:start + BANKS_PER_REQUEST]), year)
                   for start in range(0, len(certs), BANKS_PER_REQUEST)]
    found = []
    for wanted in filters:
        for record in lisp_fdic.fdic_records(credentials_path, "sod", {"filters": wanted, "fields": BRANCH_FIELDS}, who):
            if record.get("STCNTYBR") not in (None, ""):
                county = "%05d" % int(record["STCNTYBR"])
                found.append((int(record["CERT"]), CONNECTICUT_REGIONS.get(county, county), THOUSAND * (record.get("DEPSUMBR") or 0)))
    return year, found


def deposits_by_county(found, certs):
    """{county: (branches, deposits)} of the branches of the banks with these certificate numbers."""
    counties = {}
    for cert, county, deposits in found:
        if cert in certs:
            count, total = counties.get(county, (0, 0))
            counties[county] = (count + 1, total + deposits)
    return counties


def weighted(counties, value_of):
    """The average of value_of(county) over the counties, weighted by deposits, over those that have one; None if none has."""
    known = [(deposits, value_of(county)) for county, (_, deposits) in counties.items() if value_of(county) is not None and deposits > 0]
    total = sum(deposits for deposits, _ in known)
    return sum(deposits * value for deposits, value in known) / total if total else None


class BankPrices:
    """The house prices where a bank (or holding company) has its branches: changes {years: percent} and forecast (percent), weighted by deposits
    (None where not known)."""

    def __init__(self, counties, prices):
        self.changes = {years: weighted(counties, lambda county: prices.changes.get(county, {}).get(years)) for years in BANK_YEARS}
        self.forecast = weighted(counties, prices.forecast.get)


def bank_certs(credentials_path, bank, who):
    """The certificate numbers meant by bank: a number, a name, a list of numbers, or text of numbers ("1 2", as small-bank-screen's column certs)."""
    if isinstance(bank, Pair):
        return {lisp_fdic.bank_cert(credentials_path, one, who) for one in pairs_to_list(bank)}
    if isinstance(bank, str) and all(word.isdigit() for word in bank.split()) and bank.split():
        return {int(word) for word in bank.split()}
    return {lisp_fdic.bank_cert(credentials_path, bank, who)}


def rounded(value):
    return None if value is None else round(value, 2)


BANK_COLUMNS = ["county", "state", "branches", "deposits ($M)", "share %", "house prices 1yr %", "house prices 2yr %", "house prices 3yr %", "forecast 1yr %"]


def bank_house_prices(credentials_path, bank, *options):
    """(bank-house-prices creds bank [:database d]) -- the counties where a bank has its branches (a certificate number, a name, or several numbers as
    in small-bank-screen's column certs), with its deposits there and their share, and what house prices there have done over 1, 2 and 3 years and are
    forecast (the county's metropolitan area) to do in the next, largest deposits first. The last row is all of them, weighted by deposits."""
    who = "bank-house-prices"
    given = keyword_options(options, ("database",), who)
    database = housing_database(credentials_path, who, given.get("database"))
    certs = bank_certs(credentials_path, bank, who)
    year, found = branches(credentials_path, certs, who)
    counties = deposits_by_county(found, certs)
    if not counties:
        raise LispError("%s: the FDIC's %d Summary of Deposits has no branches for %s" % (who, year, ", ".join(str(c) for c in sorted(certs))))
    prices = CountyPrices(database, who)
    total = sum(deposits for _, deposits in counties.values())
    rows = []
    for county, (count, deposits) in sorted(counties.items(), key=lambda item: -item[1][1]):
        name, state = prices.names.get(county, ("county " + county, ""))
        changes = prices.changes.get(county, {})
        rows.append((name, state, count, round(deposits / MILLION, 1), rounded(100 * deposits / total) if total else None,
                     rounded(changes.get(1)), rounded(changes.get(2)), rounded(changes.get(3)), rounded(prices.forecast.get(county))))
    overall = BankPrices(counties, prices)
    rows.append(("all", "", sum(c for c, _ in counties.values()), round(total / MILLION, 1), 100.0 if total else None,
                 rounded(overall.changes[1]), rounded(overall.changes[2]), rounded(overall.changes[3]), rounded(overall.forecast)))
    return table_from_tuples(rows, BANK_COLUMNS)


BUILTINS = {
    "house-price-appreciation": house_price_appreciation,
    "expected-house-price-appreciation": expected_house_price_appreciation,
    "house-prices": house_prices,
    "house-price-places": house_price_places,
    "housing-database": housing_database_fn,
    "bank-house-prices": bank_house_prices,
}
