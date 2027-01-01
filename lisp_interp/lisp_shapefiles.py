"""Shapefiles, for the Lisp interpreter: the format that most maps' outlines are published in, by cities, states, federal
agencies, and others. read-shapefile reads any of them into a table, a row for each place, road, or point:

  (read-shapefile "districts.zip")                        ; a file, zipped or not
  (read-shapefile "https://example.org/stations.zip")     ; a page on the web
  (shape-points shape)                                    ; the corners of one of its shapes, as lists of numbers

A shapefile is several files with one name, usually zipped together: .shp has the outlines, .dbf each one's codes and names,
.prj says what the outlines' numbers are, and .cpg how the names' letters are written. This module reads them itself. The maps
of them are in lisp_maps.py (plot-map) and lisp_map_layers.py (map-layer, clickable-map); census-shapes and world-shapes read
their files with this module too.

The numbers may be degrees of longitude and latitude, or meters or feet on a flat map: New York City's own files are in feet
east and north of a point in the ocean off New Jersey. Those are turned into degrees here, by undoing the projection that the
.prj file describes, so that layers from different places fit together. The formulas are from John Snyder, Map Projections: A
Working Manual (U.S. Geological Survey, 1987), for the ellipsoid; their numbers are his. A difference between two surveys'
idea of where longitude 0 and the equator are (a datum) is left alone: it is a meter or two between the usual two, NAD83 and
WGS84, and about a hundred meters for files from before 1983.
"""

import io
import math
import os
import re
import struct
import zipfile

import numpy as np

from lisp_core import LispError, LispString, LispVector, _brief, keyword_options, list_to_pairs
from lisp_tables import column_vector, make_table_value
import lisp_http

SHP_HEADER_LENGTH = 100         # bytes
SHP_TYPE_POSITION = 32          # where the header says what kind of shapes the file has
# The kinds of shape. Each has three numbers: those from 11 also have heights, and those from 21 a measure, which aren't read.
POINT_TYPES = (1, 11, 21)
LINE_TYPES = (3, 13, 23)
POLYGON_TYPES = (5, 15, 25)
MULTIPOINT_TYPES = (8, 18, 28)
WEB_CACHE_HOURS = 24            # how long a file from the web is kept before it is downloaded again
FURTHEST_DEGREE = 360           # a coordinate beyond this can't be degrees
ROUNDS = 15                     # of the formulas for a latitude that are solved by repeating them: each round is ~100 times closer


# ---------------------------------------------------------------------------
# The shapes
# ---------------------------------------------------------------------------

class Shape:
    """A place's outline: its rings, each a numpy array of (longitude,
    latitude) points -- the edge of each piece of it, and of any holes."""

    def __init__(self, rings):
        self.rings = rings

    def __str__(self):
        return "#<shape: %d ring%s>" % (len(self.rings), "" if len(self.rings) == 1 else "s")

    __repr__ = __str__


class WorldShape(Shape):
    """The outline of a place from world-shapes, with its country (Natural Earth's code), continent, and name, and
    the places of the level above that a map of it outlines: its country, or its country's states or provinces."""

    def __init__(self, rings, country, continent, name="", parents=()):
        Shape.__init__(self, rings)
        self.country = country
        self.continent = continent
        self.name = name
        self.parents = list(parents)


class LineShape(Shape):
    """A stretch of road, railroad, or river (its kind, for one from world-lines): its rings are the stretch's parts, which
    aren't closed."""

    def __init__(self, parts, kind=None):
        Shape.__init__(self, parts)
        self.kind = kind

    def __str__(self):
        return "#<line: %d part%s>" % (len(self.rings), "" if len(self.rings) == 1 else "s")

    __repr__ = __str__


class PointShape(Shape):
    """A point, or several that are one record: its one ring is the points."""

    def __str__(self):
        count = sum(len(ring) for ring in self.rings)
        return "#<point>" if count == 1 else "#<%d points>" % count

    __repr__ = __str__


# ---------------------------------------------------------------------------
# Reading the files
# ---------------------------------------------------------------------------

def read_shp(data, who):
    """The outlines in a .shp file's bytes: a list of each record's rings. The file is a header, then the records; each is its
    number and length (big-endian), then its shape (little-endian). A point is its type and x and y. For points that go together,
    the type is followed by the box around them, how many there are, and the points, as (x, y) pairs of doubles. For lines or a
    polygon, the box is followed by the number of parts and points, where each part starts, and the points."""
    outlines = []
    position = SHP_HEADER_LENGTH
    while position < len(data):
        _, words = struct.unpack(">ii", data[position:position + 8])     # number, length in 16-bit words
        content = data[position + 8:position + 8 + 2 * words]
        position += 8 + 2 * words
        shape_type = struct.unpack("<i", content[:4])[0]
        if shape_type == 0:                                   # a record without a shape
            outlines.append([])
        elif shape_type in POINT_TYPES:
            outlines.append([np.frombuffer(content, dtype="<f8", count=2, offset=4).reshape(1, 2)])
        elif shape_type in MULTIPOINT_TYPES:
            points = struct.unpack("<i", content[36:40])[0]
            outlines.append([np.frombuffer(content, dtype="<f8", count=2 * points, offset=40).reshape(points, 2)])
        elif shape_type in LINE_TYPES + POLYGON_TYPES:
            parts, points = struct.unpack("<ii", content[36:44])
            starts = list(struct.unpack("<%di" % parts, content[44:44 + 4 * parts]))
            xy = np.frombuffer(content, dtype="<f8", count=2 * points, offset=44 + 4 * parts).reshape(points, 2)
            outlines.append([xy[start:end] for start, end in zip(starts, starts[1:] + [points])])
        else:
            raise LispError("%s: the file has shapes of type %d, not points, lines, or polygons" % (who, shape_type))
    return outlines


def shape_class(data):
    """The class for the shapes in a .shp file's bytes, from what its header says they are."""
    kind = struct.unpack("<i", data[SHP_TYPE_POSITION:SHP_TYPE_POSITION + 4])[0]
    if kind in POINT_TYPES + MULTIPOINT_TYPES:
        return PointShape
    return LineShape if kind in LINE_TYPES else Shape


def dbf_value(text, kind):
    """A .dbf field's value: a number for a numeric field (None if it's blank), a date as YYYY-MM-DD, which column_vector makes
    dates of (None if it's blank), and text for anything else."""
    if kind in "NF":
        if not text or text.startswith("*"):        # (stars: a number too wide for the field)
            return None
        number = float(text)
        return int(number) if number.is_integer() and "." not in text else number
    if kind == "D":
        return LispString("%s-%s-%s" % (text[:4], text[4:6], text[6:])) if text.strip("0") else None
    return LispString(text)


def read_dbf(data, encoding):
    """The records of a .dbf (dBase) file's bytes: the field names, and a
    row of values for each record. The header says how many records there
    are and how long; then come the fields' descriptions, 32 bytes each,
    ending with a 0x0D byte; then the records, each a deleted-or-not byte
    and then each field's text, in its fixed width."""
    count, header_length, record_length = struct.unpack("<IHH", data[4:12])
    fields = []                                 # (name, kind, width)
    position = 32
    while data[position] != 0x0D:
        name = data[position:position + 11].split(b"\0")[0].decode(encoding, errors="replace")
        fields.append((name, chr(data[position + 11]), data[position + 16]))
        position += 32
    rows = []
    for i in range(count):
        record = data[header_length + i * record_length:header_length + (i + 1) * record_length]
        offset, row = 1, []
        for name, kind, width in fields:
            text = record[offset:offset + width].decode(encoding, errors="replace").strip(" \0")
            row.append(dbf_value(text, kind))
            offset += width
        rows.append(row)
    return [name for name, _, _ in fields], rows


def text_encoding(cpg):
    """The name Python has for the encoding that a .cpg file's bytes (or None) name."""
    name = cpg.decode("ascii", errors="replace").strip() if cpg else "latin-1"
    if name.upper() == "ISO 88591":                 # (what the Census's older files call it)
        return "latin-1"
    if name.isdigit():                              # (a Windows code page, such as 1252)
        name = "cp" + name
    try:
        "".encode(name)
    except LookupError:
        return "latin-1"
    return name


def shapefile_table(files, who):
    """What the files of one shapefile hold: its field names, a row of values for each record, and each one's shape, in degrees.
    files: the bytes of each, by its ending (".shp", ".dbf", and, where there are ones, ".prj" and ".cpg")."""
    names, rows = read_dbf(files[".dbf"], text_encoding(files.get(".cpg")))
    outlines = read_shp(files[".shp"], who)
    if len(outlines) != len(rows):
        raise LispError("%s: the shapefile has %d outlines but %d records" % (who, len(outlines), len(rows)))
    kind = shape_class(files[".shp"])
    return names, rows, [kind(rings) for rings in in_degrees(outlines, files.get(".prj"), who)]


def files_in_zip(archive, name):
    """The files of the shapefile called name, a path without its ending, in a zip archive: bytes by ending."""
    return {os.path.splitext(member)[1].lower(): archive.read(member) for member in archive.namelist()
            if os.path.splitext(member)[0] == name}


def shapefiles_in_zip(archive):
    """The names, without their endings, of the shapefiles in a zip archive (a Mac adds files of its own to one, in __MACOSX)."""
    members = [member for member in archive.namelist() if not member.startswith("__MACOSX")]
    endings = {}
    for member in members:
        name, ending = os.path.splitext(member)
        endings.setdefault(name, set()).add(ending.lower())
    return [name for name, found in endings.items() if {".shp", ".dbf"} <= found]


def open_zip(data, who, problem):
    """A zip archive, from its bytes. problem: what to say if it isn't one."""
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise LispError("%s: %s" % (who, problem))


def read_shapefile(data, who, path="the file"):
    """The first shapefile in the bytes of a zip file (kept at path): its field names, a row of values for each place, and each
    place's shape."""
    archive = open_zip(data, who, "%s isn't a zip file -- delete it, and it will be downloaded again" % path)
    found = shapefiles_in_zip(archive)
    if not found:
        raise LispError("%s: the zip file has no shapefile (.shp and .dbf) in it" % who)
    return shapefile_table(files_in_zip(archive, found[0]), who)


# ---------------------------------------------------------------------------
# What the numbers are: the .prj file
# ---------------------------------------------------------------------------

def parse_description(text, who):
    """A .prj file's text as nested lists. It is written as NAME["text", number, NAME[...], ...], which gives
    ["NAME", "text", number, ["NAME", ...], ...]."""
    tokens = re.findall(r'"[^"]*"|[\[\](),]|[^\s\[\](),"]+', text)
    position = 0

    def item():
        nonlocal position
        token = tokens[position]
        position += 1
        if token.startswith('"'):
            return token[1:-1]
        if position < len(tokens) and tokens[position] in "[(":
            found = [token]
            while tokens[position] not in "])":             # at the opening bracket, or a comma
                position += 1
                found.append(item())
            position += 1
            return found
        try:
            return float(token)
        except ValueError:
            return token                                    # (a word, such as EAST)
    try:
        return item()
    except IndexError:
        raise LispError("%s: the .prj file, which says what the coordinates are, can't be read: %s" % (who, text[:80]))


def parts_called(description, name):
    """The parts [name, ...] of a description, at any depth."""
    found = []
    for part in description:
        if isinstance(part, list):
            found += ([part] if str(part[0]).upper() == name else []) + parts_called(part, name)
    return found


def in_degrees(outlines, prj, who):
    """The outlines, each a list of rings, with their points as longitude and latitude. prj: the bytes of the .prj file, or
    None, and then the points must be degrees already."""
    points = [ring for rings in outlines for ring in rings if len(ring)]
    if not points:
        return outlines
    if prj is None or not prj.strip():
        if max(np.abs(ring).max() for ring in points) > FURTHEST_DEGREE:
            raise LispError("%s: the coordinates aren't degrees, and there is no .prj file to say what they are" % who)
        return outlines
    description = parse_description(prj.decode("utf-8", errors="replace").lstrip("\ufeff"), who)
    if str(description[0]).upper() == "GEOGCS":             # longitude and latitude
        return outlines
    to_degrees = inverse_projection(description, who)
    return [[np.column_stack(to_degrees(ring[:, 0], ring[:, 1])) for ring in rings] for rings in outlines]


def inverse_projection(description, who):
    """The function that undoes the projection a .prj file describes: arrays of x and y -> longitudes and latitudes."""
    projections = parts_called(description, "PROJECTION")
    spheroids = parts_called(description, "SPHEROID")
    if str(description[0]).upper() != "PROJCS" or not projections or not spheroids:
        raise LispError("%s: the .prj file describes a %s, which isn't one of the kinds this reads" % (who, description[0]))
    name = str(projections[0][1])
    parameters = {str(part[1]).lower(): part[2] for part in parts_called(description, "PARAMETER")}
    # a PROJCS's own unit, of x and y, is beside its parts; that of its angles is inside its GEOGCS
    unit = next((part[2] for part in description if isinstance(part, list) and str(part[0]).upper() == "UNIT"), 1.0)
    radius, inverse_flattening = spheroids[0][2], spheroids[0][3]
    flattening = 1 / inverse_flattening if inverse_flattening else 0.0

    key = name.lower()
    if "pseudo" in str(description[1]).lower() or "auxiliary_sphere" in key:        # the web's maps: on a sphere
        kind, flattening = "mercator", 0.0
    else:
        kind = PROJECTION_NAMES.get(key)
    if kind is None:
        raise LispError("%s: the file's coordinates are in the projection %s, which this can't undo (it can: %s). Ask for the "
                        "file in longitude and latitude (WGS 84), which most publishers and mapping programs offer"
                        % (who, name, ", ".join(sorted(PROJECTION_NAMES))))
    undo = INVERSES[kind](radius, math.sqrt(flattening * (2 - flattening)), parameters)
    false_east, false_north = parameters.get("false_easting", 0.0), parameters.get("false_northing", 0.0)
    primes = parts_called(description, "PRIMEM")
    prime_meridian = primes[0][2] if primes else 0.0        # where longitude 0 is: Greenwich, but on a few old maps

    def to_degrees(x, y):
        longitude, latitude = undo((x - false_east) * unit, (y - false_north) * unit)
        return np.degrees(longitude) + prime_meridian, np.degrees(latitude)
    return to_degrees


# ---------------------------------------------------------------------------
# Undoing a projection
# ---------------------------------------------------------------------------
#
# Each function here takes the earth's radius at the equator (a, in meters), its eccentricity (e), and the .prj file's parameters,
# and returns a function from x and y, in meters, to longitude and latitude, in radians.

def angle(parameters, *names):
    """The first of these parameters that there is, in radians; 0 if there is none."""
    return math.radians(next((parameters[name] for name in names if name in parameters), 0.0))


def central_meridian(parameters):
    return angle(parameters, "central_meridian", "longitude_of_center", "longitude_of_origin")


def origin_latitude(parameters):
    return angle(parameters, "latitude_of_origin", "latitude_of_center")


def conformal_t(latitude, e):
    """Snyder's t (equation 15-9): how a conformal map measures the distance from the pole."""
    sine = e * np.sin(latitude)
    return np.tan(math.pi / 4 - latitude / 2) / ((1 - sine) / (1 + sine)) ** (e / 2)


def latitude_from_t(t, e):
    """The latitude whose conformal_t is t (equation 7-9, repeated)."""
    latitude = math.pi / 2 - 2 * np.arctan(t)
    for _ in range(ROUNDS):
        sine = e * np.sin(latitude)
        latitude = math.pi / 2 - 2 * np.arctan(t * ((1 - sine) / (1 + sine)) ** (e / 2))
    return latitude


def parallel_radius(latitude, e):
    """Snyder's m (equation 14-15): the radius of a circle of latitude, of the equator's."""
    return math.cos(latitude) / math.sqrt(1 - (e * math.sin(latitude)) ** 2)


def undo_lambert_conformal(a, e, parameters):
    """The Lambert conformal conic projection (equations 15-1 to 15-11), of the State Plane zones that are wide."""
    origin, scale = origin_latitude(parameters), parameters.get("scale_factor", 1.0)
    parallel_1 = angle(parameters, "standard_parallel_1", "latitude_of_origin")
    parallel_2 = angle(parameters, "standard_parallel_2", "standard_parallel_1", "latitude_of_origin")
    m1, t1 = parallel_radius(parallel_1, e), conformal_t(parallel_1, e)
    if abs(parallel_1 - parallel_2) < 1e-10:
        n = math.sin(parallel_1)
    else:
        n = math.log(m1 / parallel_radius(parallel_2, e)) / math.log(t1 / conformal_t(parallel_2, e))
    size = a * scale * m1 / (n * t1 ** n)                   # (Snyder's a F)
    origin_distance = size * conformal_t(origin, e) ** n
    meridian = central_meridian(parameters)
    sign = math.copysign(1, n)

    def undo(x, y):
        from_apex = origin_distance - y
        distance = sign * np.hypot(x, from_apex)
        latitude = latitude_from_t((distance / size) ** (1 / n), e)
        return meridian + np.arctan2(sign * x, sign * from_apex) / n, latitude
    return undo


def undo_albers(a, e, parameters):
    """The Albers equal-area conic projection (equations 14-1 to 14-21), of many maps of the whole country."""
    def equal_area_q(latitude):                             # (equation 3-12)
        sine = np.sin(latitude)
        if e == 0:
            return 2 * sine
        return (1 - e ** 2) * (sine / (1 - (e * sine) ** 2) - np.log((1 - e * sine) / (1 + e * sine)) / (2 * e))
    parallel_1 = angle(parameters, "standard_parallel_1")
    parallel_2 = angle(parameters, "standard_parallel_2", "standard_parallel_1")
    m1, m2 = parallel_radius(parallel_1, e), parallel_radius(parallel_2, e)
    q1 = equal_area_q(parallel_1)
    if abs(parallel_1 - parallel_2) < 1e-10:
        n = math.sin(parallel_1)
    else:
        n = (m1 ** 2 - m2 ** 2) / (equal_area_q(parallel_2) - q1)
    c = m1 ** 2 + n * q1
    origin_distance = a * math.sqrt(c - n * equal_area_q(origin_latitude(parameters))) / n
    meridian = central_meridian(parameters)
    sign = math.copysign(1, n)

    def undo(x, y):
        from_apex = origin_distance - y
        q = (c - (x ** 2 + from_apex ** 2) * n ** 2 / a ** 2) / n
        latitude = np.arcsin(np.clip(q / 2, -1, 1))
        for _ in range(ROUNDS):                             # (equation 3-16)
            sine = np.sin(latitude)
            latitude = latitude + ((1 - (e * sine) ** 2) ** 2 / (2 * np.maximum(np.cos(latitude), 1e-12))
                                   * (q - equal_area_q(latitude)) / (1 - e ** 2))
        return meridian + np.arctan2(sign * x, sign * from_apex) / n, latitude
    return undo


def undo_transverse_mercator(a, e, parameters):
    """The transverse Mercator projection (equations 8-12 to 8-25), of UTM and of the State Plane zones that are tall."""
    e2 = e ** 2
    second = e2 / (1 - e2)                                  # (Snyder's e' squared)
    scale = parameters.get("scale_factor", 1.0)
    meridian = central_meridian(parameters)

    def distance_from_equator(latitude):                    # (equation 3-21)
        return a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * latitude
                    - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * latitude)
                    + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * latitude)
                    - 35 * e2 ** 3 / 3072 * math.sin(6 * latitude))
    origin_distance = distance_from_equator(origin_latitude(parameters))

    def undo(x, y):
        # the latitude on the central meridian that has the same y (equations 3-24 and 3-26)
        mu = (origin_distance + y / scale) / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
        e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
        foot = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * np.sin(2 * mu)
                + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * np.sin(4 * mu)
                + 151 * e1 ** 3 / 96 * np.sin(6 * mu) + 1097 * e1 ** 4 / 512 * np.sin(8 * mu))
        sine, cosine, tangent = np.sin(foot), np.cos(foot), np.tan(foot)
        c, t = second * cosine ** 2, tangent ** 2
        across = a / np.sqrt(1 - e2 * sine ** 2)            # the earth's radius of curvature, east and west (N1)
        along = a * (1 - e2) / (1 - e2 * sine ** 2) ** 1.5  # and north and south (R1)
        d = x / (across * scale)
        latitude = foot - across * tangent / along * (
            d ** 2 / 2 - (5 + 3 * t + 10 * c - 4 * c ** 2 - 9 * second) * d ** 4 / 24
            + (61 + 90 * t + 298 * c + 45 * t ** 2 - 252 * second - 3 * c ** 2) * d ** 6 / 720)
        longitude = meridian + (
            d - (1 + 2 * t + c) * d ** 3 / 6
            + (5 - 2 * c + 28 * t - 3 * c ** 2 + 8 * second + 24 * t ** 2) * d ** 5 / 120) / cosine
        return longitude, latitude
    return undo


def undo_mercator(a, e, parameters):
    """The Mercator projection (equations 7-1 to 7-12), of nautical charts, and, on a sphere, of the web's maps."""
    meridian = central_meridian(parameters)
    size = a * parameters.get("scale_factor", 1.0) * parallel_radius(angle(parameters, "standard_parallel_1"), e)

    def undo(x, y):
        return meridian + x / size, latitude_from_t(np.exp(-y / size), e)
    return undo


INVERSES = {"lambert conformal": undo_lambert_conformal, "albers": undo_albers,
            "transverse mercator": undo_transverse_mercator, "mercator": undo_mercator}
# What .prj files call each projection
PROJECTION_NAMES = {"lambert_conformal_conic": "lambert conformal", "lambert_conformal_conic_1sp": "lambert conformal",
                    "lambert_conformal_conic_2sp": "lambert conformal",
                    "albers": "albers", "albers_conic_equal_area": "albers",
                    "transverse_mercator": "transverse mercator", "gauss_kruger": "transverse mercator",
                    "mercator": "mercator", "mercator_1sp": "mercator", "mercator_2sp": "mercator"}


# ---------------------------------------------------------------------------
# read-shapefile
# ---------------------------------------------------------------------------

def files_beside(path):
    """The files of an unzipped shapefile, whose .shp file is at path: bytes by ending."""
    directory, name = os.path.split(os.path.abspath(path))
    files = {}
    for member in os.listdir(directory):
        if os.path.splitext(member)[0] == os.path.splitext(name)[0]:
            ending = os.path.splitext(member)[1].lower()
            if ending in (".shp", ".dbf", ".prj", ".cpg"):
                with open(os.path.join(directory, member), "rb") as f:
                    files[ending] = f.read()
    return files


def chosen_shapefile(found, name, source, who):
    """Which of the shapefiles found in a zip file to read: the one called name, or the only one there is."""
    if not found:
        raise LispError("%s: %s has no shapefile (.shp and .dbf) in it" % (who, source))
    called = {os.path.basename(one): one for one in found}
    if name is not None:
        if str(name) not in called:
            raise LispError("%s: %s has no shapefile called %s; it has %s" % (who, source, name, ", ".join(sorted(called))))
        return called[str(name)]
    if len(found) > 1:
        raise LispError("%s: %s has several shapefiles: say which with :name -- %s" % (who, source, ", ".join(sorted(called))))
    return found[0]


def read_shapefile_builtin(source, *options):
    """(read-shapefile source [:name n :cache-hours h]) -- any shapefile, as a table: a row for each place, line, or point, with
    the file's own columns, and a shape column that plot-map and map-layer draw. source is a file -- a .zip, or a .shp with its
    .dbf beside it -- or a web address of a .zip. :name picks one of several in a zip file. A file from the web is kept for
    :cache-hours (24) before it is downloaded again. Coordinates in a projection, such as State Plane feet, are turned into
    longitude and latitude."""
    who = "read-shapefile"
    options = keyword_options(options, ["name", "cache-hours"], who)
    if not isinstance(source, str):
        raise LispError("%s: expected a file's name or a web address, a string" % who)
    source = str(source)
    if not source.startswith(("http://", "https://")) and source.lower().endswith(".shp"):
        try:
            files = files_beside(os.path.expanduser(source))
        except OSError as e:
            raise LispError("%s: can't read %s: %s" % (who, source, e.strerror))
        missing = [ending for ending in (".shp", ".dbf") if ending not in files]
        if missing:
            raise LispError("%s: there is no %s file for %s" % (who, " or ".join(missing), source))
    else:
        if source.startswith(("http://", "https://")):
            data = lisp_http.download(source, options.get("cache-hours", WEB_CACHE_HOURS), None, who)
        else:
            try:
                with open(os.path.expanduser(source), "rb") as f:
                    data = f.read()
            except OSError as e:
                raise LispError("%s: can't read %s: %s" % (who, source, e.strerror))
        archive = open_zip(data, who, "%s isn't a zip file or a .shp file" % source)
        files = files_in_zip(archive, chosen_shapefile(shapefiles_in_zip(archive), options.get("name"), source, who))
    names, rows, shapes = shapefile_table(files, who)
    columns = [(name, column_vector([row[j] for row in rows])) for j, name in enumerate(names)]
    return make_table_value(columns + [("shape", LispVector(shapes))])


def shape_points(shape):
    """(shape-points shape) -- every corner of a shape, from the shape column of read-shapefile, census-shapes, world-shapes, or
    world-lines: a list of its rings, each a list of points, (longitude latitude). A ring of a place ends with the point that it
    starts with. The outside edge of each piece goes clockwise, and that of a hole counterclockwise, as shapefiles have them. A
    line has a list for each of its parts, and a point is one list of one point."""
    if not isinstance(shape, Shape):
        raise LispError("shape-points: expected a shape, from a table's shape column, not %s" % _brief(shape))
    return list_to_pairs([list_to_pairs([list_to_pairs(point) for point in ring.tolist()]) for ring in shape.rings])


BUILTINS = {
    "read-shapefile": read_shapefile_builtin,
    "shape-points": shape_points,
}
