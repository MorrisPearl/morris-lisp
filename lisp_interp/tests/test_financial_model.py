"""The three-statement model (lisp_financial_model.py), the segments it can use (lisp_sec_segments.py),
and the spreadsheets lisp_google.google_workbook writes: a made-up company's facts and filings, and a fake
Google -- no network. sheet_formulas.py works out the formulas of the sheets as Google would, which is how
these tests know the model balances."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import re

import lisp_financial_model as fm
import lisp_google
import lisp_sec
import lisp_sec_segments
from sheet_formulas import Sheets

MILLION = 1e6


# ---------------------------------------------------------------------------
# A made-up company
# ---------------------------------------------------------------------------

def made_up_facts(years=(2021, 2022, 2023), quarterly=False):
    """SEC company facts for ABC Inc., whose fiscal year is the calendar year: each statement line a
    number for every year (a 10-K) -- and, from 2022 on, for each quarter (10-Qs; the fourth quarter is the
    year less nine months) when `quarterly`. Revenue grows 10% a year; the cost of revenue is 60% of it;
    and there are balance sheet and cash flow items that the model has no line for, which end up in its 'other' lines."""
    def usd(*facts):
        return {"label": "", "units": {"USD": list(facts)}}

    def shares(*facts):
        return {"label": "", "units": {"shares": list(facts)}}

    def flow(start, end, value, form, filed, fy, fp, accn):
        return {"start": start, "end": end, "val": value, "form": form, "filed": filed, "fy": fy, "fp": fp,
                "accn": accn}

    def balance(end, value, form, filed, fy, fp, accn):
        return {"end": end, "val": value, "form": form, "filed": filed, "fy": fy, "fp": fp, "accn": accn}

    # a year's amounts, from its year number: the base of each line, grown 10% a year
    def amounts(year):
        grow = 1.1 ** (year - 2021)
        return {
            "revenue": 1000 * grow, "cost": 600 * grow, "rnd": 50 * grow, "sga": 120 * grow,
            "operating": 1000 * grow - 600 * grow - 50 * grow - 120 * grow - 30 * grow,     # 30 other expenses
            "interest": 20, "pretax": 1000 * grow - 600 * grow - 50 * grow - 120 * grow - 30 * grow - 20 + 8,
            "tax": 40 * grow, "shares": 100 - (year - 2021), "da": 40 * grow, "sbc": 15 * grow,
            "capex": 60 * grow, "dividends": 25, "buybacks": 50,
            "cash": 200 + 20 * (year - 2021), "receivables": 120 * grow, "inventory": 80 * grow, "ppe": 400 + 10 * (year - 2021),
            "goodwill": 150, "payable": 70 * grow, "current_debt": 30, "long_debt": 300 - 10 * (year - 2021),
        }

    facts = {}

    def add(concept, fact):
        facts.setdefault(concept, []).append(fact)

    def year_facts(year, form, filed, accn):
        a = amounts(year)
        start, end = "%d-01-01" % year, "%d-12-31" % year
        net_income = a["pretax"] - a["tax"]
        total_current = a["cash"] + a["receivables"] + a["inventory"] + 25
        total_assets = total_current + a["ppe"] + a["goodwill"] + 60
        equity = 350 + 40 * (year - 2021)
        current_liabilities = a["payable"] + a["current_debt"] + 45
        liabilities = total_assets - equity
        cf = (form, filed, year, "FY", accn)
        for concept, value in (
                ("Revenues", a["revenue"]), ("CostOfRevenue", a["cost"]), ("ResearchAndDevelopmentExpense", a["rnd"]),
                ("SellingGeneralAndAdministrativeExpense", a["sga"]), ("OperatingIncomeLoss", a["operating"]),
                ("InterestExpense", a["interest"]),
                ("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", a["pretax"]),
                ("IncomeTaxExpenseBenefit", a["tax"]), ("NetIncomeLoss", net_income),
                ("DepreciationDepletionAndAmortization", a["da"]), ("ShareBasedCompensation", a["sbc"]),
                ("PaymentsToAcquirePropertyPlantAndEquipment", a["capex"]), ("PaymentsOfDividends", a["dividends"]),
                ("PaymentsForRepurchaseOfCommonStock", a["buybacks"]),
                ("NetCashProvidedByUsedInOperatingActivities", net_income + a["da"] + a["sbc"] - 25),
                ("NetCashProvidedByUsedInInvestingActivities", -a["capex"] - 15),
                ("NetCashProvidedByUsedInFinancingActivities", -a["dividends"] - a["buybacks"] - 10)):
            add(concept, flow(start, end, value * MILLION, *cf))
        add("WeightedAverageNumberOfDilutedSharesOutstanding", flow(start, end, a["shares"] * MILLION, *cf))
        for concept, value in (
                ("CashAndCashEquivalentsAtCarryingValue", a["cash"]), ("AccountsReceivableNetCurrent", a["receivables"]),
                ("InventoryNet", a["inventory"]), ("AssetsCurrent", total_current),
                ("PropertyPlantAndEquipmentNet", a["ppe"]), ("Goodwill", a["goodwill"]), ("Assets", total_assets),
                ("AccountsPayableCurrent", a["payable"]), ("DebtCurrent", a["current_debt"]),
                ("LiabilitiesCurrent", current_liabilities), ("LongTermDebtNoncurrent", a["long_debt"]),
                ("Liabilities", liabilities), ("StockholdersEquity", equity),
                ("LiabilitiesAndStockholdersEquity", total_assets)):
            add(concept, balance(end, value * MILLION, *cf))

    for year in years:
        year_facts(year, "10-K", "%d-02-15" % (year + 1), "k%d" % year)
    if quarterly:
        # quarters of the later years: a quarter's lines are the year's, shared 22, 24, 26, 28%
        shares_of_year = [0.22, 0.24, 0.26, 0.28]
        flow_concepts = ["Revenues", "CostOfRevenue", "ResearchAndDevelopmentExpense",
                         "SellingGeneralAndAdministrativeExpense", "OperatingIncomeLoss", "InterestExpense",
                         "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                         "IncomeTaxExpenseBenefit", "NetIncomeLoss", "DepreciationDepletionAndAmortization",
                         "ShareBasedCompensation", "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsOfDividends",
                         "PaymentsForRepurchaseOfCommonStock", "NetCashProvidedByUsedInOperatingActivities",
                         "NetCashProvidedByUsedInInvestingActivities", "NetCashProvidedByUsedInFinancingActivities"]
        for year in years:
            if year == years[0]:
                continue
            annual = {c: next(f["val"] for f in facts[c] if f["end"] == "%d-12-31" % year and f["start"] == "%d-01-01" % year)
                      for c in flow_concepts}
            ends = ["%d-03-31" % year, "%d-06-30" % year, "%d-09-30" % year]
            starts = ["%d-01-01" % year, "%d-04-01" % year, "%d-07-01" % year]
            for quarter in range(3):
                cf = ("10-Q", "%d-%02d-20" % (year, 4 + 3 * quarter), year, "Q%d" % (quarter + 1), "q%d%d" % (year, quarter + 1))
                for concept in flow_concepts:
                    add(concept, flow(starts[quarter], ends[quarter], annual[concept] * shares_of_year[quarter], *cf))
                    if quarter == 1:           # the second 10-Q also has the six months
                        add(concept, flow("%d-01-01" % year, ends[1], annual[concept] * sum(shares_of_year[:2]), *cf))
                    if quarter == 2:           # the third 10-Q also has the nine months
                        add(concept, flow("%d-01-01" % year, ends[2], annual[concept] * sum(shares_of_year[:3]), *cf))
                add("WeightedAverageNumberOfDilutedSharesOutstanding", flow(starts[quarter], ends[quarter],
                                                                            (100 - (year - 2021)) * MILLION, *cf))
                # a balance sheet in each quarter: the year's end, a little changed
                for concept in [f for f in facts if f in (
                        "CashAndCashEquivalentsAtCarryingValue", "AccountsReceivableNetCurrent", "InventoryNet",
                        "AssetsCurrent", "PropertyPlantAndEquipmentNet", "Goodwill", "Assets", "AccountsPayableCurrent",
                        "DebtCurrent", "LiabilitiesCurrent", "LongTermDebtNoncurrent", "Liabilities", "StockholdersEquity",
                        "LiabilitiesAndStockholdersEquity")]:
                    base = next(f["val"] for f in facts[concept] if f["end"] == "%d-12-31" % year)
                    previous = next(f["val"] for f in facts[concept] if f["end"] == "%d-12-31" % (year - 1))
                    add(concept, balance(ends[quarter], previous + (base - previous) * (quarter + 1) / 4, *cf))
    taxonomy = {}
    for concept, items in facts.items():
        taxonomy[concept] = shares(*items) if concept.startswith("WeightedAverage") else usd(*items)
    return {"cik": 4321, "entityName": "ABC Inc.", "facts": {"us-gaap": taxonomy}}


def build(period="annual", history=3, forecast=3, segments=None, quarterly_facts=False):
    facts = made_up_facts(quarterly=quarterly_facts or period != "annual")
    finder = None if segments is None else (lambda periods, totals: (segments(totals), "test segments"))
    return fm.build_model(facts, "ABC", period, history, forecast, "test", finder)


def evaluated(model):
    return Sheets(model.sheets())


def value(sheets, model, tab, key, i):
    """What the cell of this line, in period i (counted from the first), works out to."""
    row = model.layouts[tab].row_of[key]
    return sheets.value(tab, row - 1, fm.period_column(tab, i))


def set_input(sheets, model, tab, key, i, number):
    """Type a number into an assumption's cell, as a person would."""
    row = model.layouts[tab].row_of[key]
    sheets.cells[tab][(row - 1, fm.period_column(tab, i))] = number
    sheets.worked_out.clear()


# ---------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------

class TestModelFromReportedNumbers(LispTestCase):

    def setUp(self):
        super().setUp()
        self.model = build()
        self.sheets = evaluated(self.model)

    def v(self, tab, key, i):
        return value(self.sheets, self.model, tab, key, i)

    def test_there_are_the_statements_the_dcf_the_sensitivity_tabs_and_the_notes_with_the_periods_in_the_same_columns(self):
        tabs = self.model.sheets()
        self.assertEqual([t["name"] for t in tabs],
                         ["Assumptions", "Income Statement", "Balance Sheet", "Cash Flow", "Quality and Risk", "DCF", "Sensitivity",
                          "Distributions", "Sensitivity Macro", "Notes"])
        self.assertEqual(self.model.labels, ["FY2021", "FY2022", "FY2023", "FY2024E", "FY2025E", "FY2026E"])
        for tab in tabs[:4]:
            self.assertEqual([cell[0] for cell in tab["cells"][2][1:]], ["History"] + self.model.labels)
        self.assertEqual([cell[1][0] for cell in tabs[1]["cells"][4][2:]], ["italic"] * 6)
        self.assertEqual([cell[0] for cell in tabs[1]["cells"][4][2:]], [-3, -2, -1, 0, 1, 2])       # (the period numbers)
        self.assertEqual(self.model.ends[3:], [datetime.date(2024, 12, 31), datetime.date(2025, 12, 31),
                                               datetime.date(2026, 12, 31)])

    def test_the_subtotals_of_the_reported_periods_are_the_companys(self):
        for i, year in enumerate((2021, 2022, 2023)):
            grow = 1.1 ** (year - 2021)
            self.assertAlmostEqual(self.v("Income Statement", "revenue", i), 1000 * grow)
            self.assertAlmostEqual(self.v("Income Statement", "gross-profit", i), 400 * grow)
            self.assertAlmostEqual(self.v("Income Statement", "operating-income", i), 200 * grow)
            self.assertAlmostEqual(self.v("Income Statement", "other-operating", i), 30 * grow)
            self.assertAlmostEqual(self.v("Income Statement", "pretax-income", i), 200 * grow - 12)
            self.assertAlmostEqual(self.v("Income Statement", "net-income", i), 200 * grow - 12 - 40 * grow)
            self.assertAlmostEqual(self.v("Income Statement", "shares", i), 100 - i)
            self.assertAlmostEqual(self.v("Balance Sheet", "total-assets", i),
                                   self.v("Balance Sheet", "total-liabilities-and-equity", i))
            self.assertAlmostEqual(self.v("Balance Sheet", "other-current-assets", i), 25)
            self.assertAlmostEqual(self.v("Balance Sheet", "other-noncurrent-assets", i), 60)

    def test_cash_flow_subtotals_of_the_reported_periods_are_the_companys(self):
        for i, year in enumerate((2021, 2022, 2023)):
            grow = 1.1 ** (year - 2021)
            net_income = 200 * grow - 12 - 40 * grow
            self.assertAlmostEqual(self.v("Cash Flow", "operating-cash-flow", i), net_income + 40 * grow + 15 * grow - 25)
            self.assertAlmostEqual(self.v("Cash Flow", "investing-cash-flow", i), -60 * grow - 15)
            self.assertAlmostEqual(self.v("Cash Flow", "financing-cash-flow", i), -25 - 50 - 10)
            self.assertAlmostEqual(self.v("Cash Flow", "capital-expenditures", i), -60 * grow)
            self.assertAlmostEqual(self.v("Cash Flow", "dividends", i), -25)

    def test_the_first_period_has_no_changes_in_working_capital_and_later_ones_come_from_the_balance_sheet(self):
        row = self.model.layouts["Cash Flow"].row_of["change-in-receivables"]
        self.assertIsNone(self.model.sheets()[3]["cells"][row - 1][2])
        self.assertAlmostEqual(self.v("Cash Flow", "change-in-receivables", 1), -(132 - 120))
        self.assertAlmostEqual(self.v("Cash Flow", "change-in-payables", 2), 70 * 1.21 - 70 * 1.1)

    def test_the_balance_sheet_balances_in_every_period_reported_or_forecast(self):
        for i in range(6):
            self.assertAlmostEqual(self.v("Balance Sheet", "check", i), 0, places=6)

    def test_the_forecast_follows_the_assumptions(self):
        # revenue grows at the assumed rate: the last period's growth (10%, within the limits)
        self.assertAlmostEqual(self.v("Assumptions", "growth", 3), 0.10)
        self.assertAlmostEqual(self.v("Income Statement", "revenue", 3), 1210 * 1.1)
        self.assertAlmostEqual(self.v("Assumptions", "gross-margin", 3), 0.4)
        self.assertAlmostEqual(self.v("Income Statement", "cost-of-revenue", 3), 1210 * 1.1 * 0.6)
        # working capital from days: receivables stay 12% of a year's revenue (43.8 days)
        self.assertAlmostEqual(self.v("Balance Sheet", "receivables", 3), 120 * 1.1 ** 3)
        # plant: last period's, plus capital spending, less depreciation (both 6% / 4% of revenue)
        rev = 1210 * 1.1
        self.assertAlmostEqual(self.v("Balance Sheet", "property-plant-equipment", 3), 420 + rev * 0.06 - rev * 0.04)
        # interest on last period's debt: 20 on 2022's debt of 320 in 2023 (6.25%), and then on 2023's 310
        rate = self.v("Assumptions", "interest-rate", 3)
        self.assertAlmostEqual(rate, 20 / 320)
        self.assertAlmostEqual(self.v("Income Statement", "interest-expense", 3), rate * (30 + 280))

    def test_changing_an_assumption_changes_everything_that_depends_on_it_and_still_balances(self):
        set_input(self.sheets, self.model, "Assumptions", "growth", 3, 0.30)
        set_input(self.sheets, self.model, "Assumptions", "net-borrowing", 4, 500.0)
        set_input(self.sheets, self.model, "Assumptions", "dividend-payout", 5, 0.9)
        self.assertAlmostEqual(self.v("Income Statement", "revenue", 3), 1210 * 1.3)
        self.assertAlmostEqual(self.v("Balance Sheet", "long-term-debt", 4), 280 + 500.0)       # 2023's, and what is borrowed
        for i in range(6):
            self.assertAlmostEqual(self.v("Balance Sheet", "check", i), 0, places=6)

    def test_cash_is_last_periods_plus_the_net_change(self):
        for i in range(3, 6):
            self.assertAlmostEqual(self.v("Balance Sheet", "cash", i),
                                   self.v("Balance Sheet", "cash", i - 1) + self.v("Cash Flow", "net-change-in-cash", i))

    def test_equity_rises_by_income_and_stock_compensation_less_payouts(self):
        i = 3
        change = (self.v("Income Statement", "net-income", i) + self.v("Cash Flow", "stock-compensation", i)
                  + self.v("Cash Flow", "dividends", i) + self.v("Cash Flow", "repurchases", i))
        self.assertAlmostEqual(self.v("Balance Sheet", "equity", i) - self.v("Balance Sheet", "equity", i - 1), change)

    def test_no_formula_refers_to_itself(self):
        # the calculator raises on a circular reference: work out every cell of every tab
        for tab in ("Assumptions", "Income Statement", "Balance Sheet", "Cash Flow"):
            for (row, column) in list(self.sheets.cells[tab]):
                self.sheets.value(tab, row, column)

    def test_the_assumptions_of_the_reported_periods_are_what_the_statements_say(self):
        """Each assumption's formula, in a reported period, works out to the number the model's Python worked out."""
        for key, (_, _, _, series, _, _) in self.model.assumptions.items():
            for i, expected in enumerate(series):
                if expected is not None:
                    self.assertAlmostEqual(self.v("Assumptions", key, i), expected, places=9, msg="%s in period %d" % (key, i))

    def test_the_colors_say_what_kind_of_number_each_is(self):
        tabs = {t["name"]: t["cells"] for t in self.model.sheets()}
        income = self.model.layouts["Income Statement"].row_of
        revenue_row = tabs["Income Statement"][income["revenue"] - 1]
        self.assertIn("data", revenue_row[2][1])                    # reported: a number typed in
        self.assertNotIn("input", revenue_row[2][1])
        self.assertNotIn("data", revenue_row[5][1])                 # forecast: a formula
        assumptions = self.model.layouts["Assumptions"].row_of
        growth_row = tabs["Assumptions"][assumptions["growth"] - 1]
        self.assertNotIn("input-formula", growth_row[4][1])         # reported: a formula, from the statements
        self.assertIn("input-formula", growth_row[5][1])            # forecast: a formula, black on yellow, for you to change
        self.assertNotIn("input", growth_row[5][1])
        days_row = tabs["Assumptions"][assumptions["days"] - 1]
        self.assertIn("input", days_row[5][1])                      # (a plain number for you to change: blue on yellow)
        link = tabs["Cash Flow"][self.model.layouts["Cash Flow"].row_of["net-income"] - 1][2]
        self.assertIn("link", link[1])                              # a link to the income statement
        self.assertTrue(link[0].startswith("=OFFSET(net_income,0,"))

    def test_forecast_assumptions_are_formulas_the_first_from_the_history_and_the_rest_from_the_period_before(self):
        cells = self.model.sheets()[0]["cells"]
        row = self.model.layouts["Assumptions"].row_of

        def formulas(key):
            return [cell[0] if cell else None for cell in cells[row[key] - 1][2:]]
        # growth: the last period's, within the limits; then the period before's
        self.assertEqual(formulas("growth")[3:], ["=MIN(MAX(E%d,-0.2),0.2)" % row["growth"], "=F%d" % row["growth"],
                                                  "=G%d" % row["growth"]])
        # a payout: the average of the last three years, within the limits
        self.assertEqual(formulas("buyback-payout")[3], "=MIN(MAX(AVERAGE(C{0},D{0},E{0}),0),1.5)".format(row["buyback-payout"]))
        # no limits: the last period's
        self.assertEqual(formulas("receivable-days")[3], "=E%d" % row["receivable-days"])
        self.assertEqual(formulas("net-borrowing")[3:], [0.0, "=F%d" % row["net-borrowing"], "=G%d" % row["net-borrowing"]])

    def test_changing_a_forecast_assumption_changes_the_later_periods_too_unless_they_are_changed(self):
        sheets = evaluated(self.model)
        set_input(sheets, self.model, "Assumptions", "growth", 3, 0.30)
        for i in (3, 4, 5):
            self.assertAlmostEqual(value(sheets, self.model, "Assumptions", "growth", i), 0.30)
        set_input(sheets, self.model, "Assumptions", "growth", 4, 0.0)           # (a number over the formula)
        self.assertAlmostEqual(value(sheets, self.model, "Assumptions", "growth", 5), 0.0)
        self.assertAlmostEqual(value(sheets, self.model, "Income Statement", "revenue", 5), value(sheets, self.model, "Income Statement", "revenue", 4))
        for i in range(6):
            self.assertAlmostEqual(value(sheets, self.model, "Balance Sheet", "check", i), 0, places=6)

    def test_an_assumption_a_period_can_depend_on_the_period_before_in_a_formula_of_its_own(self):
        sheets = evaluated(self.model)
        row = self.model.layouts["Assumptions"].row_of["growth"]
        sheets.cells["Assumptions"][(row - 1, 6)] = "=F%d*0.5" % row           # growth halves each year
        sheets.worked_out.clear()
        self.assertAlmostEqual(value(sheets, self.model, "Assumptions", "growth", 4), 0.05)

    def test_quarterly_assumptions_start_from_the_average_of_the_last_four_quarters(self):
        model = build(period="quarterly", history=6, forecast=2)
        row = model.layouts["Assumptions"].row_of["tax-rate"]
        first = model.sheets()[0]["cells"][row - 1][8][0]
        self.assertEqual(first, "=MIN(MAX(AVERAGE(E{0},F{0},G{0},H{0}),0),0.4)".format(row))

    def test_quarterly_growth_starts_from_the_median_so_that_one_quarter_does_not_set_it(self):
        model = build(period="quarterly", history=8, forecast=2)
        row = model.layouts["Assumptions"].row_of["growth"]
        self.assertEqual(model.sheets()[0]["cells"][row - 1][10][0], "=MIN(MAX(MEDIAN(G{0},H{0},I{0},J{0}),-0.2),0.2)".format(row))
        sheets = evaluated(model)
        set_input(sheets, model, "Income Statement", "revenue", 1, -50.0)         # (a loss, a year before one of the last four)
        self.assertLess(value(sheets, model, "Assumptions", "growth", 5), -2.0)
        self.assertAlmostEqual(value(sheets, model, "Assumptions", "growth", 8), 0.10, places=6)      # (the others grew 10%)

    def test_each_segments_quarterly_growth_starts_from_the_median_too(self):
        model = build(period="quarterly", history=8, forecast=2, segments=lambda totals: [("Widgets", list(totals))])
        row = model.layouts["Assumptions"].row_of["segment-growth-0"]
        self.assertIn("MEDIAN(", model.sheets()[0]["cells"][row - 1][10][0])

    def test_each_line_has_a_sparkline_of_the_reported_periods_only(self):
        tabs = {tab["name"]: tab for tab in self.model.sheets()}
        row = self.model.layouts["Income Statement"].row_of["revenue"]
        cell = tabs["Income Statement"]["cells"][row - 1][1]
        self.assertTrue(cell[0].startswith("=SPARKLINE(C%d:E%d," % (row, row)), cell[0])        # (3 years reported, 3 forecast)
        self.assertEqual([round(x) for x in self.sheets.value("Income Statement", row - 1, 1)], [1000, 1100, 1210])
        for name in ("Assumptions", "Income Statement", "Balance Sheet", "Cash Flow"):
            tab = tabs[name]
            self.assertEqual(tab["frozen_columns"], 2)
            self.assertIn((1, 1, fm.SPARKLINE_WIDTH), tab["widths"])
            for line in self.model.layouts[name].lines:
                if line is None or line.cell is None:
                    continue
                cells = tab["cells"][self.model.layouts[name].row_of[line.key] - 1]
                history = [cell[0] for cell in cells[2:5] if cell is not None]
                wanted = len(history) > 1 and any(x != 0 for x in history) and line.key not in ("days", "check", "cash-check")
                self.assertEqual(cells[1] is not None, wanted, "%s: %s" % (name, line.key))
        for name in ("Quality and Risk", "DCF"):
            self.assertFalse(any("SPARKLINE" in str(cell) for cells in tabs[name]["cells"] for cell in cells))

    def test_a_forecast_period_without_enough_history_is_an_error(self):
        facts = made_up_facts(years=(2023,))
        with self.assertRaises(lisp_core.LispError) as caught:
            fm.build_model(facts, "ABC", "annual", 3, 3, "test")
        self.assertIn("growth needs at least 2", str(caught.exception))


class TestQuarterlyModel(LispTestCase):

    def setUp(self):
        super().setUp()
        self.model = build("quarterly", history=6, forecast=5)
        self.sheets = evaluated(self.model)

    def test_labels_and_dates_run_on_from_the_last_quarter(self):
        self.assertEqual(self.model.labels, ["Q3 FY2022", "Q4 FY2022", "Q1 FY2023", "Q2 FY2023", "Q3 FY2023", "Q4 FY2023",
                                             "Q1 FY2024E", "Q2 FY2024E", "Q3 FY2024E", "Q4 FY2024E", "Q1 FY2025E"])
        self.assertEqual(self.model.ends[5:8], [datetime.date(2023, 12, 31), datetime.date(2024, 3, 31),
                                                datetime.date(2024, 6, 30)])

    def test_revenue_grows_from_the_same_quarter_a_year_before(self):
        revenue = lambda i: value(self.sheets, self.model, "Income Statement", "revenue", i)
        growth = lambda i: value(self.sheets, self.model, "Assumptions", "growth", i)
        self.assertAlmostEqual(revenue(6), revenue(2) * (1 + growth(6)))
        self.assertAlmostEqual(revenue(10), revenue(6) * (1 + growth(10)))
        self.assertAlmostEqual(growth(6), 0.10, places=6)               # from the average of the last four quarters
        self.assertAlmostEqual(revenue(2), 1210 * 0.22)                 # a quarter's revenue is 22% of the year's

    def test_the_fourth_quarter_is_the_year_less_nine_months_and_everything_balances(self):
        self.assertAlmostEqual(value(self.sheets, self.model, "Income Statement", "revenue", 5), 1210 * 0.28)
        for i in range(self.model.count):
            self.assertAlmostEqual(value(self.sheets, self.model, "Balance Sheet", "check", i), 0, places=6)

    def test_days_in_a_quarter_are_a_quarter_of_a_year_and_receivables_follow_them(self):
        self.assertEqual(self.model.days_in_period, 91.25)
        days = value(self.sheets, self.model, "Assumptions", "receivable-days", 5)
        receivables = value(self.sheets, self.model, "Balance Sheet", "receivables", 5)
        revenue = value(self.sheets, self.model, "Income Statement", "revenue", 5)
        self.assertAlmostEqual(days, receivables / revenue * 91.25)

    def test_quarters_need_five_of_history(self):
        with self.assertRaises(lisp_core.LispError) as caught:
            build("quarterly", history=4)
        self.assertIn("growth needs at least 5", str(caught.exception))


class TestOverheadShares(LispTestCase):
    """SG&A and research and development can follow a share of revenue's growth, and another of its falls; both start at 100%."""

    OVERHEAD = (("selling", "selling-percent"), ("research", "research-percent"))
    SHARES = (("overhead-growth-share", 0.9), ("overhead-decline-share", 0.5))

    def setUp(self):
        super().setUp()
        self.use(build())

    def use(self, model):
        self.model, self.sheets = model, evaluated(model)

    def v(self, tab, key, i):
        return value(self.sheets, self.model, tab, key, i)

    def set_shares(self):
        for key, share in self.SHARES:
            set_input(self.sheets, self.model, "Assumptions", key, self.model.history_count, share)

    def growth_of(self, key, i):
        return self.v("Income Statement", key, i) / self.v("Income Statement", key, i - 1) - 1

    def test_to_begin_with_the_percentages_of_revenue_stay_as_they_were_whether_revenue_grows_or_falls(self):
        for growth in (0.10, -0.20):
            set_input(self.sheets, self.model, "Assumptions", "growth", 3, growth)
            for i in (3, 4, 5):
                self.assertAlmostEqual(self.v("Assumptions", "selling-percent", i), 0.12)
                self.assertAlmostEqual(self.v("Assumptions", "research-percent", i), 0.05)

    def test_when_revenue_grows_overhead_follows_the_share_of_growth_and_other_costs_all_of_it(self):
        self.set_shares()
        for i in (3, 4, 5):
            for key in ("revenue", "cost-of-revenue", "other-operating"):
                self.assertAlmostEqual(self.growth_of(key, i), 0.10)
            for key, _ in self.OVERHEAD:
                self.assertAlmostEqual(self.growth_of(key, i), 0.09)
        self.assertAlmostEqual(self.v("Assumptions", "selling-percent", 5), 0.12 * (1.09 / 1.10) ** 3)      # (12% of revenue reported)

    def test_when_revenue_falls_overhead_follows_the_share_of_decline_so_it_is_more_of_revenue(self):
        self.set_shares()
        set_input(self.sheets, self.model, "Assumptions", "growth", 4, -0.20)         # (growth of 10%, and then two falls)
        for key, percent in self.OVERHEAD:
            self.assertAlmostEqual(self.growth_of(key, 3), 0.09)
            self.assertAlmostEqual(self.growth_of(key, 4), -0.10)
            self.assertAlmostEqual(self.growth_of(key, 5), -0.10)
            self.assertGreater(self.v("Assumptions", percent, 4), self.v("Assumptions", percent, 3))

    def test_a_percentage_typed_over_goes_on_from_there(self):
        self.set_shares()
        set_input(self.sheets, self.model, "Assumptions", "selling-percent", 3, 0.20)
        self.assertAlmostEqual(self.v("Income Statement", "selling", 3), 0.20 * 1210 * 1.1)
        self.assertAlmostEqual(self.v("Assumptions", "selling-percent", 4), 0.20 * 1.09 / 1.10)
        for i in range(6):
            self.assertAlmostEqual(self.v("Balance Sheet", "check", i), 0, places=6)

    def test_the_rows_are_assumptions_to_change_with_nothing_in_the_reported_periods(self):
        layout, cells = self.model.layouts["Assumptions"], self.model.sheets()[0]["cells"]
        for key, _ in self.SHARES:
            row = cells[layout.row_of[key] - 1]
            self.assertEqual([cell[0] if cell else None for cell in row[1:6]], [None, None, None, None, 1.0])
            self.assertIn("input", row[5][1])
            self.assertTrue(row[6][0].startswith("=F"))                 # (later periods follow the one before)
        self.assertIn("decline (usual: 50%)", row[0][0])

    def test_the_formula_names_the_growth_and_the_shares(self):
        row = self.model.layouts["Assumptions"].row_of["selling-percent"]
        growth = "OFFSET(revenue_growth,0,F$5)"
        self.assertEqual(self.model.sheets()[0]["cells"][row - 1][5][0],
                         "=E%d*(1+IF(%s<0,OFFSET(overhead_decline_share,0,F$5),OFFSET(overhead_growth_share,0,F$5))*%s)/(1+%s)"
                         % (row, growth, growth, growth))

    def test_with_segments_it_follows_the_growth_of_their_total(self):
        self.use(build(segments=lambda totals: [("Widgets", [0.6 * t for t in totals]), ("Services", [0.4 * t for t in totals])]))
        self.set_shares()
        set_input(self.sheets, self.model, "Assumptions", "segment-growth-0", 3, 0.20)      # (and the other grows 10%: 16% in all)
        self.assertAlmostEqual(self.growth_of("revenue", 3), 0.16)
        self.assertAlmostEqual(self.growth_of("selling", 3), 0.9 * 0.16)

    def test_quarters_and_half_years_come_to_the_same_over_a_year(self):
        for period, history, a_year in (("quarterly", 6, 4), ("semiannual", 4, 2)):
            self.use(build(period, history=history, forecast=2 * a_year, quarterly_facts=True))
            self.set_shares()
            percent = [self.v("Assumptions", "selling-percent", i) for i in range(self.model.count)]
            reported = sum(percent[history - a_year:history]) / a_year
            forecast = sum(percent[history:history + a_year]) / a_year
            self.assertAlmostEqual(forecast / reported, 1.09 / 1.10, places=4, msg=period)
            self.assertAlmostEqual(percent[-1] / percent[-1 - a_year], 1.09 / 1.10, places=6, msg=period)

    def test_the_notes_explain_it(self):
        self.assertTrue(any("both 100% to begin with" in note and "about 90% of revenue's growth" in note
                            for note in self.model.sources_for_notes()))


class TestHalfYearModel(LispTestCase):

    def setUp(self):
        super().setUp()
        self.model = build("semiannual", history=4, forecast=3)
        self.sheets = evaluated(self.model)

    def test_labels_and_dates_run_on_from_the_last_half(self):
        self.assertEqual(self.model.labels,
                         ["H1 FY2022", "H2 FY2022", "H1 FY2023", "H2 FY2023", "H1 FY2024E", "H2 FY2024E", "H1 FY2025E"])
        self.assertEqual(self.model.ends[3:6], [datetime.date(2023, 12, 31), datetime.date(2024, 6, 30),
                                                datetime.date(2024, 12, 31)])
        self.assertEqual(self.model.days_in_period, 182.5)

    def test_a_half_is_six_months_and_grows_from_the_same_half_a_year_before(self):
        revenue = lambda i: value(self.sheets, self.model, "Income Statement", "revenue", i)
        growth = lambda i: value(self.sheets, self.model, "Assumptions", "growth", i)
        self.assertAlmostEqual(revenue(2), 1210 * (0.22 + 0.24))        # the first six months of 2023
        self.assertAlmostEqual(revenue(3), 1210 * (0.26 + 0.28))        # the year less them
        self.assertAlmostEqual(revenue(4), revenue(2) * (1 + growth(4)))
        for i in range(self.model.count):
            self.assertAlmostEqual(value(self.sheets, self.model, "Balance Sheet", "check", i), 0, places=6)


class TestModelByInSegment(LispTestCase):

    @staticmethod
    def segments(totals):
        """Two segments, and what is left."""
        first = [0.5 * t for t in totals]
        second = [0.3 * t for t in totals]
        return [("Widgets", first), ("Services", second), ("Other revenue", [t - a - b for t, a, b in zip(totals, first, second)])]

    def setUp(self):
        super().setUp()
        self.model = build(segments=self.segments)
        self.sheets = evaluated(self.model)

    def test_revenue_is_the_sum_of_the_segments_and_the_company_reported(self):
        for i, year in enumerate((2021, 2022, 2023)):
            self.assertAlmostEqual(value(self.sheets, self.model, "Income Statement", "revenue", i), 1000 * 1.1 ** (year - 2021))
        self.assertAlmostEqual(value(self.sheets, self.model, "Income Statement", "segment-0", 2), 0.5 * 1210)

    def test_each_segment_has_its_own_growth_assumption(self):
        income = lambda key, i: value(self.sheets, self.model, "Income Statement", key, i)
        self.assertAlmostEqual(value(self.sheets, self.model, "Assumptions", "segment-growth-0", 3), 0.10)
        set_input(self.sheets, self.model, "Assumptions", "segment-growth-0", 3, 0.5)
        self.assertAlmostEqual(income("segment-0", 3), 0.5 * 1210 * 1.5)
        self.assertAlmostEqual(income("segment-1", 3), 0.3 * 1210 * 1.1)
        self.assertAlmostEqual(income("revenue", 3), 0.5 * 1210 * 1.5 + 0.3 * 1210 * 1.1 + 0.2 * 1210 * 1.1)
        for i in range(6):
            self.assertAlmostEqual(value(self.sheets, self.model, "Balance Sheet", "check", i), 0, places=6)

    def test_the_growth_of_total_revenue_is_then_a_result_not_an_assumption(self):
        tabs = {t["name"]: t["cells"] for t in self.model.sheets()}
        row = tabs["Assumptions"][self.model.layouts["Assumptions"].row_of["growth"] - 1]
        self.assertTrue(row[4][0].startswith("="))
        self.assertIn("OFFSET(revenue,0,", row[4][0])
        self.assertNotIn("input", row[4][1])

    def test_the_notes_say_where_the_segments_came_from(self):
        self.assertIn("test segments", self.model.sources_for_notes())


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

class TestNamedAssumptions(LispTestCase):
    """A formula on another tab reaches an assumption by its name: =D7*(1+OFFSET(revenue_growth,0,E$5)), with the
    period number in row 5 of its own column, not =D7*(1+Assumptions!E8)."""

    def setUp(self):
        super().setUp()
        self.model = build()
        self.tabs = {tab["name"]: tab for tab in self.model.sheets()}
        self.sheets = Sheets(list(self.tabs.values()))

    def formula(self, tab, key, i):
        return self.tabs[tab]["cells"][self.model.layouts[tab].row_of[key] - 1][fm.period_column(tab, i)][0]

    def test_formulas_read_with_the_name_of_the_assumption_and_the_period_number(self):
        self.assertEqual(self.formula("Income Statement", "revenue", 3), "=E7*(1+OFFSET(revenue_growth,0,F$5))")
        self.assertEqual(self.formula("Income Statement", "cost-of-revenue", 3), "=OFFSET(revenue,0,F$5)*(1-OFFSET(gross_margin,0,F$5))")
        self.assertEqual(self.formula("Income Statement", "revenue", 4), "=F7*(1+OFFSET(revenue_growth,0,G$5))")

    def test_each_tab_numbers_its_periods_from_the_first_forecast_period(self):
        for name in ("Assumptions", "Income Statement", "Balance Sheet", "Cash Flow", "DCF"):
            if name in self.tabs:
                row = next(r for r in self.tabs[name]["cells"] if r[0] and r[0][0].startswith("Period number"))
                first = fm.period_column(name, 0)
                self.assertEqual([cell[0] for cell in row[first:first + 6]], [-3, -2, -1, 0, 1, 2], name)
                if name != "DCF":
                    self.assertIs(self.tabs[name]["cells"][4], row)         # (row 5, except on the DCF tab)

    def test_a_name_is_of_the_first_forecast_cell_of_its_row(self):
        names = dict(self.tabs["Assumptions"]["names"])
        row = self.model.layouts["Assumptions"].row_of["tax-rate"]
        self.assertEqual(names["tax_rate"], "F%d" % row)
        self.assertEqual(names["days_in_period"], "F%d" % self.model.layouts["Assumptions"].row_of["days"])
        self.assertEqual(self.sheets.at("Assumptions", names["tax_rate"]), value(self.sheets, self.model, "Assumptions", "tax-rate", 3))

    def test_the_names_are_ones_google_accepts_and_all_different(self):
        names = [name for name, _ in self.tabs["Assumptions"]["names"]]
        self.assertEqual(len(names), len(set(names)))
        for name in names:
            self.assertTrue(lisp_google.VALID_RANGE_NAME.match(name), name)
            self.assertFalse(lisp_google.CELL_LIKE_NAME.match(name), name)

    def test_a_period_can_use_an_assumption_of_the_period_before(self):
        # (the interest on last period's debt is the rate of this period: the period number is the one just above)
        self.assertEqual(self.formula("Income Statement", "interest-expense", 4).count("OFFSET(interest_rate,0,G$5)"), 1)

    def test_changing_the_assumption_a_name_points_to_changes_the_cells_that_use_it(self):
        before = value(self.sheets, self.model, "Income Statement", "revenue", 4)
        set_input(self.sheets, self.model, "Assumptions", "growth", 4, 0.50)
        self.assertAlmostEqual(value(self.sheets, self.model, "Income Statement", "revenue", 4),
                               value(self.sheets, self.model, "Income Statement", "revenue", 3) * 1.5)
        self.assertNotAlmostEqual(before, value(self.sheets, self.model, "Income Statement", "revenue", 4))

    def test_a_segment_is_named_after_itself(self):
        model = build(segments=TestModelByInSegment.segments)
        names = dict(next(tab for tab in model.sheets() if tab["name"] == "Assumptions")["names"])
        self.assertIn("widgets_growth", names)
        self.assertIn("services_growth", names)
        self.assertIn("revenue_growth", names)
        income = next(tab for tab in model.sheets() if tab["name"] == "Income Statement")
        self.assertEqual(income["cells"][model.layouts["Income Statement"].row_of["segment-0"] - 1][5][0],
                         "=E7*(1+OFFSET(widgets_growth,0,F$5))")

    def test_the_days_in_the_period_are_the_last_line_of_the_assumptions(self):
        lines = [line for line in self.model.layouts["Assumptions"].lines if line is not None]
        self.assertEqual(lines[-1].key, "days")
        self.assertEqual(self.formula("Income Statement", "interest-expense", 3).count("OFFSET(days_in_period,0,F$5)"), 1)

    def test_a_link_to_an_assumption_is_green(self):
        self.assertTrue(fm.is_plain_link("=tax_rate"))
        self.assertTrue(fm.is_plain_link("=OFFSET(tax_rate,0,E$5)"))
        self.assertFalse(fm.is_plain_link("=OFFSET(tax_rate,0,E$5)*2"))


COORDINATE = re.compile(r"(?:'[^']+'!)?\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?")


def coordinates_outside_sums(formula):
    """The cell addresses in a formula that are not inside a SUM(...) -- text such as SUM(G7:G14) is taken out first."""
    text = re.sub(r"SUM\([^()]*\)", "", formula)
    return [match for match in COORDINATE.finditer(text)]


class TestNamesInPlaceOfCoordinates(LispTestCase):
    """The formulas of every tab reach another tab's line, or another row's in the same period, by its name;
    an address is left only for the period before, the ends of a SUM, and the corner of the DCF table."""

    def check_tab(self, model, tab, first_row=1, last_row=None):
        letters = {fm.column_letter(fm.period_column(tab["name"], i)): i for i in range(model.count)}
        number_row = next(n for n, row in enumerate(tab["cells"], start=1) if row[0] and row[0][0].startswith("Period number"))
        for row_number, row in enumerate(tab["cells"], start=1):
            if row_number < 6 and tab["name"] != "DCF" or row_number < first_row or (last_row and row_number > last_row):
                continue
            for column, cell in enumerate(row):
                if not (cell and isinstance(cell[0], str) and cell[0].startswith("=")) or cell[0].startswith("=SPARKLINE("):
                    continue
                for match in coordinates_outside_sums(cell[0]):
                    text = match.group(0)
                    self.assertNotIn("!", text, "%s row %d: %s" % (tab["name"], row_number, cell[0]))
                    column_here = fm.column_letter(column)
                    if match.group(2) == str(number_row):
                        self.assertEqual(match.group(1), column_here, cell[0])            # (the period number: its own column's)
                        continue
                    # (what is left is the same row, in an earlier column)
                    self.assertEqual(int(match.group(2)), row_number, "%s row %d: %s" % (tab["name"], row_number, cell[0]))
                    self.assertLess(letters[match.group(1)], letters[column_here], "%s row %d: %s" % (tab["name"], row_number, cell[0]))

    def models(self):
        import test_financial_asset_manager
        import test_financial_bank_insurer as b
        return [build(), build(period="quarterly", history=6, forecast=4, quarterly_facts=True),
                build(segments=TestModelByInSegment.segments), b.build(b.bank_facts(), "bank"),
                b.build(b.insurer_facts(), "insurer"), test_financial_asset_manager.build()]

    def test_only_the_period_before_and_the_ends_of_a_sum_are_addresses(self):
        for model in self.models():
            for tab in model.sheets():
                if tab["name"] in ("Notes", "DCF", "Valuation", "Sensitivity", "Distributions", "Sensitivity Macro"):
                    continue
                self.check_tab(model, tab)

    def test_the_dcf_tab_too_down_to_its_table(self):
        for model in self.models():
            dcf = next((tab for tab in model.sheets() if tab["name"] == "DCF"), None)
            if dcf:
                table = next(n for n, row in enumerate(dcf["cells"], start=1) if row[0] and row[0][0].startswith("How the discount rate"))
                self.check_tab(model, dcf, last_row=table)

    def test_every_line_has_a_name_that_is_its_own_and_a_cell_in_its_row(self):
        model = build()
        seen = set()
        for tab in model.sheets():
            for name, address in tab.get("names", []):
                self.assertNotIn(name, seen)
                seen.add(name)
                self.assertTrue(lisp_google.VALID_RANGE_NAME.match(name) and not lisp_google.CELL_LIKE_NAME.match(name), name)
        for expected in ("revenue", "net_income", "cash_flow_net_income", "cash", "cash_end", "property_plant_equipment",
                         "gross_margin", "wacc", "dcf_tax_rate", "last_reported_period", "fcf"):
            self.assertIn(expected, seen)

    def test_a_name_on_a_statement_is_of_the_first_forecast_cell(self):
        model = build()
        tabs = {tab["name"]: tab for tab in model.sheets()}
        names = dict(tabs["Balance Sheet"]["names"])
        self.assertEqual(names["cash"], "F%d" % model.layouts["Balance Sheet"].row_of["cash"])
        self.assertEqual(dict(tabs["Cash Flow"]["names"])["cash_flow_net_income"], "F%d" % model.layouts["Cash Flow"].row_of["net-income"])

    def test_the_formulas_read_in_words(self):
        model = build()
        tabs = {tab["name"]: tab for tab in model.sheets()}

        def formula(tab, key, i):
            return tabs[tab]["cells"][model.layouts[tab].row_of[key] - 1][fm.period_column(tab, i)][0]
        self.assertEqual(formula("Income Statement", "gross-profit", 3), "=OFFSET(revenue,0,F$5)-OFFSET(cost_of_revenue,0,F$5)")
        self.assertEqual(formula("Balance Sheet", "cash", 3), "=OFFSET(cash_end,0,F$5)")
        self.assertEqual(formula("Balance Sheet", "property-plant-equipment", 3),
                         "=E13-OFFSET(capital_expenditures,0,F$5)-OFFSET(depreciation,0,F$5)")          # (E13 is the period before's)
        self.assertEqual(formula("Balance Sheet", "current-assets", 3), "=SUM(F7:F11)")
        self.assertEqual(formula("Cash Flow", "cash-begin", 3), "=OFFSET(cash,0,F$5-1)")
        self.assertEqual(formula("Cash Flow", "change-in-receivables", 3), "=OFFSET(receivables,0,F$5-1)-OFFSET(receivables,0,F$5)")
        self.assertEqual(formula("Cash Flow", "net-income", 3), "=OFFSET(net_income,0,F$5)")

    def test_the_dcf_values_are_reached_by_name(self):
        model = build()
        tabs = {tab["name"]: tab for tab in model.sheets()}
        row = {line[0][0]: n for n, line in enumerate(tabs["DCF"]["cells"], start=1) if line[0]}
        by_label = lambda text: next(tabs["DCF"]["cells"][n - 1][1][0] for label, n in row.items() if label.startswith(text))
        self.assertEqual(by_label("Terminal value, at the end"), "=terminal_fcf/(wacc-terminal_growth)")
        self.assertEqual(by_label("Enterprise value"), "=sum_present_values+present_terminal_value")
        self.assertEqual(by_label("Equity value"), "=enterprise_value+less_debt+plus_cash")
        self.assertEqual(by_label("Less: debt"), "=-(OFFSET(current_debt,0,last_reported_period)+OFFSET(long_term_debt,0,last_reported_period))")

    def test_the_names_of_lines_on_two_tabs_are_told_apart_by_the_tab(self):
        model = build()
        self.assertEqual(model.range_names[("Income Statement", "net-income")], "net_income")
        self.assertEqual(model.range_names[("Cash Flow", "net-income")], "cash_flow_net_income")
        self.assertEqual(model.range_names[("Cash Flow", "other-operating")], "cash_flow_other_operating")


class TestHelpers(LispTestCase):

    def test_column_letters(self):
        self.assertEqual([fm.column_letter(i) for i in (0, 1, 25, 26, 27, 51, 52, 701, 702)],
                         ["A", "B", "Z", "AA", "AB", "AZ", "BA", "ZZ", "AAA"])

    def test_adding_months_keeps_the_end_of_the_month(self):
        d = datetime.date
        self.assertEqual(fm.add_months(d(2023, 12, 31), 3), d(2024, 3, 31))
        self.assertEqual(fm.add_months(d(2024, 3, 31), 3), d(2024, 6, 30))
        self.assertEqual(fm.add_months(d(2024, 2, 29), 12), d(2025, 2, 28))
        self.assertEqual(fm.add_months(d(2025, 9, 27), 12), d(2026, 9, 27))

    def test_a_ratio_with_no_denominator_is_none(self):
        self.assertIsNone(fm.safe_ratio(3, 0))
        self.assertIsNone(fm.safe_ratio(None, 2))
        self.assertEqual(fm.safe_ratio(3, 2), 1.5)

    def test_a_missing_line_is_zero_and_the_notes_say_so(self):
        model = build()
        notes = model.sources_for_notes()
        self.assertTrue(any(text.startswith("Lines the company has not reported") and "Intangible assets" in text
                            for text in notes))
        self.assertTrue(any(text.startswith("Revenue: Revenues") for text in notes))


# ---------------------------------------------------------------------------
# Revenue by segment, from filings
# ---------------------------------------------------------------------------

INLINE_XBRL = """
<html><body><ix:header><ix:resources>
<xbrli:context id="c1"><xbrli:entity/><xbrli:period><xbrli:startDate>2023-01-01</xbrli:startDate><xbrli:endDate>2023-12-31</xbrli:endDate></xbrli:period></xbrli:context>
<xbrli:context id="c2"><xbrli:entity><xbrli:segment>
  <xbrldi:explicitMember dimension="us-gaap:StatementBusinessSegmentsAxis">abc:WidgetsSegmentMember</xbrldi:explicitMember>
  <xbrldi:explicitMember dimension="srt:ConsolidationItemsAxis">us-gaap:OperatingSegmentsMember</xbrldi:explicitMember>
  </xbrli:segment></xbrli:entity><xbrli:period><xbrli:startDate>2023-01-01</xbrli:startDate><xbrli:endDate>2023-12-31</xbrli:endDate></xbrli:period></xbrli:context>
<xbrli:context id="c3"><xbrli:entity><xbrli:segment>
  <xbrldi:explicitMember dimension="us-gaap:StatementBusinessSegmentsAxis">abc:ServicesSegmentMember</xbrldi:explicitMember>
  </xbrli:segment></xbrli:entity><xbrli:period><xbrli:startDate>2023-01-01</xbrli:startDate><xbrli:endDate>2023-12-31</xbrli:endDate></xbrli:period></xbrli:context>
<xbrli:context id="c4"><xbrli:entity><xbrli:segment>
  <xbrldi:explicitMember dimension="srt:StatementGeographicalAxis">country:US</xbrldi:explicitMember>
  <xbrldi:explicitMember dimension="us-gaap:StatementBusinessSegmentsAxis">abc:WidgetsSegmentMember</xbrldi:explicitMember>
  </xbrli:segment></xbrli:entity><xbrli:period><xbrli:startDate>2023-01-01</xbrli:startDate><xbrli:endDate>2023-12-31</xbrli:endDate></xbrli:period></xbrli:context>
<xbrli:context id="c5"><xbrli:entity/><xbrli:period><xbrli:instant>2023-12-31</xbrli:instant></xbrli:period></xbrli:context>
</ix:resources></ix:header>
<table><tr><td>Revenue</td>
<td><ix:nonFraction name="us-gaap:Revenues" contextRef="c1" unitRef="usd" scale="6" decimals="-6">1,000</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax" contextRef="c2" scale="6">600</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:Revenues" contextRef="c3" scale="6"><span>350</span></ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:Revenues" contextRef="c4" scale="6">200</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:Revenues" contextRef="c5" scale="6">7</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:Revenues" contextRef="c3" scale="3" sign="-">12</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:Revenues" contextRef="c3" format="ixt:fixed-zero">&#8212;</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:NetIncomeLoss" contextRef="c1" scale="6">99</ix:nonFraction></td>
<td><ix:nonFraction name="us-gaap:Revenues" contextRef="c3" scale="6">not a number</ix:nonFraction></td>
</tr></table></body></html>
"""


class TestSegmentsFromFilings(LispTestCase):

    def test_contexts_have_their_period_and_dimensions(self):
        contexts = lisp_sec_segments.contexts_of(INLINE_XBRL)
        self.assertEqual(contexts["c1"], ("2023-01-01", "2023-12-31", ()))
        self.assertEqual(contexts["c2"], ("2023-01-01", "2023-12-31",
                                          (("StatementBusinessSegmentsAxis", "WidgetsSegmentMember"),
                                           ("ConsolidationItemsAxis", "OperatingSegmentsMember"))))
        self.assertEqual(contexts["c5"], (None, "2023-12-31", ()))

    def test_revenue_numbers_are_in_dollars_with_their_signs_and_dashes_are_zero(self):
        numbers = lisp_sec_segments.revenue_numbers(INLINE_XBRL)
        values = [(concept, [m for _, m in dimensions], value) for concept, dimensions, start, end, value in numbers]
        self.assertEqual(values[0], ("Revenues", [], 1000e6))
        self.assertEqual(values[1], ("RevenueFromContractWithCustomerExcludingAssessedTax",
                                     ["WidgetsSegmentMember", "OperatingSegmentsMember"], 600e6))
        self.assertEqual(values[2][2], 350e6)                    # (a number can have tags inside it)
        self.assertIn(("Revenues", [], 7e6), values)             # a number at a moment is read; axis_facts leaves it out
        self.assertIn(("Revenues", ["ServicesSegmentMember"], -12e3), values)
        self.assertIn(("Revenues", ["ServicesSegmentMember"], 0.0), values)
        self.assertNotIn("NetIncomeLoss", [v[0] for v in values])
        self.assertEqual(len(values), 7)                         # the seven revenue tags that hold a number

    def test_member_names_are_readable(self):
        self.assertEqual(lisp_sec_segments.member_name("RestOfAsiaPacificSegmentMember"), "Rest Of Asia Pacific")
        self.assertEqual(lisp_sec_segments.member_name("IPhoneMember"), "IPhone")
        self.assertEqual(lisp_sec_segments.member_name("Member"), "Member")

    def test_the_best_combination_is_the_most_members_that_add_up_to_the_total(self):
        # Product (500) is made of iPhone (300) and Mac (200), so Product with Service (300), and iPhone
        # with Mac and Service, both add up to 800: the second has more members, and is the one wanted
        values = [500, 300, 300, 200]                       # Product, iPhone, Service, Mac
        self.assertEqual(lisp_sec_segments.best_combination(values, 800), [1, 2, 3])
        self.assertEqual(lisp_sec_segments.best_combination([500, 300], 800), [0, 1])
        self.assertIsNone(lisp_sec_segments.best_combination([500, 300], 5000))
        self.assertEqual(lisp_sec_segments.best_combination([500, 300], 796), [0, 1])         # (within 1%)

    def periods(self, years):
        return [lisp_sec.Period(datetime.date(y, 12, 31), datetime.date(y, 1, 1), None, y, "FY") for y in years]

    def numbers_for(self, year, figures, end=None):
        """The revenue numbers a filing for `year` has: figures is {axis member: value}."""
        return [("Revenues", (("StatementBusinessSegmentsAxis", member),), "%d-01-01" % year, "%d-12-31" % year, value * MILLION)
                for member, value in figures.items()]

    def filing(self, year, filed):
        return ("%d-12-31" % year, "10-K", filed, "https://example.com/%d" % year)

    def test_segments_that_add_up_are_found_for_each_period_and_what_is_left_is_other_revenue(self):
        f2023 = self.filing(2023, "2024-02-15")
        f2022 = self.filing(2022, "2023-02-15")
        numbers = [(f2023, self.numbers_for(2023, {"WidgetsSegmentMember": 600, "ServicesSegmentMember": 395})
                    + self.numbers_for(2022, {"WidgetsSegmentMember": 500, "ServicesSegmentMember": 300})),
                   (f2022, self.numbers_for(2022, {"WidgetsSegmentMember": 500, "ServicesSegmentMember": 300}))]
        segments, reason = lisp_sec_segments.segments_on_axis(numbers, "StatementBusinessSegmentsAxis",
                                                              self.periods([2022, 2023]), [820.0, 1000.0])
        self.assertIsNone(reason)
        self.assertEqual([name for name, _ in segments], ["Widgets", "Services", "Other revenue"])
        self.assertEqual(segments[0][1], [500.0, 600.0])
        self.assertEqual(segments[2][1], [20.0, 5.0])

    def test_segments_missing_for_a_period_are_not_used_and_the_reason_is_given(self):
        f2023 = self.filing(2023, "2024-02-15")
        numbers = [(f2023, self.numbers_for(2023, {"WidgetsSegmentMember": 600, "ServicesSegmentMember": 400}))]
        segments, reason = lisp_sec_segments.segments_on_axis(numbers, "StatementBusinessSegmentsAxis",
                                                              self.periods([2022, 2023]), [900.0, 1000.0])
        self.assertIsNone(segments)
        self.assertIn("has no number for every period", reason)
        segments, reason = lisp_sec_segments.segments_on_axis(numbers, "ProductOrServiceAxis",
                                                              self.periods([2023]), [1000.0])
        self.assertIn("tag no revenue by ProductOrServiceAxis", reason)
        segments, reason = lisp_sec_segments.segments_on_axis(numbers, "StatementBusinessSegmentsAxis",
                                                              self.periods([2023]), [5000.0])
        self.assertIn("add up to the company's revenue", reason)

    def test_a_member_of_zero_is_not_a_segment(self):
        f2023 = self.filing(2023, "2024-02-15")
        numbers = [(f2023, self.numbers_for(2023, {"AAA": 600, "BBB": 400, "CorporateNonSegmentMember": 0}))]
        segments, _ = lisp_sec_segments.segments_on_axis(numbers, "StatementBusinessSegmentsAxis",
                                                         self.periods([2023]), [1000.0])
        self.assertEqual([name for name, _ in segments], ["AAA", "BBB"])

    def test_the_filings_are_read_newest_first_until_every_period_is_covered(self):
        facts = made_up_facts()
        submissions = {"filings": {"recent": {
            "form": ["10-K", "10-Q", "10-K", "10-K"], "filingDate": ["2024-02-15", "2023-05-01", "2023-02-15", "2022-02-15"],
            "reportDate": ["2023-12-31", "2023-03-31", "2022-12-31", "2021-12-31"],
            "accessionNumber": ["0-24-1", "0-23-2", "0-23-1", "0-22-1"],
            "primaryDocument": ["a.htm", "q.htm", "b.htm", "c.htm"]}}}
        read = []
        document_numbers = {
            "a.htm": self.numbers_for(2023, {"W": 600, "S": 400}) + self.numbers_for(2022, {"W": 550, "S": 350})
            + self.numbers_for(2021, {"W": 500, "S": 300}),
        }

        def fake_numbers(credentials_path, url, who):
            read.append(url.rsplit("/", 1)[1])
            return document_numbers.get(url.rsplit("/", 1)[1], [])
        periods = list(reversed(lisp_sec.chosen_periods(facts, {"period": "annual", "count": 3}, "t")))
        with mock.patch.object(lisp_sec_filings_module(), "sec_json", lambda url, creds, who: submissions), \
                mock.patch.object(lisp_sec, "company_cik", lambda *a: 4321), \
                mock.patch.object(lisp_sec_segments, "numbers_in_filing", fake_numbers):
            segments, description = lisp_sec_segments.revenue_by_segment("creds", "ABC", periods, [800.0, 900.0, 1000.0],
                                                                         "auto", "t")
        self.assertEqual(read, ["a.htm"])                    # the 10-Q isn't read for an annual model, and the first 10-K had it all
        self.assertEqual([name for name, _ in segments], ["W", "S"])
        self.assertIn("StatementBusinessSegmentsAxis (W, S)", description)

    def test_a_kind_that_is_not_known_is_an_error(self):
        with self.assertRaises(lisp_core.LispError) as caught:
            lisp_sec_segments.revenue_by_segment("creds", "ABC", self.periods([2023]), [1.0], "regional", "t")
        self.assertIn(':segments is "auto"', str(caught.exception))


def lisp_sec_filings_module():
    import lisp_sec_filings
    return lisp_sec_filings


# ---------------------------------------------------------------------------
# The Google workbook, and the builtin
# ---------------------------------------------------------------------------

class TestGoogleWorkbook(LispTestCase):

    def setUp(self):
        super().setUp()
        self.requests = []
        for patcher in (mock.patch.object(lisp_google, "access_token", lambda *a: "token"),
                        mock.patch.object(lisp_google, "google_request", self.fake_request)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.fail_on = None

    def fake_request(self, method, url, who, headers, body=None):
        body = json.loads(body)
        self.requests.append((url, body))
        if url == lisp_google.SHEETS_URL:
            return {"spreadsheetId": "ID1", "spreadsheetUrl": "https://docs.google.com/spreadsheets/d/ID1/edit",
                    "sheets": [{"properties": {"sheetId": 7 + i}} for i in range(len(body["sheets"]))]}
        if self.fail_on and self.fail_on in url:
            raise lisp_core.LispError("google-workbook: Google says (HTTP 500): oops")
        return {}

    def sheet(self, **more):
        sheet = {"name": "Model", "cells": [
            [("Title", ("title",)), None],
            [("Growth", ()), (0.1, ("input", "percent"))],
            [("Revenue", ("bold",)), ("=B2*100", ("money", "link"))],
            [("The date", ()), (datetime.date(2023, 12, 31), ("date",))],
            [("A flag", ()), (True, ())]]}
        sheet.update(more)
        return sheet

    def test_cells_are_written_with_their_kind_of_value_and_their_formats(self):
        url = lisp_google.google_workbook("creds", " My model ", [self.sheet(frozen_rows=1, frozen_columns=1,
                                                                             widths=[(0, 0, 300)])])
        self.assertEqual(url, "https://docs.google.com/spreadsheets/d/ID1/edit")
        made = self.requests[0][1]
        self.assertEqual(made["properties"]["title"], "My model")
        grid = made["sheets"][0]["properties"]["gridProperties"]
        self.assertEqual((grid["rowCount"], grid["columnCount"], grid["frozenRowCount"], grid["frozenColumnCount"]),
                         (5, 2, 1, 1))
        edits = self.requests[1][1]["requests"]
        rows = edits[0]["updateCells"]["rows"]
        self.assertEqual(edits[0]["updateCells"]["start"], {"sheetId": 7, "rowIndex": 0, "columnIndex": 0})
        self.assertEqual(rows[0]["values"][0]["userEnteredValue"], {"stringValue": "Title"})
        self.assertEqual(rows[0]["values"][1], {})                                         # an empty cell
        self.assertEqual(rows[1]["values"][1]["userEnteredValue"], {"numberValue": 0.1})
        self.assertEqual(rows[1]["values"][1]["userEnteredFormat"]["numberFormat"]["type"], "PERCENT")
        self.assertEqual(rows[1]["values"][1]["userEnteredFormat"]["backgroundColor"], lisp_google.PALE_YELLOW)
        self.assertEqual(rows[2]["values"][1]["userEnteredValue"], {"formulaValue": "=B2*100"})
        self.assertEqual(rows[2]["values"][1]["userEnteredFormat"]["textFormat"]["foregroundColor"], lisp_google.GREEN)
        self.assertEqual(rows[2]["values"][0]["userEnteredFormat"]["textFormat"]["bold"], True)
        self.assertEqual(rows[3]["values"][1]["userEnteredValue"], {"numberValue": 45291})        # 2023-12-31
        self.assertEqual(rows[4]["values"][1]["userEnteredValue"], {"boolValue": True})
        self.assertEqual(edits[1]["updateDimensionProperties"]["range"],
                         {"sheetId": 7, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1})

    def test_names_are_made_before_the_cells_that_use_them(self):
        lisp_google.google_workbook("creds", "Names", [self.sheet(names=[("growth_rate", "B2")])])
        edits = self.requests[1][1]["requests"]
        self.assertEqual(edits[0], {"addNamedRange": {"namedRange": {"name": "growth_rate", "range": {
            "sheetId": 7, "startRowIndex": 1, "endRowIndex": 2, "startColumnIndex": 1, "endColumnIndex": 2}}}})
        self.assertIn("updateCells", edits[1])

    def test_a_name_that_google_would_refuse_is_an_error_before_anything_is_made(self):
        for name in ("tax rate", "A1", "R1C1", "1rate", "x" * 251):
            with self.assertRaises(lisp_core.LispError, msg=name):
                lisp_google.google_workbook("creds", "T", [self.sheet(names=[(name, "B2")])])
        with self.assertRaises(lisp_core.LispError):
            lisp_google.google_workbook("creds", "T", [self.sheet(names=[("rate", "B2"), ("RATE", "B3")])])
        self.assertEqual(self.requests, [])

    def test_cell_indexes_count_from_zero(self):
        self.assertEqual(lisp_google.cell_indexes("A1"), (0, 0))
        self.assertEqual(lisp_google.cell_indexes("G12"), (11, 6))
        self.assertEqual(lisp_google.cell_indexes("AB3"), (2, 27))

    def test_a_long_tab_is_sent_in_pieces(self):
        cells = [[(i, ())] for i in range(450)]
        lisp_google.google_workbook("creds", "Long", [{"name": "Long", "cells": cells}])
        updates = [r for r in self.requests[1][1]["requests"] if "updateCells" in r]
        self.assertEqual([len(u["updateCells"]["rows"]) for u in updates], [200, 200, 50])
        self.assertEqual([u["updateCells"]["start"]["rowIndex"] for u in updates], [0, 200, 400])

    def test_styles_combine_and_an_unknown_one_is_an_error(self):
        combined = lisp_google.style_format(["total", "money", "data"])
        self.assertEqual(combined["textFormat"], {"bold": True, "foregroundColor": lisp_google.BLUE})
        self.assertIn("borders", combined)
        with self.assertRaises(lisp_core.LispError):
            lisp_google.style_format(["sparkly"])
        self.assertEqual(lisp_google.style_format(["title"])["textFormat"]["fontSize"], 14)

    def test_tabs_need_different_names(self):
        with self.assertRaises(lisp_core.LispError) as caught:
            lisp_google.google_workbook("creds", "T", [self.sheet(), self.sheet(name="model")])
        self.assertIn("different name", str(caught.exception))
        self.assertEqual(self.requests, [])

    def test_a_failure_after_the_spreadsheet_is_made_says_where_it_is(self):
        self.fail_on = ":batchUpdate"
        with self.assertRaises(lisp_core.LispError) as caught:
            lisp_google.google_workbook("creds", "T", [self.sheet()])
        self.assertIn("the spreadsheet was made, at https://docs.google.com/spreadsheets/d/ID1/edit, but isn't finished",
                      str(caught.exception))


class TestThreeStatementModelBuiltin(LispTestCase):
    """(three-statement-model creds "ABC" ...), from the facts (no network) to the request for Google."""

    def setUp(self):
        super().setUp()
        lisp_sec._parsed_facts.clear()
        self.addCleanup(lisp_sec._parsed_facts.clear)
        facts = made_up_facts(quarterly=True)
        self.written = []
        for patcher in (mock.patch.object(lisp_sec, "company_facts", lambda creds, company, who: facts),
                        mock.patch.object(lisp_google, "google_workbook",
                                          lambda creds, title, sheets: self.written.append((title, sheets)) or "https://sheet")):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.env[lisp_core.Symbol("creds")] = lisp_core.LispString("creds.json")

    def test_it_makes_the_sheet_and_gives_its_address(self):
        self.assertShows('(three-statement-model creds "abc" :segments #f)', '"https://sheet"')
        title, sheets = self.written[0]
        self.assertEqual(title, "ABC Inc. annual model")
        self.assertEqual(sheets[1]["cells"][0][0][0], "ABC Inc. (ABC): Income Statement")
        self.assertEqual(len(sheets[1]["cells"][2]), 2 + 3 + 5)           # 3 years in the facts, so 3 reported, and 5 forecast

    def test_options_choose_the_periods_and_the_title(self):
        self.run_lisp('(three-statement-model creds "ABC" :period "quarterly" :history 6 :forecast 2 :title "Quarters" :segments #f)')
        title, sheets = self.written[0]
        self.assertEqual(title, "Quarters")
        self.assertEqual(len(sheets[0]["cells"][2]), 2 + 6 + 2)

    def test_a_model_of_the_sheet_the_builtin_made_balances(self):
        self.run_lisp('(three-statement-model creds "ABC" :history 3 :forecast 4 :segments #f)')
        tabs = self.written[0][1]
        sheets = Sheets(tabs)
        balance = next(tab for tab in tabs if tab["name"] == "Balance Sheet")
        row = next(i for i, cells in enumerate(balance["cells"]) if cells[0] and cells[0][0].startswith("Check:"))
        self.assertEqual([round(sheets.value("Balance Sheet", row, column), 6) for column in range(1, 8)], [0.0] * 7)

    def test_segments_are_looked_for_unless_turned_off(self):
        calls = []

        def fake(credentials_path, company, periods, totals, kind, who):
            calls.append(kind)
            return None, "not found"
        with mock.patch.object(lisp_sec_segments, "revenue_by_segment", fake):
            self.run_lisp('(three-statement-model creds "ABC")')
            self.assertEqual(calls, ["auto"])
            self.assertIn("Revenue is modeled in total, not by segment: not found", "\n".join(
                fm_text for fm_text in [cell[0][0] for cell in next(tab for tab in self.written[0][1] if tab["name"] == "Notes")["cells"] if cell and cell[0]]))
            self.assertLispError('(three-statement-model creds "ABC" :segments "product")', "no product segments: not found")
            self.run_lisp('(three-statement-model creds "ABC" :segments #f)')
            self.assertEqual(calls, ["auto", "product"])

    def test_bad_options_are_errors(self):
        self.assertLispError('(three-statement-model creds "ABC" :period "monthly")', ':period is "annual", "semiannual" or "quarterly"')
        self.assertLispError('(three-statement-model creds "ABC" :history 0)', ":history is a whole number of periods")
        self.assertLispError('(three-statement-model creds "ABC" :forecast 2.5)', ":forecast is a whole number of periods")
        self.assertLispError('(three-statement-model creds "ABC" :years 5)', ":years isn't an option")


# ---------------------------------------------------------------------------
# Service companies: little inventory, costs and dividends tagged their own ways, acquired intangibles
# ---------------------------------------------------------------------------

def changed_facts(remove=(), rename=None, add=None):
    """ABC Inc.'s facts with some concepts taken out, renamed (old -> new), or added (new -> the amount of a year,
    in millions, as a function of its growth since 2021, for the three years)."""
    facts = made_up_facts()
    taxonomy = facts["facts"]["us-gaap"]
    for concept in remove:
        del taxonomy[concept]
    for old, new in (rename or {}).items():
        taxonomy[new] = taxonomy.pop(old)
    for concept, (kind, amount) in (add or {}).items():
        items = []
        for year in (2021, 2022, 2023):
            fact = {"val": amount(1.1 ** (year - 2021)) * MILLION, "form": "10-K", "filed": "%d-02-15" % (year + 1),
                    "fy": year, "fp": "FY", "accn": "k%d" % year}
            if kind == "flow":
                fact.update(start="%d-01-01" % year, end="%d-12-31" % year)
            else:
                fact["end"] = "%d-12-31" % year
            items.append(fact)
        taxonomy[concept] = {"label": "", "units": {"USD": items}}
    return facts


def build_from(facts, period="annual", history=3, forecast=3):
    return fm.build_model(facts, "ABC", period, history, forecast, "test", None)


class TestServiceCompanies(LispTestCase):

    def test_a_company_with_no_cost_of_revenue_has_payables_that_follow_revenue_not_zero(self):
        model = build_from(changed_facts(remove=["CostOfRevenue"]))
        sheets = evaluated(model)
        self.assertEqual(model.assumptions["payable-days"][1], "Payables, days of revenue")
        days = value(sheets, model, "Assumptions", "payable-days", 3)
        self.assertAlmostEqual(days, 70 * 1.21 / (1000 * 1.21) * 365)
        self.assertAlmostEqual(value(sheets, model, "Balance Sheet", "accounts-payable", 3),
                               70 * 1.1 ** 3 * 1.0, places=6)
        for i in range(6):
            self.assertAlmostEqual(value(sheets, model, "Balance Sheet", "check", i), 0, places=6)

    def test_a_company_with_a_cost_of_revenue_has_days_of_it(self):
        model = build()
        self.assertEqual(model.assumptions["payable-days"][1], "Payables, days of cost of revenue")

    def test_the_cost_of_services_excluding_depreciation_is_the_cost_of_revenue(self):
        model = build_from(changed_facts(rename={"CostOfRevenue": "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization"}))
        self.assertAlmostEqual(model.h.cost_of_revenue[1], 660)
        self.assertEqual(model.reported.sources["cost-of-revenue"],
                         ["CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization"])

    def test_selling_and_marketing_with_general_and_administrative_are_selling_general_and_administrative(self):
        model = build_from(changed_facts(remove=["SellingGeneralAndAdministrativeExpense"],
                                         add={"SellingAndMarketingExpense": ("flow", lambda g: 70 * g),
                                              "GeneralAndAdministrativeExpense": ("flow", lambda g: 50 * g)}))
        sheets = evaluated(model)
        for i, grow in enumerate((1.0, 1.1, 1.21)):
            self.assertAlmostEqual(value(sheets, model, "Income Statement", "selling", i), 120 * grow)
            self.assertAlmostEqual(value(sheets, model, "Income Statement", "operating-income", i), 200 * grow)

    def test_dividends_tagged_as_ordinary_dividends_are_found(self):
        model = build_from(changed_facts(rename={"PaymentsOfDividends": "PaymentsOfOrdinaryDividends"}))
        self.assertEqual(model.h.dividends, [-25.0] * 3)

    def test_depreciation_and_the_amortization_of_intangibles_reported_apart_are_added_for_the_total(self):
        facts = changed_facts(remove=["DepreciationDepletionAndAmortization"],
                              add={"Depreciation": ("flow", lambda g: 30 * g), "AmortizationOfIntangibleAssets": ("flow", lambda g: 10 * g),
                                   "IntangibleAssetsNetExcludingGoodwill": ("balance", lambda g: 100.0)})
        model = build_from(facts)
        sheets = evaluated(model)
        for i, grow in enumerate((1.0, 1.1, 1.21)):
            self.assertAlmostEqual(value(sheets, model, "Cash Flow", "depreciation", i), 30 * grow)
            self.assertAlmostEqual(value(sheets, model, "Cash Flow", "amortization", i), 10 * grow)
            # operating cash flow is as reported: net income + depreciation and amortization + stock compensation - 25
            self.assertAlmostEqual(value(sheets, model, "Cash Flow", "operating-cash-flow", i),
                                   value(sheets, model, "Income Statement", "net-income", i) + 40 * grow + 15 * grow - 25)

    def test_amortization_comes_off_the_intangibles_and_depreciation_off_the_plant(self):
        facts = changed_facts(remove=["DepreciationDepletionAndAmortization"],
                              add={"Depreciation": ("flow", lambda g: 30 * g), "AmortizationOfIntangibleAssets": ("flow", lambda g: 10 * g),
                                   "IntangibleAssetsNetExcludingGoodwill": ("balance", lambda g: 100.0)})
        model = build_from(facts)
        sheets = evaluated(model)
        rate = value(sheets, model, "Assumptions", "amortization-rate", 3)
        self.assertAlmostEqual(rate, 12.1 / 100)                          # 2023's amortization on 2022's intangibles
        self.assertAlmostEqual(value(sheets, model, "Cash Flow", "amortization", 3), rate * 100)
        self.assertAlmostEqual(value(sheets, model, "Balance Sheet", "intangible-assets", 3), 100 - rate * 100)
        i = 3
        self.assertAlmostEqual(value(sheets, model, "Balance Sheet", "property-plant-equipment", i),
                               value(sheets, model, "Balance Sheet", "property-plant-equipment", i - 1)
                               - value(sheets, model, "Cash Flow", "capital-expenditures", i)
                               - value(sheets, model, "Cash Flow", "depreciation", i))
        for i in range(6):
            self.assertAlmostEqual(value(sheets, model, "Balance Sheet", "check", i), 0, places=6)

    def test_a_company_that_reports_no_amortization_apart_has_none_and_keeps_its_intangibles(self):
        model = build()
        sheets = evaluated(model)
        self.assertAlmostEqual(value(sheets, model, "Cash Flow", "amortization", 3), 0)
        self.assertAlmostEqual(value(sheets, model, "Balance Sheet", "intangible-assets", 3),
                               value(sheets, model, "Balance Sheet", "intangible-assets", 2))

    def test_a_payouts_guess_for_years_is_the_average_of_the_last_three_not_the_last_one(self):
        model = build()
        sheets = evaluated(model)
        history = [value(sheets, model, "Assumptions", "buyback-payout", i) for i in range(3)]
        self.assertGreater(abs(history[2] - sum(history) / 3), 1e-4)
        self.assertAlmostEqual(value(sheets, model, "Assumptions", "buyback-payout", 3), sum(history) / 3)
        # (other assumptions are the last period's)
        self.assertAlmostEqual(value(sheets, model, "Assumptions", "tax-rate", 3), value(sheets, model, "Assumptions", "tax-rate", 2))
