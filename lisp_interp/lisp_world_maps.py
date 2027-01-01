"""Places all over the world, for maps: countries, their provinces and
districts, and roads, railroads, and rivers.

  (world-shapes level [:in where :resolution r :source s])
        countries ("admin0"), their states or provinces ("admin1"), or the
        districts or counties below those ("admin2"), as a table that
        plot-map draws
  (world-lines kind)
        "roads", "railroads", or "rivers", for plot-map's :lines

The files are downloaded when they are first asked for, and kept for good
with the Census's boundary files (see lisp_maps.maps_directory):

- Natural Earth (https://www.naturalearthdata.com, public domain): the
  countries, the provinces of every country, and the roads, railroads, and
  rivers. Each is one file for the whole world.
- geoBoundaries (https://www.geoboundaries.org): the districts, one file for
  each country, simplified. Each country's has its own open license, which
  is in the table (the license and provider columns), and asks to be credited.

Neither needs a key.
"""

import io
import json
import os
import zipfile

import numpy as np

from lisp_core import LispError, LispString, LispVector, NIL, Pair, keyword_options, pairs_to_list
from lisp_tables import column_vector, make_table_value
import lisp_http
import lisp_maps
import lisp_shapefiles

NATURAL_EARTH_URL = "https://naciscdn.org/naturalearth/{scale}/{theme}/{name}.zip"
GEOBOUNDARIES_URL = "https://www.geoboundaries.org/api/current/gbOpen/{country}/{level}/"

LEVELS = ["admin0", "admin1", "admin2"]
COUNTRY_RESOLUTIONS = ["10m", "50m", "110m"]        # 1:10 million (the most detail) to 1:110 million
CONTINENTS = ["Africa", "Antarctica", "Asia", "Europe", "North America", "Oceania", "South America"]
# Each kind of line: Natural Earth's theme and file
LINE_FILES = {"roads": ("cultural", "ne_10m_roads"),
              "railroads": ("cultural", "ne_10m_railroads"),
              "rivers": ("physical", "ne_10m_rivers_lake_centerlines")}


# ---------------------------------------------------------------------------
# Getting the files
# ---------------------------------------------------------------------------

def kept_file(name, url, who):
    """The bytes of a file, from the maps directory, or downloaded from url and kept there."""
    path = os.path.join(lisp_maps.maps_directory(), name)
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    data = lisp_http.download(url, 0, None, who)
    lisp_maps.keep_file(path, data)
    return data


def natural_earth(scale, theme, name, who):
    """A Natural Earth shapefile: (rows, parts), a dict of values for each record and the parts of its outline or
    line. (Its column names are made lower case: they differ between files.)"""
    data = kept_file(name + ".zip", NATURAL_EARTH_URL.format(scale=scale, theme=theme, name=name), who)
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise LispError("%s: %s.zip in %s isn't a zip file -- delete it, and it will be downloaded again"
                        % (who, name, lisp_maps.maps_directory()))
    names, rows = lisp_maps.read_dbf(archive.read(name + ".dbf"), "utf-8")
    names = [column.lower() for column in names]
    return [dict(zip(names, row)) for row in rows], lisp_shapefiles.read_shp(archive.read(name + ".shp"), who)


def text(row, column):
    """A record's text in a column; "" if it has none. (Natural Earth writes -99 where it has no code.)"""
    value = str(row.get(column) or "").replace("\0", "").strip()
    return "" if value.startswith("-99") else value


# ---------------------------------------------------------------------------
# Countries
# ---------------------------------------------------------------------------

class Country:
    """One of Natural Earth's countries: its codes, names, continent, and outline."""

    def __init__(self, row, rings):
        self.natural_earth_code = text(row, "adm0_a3")          # what its cities and provinces are filed under
        self.code = text(row, "iso_a3_eh") or self.natural_earth_code                 # ISO 3166's three letters
        self.name = text(row, "name")
        self.names = {value.lower() for value in (self.code, self.natural_earth_code, self.name,
                                                  text(row, "name_long"), text(row, "admin")) if value}
        self.continent = text(row, "continent")
        # (Natural Earth writes 0 where it has no figure)
        self.population = row.get("pop_est") or None
        self.gdp = row.get("gdp_md") or None                    # millions of dollars
        self.rings = rings


def all_countries(resolution, who):
    rows, parts = natural_earth(resolution, "cultural", "ne_%s_admin_0_countries" % resolution, who)
    return [Country(row, rings) for row, rings in zip(rows, parts)]


def chosen_countries(where, resolution, who):
    """The countries that :in asks for -- a continent, a country (by name or three-letter code), or a list of
    those; every country without :in."""
    if where is None or where is NIL:
        return all_countries(resolution or "50m", who)
    wanted = [str(w) for w in (pairs_to_list(where) if isinstance(where, Pair) else [where])]
    continents = {name.lower() for name in CONTINENTS}
    # (without a resolution: more detail for countries asked for by name than for continents)
    if resolution is None:
        resolution = "50m" if all(w.lower() in continents for w in wanted) else "10m"
    countries = all_countries(resolution, who)
    chosen = []
    for w in wanted:
        if w.lower() in continents:
            found = [c for c in countries if c.continent.lower() == w.lower()]
        else:
            found = [c for c in countries if w.lower() in c.names]
        if not found:
            raise LispError("%s: there's no country or continent %r -- give a continent (%s), or a country's name "
                            "or three-letter code, such as \"KEN\"" % (who, w, ", ".join(CONTINENTS)))
        chosen.extend(c for c in found if c not in chosen)
    return chosen


def world_table(places, columns):
    """The table of places: GEOID and NAME first, the given other columns, and the outlines. places are dicts
    with a key for each column, and "shape"."""
    names = ["GEOID", "NAME"] + columns
    table = [(name, column_vector([place[name] for place in places])) for name in names]
    table.append(("shape", LispVector([place["shape"] for place in places])))
    return make_table_value(table)


def place(code, name, country, rings, more, parents=()):
    """A row of a table of places. more: the values of its other columns. parents: the outlines of the level above
    it, which a map draws darker."""
    shape = lisp_maps.WorldShape(rings, country.natural_earth_code, country.continent, str(name), parents)
    values = {"GEOID": LispString(code), "NAME": LispString(name), "country": LispString(country.code),
              "continent": LispString(country.continent), "shape": shape}
    values.update(more)
    return values


# ---------------------------------------------------------------------------
# States, provinces, and districts
# ---------------------------------------------------------------------------

def country_outline(country):
    """A country's outline, as one of the darker ones."""
    return lisp_maps.WorldShape(country.rings, country.natural_earth_code, country.continent, country.name)


def natural_earth_provinces(countries, who):
    rows, parts = natural_earth("10m", "cultural", "ne_10m_admin_1_states_provinces", who)
    by_code = {country.natural_earth_code: country for country in countries}
    # each country's outline, from the same 1:10 million map as the provinces, so they line up
    outlines = {country.natural_earth_code: country_outline(country) for country in all_countries("10m", who)
                if country.natural_earth_code in by_code and country.rings}
    places = []
    for row, rings in zip(rows, parts):
        country = by_code.get(text(row, "adm0_a3"))
        if country and rings:
            code = text(row, "iso_3166_2")
            if not code or code.endswith("~"):              # (a province without an ISO code of its own)
                code = text(row, "adm1_code")
            places.append(place(code, text(row, "name"), country, rings,
                                {"type": LispString(text(row, "type_en"))},
                                [outlines[country.natural_earth_code]] if country.natural_earth_code in outlines
                                else []))
    return places


def geojson_rings(geometry):
    """The rings of a GeoJSON Polygon or MultiPolygon, as arrays of (longitude, latitude)."""
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    return [np.array(ring, dtype=float)[:, :2] for polygon in polygons for ring in polygon]


def geoboundaries_parents(country, level, who):
    """The outlines above one country's places at a level: its states or provinces for "admin2", the country for
    "admin1", from geoBoundaries too, so they line up. Natural Earth's outline of the country, if geoBoundaries has
    none."""
    above = "admin1" if level == "admin2" else "admin0"
    try:
        return [row["shape"] for row in geoboundaries_places(country, above, who)]
    except LispError as e:
        if "geoBoundaries has no" not in str(e):
            raise
        return [country_outline(country)]


def geoboundaries_places(country, level, who):
    """One country's places at a level, from geoBoundaries. Its API says where the file is, and its license."""
    name = "geoBoundaries-%s-%s" % (country.code, level.upper())
    url = GEOBOUNDARIES_URL.format(country=country.code, level=level.upper().replace("ADMIN", "ADM"))
    name = name.replace("-ADMIN", "-ADM")

    def about():
        try:
            return json.loads(kept_file(name + ".json", url, who))
        except ValueError:
            raise LispError("%s: geoBoundaries' description of %s isn't JSON -- delete %s.json in %s"
                            % (who, country.name, name, lisp_maps.maps_directory()))
    try:
        description = about()
    except LispError as e:
        if "HTTP 404" not in str(e):
            raise
        raise LispError("%s: geoBoundaries has no %s for %s" % (who, level, country.name))
    data = kept_file(name + ".geojson", description["simplifiedGeometryGeoJSON"], who)
    more = {"license": LispString(description.get("boundaryLicense", "")),
            "provider": LispString(description.get("boundarySource", ""))}
    return [place(feature["properties"]["shapeID"], feature["properties"]["shapeName"], country,
                  geojson_rings(feature["geometry"]), more)
            for feature in json.loads(data)["features"]]


# ---------------------------------------------------------------------------
# The builtins
# ---------------------------------------------------------------------------

def world_shapes(level, *options):
    """(world-shapes level [:in where :resolution r :source s]) -- countries,
    provinces, or districts anywhere in the world, as a table for plot-map: a
    row for each, with GEOID (its code), NAME, country (ISO 3166's three
    letters), continent, and its outline (the shape column).

    The level is "admin0" (countries, which also have population and gdp, in
    millions of dollars), "admin1" (states and provinces, with their type), or
    "admin2" (districts and counties, with their license and provider).

    :in picks a continent ("Africa"), a country (its name or three-letter
    code, "Kenya" or "KEN"), or a list of them; without it, the whole world.
    "admin2" needs :in, since each country is a file of its own.
    :resolution (countries only) is "10m", "50m", or "110m"; the default is
    10m for countries asked for by name, 50m otherwise.

    A map of "admin1" also outlines the countries, darker, and a map of
    "admin2" the states or provinces (plot-map's :borders #f leaves them out).
    :source "geoboundaries" takes "admin1" from geoBoundaries, which agrees
    with its "admin2", instead of from Natural Earth."""
    who = "world-shapes"
    options = keyword_options(options, ["in", "resolution", "source"], who)
    level = str(level).lower()
    if level not in LEVELS:
        raise LispError("%s: the levels are %s" % (who, ", ".join(LEVELS)))
    where = options.get("in")
    resolution = options.get("resolution")
    resolution = None if resolution is None or resolution is NIL else str(resolution)
    if resolution is not None and resolution not in COUNTRY_RESOLUTIONS:
        raise LispError("%s: :resolution is one of %s" % (who, ", ".join(COUNTRY_RESOLUTIONS)))
    source = str(options.get("source", "geoboundaries" if level == "admin2" else "naturalearth")).lower()
    if source not in ("naturalearth", "geoboundaries") or (level, source) in (("admin0", "geoboundaries"),
                                                                             ("admin2", "naturalearth")):
        raise LispError("%s: :source is \"geoboundaries\" only for \"admin1\" or \"admin2\"" % who)
    if source == "geoboundaries" and (where is None or where is NIL):
        raise LispError("%s: give :in, the countries: geoBoundaries has a file for each" % who)
    countries = chosen_countries(where, resolution, who)

    if level == "admin0":
        places = [place(c.code, c.name, c, c.rings, {"population": c.population, "gdp": c.gdp})
                  for c in countries if c.rings]
        columns = ["country", "continent", "population", "gdp"]
    elif source == "naturalearth":
        places = natural_earth_provinces(countries, who)
        columns = ["country", "continent", "type"]
    else:
        wanted = [str(w).lower() for w in (pairs_to_list(where) if isinstance(where, Pair) else [where])]
        if any(w in [name.lower() for name in CONTINENTS] for w in wanted):
            raise LispError("%s: :in must name countries, not continents, for geoBoundaries: each country is a "
                            "file of its own" % who)
        places = []
        for country in countries:
            rows = geoboundaries_places(country, level, who)       # (first: its error names the level asked for)
            parents = geoboundaries_parents(country, level, who)
            for row in rows:
                row["shape"].parents = parents
            places.extend(rows)
        columns = ["country", "continent", "license", "provider"]
    if not places:
        raise LispError("%s: there are no %s places there" % (who, level))
    return world_table(places, columns)


def world_lines(kind):
    """(world-lines kind) -- the world's major "roads", "railroads", or
    "rivers", from Natural Earth, as a table: a row for each stretch, with its
    name (where it has one), type, rank (the smaller, the more important), and
    line (the shape column). plot-map draws them with :lines, keeping to the
    places on the map."""
    who = "world-lines"
    kind = str(kind).lower()
    if kind not in LINE_FILES:
        raise LispError("%s: the kinds are %s" % (who, ", ".join(LINE_FILES)))
    theme, name = LINE_FILES[kind]
    rows, parts = natural_earth("10m", theme, name, who)
    kept = [(row, lines) for row, lines in zip(rows, parts) if lines]
    return make_table_value(
        [("name", column_vector([LispString(text(row, "name")) for row, _ in kept])),
         ("type", column_vector([LispString(text(row, "type") or text(row, "featurecla")) for row, _ in kept])),
         ("rank", column_vector([row.get("scalerank") for row, _ in kept])),          # (small: more important)
         ("shape", LispVector([lisp_maps.LineShape(lines, kind) for _, lines in kept]))])


BUILTINS = {
    "world-shapes": world_shapes,
    "world-lines": world_lines,
}
