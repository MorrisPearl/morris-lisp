"""Maps, for the Lisp interpreter: the Census Bureau's boundaries of states,
counties, census tracts, ZIP code areas, and more (census-shapes), and maps
of them drawn with an equal-area projection (plot-map) -- each place
colored by a value, and a symbol drawn on each, sized by a value.

  (census-shapes level [:state s :year y :resolution r])
        the places of one kind -- states, counties, ... -- as a table: their
        codes (GEOID), names, land and water areas, and outlines
  (plot-map shapes [options])
        a map of them; it goes where every chart goes (a notebook,
        or the console's summary), and save-chart saves it
  (plot-county-map lists [options])
        a map of amounts by county, such as banks' deposits (from
        fdic-county-deposits): a symbol in each county, its area in
        proportion to the amount, with a color and shape for each list

Both can color places, or size symbols, by a statistic named with :color-by
or :size-by: the Census's population and demographics for counties and
states, the World Bank's for countries (lisp_map_measures).

plot-map also draws the places of any other shapefile (read-shapefile,
in lisp_shapefiles.py, which reads the Census's files too). A map of
several layers, or one to click, is in lisp_map_layers.py.

The boundaries are the Census's cartographic boundary files
(https://www.census.gov/geographies/mapping-files.html): its boundaries
simplified for maps and clipped to the shoreline. A file is downloaded
once and kept for good, since a year's boundaries never change (see
maps_directory). No key is needed.

A map is drawn with the Albers equal-area projection, so places' sizes on
the map are in proportion to their sizes on the ground. A map of the whole
country has the contiguous states in the projection usually used for them
(standard parallels 29.5 and 45.5 degrees north, centered on 96 degrees
west), and Alaska, Hawaii, and Puerto Rico each in its own, moved into the
empty corners below; Alaska is drawn at 35% of the scale, as on most maps
of the country. With :insets #f, one projection has all of it, at one scale
and where it is on the earth. A map of anything smaller has one projection
fitted to it.

Places elsewhere in the world come from lisp_world_maps (world-shapes), and
so do roads, railroads, and rivers (world-lines), which any map can show
(:lines). A map of them is drawn with the Lambert azimuthal equal-area
projection, or, for most of the world, the Equal Earth projection.

Either map can name the major cities on it (:cities). They come from Natural
Earth's "populated places" file (https://www.naturalearthdata.com, in the
public domain), which is downloaded once and kept with the boundary files.
"""

import datetime
import io
import math
import os
import zipfile

import numpy as np

from lisp_core import Keyword, LispError, LispVector, NIL, Pair, keyword_options, pairs_to_list
from lisp_tables import (column_values, column_vector, find_column, is_table, make_table_value, table_columns,
                         whole_column_values)
from lisp_plot_chart import SYMBOLS, formatted_number, is_number, is_off, log_ticks, number_format, tick_text
import lisp_http
from lisp_shapefiles import LineShape, PointShape, Shape, WorldShape, read_dbf, read_shapefile

try:
    import matplotlib
    import matplotlib.path
    import matplotlib.patches
    import matplotlib.collections
    import matplotlib.colors
    import matplotlib.markers
    import matplotlib.ticker
    import matplotlib.patheffects
    import matplotlib.transforms
    from matplotlib import rcParams
except ImportError:
    matplotlib = None           # (lisp_charts checks for matplotlib before anything is drawn)

# What a map of places outside the Census's shows
MAIN_BODY_GAP = 8               # degrees: a country's pieces farther than this from its main body are off its map
VIEW_EDGE_POINTS = 50           # how many points mark each edge of a view, to find how much room it takes
AZIMUTHAL_WIDTH = 180           # degrees of longitude, and of latitude below: views wider or taller than these are
AZIMUTHAL_HEIGHT = 90           # drawn with the Equal Earth projection instead
# The part of the world a map of a continent shows, (west, south, east, north), since some countries reach far
# beyond their continent (Russia is in "Europe"). A west-to-east span past 180 is written past 180.
CONTINENT_VIEWS = {"Africa": (-19, -36, 52, 38), "Asia": (25, -12, 148, 56), "Europe": (-25, 34, 45, 72),
                   "North America": (-170, 7, -50, 84), "South America": (-82, -56, -34, 13),
                   "Oceania": (110, -48, 190, 2)}
# Each kind of line: color and width (points)
OTHER_LINE_STYLE = ("#b5651d", 0.6)             # a line that isn't from world-lines
LINE_STYLES = {"roads": ("#b5651d", 0.6), "railroads": ("#444444", 0.5), "rivers": ("#4a90d9", 0.7)}

BOUNDARIES_URL = "https://www2.census.gov/geo/tiger/GENZ{year}/shp/{name}.zip"
EARTH_RADIUS_KM = 6371.0

# The cities that :cities names
CITIES_NAME = "ne_10m_populated_places_simple"
CITIES_URL = "https://naciscdn.org/naturalearth/10m/cultural/%s.zip" % CITIES_NAME
US_CODES = {"USA", "PRI", "VIR", "GUM", "ASM", "MNP"}       # the countries whose places the Census maps
CITY_COUNT = 25                 # how many :cities #t names
CITY_COAST_KM = 15              # a city this near a place on the map is on it: simplified shorelines miss some ports
CITY_DOT_SIZE = 3               # points
CITY_FONT_SIZE = 8              # points
CITY_LABEL_GAP = 3              # points from the dot to the name
NAME_FONT_SIZE = 7              # points: a place's name (:names)
PARENT_NAME_FONT_SIZE = 11      # points: a country's or province's name (:parent-names)
BORDER_WIDTH = 0.8              # points: the darker outlines of :borders, and of a county map's states
PARENT_BORDER_WIDTH = 1.6       # points: the darker outlines of world-shapes' countries and provinces

# The kinds of place, with the names they can be asked for by.
LEVEL_NAMES = {"nation": "nation", "state": "state", "county": "county", "tract": "tract",
               "place": "place", "zcta": "zcta", "zip": "zcta",
               "congressional-district": "congressional-district", "cd": "congressional-district",
               "metro-area": "metro-area", "cbsa": "metro-area"}
# Each kind's file name: {year}, {state}, {resolution}, and {congress} (a
# congressional district file is named for its Congress) are filled in.
FILE_NAMES = {"nation": "cb_{year}_us_nation_{resolution}",
              "state": "cb_{year}_us_state_{resolution}",
              "county": "cb_{year}_us_county_{resolution}",
              "congressional-district": "cb_{year}_us_cd{congress}_{resolution}",
              "metro-area": "cb_{year}_us_cbsa_{resolution}",
              "tract": "cb_{year}_{state}_tract_500k",       # a file for each state
              "place": "cb_{year}_{state}_place_500k",
              "zcta": "cb_2020_us_zcta520_500k"}            # drawn for each census: 2020's
PER_STATE = {"tract", "place"}
RESOLUTIONS = ["500k", "5m", "20m"]         # 1:500,000 (the most detail) to 1:20,000,000
CONGRESSES = [119, 118, 117, 116]           # the newest first

STATE_CODES = {   # postal abbreviation -> FIPS code
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09", "DE": "10",
    "DC": "11", "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17", "IN": "18", "IA": "19",
    "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27",
    "MS": "28", "MO": "29", "MT": "30", "NE": "31", "NV": "32", "NH": "33", "NJ": "34", "NM": "35",
    "NY": "36", "NC": "37", "ND": "38", "OH": "39", "OK": "40", "OR": "41", "PA": "42", "RI": "44",
    "SC": "45", "SD": "46", "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53",
    "WV": "54", "WI": "55", "WY": "56", "AS": "60", "GU": "66", "MP": "69", "PR": "72", "VI": "78",
}


# ---------------------------------------------------------------------------
# Downloading the Census's boundary files
# ---------------------------------------------------------------------------

def state_code(state, who):
    """A state's FIPS code, from its postal abbreviation ("NY") or its code
    (36, or "36")."""
    if is_number(state):
        return "%02d" % int(state)
    text = str(state).strip()
    if text.upper() in STATE_CODES:
        return STATE_CODES[text.upper()]
    if text.isdigit() and len(text) <= 2:
        return text.zfill(2)
    raise LispError("%s: %r isn't a state's postal abbreviation (\"NY\") or FIPS code (36)" % (who, text))


def maps_directory():
    """Where the boundary files are kept once they're downloaded -- for
    good, since a year's boundaries never change: ~/.cache/morris_lisp/maps,
    or the directory the LISP_MAPS_DIRECTORY environment variable names.
    Each file has the Census's own name, such as cb_2025_us_county_20m.zip.
    Delete one to free its space, or to have it downloaded again;
    http-clear-cache leaves them alone."""
    return (os.environ.get("LISP_MAPS_DIRECTORY")
            or os.path.join(os.path.expanduser("~"), ".cache", "morris_lisp", "maps"))


def keep_file(path, data):
    """Write a downloaded file, under another name first and then renamed, so a download cut short isn't kept."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)


def boundary_file(level, state, year, resolution, who):
    """The bytes of the zipped boundary file for the level (and the state,
    for a level with a file for each state), and where it's kept. Without
    a year: the newest one already kept, or else the newest the Census
    has, which is then kept."""
    if level == "zcta":
        years = [2020]
    elif year is not None:
        years = [int(year)]
    else:
        this_year = datetime.date.today().year
        years = list(range(this_year, this_year - 6, -1))
    congresses = CONGRESSES if level == "congressional-district" else [None]
    candidates = [(candidate, FILE_NAMES[level].format(year=candidate, state=state, resolution=resolution,
                                                       congress=congress))
                  for candidate in years for congress in congresses]          # the newest first
    directory = maps_directory()
    for _, name in candidates:                  # one that's already kept: no need to ask the Census
        path = os.path.join(directory, name + ".zip")
        if os.path.exists(path):
            with open(path, "rb") as f:
                return f.read(), path
    for candidate, name in candidates:
        try:
            data = lisp_http.download(BOUNDARIES_URL.format(year=candidate, name=name), 0, None, who)
        except LispError as e:
            if "HTTP 404" in str(e):              # no such file: try the next
                continue
            raise
        path = os.path.join(directory, name + ".zip")
        keep_file(path, data)
        return data, path
    raise LispError("%s: the Census has no %s boundary file%s at resolution %s%s" % (
        who, level, " for state %s" % state if state else "", resolution,
        " for %s" % years[0] if len(years) == 1 else " in the last few years"))


def census_shapes(level, *options):
    """(census-shapes level [:state s :year y :resolution r]) -- the places
    of one kind, from the Census Bureau's boundary files, as a table: a
    row for each, with its codes and names as the Census gives them
    (GEOID is its code; NAME its name; ALAND and AWATER its land and water
    areas, in square meters) and its outline (the shape column). The
    level is "state", "county", "tract" (census tracts), "place" (cities
    and towns), "zcta" (ZIP code areas), "congressional-district",
    "metro-area" (metropolitan and micropolitan areas), or "nation".
    :state picks one state's places, by postal abbreviation or code (a
    tract's or a place's level needs one). :resolution is "20m" (the
    simplest outlines), "5m", or "500k" (the most detailed); the default
    is 20m for the whole country, 500k for one state. :year picks the year
    (if not given, the newest already downloaded, or else the newest the
    Census has). A file is downloaded once, and kept for good (see
    maps_directory)."""
    who = "census-shapes"
    options = keyword_options(options, ["state", "year", "resolution"], who)
    level_name = str(level).lower()
    if level_name not in LEVEL_NAMES:
        raise LispError("%s: the levels are %s" % (who, ", ".join(sorted(set(LEVEL_NAMES.values())))))
    level = LEVEL_NAMES[level_name]
    state = state_code(options["state"], who) if options.get("state", NIL) is not NIL else None
    if level in PER_STATE and state is None:
        raise LispError("%s: the Census has a %s file for each state: give :state" % (who, level))
    if level in PER_STATE or level == "zcta":
        resolution = "500k"                       # the only one there is
    else:
        resolution = str(options.get("resolution") or ("500k" if state else "20m")).lower()
        if resolution not in RESOLUTIONS:
            raise LispError("%s: :resolution is one of %s" % (who, ", ".join(RESOLUTIONS)))
    data, path = boundary_file(level, state if level in PER_STATE else None, options.get("year"), resolution, who)
    names, rows, shapes = read_shapefile(data, who, path)
    names = [name[:-2] if name.endswith("20") else name for name in names]      # (2020's ZIP code areas: GEOID20 is GEOID)

    if state and level not in PER_STATE:          # one state's places, from the file for the country
        if "STATEFP" not in names:
            raise LispError("%s: %s areas aren't divided by state, so :state can't pick them (use "
                            "table-filter on the table)" % (who, level))
        column = names.index("STATEFP")
        kept = [j for j, row in enumerate(rows) if row[column] == state]
        rows, shapes = [rows[j] for j in kept], [shapes[j] for j in kept]
    columns = [(name, column_vector([row[j] for row in rows])) for j, name in enumerate(names)]
    columns.append(("shape", LispVector(shapes)))
    return make_table_value(columns)


# ---------------------------------------------------------------------------
# The equal-area projection
# ---------------------------------------------------------------------------

def longitude_difference(lon, center_lon):
    """lon - center_lon, in degrees, the short way around the earth: from
    -180 to 180. (Alaska's Aleutian Islands cross the 180th meridian.)"""
    return (np.asarray(lon) - center_lon + 180) % 360 - 180


def albers(lon, lat, center_lon, origin_lat, parallel_1, parallel_2):
    """The Albers equal-area conic projection, on a sphere the size of the
    earth: longitudes and latitudes in degrees (numpy arrays) -> x and y in
    kilometers, east and north of (center_lon, origin_lat). Areas on the
    map are in proportion to areas on the ground; shapes are truest near
    the two standard parallels. (Snyder, Map Projections: A Working Manual,
    equations 14-1 to 14-4, for the sphere.)"""
    phi = np.radians(np.asarray(lat))
    phi0, phi1, phi2 = np.radians(origin_lat), np.radians(parallel_1), np.radians(parallel_2)
    n = (np.sin(phi1) + np.sin(phi2)) / 2
    c = np.cos(phi1) ** 2 + 2 * n * np.sin(phi1)
    rho0 = EARTH_RADIUS_KM * np.sqrt(c - 2 * n * np.sin(phi0)) / n
    rho = EARTH_RADIUS_KM * np.sqrt(c - 2 * n * np.sin(phi)) / n
    theta = n * np.radians(longitude_difference(lon, center_lon))
    return rho * np.sin(theta), rho0 - rho * np.cos(theta)


def west_longitudes(lon):
    """Longitudes as degrees west of Greenwich, all negative: the few places
    past the 180th meridian (Alaska's far Aleutians, Guam) as less than
    -180, so a place's longitudes don't jump from -179 to 179."""
    lon = np.asarray(lon)
    return np.where(lon > 0, lon - 360, lon)


def place_region(shape):
    """Where a place is, for a map of the whole country: "alaska", "hawaii",
    "puerto rico" (with the Virgin Islands), "pacific" (Guam, American
    Samoa, the Northern Mariana Islands), or "contiguous" -- by the middle
    of its points. None for a place without an outline."""
    if not shape.rings:
        return None
    points = np.vstack(shape.rings)
    lon, lat = west_longitudes(points[:, 0]).mean(), points[:, 1].mean()
    if lat > 50 and lon < -129:
        return "alaska"
    if 15 < lat < 30 and -180 < lon < -150:
        return "hawaii"
    if 17 < lat < 19 and -68 < lon < -64:
        return "puerto rico"
    if lon < -130 or lat < 15:
        return "pacific"
    return "contiguous"


# The projections for a map of the whole country: region -> (center
# longitude, origin latitude, standard parallels, scale), and where each
# inset goes: the middle of a point in it, as fractions of the contiguous
# states' width and height from their lower-left corner.
NATIONAL_PROJECTIONS = {"contiguous": (-96.0, 37.5, 29.5, 45.5, 1.0),
                        "alaska": (-154.0, 50.0, 55.0, 65.0, 0.35),
                        "hawaii": (-157.0, 13.0, 8.0, 18.0, 1.0),
                        "puerto rico": (-66.5, 18.0, 17.0, 19.0, 1.0)}
INSETS = {"alaska": ((-152.0, 63.5), (0.12, 0.10)),      # (a point in it, where that point goes)
          "hawaii": ((-157.5, 20.5), (0.30, 0.05)),
          "puerto rico": ((-66.4, 18.2), (0.95, 0.02))}           # (east of Florida's tip, clear of it)


# Without insets, one projection for all of it: the usual one for North America (center longitude, the contiguous states' own
# middle, so that they are upright), in which equal areas are equal, and shapes are good from Hawaii to Alaska.
NORTH_AMERICA_ORIGIN_LAT = 40.0
NORTH_AMERICA_PARALLELS = (20.0, 60.0)


def ring_area(ring):
    """A ring's area (by the shoelace formula), in the units of its points
    squared; positive or negative, by the way it goes around."""
    x, y = ring[:, 0], ring[:, 1]
    return (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def lambert_azimuthal(lon, lat, center_lon, center_lat):
    """The Lambert azimuthal equal-area projection, for a continent or a country: longitudes and latitudes in
    degrees -> x and y in kilometers from the center. (Snyder, equations 24-2 to 24-4.)"""
    phi, phi0 = np.radians(np.asarray(lat)), np.radians(center_lat)
    lam = np.radians(longitude_difference(lon, center_lon))
    cos_c = np.sin(phi0) * np.sin(phi) + np.cos(phi0) * np.cos(phi) * np.cos(lam)
    k = np.sqrt(2 / np.maximum(1 + cos_c, 1e-6))                # (the other side of the earth: very far)
    return (EARTH_RADIUS_KM * k * np.cos(phi) * np.sin(lam),
            EARTH_RADIUS_KM * k * (np.cos(phi0) * np.sin(phi) - np.sin(phi0) * np.cos(phi) * np.cos(lam)))


def equal_earth(lon, lat):
    """The Equal Earth projection (Savric, Patterson, and Jenny, 2018), for the whole world, centered on
    longitude 0: longitudes and latitudes in degrees -> x and y in kilometers."""
    a1, a2, a3, a4 = 1.340264, -0.081106, 0.000893, 0.003796       # the projection's published coefficients
    half_root_3 = math.sqrt(3) / 2
    theta = np.arcsin(half_root_3 * np.sin(np.radians(np.asarray(lat))))
    x = np.radians(np.asarray(lon)) * np.cos(theta) / (half_root_3 * (a1 + 3 * a2 * theta ** 2
                                                                      + theta ** 6 * (7 * a3 + 9 * a4 * theta ** 2)))
    y = theta * (a1 + a2 * theta ** 2 + theta ** 6 * (a3 + a4 * theta ** 2))
    return EARTH_RADIUS_KM * x, EARTH_RADIUS_KM * y


def ring_box(ring):
    """(west, south, east, north) of a ring."""
    (west, south), (east, north) = ring.min(axis=0), ring.max(axis=0)
    return west, south, east, north


def main_body(rings):
    """The boxes of a country's main body. Its pieces fall into groups, each piece within MAIN_BODY_GAP degrees of
    another of its group; the main body is the group of the greatest area -- so France's map is of Europe, not
    reaching to French Guiana (though that is bigger than any one of France's departments)."""
    boxes = np.array([ring_box(ring) for ring in rings])
    # (a degree of longitude is narrower toward the poles)
    sizes = np.array([abs(ring_area(ring)) * math.cos(math.radians(ring[:, 1].mean())) for ring in rings])
    grouped = np.zeros(len(rings), dtype=bool)
    groups = []
    for first in range(len(rings)):
        if grouped[first]:
            continue
        group, new = [first], [first]
        grouped[first] = True
        while new:
            west, south, east, north = boxes[new.pop()]
            # the gaps to every box, the short way around the earth
            across = np.min([np.maximum(0, np.maximum(boxes[:, 0] + turn - east, west - boxes[:, 2] - turn))
                             for turn in (-360, 0, 360)], axis=0)
            up = np.maximum(0, np.maximum(boxes[:, 1] - north, south - boxes[:, 3]))
            near = np.nonzero((across <= MAIN_BODY_GAP) & (up <= MAIN_BODY_GAP) & ~grouped)[0]
            grouped[near] = True
            group.extend(near)
            new.extend(near)
        groups.append(group)
    return boxes[max(groups, key=lambda group: sizes[group].sum())]


def longitude_span(boxes):
    """(west, width): the shortest stretch of longitude that holds all the boxes, which may pass 180."""
    covered = []                                      # the stretches covered, merged, from west to east
    for west, east in sorted((west, east) for west, _, east, _ in boxes):
        if covered and west <= covered[-1][1]:
            covered[-1][1] = max(covered[-1][1], east)
        else:
            covered.append([west, east])
    # leave out the widest gap between them
    gaps = [(covered[(i + 1) % len(covered)][0] - east) % 360 for i, (_, east) in enumerate(covered)]
    if len(covered) == 1:
        return covered[0][0], covered[0][1] - covered[0][0]
    widest = int(np.argmax(gaps))
    return covered[(widest + 1) % len(covered)][0], 360 - gaps[widest]


def world_view(shapes):
    """What a map of places from world-shapes shows: (west, width, south, north), in degrees. It holds each
    country's main body -- but a map of several countries of one continent stays within the continent."""
    countries = {}
    for shape in shapes:
        countries.setdefault(shape.country, []).extend(shape.rings)
    boxes = np.vstack([main_body(rings) for rings in countries.values()])
    south, north = boxes[:, 1].min(), boxes[:, 3].max()
    continents = {shape.continent for shape in shapes}
    limit = CONTINENT_VIEWS.get(next(iter(continents))) if len(continents) == 1 and len(countries) > 1 else None
    if limit is None:
        west, width = longitude_span(boxes)
        return west, width, south, north
    # within the continent's view: longitudes measured from its middle
    limit_west, limit_south, limit_east, limit_north = limit
    middle, half = (limit_west + limit_east) / 2, (limit_east - limit_west) / 2
    from_middle = longitude_difference(boxes[:, 0], middle)
    left = max(-half, from_middle.min())
    right = min(half, (from_middle + boxes[:, 2] - boxes[:, 0]).max())
    return middle + left, right - left, max(south, limit_south), min(north, limit_north)


def world_projection(shapes):
    """For a map of places from world-shapes: (project, extent), as view_projection gives them."""
    return view_projection(*world_view(shapes))


def view_projection(west, width, south, north):
    """For a map of a view of the earth, in degrees: (project, extent) -- the function that puts an outline on the map,
    and the (left, right, bottom, top) of the map."""
    whole_earth = width > AZIMUTHAL_WIDTH or north - south > AZIMUTHAL_HEIGHT
    if whole_earth:
        if (west + 180) % 360 + width > 360:          # (the view passes 180, where this map is cut: show it all)
            west, width = -180, 360

        def onto_map(lon, lat):
            return equal_earth(lon, lat)
    else:
        def onto_map(lon, lat):
            return lambert_azimuthal(lon, lat, west + width / 2, (south + north) / 2)

    def project(shape):
        return [np.column_stack(onto_map(ring[:, 0], ring[:, 1])) for ring in shape.rings] or None

    # the view's edges, on the map
    if whole_earth and width < 360:
        west = longitude_difference(west, 0)
    across = west + width * np.linspace(0, 1, VIEW_EDGE_POINTS)
    up = np.linspace(south, north, VIEW_EDGE_POINTS)
    lon = np.concatenate([across, across, np.full_like(up, across[0]), np.full_like(up, across[-1])])
    lat = np.concatenate([np.full_like(across, south), np.full_like(across, north), up, up])
    x, y = onto_map(lon, lat)
    return project, (x.min(), x.max(), y.min(), y.max())


# The parts of the earth that the United States is in, (west, south, east, north), with a little room around each.
# (Longitudes past the 180th meridian are as the Census writes them.)
UNITED_STATES_BOXES = np.array([(-126, 24, -65.5, 50), (-180, 51, -129, 74), (172, 51, 180, 54),        # Alaska's far Aleutians
                                (-180, 18, -154, 29), (-68.5, 17, -64, 19),             # Hawaii, Puerto Rico
                                (144, 13, 147, 21), (-172, -15, -168, -11)])            # Guam and the Marianas, American Samoa


def in_united_states(shapes):
    """Whether all of the shapes are in the United States, or as good as: then a map of them is laid out as the Census's are."""
    boxes = np.array([ring_box(ring) for shape in shapes for ring in shape.rings])
    west, south, east, north = boxes.T
    inside = np.zeros(len(boxes), dtype=bool)
    for box_west, box_south, box_east, box_north in UNITED_STATES_BOXES:
        inside |= (west >= box_west) & (south >= box_south) & (east <= box_east) & (north <= box_north)
    return bool(inside.all())


def fitted_projection(shapes, insets=True):
    """(project, extent) for a map of any shapes that have points: the national layout or one fitted to them for places in the
    United States, and the view of the earth that holds them all for places elsewhere. An extent of None is that of the places
    once they are on the map. insets: see map_projection."""
    if is_world(shapes):
        return world_projection(shapes)
    if in_united_states(shapes):
        return map_projection(shapes, insets), None
    boxes = np.array([ring_box(ring) for shape in shapes for ring in shape.rings])
    west, width = longitude_span(boxes)
    return view_projection(west, width, boxes[:, 1].min(), boxes[:, 3].max())


INSET_ROOM = 0.05               # the room around an inset's places, as a share of their width or height


def overlay_projection(shapes, project, insets=True):
    """The function that puts the shapes of other layers on a map of these shapes, whose own is project. What is nowhere near the
    map is left out (the other side of the earth would be stretched across it); and on a map with insets, what belongs in an
    inset is drawn in it, and what doesn't is kept out: Mexico is where Hawaii is drawn, and Russia would pass for Alaska."""
    parts = parts_of_the_map(shapes, insets)
    if any(parts):
        return inset_overlay(shapes, parts, project)
    boxes = np.array([ring_box(ring) for shape in shapes for ring in shape.rings])
    west, width = longitude_span(boxes)
    south, north = boxes[:, 1].min(), boxes[:, 3].max()
    room = max(width, north - south, 1.0)                   # (degrees; at least 1, for a map of a single point)

    def is_near(ring):
        ring_west, ring_south, ring_east, ring_north = ring_box(ring)
        across = any(ring_west + turn <= west + width + room and ring_east + turn >= west - room for turn in (-360, 0, 360))
        return across and ring_south <= north + room and ring_north >= south - room
    return lambda shape: project(Shape([ring for ring in shape.rings if is_near(ring)]))


def inset_overlay(shapes, parts, project):
    """overlay_projection for a map with insets. parts: which part of the map each of its shapes is in."""
    inset_boxes = {}                                        # where each inset's places are on the map, with a little room
    for inset in set(parts) & set(INSETS):
        points = np.vstack([ring for shape, part in zip(shapes, parts) if part == inset for ring in project(shape)])
        low, high = points.min(axis=0), points.max(axis=0)
        inset_boxes[inset] = (low - INSET_ROOM * (high - low), high + INSET_ROOM * (high - low))

    def in_box(points, box):
        return np.all((points >= box[0]) & (points <= box[1]), axis=1)

    def in_its_part(points, part):
        """Which of the points, on the map, are where this part of the map is drawn."""
        if part in inset_boxes:
            return in_box(points, inset_boxes[part])
        return ~np.any([in_box(points, box) for box in inset_boxes.values()], axis=0)

    def project_overlay(shape):
        if isinstance(shape, (LineShape, PointShape)):
            pieces = []                                     # the stretches in each part of the country, and then on the map
            for west, south, east, north in UNITED_STATES_BOXES:
                for ring in shape.rings:
                    inside = np.all((ring >= (west, south)) & (ring <= (east, north)), axis=1)
                    for piece in kept_pieces(shape, ring, inside):
                        part = place_region(Shape([piece]))
                        for on_map in project(Shape([piece])) or []:
                            pieces += kept_pieces(shape, on_map, in_its_part(on_map, part))
            return pieces or None
        if not shape.rings or not in_united_states([shape]):
            return None
        rings = project(shape)
        return rings if rings and in_its_part(np.vstack(rings), place_region(shape)).all() else None
    return project_overlay


def kept_pieces(shape, points, kept):
    """What is left of some of a shape's points when only those that kept is true for stay: the points together, or, for a line,
    each stretch of them that has no gap."""
    if not kept.any():
        return []
    if isinstance(shape, PointShape):
        return [points[kept]]
    changes = np.nonzero(np.diff(kept.astype(int)))[0] + 1
    stretches = zip(np.split(points, changes), np.split(kept, changes))
    return [stretch for stretch, stays in stretches if stays[0] and len(stretch) > 1]


def is_world(shapes):
    """Whether places are all from world-shapes. (Some of them can be, beside places from the Census or from another shapefile:
    those don't know what country they are in.)"""
    return bool(shapes) and all(isinstance(shape, WorldShape) for shape in shapes)


def map_projection(shapes, insets=True):
    """A function that puts a place's outline on the map -- its rings,
    projected, or None for a place that isn't drawn -- for a map of these
    shapes: the national layout, if they're the contiguous states and
    Alaska, Hawaii, or Puerto Rico, or, without insets, one projection
    that has all of those where they are on the earth; otherwise one
    projection fitted to them."""
    regions = {place_region(shape) for shape in shapes} - {None}
    if "contiguous" in regions and regions & set(INSETS):
        return national_projection(shapes) if insets else north_america_projection(shapes)
    every_point = np.vstack([ring for shape in shapes for ring in shape.rings])
    lon, lat = west_longitudes(every_point[:, 0]), every_point[:, 1]
    south, north = lat.min(), lat.max()
    center_lon, origin_lat = (lon.min() + lon.max()) / 2, (south + north) / 2
    parallel_1, parallel_2 = south + (north - south) / 6, north - (north - south) / 6
    if abs(parallel_1 + parallel_2) < 1e-6:     # (parallels either side of the equator: none)
        parallel_2 += 1

    def project(shape):
        return [np.column_stack(albers(ring[:, 0], ring[:, 1], center_lon, origin_lat, parallel_1, parallel_2))
                for ring in shape.rings] or None
    return project


def national_projection(shapes):
    """The national layout: the contiguous states in their usual Albers
    projection, and Alaska, Hawaii, and Puerto Rico each in its own, scaled
    and moved to its place below them. The island areas in the Pacific
    aren't drawn."""
    def projected(shape, region):
        center_lon, origin_lat, parallel_1, parallel_2, scale = NATIONAL_PROJECTIONS[region]
        return [scale * np.column_stack(albers(ring[:, 0], ring[:, 1], center_lon, origin_lat, parallel_1, parallel_2))
                for ring in shape.rings]

    contiguous = np.vstack([ring for shape in shapes if place_region(shape) == "contiguous"
                            for ring in projected(shape, "contiguous")])
    left, bottom = contiguous.min(axis=0)
    width, height = contiguous.max(axis=0) - (left, bottom)
    offsets = {"contiguous": np.zeros(2)}
    for region, ((lon, lat), (across, up)) in INSETS.items():
        center_lon, origin_lat, parallel_1, parallel_2, scale = NATIONAL_PROJECTIONS[region]
        x, y = albers(lon, lat, center_lon, origin_lat, parallel_1, parallel_2)
        offsets[region] = np.array([left + across * width, bottom + up * height]) - scale * np.array([x, y])

    def project(shape):
        region = place_region(shape)
        if region not in offsets:
            return None
        return [ring + offsets[region] for ring in projected(shape, region)]
    return project


def north_america_projection(shapes):
    """The whole country without insets: Alaska, Hawaii, and Puerto Rico at the scale of the contiguous states, and where they
    are on the earth. The country's island areas in the far Pacific aren't drawn, as in the national layout: the map would have
    to reach to Guam."""
    contiguous = np.vstack([ring for shape in shapes if place_region(shape) == "contiguous" for ring in shape.rings])
    center_lon = (contiguous[:, 0].min() + contiguous[:, 0].max()) / 2

    def project(shape):
        if place_region(shape) == "pacific" and in_united_states([shape]):
            return None
        return [np.column_stack(albers(ring[:, 0], ring[:, 1], center_lon, NORTH_AMERICA_ORIGIN_LAT, *NORTH_AMERICA_PARALLELS))
                for ring in shape.rings] or None
    return project


def center_of(rings):
    """Where a place's symbol goes: the center (centroid) of its largest
    piece, so an island doesn't pull it out to sea."""
    largest = max(rings, key=lambda ring: abs(ring_area(ring)))
    area = ring_area(largest)
    if abs(area) < 1e-12:
        return largest.mean(axis=0)
    x, y = largest[:, 0], largest[:, 1]
    cross = x * np.roll(y, -1) - np.roll(x, -1) * y
    return np.array([np.sum((x + np.roll(x, -1)) * cross), np.sum((y + np.roll(y, -1)) * cross)]) / (6 * area)


# ---------------------------------------------------------------------------
# Major cities
# ---------------------------------------------------------------------------

def major_cities(countries, who):
    """Natural Earth's populated places in the countries (their codes, or None for all): (name, longitude, latitude),
    the biggest first. (Their "pop_max" is mostly a metropolitan area's population, so a big city's suburbs can rank
    high too, but their names seldom fit next to the city's.)"""
    path = os.path.join(maps_directory(), CITIES_NAME + ".zip")
    if os.path.exists(path):
        with open(path, "rb") as f:
            data = f.read()
    else:
        data = lisp_http.download(CITIES_URL, 0, None, who)
        keep_file(path, data)
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise LispError("%s: %s isn't a zip file -- delete it, and it will be downloaded again" % (who, path))
    names, rows = read_dbf(archive.read(CITIES_NAME + ".dbf"), "utf-8")
    places = [dict(zip(names, row)) for row in rows]
    places = [place for place in places if countries is None or str(place["adm0_a3"]) in countries]
    places.sort(key=lambda place: -(place["pop_max"] or 0))
    return [(" ".join(str(place["name"]).split()), place["longitude"], place["latitude"]) for place in places]


def distance_to_outline(point, rings):
    """How far a point is from the nearest edge of the rings, in the units of their points."""
    nearest = math.inf
    for ring in rings:
        starts, edges = ring, np.roll(ring, -1, axis=0) - ring
        lengths = np.sum(edges ** 2, axis=1)
        along = np.clip(np.sum((point - starts) * edges, axis=1) / np.where(lengths > 0, lengths, 1), 0, 1)
        nearest = min(nearest, np.sqrt(np.sum((starts + along[:, None] * edges - point) ** 2, axis=1)).min())
    return nearest


def is_on_map(point, outlines):
    """Whether a point is inside one of the outlines (each a place's rings and the box around them), or nearly."""
    near = [rings for rings, (low, high) in outlines
            if np.all(point >= low - CITY_COAST_KM) and np.all(point <= high + CITY_COAST_KM)]
    # inside one: an odd number of its rings are around the point, so a hole is outside. (All are asked this first, since
    # measuring the distance to an outline takes much longer.)
    if any(sum(matplotlib.path.Path(ring).contains_point(point) for ring in rings) % 2 == 1 for rings in near):
        return True
    return any(distance_to_outline(point, rings) <= CITY_COAST_KM for rings in near)


def parts_of_the_map(shapes, insets=True):
    """Which part of the map each place is in: None, unless the map has insets (a map of the United States with
    Alaska, say, that wasn't asked to do without them), and then "contiguous" or the inset. Cities and roads are looked for only in their own part: a
    Mexican city could otherwise land in the Hawaii inset, which is drawn where Mexico would be."""
    regions = [place_region(shape) for shape in shapes] if insets else []
    if "contiguous" in regions and set(regions) & set(INSETS) and not is_world(shapes) and in_united_states(shapes):
        return regions
    return [None] * len(shapes)


def map_cities(option, shapes, on_map, project, who, insets=True):
    """The cities for a map's spec, or None without :cities: how many to name, and every city that is on one of
    the drawn places, as (x, y, name), the biggest first. shapes are the drawn places' outlines, and
    on_map the same outlines on the map."""
    if option is None or is_off(option):
        return None
    if option is True:
        count = CITY_COUNT
    elif is_number(option) and option >= 1:
        count = int(option)
    else:
        raise LispError("%s: :cities is #t, or how many to name: 1 or more" % who)

    def outline(rings):
        points = np.vstack(rings)
        return rings, (points.min(axis=0), points.max(axis=0))
    parts = parts_of_the_map(shapes, insets)
    inset = any(parts)
    outlines = {}
    for part, rings in zip(parts, on_map):
        outlines.setdefault(part, []).append(outline(rings))
    countries = {shape.country for shape in shapes if isinstance(shape, WorldShape)}
    others = [shape for shape in shapes if not isinstance(shape, WorldShape)]
    if others:                          # (None: a city of any country, if it is in one of the places)
        countries = countries | US_CODES if in_united_states(others) else None

    cities = []
    leaders = {}                        # on a map with insets, the biggest city of each inset
    for name, lon, lat in major_cities(countries, who):
        shape = Shape([np.array([[lon, lat]])])
        rings = project(shape)
        region = place_region(shape) if inset else None
        if rings and is_on_map(rings[0][0], outlines.get(region, [])):
            cities.append((float(rings[0][0][0]), float(rings[0][0][1]), name))
            if region in INSETS:
                leaders.setdefault(region, cities[-1])
    # (those are named first: otherwise Alaska's and Hawaii's cities would be too small to be among the first)
    first = list(leaders.values())
    return {"count": count, "places": first + [city for city in cities if city not in first]}


def has_insets(options):
    """Whether a map's options allow insets: they do unless :insets is #f."""
    return not is_off(options.get("insets", True))


def line_tables(option, who):
    """:lines as a list of tables from world-lines: given as a table, a kind ("roads"), or a list of those."""
    import lisp_world_maps                          # (imported here, since it imports this module)
    entries = pairs_to_list(option) if isinstance(option, Pair) and not is_table(option) else [option]
    return [entry if is_table(entry) else lisp_world_maps.world_lines(entry) for entry in entries]


def map_lines(options, shapes, on_map, project, who):
    """The lines for a map's spec: for each kind of line and part of the map, the stretches near the places
    drawn, on the map, and the outlines of those places, which the lines are kept within."""
    option = options.get("lines")
    if option is None or is_off(option):
        return []
    width = options.get("line-width")
    if width is not None and not (is_number(width) and width > 0):
        raise LispError("%s: :line-width is a number above 0" % who)
    parts = parts_of_the_map(shapes, has_insets(options))
    areas, boxes = {}, {}                           # by part: the places' outlines, and a box around them
    for part, shape, rings in zip(parts, shapes, on_map):
        areas.setdefault(part, []).extend(rings)
        boxes.setdefault(part, []).extend(ring_box(ring) for ring in shape.rings)
    for part, found in boxes.items():
        found = np.array(found)
        boxes[part] = (found[:, 0].min(), found[:, 1].min(), found[:, 2].max(), found[:, 3].max())

    groups = {}                                     # (kind, part) -> segments
    for table in line_tables(option, who):
        columns = table_columns(table, who)
        for line in column_values(find_column(columns, "shape", who)):
            if not isinstance(line, LineShape):
                raise LispError("%s: :lines takes tables of lines, from world-lines or read-shapefile, or \"roads\", "
                                "\"railroads\", or \"rivers\"" % who)
            part = place_region(line) if any(parts) else None
            if part not in boxes:
                continue
            west, south, east, north = boxes[part]
            near = [stretch for stretch in line.rings
                    if stretch[:, 0].max() >= west and stretch[:, 0].min() <= east
                    and stretch[:, 1].max() >= south and stretch[:, 1].min() <= north]
            if near:
                groups.setdefault((line.kind, part), []).extend(project(Shape(near)))
    return [{"segments": segments, "clip": areas[part],
             "color": str(options.get("line-color") or LINE_STYLES.get(kind, OTHER_LINE_STYLE)[0]),
             "width": float(width or LINE_STYLES.get(kind, OTHER_LINE_STYLE)[1])}
            for (kind, part), segments in groups.items()]


# ---------------------------------------------------------------------------
# Writing names on a map
# ---------------------------------------------------------------------------

def parent_places(shapes):
    """The places of the level above the drawn ones (world-shapes' countries or provinces), each once."""
    found = {}
    for shape in shapes:
        if isinstance(shape, WorldShape):
            for parent in shape.parents:
                found[id(parent)] = parent
    return list(found.values())


def names_by_area(named_rings):
    """(x, y, name) for each (name, rings on the map), at the middle of its largest piece, the biggest place first."""
    ordered = sorted(named_rings, key=lambda one: -max(abs(ring_area(ring)) for ring in one[1]))
    return [(float(x), float(y), name) for name, rings in ordered if name for x, y in [center_of(rings)]]


def map_names(option, table, drawn, on_map, who):
    """The places' names for a map's spec, or None without :names: how many to write (None: all that fit), and
    (x, y, name) for each drawn place, the biggest first. The names are the NAME column's, or the column's that
    :names gives."""
    if option is None or is_off(option):
        return None
    column, count = "NAME", None
    if is_number(option) and option is not True and option >= 1:
        count = int(option)
    elif isinstance(option, str):
        column = str(option)
    elif option is not True:
        raise LispError("%s: :names is #t, how many to write (1 or more), or the column of names to write" % who)
    names = column_values(find_column(table_columns(table, who), column, who))
    return {"count": count,
            "places": names_by_area([("" if names[j] is None else str(names[j]), on_map[j]) for j in drawn])}


def parent_name_places(option, shapes, project, who):
    """(x, y, name) for each country or province outlined, with :parent-names."""
    if option is None or is_off(option):
        return []
    parents = parent_places(shapes)
    if not parents:
        raise LispError("%s: :parent-names is for world-shapes' \"admin1\" and \"admin2\", which know the country "
                        "or province each place is in" % who)
    projected = [(parent.name, project(parent)) for parent in parents]
    return names_by_area([(name, rings) for name, rings in projected if rings])


class Labels:
    """Writes names on a drawn map, keeping each off the others and on the map. Make one once the map's size is
    settled."""

    def __init__(self, fig, ax):
        ax.apply_aspect()
        self.ax = ax
        self.renderer = fig.canvas.get_renderer()
        self.pixels = fig.dpi / 72                          # pixels in a point
        self.edge = ax.get_window_extent(self.renderer)
        self.taken = []                                     # the boxes of the dots and names drawn, in pixels

    def write(self, x, y, name, positions, size, dot=None):
        """Write name by (x, y) at the first of positions -- (dx, dy in points, horizontal and vertical alignment)
        -- where it covers nothing and stays on the map. dot: the box of a dot that goes with it. Returns whether
        it was written."""
        halo = [matplotlib.patheffects.withStroke(linewidth=2.5, foreground="white")]
        for dx, dy, horizontal, vertical in positions:
            label = self.ax.annotate(name, (x, y), xytext=(dx, dy), textcoords="offset points", ha=horizontal,
                                     va=vertical, fontsize=size, parse_math=False,
                                     path_effects=halo, zorder=5, annotation_clip=False)
            label.set_in_layout(False)
            box = label.get_window_extent(self.renderer)
            inside = (self.edge.x0 <= box.x0 and box.x1 <= self.edge.x1
                      and self.edge.y0 <= box.y0 and box.y1 <= self.edge.y1)
            if inside and not any(box.overlaps(other) for other in self.taken):
                self.taken.append(box)
                if dot is not None:
                    self.taken.append(dot)
                return True
            label.remove()
        return False


def centered_positions(size):
    """Where a place's name can go: on its middle, or else just above or below it."""
    return [(0, 0, "center", "center"), (0, size, "center", "center"), (0, -size, "center", "center")]


def write_names(labels, names, count, size):
    """Write places' names, (x, y, name) with the most important first, until count are written (None: all)."""
    written = 0
    for x, y, name in names:
        if written == count:
            break
        written += labels.write(x, y, name, centered_positions(size), size)


def draw_cities(labels, cities):
    """A dot and a name for each city, the biggest first, until there are as many as were asked for. A city
    whose name would cover another (or run off the map) is passed over."""
    # Where the name can go: right of the dot, left, above, below -- (dx, dy, horizontal and vertical alignment)
    places = [(1, 0, "left", "center"), (-1, 0, "right", "center"), (0, 1, "center", "bottom"), (0, -1, "center", "top")]
    positions = [(dx * CITY_LABEL_GAP, dy * CITY_LABEL_GAP, across, up) for dx, dy, across, up in places]
    drawn = 0
    for x, y, name in cities["places"]:
        if drawn == cities["count"]:
            break
        column, row = labels.ax.transData.transform((x, y))
        half = CITY_DOT_SIZE * labels.pixels / 2
        dot = matplotlib.transforms.Bbox([[column - half, row - half], [column + half, row + half]])
        if any(dot.overlaps(box) for box in labels.taken):
            continue
        if labels.write(x, y, name, positions, CITY_FONT_SIZE, dot=dot):
            labels.ax.plot(x, y, "o", color="black", markersize=CITY_DOT_SIZE, markeredgewidth=0, zorder=5)
            drawn += 1


# ---------------------------------------------------------------------------
# Building a map's spec
# ---------------------------------------------------------------------------

MAP_OPTIONS = ["title", "data", "key", "fill", "fill-label", "colors", "log", "fill-min", "fill-max", "format",
               "symbols", "symbol-label", "symbols-on", "symbol-data", "symbol-key", "symbol-size", "symbol-color",
               "symbol", "borders", "edge-color", "edge-width", "legend", "width", "height", "cities", "lines",
               "line-color", "line-width", "names", "parent-names", "color-by", "size-by", "creds", "year", "insets"]
DATA_KEYS = ["GEOID", "fips", "geoid", "zip", "zcta"]      # a data table's code column, if :key doesn't say
LEGEND_SHARE = [1, 1 / 4, 1 / 16]                           # the symbol legend's values, of the largest


def shapes_and_codes(table, who, what):
    """A table from census-shapes, world-shapes, or read-shapefile: its Shape for each row, and each row's code (GEOID), or None
    for the codes if it has no GEOID column, as another publisher's shapefile may not."""
    columns = table_columns(table, who)
    names = [name for name, _ in columns]
    if "shape" not in names:
        raise LispError("%s: %s must be a table from census-shapes, world-shapes, or read-shapefile (with a shape column)"
                        % (who, what))
    shapes = column_values(find_column(columns, "shape", who))
    if not all(isinstance(shape, Shape) for shape in shapes):
        raise LispError("%s: %s's shape column must hold outlines, such as census-shapes' or read-shapefile's" % (who, what))
    if any(isinstance(shape, (LineShape, PointShape)) for shape in shapes):
        raise LispError("%s: %s must be places with outlines, not lines or points: map-layer draws those" % (who, what))
    if "GEOID" not in names:
        return shapes, None
    return shapes, [str(code) for code in column_values(find_column(columns, "GEOID", who))]


def normalized_code(value, width):
    """A place's code from a table of data, written as the shapes' GEOIDs
    are: text, zero-padded to their width (a state's 6 is "06"), and a
    state's 5-character BEA code ("36000") as its 2 digits."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    if text.isdigit():
        if len(text) < width:
            text = text.zfill(width)
        elif width == 2 and len(text) == 5 and text.endswith("000"):
            text = text[:2]
    return text


def number_or_none(value):
    if is_number(value) and not (isinstance(value, float) and math.isnan(value)):
        return float(value)
    return None


def values_for_places(table, codes, data, key, column, who):
    """The values of a column for each place: the shapes table's own column,
    without data; or the column of the data table, matched to the places by
    the data's codes -- the key column, or the key columns' values joined
    ("36" and "061" are "36061") -- with None where the data has no value."""
    if data is None:
        values = column_values(find_column(table_columns(table, who), str(column), who))
        return [number_or_none(v) for v in values]
    if codes is None:
        raise LispError("%s: the places have no GEOID column for :data to match: put the data in the table of places, with "
                        "table-join, and leave :data out" % who)
    data_columns = table_columns(data, who)
    names = [name for name, _ in data_columns]
    if key is None:
        key = next((name for name in DATA_KEYS if name in names), None)
        if key is None:
            raise LispError("%s: give :key, the data's column of places' codes (it has no %s column)"
                            % (who, " or ".join(DATA_KEYS)))
    key_names = [str(k) for k in pairs_to_list(key)] if isinstance(key, Pair) else [str(key)]
    key_values = [column_values(find_column(data_columns, name, who)) for name in key_names]
    width = max(set(len(code) for code in codes), key=[len(code) for code in codes].count)   # the usual width
    values = column_values(find_column(data_columns, str(column), who))
    by_code = {}
    for row, value in enumerate(values):
        code = normalized_code("".join(str(normalized_code(k[row], 0)) for k in key_values), width)
        if code in by_code:
            raise LispError("%s: the data has more than one row for %s (add them up first, with table-group-by)"
                            % (who, code))
        by_code[code] = number_or_none(value)
    return [by_code.get(code) for code in codes]


def projected_shapes(shapes, project):
    """Each place's rings on the map (None for a place that isn't drawn)."""
    return [project(shape) if shape.rings else None for shape in shapes]


def round_number_below(value):
    """The largest of 1, 2, 2.5, and 5 times a power of 10 that is no more
    than value: 217,075 -> 200,000."""
    power = 10.0 ** math.floor(math.log10(value))
    return max(m * power for m in (1, 2, 2.5, 5, 10) if m * power <= value * (1 + 1e-9))


def legend_values(largest):
    """The values the symbols' legend shows: round numbers at or below shares of the largest value."""
    if not largest:
        return []
    return sorted({round_number_below(largest * share) for share in LEGEND_SHARE}, reverse=True)


def measure_of_places(name, table, shapes, codes, options, who):
    """(values, label, format) of the statistic for places: values has one for each place, None where there is none.
    See statistic_by_code."""
    if codes is None:
        raise LispError("%s: a statistic needs the places' codes, a GEOID column, which census-shapes' have" % who)
    areas = {}
    columns = table_columns(table, who)
    if "ALAND" in [column for column, _ in columns]:
        areas = dict(zip(codes, column_values(find_column(columns, "ALAND", who))))
    found, label, value_format = statistic_by_code(name, shapes, codes, areas, options, who)
    return [found.get(code) for code in codes], label, value_format


def statistic_by_code(name, shapes, codes, land_areas, options, who):
    """({code: value}, label, format) of the statistic :color-by or :size-by names, for places: the World Bank's for
    world-shapes' countries, or the Census's for its counties or states."""
    import lisp_map_measures                                # (imported here: only a map with statistics needs it)
    name, year = str(name), options.get("year")
    if is_world(shapes):
        if any(isinstance(shape, WorldShape) and shape.parents for shape in shapes):
            raise LispError("%s: the World Bank's statistics are for whole countries: use (world-shapes \"admin0\")"
                            % who)
        found, label, value_format = lisp_map_measures.world_bank_values(name, year, who)
    else:
        lengths = {len(code) for code in codes}
        if lengths not in ({5}, {2}):
            raise LispError("%s: the Census's statistics are for counties or states: use census-shapes' \"county\" "
                            "or \"state\"" % who)
        found, label, value_format = lisp_map_measures.census_values(
            name, "county" if lengths == {5} else "state", land_areas, options.get("creds") and str(options["creds"]),
            year, who)
    return found, label, value_format


def state_land_areas(resolution, who):
    """{code: square meters of land} of the states."""
    columns = table_columns(census_shapes("state", Keyword(":resolution"), resolution), who)
    return dict(zip((str(code) for code in column_values(find_column(columns, "GEOID", who))),
                    column_values(find_column(columns, "ALAND", who))))


def county_values(color_by, county_table, current, resolution, options, who):
    """({code: value}, label, format) of what colors or sizes a county map: the :data table's :fill column, or the
    statistic color_by. current: {code: Shape} of today's counties."""
    if color_by is None:
        column = str(options["fill"])
        columns = table_columns(options["data"], who)
        names = [name for name, _ in columns]
        key = options.get("key") or next((name for name in DATA_KEYS if name in names), None)
        if key is None:
            raise LispError("%s: give :key, the data's column of county codes" % who)
        codes = [normalized_code(code, 5) for code in column_values(find_column(columns, str(key), who))]
        values = values_for_places(county_table, codes, options["data"], key, column, who)
        return {code: value for code, value in zip(codes, values) if value is not None}, column, None
    codes = list(current)
    areas = {}
    if str(color_by) == "population-density":   # (a retired county's land area is in the old boundaries)
        areas = county_land_areas(resolution, [None] + RETIRED_COUNTIES_YEARS, who)
    shapes = [current[code] for code in codes]
    found, label, value_format = statistic_by_code(color_by, shapes, codes, areas, options, who)
    return found, label, value_format


def limits_from_whole_table(options, column):
    """The options, with :fill-min and :fill-max, where they aren't given, the lowest and highest values of the data's
    column in the whole table -- which matters when column-slider draws it a part at a time, so that all the parts have
    one color scale. (Without a slider the data is the whole table, and these are the ends of the colors anyway.)"""
    values = whole_column_values(column)
    if values is None:
        return options
    values = [v for v in map(number_or_none, values) if v is not None]
    if not is_off(options.get("log", False)):
        values = [v for v in values if v > 0]
    if not values:
        return options
    return dict({"fill-min": min(values), "fill-max": max(values)}, **options)


def color_scale(options, label, column, values, default_colors, value_format, who):
    """A map's fill: what colors the places. values: one for each place drawn; value_format: how the color bar
    writes them, unless :format says."""
    log = not is_off(options.get("log", False))
    if log and any(v is not None and v <= 0 for v in values):
        raise LispError("%s: a log scale (:log #t) needs values above 0" % who)
    colors = str(options.get("colors", default_colors))
    if matplotlib is not None and colors not in matplotlib.colormaps:
        raise LispError("%s: %r isn't one of matplotlib's color maps, such as \"viridis\", \"Blues\", "
                        "\"YlOrRd\", or \"RdBu\"" % (who, colors))
    return {"label": str(options.get("fill-label", label)), "column": column, "values": values, "colors": colors,
            "log": log, "min": options.get("fill-min"), "max": options.get("fill-max"),
            "format": number_format(options.get("format"), who, ":format") or value_format}


def symbol_layer(options, values, rings_of_places, default_color, who):
    """The one layer of symbols a column of values makes: a point on each place with a value above 0 (a symbol
    can't be smaller than nothing)."""
    points = [(center_of(rings), value) for rings, value in zip(rings_of_places, values)
              if rings and value is not None and value > 0]
    symbol = str(options.get("symbol", "circle"))
    if symbol not in SYMBOLS:
        raise LispError("%s: there's no symbol %r -- the symbols are %s" % (who, symbol, ", ".join(SYMBOLS)))
    return {"name": None, "color": str(options.get("symbol-color", default_color)), "symbol": symbol,
            "points": [(float(c[0]), float(c[1]), v) for c, v in points]}


def symbols_spec(options, label, column, layer, size, value_format, who):
    """A map's symbols, of one layer."""
    largest = max((point[2] for point in layer["points"]), default=None)
    return {"label": str(options.get("symbol-label", label)), "column": column, "layers": [layer], "largest": largest,
            "size": float(size), "legend_values": legend_values(largest),
            "format": number_format(options.get("format"), who, ":format") or value_format}


def symbol_size(options, default, who):
    """:symbol-size: the largest symbol's width, in points."""
    size = options.get("symbol-size", default)
    if not (is_number(size) and size > 0):
        raise LispError("%s: :symbol-size is the largest symbol's width, in points: a number above 0" % who)
    return size


def build_map_spec(shapes_table, options, who="plot-map"):
    """The spec for (plot-map shapes [options])."""
    options = keyword_options(options, MAP_OPTIONS, who)
    shapes, codes = shapes_and_codes(shapes_table, who, "the shapes")
    outlined = [shape for shape in shapes if shape.rings]
    if not outlined:
        raise LispError("%s: there are no places to draw" % who)
    project, extent = fitted_projection(outlined, has_insets(options))
    on_map = projected_shapes(shapes, project)
    drawn = [j for j, rings in enumerate(on_map) if rings]
    if not drawn:
        raise LispError("%s: there are no places to draw" % who)
    data = options.get("data")
    key = options.get("key")
    value_format = number_format(options.get("format"), who, ":format")

    for plain, by in (("fill", "color-by"), ("symbols", "size-by")):
        if options.get(plain) is not None and options.get(by) is not None:
            raise LispError("%s: give :%s (a column) or :%s (a statistic), not both" % (who, plain, by))

    fill = None
    if options.get("fill") is not None:
        values = values_for_places(shapes_table, codes, data, key, options["fill"], who)
        limits = options if data is None else limits_from_whole_table(options, str(options["fill"]))
        fill = color_scale(limits, options["fill"], str(options["fill"]), [values[j] for j in drawn], "viridis",
                           None, who)
    elif options.get("color-by") is not None:
        values, label, measure_format = measure_of_places(options["color-by"], shapes_table, shapes, codes, options,
                                                          who)
        fill = color_scale(options, label, str(options["color-by"]), [values[j] for j in drawn], "viridis",
                           measure_format, who)

    symbols = None
    column = options.get("symbols", options.get("size-by"))
    if column is not None:
        if options.get("symbols-on") is not None:
            symbol_table = options["symbols-on"]
            symbol_shapes, symbol_codes = shapes_and_codes(symbol_table, who, ":symbols-on")
            symbol_rings = projected_shapes(symbol_shapes, project)
        else:
            symbol_table, symbol_shapes, symbol_codes, symbol_rings = shapes_table, shapes, codes, on_map
        if options.get("size-by") is not None:
            values, label, measure_format = measure_of_places(column, symbol_table, symbol_shapes, symbol_codes,
                                                              options, who)
        else:
            values = values_for_places(symbol_table, symbol_codes, options.get("symbol-data", data),
                                       options.get("symbol-key", key), column, who)
            label, measure_format = column, None
        layer = symbol_layer(options, values, symbol_rings, "tab:red", who)
        symbols = symbols_spec(options, label, str(column), layer, symbol_size(options, 24, who), measure_format, who)

    # The darker outlines: :borders' places, or else the countries or provinces that world-shapes' places are in
    border_option = options.get("borders")
    border_width = BORDER_WIDTH
    if border_option is None:
        border_shapes = parent_places([shapes[j] for j in drawn])
        border_width = PARENT_BORDER_WIDTH
    elif is_off(border_option):
        border_shapes = []
    else:
        border_shapes, _ = shapes_and_codes(border_option, who, ":borders")
    borders = [rings for rings in projected_shapes(border_shapes, project) if rings]

    if extent:
        left, right, bottom, top = extent
    else:
        every_point = np.vstack([ring for j in drawn for ring in on_map[j]])
        (left, bottom), (right, top) = every_point.min(axis=0), every_point.max(axis=0)
    margin = 0.02 * max(right - left, top - bottom)
    if symbols:                 # just the symbols on the map: not those on places off it
        layer["points"] = [(x, y, v) for x, y, v in layer["points"]
                           if left - margin <= x <= right + margin and bottom - margin <= y <= top + margin]
    width = float(options.get("width") or 8.0)
    height = options.get("height")
    if height is None:      # as tall as the map is, for its width (and room for the title and legends)
        height = min(12.0, max(3.0, 0.85 * width * (top - bottom) / (right - left) + 1.0))
    return {"kind": "map",
            "title": str(options.get("title", "")),
            "width": width, "height": float(height),
            "extent": (left - margin, right + margin, bottom - margin, top + margin),
            "places": [{"rings": on_map[j]} for j in drawn],
            "cities": map_cities(options.get("cities"), [shapes[j] for j in drawn], [on_map[j] for j in drawn],
                                 project, who, has_insets(options)),
            "lines": map_lines(options, [shapes[j] for j in drawn], [on_map[j] for j in drawn], project, who),
            "names": map_names(options.get("names"), shapes_table, drawn, on_map, who),
            "parent_names": parent_name_places(options.get("parent-names"), [shapes[j] for j in drawn], project, who),
            "fill": fill, "symbols": symbols, "borders": borders, "border_width": border_width, "format": value_format,
            "edge_color": str(options.get("edge-color", "white" if fill else "gray")),
            "edge_width": float(options.get("edge-width", 0.3 if fill else 0.5)),
            "legend": not is_off(options.get("legend", True))}


# ---------------------------------------------------------------------------
# A map of amounts by county, one or more lists of them
# ---------------------------------------------------------------------------

COUNTY_MAP_OPTIONS = ["area", "title", "amount-label", "symbol-size", "format", "county-lines", "legend", "width",
                      "height", "cities", "lines", "line-color", "line-width", "names", "states", "color-by", "size-by",
                      "creds", "year", "colors", "log", "fill-min", "fill-max", "fill-label", "symbol-label",
                      "symbol-color", "symbol", "data", "fill", "key", "insets"]
LIST_OPTIONS = ["color", "symbol", "key", "value"]
AREAS = ["us", "lower-48", "states"]
# The lists' colors and shapes, unless they say otherwise (see list_color_and_symbol). The shapes are solid ones, since a
# "plus" or an "x" is only lines, which are hard to see on a map.
LIST_COLORS = ["tab:blue", "tab:orange", "tab:green", "tab:red", "tab:purple", "tab:brown", "magenta", "tab:olive",
               "black", "turquoise", "blue", "lime"]
LIST_SYMBOLS = ["circle", "square", "triangle", "diamond", "down-triangle", "star", "thick-plus", "thick-x", "pentagon",
                "left-triangle", "four-point-star", "right-triangle"]
NOT_LOWER_48 = {"02", "15", "60", "66", "69", "72", "78"}   # Alaska, Hawaii, Puerto Rico, and the island areas
# Counties that have since been replaced (Connecticut's, in 2022) aren't in the newest boundaries: they're looked for
# in these years', the first that has them. (2021's has Connecticut's counties; 2014's also has a few in Alaska and
# South Dakota that were replaced before that.)
RETIRED_COUNTIES_YEARS = [2021, 2014]
COUNTY_MAP_WIDTH = 11.0                                     # inches
COUNTY_SYMBOL_SIZE = 40                                     # the largest symbol's width, in points
COUNTY_STATISTIC_SIZE = 16                                  # smaller for :size-by, which has a symbol on every county


def list_color_and_symbol(number):
    """The color and shape of a map's list, by its number (from 0). The first lists each get the next color and the next
    shape. Each time the shapes start over, the colors move along by one, so that a shape used again has a new color:
    first a blue circle and an orange square, and the next time an orange circle and a green square."""
    times_through = number // len(LIST_SYMBOLS)
    return LIST_COLORS[(number + times_through) % len(LIST_COLORS)], LIST_SYMBOLS[number % len(LIST_SYMBOLS)]


def county_list(entry, number, who):
    """One list -- (name table [:color c :symbol s :key column :value column]) -- as a dict: its name, color, symbol,
    and {county code: amount}. A county's rows are added up, and amounts of 0 or less are left out."""
    items = pairs_to_list(entry) if isinstance(entry, Pair) else []
    if len(items) < 2:
        raise LispError('%s: each list is (name table [options]), such as (list "Chase" deposits :color "blue") '
                        "-- not %r" % (who, entry))
    name = None if items[0] is None else str(items[0])
    options = keyword_options(items[2:], LIST_OPTIONS, who)
    columns = table_columns(items[1], who)
    names = [column for column, _ in columns]
    key = options.get("key") or next((k for k in ["county"] + DATA_KEYS if k in names), None)
    if key is None:
        raise LispError("%s: give %s's :key, its column of county codes" % (who, name))
    value_column = options.get("value") or ("deposits" if "deposits" in names else None)
    if value_column is None:
        raise LispError("%s: give %s's :value, its column of amounts" % (who, name))
    amounts = {}
    for code, value in zip(column_values(find_column(columns, str(key), who)),
                           column_values(find_column(columns, str(value_column), who))):
        value = number_or_none(value)
        if value is not None and value > 0:
            code = normalized_code(code, 5)
            amounts[code] = amounts.get(code, 0.0) + value
    default_color, default_symbol = list_color_and_symbol(number)
    symbol = str(options.get("symbol") or default_symbol)
    if symbol not in SYMBOLS:
        raise LispError("%s: there's no symbol %r -- the symbols are %s" % (who, symbol, ", ".join(SYMBOLS)))
    return {"name": name, "color": str(options.get("color") or default_color), "symbol": symbol, "amounts": amounts}


def county_names(option, lists, on_map, resolution, who):
    """With :names, the counties' names, as in a map's spec: those that have amounts, the largest total first; or on
    a map without lists, every county, the biggest first. on_map: {code: rings} of the counties drawn."""
    if option is None or is_off(option):
        return None
    if option is not True and not (is_number(option) and option >= 1):
        raise LispError("%s: :names is #t, or how many counties to name: 1 or more" % who)
    table = census_shapes("county", Keyword(":resolution"), resolution)
    columns = table_columns(table, who)
    names = dict(zip((str(c) for c in column_values(find_column(columns, "GEOID", who))),
                     (str(n) for n in column_values(find_column(columns, "NAME", who)))))
    if lists:
        totals = {}
        for one in lists:
            for code, amount in one["amounts"].items():
                totals[code] = totals.get(code, 0.0) + amount
        places = [(float(x), float(y), names[code])
                  for code in sorted(totals, key=lambda code: -totals[code]) if code in names and on_map.get(code)
                  for x, y in [center_of(on_map[code])]]
    else:
        places = names_by_area([(names.get(code, ""), rings) for code, rings in on_map.items() if rings])
    return {"count": None if option is True else int(option), "places": places}


def county_shapes(codes, resolution, who):
    """{code: Shape} of every county of today, with those of codes that have since been retired."""
    shapes = dict(zip(*reversed(shapes_and_codes(census_shapes("county", Keyword(":resolution"), resolution),
                                                 who, "the counties"))))
    missing = set(codes) - set(shapes)
    for year in RETIRED_COUNTIES_YEARS:
        if not missing:
            break
        old = census_shapes("county", Keyword(":resolution"), resolution, Keyword(":year"), year)
        for shape, code in zip(*shapes_and_codes(old, who, "the counties")):
            if code in missing:
                shapes[code] = shape
                missing.discard(code)
    return shapes


def counties_of_values(values, current, resolution, who):
    """{code: Shape} of the counties to draw for values by county code, which may be of an earlier year than today's
    boundaries. Where the values are for counties that have since been replaced, those are drawn, and today's counties
    of the same state that have no value are left out, since they cover the same ground. current: {code: Shape} of
    today's counties."""
    retired = {code for code in values if code not in current}
    if not retired:
        return current
    shapes = county_shapes(retired, resolution, who)
    states = {code[:2] for code in retired if code in shapes}
    return {code: shape for code, shape in shapes.items()
            if code in values or (code in current and code[:2] not in states)}


def county_land_areas(resolution, years, who):
    """{code: square meters of land} of the counties of today (year None) and of the years given."""
    areas = {}
    for year in years:
        options = [Keyword(":resolution"), resolution] + ([] if year is None else [Keyword(":year"), year])
        columns = table_columns(census_shapes("county", *options), who)
        for code, area in zip(column_values(find_column(columns, "GEOID", who)),
                              column_values(find_column(columns, "ALAND", who))):
            areas.setdefault(str(code), area)
    return areas


def short_dollars(value):
    """A dollar amount in words short enough for a legend: 2,500,000,000 is "$2.5 billion"."""
    for size, word in ((1e12, " trillion"), (1e9, " billion"), (1e6, " million"), (1e3, " thousand")):
        if value >= size:
            return "$%s%s" % (tick_text(float("%.3g" % (value / size))), word)
    return "$" + tick_text(float("%.3g" % value))


def states_drawn(options, area, codes, states, who):
    """The codes of the states on a county map: those :states names, or those :area asks for."""
    if options.get("states") is not None:
        asked = options["states"]
        asked = pairs_to_list(asked) if isinstance(asked, Pair) else [asked]
        return {state_code(state, who) for state in asked} & set(states)
    if area == "us":
        return set(states)
    if area == "lower-48":
        return set(states) - NOT_LOWER_48
    drawn = {code[:2] for code in codes} & set(states)
    if not drawn:
        raise LispError("%s: none of the county codes are in a state: they should be 5-digit FIPS codes" % who)
    return drawn


def build_county_map_spec(lists, options, who="plot-county-map"):
    """The spec for (plot-county-map lists [options])."""
    options = keyword_options(options, COUNTY_MAP_OPTIONS, who)
    area = "states" if options.get("states") is not None else str(options.get("area", "us"))
    if area not in AREAS:
        raise LispError("%s: :area is one of %s" % (who, ", ".join('"%s"' % a for a in AREAS)))
    # a table by itself is one list, without a name (and so no legend saying which list is which)
    # (an empty list -- no lists, for a map of a statistic -- would pass for a table without columns)
    entries = [Pair(None, Pair(lists, NIL))] if lists is not NIL and is_table(lists) else pairs_to_list(lists)
    lists = [county_list(entry, number, who) for number, entry in enumerate(entries)]
    codes = {code for one in lists for code in one["amounts"]}
    color_by, size_by = options.get("color-by"), options.get("size-by")
    data, column = options.get("data"), options.get("fill")
    if (data is None) != (column is None):
        raise LispError("%s: :data (a table of values by county) and :fill (its column to color by) go together" % who)
    if data is not None and (color_by is not None or size_by is not None):
        raise LispError("%s: give :data and :fill, or a statistic (:color-by or :size-by), not both" % who)
    if not codes and color_by is None and size_by is None and data is None:
        raise LispError("%s: there are no amounts above 0 to draw (without lists, give :color-by, :size-by, or :data "
                        "and :fill)" % who)
    if lists and size_by is not None:
        raise LispError("%s: the symbols show the lists' amounts, so show the statistic with :color-by" % who)
    if area == "states" and options.get("states") is None and not codes:
        raise LispError("%s: without lists, say which states with :states" % who)
    value_format = number_format(options.get("format"), who, ":format")
    size = symbol_size(options, COUNTY_SYMBOL_SIZE if lists else COUNTY_STATISTIC_SIZE, who)

    # The states drawn, and the projection
    resolution = "5m" if area == "states" else "20m"
    state_table = census_shapes("state", Keyword(":resolution"), resolution)
    states = dict(zip(*reversed(shapes_and_codes(state_table, who, "the states"))))
    drawn = states_drawn(options, area, codes, states, who)
    if not drawn:
        raise LispError("%s: there are no states to draw" % who)
    regions = {place_region(states[s]) for s in drawn}
    inset = "contiguous" in regions and regions & set(INSETS)
    # (with insets, they go where they do on a map of the whole country)
    project = map_projection(list(states.values()) if inset else [states[s] for s in sorted(drawn)], has_insets(options))
    state_rings = [rings for rings in projected_shapes([states[s] for s in sorted(drawn)], project) if rings]

    county_table = census_shapes("county", Keyword(":resolution"), resolution)
    current = dict(zip(*reversed(shapes_and_codes(county_table, who, "the counties"))))
    counties = county_shapes(codes, resolution, who)    # (for the lists' symbols, whatever counties are drawn)
    values_by_code, shown = None, counties
    statistic = color_by if color_by is not None else size_by
    if statistic is not None or data is not None:
        values_by_code, label, measure_format = county_values(statistic, county_table, current, resolution, options, who)
        shown = counties_of_values(values_by_code, current, resolution, who)
    shown_codes = [code for code in shown if code[:2] in drawn]
    on_map = dict(zip(shown_codes, projected_shapes([shown[c] for c in shown_codes], project)))
    on_map = {code: rings for code, rings in on_map.items() if rings}
    centers = {}                                        # where the symbol of each county with an amount goes
    for code in codes:
        if code in counties and code[:2] in drawn:
            rings = project(counties[code])
            if rings:
                centers[code] = center_of(rings)

    fill = None
    if color_by is not None or data is not None:
        # (gray under the lists' symbols, so that they stand out)
        limits = options if data is None else limits_from_whole_table(options, str(column))
        fill = color_scale(limits, label, str(color_by or column), [values_by_code.get(c) for c in on_map],
                           "Greys" if lists else "viridis", measure_format, who)

    symbols = None
    missing = []
    if lists:
        layers = []
        for one in lists:
            points = [(float(centers[code][0]), float(centers[code][1]), amount)
                      for code, amount in one["amounts"].items() if code in centers]
            off = [amount for code, amount in one["amounts"].items() if code not in centers]
            if off:
                write = (lambda v: formatted_number(v, value_format)) if value_format else short_dollars
                missing.append("%s%s (%d %s)" % (write(sum(off)), " of " + one["name"] if one["name"] else "",
                                                     len(off), "county" if len(off) == 1 else "counties"))
            layers.append({"name": one["name"], "color": one["color"], "symbol": one["symbol"], "points": points})
        largest = max((p[2] for layer in layers for p in layer["points"]), default=None)
        symbols = {"label": str(options.get("amount-label", "deposits")), "column": "amounts", "layers": layers,
                   "largest": largest, "size": float(size), "legend_values": legend_values(largest),
                   "format": value_format, "dollars": value_format is None}
        if missing:
            symbols["label"] += "\nNot on this map: " + "; ".join(missing)
    elif size_by is not None:
        if color_by is not None:        # (the values above are color_by's)
            values_by_code, label, measure_format = county_values(size_by, county_table, current, resolution, options,
                                                                  who)
        values = [values_by_code.get(c) for c in on_map]
        layer = symbol_layer(options, values, list(on_map.values()), "tab:red", who)
        symbols = symbols_spec(options, label, str(size_by), layer, size, measure_format, who)

    every_point = np.vstack([ring for rings in state_rings for ring in rings])
    (left, bottom), (right, top) = every_point.min(axis=0), every_point.max(axis=0)
    margin = 0.02 * max(right - left, top - bottom)
    width = float(options.get("width") or COUNTY_MAP_WIDTH)
    height = options.get("height")
    if height is None:      # as tall as the map is, for its width, and room for the title and legends
        height = min(14.0, max(4.0, 0.85 * width * (top - bottom) / (right - left) + 2.0))
    county_lines = not is_off(options.get("county-lines", True))
    drawn_shapes = [shown[c] for c in on_map]
    edge_color = "white" if county_lines else PLAIN_COLOR
    return {"kind": "map", "title": str(options.get("title", "")), "width": width, "height": float(height),
            "extent": (left - margin, right + margin, bottom - margin, top + margin),
            "places": [{"rings": rings} for rings in on_map.values()],
            "cities": map_cities(options.get("cities"), drawn_shapes, list(on_map.values()), project, who, has_insets(options)),
            "lines": map_lines(options, drawn_shapes, list(on_map.values()), project, who),
            "names": county_names(options.get("names"), lists, on_map, resolution, who), "parent_names": [],
            "fill": fill, "symbols": symbols, "borders": state_rings, "border_width": BORDER_WIDTH,
            "format": value_format, "edge_color": edge_color,
            "edge_width": (0.2 if fill else 0.4) if county_lines else 0.0,
            "legend": not is_off(options.get("legend", True))}


# ---------------------------------------------------------------------------
# Drawing a map
# ---------------------------------------------------------------------------

def marker_area(symbol):
    """The area of a symbol's marker, drawn at a size of 1 (matplotlib's size is its box: a triangle of the same size
    as a square has half its area). None for a symbol that is only lines, such as "plus"."""
    marker = matplotlib.markers.MarkerStyle(SYMBOLS[symbol])
    outlines = marker.get_path().transformed(marker.get_transform()).to_polygons(closed_only=True)
    return sum(abs(ring_area(ring)) for ring in outlines) or None


def area_correction(symbol):
    """What to multiply a marker's size by, for it to cover as much as a circle of that size does: so that lists with
    different shapes compare truly."""
    return marker_area("circle") / (marker_area(symbol) or marker_area("circle"))


SYMBOL_OPACITY = 0.6
SYMBOL_EDGE_WIDTH = 0.5         # in points
LINE_SYMBOL_WIDTH = 2.0         # in points
LIST_KEY_SHARE = 0.5            # the width of a list's symbol in the legend, of the largest symbol's on the map
LIST_KEY_ROOM = 1.5             # the room it gets there, of a circle's: a star with the same area is that much wider
PLAIN_COLOR = "#eeeeee"         # a place, on a map that isn't colored by a value
NO_DATA_COLOR = "#c8c8c8"       # a place with no value, on one that is
BORDER_COLOR = "#333333"


def symbol_style(color, symbol):
    """How matplotlib's scatter draws a symbol: see-through, with a thin white edge -- or for a symbol that is only
    lines, such as "plus", which has no inside to put an edge around, with lines thick enough to see."""
    style = dict(marker=SYMBOLS[symbol], color=color, alpha=SYMBOL_OPACITY)
    if matplotlib.markers.MarkerStyle(SYMBOLS[symbol]).is_filled():
        return dict(style, edgecolors="white", linewidths=SYMBOL_EDGE_WIDTH)
    return dict(style, linewidths=LINE_SYMBOL_WIDTH)


def outline_path(rings):
    """One path of all a place's rings, so its holes stay holes."""
    return matplotlib.path.Path.make_compound_path(*[matplotlib.path.Path(ring, closed=True) for ring in rings])


def value_text(value, scale):
    """A value in a legend, of the fill's or the symbols' (scale): in its format, or written plainly (or as
    dollars, a county map's amounts)."""
    if scale["format"]:
        return formatted_number(value, scale["format"])
    return short_dollars(value) if scale.get("dollars") else tick_text(value)


def color_by_values(collection, fill):
    """Color a collection of matplotlib's (places, lines, or points) by a color_scale's values, one for each thing in it."""
    values = np.array([np.nan if v is None else v for v in fill["values"]], dtype=float)
    low = fill["min"] if fill["min"] is not None else np.nanmin(values) if np.isfinite(values).any() else 0
    high = fill["max"] if fill["max"] is not None else np.nanmax(values) if np.isfinite(values).any() else 1
    collection.set_array(np.ma.masked_invalid(values))
    collection.set_cmap(matplotlib.colormaps[fill["colors"]].with_extremes(bad=NO_DATA_COLOR))      # (no value: gray)
    collection.set_norm((matplotlib.colors.LogNorm if fill["log"] else matplotlib.colors.Normalize)(vmin=low, vmax=high))


def draw_color_bar(fig, ax, collection, fill):
    """The color bar, beside the map, of a collection that color_by_values colored."""
    bar = fig.colorbar(collection, ax=ax, shrink=0.6, pad=0.02)
    if fill["log"]:                     # ticks at round numbers, with nothing written between them
        ticks = log_ticks(collection.norm.vmin, collection.norm.vmax, 6)
        bar.ax.yaxis.set_major_locator(matplotlib.ticker.FixedLocator(ticks))
        bar.ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    bar.ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: value_text(v, fill)))
    bar.set_label(fill["label"])


def draw(fig, ax, spec):
    """Draw a map spec on ax: the places (colored by their values, if
    there are any), the borders, the symbols (largest first, so the small
    ones stay in sight), and the legends: a color bar beside the map, and
    the symbols' sizes (and the color of a place with no value) below."""
    ax.clear()
    ax.set_aspect("equal")
    ax.set_axis_off()
    places = matplotlib.collections.PatchCollection(
        [matplotlib.patches.PathPatch(outline_path(place["rings"])) for place in spec["places"]],
        edgecolor=spec["edge_color"], linewidth=spec["edge_width"])
    fill = spec["fill"]
    legend_entries = []
    if fill:
        color_by_values(places, fill)
        if any(value is None for value in fill["values"]):
            legend_entries.append((matplotlib.patches.Patch(facecolor=NO_DATA_COLOR), "no data"))
    else:
        places.set_facecolor(PLAIN_COLOR)
    ax.add_collection(places)

    if spec["borders"]:
        ax.add_collection(matplotlib.collections.PatchCollection(
            [matplotlib.patches.PathPatch(outline_path(rings)) for rings in spec["borders"]],
            facecolor="none", edgecolor=BORDER_COLOR, linewidth=spec["border_width"]))

    for lines in spec["lines"]:
        collection = matplotlib.collections.LineCollection(lines["segments"], colors=lines["color"],
                                                           linewidths=lines["width"], zorder=2)
        ax.add_collection(collection)
        collection.set_clip_path(outline_path(lines["clip"]), ax.transData)         # (only on the places)

    symbols = spec["symbols"]
    list_entries = []               # a county map's lists: each one's color and shape
    if symbols and any(layer["points"] for layer in symbols["layers"]):
        def area(value, symbol):                # in points squared: in proportion to the value
            return symbols["size"] ** 2 * value / symbols["largest"] * area_correction(symbol)

        # the list with the largest total underneath, and in each list the largest first
        for layer in sorted(symbols["layers"], key=lambda one: -sum(p[2] for p in one["points"])):
            points = sorted(layer["points"], key=lambda p: -p[2])
            ax.scatter([p[0] for p in points], [p[1] for p in points], s=[area(p[2], layer["symbol"]) for p in points],
                       zorder=3, **symbol_style(layer["color"], layer["symbol"]))
        for layer in symbols["layers"]:
            if layer["name"] is not None:
                key_size = (symbols["size"] * LIST_KEY_SHARE) ** 2 * area_correction(layer["symbol"])
                list_entries.append((ax.scatter([], [], s=key_size, **symbol_style(layer["color"], layer["symbol"])),
                                     layer["name"]))
        first = symbols["layers"][0]
        several = len(symbols["layers"]) > 1          # then the sizes are shown in gray circles
        for value in symbols["legend_values"]:
            color, symbol = ("gray", "circle") if several else (first["color"], first["symbol"])
            key = ax.scatter([], [], s=area(value, symbol), **symbol_style(color, symbol))
            legend_entries.append((key, value_text(value, symbols)))

    left, right, bottom, top = spec["extent"]
    ax.set_xlim(left, right)
    ax.set_ylim(bottom, top)
    ax.set_title(spec["title"])
    if spec["legend"]:
        if fill:
            draw_color_bar(fig, ax, places, fill)
        if legend_entries:
            # room for the largest symbol: matplotlib measures a legend's entries in letter heights
            room = max(0.7, symbols["size"] / rcParams["font.size"]) if symbols else 0.7
            title = symbols["label"].replace("$", "\\$") if symbols else None     # (not matplotlib's mathematics)
            sizes = ax.legend([drawn for drawn, _ in legend_entries], [label for _, label in legend_entries],
                              title=title, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=len(legend_entries),
                              frameon=False, borderpad=1.0, handletextpad=0.6, columnspacing=1.8,
                              handleheight=room, handlelength=max(2.0, room))
        if list_entries:            # above the map, under the title
            if legend_entries:
                ax.add_artist(sizes)
                sizes.set_clip_on(False)        # (add_artist clips to the map, and tight_layout leaves clipped things out)
            ax.set_title("")
            key_room = LIST_KEY_ROOM * symbols["size"] * LIST_KEY_SHARE / rcParams["font.size"]     # (in letter heights)
            ax.legend([drawn for drawn, _ in list_entries], [label for _, label in list_entries],
                      title=spec["title"] or None, loc="lower center", bbox_to_anchor=(0.5, 1.0),
                      ncol=min(len(list_entries), 4), frameon=False, title_fontsize="large",
                      handleheight=max(0.7, key_room), handlelength=max(2.0, key_room))
    fig.tight_layout()
    fig.tight_layout()          # (again: the first only then knows the shape the map's equal aspect leaves it)
    # Names, the most important first, since a name that would cover an earlier one is left out
    labels = Labels(fig, ax)
    write_names(labels, spec["parent_names"], None, PARENT_NAME_FONT_SIZE)
    if spec["cities"]:
        draw_cities(labels, spec["cities"])
    if spec["names"]:
        write_names(labels, spec["names"]["places"], spec["names"]["count"], NAME_FONT_SIZE)


def summary_text(spec):
    """What the console shows for a map, in place of drawing it."""
    lines = [("[map] " + spec["title"]).rstrip(), "  %d places" % len(spec["places"])]
    if spec["fill"]:
        colored = sum(1 for v in spec["fill"]["values"] if v is not None)
        lines[-1] += ", %d colored by %s" % (colored, spec["fill"]["column"])
    symbols = spec["symbols"]
    if symbols:
        lines.append("  %d symbols, sized by %s" % (sum(len(layer["points"]) for layer in symbols["layers"]),
                                                   symbols["column"]))
        for layer in symbols["layers"]:
            if layer["name"] is not None:
                lines.append("    %s: %d counties, %s" % (layer["name"], len(layer["points"]),
                                                          value_text(sum(p[2] for p in layer["points"]), symbols)))
        if "\n" in symbols["label"]:
            lines.append("  " + symbols["label"].split("\n", 1)[1])
    if spec["lines"]:
        lines.append("  %d stretches of lines" % sum(len(one["segments"]) for one in spec["lines"]))
    if spec["borders"]:
        lines.append("  %d darker outlines" % len(spec["borders"]))
    if spec["names"]:
        lines.append("  names for %d places" % len(spec["names"]["places"]))
    if spec["parent_names"]:
        lines.append("  %d names of countries or provinces" % len(spec["parent_names"]))
    cities = spec["cities"]
    if cities:
        lines.append("  up to %d city names, of %d cities on the map" % (cities["count"], len(cities["places"])))
    return "\n".join(lines) + "\n"


BUILTINS = {
    "census-shapes": census_shapes,
}
