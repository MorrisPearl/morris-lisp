"""The mortgage delinquency functions (lisp_mortgage_delinquency.py), from small fake CFPB files and a fake list of counties' metropolitan areas."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase
from lisp_core import LispError

import types

import lisp_house_prices
import lisp_http
import lisp_mortgage_delinquency

FILES_MONTH = "2026-03"
PAGE = ("<a href='x/CountyMortgagesPercent-90-plusDaysLate-thru-2025-12.csv'></a>"
        "<a href='x/CountyMortgagesPercent-90-plusDaysLate-thru-%s.csv'></a>" % FILES_MONTH)
MONTHS = "2025-03,2026-02,2026-03"

# {(level, measure): the file's text}. A county file has a column of states; the others don't. A county without figures has empty cells.
FILES = {
    ("County", "30-89DaysLate"): "RegionType,State,Name,FIPSCode,%s\nNational,,United States,-----,1.5,1.6,1.7\n"
                                 "County,NJ,Bergen County,'34003',1.0,1.1,1.2\n" % MONTHS,
    ("County", "90-plusDaysLate"): "RegionType,State,Name,FIPSCode,%s\nNational,,United States,-----,0.9,1.0,1.1\n"
                                   "County,NJ,Bergen County,'34003',0.5,0.6,0.8\n" % MONTHS,
    ("MetroArea", "30-89DaysLate"): "RegionType,Name,CBSACode,%s\n"
                                    'MetroArea,"New York-Newark-Jersey City, NY-NJ",35620,2.0,2.0,2.0\n'
                                    "NonMetroArea,Pennsylvania,42-non,3.0,3.0,3.0\n" % MONTHS,
    ("MetroArea", "90-plusDaysLate"): "RegionType,Name,CBSACode,%s\n"
                                      'MetroArea,"New York-Newark-Jersey City, NY-NJ",35620,1.0,1.5,1.5\n'
                                      "NonMetroArea,Pennsylvania,42-non,2.0,2.5,,\n" % MONTHS,
    ("State", "30-89DaysLate"): "RegionType,Name,FIPSCode,%s\nState,New Jersey,'34',1.8,1.8,1.8\n" % MONTHS,
    ("State", "90-plusDaysLate"): "RegionType,Name,FIPSCode,%s\nState,New Jersey,'34',0.7,0.7,0.9\n" % MONTHS,
}
# Sussex is in New York's metropolitan area; Hunterdon in one the CFPB doesn't have; Adams, PA, in none.
METROS = {"34037": ("35620", "New York-Newark-Jersey City, NY-NJ"), "34019": ("99999", "Somewhere, NJ")}
COUNTY_NAMES = {"34": [("34003", "Bergen County"), ("34037", "Sussex County"), ("34019", "Hunterdon County")]}


def fake_download(url, cache_hours, headers, name, shown_url=None, **rest):
    if url == lisp_mortgage_delinquency.DOWNLOAD_PAGE:
        return PAGE.encode()
    for (level, measure), text in FILES.items():
        if url == lisp_mortgage_delinquency.FILE_URL % (level, measure, FILES_MONTH):
            return text.encode()
    raise AssertionError("not faked: " + url)


TABLE_ROUNDING = 0.01   # the tables show hundredths of a percent

class FakeLocations:
    """In place of lisp_house_prices.BankLocations: bank 10 has branches in Bergen (3 of 4 dollars) and Sussex."""

    def __init__(self, credentials_path, certs, who):
        pass

    def lending(self, certs):
        return lisp_house_prices.Lending({"34003": (2, 3e6), "34037": (1, 1e6)}, lisp_house_prices.BRANCHES)


def columns_of(table):
    return {str(p.car): list(p.cdr.items) for p in lisp_core.pairs_to_list(table)}


class TestMortgageDelinquency(LispTestCase):

    def setUp(self):
        super().setUp()
        lisp_mortgage_delinquency._loaded.clear()
        self.addCleanup(lisp_mortgage_delinquency._loaded.clear)
        for target, name, fake in ((lisp_http, "download", fake_download),
                                   (lisp_mortgage_delinquency, "county_metros", lambda who: METROS),
                                   (lisp_mortgage_delinquency, "county_names", lambda who: COUNTY_NAMES),
                                   (lisp_house_prices, "BankLocations", FakeLocations)):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def latest(self, place):
        """The last row's two percents for a place."""
        columns = columns_of(self.run_lisp('(mortgage-delinquency "%s")' % place))
        return columns["30-89 days late %"][-1], columns["90+ days late %"][-1]

    def test_a_place_by_its_name_or_code(self):
        self.assertEqual(self.latest("Bergen County, NJ"), (1.2, 0.8))
        self.assertEqual(self.latest("34003"), (1.2, 0.8))
        self.assertEqual(self.latest("NJ"), (1.8, 0.9))
        self.assertEqual(self.latest("New Jersey"), (1.8, 0.9))
        self.assertEqual(self.latest("US"), (1.7, 1.1))
        self.assertEqual(self.latest("35620"), (2.0, 1.5))
        self.assertEqual(self.latest("New York-Newark-Jersey City, NY-NJ"), (2.0, 1.5))

    def test_every_month_and_from(self):
        columns = columns_of(self.run_lisp('(mortgage-delinquency "Bergen County, NJ")'))
        self.assertEqual([str(m) for m in columns["month"]], MONTHS.split(","))
        columns = columns_of(self.run_lisp('(mortgage-delinquency "Bergen County, NJ" :from "2026-02")'))
        self.assertEqual([str(m) for m in columns["month"]], ["2026-02", "2026-03"])

    def test_a_county_without_figures_is_given_its_metros_or_its_states(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(self.latest("Sussex County, NJ"), (2.0, 1.5))      # its metropolitan area's
        self.assertIn("these are those of New York-Newark-Jersey City", said.getvalue())
        self.assertEqual(self.latest("Hunterdon County, NJ"), (1.8, 0.9))       # its metropolitan area has none: New Jersey's
        columns = columns_of(self.run_lisp('(mortgage-delinquency "42001")'))   # in no metropolitan area: rural Pennsylvania's
        self.assertEqual(columns["30-89 days late %"][-1], 3.0)
        self.assertTrue(math.isnan(columns["90+ days late %"][-1]))           # (that month's cell is empty)

    def test_what_is_not_there_says_so(self):
        for source, message in (('(mortgage-delinquency "Atlantis")', "no one place"), ('(mortgage-delinquency "99001")', "no county"),
                                ('(mortgage-delinquency "NJ" :from "soon")', "a month is")):
            with self.assertRaisesRegex(LispError, message):
                self.run_lisp(source)

    def test_places(self):
        columns = columns_of(self.run_lisp('(mortgage-delinquency-places "sussex")'))
        self.assertEqual([str(x) for x in columns["place"]], ["Sussex County, NJ"])
        self.assertEqual([str(x) for x in columns["figures of"]], ["New York-Newark-Jersey City, NY-NJ"])

    def test_the_report_for_three_statement_model_and_compare_companies(self):
        lending = FakeLocations(None, None, "test").lending({10})
        lending_report = types.SimpleNamespace(lending=lending)
        report, note = lisp_mortgage_delinquency.report_for_company(lending_report, "TEST", "test")
        self.assertEqual(note, "")
        self.assertEqual([(row.county, row.state, row.share) for row in report.rows], [("Bergen County", "NJ", 75.0), ("Sussex County", "NJ", 25.0)])
        self.assertEqual(report.rows[1].figures_of, "New York-Newark-Jersey City, NY-NJ")
        self.assertAlmostEqual(report.overall.late_90, 0.75 * 0.8 + 0.25 * 1.5)
        self.assertEqual(report.national.figures_of, "United States")
        self.assertEqual(report.month, "2026-03")
        self.assertEqual(lisp_mortgage_delinquency.report_for_company(types.SimpleNamespace(), "TEST", "test"), (None, ""))

    def test_a_banks_counties_are_weighted_by_dollars(self):
        columns = columns_of(self.run_lisp('(bank-mortgage-delinquency "c" 10)'))
        self.assertEqual([str(x) for x in columns["county"]], ["Bergen County", "Sussex County", "all"])
        self.assertEqual([str(x) for x in columns["figures of"]], ["Bergen County, NJ", "New York-Newark-Jersey City, NY-NJ", "as of 2026-03"])
        # The table shows hundredths, so allow for the rounding.
        self.assertAlmostEqual(columns["30-89 days late %"][-1], 0.75 * 1.2 + 0.25 * 2.0, delta=TABLE_ROUNDING)
        self.assertAlmostEqual(columns["90+ days late %"][-1], 0.75 * 0.8 + 0.25 * 1.5, delta=TABLE_ROUNDING)
        self.assertAlmostEqual(columns["90+ change 1yr"][-1], 0.75 * (0.8 - 0.5) + 0.25 * (1.5 - 1.0), delta=TABLE_ROUNDING)
        self.assertEqual(list(columns["share %"]), [75.0, 25.0, 100.0])


if __name__ == "__main__":
    unittest.main()
