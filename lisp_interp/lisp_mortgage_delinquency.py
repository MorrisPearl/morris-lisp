"""Mortgage delinquency, for the Lisp interpreter: the share of mortgages 30 to 89 days late and 90 or more days late, each month since January 2008, in
the United States, each state, each metropolitan area and the larger counties, from the CFPB's Mortgage Performance Trends (drawn from the National
Mortgage Database, a 5% sample of all mortgages); and where a bank lends.

  (mortgage-delinquency "Bergen County, NJ" [:from "2020-01"])   every month's percent 30-89 days late and 90+ days late, a table
  (mortgage-delinquency-places "bergen")                          the places whose names have that in them, and what each has its figures from
  (bank-mortgage-delinquency creds bank)                          the counties where a bank lends, each with its delinquency, and all of them together

A place is "US", a state ("NJ" or "New Jersey"), a county ("Bergen County, NJ", or its 5 digit FIPS code), or a metropolitan area (its name as the
Census Bureau gives it, "New York-Newark-Jersey City, NY-NJ", or its 5 digit CBSA code).

The CFPB publishes counties only where its sample is big enough (about 500 of the 3,100), and about 310 of the 390 metropolitan areas. A county
without its own figures is given its metropolitan area's; one outside any metropolitan area the CFPB has is given the figures of the rural part of its
state ("nonmetro"), or else the state's. Which counties are in which metropolitan area is the Census Bureau's list of July 2023. The table and the bank
rows say where each figure is from.

A bank's counties and their weights are those of bank-house-prices (lisp_house_prices.py): its mortgages (HMDA) or else its branches' deposits.

The CFPB updates the files every three months or so, about six months after the last month in them; they are downloaded again after CACHE_HOURS.
"""

import csv
import io
import re

import lisp_house_prices
import lisp_http
from lisp_core import LispError, NIL, keyword_options
from lisp_house_prices import MILLION, MONTHS_PER_YEAR, months_before, rounded, weighted
from lisp_maps import STATE_CODES
from lisp_tables import table_from_tuples

DOWNLOAD_PAGE = "https://www.consumerfinance.gov/data-research/mortgage-performance-trends/download-the-data/"
FILE_URL = "https://files.consumerfinance.gov/data/mortgage-performance/downloads/%sMortgagesPercent-%s-thru-%s.csv"
LEVEL_FILES = ("County", "MetroArea", "State")                        # the CFPB's names for the files of each level
LATE_30, LATE_90 = "30-89DaysLate", "90-plusDaysLate"                 # and for its two measures
COUNTY_LIST_URL = ("https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx")
CACHE_HOURS = 24 * 7                                                  # a week: the CFPB updates the files a few times a year
COUNTY_LIST_CACHE_HOURS = 24 * 365                                    # the Census list changes once in several years
COUNTY_LIST_HEADER_ROWS = 3                                           # the rows of titles above the Census list's data
CHANGE_YEARS = 1                                                      # bank-mortgage-delinquency: the change over this many years

US = "US"
COUNTY, METRO, NONMETRO, STATE, NATIONAL = "county", "metro", "nonmetro", "state", "US"
STATE_OF_CODE = {code: postal for postal, code in STATE_CODES.items()}


# ---------------------------------------------------------------------------
# The data
# ---------------------------------------------------------------------------

def latest_files_month(who):
    """The last month ("2026-03") of the newest files the CFPB's download page links to."""
    page = lisp_http.as_text(lisp_http.download(DOWNLOAD_PAGE, CACHE_HOURS, None, who))
    months = re.findall(r"CountyMortgagesPercent-%s-thru-(\d{4}-\d{2})\.csv" % LATE_90, page)
    if not months:
        raise LispError("%s: the CFPB's page %s no longer links to its county files" % (who, DOWNLOAD_PAGE))
    return max(months)


def read_file(level, measure, files_month, who):
    """The rows of one of the CFPB's files: (kind, name, state, code, {month: percent}). The county file has a column of states that the others don't;
    its codes are written '01003' (with the quotes)."""
    text = lisp_http.as_text(lisp_http.download(FILE_URL % (level, measure, files_month), CACHE_HOURS, None, who))
    rows = list(csv.reader(io.StringIO(text)))
    header = rows[0]
    first_month = next(i for i, name in enumerate(header) if re.fullmatch(r"\d{4}-\d{2}", name))
    has_state = header[1] == "State"
    found = []
    for row in rows[1:]:
        if len(row) < first_month:
            continue
        kind, name = row[0], row[2] if has_state else row[1]
        state = row[1] if has_state else ""
        code = row[first_month - 1].strip("'")
        values = {}
        for month, text_value in zip(header[first_month:], row[first_month:]):
            try:
                values[month] = float(text_value)
            except ValueError:
                pass                    # a month without a figure
        found.append((kind, name, state, code, values))
    return found


def county_metros(who):
    """{county FIPS code: (CBSA code, its title)} of the counties in metropolitan (not micropolitan) areas, from the Census Bureau's list."""
    import openpyxl
    data = lisp_http.download(COUNTY_LIST_URL, COUNTY_LIST_CACHE_HOURS, None, who)
    sheet = openpyxl.load_workbook(io.BytesIO(data), read_only=True).active
    metros = {}
    for row in list(sheet.iter_rows(values_only=True))[COUNTY_LIST_HEADER_ROWS:]:
        cbsa, title, kind, state_code, county_code = row[0], row[3], row[4], row[9], row[10]
        if cbsa and state_code and county_code and kind == "Metropolitan Statistical Area":
            metros[str(state_code) + str(county_code)] = (str(cbsa), title)
    return metros


class Area:
    """One place the CFPB has figures for: key (US, a state's postal code, a county's FIPS code, a CBSA code, or "34-non"), level, name, state (postal),
    and months {month: (percent 30-89 days late, percent 90+ days late)}."""

    def __init__(self, key, level, name, state):
        self.key, self.level, self.name, self.state = key, level, name, state
        self.months = {}

    def label(self):
        if self.level == COUNTY:
            return "%s, %s" % (self.name, self.state)
        if self.level == NONMETRO:
            return "%s outside metropolitan areas" % self.name
        return self.name


class Delinquency:
    """All of the CFPB's figures: areas {key: Area}, latest (the last month), and metros {county: (CBSA, title)}."""

    def __init__(self, who):
        self.who = who
        files_month = latest_files_month(who)
        self.areas = {}
        for level in LEVEL_FILES:
            for position, measure in enumerate((LATE_30, LATE_90)):
                for kind, name, state, code, values in read_file(level, measure, files_month, who):
                    area = self.area_of_row(kind, name, state, code)
                    for month, value in values.items():
                        pair = area.months.setdefault(month, [None, None])
                        pair[position] = value
        for area in self.areas.values():
            area.months = {month: tuple(pair) for month, pair in area.months.items()}
        self.latest = max(month for area in self.areas.values() for month in area.months)
        self.metros = county_metros(who)

    def area_of_row(self, kind, name, state, code):
        """The Area a row of a file is about (made the first time it's seen)."""
        if kind == "National":
            key, level = US, NATIONAL
        elif kind == "State":
            key, level, state = STATE_OF_CODE.get(code, code), STATE, STATE_OF_CODE.get(code, "")
        elif kind == "County":
            key, level = code, COUNTY
        elif kind == "NonMetroArea":                 # the code is "34-non"
            key, level, state = code, NONMETRO, STATE_OF_CODE.get(code[:2], "")
        else:
            key, level = code, METRO
        if key not in self.areas:
            self.areas[key] = Area(key, level, name, state)
        return self.areas[key]

    def latest_figures(self, county):
        """(30-89 percent, 90+ percent, change in the 90+ percent over CHANGE_YEARS (points), the Area whose figures they are) of a county in the
        latest month; the numbers are None where not known."""
        return self.area_figures(self.area_for_county(county))

    def area_figures(self, area):
        """(30-89 percent, 90+ percent, change in the 90+ percent over CHANGE_YEARS (points), area) of an Area (or None) in the latest month."""
        if area is None or self.latest not in area.months:
            return None, None, None, area
        late_30, late_90 = area.months[self.latest]
        before = area.months.get(months_before(self.latest, CHANGE_YEARS * MONTHS_PER_YEAR), (None, None))[1]
        return late_30, late_90, (rounded(late_90 - before) if late_90 is not None and before is not None else None), area

    def area_for_county(self, county):
        """The Area whose figures a county (FIPS code) is given: its own, its metropolitan area's, the rural part of its state's, or its state's;
        None if the CFPB has none of them."""
        if county in self.areas:
            return self.areas[county]
        metro = self.metros.get(county)
        if metro and metro[0] in self.areas:
            return self.areas[metro[0]]
        state = STATE_OF_CODE.get(county[:2])
        if metro is None and (county[:2] + "-non") in self.areas:
            return self.areas[county[:2] + "-non"]
        return self.areas.get(state)

    def find(self, place):
        """(the Area for a place, a note saying whose figures they are if not the place's own)."""
        text = str(place).strip()
        lower = text.lower()
        if lower in lisp_house_prices.NATIONAL_NAMES:
            return self.areas[US], ""
        if text.upper() in self.areas and self.areas[text.upper()].level == STATE:
            return self.areas[text.upper()], ""
        if text.isdigit() and len(text) == lisp_house_prices.COUNTY_DIGITS:
            if text in self.areas:
                return self.areas[text], ""
            if text[:lisp_house_prices.STATE_DIGITS] in STATE_OF_CODE:
                return self.county_answer(text, text)
            raise LispError("%s: no county or metropolitan area has the code %s" % (self.who, text))
        matches = [area for area in self.areas.values() if area.level != NONMETRO and lower in (area.label().lower(), area.name.lower())]
        if len(matches) == 1:
            return matches[0], ""
        county = self.county_named(text)
        if county:
            return self.county_answer(county, text)
        raise LispError('%s: there is no one place called "%s" -- a state ("NJ"), a county ("Bergen County, NJ"), a metropolitan area '
                        '("New York-Newark-Jersey City, NY-NJ") or "US"; (mortgage-delinquency-places "%s") lists the places with that in their names'
                        % (self.who, text, text))

    def county_named(self, text):
        """The FIPS code of the county "Name County, ST" in the Census list (whether or not the CFPB has it), or None."""
        name, _, state = (part.strip() for part in text.partition(","))
        code = STATE_CODES.get(state.upper())
        if not code:
            return None
        for county in self.county_names_in(code):
            if county[1].lower() == name.lower():
                return county[0]
        return None

    def county_names_in(self, state_code):
        if not hasattr(self, "_county_names"):
            self._county_names = county_names(self.who)
        return self._county_names.get(state_code, [])

    def county_answer(self, county, text):
        area = self.area_for_county(county)
        if area is None:
            raise LispError("%s: the CFPB has no figures for %s, its metropolitan area or its state" % (self.who, text))
        return area, "" if area.key == county else "%s has no figures of its own; these are those of %s" % (text, area.label())


def county_names(who):
    """{state FIPS code: [(county FIPS code, county name)]} of the counties in the Census list (those in metropolitan or micropolitan areas)."""
    import openpyxl
    data = lisp_http.download(COUNTY_LIST_URL, COUNTY_LIST_CACHE_HOURS, None, who)
    sheet = openpyxl.load_workbook(io.BytesIO(data), read_only=True).active
    names = {}
    for row in list(sheet.iter_rows(values_only=True))[COUNTY_LIST_HEADER_ROWS:]:
        name, state_code, county_code = row[7], row[9], row[10]
        if name and state_code and county_code:
            names.setdefault(str(state_code), []).append((str(state_code) + str(county_code), name))
    return names


_loaded = {}


def delinquency(who):
    """The Delinquency, read once per session (the downloads themselves are kept for CACHE_HOURS)."""
    if "data" not in _loaded:
        _loaded["data"] = Delinquency(who)
    return _loaded["data"]


# ---------------------------------------------------------------------------
# Builtins
# ---------------------------------------------------------------------------

def mortgage_delinquency(place, *options):
    """(mortgage-delinquency place [:from "2020-01"]) -- every month's percent of a place's mortgages 30 to 89 days late, and 90 or more days late,
    since January 2008 (or the month :from gives). A county without figures of its own is given those of its metropolitan area, or its state's
    rural part, or its state, and a line says so."""
    who = "mortgage-delinquency"
    given = keyword_options(options, ("from",), who)
    data = delinquency(who)
    area, note = data.find(place)
    if note:
        print(note)
    start = given.get("from")
    start = lisp_house_prices.month_of(start, who) if start not in (None, NIL) else ""
    rows = [(month, late_30, late_90) for month, (late_30, late_90) in sorted(area.months.items()) if month >= start]
    return table_from_tuples(rows, ["month", "30-89 days late %", "90+ days late %"])


def mortgage_delinquency_places(part):
    """(mortgage-delinquency-places "bergen") -- the places (the US, states, metropolitan areas, counties, rural parts of states) whose names have that
    in them, with their level and code. Counties the CFPB has no figures of their own for are listed too, with whose figures they are given."""
    who = "mortgage-delinquency-places"
    data = delinquency(who)
    lower = str(part).strip().lower()
    rows = [(area.label(), area.level, area.key, area.label()) for area in data.areas.values() if lower in area.label().lower()]
    for state_code in sorted(set(code for code in STATE_CODES.values())):
        for county, name in data.county_names_in(state_code):
            label = "%s, %s" % (name, STATE_OF_CODE.get(state_code, ""))
            if county not in data.areas and lower in label.lower():
                area = data.area_for_county(county)
                rows.append((label, COUNTY, county, area.label() if area else None))
    rows.sort(key=lambda row: (row[1], row[0]))
    return table_from_tuples(rows, ["place", "level", "code", "figures of"])


BANK_COLUMNS = ["county", "state", "number", "amount ($M)", "share %", "30-89 days late %", "90+ days late %",
                "90+ change %dyr" % CHANGE_YEARS, "figures of", "weighted by"]


def bank_mortgage_delinquency(credentials_path, bank, *options):
    """(bank-mortgage-delinquency creds bank) -- the counties where a bank (a certificate number, a name, or several numbers as in small-bank-screen's
    column certs) lends -- or, without HMDA loans, has branches -- with the number and dollars of its loans (or branches and deposits) there, their
    share, the percent of all mortgages there 30-89 days and 90+ days late in the latest month, and the change in the 90+ days percent over the year
    before (points), largest first. The last row is all of them, weighted by dollars."""
    who = "bank-mortgage-delinquency"
    keyword_options(options, (), who)
    certs = lisp_house_prices.bank_certs(credentials_path, bank, who)
    data = delinquency(who)
    lending = lisp_house_prices.BankLocations(credentials_path, certs, who).lending(certs)
    if not lending.counties:
        raise LispError("%s: found no loans or branches for %s" % (who, ", ".join(str(c) for c in sorted(certs))))
    total = sum(amount for _, amount in lending.counties.values())
    names = county_names_by_code(data)
    rows = []
    for county, (number, amount) in sorted(lending.counties.items(), key=lambda item: -item[1][1]):
        late_30, late_90, change, area = data.latest_figures(county)
        name = names.get(county, "county " + county)
        rows.append((name, STATE_OF_CODE.get(county[:2], ""), number, round(amount / MILLION, 1), rounded(100 * amount / total if total else None),
                     rounded(late_30), rounded(late_90), rounded(change), area.label() if area else None, lending.source))
    overall = [weighted(lending.counties, lambda county, i=i: data.latest_figures(county)[i]) for i in range(3)]
    rows.append(("all", "", sum(n for n, _ in lending.counties.values()), round(total / MILLION, 1), 100.0 if total else None,
                 *(rounded(value) for value in overall), "as of " + data.latest, lending.source))
    return table_from_tuples(rows, BANK_COLUMNS)


def county_names_by_code(data):
    """{county FIPS code: its name} from the CFPB's counties and the Census list."""
    names = {area.key: area.name for area in data.areas.values() if area.level == COUNTY}
    for state_code in set(STATE_CODES.values()):
        for county, name in data.county_names_in(state_code):
            names.setdefault(county, name)
    return names


class BankDelinquency:
    """The mortgage delinquency where a bank (or holding company) does business (a lisp_house_prices.Lending), weighted by dollars: late_30 and
    late_90 (percents 30-89 and 90+ days late in the latest month), change_90 (the change in late_90 over CHANGE_YEARS, points), each None where not
    known; month (the latest month) and source (LOANS or BRANCHES). For small-bank-screen."""

    def __init__(self, lending, data):
        counties = lending.counties
        self.late_30, self.late_90, self.change_90 = (weighted(counties, lambda county, i=i: data.latest_figures(county)[i]) for i in range(3))
        self.month, self.source = data.latest, lending.source


class DelinquencyRow:
    """One county of a bank's (or all of them together, or the whole country) in a report: its share of the bank's dollars (percent), the percents
    30-89 and 90+ days late, the change in the 90+ percent over CHANGE_YEARS (points), and whose figures they are (figures_of)."""

    def __init__(self, county, state, share, late_30, late_90, change_90, figures_of):
        self.county, self.state, self.share = county, state, share
        self.late_30, self.late_90, self.change_90, self.figures_of = late_30, late_90, change_90, figures_of


class DelinquencyReport:
    """A company's mortgage delinquency for a report (three-statement-model, compare-companies): rows (its counties, largest first), overall (all
    of them, weighted by dollars), national (the whole country's), month (the latest), and source (what the weights are)."""

    def __init__(self, lending, data):
        self.source, self.month = lending.source, data.latest
        total = sum(amount for _, amount in lending.counties.values())
        names = county_names_by_code(data)
        self.rows = []
        for county, (_, amount) in sorted(lending.counties.items(), key=lambda item: -item[1][1]):
            late_30, late_90, change_90, area = data.latest_figures(county)
            self.rows.append(DelinquencyRow(names.get(county, "county " + county), STATE_OF_CODE.get(county[:2], ""),
                                            100 * amount / total if total else None, late_30, late_90, change_90, area.label() if area else None))
        overall = BankDelinquency(lending, data)
        self.overall = DelinquencyRow("all", "", 100.0 if total else None, overall.late_30, overall.late_90, overall.change_90, None)
        late_30, late_90, change_90, area = data.area_figures(data.areas.get(US))
        self.national = DelinquencyRow("United States", "", None, late_30, late_90, change_90, area.label() if area else None)


def report_for_company(lending_report, ticker, who):
    """(DelinquencyReport, "") for a bank in a report whose house prices are lending_report (lisp_house_prices.LendingReport: its counties and
    weights), or (None, why not): a report is made without it rather than not at all."""
    lending = getattr(lending_report, "lending", None)
    if lending is None:
        return None, ""
    try:
        return DelinquencyReport(lending, delinquency(who)), ""
    except LispError as problem:
        return None, "No mortgage delinquency for %s: %s" % (ticker, str(problem).split(": ", 1)[-1])


BUILTINS = {
    "mortgage-delinquency": mortgage_delinquency,
    "mortgage-delinquency-places": mortgage_delinquency_places,
    "bank-mortgage-delinquency": bank_mortgage_delinquency,
}
