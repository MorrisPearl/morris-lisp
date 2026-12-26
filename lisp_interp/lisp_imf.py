"""International Monetary Fund data, for the Lisp interpreter.

The IMF's DataMapper (https://www.imf.org/external/datamapper) has about
130 yearly statistics for some 200 countries and for groups of them: the
World Economic Outlook's (growth, inflation, debt, the current account,
with forecasts about five years ahead), and others on government finances,
debt, and more. Its API needs no key.

  (imf-data indicator [:countries c :start-year y :end-year y :aggregates #t])
        one statistic: a row for each country, a column for each year
  (imf-series indicator countries [:start-year y :end-year y])
        the same, a row for each year and a column for each country, to chart
  (imf-indicators [words])
        the statistics, or those with the words in their names
  (imf-countries [:aggregates #t])
        the countries, and the IMF's regions and groups

A country is given by its three-letter code ("KEN"), and a statistic by the
IMF's code for it ("NGDP_RPCH" is the growth of real GDP). The API sends a
statistic for every country and year at once, so the choice of countries
and years is made here. It is kept for 12 hours, and the lists for 30 days
(in lisp_http's cache).
"""

import datetime
import json
import urllib.parse

from lisp_core import LispError, keyword_options
from lisp_data_common import countries_table, records_table, text_list, years_table
from lisp_plot_chart import is_off
import lisp_http

API_URL = "https://www.imf.org/external/datamapper/api/v1"
DATA_CACHE_HOURS = 12
LIST_CACHE_HOURS = 24 * 30
DEFAULT_PAST_YEARS = 10             # without :start-year: this year and the 9 before, and all the forecasts
GROUP_LISTS = ["regions", "groups"]


def answer(data, part, who):
    """The named part of a response ("values", "countries", ...); an error if it isn't data."""
    text = lisp_http.as_text(data)
    try:
        return json.loads(text)[part]
    except (ValueError, KeyError, TypeError):
        # (an indicator it doesn't have gets a page saying "Request Rejected")
        said = "it rejected the request" if "Request Rejected" in text else "it says: " + " ".join(text.split())[:300]
        raise LispError("%s: the IMF didn't answer with data; %s (see imf-indicators for the codes it has)"
                        % (who, said))


def request(path, part, cache_hours, who):
    """One request to the API: the named part of the answer."""
    data = lisp_http.download("%s/%s" % (API_URL, path), cache_hours, None, who,
                              check=lambda got: answer(got, part, who))     # (so that an error isn't kept)
    return answer(data, part, who)


def labels(kind, who):
    """{code: name} of the "countries", "regions", or "groups"."""
    return {code: entry["label"].strip()                  # (a few codes have no name, and no data)
            for code, entry in request(kind, kind, LIST_CACHE_HOURS, who).items() if code and entry.get("label")}


def indicator_values(indicator, countries, options, who):
    """({code: {year: value}}, the codes) for one indicator, for the countries (a list of codes; None for all)."""
    indicator = str(indicator)
    first = int(options.get("start-year") or datetime.date.today().year - DEFAULT_PAST_YEARS + 1)
    last = options.get("end-year")
    if last is not None and first > int(last):
        raise LispError("%s: :start-year %d is after :end-year %d" % (who, first, int(last)))
    found = request(urllib.parse.quote(indicator), "values",
                    options.get("cache-hours", DATA_CACHE_HOURS), who).get(indicator, {})
    values = {}
    for code, by_year in found.items():
        kept = {int(year): float(value) for year, value in by_year.items()
                if value is not None and int(year) >= first and (last is None or int(year) <= int(last))}
        if kept:
            values[code] = kept
    codes = list(values) if countries is None else [code for code in countries if code in values]
    if not codes:
        raise LispError("%s: the IMF has no %s for those countries and years" % (who, indicator))
    return values, codes


def all_names(who):
    """{code: name} of every country, region, and group."""
    names = {}
    for kind in GROUP_LISTS + ["countries"]:
        names.update(labels(kind, who))
    return names


def imf_data(indicator, *options):
    """(imf-data indicator [:countries c :start-year y :end-year y :aggregates #t :cache-hours h]) -- one of the
    IMF's statistics, by its code ("NGDP_RPCH", real GDP growth, in percent), as a table with a row for each
    country: country (its three-letter code, as world-shapes' GEOID), name, and a column for each year ("2026").
    :countries is a code or a list of them, which may include regions and groups (see imf-countries); without it,
    all countries, and the groups too if :aggregates is #t. The years are the last 10 and all the forecasts,
    unless :start-year or :end-year says otherwise. No key needed."""
    who = "imf-data"
    options = keyword_options(options, ["countries", "start-year", "end-year", "aggregates", "cache-hours"], who)
    countries = options.get("countries")
    countries = None if countries is None else [c.upper() for c in text_list(countries, who, ":countries")]
    values, codes = indicator_values(indicator, countries, options, who)
    names = all_names(who)
    if countries is None:
        if is_off(options.get("aggregates", False)):
            real = labels("countries", who)
            codes = [code for code in codes if code in real]
        codes = sorted(codes, key=lambda code: names.get(code, code))
    return countries_table(values, names, codes)


def imf_series(indicator, countries, *options):
    """(imf-series indicator countries [:start-year y :end-year y :cache-hours h]) -- one of the IMF's statistics
    for a country or a list of them (or regions or groups), as a table with a row for each year, oldest first: a
    year column, and a column for each, named by its code. For charts. The options are as for imf-data."""
    who = "imf-series"
    options = keyword_options(options, ["start-year", "end-year", "cache-hours"], who)
    asked = [c.upper() for c in text_list(countries, who, "the countries")]
    values, codes = indicator_values(indicator, asked, options, who)
    return years_table(values, codes)


def imf_indicators(words=""):
    """(imf-indicators [words]) -- the IMF DataMapper's statistics, or those with all the words in their names,
    as a table: code, name, unit, dataset, and source."""
    who = "imf-indicators"
    wanted = str(words).lower().split()
    found = []
    for code, entry in request("indicators", "indicators", LIST_CACHE_HOURS, who).items():
        name = (entry.get("label") or "").strip()
        if code and name and all(word in name.lower() for word in wanted):
            found.append({"code": code, "name": name, "unit": entry.get("unit") or "",
                          "dataset": entry.get("dataset") or "", "source": entry.get("source") or ""})
    if not found:
        raise LispError("%s: no indicator's name has %r in it" % (who, str(words)))
    return records_table(found)


def imf_countries(*options):
    """(imf-countries [:aggregates #t]) -- the countries the IMF has data for, as a table: country (the code),
    name, and kind ("country"; with :aggregates #t, also "region" and "group")."""
    who = "imf-countries"
    options = keyword_options(options, ["aggregates"], who)
    kinds = ["countries"] + ([] if is_off(options.get("aggregates", False)) else GROUP_LISTS)
    kind_names = {"countries": "country", "regions": "region", "groups": "group"}
    return records_table([{"country": code, "name": name, "kind": kind_names[kind]}
                          for kind in kinds for code, name in sorted(labels(kind, who).items(), key=lambda p: p[1])])


BUILTINS = {
    "imf-data": imf_data,
    "imf-series": imf_series,
    "imf-indicators": imf_indicators,
    "imf-countries": imf_countries,
}
