"""Maps colored or sized by a named statistic (lisp_map_measures): the Census's for US counties and states, the
World Bank's for countries. Both, and the boundary files, are played by fakes. support.py says how to run them."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase
from test_charts import shapefile_zip, square
from lisp_core import LispError

STATE_FIELDS = [("GEOID", "C", 2)]
COUNTY_FIELDS = [("GEOID", "C", 5), ("NAME", "C", 10), ("STATEFP", "C", 2), ("ALAND", "N", 12)]
STATES = [([square(-76, 41, 5)], ["36"]), ([square(-122, 35, 5)], ["06"])]
# (2,589,988 square meters is a square mile)
COUNTIES = [([square(-74, 42)], ["36001", "Albany", "36", 25899881]),
            ([square(-72, 42)], ["36005", "Bronx", "36", 2589988]),
            ([square(-120, 37)], ["06001", "Alameda", "06", 2589988])]
# the Census's rows: each county's population, and people 25 and over with and without a bachelor's degree
CENSUS = {"36001": {"B01003_001E": "1000", "B15003_001E": "200", "B15003_022E": "10", "B15003_023E": "20",
                    "B15003_024E": "0", "B15003_025E": "0"},
          "36005": {"B01003_001E": "3000", "B15003_001E": "100", "B15003_022E": "40", "B15003_023E": "0",
                    "B15003_024E": "0", "B15003_025E": "0"},
          "06001": {"B01003_001E": "-666666666", "B15003_001E": "0", "B15003_022E": "0", "B15003_023E": "0",
                    "B15003_024E": "0", "B15003_025E": "0"}}


def lisp_widgets_missing():
    """Whether the packages column-slider needs are missing."""
    try:
        import IPython, ipywidgets                      # noqa: F401
    except ImportError:
        return True
    return False


class TestMapMeasures(LispTestCase):

    def setUp(self):
        super().setUp()
        import lisp_census
        import lisp_maps
        import lisp_worldbank
        self.lisp_maps = lisp_maps
        self.specs = []
        self.env = lisp_builtins.make_global_env(output=self.out.append, plot=self.specs.append)

        def fake_download(url, cache_hours, headers, who, shown_url=None):
            if "_state_" in url:
                return shapefile_zip(STATES, STATE_FIELDS)
            return shapefile_zip(COUNTIES, COUNTY_FIELDS)

        def fake_census(credentials_path, dataset, variables, geography, options, who):
            rows = [variables + ["state", "county"]]
            rows += [[values[v] for v in variables] + [code[:2], code[2:]] for code, values in CENSUS.items()]
            return rows, set()

        def fake_worldbank(indicator, countries, options, who):
            self.asked = (indicator, options)
            return {"FRA": {2023: 5.0, 2024: 7.0}, "KEN": {2022: 3.0}}, {}, {}
        kept = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, kept, True)
        for patcher in (mock.patch.object(lisp_maps.lisp_http, "download", fake_download),
                        mock.patch.object(lisp_census, "census_query", fake_census),
                        mock.patch.object(lisp_census, "dataset_path", lambda *args: "2024/acs/acs5"),
                        mock.patch.object(lisp_worldbank, "indicator_values", fake_worldbank),
                        mock.patch.dict(os.environ, {"LISP_MAPS_DIRECTORY": kept})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_counties_colored_and_sized(self):
        self.run_lisp('(plot-county-map \'() :creds "c.json" :color-by "bachelors-degree-or-higher")')
        spec = self.specs[-1]
        self.assertEqual(sorted(v for v in spec["fill"]["values"] if v is not None), [15.0, 40.0])   # percents
        self.assertEqual(spec["fill"]["label"], "bachelors degree or higher (ACS 2024)")
        self.assertEqual((spec["fill"]["format"], spec["fill"]["colors"]), ("{:.1f}%", "viridis"))
        self.assertIsNone(spec["symbols"])

        self.run_lisp('(plot-county-map \'() :creds "c.json" :size-by "population" :names #t)')
        spec = self.specs[-1]
        (layer,) = spec["symbols"]["layers"]
        self.assertEqual(sorted(p[2] for p in layer["points"]), [1000.0, 3000.0])     # none for a missing value
        self.assertEqual(spec["symbols"]["format"], "{:,.0f}")
        self.assertEqual(len(spec["names"]["places"]), 3)
        self.assertIsNone(spec["fill"])

        self.run_lisp('(plot-county-map \'() :creds "c.json" :color-by "population-density" :states "NY")')
        spec = self.specs[-1]
        self.assertEqual(sorted(round(v) for v in spec["fill"]["values"]), [100, 3000])

        self.run_lisp('(define a (make-table "county" #("36001") "deposits" #(10)))'
                      '(plot-county-map a :creds "c.json" :color-by "population")')
        spec = self.specs[-1]
        self.assertEqual(spec["fill"]["colors"], "Greys")                           # under the lists' symbols
        self.assertTrue(spec["symbols"]["dollars"])
        if not lisp_charts.MATPLOTLIB_AVAILABLE:
            return
        fig = lisp_charts.Figure()
        lisp_charts.FigureCanvasAgg(fig)
        lisp_charts.draw_chart_on_axes(fig, fig.add_subplot(111), spec)

    def test_census_shapes_on_plot_map(self):
        self.run_lisp('(define c (census-shapes "county"))'
                      '(plot-map c :creds "c.json" :color-by "population" :size-by "population" :format ",.1f")')
        spec = self.specs[-1]
        self.assertEqual((spec["fill"]["format"], spec["symbols"]["format"]), ("{:,.1f}", "{:,.1f}"))

    def test_history_and_a_map_of_a_table_of_values(self):
        self.run_lisp('(define h (census-history "c.json" "population" :from 2019 :to 2020 :states "NY"))')
        self.assertShows('(table-row-count h)', "4")
        self.assertShows('(table-column h "year")', "#(2019 2019 2020 2020)")
        self.run_lisp('(plot-county-map \'() :data (table-where h "year" 2020) :fill "value" :states "NY")')
        spec = self.specs[-1]
        self.assertEqual(sorted(spec["fill"]["values"]), [1000.0, 3000.0])
        self.assertEqual(spec["fill"]["label"], "value")
        self.assertLispError('(plot-county-map \'() :data h)', "go together")
        self.assertLispError('(census-history "c.json" "population" :from 2020 :to 2019)', "is after")

    def test_history_starts_at_the_first_year_with_the_statistic(self):
        import lisp_census
        query = lisp_census.census_query

        def from_2011(credentials_path, dataset, variables, geography, options, who):
            if options["year"] < 2011:
                raise LispError("census: HTTP 400 Bad Request -- error: unknown variable 'B01003_001E'")
            return query(credentials_path, dataset, variables, geography, options, who)

        with mock.patch.object(lisp_census, "census_query", from_2011):
            self.run_lisp('(define h (census-history "c.json" "population" :to 2012 :states "NY"))')
            self.assertShows('(table-column h "year")', "#(2011 2011 2012 2012)")
            self.assertLispError('(census-history "c.json" "population" :from 2009 :to 2012)', "unknown variable")

    def test_a_part_of_a_table_drawn_by_a_slider_has_the_whole_tables_color_scale(self):
        self.run_lisp('(define t (make-table "year" #(1 2) "GEOID" #("36001" "36001") "v" #(5 50)))'
                      '(define (draw rows year) (plot-county-map \'() :data rows :fill "v" :states "NY"))')
        if lisp_widgets_missing():
            return
        self.run_lisp('(column-slider t "year" draw)')
        self.assertEqual([(spec["fill"]["min"], spec["fill"]["max"]) for spec in self.specs], [(5.0, 50.0)] * 2)
        self.run_lisp('(column-slider t "year" (lambda (rows year) (plot-county-map \'() :data rows :fill "v" '
                      ':states "NY" :fill-max 10)))')
        self.assertEqual((self.specs[-1]["fill"]["min"], self.specs[-1]["fill"]["max"]), (5.0, 10))

    def test_retired_counties_are_drawn_for_their_values(self):
        # today's Connecticut has planning regions (09110); values for the old county (09001) need the old boundaries
        def county(code):
            return ([square(-72, 41)], [code, "c", code[:2], 2589988])

        def fake_download(url, cache_hours, headers, who, shown_url=None):
            if "_state_" in url:
                return shapefile_zip([([square(-73, 41, 3)], ["09"])], STATE_FIELDS)
            return shapefile_zip([county("09001" if "2021" in url else "09110")], COUNTY_FIELDS)

        with mock.patch.object(self.lisp_maps.lisp_http, "download", fake_download):
            self.run_lisp('(plot-county-map \'() :states "CT" :fill "v" :data (make-table "GEOID" #("09001") "v" #(5)))')
            spec = self.specs[-1]
            self.assertEqual(spec["fill"]["values"], [5.0])                 # the old county, and not the new region
            self.run_lisp('(plot-county-map \'() :states "CT" :fill "v" :data (make-table "GEOID" #("09110") "v" #(7)))')
            self.assertEqual(self.specs[-1]["fill"]["values"], [7.0])

    def test_countries(self):
        import lisp_world_maps
        rings = [np.array(square(0, 45, 3), dtype=float)]
        world = lisp_world_maps.world_table(
            [{"GEOID": code, "NAME": code, "shape": lisp_world_maps.lisp_maps.WorldShape(rings, code, "Europe")}
             for code in ("FRA", "KEN", "ESP")], [])
        self.env["w"] = world
        self.run_lisp('(plot-map w :color-by "gdp-per-capita" :size-by "population")')
        spec = self.specs[-1]
        self.assertEqual(spec["fill"]["values"], [7.0, 3.0, None])                    # each country's newest
        self.assertEqual(spec["fill"]["label"], "gdp per capita (World Bank, latest)")
        self.run_lisp('(plot-map w :color-by "SP.DYN.LE00.IN" :year 2023)')
        self.assertEqual(self.asked, ("SP.DYN.LE00.IN", {"start-year": 2023, "end-year": 2023}))

    def test_mistakes_and_the_list_of_statistics(self):
        self.assertLispError('(plot-county-map \'())', "give :color-by, :size-by")
        self.assertLispError('(plot-county-map \'() :color-by "population")', "give :creds")
        self.assertLispError('(plot-county-map \'() :creds "c.json" :color-by "happiness")', "no statistic")
        self.assertLispError('(plot-county-map \'() :creds "c.json" :color-by "population" :area "states")',
                             "which states")
        self.assertLispError('(plot-county-map (make-table "county" #("36001") "deposits" #(1)) :size-by "population")',
                             "with :color-by")
        self.assertLispError('(plot-map (census-shapes "county") :fill "ALAND" :color-by "population")', "not both")
        table = self.run_lisp('(map-measures)')
        names = [str(name) for name in lisp_tables.column_values(
            lisp_tables.find_column(lisp_tables.table_columns(table, "t"), "measure", "t"))]
        self.assertIn("median-household-income", names)
        self.assertIn("gdp-per-capita", names)


if __name__ == "__main__":
    unittest.main()
