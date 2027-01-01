"""Maps of several layers, and maps to click: read-shapefile (lisp_shapefiles.py), which reads any shapefile and undoes its
projection, and map-layer, plot-map-layers, clickable-map and clickable-map-set! (lisp_map_layers.py). The shapefiles are made up
here. A click is made as the script in the page makes it: by typing the place's name, and the time, in the hidden text box."""

import struct
import unittest
import xml.dom.minidom
import zipfile

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_jupyter
import lisp_map_classes
import lisp_map_layers
import lisp_map_zoom
import lisp_maps
import lisp_plot_chart
import lisp_shapefiles

try:
    import ipywidgets
except ImportError:
    ipywidgets = None

POINT, LINE, POLYGON, MULTIPOINT = 1, 3, 5, 8
POLYGON_WITH_HEIGHTS = 15

DEGREES_PRJ = ('GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],PRIMEM["Greenwich",0.0],'
               'UNIT["Degree",0.0174532925199433]]')


def projected_prj(projection, unit="Meter", unit_size=1.0, name="A map", spheroid=(6378206.4, 294.978698214), **parameters):
    """A .prj file's text for a projection. The spheroid, unless given, is Clarke's of 1866, which Snyder's examples use."""
    listed = ",".join('PARAMETER["%s",%r]' % item for item in parameters.items())
    return ('PROJCS["%s",GEOGCS["GCS",DATUM["D",SPHEROID["S",%r,%r]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],'
            'PROJECTION["%s"],%s,UNIT["%s",%r]]' % (name, *spheroid, projection, listed, unit, unit_size))


def shape_bytes(kind, rings):
    """One record of a .shp file: its rings (or parts of a line, or one list of points), lists of (x, y)."""
    points = [point for ring in rings for point in ring]
    if not points:
        return struct.pack("<i", 0)
    pairs = b"".join(struct.pack("<2d", *point) for point in points)
    if kind == POINT:
        return struct.pack("<i", kind) + pairs
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    box = struct.pack("<i4d", kind, min(xs), min(ys), max(xs), max(ys))
    if kind == MULTIPOINT:
        return box + struct.pack("<i", len(points)) + pairs
    starts = [sum(len(ring) for ring in rings[:i]) for i in range(len(rings))]
    record = box + struct.pack("<2i", len(rings), len(points)) + struct.pack("<%di" % len(rings), *starts) + pairs
    if kind == POLYGON_WITH_HEIGHTS:
        record += struct.pack("<2d", 0, 9) + struct.pack("<%dd" % len(points), *[5.0] * len(points))
    return record


def shapefile(kind, records, fields, prj=DEGREES_PRJ, encoding="utf-8"):
    """The files of a made-up shapefile, by ending. records are (rings, values); fields are (name, kind, width)."""
    shapes = [shape_bytes(kind, rings) for rings, _ in records]
    body = b"".join(struct.pack(">2i", i + 1, len(one) // 2) + one for i, one in enumerate(shapes))
    shp = struct.pack(">7i", 9994, 0, 0, 0, 0, 0, (100 + len(body)) // 2) + struct.pack("<2i8d", 1000, kind, *[0.0] * 8) + body
    dbf = struct.pack("<4BIHH20x", 3, 126, 1, 1, len(records), 33 + 32 * len(fields), 1 + sum(width for _, _, width in fields))
    for name, field_kind, width in fields:
        dbf += struct.pack("<11sc4xBB14x", name.encode(), field_kind.encode(), width, 0)
    dbf += b"\r"
    for _, values in records:
        dbf += b" " + b"".join(str(value).encode(encoding).ljust(width) for value, (_, _, width) in zip(values, fields))
    files = {".shp": shp, ".dbf": dbf, ".cpg": encoding.upper().encode()}
    if prj:
        files[".prj"] = prj.encode()
    return files


def zipped(**shapefiles):
    """The bytes of a zip file of shapefiles, by name, with the files that a Mac adds to one."""
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        for name, files in shapefiles.items():
            for ending, data in files.items():
                z.writestr("folder/" + name + ending, data)
                z.writestr("__MACOSX/folder/._" + name + ending, b"not a shapefile")
    return archive.getvalue()


def square(x, y, size=1.0):
    return [(x, y), (x, y + size), (x + size, y + size), (x + size, y), (x, y)]


NAME_FIELD = [("NAME", "C", 20)]


class ShapefileTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.specs = []
        self.env = lisp_builtins.make_global_env(output=self.out.append, plot=self.specs.append)

    def write(self, name, data):
        path = os.path.join(self.folder, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def define(self, name, kind, records, fields=NAME_FIELD, **options):
        """Defines name as the table that read-shapefile makes of these records."""
        self.run_lisp('(define %s (read-shapefile "%s"))'
                      % (name, self.write(name + ".zip", zipped(one=shapefile(kind, records, fields, **options)))))


class TestReadShapefile(ShapefileTestCase):

    def first_point(self, name):
        """The longitude and latitude of the first point of the first row's shape."""
        return self.run_lisp('(row-ref (table-row %s 0) "shape")' % name).rings[0][0].tolist()

    def test_places_lines_and_points(self):
        self.define("places", POLYGON, [([square(1, 2), square(1.2, 2.2, 0.1)], ["a"]), ([], ["nowhere"])])
        self.define("heights", POLYGON_WITH_HEIGHTS, [([square(1, 2)], ["a"])])
        self.define("roads", LINE, [([[(0, 0), (1, 1)], [(2, 2), (3, 3)]], ["a"])])
        self.define("wells", POINT, [([[(5, 6)]], ["a"]), ([[(7, 8)]], ["b"])])
        self.define("groups", MULTIPOINT, [([[(5, 6), (7, 8)]], ["a"])])
        for name, text in (("places", "#(#<shape: 2 rings> #<shape: 0 rings>)"), ("heights", "#(#<shape: 1 ring>)"),
                           ("roads", "#(#<line: 2 parts>)"), ("wells", "#(#<point> #<point>)"), ("groups", "#(#<2 points>)")):
            self.assertShows('(table-column %s "shape")' % name, text)
        self.assertEqual(self.first_point("heights"), [1, 2])
        self.assertEqual(self.first_point("wells"), [5, 6])

        def points(name):
            return '(shape-points (row-ref (table-row %s 0) "shape"))' % name
        self.assertShows("(car %s)" % points("places"), "((1.0 2.0) (1.0 3.0) (2.0 3.0) (2.0 2.0) (1.0 2.0))")
        self.assertShows("(map length %s)" % points("places"), "(5 5)")
        self.assertShows('(shape-points (row-ref (table-row places 1) "shape"))', "()")
        self.assertShows(points("roads"), "(((0.0 0.0) (1.0 1.0)) ((2.0 2.0) (3.0 3.0)))")
        self.assertShows(points("wells"), "(((5.0 6.0)))")
        self.assertShows(points("groups"), "(((5.0 6.0) (7.0 8.0)))")
        self.assertLispError("(shape-points places)", "shape-points: expected a shape, from a table's shape column, not")

    def test_columns(self):
        fields = [("NAME", "C", 12), ("POP2020", "N", 8), ("BUILT", "D", 8)]
        self.define("t", POINT, [([[(0, 0)]], ["Köln", 5, "20240229"]), ([[(0, 0)]], ["b", "", ""])], fields)
        self.assertShows("(table-column-names t)", '("NAME" "POP2020" "BUILT" "shape")')        # (its own names, as they are)
        self.assertShows('(table-row t 0)', '#S(row :NAME "Köln" :POP2020 5.0 :BUILT 2024-02-29 :shape #<point>)')
        self.assertShows('(row-ref (table-row t 1) "BUILT")', "()")
        self.define("old", POINT, [([[(0, 0)]], ["Köln"])], encoding="cp1252")
        self.assertShows('(row-ref (table-row old 0) "NAME")', '"Köln"')

    def test_one_that_is_not_zipped(self):
        for ending, data in shapefile(POINT, [([[(3, 4)]], ["a"])], NAME_FIELD).items():
            self.write("wells" + ending.upper(), data)
        self.run_lisp('(define t (read-shapefile "%s"))' % os.path.join(self.folder, "wells.SHP"))
        self.assertEqual(self.first_point("t"), [3, 4])
        os.remove(os.path.join(self.folder, "wells.DBF"))
        self.assertLispError('(read-shapefile "%s")' % os.path.join(self.folder, "wells.SHP"), "there is no .dbf file for")

    def test_several_in_a_zip_file(self):
        one = shapefile(POINT, [([[(1, 1)]], ["a"])], NAME_FIELD)
        two = shapefile(POINT, [([[(2, 2)]], ["a"])], NAME_FIELD)
        path = self.write("both.zip", zipped(east=one, west=two))
        self.run_lisp('(define t (read-shapefile "%s" :name "west"))' % path)
        self.assertEqual(self.first_point("t"), [2, 2])
        self.assertLispError('(read-shapefile "%s")' % path, "has several shapefiles: say which with :name -- east, west")
        self.assertLispError('(read-shapefile "%s" :name "north")' % path, "has no shapefile called north; it has east, west")

    def test_one_on_the_web(self):
        asked = []

        def fake_download(url, cache_hours, headers, who):
            asked.append((url, cache_hours))
            return zipped(one=shapefile(POINT, [([[(1, 1)]], ["a"])], NAME_FIELD))
        with mock.patch.object(lisp_http, "download", fake_download):
            self.run_lisp('(read-shapefile "https://example.org/a?format=shp")')
            self.run_lisp('(read-shapefile "https://example.org/a.zip" :cache-hours 1)')
        self.assertEqual(asked, [("https://example.org/a?format=shp", 24), ("https://example.org/a.zip", 1)])

    def test_files_that_are_not_shapefiles(self):
        self.assertLispError('(read-shapefile "%s")' % self.write("a.zip", b"hello"), "a.zip isn't a zip file or a .shp file")
        self.assertLispError('(read-shapefile "%s")' % self.write("b.zip", zipped()), "has no shapefile (.shp and .dbf) in it")
        self.assertLispError('(read-shapefile "/nowhere/a.zip")', "can't read /nowhere/a.zip: No such file")
        self.assertLispError('(read-shapefile "/nowhere/a.shp")', "can't read /nowhere/a.shp: No such file")
        self.assertLispError("(read-shapefile 5)", "expected a file's name or a web address")

    def test_projections_are_undone(self):
        """The numerical examples of Snyder's Map Projections: A Working Manual, pages 266 to 296, which he gives to 0.1 meter:
        a millionth of a degree."""
        conic = dict(Standard_Parallel_1=33.0, Standard_Parallel_2=45.0, Latitude_Of_Origin=23.0, Central_Meridian=-96.0)
        cases = [
            ("Lambert_Conformal_Conic", conic, (1894410.9, 1564649.5), (-75, 35)),
            ("Albers", dict(conic, Standard_Parallel_1=29.5, Standard_Parallel_2=45.5), (1885472.7, 1535925.0), (-75, 35)),
            ("Transverse_Mercator", dict(Central_Meridian=-75.0, Latitude_Of_Origin=0.0, Scale_Factor=0.9996), (127106.5, 4484124.4),
             (-73.5, 40.5)),
            ("Mercator", dict(Central_Meridian=-180.0, Standard_Parallel_1=0.0), (11688673.7, 4139145.6), (-75, 35))]
        for projection, parameters, point, expected in cases:
            with self.subTest(projection):
                moved = (point[0] + 500000, point[1] + 1000)
                prj = projected_prj(projection, False_Easting=500000.0, False_Northing=1000.0, **parameters)
                self.define("t", POINT, [([[moved]], ["a"])], prj=prj)
                np.testing.assert_allclose(self.first_point("t"), expected, atol=2e-6)

    def test_feet_and_the_webs_projection(self):
        foot = 0.3048006096012192
        prj = projected_prj("Transverse_Mercator", "Foot_US", foot, Central_Meridian=-75.0, Latitude_Of_Origin=0.0,
                            Scale_Factor=0.9996, False_Easting=0.0, False_Northing=0.0)
        self.define("t", POINT, [([[(127106.5 / foot, 4484124.4 / foot)]], ["a"])], prj=prj)
        np.testing.assert_allclose(self.first_point("t"), (-73.5, 40.5), atol=2e-6)
        # the web's: a sphere, whatever the .prj file says the earth is; x = R * longitude, y = R * ln tan(45 + latitude / 2)
        radius = 6378137.0
        point = (radius * math.radians(-74), radius * math.log(math.tan(math.radians(45 + 41 / 2))))
        for projection, name in (("Mercator_Auxiliary_Sphere", "WGS_1984_Web_Mercator_Auxiliary_Sphere"),
                                 ("Mercator_1SP", "WGS 84 / Pseudo-Mercator")):
            self.define("t", POINT, [([[point]], ["a"])], prj=projected_prj(projection, name=name, spheroid=(radius, 298.257223563)))
            np.testing.assert_allclose(self.first_point("t"), (-74, 41), atol=1e-9)

    def test_coordinates_that_cannot_be_understood(self):
        records = [([[(900000, 200000)]], ["a"])]
        for prj, message in ((None, "the coordinates aren't degrees, and there is no .prj file to say what they are"),
                             (projected_prj("Stereographic"), "are in the projection Stereographic, which this can't undo"),
                             ('PROJCS["A map",GEOGCS[', "the .prj file, which says what the coordinates are, can't be read")):
            path = self.write("t.zip", zipped(one=shapefile(POINT, records, NAME_FIELD, prj=prj)))
            self.assertLispError('(read-shapefile "%s")' % path, message)
        self.define("t", POINT, [([[(-74, 41)]], ["a"])], prj=None)         # degrees, as it seems
        self.assertEqual(self.first_point("t"), [-74, 41])

    def test_plot_map_draws_the_places_of_any_shapefile(self):
        fields = [("NAME", "C", 20), ("people", "N", 8)]
        self.define("lands", POLYGON, [([square(-2, 48, 3)], ["west", 5]), ([square(1, 48, 3)], ["east", 7])], fields)
        self.run_lisp('(plot-map lands :fill "people" :names #t)')
        spec = self.specs[-1]
        self.assertEqual(spec["fill"]["values"], [5, 7])
        left, right, bottom, top = spec["extent"]                           # (they are either side of longitude 0)
        self.assertLess(right - left, 500)
        self.assertLispError('(plot-map lands :data lands :fill "people")', "the places have no GEOID column for :data to match")
        self.assertLispError('(plot-map lands :color-by "population")', "a statistic needs the places' codes")
        self.define("roads", LINE, [([[(-2, 48), (4, 51)]], ["a road"])])
        self.assertLispError("(plot-map roads)", "must be places with outlines, not lines or points: map-layer draws those")
        self.run_lisp("(plot-map lands :lines roads)")
        self.assertEqual(len(self.specs[-1]["lines"]), 1)


@unittest.skipUnless(lisp_charts.MATPLOTLIB_AVAILABLE, "matplotlib is needed")
class LayerTestCase(ShapefileTestCase):

    def setUp(self):
        super().setUp()
        fields = [("NAME", "C", 20), ("people", "N", 8)]
        self.define("towns", POLYGON, [([square(-75, 42)], ["Alba", 10]), ([square(-74, 42)], ["Bree & Co", 40]),
                                       ([square(-73, 42)], ["Cork", ""])], fields)
        self.define("roads", LINE, [([[(-75, 42.5), (-72, 42.5)]], ["Main"]), ([[(-74.5, 42), (-74.5, 43)], [(-73.5, 42), (-73.5, 43)]],
                                                                             ["Side"])])
        self.define("wells", POINT, [([[(-74.5, 42.2)]], ["deep", 4]), ([[(-73.5, 42.8)]], ["dry", 0]), ([[(-72.5, 42.8)]], ["new", 1])],
                    fields)
        self.define("abroad", POINT, [([[(100.0, -40.0)]], ["far"])])

    def spec(self, source):
        self.run_lisp("(plot-map-layers %s)" % source)
        return self.specs[-1]

    def draw(self, spec):
        """Draws the spec, to see that it can be; returns matplotlib's axes."""
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
        figure = Figure(figsize=(6, 4))
        FigureCanvasAgg(figure)
        axes = figure.add_subplot(111)
        lisp_charts.draw_chart_on_axes(figure, axes, spec)
        return axes


class TestLayers(LayerTestCase):

    def test_what_a_layer_is(self):
        self.assertShows("(map-layer towns)", "#<map layer: 3 places>")
        self.assertShows("(map-layer roads)", "#<map layer: 2 lines>")
        self.assertShows("(map-layer wells)", "#<map layer: 3 points>")

    def test_the_first_layers_places_are_gray_and_the_next_ones_are_outlines(self):
        spec = self.spec("(list (map-layer towns) (map-layer towns) (map-layer roads) (map-layer wells))")
        below, above, lines, points = spec["layers"]
        self.assertEqual((below["colors"][0], above["colors"][0]), (lisp_maps.PLAIN_COLOR, None))
        self.assertNotEqual(lines["colors"][0], points["colors"][0])
        self.assertEqual(len(self.draw(spec).collections), 4)

    def test_a_table_or_a_layer_alone(self):
        for source in ("towns", "(map-layer towns)", "(list towns roads)"):
            self.assertEqual(self.spec(source)["layers"][0]["rows"], [0, 1, 2])

    def test_color(self):
        spec = self.spec("""(map-layer towns :color (lambda (town) (cond ((string=? (row-ref town "NAME") "Alba") "teal") (else '()))))""")
        self.assertEqual(spec["layers"][0]["colors"], ["teal", None, None])
        self.assertLispError('(plot-map-layers (map-layer towns :color "tael"))', '"tael" isn\'t a color')

    def test_fill_and_its_color_bar(self):
        spec = self.spec('(list (map-layer towns :fill "people" :fill-label "how many") (map-layer wells :fill "people" :colors "Blues"))')
        self.assertEqual(spec["layers"][0]["fill"]["values"], [10, 40, None])
        figure = self.draw(spec).figure
        self.assertEqual([bar.get_ylabel() for bar in figure.axes[1:]], ["how many", "people"])

    def test_sizes_are_areas(self):
        sizes = self.spec('(list towns (map-layer wells :size "people" :symbol-size 10))')["layers"][1]["sizes"]
        self.assertEqual(sizes, [10, 0, 5])                                 # 4, 0 and 1: a quarter of the area is half as wide

    def kinds_legend(self, source):
        """(title, the words of each entry) of the legend beside the map."""
        axes = self.draw(self.spec(source))
        legend, = [one for one in axes.artists if type(one).__name__ == "Legend"]
        return legend.get_title().get_text(), [text.get_text() for text in legend.get_texts()]

    def test_a_color_for_each_category(self):
        gray, no_data = lisp_map_classes.OTHER_COLOR, lisp_maps.NO_DATA_COLOR
        self.define("shops", POINT, [([[(-75 + number / 10, 42)]], [name, number % 2])
                                     for number, name in enumerate(["Tea", "Books", "Tea", "", "Cheese"])],
                    fields=[("KIND", "C", 10), ("SIDE", "N", 5)])
        layer, = self.spec('(map-layer shops :fill "KIND")')["layers"]                  # (words, so they are categories)
        books, cheese, tea = lisp_map_classes.CATEGORY_COLORS[:3]                       # (in the order of the alphabet)
        self.assertEqual(layer["colors"], [tea, books, tea, no_data, cheese])
        self.assertEqual(self.kinds_legend('(map-layer shops :fill "KIND")'), ("KIND", ["Books", "Cheese", "Tea", "no data"]))
        self.assertEqual(self.kinds_legend('(map-layer shops :fill "KIND" :label "shops" :fill-label "what")')[0], "shops: what")
        # numbers are, if they are said to be
        self.assertIsNone(self.spec('(map-layer shops :fill "SIDE")')["layers"][0]["kinds"])
        self.assertEqual(self.kinds_legend('(map-layer shops :fill "SIDE" :categories #t)'), ("SIDE", ["0", "1"]))
        # a list of them: in its order, with its colors and words; the rest are "other"
        source = """(map-layer shops :fill "KIND" :categories '(("Tea" "red" "tea rooms") "Books"))"""
        self.assertEqual(self.spec(source)["layers"][0]["colors"], ["red", "tab:blue", "red", no_data, gray])
        self.assertEqual(self.kinds_legend(source)[1], ["tea rooms", "Books", "other", "no data"])
        self.assertEqual(self.spec("""(map-layer shops :fill "KIND" :colors '("navy" "gold" "teal"))""")["layers"][0]["colors"][:2],
                         ["teal", "navy"])
        # two such layers share the legend, each with a heading
        title, words = self.kinds_legend("""(list (map-layer towns :fill "NAME" :label "towns") (map-layer shops :fill "KIND"))""")
        self.assertEqual((title, words), ("", ["towns: NAME", "Alba", "Bree & Co", "Cork", "KIND", "Books", "Cheese", "Tea", "no data"]))
        # beside a color bar there is no room, so it goes under the map
        axes = self.draw(self.spec('(list (map-layer towns :fill "people") (map-layer shops :fill "KIND"))'))
        self.assertEqual([text.get_text() for text in axes.get_legend().get_texts()],
                         ["KIND: Books", "KIND: Cheese", "KIND: Tea", "KIND: no data"])

    def test_more_categories_than_colors(self):
        most = len(lisp_map_classes.CATEGORY_COLORS)
        values = [lisp_core.LispString("kind %02d" % number) for number in range(most + 5) for _ in range(1 if number < 5 else 2)]
        found = lisp_map_classes.category_colors(values, {}, "K", "test")
        self.assertEqual([words for words, _ in found["entries"]], ["kind %02d" % number for number in range(5, most + 5)] + ["other"])
        self.assertEqual(found["colors"].count(lisp_map_classes.OTHER_COLOR), 5)        # (the rarest)

    def test_classes(self):
        def classes(values, **options):
            options = {name.replace("_", "-"): value for name, value in options.items()}
            found = lisp_map_classes.class_colors(values, dict({"colors": "viridis"}, **options), "K", "test")
            order = {color: number for number, (_, color) in enumerate(found["entries"])}
            return [order[color] for color in found["colors"]], [words for words, _ in found["entries"]]
        numbers = [1.0, 2.0, 3.0, 4.0, 100.0, 200.0, 300.0, 400.0]
        # as many places in each; and the limits are easy to read
        self.assertEqual(classes(numbers, classes=4), ([0, 0, 1, 1, 2, 2, 3, 3], ["under 2.8", "2.8 to 52", "52 to 220", "220 or more"]))
        self.assertEqual(classes([0.0, 10.0, 40.0, 60.0, 90.0, 100.0], classes=4, class_method="equal"),
                         ([0, 0, 1, 2, 3, 3], ["under 25", "25 to 50", "50 to 75", "75 or more"]))
        # limits of one's own: a number that is a limit is in the class above it; and one with no value is gray
        self.assertEqual(classes([1, 10, 99, None, float("nan")], classes=lisp_core.list_to_pairs([10, 50]), format="${:,.0f}"),
                         ([0, 1, 2, 3, 3], ["under $10", "$10 to $50", "$50 or more", "no data"]))
        # fewer, when there aren't so many different numbers
        self.assertEqual(classes([0.0] * 9 + [5.0] * 6 + [9.0], classes=4)[1], ["under 5", "5 or more"])
        self.assertEqual(classes([7.0, 7.0], classes=3), ([0, 0], ["7"]))
        self.assertEqual(classes([None, None], classes=3), ([0, 0], ["no data"]))
        layer, = self.spec("""(map-layer towns :fill "people" :classes '(20) :colors (list "white" "navy"))""")["layers"]
        self.assertEqual(layer["colors"], ["white", "navy", lisp_maps.NO_DATA_COLOR])
        # as quantiles should, they put about as many in each, for any numbers
        many = np.random.default_rng(1).lognormal(10, 2, 1000)
        counts = np.bincount(classes(list(many), classes=5)[0])
        self.assertTrue((abs(counts - 200) <= 10).all(), counts)

    def test_a_layer_that_is_not_shown(self):
        source = '(list (map-layer towns :fill "people" :label "towns" %s) (map-layer wells :label "wells" :fill "NAME")) :cities \'()'
        both, one = self.spec(source % ""), self.spec(source % ":shown #f")
        self.assertEqual(both["extent"], one["extent"])                     # (the map is fitted to it all the same)
        self.assertEqual([len(self.draw(spec).figure.axes) for spec in (both, one)], [2, 1])            # (no color bar)
        self.assertIn("towns: 3 places, 2 colored by people, not shown", lisp_map_layers.summary_text(one))

    def test_a_symbol_on_each_place(self):
        """As plot-map's symbols are: at the middle of each place, its area in proportion to the value."""
        layer, = self.spec('(map-layer towns :size "people" :symbol "square" :symbol-size 10)')["layers"]
        plain = lisp_maps.build_map_spec(self.run_lisp("towns"), [lisp_core.Keyword(":symbols"), lisp_core.LispString("people")])
        at = {value: (x, y) for x, y, value in plain["symbols"]["layers"][0]["points"]}
        # Bree has 40 people, and Alba 10; Cork has no value, and so no symbol. The largest is first.
        self.assertEqual([row for row, *_ in layer["symbols"]], [1, 0])
        for (row, x, y, size, color), people, width in zip(layer["symbols"], (40, 10), (10, 5)):
            np.testing.assert_allclose((x, y), at[people])
            self.assertAlmostEqual(size ** 2, math.pi / 4 * width ** 2, delta=0.1)     # (as much as a circle of that width covers)
            self.assertEqual(color, "tab:red")
        self.assertEqual(layer["colors"], [lisp_maps.PLAIN_COLOR] * 3)                 # (the places are as they were)
        # with :size-max, two layers can have the same scale
        layer, = self.spec('(map-layer towns :size "people" :symbol-size 10 :size-max 160)')["layers"]
        self.assertAlmostEqual(layer["symbols"][0][3], 5)
        # all the same size without :size, and a color by the row; no symbol where the color is '()
        layer, = self.spec("""(map-layer towns :symbol "star" :symbol-color
                                (lambda (town) (if (string=? (row-ref town "NAME") "Cork") '() "navy")))""")["layers"]
        self.assertEqual(sorted((row, size, color) for row, _, _, size, color in layer["symbols"]), [(0, 6, "navy"), (1, 6, "navy")])
        self.assertIsNone(self.spec("towns")["layers"][0]["symbols"])

    def test_the_legend_says_what_the_sizes_mean(self):
        def legend(source):
            found = self.draw(self.spec(source)).get_legend()
            return found and (found.get_title().get_text(), [text.get_text() for text in found.get_texts()])
        sized = '(map-layer towns :size "people" :size-label "population ($)" :size-format "{:,.0f}" %s)'
        title, texts = legend(sized % "")
        self.assertEqual((title, texts), ("population (\\$)", [lisp_plot_chart.formatted_number(value, "{:,.0f}")
                                                               for value in lisp_maps.legend_values(40.0)]))
        title, texts = legend('(list %s (map-layer roads :label "roads"))' % (sized % ':label "towns"'))
        self.assertEqual((title, texts[:3]), ("", ["towns", "roads", "population ($): 25"]))
        # two layers on the same scale have their sizes in the legend once, and on different ones each has its own
        two = '(list (map-layer towns :size "people" :size-max %d) (map-layer towns :size "people" :symbol "star" :size-max 100))'
        self.assertEqual([len(legend(two % most)[1]) for most in (100, 200)], [3, 6])
        self.assertIsNotNone(legend('(map-layer wells :size "people")'))                 # (points too)
        self.assertIsNone(legend("(list %s) :legend #f" % (sized % "")))
        self.assertIsNone(legend("towns"))

    def test_names_cities_and_a_legend(self):
        spec = self.spec('(list (map-layer towns :names #t) (map-layer wells :names "NAME" :label "wells") (map-layer roads :label "roads"))')
        axes = self.draw(spec)
        written = {text.get_text() for text in axes.texts}
        self.assertLessEqual({"deep", "dry", "new"}, written)
        self.assertEqual([text.get_text() for text in axes.get_legend().get_texts()], ["wells", "roads"])
        self.assertLispError("(plot-map-layers wells :cities #t)", "the map is fitted to points: give places as :area")

    def test_the_map_is_fitted_to_the_first_layer_or_to_area(self):
        first = self.spec("(list towns abroad)")
        self.assertEqual(first["layers"][1]["rows"], [])                    # (too far away to be drawn)
        one_town = self.spec('(list towns) :area (table-head towns 1)')
        widths = [spec["extent"][1] - spec["extent"][0] for spec in (first, one_town)]
        self.assertAlmostEqual(widths[0] / widths[1], 3, delta=0.2)
        self.assertEqual(self.draw(self.spec("(table-head wells 1)")).get_title(), "")      # one point can be a map too
        # "all" has room for every layer, whichever is first
        every, turned = self.spec('(list towns abroad) :area "all"'), self.spec('(list abroad towns) :area "all"')
        self.assertTrue(all(layer["rows"] for layer in every["layers"]))
        np.testing.assert_allclose(every["extent"], turned["extent"])
        self.assertGreater(every["extent"][1] - every["extent"][0], 3 * widths[0])
        self.assertLispError('(plot-map-layers towns :area "towns")', ':area is "all", or a table of places, a layer, or a list of them')

    def test_a_map_of_the_whole_country_keeps_others_out_of_its_corners(self):
        self.define("usa", POLYGON, [([square(-100, 35, 5)], ["middle"]), ([square(-120, 45, 3)], ["west"]), ([square(-70, 44, 1)], ["east"]),
                                     ([square(-155, 62, 5)], ["Alaska"]), ([square(-157, 20, 2)], ["Hawaii"])])
        self.define("places", POINT, [([[(-98, 37)]], ["middle"]), ([[(-153, 64)]], ["Alaska"]), ([[(-156, 21)]], ["Hawaii"]),
                                      ([[(30, 60)]], ["Russia"]), ([[(-100, 10)]], ["sea"])])
        self.define("lines", LINE, [([[(-98, 37), (-97, 37), (-97, 60), (-97, 38), (-96, 38)]], ["in and out"])])
        self.define("lands", POLYGON, [([square(30, 60, 5)], ["Russia"]), ([square(-99, 36)], ["middle"])])
        spec = self.spec("(list usa places lines lands)")
        points, lines, lands = spec["layers"][1:]
        self.assertEqual(points["rows"], [0, 1, 2])
        alaska = np.vstack(spec["layers"][0]["on_map"][3])
        self.assertTrue(np.all((points["on_map"][1][0] > alaska.min(axis=0)) & (points["on_map"][1][0] < alaska.max(axis=0))))
        self.assertEqual([len(part) for part in lines["on_map"][0]], [2, 2])            # what is outside is cut out of the line
        self.assertEqual(lands["rows"], [1])

    def test_a_map_of_the_whole_country_without_insets(self):
        """Alaska, Hawaii, and Puerto Rico at the scale of the rest, and where they are on the earth; and so is what is around them."""
        self.define("states", POLYGON, [([square(-120, 30, 10)], ["west"]), ([square(-80, 30, 10)], ["east"]),
                                        ([square(-150, 60, 2)], ["Alaska"]), ([square(-157, 20)], ["Hawaii"]),
                                        ([square(-66.6, 18, 0.5)], ["Puerto Rico"]), ([square(144.5, 13.2, 0.5)], ["Guam"])])
        self.define("abroad", POINT, [([[(-100, 25)]], ["Mexico"]), ([[(-114, 62)]], ["Canada"]), ([[(144.8, 13.4)]], ["Guam"])])

        def middles(layer):
            return {row: np.vstack(rings).mean(axis=0) for row, rings in zip(layer["rows"], layer["on_map"])}

        def area(rings):
            return abs(lisp_maps.ring_area(rings[0]))
        inset, apart = self.spec("(list states abroad)"), self.spec("(list states abroad) :insets #f")
        west, east, alaska, hawaii, puerto_rico = range(5)
        at = middles(apart["layers"][0])
        self.assertEqual(sorted(at), [west, east, alaska, hawaii, puerto_rico])             # (Guam would make the map reach across the Pacific)
        self.assertLess(at[hawaii][0], at[west][0] - 2000)                                  # kilometers
        self.assertGreater(at[alaska][1], at[west][1] + 2000)
        self.assertGreater(at[puerto_rico][0], at[east][0])
        self.assertAlmostEqual(at[west][1], at[east][1], delta=50)                          # the contiguous states are upright

        # areas are what they are on the earth: the sphere between two parallels and two meridians
        def area_on_earth(south, size):
            return lisp_maps.EARTH_RADIUS_KM ** 2 * math.radians(size) * (math.sin(math.radians(south + size)) - math.sin(math.radians(south)))
        self.assertAlmostEqual(area(apart["layers"][0]["on_map"][alaska]) / area_on_earth(60, 2), 1, delta=0.01)
        self.assertLess(area(inset["layers"][0]["on_map"][alaska]) / area_on_earth(60, 2), 0.2)
        # Mexico and Canada have a place on this map, and with insets they don't
        self.assertEqual((inset["layers"][1]["rows"], apart["layers"][1]["rows"]), ([0], [0, 1]))
        abroad = middles(apart["layers"][1])
        self.assertLess(abroad[0][1], at[west][1])
        self.assertTrue(at[alaska][0] < abroad[1][0] < at[east][0])
        # plot-map has the option too, and it changes nothing on a map that has no insets
        shown = lisp_maps.build_map_spec(self.run_lisp("states"), [lisp_core.Keyword(":insets"), False])
        np.testing.assert_allclose(shown["places"][alaska]["rings"][0], apart["layers"][0]["on_map"][alaska][0])
        self.assertEqual(self.spec("towns :insets #f")["extent"], self.spec("towns")["extent"])

    def test_the_consoles_summary_and_saving(self):
        self.env = lisp_builtins.make_global_env(output=self.out.append)
        self.run_lisp("""(define towns (read-shapefile "%s"))""" % os.path.join(self.folder, "towns.zip"))
        self.run_lisp('(plot-map-layers (list (map-layer towns :fill "people" :label "towns") towns) :title "Towns" :width 4 :height 3)')
        self.assertEqual(self.printed(), "[map] Towns\n  towns: 3 places, 2 colored by people\n  3 places\n")
        path = os.path.join(self.folder, "map.png")
        self.run_lisp('(save-chart "%s")' % path)
        self.assertGreater(os.path.getsize(path), 1000)

    def test_mistakes(self):
        for options, message in (
                (':categories #t', "give the column with :fill"),
                (':fill "people" :categories #t :classes 3', "give :categories or :classes, not both"),
                (':fill "people" :classes 3 :log #t', ":log is for a color bar"),
                (':fill "people" :classes 1', ":classes is how many, 2 or more, or a list of the limits"),
                (":fill \"people\" :classes '(5 3)", "numbers from the smallest up"),
                (':fill "people" :classes 3 :class-method "best"', ':class-method is "quantiles" or "equal"'),
                (':fill "NAME" :classes 3', ":classes are of numbers, and NAME has none"),
                (':fill "NAME" :colors (list "red")', ":colors has 1 colors, and 3 are needed"),
                (':fill "NAME" :colors "rainbows"', "one of matplotlib's color maps"),
                (":fill \"NAME\" :categories '((\"Alba\" \"no color\"))", "in :categories, no color isn't a color")):
            self.assertLispError("(plot-map-layers (map-layer towns %s))" % options, message)
        self.assertLispError('(map-layer roads :symbol "star")', "symbols are for places or points, and this is a layer of lines")
        self.assertLispError('(map-layer wells :symbol-color "red")', "a layer of points has :color")
        self.assertLispError('(map-layer towns :symbol-color 5)', ":symbol-color is a color or a function of a row")
        self.assertLispError('(map-layer towns :size "people" :size-max 0)', ":size-max is the value whose symbol is :symbol-size wide")
        for source, message in (
                ("(map-layer 5)", "not a table"),
                ('(map-layer (make-table "a" #(1 2)))', "expected a table with a shape column"),
                ('(map-layer (make-table "shape" #(1 2)))', "the shape column must hold shapes, not 1"),
                ("(map-layer (table-append towns wells))", "a layer is all places, all lines, or all points; this table has places and points"),
                ('(map-layer towns :fill "peeple")', "no column named 'peeple'"),
                ('(map-layer towns :tooltip "nmae")', "no column named 'nmae'"),
                ('(map-layer towns :click "NAME")', 'map-layer: :click expected a function to call, not "NAME"'),
                ('(map-layer towns :color "red" :fill "people")', "give :color (a color) or :fill (a column), not both"),
                ("(map-layer towns :colour 5)", ":colour isn't an option"),
                ("(map-layer wells :opacity 2)", ":opacity is from 0"),
                ("(map-layer wells :symbol \"blob\")", "there's no symbol blob"),
                ("(map-layer roads :line-width -1)", ":line-width is a number, 0 or more, not -1"),
                ("(plot-map-layers '())", "there are no layers to draw"),
                ("(plot-map-layers (list 5))", "expected layers, which map-layer makes, not 5"),
                ('(plot-map-layers (table-where towns "NAME" "nobody"))', "the first layer has no places to fit the map to")):
            with self.subTest(source):
                self.assertLispError(source, message)


@unittest.skipIf(ipywidgets is None, "ipywidgets is needed")
class TestClickableMap(LayerTestCase):

    clicks = 0

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "widgets.lsp")')

    def make(self, source):
        self.map = self.run_lisp("(define the-map (clickable-map %s)) the-map" % source)
        self.picture, self.answer, self.output = (list(self.map.children) + [None])[:3]
        return self.map

    def svg(self):
        return xml.dom.minidom.parseString(self.picture.children[0].value).documentElement

    def parts(self, tag="path"):
        """The elements over the map that the mouse can be on."""
        return [part for part in self.svg().getElementsByTagName(tag) if part.getAttribute("class").startswith("morris-lisp-place")]

    def click(self, name):
        TestClickableMap.clicks += 1                                        # (in the place of the time)
        self.picture.children[1].value = "%s %d" % (name, self.clicks)

    def hover(self, name):
        """The tooltip that comes back when the mouse rests on a part."""
        TestClickableMap.clicks += 1
        self.picture.children[2].value = "%s %d" % (name, self.clicks)
        answer = xml.dom.minidom.parseString(self.picture.children[3].value).documentElement
        self.assertEqual(answer.getAttribute("data-for"), "%s %d" % (name, self.clicks))
        return answer.firstChild.data if answer.firstChild else ""

    def test_a_click_calls_the_layers_function_with_the_row(self):
        self.run_lisp("(define clicked '())")
        self.make("""(list (map-layer towns :click (lambda (town) (push (list "town" (row-ref town "NAME")) clicked)))
                           (map-layer wells :click (lambda (well) (push (list "well" (row-ref well "people")) clicked))))""")
        self.assertEqual([part.getAttribute("data-click") for part in self.parts()], ["0:0", "0:1", "0:2"])
        self.assertEqual([part.getAttribute("data-click") for part in self.parts("g")], ["1:0", "1:1", "1:2"])
        for name in ("0:1", "0:1", "1:0"):
            self.click(name)
        self.assertEqual(self.show("clicked"), '(("well" 4) ("town" "Bree & Co") ("town" "Bree & Co"))')

    def test_what_a_click_returns_and_displays_is_under_the_map(self):
        self.make("""(map-layer towns :click (lambda (town)
                       (cond ((string=? (row-ref town "NAME") "Alba") (widget-html "a menu"))
                             ((string=? (row-ref town "NAME") "Cork") (car 5))
                             (else (format "This is {}" (row-ref town "NAME"))))))""")
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            self.click("0:0")
            self.assertEqual([child.value for child in self.answer.children], ["a menu"])
            self.click("0:1")
            self.assertEqual(self.answer.children, ())                      # (in place of the menu)
            self.click("0:2")
        self.assertIn("This is Bree & Co\n", printed.getvalue())
        self.assertIn("car", printed.getvalue())                            # the error's report

    def test_tooltips_from_a_column_are_in_the_picture(self):
        self.make('(map-layer towns :tooltip "NAME")')
        self.assertEqual([part.getAttribute("data-tooltip") for part in self.parts()], ["Alba", "Bree & Co", "Cork"])
        self.assertFalse(any(part.hasAttribute("data-click") or part.hasAttribute("data-hover") for part in self.parts()))
        self.make('(map-layer towns :tooltip "people")')
        self.assertEqual([part.getAttribute("data-tooltip") for part in self.parts()], ["10.0", "40.0", ""])     # (Cork's is missing)
        self.make('(map-layer towns :tooltip "people" :fill "people" :format "{:,.0f} people")')
        self.assertEqual([part.getAttribute("data-tooltip") for part in self.parts()], ["10 people", "40 people", ""])

    def test_tooltips_from_a_function_are_made_when_asked_for(self):
        self.run_lisp("(define asked 0)")
        self.make("""(map-layer towns :tooltip (lambda (town) (incf asked) (format "{}\n{:.0f} people" (row-ref town "NAME") (row-ref town "people"))))""")
        self.assertEqual(self.run_lisp("asked"), 0)
        self.assertEqual([part.getAttribute("data-hover") for part in self.parts()], ["0:0", "0:1", "0:2"])
        self.assertEqual(self.hover("0:0"), "Alba\n10 people")
        self.assertEqual(self.run_lisp("asked"), 1)

    def test_a_symbol_is_its_place_to_the_mouse(self):
        self.make("""(list (map-layer towns :size "people" :symbol-size 50 :tooltip "people" :size-format "{:,.0f} people" :click list)
                           (map-layer wells :click list))""")
        circles = self.parts("circle")
        self.assertEqual([(one.getAttribute("data-click"), one.getAttribute("data-tooltip")) for one in circles],
                         [("0:1", "40 people"), ("0:0", "10 people")])
        self.assertAlmostEqual(float(circles[0].getAttribute("r")), 50 / 72 * 96 / 2, delta=0.1)
        # they are over everything else, and on their places
        parts = [part for part in self.svg().getElementsByTagName("*") if part.getAttribute("class").startswith("morris-lisp-place")]
        self.assertEqual([part.getAttribute("data-click") for part in parts[-2:]], ["0:1", "0:0"])
        for circle in circles:
            outline, = [part for part in self.parts() if part.getAttribute("data-click") == circle.getAttribute("data-click")]
            points = self.points(outline)
            at = [float(circle.getAttribute("cx")), float(circle.getAttribute("cy"))]
            np.testing.assert_allclose(at, (points.min(axis=0) + points.max(axis=0)) / 2, atol=3)
        # zoomed in, a symbol stays the size it was
        x, y, width, height = self.frame()
        self.zoom(*np.clip((np.array(at) - (x, y)) / (width, height) - 0.1, 0, 0.8), 0.2)
        alba = self.parts("circle")[-1]
        self.assertEqual((alba.getAttribute("data-click"), alba.getAttribute("r")), ("0:0", circles[1].getAttribute("r")))
        # a layer with nothing to click isn't in the way
        self.make('(map-layer towns :size "people")')
        self.assertEqual(self.parts("circle"), [])

    def test_layers_that_do_nothing_are_not_in_the_way(self):
        self.make('(list (map-layer towns :tooltip "NAME") (map-layer roads) (map-layer wells))')
        self.assertEqual(len(self.parts()) + len(self.parts("g")), 3)

    def test_places_are_where_the_map_draws_them(self):
        """The middle of each town's outline on the page has the town's color in the picture under it."""
        import matplotlib.image
        import matplotlib.colors
        self.make("""(map-layer towns :tooltip "NAME" :color (lambda (town) (cond ((string=? (row-ref town "NAME") "Alba") "red")
                                                                                  ((string=? (row-ref town "NAME") "Cork") "blue")
                                                                                  (else "lime"))))""")
        data = self.svg().getElementsByTagName("image")[0].getAttribute("href").partition("base64,")[2]
        image = matplotlib.image.imread(io.BytesIO(base64.b64decode(data)))
        for part, color in zip(self.parts(), ("red", "lime", "blue")):
            points = np.array([pair.split(",") for pair in part.getAttribute("d").strip("MZ").split("L")], dtype=float)
            x, y = (points.min(axis=0) + points.max(axis=0)) / 2 * lisp_map_layers.DOTS_PER_PIXEL
            self.assertEqual(tuple(image[int(y), int(x), :3]), matplotlib.colors.to_rgb(color))

    def test_lines_and_places_too_small_to_see(self):
        self.define("mixed", POLYGON, [([square(-75, 42)], ["big"]), ([square(-74, 42, 0.00001)], ["tiny"])])
        self.make('(list (map-layer mixed :tooltip "NAME") (map-layer roads :tooltip "NAME"))')
        self.assertEqual([part.getAttribute("data-tooltip") for part in self.parts("circle")], ["tiny"])
        self.assertEqual([part.getAttribute("class") for part in self.parts()][1:], ["morris-lisp-place morris-lisp-place-line"] * 2)

    def test_drawing_other_layers_in_the_same_widget(self):
        self.run_lisp("(define clicked '())")
        self.make('(map-layer towns :click (lambda (town) (push (row-ref town "NAME") clicked))) :title "Before" :width 5')
        before = self.picture.children[0].value
        self.run_lisp("(clickable-map-set! the-map (map-layer wells :click (lambda (well) (push (row-ref well \"NAME\") clicked))) :title \"After\")")
        self.assertNotEqual(self.picture.children[0].value, before)
        self.assertEqual(self.svg().getElementsByTagName("image")[0].getAttribute("width"), "480")      # (the width stays: 5 inches)
        self.click("0:2")
        self.click("3:0")                                                   # a click on a layer that isn't there any more
        self.click("0:99")
        self.assertEqual(self.show("clicked"), '("new")')
        path = os.path.join(self.folder, "map.png")
        self.run_lisp('(save-chart "%s")' % path)                           # the map in the widget can be saved
        self.assertTrue(os.path.exists(path))

    def zoom(self, x, y, size, fit=1):
        """Zooms as the script in the page does, once the view has stayed the same for a moment."""
        TestClickableMap.clicks += 1
        self.picture.children[4].value = "%.8f %.8f %.8f %d %d" % (x, y, size, fit, self.clicks)

    def frame(self):
        """(x, y, width, height) of the map on the page."""
        frame, = [one for one in self.svg().getElementsByTagName("rect") if one.getAttribute("class") == lisp_map_zoom.FRAME_CLASS]
        return [float(frame.getAttribute(name)) for name in ("x", "y", "width", "height")]

    def points(self, part):
        return np.array([pair.split(",") for pair in part.getAttribute("d").strip("MZ").split("L")], dtype=float)

    def test_zooming_draws_the_part_that_is_seen(self):
        import matplotlib.path
        self.make('(map-layer towns :tooltip "NAME" :click (lambda (town) (row-ref town "NAME"))) :title "Towns"')
        whole, frame = self.svg(), self.frame()
        before = {part.getAttribute("data-tooltip"): self.points(part) for part in self.parts()}
        self.assertEqual(whole.getAttribute("data-view"), lisp_map_zoom.view_text((0, 0, 1)))
        self.assertEqual(len(whole.getElementsByTagName("image")), 1)
        # a view around the middle of Alba, a quarter as wide
        corner = (before["Alba"].mean(axis=0) - frame[:2]) / frame[2:] - 0.125
        x, y = np.clip(corner, 0, 0.75)
        self.zoom(x, y, 0.25)
        self.assertEqual(self.svg().getAttribute("data-view"), lisp_map_zoom.view_text((x, y, 0.25)))
        np.testing.assert_allclose(self.frame(), frame)                     # the map has the same place on the page
        self.assertEqual(len(self.svg().getElementsByTagName("image")), 2)  # the whole map, and this part of it
        self.assertEqual(self.svg().getElementsByTagName("image")[0].getAttribute("href"),
                         whole.getElementsByTagName("image")[0].getAttribute("href"))
        alba, = [part for part in self.parts() if part.getAttribute("data-tooltip") == "Alba"]
        stretched = matplotlib.path.Path((before["Alba"] - frame[:2] - np.array([x, y]) * frame[2:]) * 4 + frame[:2])
        drawn = matplotlib.path.Path(self.points(alba))
        spots = [np.array(frame[:2]) + np.array([across, down]) * frame[2:]
                 for across in np.linspace(0, 1, 21) for down in np.linspace(0, 1, 21)]
        spots = [spot for spot in spots if stretched.contains_point(spot, radius=5) == stretched.contains_point(spot, radius=-5)]
        self.assertGreater(len(spots), 300)                                 # (those that aren't on its edge)
        self.assertEqual([drawn.contains_point(spot) for spot in spots], [stretched.contains_point(spot) for spot in spots])
        # its name is the same, so a click on it means the same row
        self.assertEqual(alba.getAttribute("data-click"), "0:0")
        self.zoom(0, 0, 1)
        self.assertEqual(len(self.parts()), len(before))
        self.assertEqual(len(self.svg().getElementsByTagName("image")), 1)

    def test_a_zoomed_places_outline_is_over_it(self):
        """All over a zoomed map, the picture has the color of the place whose outline is there."""
        import matplotlib.colors
        import matplotlib.image
        import matplotlib.path
        self.make('(map-layer towns :tooltip "NAME" :color "red" :edge-width 0)')
        x, y, width, height = self.frame()
        points = self.points(self.parts()[0])
        view = np.clip((points.max(axis=0) - (x, y)) / (width, height) - 0.05, 0, 0.9)     # a corner of the first town
        self.zoom(*view, 0.1)
        data = self.svg().getElementsByTagName("image")[1].getAttribute("href").partition("base64,")[2]
        image = matplotlib.image.imread(io.BytesIO(base64.b64decode(data)))
        outlines = [matplotlib.path.Path(self.points(part)) for part in self.parts()]
        seen = set()
        for across in np.linspace(0.03, 0.97, 15):
            for down in np.linspace(0.03, 0.97, 15):
                spot = np.array([x + across * width, y + down * height])
                if any(outline.contains_point(spot, radius=r) != outline.contains_point(spot, radius=-r) for outline in outlines for r in (3,)):
                    continue                                                # (on an edge)
                inside = any(outline.contains_point(spot) for outline in outlines)
                color = tuple(image[int(down * image.shape[0]), int(across * image.shape[1]), :3])
                self.assertEqual(color, matplotlib.colors.to_rgb("red" if inside else "white"), (across, down))
                seen.add(inside)
        self.assertEqual(seen, {True, False})

    def test_more_names_and_cities_when_zoomed(self):
        names = ["Town %d" % number for number in range(36)]
        self.define("many", POINT, [([[(-75 + number % 6 / 100, 42 + number // 6 / 100)]], [name]) for number, name in enumerate(names)])
        self.define("state", POLYGON, [([square(-76, 41, 2)], ["the state"])])
        written = []
        with mock.patch.object(lisp_map_layers, "write_layer_names", side_effect=lambda labels, one, names: written.append([n for _, _, n in names])):
            self.make("(list state (map-layer many :names #t))")
            self.zoom(0, 0, 0.01)
        self.assertEqual([sorted(written[0]), written[1]], [sorted(names), []])            # only those in the part that is seen

    def test_a_view_is_kept_when_the_layers_change_but_not_the_place(self):
        self.make('(map-layer towns :click list)')
        self.zoom(0.5, 0.25, 0.5)
        zoomed, view = self.svg(), lisp_map_zoom.view_text((0.5, 0.25, 0.5))
        self.run_lisp('(clickable-map-set! the-map (map-layer towns :color "red"))')
        self.assertEqual(self.svg().getAttribute("data-view"), view)
        self.assertEqual(self.svg().getAttribute("data-fit"), zoomed.getAttribute("data-fit"))
        self.assertNotEqual(self.svg().getAttribute("data-layers"), zoomed.getAttribute("data-layers"))
        # what save-chart saves is what is seen
        left, right, _, _ = lisp_map_layers.map_of(self.map).spec["extent"]
        all_left, all_right, _, _ = lisp_map_layers.map_of(self.map).whole.extent
        self.assertAlmostEqual((right - left) / (all_right - all_left), 0.5)
        self.assertAlmostEqual(right, all_right)
        # a map of somewhere else is shown whole, and a view of the old one, still on its way, is for nothing
        self.run_lisp("(clickable-map-set! the-map wells)")
        self.assertEqual(self.svg().getAttribute("data-view"), lisp_map_zoom.view_text((0, 0, 1)))
        self.zoom(0.1, 0.1, 0.2, fit=1)
        self.assertEqual(self.svg().getAttribute("data-view"), lisp_map_zoom.view_text((0, 0, 1)))
        self.zoom(0.1, 0.1, 0.2, fit=2)
        self.assertEqual(self.svg().getAttribute("data-view"), lisp_map_zoom.view_text((0.1, 0.1, 0.2)))

    def test_views_stay_on_the_map(self):
        self.assertEqual(lisp_map_zoom.typed_view("0.9 -1 0.5 3"), ((0.5, 0.0, 0.5), 3))
        self.assertEqual(lisp_map_zoom.typed_view("0 0 7 3"), ((0.0, 0.0, 1.0), 3))
        self.assertEqual(lisp_map_zoom.typed_view("0 0 0 3"), ((0.0, 0.0, 1 / lisp_map_zoom.MOST_ZOOM), 3))

    def test_the_buttons_and_the_script(self):
        self.make("towns")
        buttons = [part for part in self.svg().getElementsByTagName("g") if part.hasAttribute("data-zoom")]
        self.assertEqual([button.getAttribute("data-zoom") for button in buttons], ["0.5", "2", "0"])
        shown = []
        with mock.patch.object(lisp_jupyter, "_ipy_display", side_effect=shown.append):
            lisp_jupyter._notebook_widget(self.map)
        script = shown[2].data
        for name in (lisp_map_zoom.MAP_CLASS, lisp_map_zoom.FRAME_CLASS, lisp_map_zoom.WINDOW_CLASS, lisp_map_zoom.VIEW_CLASS):
            self.assertIn("'.%s'" % name if name != lisp_map_zoom.VIEW_CLASS else "'%s'" % name, script)
        for left_over in ("_CLASS", "_FUNCTION", "_PIXELS", "_TURN", "_ZOOM", "_DECIMALS", "_MILLISECONDS"):
            self.assertNotIn(left_over, script)

    def test_checkboxes_turn_layers_on_and_off(self):
        self.make("""(list (map-layer towns :label "towns" :click list) (map-layer roads)
                           (map-layer wells :label "wells" :click list :shown #f)) :checkboxes #t""")
        checkboxes, self.picture, _, _ = self.map.children
        boxes = checkboxes.children
        self.assertEqual([(box.description, box.value) for box in boxes], [("towns", True), ("wells", False)])  # (roads has no label)

        def clickable():
            return sorted({part.getAttribute("data-click").split(":")[0] for tag in ("path", "g", "circle") for part in self.parts(tag)
                           if part.hasAttribute("data-click")})
        self.assertEqual(clickable(), ["0"])
        self.zoom(0, 0.2, 0.6)
        before = self.svg()
        boxes[1].value = True
        boxes[0].value = False
        self.assertEqual(clickable(), ["2"])
        for name in ("data-view", "data-fit", "data-layers"):               # what is seen, and what was clicked, stay
            self.assertEqual(self.svg().getAttribute(name), before.getAttribute(name))
        self.zoom(0, 0, 1)
        self.assertEqual(clickable(), ["2"])
        # other layers: one that has the same label stays as the user left it
        self.run_lisp('(clickable-map-set! the-map (list (map-layer towns :label "towns" :color "red" :click list) (map-layer wells :label "new" :click list)))')
        self.assertEqual([(box.description, box.value) for box in checkboxes.children], [("towns", False), ("new", True)])
        self.assertEqual(clickable(), ["1"])
        checkboxes.children[0].value = True
        self.assertEqual(clickable(), ["0", "1"])
        self.assertLispError("(clickable-map towns :checkboxes #t)", "one for each layer that has a :label, and none has")

    def test_output_of_ones_own(self):
        self.run_lisp("(define out (widget-output))")
        self.make('(map-layer towns :click (lambda (town) (display "hello"))) :output out')
        self.assertEqual(len(self.map.children), 2)
        self.assertLispError("(clickable-map towns :output 5)", ":output is an Output widget")
        self.assertLispError('(clickable-map-set! (widget-html "a") towns)', "expected a widget made by clickable-map, not a HTML")

    def test_a_menu(self):
        self.run_lisp("(define chosen '())")
        menu = self.run_lisp("""(widget-menu "Alba" (list "People" (lambda () (push "people" chosen) 5))
                                                    (list "More" (lambda () (widget-html "more"))))""")
        heading, buttons, answer, _ = menu.children
        self.assertEqual((heading.value, [button.description for button in buttons.children]), ("<b>Alba</b>", ["People", "More"]))
        buttons.children[1].click()
        self.assertEqual([child.value for child in answer.children], ["more"])
        buttons.children[0].click()
        self.assertEqual((answer.children, self.show("chosen")), ((), '("people")'))


if __name__ == "__main__":
    unittest.main()
