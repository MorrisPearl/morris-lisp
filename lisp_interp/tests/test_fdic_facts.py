"""Statements from the FDIC's Call Reports (lisp_fdic_facts.py): the Call Reports of a holding company's banks, added up
and laid out as the SEC's facts; three-statement-model and compare-companies from them (:source), and their falling back
to them for a bank the SEC hasn't, or whose SEC facts lack a bank's lines -- with a fake FDIC, SEC, and Google.

The fake holding company has two banks, the second half the size of the first, each filing a Call Report every quarter
from 2019 to September 2026: its balances grow 5% a year, and its income for the year to date is a quarter of a year's
for each quarter gone.
"""

import datetime

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase

import lisp_fdic
import lisp_fdic_facts as ff
import lisp_financial_compare as fc
import lisp_financial_model as fm
import lisp_google
import lisp_house_prices
import lisp_schwab
import lisp_sec
from lisp_core import LispError, NETWORK, lisp_error_of_kind
from sheet_formulas import Sheets

LATEST = "20260930"
SHARES = 2_000_000
GROWTH = 1.05                       # a year, of every balance


def quarter_ends():
    return [("%d%s" % (year, month_day)) for year in range(2019, 2027) for month_day in ("0331", "0630", "0930", "1231")
            if "%d%s" % (year, month_day) <= LATEST]


def call_report(cert, date, scale):
    """One bank's Call Report (the FDIC's thousands): a bank of about $500 million in 2019, times scale."""
    year, month = int(date[:4]), int(date[4:6])
    size = scale * GROWTH ** (year - 2019 + month / 12)
    quarters = month // 3
    year_to_date = lambda amount_a_year: amount_a_year * size * quarters / 4
    assets = 500000 * size
    report = {"CERT": cert, "REPDTE": date,
              "INTINC": year_to_date(25000), "ILNLS": year_to_date(20000), "EINTEXP": year_to_date(8000),
              "EDEP": year_to_date(6000), "ELNATR": year_to_date(1000), "NONII": year_to_date(3000),
              "NONIX": year_to_date(12000), "DRLNLS": year_to_date(900), "CRLNLS": year_to_date(100),
              "NTLNLS": year_to_date(800), "PTAXNETINC": year_to_date(7000), "ITAX": year_to_date(1500),
              "NETINC": year_to_date(5500), "EQCDIV": year_to_date(2000), "EQCDIVP": 0,
              "CHBAL": 0.05 * assets, "SCAF": 0.15 * assets, "SCHA": 0.05 * assets, "SCAA": 0.16 * assets, "SCHF": 0.045 * assets,
              "LNLSGR": 0.70 * assets,
              "LNLSNET": 0.69 * assets, "LNATRES": 0.01 * assets, "DEP": 0.85 * assets, "FREPP": 0.0,
              "OTHBOR": 0.03 * assets, "SUBND": 0.0, "ASSET": assets, "LIAB": 0.90 * assets, "EQ": 0.10 * assets,
              "EQTOT": 0.10 * assets, "LIABEQ": assets, "INTANGW": 0.01 * assets, "INTAN": 0.012 * assets, "EQPP": 0.0}
    return report


REPORTS = [call_report(cert, date, scale) for cert, scale in ((101, 1.0), (102, 0.5)) for date in quarter_ends()]


def made_facts(shares=SHARES):
    return ff.facts_from_reports(ff.summed_reports(REPORTS), "ALPHA BCORP INC", shares)


class TestFacts(unittest.TestCase):

    def test_the_banks_are_added_up_in_dollars(self):
        summed = ff.summed_reports(REPORTS)
        self.assertAlmostEqual(summed[LATEST]["ASSET"], 1000 * (REPORTS[-1]["ASSET"] + REPORTS[len(REPORTS) // 2 - 1]["ASSET"]),
                               places=2)
        self.assertAlmostEqual(summed[LATEST]["INTAN-INTANGW"],
                               1000 * 0.002 * (REPORTS[-1]["ASSET"] + REPORTS[len(REPORTS) // 2 - 1]["ASSET"]), places=2)

    def test_a_date_not_every_bank_reported_is_left_out(self):
        # bank 103 opened in 2025 (left out before), and its September 2026 report isn't in yet
        newer = [call_report(103, date, 0.2) for date in quarter_ends() if "20250331" <= date < LATEST]
        summed = ff.summed_reports(REPORTS + newer)
        self.assertIn("20190331", summed)
        self.assertAlmostEqual(summed["20190331"]["ASSET"], ff.summed_reports(REPORTS)["20190331"]["ASSET"], places=2)
        self.assertGreater(summed["20250630"]["ASSET"], ff.summed_reports(REPORTS)["20250630"]["ASSET"])
        self.assertNotIn(LATEST, summed)

    def test_the_periods_are_calendar_years_and_quarters(self):
        facts = made_facts()
        years = [p.end for p in lisp_sec.fiscal_years(facts)]
        self.assertEqual(years[0], datetime.date(2025, 12, 31))
        self.assertEqual(len(years), 7)                                     # 2019 to 2025
        quarters = lisp_sec.fiscal_quarters(facts)
        self.assertEqual([(q.end, q.fiscal_period) for q in quarters[:4]],
                         [(datetime.date(2026, 9, 30), "Q3"), (datetime.date(2026, 6, 30), "Q2"),
                          (datetime.date(2026, 3, 31), "Q1"), (datetime.date(2025, 12, 31), "Q4")])

    def test_the_bank_model_reads_a_year_and_a_quarter(self):
        facts = made_facts()
        bank = fm.templates()["bank"]
        years = list(reversed(lisp_sec.chosen_periods(facts, {"period": "annual", "count": 2}, "test")))
        reported = fm.Reported(facts, years, bank.items)
        self.assertEqual(bank.missing_lines(reported), [])
        size_2025 = GROWTH ** (2025 - 2019 + 1) * 1.5                        # (both banks, at December 2025)
        self.assertAlmostEqual(reported.values["net-income"][-1], 5.5 * size_2025, places=6)     # (millions)
        self.assertAlmostEqual(reported.values["deposits"][-1], 0.85 * 500 * size_2025, places=6)
        self.assertEqual(reported.values["shares-diluted"][-1], SHARES / 1e6)
        quarters = list(reversed(lisp_sec.chosen_periods(facts, {"period": "quarterly", "count": 2}, "test")))
        reported = fm.Reported(facts, quarters, bank.items)
        size_q3 = GROWTH ** (2026 - 2019 + 9 / 12) * 1.5
        size_q2 = GROWTH ** (2026 - 2019 + 6 / 12) * 1.5
        # the third quarter alone: the year to date at September less the year to date at June
        self.assertAlmostEqual(reported.values["net-income"][-1], 5.5 * (size_q3 * 3 / 4 - size_q2 * 2 / 4), places=6)

    def test_unrealized_gains_are_what_the_securities_are_worth_less_their_cost(self):
        history = fm.build_model(made_facts(), "ALPHA", "annual", 3, 2, "check", None, "bank").h
        for i, assets in enumerate(history.total_assets):
            self.assertAlmostEqual(history.available_for_sale_gain[i], -0.01 * assets)
            self.assertAlmostEqual(history.held_to_maturity_gain[i], -0.005 * assets)

    def test_the_bank_model_reads_half_years(self):
        facts = made_facts()
        bank = fm.templates()["bank"]
        halves = list(reversed(lisp_sec.chosen_periods(facts, {"period": "semiannual", "count": 2}, "test")))
        self.assertEqual([(h.end, h.fiscal_period) for h in halves],
                         [(datetime.date(2025, 12, 31), "H2"), (datetime.date(2026, 6, 30), "H1")])
        reported = fm.Reported(facts, halves, bank.items)
        size = lambda month: GROWTH ** (2025 - 2019 + month / 12) * 1.5
        # July to December 2025: the year less the first six months; then the six months to June 2026
        self.assertAlmostEqual(reported.values["net-income"][0], 5.5 * (size(12) - size(6) / 2), places=6)
        self.assertAlmostEqual(reported.values["net-income"][1], 5.5 * size(18) / 2, places=6)
        self.assertEqual(reported.values["shares-diluted"], [SHARES / 1e6] * 2)

    def test_every_quarter_has_the_shares(self):
        facts = made_facts()
        quarters = list(reversed(lisp_sec.chosen_periods(facts, {"period": "quarterly", "count": 4}, "test")))
        reported = fm.Reported(facts, quarters, fm.templates()["bank"].items)
        self.assertEqual(reported.values["shares-diluted"], [SHARES / 1e6] * 4)

    def test_the_last_four_quarters_are_the_four_quarters_added_up(self):
        facts = made_facts()
        bank = fm.templates()["bank"]
        quarters = lisp_sec.chosen_periods(facts, {"period": "quarterly", "count": 4}, "test")
        by_quarter = fm.Reported(facts, quarters, bank.items).values
        amounts = fc.FourQuartersAmounts(facts, bank)
        self.assertEqual(amounts.end, datetime.date(2026, 9, 30))
        self.assertAlmostEqual(amounts.value(lambda h, i: h.net_income[i]), sum(by_quarter["net-income"]), places=6)
        self.assertAlmostEqual(amounts.value(lambda h, i: h.dividends[i]), -sum(by_quarter["dividends-paid"]), places=6)
        self.assertEqual(amounts.value(lambda h, i: h.shares[i]), SHARES / 1e6)
        self.assertEqual(amounts.from_the_year, [])

    def test_without_shares_there_are_no_share_lines(self):
        concepts = made_facts(shares=None)["facts"]["us-gaap"]
        self.assertNotIn("WeightedAverageNumberOfDilutedSharesOutstanding", concepts)


class FdicTestCase(LispTestCase):
    """The fake FDIC has ALPHA (certificates 101 and 102); the SEC knows only the companies in self.sec."""

    def setUp(self):
        super().setUp()
        self.sec = {}
        self.written = []

        def fake_fdic_company(credentials_path, company, who):
            if str(company).upper() not in ("ALPHA", "101") and not isinstance(company, lisp_core.Pair):
                raise LispError("%s: the FDIC has no bank for %s" % (who, company))
            return ff.FdicCompany(made_facts(), [(101, "Alpha Bank"), (102, "Alpha Bank West")],
                                  "ALPHA BCORP INC's numbers are the FDIC's Call Reports.")

        def fake_company_facts(credentials_path, company, who):
            if str(company).upper() not in self.sec:
                raise LispError("%s: the SEC has no company with the ticker %s" % (who, company))
            return self.sec[str(company).upper()]

        for target, name, fake in (
                (ff, "fdic_company", fake_fdic_company),
                (lisp_sec, "company_facts", fake_company_facts),
                (fm, "company_industry", lambda creds, company, who: (6022, "State commercial banks")),
                (lisp_house_prices, "company_certs", lambda creds, name, ticker, certs, who: set(certs or [])),
                (lisp_schwab, "market_is_open", lambda: False),
                (lisp_schwab, "api_get", lambda creds, path, who, parameters: {}),
                (fm, "fed_funds_finder", lambda who: (lambda periods: (None, ""))),
                (lisp_google, "google_workbook",
                 lambda creds, title, sheets: self.written.append((title, sheets)) or "https://sheet")):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.env[lisp_core.Symbol("creds")] = lisp_core.LispString("creds.json")

    def notes(self):
        _, tabs = self.written[-1]
        cells = {tab["name"]: tab["cells"] for tab in tabs}["Notes"]
        return " ".join(str(row[0][0] if isinstance(row[0], (list, tuple)) else row[0]) for row in cells if row and row[0])

    def formula_errors(self):
        _, tabs = self.written[-1]
        sheets = Sheets(tabs)
        errors = []
        for tab in tabs:
            for r, row in enumerate(tab["cells"]):
                for c, cell in enumerate(row or []):
                    if cell is not None:
                        try:
                            sheets.value(tab["name"], r, c)
                        except Exception as problem:            # noqa: BLE001 -- any error in a formula
                            errors.append((tab["name"], r + 1, c + 1, str(problem)))
        return errors


class TestWhereFrom(FdicTestCase):

    def test_a_bank_the_sec_hasnt_is_read_from_the_fdic(self):
        data = fm.company_data("creds.json", "ALPHA", "auto", "test")
        self.assertEqual(data.fdic_certs, [101, 102])
        self.assertEqual(fm.kind_for_industry(data.sic), "bank")

    def test_with_source_sec_it_is_an_error(self):
        with self.assertRaises(LispError):
            fm.company_data("creds.json", "ALPHA", "sec", "test")

    def test_a_certificate_number_is_the_fdics(self):
        self.assertEqual(fm.company_data("creds.json", 101, "auto", "test").fdic_certs, [101, 102])

    def test_neither_having_it_says_both(self):
        with self.assertRaises(LispError) as raised:
            fm.company_data("creds.json", "NOPE", "auto", "test")
        self.assertIn("the SEC has no company with the ticker NOPE; and the FDIC has no bank for NOPE", str(raised.exception))

    def test_a_network_error_is_not_taken_for_a_company_the_sec_hasnt(self):
        def unreachable(credentials_path, company, who):
            raise lisp_error_of_kind("%s: couldn't download the SEC's list" % who, NETWORK)
        with mock.patch.object(lisp_sec, "company_facts", unreachable):
            with self.assertRaises(LispError) as raised:
                fm.company_data("creds.json", "ALPHA", "auto", "test")
        self.assertEqual(raised.exception.kind, NETWORK)

    def test_a_bad_source_is_an_error(self):
        self.assertLispError('(three-statement-model creds "ALPHA" :source "edgar")', ':source is "auto", "sec", or "fdic"')


class TestWhichBank(unittest.TestCase):
    """A ticker that small-bank-screen has no banks for."""

    MORTON = {"CERT": 18429, "NAME": "Morton Town Bank", "NAMEHCR": "HOMETOWN CMTY BCORP", "ACTIVE": 1}

    def setUp(self):
        self.schwab_name = "MADISON CNTY FINL IN"
        madison = mock.Mock(certs=[31999], ticker=None, foreign=False)
        madison.name = "MADISON COUNTY FINANCIAL INC"

        def fake_quotes(credentials_path, tickers, who):
            return {t: mock.Mock(description=self.schwab_name) for t in tickers} if self.schwab_name else {}

        for target, name, fake in ((ff, "bank_groups_with_tickers", lambda creds, who: [madison]),
                                   (ff.lisp_bank_screen, "schwab_quotes", fake_quotes),
                                   (ff.lisp_fdic, "find_banks", lambda creds, text, who: [self.MORTON])):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_the_bank_with_schwabs_name_for_the_ticker(self):
        self.assertEqual(ff.banks_of("creds.json", "MCBK", "test"), ([(31999, "")], "MADISON COUNTY FINANCIAL INC"))

    def test_no_bank_of_that_name_is_an_error_not_a_look_alike(self):
        self.schwab_name = "SOME OTHER COMPANY"
        with self.assertRaises(LispError):
            ff.banks_of("creds.json", "MCBK", "test")

    def test_without_schwab_a_look_alike_is_not_taken(self):
        self.schwab_name = None
        with self.assertRaises(LispError):
            ff.banks_of("creds.json", "MCBK", "test")

    def test_without_schwab_a_word_of_a_banks_name_is_taken(self):
        self.schwab_name = None
        self.assertEqual(ff.banks_of("creds.json", "Town", "test"), ([(18429, "Town")], "Town"))


class TestIncomeToCommon(unittest.TestCase):

    def test_four_quarters_from_net_income_when_only_the_year_has_it(self):
        # First Internet Bancorp: the year a loss of 35.168, the four quarters a profit of 14.984, no preferred stock
        values = {"income-to-common": [-35.168, -35.168], "net-income": [-35.168, 14.984]}
        fc.income_to_common_of_four_quarters(values, {"income-to-common"})
        self.assertAlmostEqual(values["income-to-common"][1], 14.984)

    def test_the_years_preferred_dividends_are_taken_off(self):
        values = {"income-to-common": [8.0, 8.0], "net-income": [10.0, 20.0]}
        fc.income_to_common_of_four_quarters(values, {"income-to-common"})
        self.assertAlmostEqual(values["income-to-common"][1], 18.0)

    def test_one_reported_for_the_four_quarters_is_left_alone(self):
        values = {"income-to-common": [8.0, 9.0], "net-income": [10.0, 20.0]}
        fc.income_to_common_of_four_quarters(values, set())
        self.assertEqual(values["income-to-common"][1], 9.0)


class TestModels(FdicTestCase):

    def test_a_banks_model_from_its_call_reports(self):
        self.run_lisp('(three-statement-model creds "ALPHA" :fdic #f)')
        title, tabs = self.written[-1]
        self.assertEqual(title, "ALPHA BCORP INC annual model")
        self.assertIn("Valuation", [tab["name"] for tab in tabs])
        self.assertEqual(self.formula_errors(), [])
        notes = self.notes()
        self.assertIn("from its banks' Call Reports to the FDIC", notes)
        self.assertIn("ALPHA BCORP INC's numbers are the FDIC's Call Reports.", notes)

    def test_quarterly_too(self):
        self.run_lisp('(three-statement-model creds "ALPHA" :period "quarterly" :fdic #f)')
        self.assertEqual(self.formula_errors(), [])

    def test_by_half_years_too(self):
        self.run_lisp('(three-statement-model creds "ALPHA" :period "semiannual" :fdic #f)')
        self.assertEqual(self.formula_errors(), [])

    def test_a_bank_whose_sec_facts_lack_a_banks_lines_falls_back_to_the_fdic(self):
        self.sec["ALPHA"] = {"cik": 1, "entityName": "Alpha Bancorp", "facts": made_facts()["facts"]}
        del self.sec["ALPHA"]["facts"]["us-gaap"]["Deposits"]                  # (as small banks' SEC facts often are)
        self.run_lisp('(three-statement-model creds "ALPHA" :fdic #f)')
        self.assertIn("can't be modeled as a bank's", self.notes())
        self.assertIn("from its banks' Call Reports to the FDIC", self.notes())
        self.assertEqual(self.formula_errors(), [])

    def test_without_shares_the_per_share_values_are_blank_not_errors(self):
        with mock.patch.object(ff, "fdic_company", lambda creds, company, who: ff.FdicCompany(
                made_facts(shares=None), [(101, "Alpha Bank")], "No shares.")):
            self.run_lisp('(three-statement-model creds 101 :fdic #f)')
        self.assertEqual(self.formula_errors(), [])


class TestComparison(FdicTestCase):

    def test_a_bank_that_has_filed_no_annual_report_yet_is_read_from_the_fdic(self):
        new_bank = {"cik": 3, "entityName": "Alpha Bancorp", "facts": {"us-gaap": {
            name: {"units": {unit: [fact for fact in facts if fact["form"] == "10-Q"] for unit, facts in entry["units"].items()}}
            for name, entry in made_facts()["facts"]["us-gaap"].items()}}}
        self.sec["ALPHA"] = new_bank
        self.sec["BETA"] = {"cik": 2, "entityName": "Beta Bancorp", "facts": made_facts()["facts"]}
        for period in ("quarterly", "annual"):
            self.run_lisp('(compare-companies creds \'("ALPHA" "BETA") :period "%s" :prices #f)' % period)
            self.assertEqual(self.formula_errors(), [])
            self.assertIn("ALPHA: the SEC has quarterly reports (10-Qs) from this company but no annual report (10-K) yet, and its "
                          "fiscal years and quarters are worked out from its annual reports, so its banks' Call Reports are used.",
                          self.notes())
        # from the SEC alone, it can't be read
        self.assertLispError('(compare-companies creds \'("ALPHA" "BETA") :source "sec")',
                             "ALPHA: the SEC has quarterly reports (10-Qs) from this company but no annual report (10-K) yet")

    def test_banks_compared_from_the_fdic_with_a_note(self):
        self.sec["BETA"] = {"cik": 2, "entityName": "Beta Bancorp", "facts": made_facts()["facts"]}
        self.run_lisp('(compare-companies creds \'("ALPHA" "BETA") :basis "assets" :prices #f)')
        self.assertEqual(self.formula_errors(), [])
        notes = self.notes()
        self.assertIn("ALPHA BCORP INC's numbers are the FDIC's Call Reports.", notes)
        self.assertIn(':source "fdic"', notes)              # (the others are the SEC's: how to put all on one footing)

    def test_a_quarterly_comparison_has_a_price_to_earnings(self):
        self.run_lisp('(compare-companies creds \'("ALPHA" 101) :source "fdic" :period "quarterly" :prices \'(20 20))')
        _, tabs = self.written[-1]
        cells, sheets = tabs[0]["cells"], Sheets(tabs)
        values = {str(row[0][0]).split(" (")[0]: sheets.value(tabs[0]["name"], n, 1) for n, row in enumerate(cells) if row and row[0]}
        self.assertEqual(values["Diluted shares, millions"], SHARES / 1e6)
        self.assertGreater(values["Price / earnings per share of the last four quarters"], 0)
        self.assertEqual(self.formula_errors(), [])

    def test_a_half_year_comparison(self):
        self.run_lisp('(compare-companies creds \'("ALPHA" 101) :source "fdic" :period "semiannual" :prices \'(20 20))')
        self.assertIn("semiannual", self.written[-1][0])
        self.assertIn("H1 FY2026", str(self.written[-1][1][0]["cells"]))
        self.assertEqual(self.formula_errors(), [])

    def test_with_source_fdic_every_bank_is_the_fdics(self):
        self.run_lisp('(compare-companies creds \'("ALPHA" 101) :source "fdic" :prices #f)')
        self.assertNotIn(':source "fdic"', self.notes())


if __name__ == "__main__":
    unittest.main()
