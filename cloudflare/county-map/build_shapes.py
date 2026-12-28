"""Writes public/shapes.json, the outlines the page draws: every county and state, projected and laid out exactly
as the Lisp interpreter's plot-county-map draws the whole country (Alaska, Hawaii and Puerto Rico inset), as SVG
paths. County boundaries change rarely; run this again when they do, and deploy:

    python3 build_shapes.py
"""

import io
import json
import os
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lisp_interp"))

import matplotlib.path
import numpy as np

from lisp_core import Keyword
import lisp_maps

MAP_WIDTH = 1000                    # the width of the drawing, in SVG units
MARGIN_SHARE = 0.02                 # of the map's larger side, left empty around it (as plot-county-map does)
RESOLUTION = "20m"
WHO = "build_shapes"
CITY_COUNT = 35                     # how many cities are named: the biggest whose names fit
AIRPORT_RANK = 6                    # Natural Earth's "scalerank": airports of this rank or a smaller number are the major ones
AIRPORTS_NAME = "ne_10m_airports"
AIRPORTS_URL = "https://naciscdn.org/naturalearth/10m/cultural/%s.zip" % AIRPORTS_NAME
LETTER_WIDTH = 5.8                  # the page's names of places: about how wide a letter is, and how high a line is, in SVG units
LINE_HEIGHT = 11
LABEL_GAP = 4                       # from a place's symbol to its name
SYMBOL_HALF = 3                     # half the width of a place's symbol
SHP_HEADER = 100                    # bytes before the first record of a .shp file
AIRPORTS_LEFT_OUT = {"CJS", "MAM", "NLD", "NOG", "YAM"}     # Mexican and Canadian airports right at the border

# Military bases: the Census's TIGER file of them. The major ones are the largest by area, and some that are small in
# area but have very many people.
BASES_URL = "https://www2.census.gov/geo/tiger/TIGER2025/MIL/tl_2025_us_mil.zip"
BASE_SQUARE_METERS = 100e6
SMALL_MAJOR_BASES = ["Naval Station Norfolk", "Naval Base San Diego", "Wright-Patterson Air Force Base", "Joint Base Andrews"]
BASES_NAMED = 25                    # the most bases that are named on the map (all have their names in tooltips)
BASE_SHORT_NAMES = [("National Guard ", ""), ("Marksmanship Training Center ", ""), ("Marine Corps Air Ground Combat Center ", ""), ("Marine Corps Base ", ""),
                    ("Air Force Base", "AFB"), ("Naval Air Weapons Station", "NAWS"), ("Air Force Range", "Range"),
                    (" National Training Center", "")]

# American Indian reservations: the Census's file of American Indian areas, without the ones that are only statistical
# areas (their names end in these)
RESERVATIONS_URL = "https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_aiannh_500k.zip"
STATISTICAL_AREAS = ("OTSA", "SDTSA", "ANVSA", "TDSA")
SMALLEST_PIECE = 1.0                # pieces of a reservation or district that cover less than this (in SVG units) are not drawn

# Congressional districts: the Census's TIGER files, a state at a time, of the 120th Congress (elected in November 2026).
# Their lines go out into the water, and have far more points than the drawing can show.
DISTRICTS_URL = "https://www2.census.gov/geo/tiger/TIGER2026/CD/tl_2026_%s_cd120.zip"
NOT_A_DISTRICT = "ZZ"               # the code of the water that is in no district
CLOSEST_POINTS = 0.3                # points of a district's line that add less than this (in SVG units) are left out


def shapes_of(level, year=None):
    """({code: shape}, {code: name}, {code: square meters of land}) of the counties or states."""
    options = [Keyword(":resolution"), RESOLUTION] + ([] if year is None else [Keyword(":year"), year])
    table = lisp_maps.census_shapes(level, *options)
    shapes, codes = lisp_maps.shapes_and_codes(table, WHO, level)
    columns = lisp_maps.table_columns(table, WHO)

    def column(name):
        return lisp_maps.column_values(lisp_maps.find_column(columns, name, WHO))

    names = dict(zip(codes, (str(name) for name in column("NAME"))))
    areas = dict(zip(codes, (float(area) for area in column("ALAND"))))
    return dict(zip(codes, shapes)), names, areas


def shapefile_points(data):
    """The (longitude, latitude) of each record of a .shp file of points. A record is its number and length (8 bytes),
    then the kind of shape (4 bytes) and the two coordinates."""
    points, at = [], SHP_HEADER
    while at < len(data):
        _, words = struct.unpack(">ii", data[at:at + 8])
        points.append(struct.unpack("<dd", data[at + 12:at + 28]))
        at += 8 + 2 * words                     # the length is in 16-bit words
    return points


def airports():
    """Natural Earth's major airports: (code, name, longitude, latitude), the most important first."""
    path = os.path.join(lisp_maps.maps_directory(), AIRPORTS_NAME + ".zip")
    if not os.path.exists(path):
        lisp_maps.keep_file(path, lisp_maps.lisp_http.download(AIRPORTS_URL, 0, None, WHO))
    archive = zipfile.ZipFile(path)
    names, rows = lisp_maps.read_dbf(archive.read(AIRPORTS_NAME + ".dbf"), "utf-8")
    points = shapefile_points(archive.read(AIRPORTS_NAME + ".shp"))
    found = [(dict(zip(names, row)), point) for row, point in zip(rows, points)]
    found = [(place, point) for place, point in found if place["scalerank"] <= AIRPORT_RANK]
    found = [(place, point) for place, point in found if place["iata_code"] not in AIRPORTS_LEFT_OUT]
    found.sort(key=lambda pair: (pair[0]["scalerank"], pair[0]["iata_code"]))
    return [(place["iata_code"], place["name"], lon, lat) for place, (lon, lat) in found]


def census_places(url):
    """[({field: value}, shape)] of a Census shapefile, downloaded the first time."""
    path = os.path.join(lisp_maps.maps_directory(), url.rsplit("/", 1)[1])
    if not os.path.exists(path):
        lisp_maps.keep_file(path, lisp_maps.lisp_http.download(url, 0, None, WHO))
    with open(path, "rb") as f:
        names, rows, shapes = lisp_maps.read_shapefile(f.read(), WHO, path)
    return [({name: value for name, value in zip(names, row)}, shape) for row, shape in zip(rows, shapes)]


def major_bases():
    """(name, shape) of the major military bases, the largest first."""
    found = [(str(place["FULLNAME"]), place["ALAND"] + place["AWATER"], shape)
             for place, shape in census_places(BASES_URL)]
    found = [(name, area, shape) for name, area, shape in found
             if area >= BASE_SQUARE_METERS or name in SMALL_MAJOR_BASES]
    found.sort(key=lambda base: -base[1])
    return [(name, shape) for name, _, shape in found]


def short_base_name(name):
    for long, short in BASE_SHORT_NAMES:
        name = name.replace(long, short)
    return name


def reservations():
    """(name, shape) of the reservations and their trust lands."""
    return [(str(place["NAMELSAD"]), shape) for place, shape in census_places(RESERVATIONS_URL)
            if not str(place["NAMELSAD"]).endswith(STATISTICAL_AREAS)]


def simplified(points, tolerance):
    """The line with the points left out that are within the tolerance of the line without them (Douglas and Peucker's
    way: keep the point farthest from the line between the ends, if it is far enough, and do the same on both sides)."""
    keep = np.zeros(len(points), dtype=bool)
    keep[0] = keep[-1] = True
    spans = [(0, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        if last - first < 2:
            continue
        inside = points[first + 1:last] - points[first]
        along = points[last] - points[first]
        length = np.hypot(*along)
        if length == 0:                 # a ring's ends are the same point: distance from it
            distances = np.hypot(inside[:, 0], inside[:, 1])
        else:
            distances = np.abs(along[0] * inside[:, 1] - along[1] * inside[:, 0]) / length
        farthest = int(np.argmax(distances))
        if distances[farthest] > tolerance:
            middle = first + 1 + farthest
            keep[middle] = True
            spans += [(first, middle), (middle, last)]
    return points[keep]


def districts(state_codes):
    """The shapes of the congressional districts of the states."""
    return [shape for code in sorted(state_codes) for place, shape in census_places(DISTRICTS_URL % code)
            if str(place["CD120FP"]) != NOT_A_DISTRICT]


def box_of(x, y, text, side):
    """(left, top, right, bottom) of a place's symbol and name, the name on the side given."""
    length = LETTER_WIDTH * len(text)
    half = LINE_HEIGHT / 2
    if side == "right":
        return x - SYMBOL_HALF, y - half, x + LABEL_GAP + length, y + half
    if side == "left":
        return x - LABEL_GAP - length, y - half, x + SYMBOL_HALF, y + half
    if side == "above":
        return x - length / 2, y - SYMBOL_HALF - LINE_HEIGHT, x + length / 2, y + SYMBOL_HALF
    return x - length / 2, y - SYMBOL_HALF, x + length / 2, y + SYMBOL_HALF + LINE_HEIGHT       # below


def overlaps(box, others):
    return any(box[0] < other[2] and other[0] < box[2] and box[1] < other[3] and other[1] < box[3] for other in others)


def place_labels(places, count, taken):
    """Up to count of the places (x, y, name, ...), each with the side its name goes, leaving out those whose names
    would cover one already placed. taken (the boxes covered so far) is added to."""
    placed = []
    for place in places:
        if len(placed) == count:
            break
        x, y, text = place[0], place[1], place[2]
        for side in ("right", "left", "above", "below"):
            box = box_of(x, y, text, side)
            if box[0] >= 0 and box[2] <= MAP_WIDTH and not overlaps(box, taken):
                placed.append([*place, side])
                taken.append(box)
                break
    return placed


def main():
    states, state_names, _ = shapes_of("state")
    project = lisp_maps.map_projection(list(states.values()))
    state_rings = {code: project(shape) for code, shape in states.items()}
    state_rings = {code: rings for code, rings in state_rings.items() if rings}

    every_point = np.vstack([ring for rings in state_rings.values() for ring in rings])
    (left, bottom), (right, top) = every_point.min(axis=0), every_point.max(axis=0)
    margin = MARGIN_SHARE * max(right - left, top - bottom)
    left, bottom, right, top = left - margin, bottom - margin, right + margin, top + margin
    scale = MAP_WIDTH / (right - left)

    def svg_path(rings):
        parts = []
        for ring in rings:
            points = ["%.1f,%.1f" % ((x - left) * scale, (top - y) * scale) for x, y in ring]
            parts.append("M" + "L".join(points) + "Z")
        return "".join(parts)

    def counties(year):
        shapes, names, areas = shapes_of("county", year)
        found, on_map = {}, {}
        for code, shape in shapes.items():
            rings = project(shape) if code[:2] in state_rings else None
            if rings:
                found[code] = {"d": svg_path(rings), "name": "%s, %s" % (names[code], state_names[code[:2]]),
                               "area": areas[code]}
                on_map[code] = rings
        return found, on_map

    current, current_rings = counties(None)
    centers = {code: lisp_maps.center_of(rings) for code, rings in current_rings.items()}
    retired = {}                    # counties that have since been replaced, such as Connecticut's
    for year in lisp_maps.RETIRED_COUNTIES_YEARS:
        found, rings = counties(year)
        for code, county in found.items():
            if code not in current and code not in retired:
                # today's counties of the same ground: those whose center is inside this one
                outlines = [matplotlib.path.Path(ring, closed=True) for ring in rings[code]]
                county["covers"] = [today for today, center in centers.items() if today[:2] == code[:2]
                                    and any(outline.contains_point(center) for outline in outlines)]
                retired[code] = county

    def on_drawing(lon, lat):
        """Where a point is in the drawing, or None if it is not in the United States."""
        shape = lisp_maps.Shape([np.array([[lon, lat]])])
        rings = project(shape)
        # only the states drawn in the same part of the map: a Mexican town would otherwise land in the Hawaii inset
        if not rings or not lisp_maps.is_on_map(rings[0][0], state_outlines.get(lisp_maps.place_region(shape), [])):
            return None
        x, y = rings[0][0]
        return round(float((x - left) * scale), 1), round(float((top - y) * scale), 1)

    state_outlines = {}             # by part of the map (contiguous, or an inset): each state's rings and the box around them
    for code, rings in state_rings.items():
        box = np.vstack(rings).min(axis=0), np.vstack(rings).max(axis=0)
        state_outlines.setdefault(lisp_maps.place_region(states[code]), []).append((rings, box))
    cities = [(*point, name) for name, lon, lat in lisp_maps.major_cities(lisp_maps.US_CODES, WHO)
              if (point := on_drawing(lon, lat))]
    cities = place_labels(cities, CITY_COUNT, [])
    # The airports' names keep clear of the cities' and of each other, so that both can be shown at once
    taken = [box_of(x, y, name, side) for x, y, name, side in cities]
    majors = [(*point, code, name) for code, name, lon, lat in airports() if (point := on_drawing(lon, lat))]
    airports_placed = place_labels(majors, len(majors), taken)      # (this adds them to taken, for the bases)
    placed_codes = {airport[2] for airport in airports_placed}
    airports_placed += [[*airport, None] for airport in majors if airport[2] not in placed_codes]   # symbol only

    def outlines_on_drawing(shape):
        """A shape's rings in the drawing's units, or None if it is not in the United States."""
        rings = project(shape) if lisp_maps.place_region(shape) in state_outlines else None
        if not rings:
            return None
        return [np.column_stack(((ring[:, 0] - left) * scale, (top - ring[:, 1]) * scale)) for ring in rings]

    def big_enough(ring):
        return abs(lisp_maps.ring_area(ring)) >= SMALLEST_PIECE

    def drawn_path(rings):
        """The SVG path of rings already in the drawing's units."""
        texts = []
        for ring in rings:
            points = list(dict.fromkeys("%.1f,%.1f" % (x, y) for x, y in ring))     # without repeats
            texts.append("M" + "L".join(points) + "Z")
        return "".join(texts)

    bases = []                      # (x, y, short name, full name)
    for name, shape in major_bases():
        rings = outlines_on_drawing(shape)
        if rings:
            x, y = lisp_maps.center_of(rings)
            bases.append((round(float(x), 1), round(float(y), 1), short_base_name(name), name))
    named = place_labels(bases, BASES_NAMED, taken)
    named_bases = {base[3] for base in named}
    bases = named + [[*base, None] for base in bases if base[3] not in named_bases]     # no side: not named on the map

    lands = []
    for name, shape in reservations():
        rings = [ring for ring in outlines_on_drawing(shape) or [] if big_enough(ring)]
        if rings:
            lands.append({"d": drawn_path(rings), "name": name})

    district_paths = []
    for shape in districts(state_rings):
        rings = [simplified(ring, CLOSEST_POINTS) for ring in outlines_on_drawing(shape) or [] if big_enough(ring)]
        if rings:
            district_paths.append(drawn_path(rings))

    result = {"width": MAP_WIDTH, "height": round((top - bottom) * scale, 1), "counties": current,
              "retired": retired, "states": [svg_path(rings) for rings in state_rings.values()],
              "cities": cities, "airports": airports_placed, "bases": bases, "reservations": lands,
              "districts": district_paths}
    with open(os.path.join(HERE, "public", "shapes.json"), "w") as f:
        json.dump(result, f, separators=(",", ":"))
    print("%d counties, %d retired counties, %d states, %d cities, %d of %d airports"
          % (len(current), len(retired), len(state_rings), len(cities), len(placed_codes), len(majors)))
    print("%d military bases (%d named), %d reservations" % (len(bases), len(named), len(lands)))
    print("%d congressional districts" % len(district_paths))


if __name__ == "__main__":
    main()
