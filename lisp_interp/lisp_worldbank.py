"""World Bank data, for the Lisp interpreter.

The World Bank's Indicators API (https://api.worldbank.org) serves the
databases of its DataBank (https://databank.worldbank.org): the World
Development Indicators -- about 1,500 statistics for some 200 countries,
yearly, many from 1960 -- and about 70 others. No key is needed.

  (worldbank-data indicator [:countries c :start-year y :end-year y
                  :latest #t :aggregates #t :source s])
        one statistic: a row for each country, a column for each year
  (worldbank-series indicator countries [:start-year y :end-year y :source s])
        the same, a row for each year and a column for each country, to chart
  (worldbank-search words [:source s])
        the indicators whose names have the words in them
  (worldbank-countries [:aggregates #t])
        the countries: codes, names, regions, income levels, capitals
  (worldbank-sources)
        the databases

A country is given by its ISO 3166 code, three letters ("KEN") or two,
and a statistic by the World Bank's code for it ("NY.GDP.MKTP.CD" is GDP).
Data is kept for 12 hours, and the lists for 30 days (in lisp_http's cache).
"""

import json
import urllib.parse

from lisp_core import LispError, LispString, keyword_options
from lisp_data_common import countries_table, records_table, text_list, year_range, years_table
from lisp_plot_chart import is_off
import lisp_http

API_URL = "https://api.worldbank.org/v2"
DATA_CACHE_HOURS = 12
LIST_CACHE_HOURS = 24 * 30
RECORDS_PER_PAGE = 20000            # more than any one indicator has for all countries over 60 years
MAIN_SOURCE = 2                     # the World Development Indicators


def answer(data, who):
    """What a response holds: (what it says about itself, its records). An error if it isn't data."""
    text = lisp_http.as_text(data)
    try:
        parsed = json.loads(text)
        if "message" in parsed[0]:
            said = "; ".join(message.get("value", "") for message in parsed[0]["message"])
            raise LispError("%s: the World Bank says: %s (check the indicator's code with worldbank-search, and "
                            "the countries' with worldbank-countries)" % (who, said))
        return parsed[0], parsed[1] or []
    except (ValueError, KeyError, IndexError, TypeError):
        raise LispError("%s: the World Bank didn't answer with data; it says: %s" % (who, " ".join(text.split())[:300]))


def records(path, params, cache_hours, who):
    """Every record a request gives, over all its pages."""
    found, page, pages = [], 1, 1
    while page <= pages:
        query = dict(params, format="json", per_page=RECORDS_PER_PAGE, page=page)
        url = "%s/%s?%s" % (API_URL, path, urllib.parse.urlencode(query))
        # (checked before it's kept, so that an error isn't)
        data = lisp_http.download(url, cache_hours, None, who, check=lambda got: answer(got, who))
        about, rows = answer(data, who)
        found.extend(rows)
        pages = int(about.get("pages") or 0)
        page += 1
    return found


def country_records(who):
    """The World Bank's countries, and its groups of them ("Aggregates"), as it describes them."""
    return records("country", {}, LIST_CACHE_HOURS, who)


def is_aggregate(country):
    return country["region"]["value"].strip() == "Aggregates"


def indicator_values(indicator, countries, options, who):
    """({code: {year: value}}, {code: name}, {two-letter code: code}) for one indicator, for the countries (a
    list of codes; None for all)."""
    first, last = year_range(options, who)
    path = "country/%s/indicator/%s" % (";".join(urllib.parse.quote(code) for code in countries or ["all"]),
                                        urllib.parse.quote(str(indicator)))
    params = {"date": "%d:%d" % (first, last)}
    if options.get("source") is not None:
        params["source"] = options["source"]
    values, names, from_two_letters = {}, {}, {}
    for record in records(path, params, options.get("cache-hours", DATA_CACHE_HOURS), who):
        if record["value"] is None:
            continue
        # (a few groups of countries have no three-letter code)
        code = record.get("countryiso3code") or record["country"]["id"]
        # (a year, or for the few databases with quarters or months, text such as "2024Q1")
        year = int(record["date"]) if record["date"].isdigit() else record["date"]
        values.setdefault(code, {})[year] = float(record["value"])
        names[code] = record["country"]["value"]
        from_two_letters[record["country"]["id"]] = code
    if not values:
        raise LispError("%s: the World Bank has no %s for those countries from %d to %d"
                        % (who, indicator, first, last))
    return values, names, from_two_letters


def worldbank_data(indicator, *options):
    """(worldbank-data indicator [:countries c :start-year y :end-year y :latest #t :aggregates #t :source s
    :cache-hours h]) -- one of the World Bank's statistics, by its code ("NY.GDP.MKTP.CD", GDP in dollars), as a
    table with a row for each country: country (its three-letter code, as world-shapes' GEOID), name, and a column
    for each year ("2024"). :countries is a code or a list of them; all of them without it, leaving out groups of
    countries ("Euro area") unless :aggregates is #t. The years are the last 10, unless :start-year or :end-year
    says otherwise. :latest #t gives instead columns value and year, each country's newest value in those years.
    :source picks another database than the World Development Indicators, by its number from worldbank-sources.
    No key needed."""
    who = "worldbank-data"
    options = keyword_options(options, ["countries", "start-year", "end-year", "latest", "aggregates", "source",
                                        "cache-hours"], who)
    countries = options.get("countries")
    countries = None if countries is None else text_list(countries, who, ":countries")
    values, names, _ = indicator_values(indicator, countries, options, who)
    codes = list(values)
    if countries is None and is_off(options.get("aggregates", False)):
        real = {country["id"] for country in country_records(who) if not is_aggregate(country)}
        codes = [code for code in codes if code in real]
    return countries_table(values, names, sorted(codes, key=names.get), not is_off(options.get("latest", False)))


def worldbank_series(indicator, countries, *options):
    """(worldbank-series indicator countries [:start-year y :end-year y :source s :cache-hours h]) -- one of the
    World Bank's statistics for a country or a list of them, as a table with a row for each year, oldest first: a
    year column, and a column for each country, named by its three-letter code. For charts. The options are as for
    worldbank-data."""
    who = "worldbank-series"
    options = keyword_options(options, ["start-year", "end-year", "source", "cache-hours"], who)
    asked = [code.upper() for code in text_list(countries, who, "the countries")]
    values, _, from_two_letters = indicator_values(indicator, asked, options, who)
    # (in the order asked for; a two-letter code is answered with the three-letter one)
    codes = [from_two_letters.get(code, code) for code in asked]
    codes = [code for code in codes if code in values]
    codes += [code for code in values if code not in codes]
    return years_table(values, codes)


def worldbank_search(words, *options):
    """(worldbank-search words [:source s]) -- the indicators whose names have all the words in them, as a table:
    code, name, and source (the database). Only the World Development Indicators are searched, unless :source
    gives another database's number (from worldbank-sources), or "all" (about 30,000 indicators: a 15 MB
    download)."""
    who = "worldbank-search"
    options = keyword_options(options, ["source"], who)
    source = options.get("source", MAIN_SOURCE)
    params = {} if str(source).lower() == "all" else {"source": source}
    wanted = str(words).lower().split()
    found = [{"code": record["id"], "name": record["name"], "source": record["source"]["value"]}
             for record in records("indicator", params, LIST_CACHE_HOURS, who)
             if all(word in record["name"].lower() for word in wanted)]
    if not found:
        raise LispError("%s: no indicator's name has %r in it%s" % (
            who, str(words), "" if not params else " (try :source \"all\")"))
    return records_table(found)


def worldbank_countries(*options):
    """(worldbank-countries [:aggregates #t]) -- the World Bank's countries, as a table: country (the three-letter
    code), name, region, income (level), capital, longitude, and latitude. :aggregates #t includes its groups of
    countries too."""
    who = "worldbank-countries"
    options = keyword_options(options, ["aggregates"], who)
    with_groups = not is_off(options.get("aggregates", False))
    return records_table([{"country": c["id"], "name": c["name"], "region": c["region"]["value"].strip(),
                           "income": c["incomeLevel"]["value"], "capital": c["capitalCity"],
                           "longitude": float(c["longitude"]) if c["longitude"] else None,
                           "latitude": float(c["latitude"]) if c["latitude"] else None}
                          for c in country_records(who) if with_groups or not is_aggregate(c)])


def worldbank_sources():
    """(worldbank-sources) -- the World Bank's databases, as a table: source (its number, for :source), name, and
    updated."""
    return records_table([{"source": int(s["id"]), "name": s["name"], "updated": s["lastupdated"]}
                          for s in records("sources", {}, LIST_CACHE_HOURS, "worldbank-sources")])


BUILTINS = {
    "worldbank-data": worldbank_data,
    "worldbank-series": worldbank_series,
    "worldbank-search": worldbank_search,
    "worldbank-countries": worldbank_countries,
    "worldbank-sources": worldbank_sources,
}
