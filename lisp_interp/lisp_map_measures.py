"""The statistics a map can color places by, or size symbols by, by name
(plot-map's and plot-county-map's :color-by and :size-by):

- for US counties and states, population and demographics from the Census
  Bureau's American Community Survey (ACS), its 5-year estimates;
- for the world's countries, economic and demographic statistics from the
  World Bank's World Development Indicators.

  (map-measures)    every name, and where its numbers come from
  (census-history creds name [options])
                    a Census statistic in each year, for a map that changes
                    with the year (column-slider)

A statistic without a name here can be asked for by its own code: an ACS
variable ("B19013_001E") or a World Bank indicator ("SP.DYN.LE00.IN").
"""

import math
import re

from lisp_core import LispError, NIL, Pair, keyword_options, pairs_to_list
from lisp_data_common import records_table
import lisp_census
import lisp_maps
import lisp_worldbank

ACS_DATASET = "acs/acs5"
SQUARE_METERS_PER_SQUARE_MILE = 2589988.11
ACS_FIRST_YEAR = 2009               # the first 5-year estimates (2005 to 2009)

# How a statistic is written in a legend
COUNT = "{:,.0f}"
DOLLARS = "${:,.0f}"
PERCENT = "{:.1f}%"
NUMBER = "{:,.1f}"

# The Census's statistics: name -> (the variable, or the variables added up; the variable they are a percent of, or
# None for a statistic that is one variable as it is). Those census-profile gives, and a few more.
ACS_MEASURES = {key: (numerator, denominator) for key, numerator, denominator in lisp_census.PROFILE_ITEMS}
ACS_MEASURES.update({
    "under-18": (["B09001_001E"], "B01003_001E"),
    "65-or-over": (["B01001_%03dE" % n for n in list(range(20, 26)) + list(range(44, 50))],     # men's ages, women's
                   "B01001_001E"),
    "foreign-born": (["B05002_013E"], "B05002_001E"),
    "population-density": ("B01003_001E", None),                # per square mile of land
})
ACS_FORMATS = {"population": COUNT, "households": COUNT, "median-age": NUMBER, "population-density": NUMBER,
               "median-household-income": DOLLARS, "per-capita-income": DOLLARS, "median-home-value": DOLLARS,
               "median-gross-rent": DOLLARS}                    # the others are percents

# The World Bank's: name -> (indicator, format)
WORLD_BANK_MEASURES = {
    "population": ("SP.POP.TOTL", COUNT),
    "population-growth": ("SP.POP.GROW", PERCENT),
    "population-density": ("EN.POP.DNST", NUMBER),              # per square kilometer
    "urban": ("SP.URB.TOTL.IN.ZS", PERCENT),
    "under-15": ("SP.POP.0014.TO.ZS", PERCENT),
    "65-or-over": ("SP.POP.65UP.TO.ZS", PERCENT),
    "life-expectancy": ("SP.DYN.LE00.IN", NUMBER),
    "fertility-rate": ("SP.DYN.TFRT.IN", NUMBER),               # births per woman
    "infant-mortality": ("SP.DYN.IMRT.IN", NUMBER),             # per 1,000 births
    "literacy-rate": ("SE.ADT.LITR.ZS", PERCENT),
    "gdp": ("NY.GDP.MKTP.CD", DOLLARS),
    "gdp-per-capita": ("NY.GDP.PCAP.CD", DOLLARS),
    "gdp-per-capita-ppp": ("NY.GDP.PCAP.PP.CD", DOLLARS),
    "gdp-growth": ("NY.GDP.MKTP.KD.ZG", PERCENT),
    "gni-per-capita": ("NY.GNP.PCAP.CD", DOLLARS),
    "inflation": ("FP.CPI.TOTL.ZG", PERCENT),
    "unemployment-rate": ("SL.UEM.TOTL.ZS", PERCENT),
    "poverty-rate": ("SI.POV.DDAY", PERCENT),                   # below the international poverty line
    "gini": ("SI.POV.GINI", NUMBER),                            # inequality of income: 0 (none) to 100
    "government-debt": ("GC.DOD.TOTL.GD.ZS", PERCENT),          # of GDP, the central government's
    "trade": ("NE.TRD.GNFS.ZS", PERCENT),                       # exports and imports, of GDP
    "internet-users": ("IT.NET.USER.ZS", PERCENT),
    "electricity-access": ("EG.ELC.ACCS.ZS", PERCENT),
}

ACS_CODE = re.compile(r"[A-Z][A-Z0-9]*_\d{3}E")                 # "B19013_001E"
WORLD_BANK_CODE = re.compile(r"[A-Z]{2}(\.[A-Z0-9]+)+")         # "SP.DYN.LE00.IN"


def census_values(name, level, land_areas, credentials_path, year, who):
    """({code: value}, label, format) of an ACS statistic for every county or state (level). land_areas: {code:
    square meters of land}, for population-density."""
    if name in ACS_MEASURES:
        numerator, denominator = ACS_MEASURES[name]
        value_format = ACS_FORMATS.get(name, PERCENT)
        label = name.replace("-", " ")
    elif ACS_CODE.fullmatch(name):
        numerator, denominator = name, None
        value_format, label = COUNT, name
    else:
        raise LispError("%s: there's no statistic %r for US places -- (map-measures) lists them, or give an ACS "
                        "variable, such as \"B19013_001E\"" % (who, name))
    if credentials_path is None:
        raise LispError("%s: give :creds, your credentials file, to get the Census's numbers" % who)
    numerators = [numerator] if isinstance(numerator, str) else numerator
    variables = numerators + ([denominator] if denominator else [])
    year = NIL if year is None else year
    used_year = lisp_census.dataset_path(credentials_path, ACS_DATASET, year, who).split("/")[0]
    rows, _ = lisp_census.census_query(credentials_path, ACS_DATASET, variables, level + ":*", {"year": year}, who)
    header, records = rows[0], rows[1:]

    def number(record, variable):
        value = lisp_census.cell_value(record[header.index(variable)], False)
        return value if isinstance(value, (int, float)) else math.nan

    values = {}
    for record in records:
        code = record[header.index("state")] + (record[header.index("county")] if level == "county" else "")
        value = sum(number(record, variable) for variable in numerators)
        if denominator:
            total = number(record, denominator)
            value = 100.0 * value / total if total else math.nan
        if name == "population-density":
            area = land_areas.get(code)
            value = value / (area / SQUARE_METERS_PER_SQUARE_MILE) if area else math.nan
            label = "people per square mile"
        if not math.isnan(value):
            values[code] = value
    return values, "%s (ACS %s)" % (label, used_year), value_format


def world_bank_values(name, year, who):
    """({three-letter code: value}, label, format) of a World Bank statistic for every country: the year's values,
    or without a year, each country's newest of the last ten."""
    if name in WORLD_BANK_MEASURES:
        indicator, value_format = WORLD_BANK_MEASURES[name]
        label = name.replace("-", " ")
    elif WORLD_BANK_CODE.fullmatch(name):
        indicator, value_format, label = name, NUMBER, name
    else:
        raise LispError("%s: there's no statistic %r for countries -- (map-measures) lists them, or give a World "
                        "Bank indicator's code, such as \"SP.DYN.LE00.IN\" (worldbank-search finds them)"
                        % (who, name))
    options = {} if year is None else {"start-year": year, "end-year": year}
    series, _, _ = lisp_worldbank.indicator_values(indicator, None, options, who)
    values = {code: years[max(years)] for code, years in series.items()}
    when = "latest" if year is None else str(int(year))
    return values, "%s (World Bank, %s)" % (label, when), value_format


def census_history(credentials_path, name, *options):
    """(census-history creds measure [:level "county" :from y :to y :states s]) -- an ACS statistic (a name from
    map-measures, or a variable) for every county or state in each year, as a table: year, GEOID, value. For a map that
    changes with the year (column-slider). :level is "county" or "state"; :from and :to are the years (the 5-year
    estimates that end in them). Without :from, they start at the first year that has the statistic; without :to,
    they end at the latest.
    :states is a state or a list of them, to have only theirs."""
    who = "census-history"
    options = keyword_options(options, ["level", "from", "to", "states"], who)
    name, credentials_path = str(name), str(credentials_path)
    level = str(options.get("level", "county"))
    if level not in ("county", "state"):
        raise LispError('%s: :level is "county" or "state"' % who)
    first = int(options.get("from", ACS_FIRST_YEAR))
    last = options.get("to")
    if last is None:
        last = lisp_census.dataset_path(credentials_path, ACS_DATASET, NIL, who).split("/")[0]
    last = int(last)
    if first > last:
        raise LispError("%s: :from %d is after :to %d" % (who, first, last))
    wanted = None
    if options.get("states") is not None:
        states = options["states"]
        states = pairs_to_list(states) if isinstance(states, Pair) else [states]
        wanted = {lisp_maps.state_code(state, who) for state in states}
    areas = {}
    if name == "population-density":
        years = [None] + lisp_maps.RETIRED_COUNTIES_YEARS
        areas = (lisp_maps.county_land_areas("20m", years, who) if level == "county"
                 else lisp_maps.state_land_areas("20m", who))
    rows = []
    for year in range(first, last + 1):
        try:
            values, _, _ = census_values(name, level, areas, credentials_path, year, who)
        except LispError as error:
            # (without :from, the years before the Census first asked the question are left out)
            if "from" not in options and not rows and year < last and "unknown variable" in str(error):
                continue
            raise
        rows.extend({"year": year, "GEOID": code, "value": values[code]}
                    for code in sorted(values) if wanted is None or code[:2] in wanted)
    return records_table(rows)


def map_measures():
    """(map-measures) -- the statistics plot-map and plot-county-map can color or size by (:color-by, :size-by), as
    a table: measure (its name), places ("US counties and states", or "countries"), source, and code (the Census's
    variables or the World Bank's indicator)."""
    rows = []
    for name, (numerator, denominator) in ACS_MEASURES.items():
        code = numerator if isinstance(numerator, str) else " + ".join(numerator)
        rows.append({"measure": name, "places": "US counties and states", "source": "Census ACS",
                     "code": code + (" / " + denominator if denominator else "")})
    for name, (indicator, _) in WORLD_BANK_MEASURES.items():
        rows.append({"measure": name, "places": "countries", "source": "World Bank", "code": indicator})
    return records_table(rows)


BUILTINS = {
    "census-history": census_history,
    "map-measures": map_measures,
}
