"""Maps of places all over the world: world-shapes, world-lines, their
projections, and lines and cities on them. Natural Earth's and
geoBoundaries' servers are played by a fake. support.py says how to run them."""

import io
import json
import zipfile

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase
from test_charts import shapefile_zip, square

COUNTRY_FIELDS = [("ADM0_A3", "C", 3), ("ISO_A3_EH", "C", 3), ("NAME", "C", 20), ("CONTINENT", "C", 20),
                  ("POP_EST", "N", 10), ("GDP_MD", "N", 10)]
# A made-up France, with a small piece far away; Spain beside it; and Kenya in Africa
COUNTRIES = [([square(0, 45, 3), square(-53, 4, 1)], ["FRA", "FRA", "France", "Europe", 60, 5]),
             ([square(-5, 40, 3)], ["ESP", "-99", "Spain", "Europe", 40, 0]),
             ([square(36, 0, 3)], ["KEN", "KEN", "Kenya", "Africa", 50, 1])]


def named(archive, name):
    """A test shapefile's zip, with its files named as Natural Earth names them."""
    renamed = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(archive)) as old, zipfile.ZipFile(renamed, "w") as new:
        for member in old.namelist():
            new.writestr(name + member[member.rindex("."):], old.read(member))
    return renamed.getvalue()


class TestWorldMaps(LispTestCase):

    def setUp(self):
        super().setUp()
        import lisp_maps
        self.lisp_maps = lisp_maps
        self.specs, self.urls = [], []
        self.env = lisp_builtins.make_global_env(output=self.out.append, plot=self.specs.append)

        provinces = shapefile_zip([([square(1, 46, 1)], ["FRA", "FR-01", "Ain", "Department"]),
                                   ([square(37, 1, 1)], ["KEN", "-99", "Meru", "County"])],
                                  [("adm0_a3", "C", 3), ("iso_3166_2", "C", 8), ("name", "C", 20),
                                   ("type_en", "C", 20)])
        roads = shapefile_zip([([[(0.5, 45.5), (2.5, 47.5)]], ["A1", "Highway", 3]),
                               ([[(100, 45), (101, 46)]], ["Far", "Highway", 8])],
                              [("name", "C", 10), ("type", "C", 20), ("scalerank", "N", 2)])
        district = {"features": [{"properties": {"shapeID": "K1", "shapeName": "Igembe"},
                                  "geometry": {"type": "Polygon", "coordinates": [square(37, 1, 0.5)]}}]}
        about = {"simplifiedGeometryGeoJSON": "https://example.org/kenya.geojson",
                 "boundaryLicense": "CC BY", "boundarySource": "a survey"}

        def fake_download(url, cache_hours, headers, who, shown_url=None):
            self.urls.append(url)
            if "admin_0" in url:
                name = url.rsplit("/", 1)[1][:-4]
                return named(shapefile_zip(COUNTRIES, COUNTRY_FIELDS), name)
            if "admin_1" in url:
                return named(provinces, "ne_10m_admin_1_states_provinces")
            if "roads" in url:
                return named(roads, "ne_10m_roads")
            if "/FRA/" in url:
                raise lisp_core.LispError("%s: %s returned HTTP 404 Not Found" % (who, url))
            if "geoboundaries.org/api" in url:
                if "/ADM0/" in url:                            # (none: Natural Earth's outline is used instead)
                    raise lisp_core.LispError("%s: %s returned HTTP 404 Not Found" % (who, url))
                return json.dumps(about).encode()
            return json.dumps(district).encode()
        kept = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, kept, True)
        for patcher in (mock.patch.object(lisp_maps.lisp_http, "download", fake_download),
                        mock.patch.dict(os.environ, {"LISP_MAPS_DIRECTORY": kept})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_countries(self):
        self.run_lisp('(define w (world-shapes "admin0"))')
        self.assertShows('(table-column w "GEOID")', '#("FRA" "ESP" "KEN")')      # Spain's -99: the other code
        self.assertTrue(self.urls[-1].endswith("50m/cultural/ne_50m_admin_0_countries.zip"))
        self.assertShows('(table-column (world-shapes "admin0" :in "Europe") "NAME")', '#("France" "Spain")')
        self.assertShows('(table-column (world-shapes "admin0" :in (list "ken" "France")) "NAME")',
                         '#("Kenya" "France")')
        self.assertTrue(self.urls[-1].endswith("10m/cultural/ne_10m_admin_0_countries.zip"))
        count = len(self.urls)
        self.run_lisp('(world-shapes "admin0")')
        self.assertEqual(len(self.urls), count)                                   # kept, not downloaded again
        self.assertLispError('(world-shapes "admin0" :in "Narnia")', "there's no country or continent")
        self.assertLispError('(world-shapes "admin9")', "the levels are")
        self.assertLispError('(world-shapes "admin0" :resolution "1m")', ":resolution is one of")

    def test_provinces_and_districts(self):
        self.assertShows('(table-column (world-shapes "admin1" :in "France") "GEOID")', '#("FR-01")')
        self.assertShows('(table-column (world-shapes "admin1" :in "Kenya") "NAME")', '#("Meru")')
        self.run_lisp('(define d (world-shapes "admin2" :in "Kenya"))')
        self.assertShows('(table-column d "NAME")', '#("Igembe")')
        self.assertShows('(table-column d "license")', '#("CC BY")')
        self.assertLispError('(world-shapes "admin2")', "give :in")
        self.assertLispError('(world-shapes "admin2" :in "Africa")', "not continents")
        self.assertLispError('(world-shapes "admin2" :in "France")', "geoBoundaries has no admin2 for France")
        self.assertLispError('(world-shapes "admin0" :source "geoboundaries")', ":source is")

    def test_darker_outlines_and_names(self):
        self.run_lisp('(define provinces (world-shapes "admin1" :in (list "France" "Kenya")))')
        self.run_lisp("(plot-map provinces)")
        spec = self.specs[-1]
        self.assertEqual(len(spec["borders"]), 2)                               # the two countries
        self.assertEqual(spec["border_width"], self.lisp_maps.PARENT_BORDER_WIDTH)
        self.assertIsNone(spec["names"])
        self.assertEqual(spec["parent_names"], [])
        self.run_lisp("(plot-map provinces :borders #f)")
        self.assertEqual(self.specs[-1]["borders"], [])
        self.run_lisp('(plot-map (world-shapes "admin0"))')
        self.assertEqual(self.specs[-1]["borders"], [])                         # nothing above a country

        self.run_lisp("(plot-map provinces :names #t :parent-names #t)")
        spec = self.specs[-1]
        self.assertEqual(sorted(name for _, _, name in spec["names"]["places"]), ["Ain", "Meru"])
        self.assertIsNone(spec["names"]["count"])
        self.assertEqual(sorted(name for _, _, name in spec["parent_names"]), ["France", "Kenya"])
        self.assertIn("names for 2 places", self.lisp_maps.summary_text(spec))
        self.run_lisp('(plot-map provinces :names "GEOID")')
        self.assertIn("FR-01", [name for _, _, name in self.specs[-1]["names"]["places"]])
        self.run_lisp("(plot-map provinces :names 1)")
        self.assertEqual(self.specs[-1]["names"]["count"], 1)
        self.assertLispError("(plot-map provinces :names 0)", ":names is")
        self.assertLispError('(plot-map (world-shapes "admin0") :parent-names #t)', ":parent-names is for")

        # a district's map outlines the provinces: here there's only the district's own file
        self.run_lisp('(plot-map (world-shapes "admin2" :in "Kenya") :parent-names #t)')
        self.assertEqual([name for _, _, name in self.specs[-1]["parent_names"]], ["Igembe"])
        if not lisp_charts.MATPLOTLIB_AVAILABLE:
            return
        self.run_lisp("(plot-map provinces :names #t :parent-names #t)")
        fig = lisp_charts.Figure()
        lisp_charts.FigureCanvasAgg(fig)
        lisp_charts.draw_chart_on_axes(fig, fig.add_subplot(111), self.specs[-1])
        self.assertIn("France", [text.get_text() for text in fig.axes[0].texts])

    def test_what_a_map_shows(self):
        def view(source):
            shapes, _ = self.lisp_maps.shapes_and_codes(self.run_lisp(source), "t", "t")
            return [round(float(v)) for v in self.lisp_maps.world_view(shapes)]
        # (west, width, south, north): France without its far piece; a continent within its view
        self.assertEqual(view('(world-shapes "admin0" :in "France")'), [0, 3, 45, 48])
        self.assertEqual(view('(world-shapes "admin0" :in "Europe")'), [-5, 8, 40, 48])
        west, width = self.lisp_maps.longitude_span([(170, 0, 180, 1), (-180, 0, -170, 1)])    # across 180
        self.assertEqual((west, width), (170, 20))
        x, y = self.lisp_maps.lambert_azimuthal(10.0, 50.0, 10.0, 50.0)
        self.assertEqual((round(float(x)), round(float(y))), (0, 0))
        x, _ = self.lisp_maps.equal_earth(180.0, 0.0)
        self.assertAlmostEqual(float(x), 17243.96, delta=1)                    # half the equator, on this map

    def test_a_map_of_places_from_two_sources(self):
        """Places from world-shapes beside others, which don't know their country: they are all on the map, fitted to them all."""
        import lisp_map_layers
        from lisp_shapefiles import Shape
        kenya = self.run_lisp('(define kenya (world-shapes "admin0" :in "Kenya")) kenya')
        world, = lisp_tables.column_values(lisp_tables.find_column(lisp_tables.table_columns(kenya, "test"), "shape", "test"))
        for west, south in ((45.0, 0.0), (-100.0, 28.0)):                   # another country; and one in the United States
            other = Shape([np.array([(west, south), (west, south + 1), (west + 1, south + 1), (west + 1, south), (west, south)])])
            both = lisp_tables.make_table_value([("NAME", lisp_core.LispVector([lisp_core.LispString("Kenya"), lisp_core.LispString("other")])),
                                                 ("shape", lisp_core.LispVector([world, other]))])
            spec = self.lisp_maps.build_map_spec(both, [])
            self.assertEqual(len(spec["places"]), 2)
            left, right, bottom, top = spec["extent"]
            for place in spec["places"]:
                points = np.vstack(place["rings"])
                self.assertTrue((points >= (left, bottom)).all() and (points <= (right, top)).all())
            # as layers, with :area a list of both
            layers = lisp_core.list_to_pairs([lisp_map_layers.map_layer(self.table_of(shape)) for shape in (world, other)])
            fitted = lisp_map_layers.build_layers_spec(layers, {"area": layers}, "test")
            np.testing.assert_allclose(fitted["extent"], spec["extent"])
            np.testing.assert_allclose(fitted["layers"][1]["on_map"][0][0], spec["places"][1]["rings"][0])
            every = lisp_map_layers.build_layers_spec(layers, {"area": lisp_core.LispString("all")}, "test")
            np.testing.assert_allclose(every["extent"], fitted["extent"])
            first = lisp_map_layers.build_layers_spec(layers, {}, "test")["extent"]
            self.assertLess(first[1] - first[0], fitted["extent"][1] - fitted["extent"][0])

    def table_of(self, shape):
        return lisp_tables.make_table_value([("shape", lisp_core.LispVector([shape]))])

    def test_lines_on_a_map(self):
        self.run_lisp('(define roads (world-lines "roads"))')
        self.assertShows('(table-column roads "rank")', "#(3 8)")
        self.run_lisp('(define fr (world-shapes "admin0" :in "France"))')
        for lines in (':lines "roads"', ":lines roads", ':lines (list "roads")'):
            self.run_lisp("(plot-map fr %s)" % lines)
            (drawn,) = self.specs[-1]["lines"]
            self.assertEqual(len(drawn["segments"]), 1)                        # not the road far away
        self.run_lisp('(plot-map fr :lines roads :line-color "black" :line-width 2)')
        spec = self.specs[-1]
        self.assertEqual((spec["lines"][0]["color"], spec["lines"][0]["width"]), ("black", 2.0))
        self.assertIn("1 stretches of lines", self.lisp_maps.summary_text(spec))
        self.assertLispError('(plot-map fr :lines "canals")', "the kinds are")
        self.assertLispError("(plot-map fr :lines fr)", ":lines takes tables of lines, from world-lines")
        self.assertLispError('(plot-map fr :lines "roads" :line-width -1)', ":line-width is")
        if not lisp_charts.MATPLOTLIB_AVAILABLE:
            return
        fig = lisp_charts.Figure()
        lisp_charts.FigureCanvasAgg(fig)
        lisp_charts.draw_chart_on_axes(fig, fig.add_subplot(111), spec)


if __name__ == "__main__":
    unittest.main()
