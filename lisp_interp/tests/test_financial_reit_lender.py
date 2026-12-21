"""The REIT and consumer lender models (lisp_financial_reit.py, lisp_financial_lender.py): made-up companies and a fake
Google -- no network. sheet_formulas.py works out the formulas of the sheets as Google would, which is how these tests
know the models balance, and that a lender's cash flow statement ends where its balance sheet does."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_financial_model as fm
from test_financial_bank_insurer import (INSURER_BALANCES, INSURER_FLOWS, ModelTestCase, build, company_facts, YEARS,
                                         insurer_amounts)

INCOME, BALANCE, CASH_FLOW, ASSUMPTIONS = fm.INCOME, fm.BALANCE, fm.CASH_FLOW, fm.ASSUMPTIONS

# ---------------------------------------------------------------------------
# A REIT. g is the years since 2021; the amounts are in millions.
# ---------------------------------------------------------------------------

REIT_REVENUE = 1000
OPERATING_COSTS = 400
INTEREST = 120
GAINS_ON_SALES = 30
IMPAIRMENTS = 10
ACQUIRED, IMPROVED = 400, 50
SHARES_SOLD = 200
DIVIDENDS_PAID = 500


def reit_amounts(year):
    g = year - 2021
    a = {"revenue": REIT_REVENUE + 100 * g, "depreciation": 300 + 20 * g, "cash": 100, "real_estate": 5000 + 300 * g,
         "other_assets": 200, "debt": 2500, "other_liabilities": 100}
    a["operating"] = a["revenue"] - OPERATING_COSTS - a["depreciation"]
    a["pretax"] = a["operating"] - INTEREST + GAINS_ON_SALES - IMPAIRMENTS
    a["tax"] = 2
    a["net_income"] = a["pretax"] - a["tax"]
    a["assets"] = a["cash"] + a["real_estate"] + a["other_assets"]
    a["equity"] = a["assets"] - a["debt"] - a["other_liabilities"]
    return a


def reit_flow(key):
    return lambda y: reit_amounts(y)[key]


REIT_FLOWS = {
    "Revenues": reit_flow("revenue"), "OperatingIncomeLoss": reit_flow("operating"), "InterestExpense": lambda y: INTEREST,
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest": reit_flow("pretax"),
    "IncomeTaxExpenseBenefit": reit_flow("tax"), "NetIncomeLoss": reit_flow("net_income"),
    "DepreciationDepletionAndAmortization": reit_flow("depreciation"),
    "GainLossOnSaleOfProperties": lambda y: GAINS_ON_SALES, "ImpairmentOfRealEstate": lambda y: IMPAIRMENTS,
    "PaymentsToAcquireRealEstate": lambda y: ACQUIRED, "PaymentsForCapitalImprovements": lambda y: IMPROVED,
    "ProceedsFromIssuanceOfCommonStock": lambda y: SHARES_SOLD, "PaymentsOfDividendsCommonStock": lambda y: DIVIDENDS_PAID,
    "NetCashProvidedByUsedInOperatingActivities": lambda y: reit_amounts(y)["net_income"] + reit_amounts(y)["depreciation"],
    "NetCashProvidedByUsedInInvestingActivities": lambda y: -(ACQUIRED + IMPROVED) + 100,
    "NetCashProvidedByUsedInFinancingActivities": lambda y: SHARES_SOLD + 300 - DIVIDENDS_PAID,
}
REIT_BALANCES = {
    "CashAndCashEquivalentsAtCarryingValue": reit_flow("cash"), "RealEstateInvestmentPropertyNet": reit_flow("real_estate"),
    "Assets": reit_flow("assets"), "LongTermDebt": reit_flow("debt"), "StockholdersEquity": reit_flow("equity"),
    "Liabilities": lambda y: reit_amounts(y)["assets"] - reit_amounts(y)["equity"],
    "LiabilitiesAndStockholdersEquity": reit_flow("assets"),
}


def reit_facts(flows=REIT_FLOWS, balances=REIT_BALANCES, **options):
    return company_facts("ABC Properties", flows, balances, **options)


class TestREITModel(ModelTestCase):

    def setUp(self):
        super().setUp()
        self.use(build(reit_facts(), "reit"))

    def test_it_balances_in_every_period(self):
        self.assertBalances(self.model.count)
        self.assertNoCircularFormulas()

    def test_the_real_estate_is_the_plant(self):
        last = self.model.history_count - 1
        self.assertAlmostEqual(self.v(BALANCE, "property-plant-equipment", last), reit_amounts(2023)["real_estate"])
        first = last + 1
        self.assertAlmostEqual(
            self.v(BALANCE, "property-plant-equipment", first),
            self.v(BALANCE, "property-plant-equipment", last) - self.v(CASH_FLOW, "capital-expenditures", first)
            - self.v(CASH_FLOW, "depreciation", first))

    def test_spending_on_property_is_what_was_acquired_and_improved(self):
        self.assertAlmostEqual(self.v(CASH_FLOW, "capital-expenditures", 2), -(ACQUIRED + IMPROVED))

    def test_ffo_is_net_income_and_depreciation_and_impairments_less_gains(self):
        for i, year in enumerate(YEARS):
            a = reit_amounts(year)
            self.assertAlmostEqual(self.v(INCOME, "ffo", i), a["net_income"] + a["depreciation"] + IMPAIRMENTS - GAINS_ON_SALES)
        self.assertAlmostEqual(self.v(INCOME, "ffo-per-share", 2), self.v(INCOME, "ffo", 2) / self.v(INCOME, "shares", 2))

    def test_no_gains_or_impairments_are_forecast(self):
        first = self.model.history_count
        self.assertEqual(self.v(INCOME, "ffo-gains", first), 0)
        self.assertEqual(self.v(INCOME, "ffo-impairments", first), 0)

    def test_dividends_are_a_share_of_ffo(self):
        last = self.model.history_count - 1
        self.assertAlmostEqual(self.v(ASSUMPTIONS, "dividend-payout", last), DIVIDENDS_PAID / self.v(INCOME, "ffo", last))
        first = last + 1
        self.assertAlmostEqual(self.v(CASH_FLOW, "dividends", first),
                               -self.v(ASSUMPTIONS, "dividend-payout", first) * self.v(INCOME, "ffo", first))

    def test_shares_sold_start_at_what_they_were_and_add_to_equity(self):
        first = self.model.history_count
        self.assertAlmostEqual(self.v(CASH_FLOW, "stock-issued", first - 1), SHARES_SOLD)
        self.assertAlmostEqual(self.v(ASSUMPTIONS, "stock-issued", first), SHARES_SOLD)
        self.assertAlmostEqual(self.v(CASH_FLOW, "stock-issued", first), SHARES_SOLD)
        self.assertAlmostEqual(
            self.v(BALANCE, "equity", first),
            self.v(BALANCE, "equity", first - 1) + self.v(INCOME, "net-income", first) + self.v(CASH_FLOW, "dividends", first)
            + self.v(CASH_FLOW, "repurchases", first) + SHARES_SOLD + self.v(CASH_FLOW, "stock-compensation", first))

    def test_borrowing_is_not_the_money_from_shares(self):
        self.assertAlmostEqual(self.v(CASH_FLOW, "borrowing", 2), 300)

    def test_the_cash_flow_statement_ends_where_the_balance_sheet_does(self):
        first = self.model.history_count
        self.assertAlmostEqual(
            self.v(CASH_FLOW, "financing-cash-flow", first),
            self.v(CASH_FLOW, "borrowing", first) + self.v(CASH_FLOW, "dividends", first) + self.v(CASH_FLOW, "repurchases", first)
            + self.v(CASH_FLOW, "stock-issued", first))

    def test_there_is_no_dcf_tab_and_the_notes_say_why(self):
        names = [tab["name"] for tab in self.model.sheets()]
        self.assertNotIn(fm.DCF, names)
        self.assertIn("No DCF tab", "\n".join(self.model.sources_for_notes()))

    def test_dividends_without_a_tag_of_their_own_are_what_was_paid_a_share_times_the_shares(self):
        flows = {k: v for k, v in REIT_FLOWS.items() if k != "PaymentsOfDividendsCommonStock"}
        facts = reit_facts(flows)
        per_share = [{"end": "%d-12-31" % y, "start": "%d-01-01" % y, "val": 5.0, "form": "10-K", "filed": "%d-02-15" % (y + 1),
                      "fy": y, "fp": "FY", "accn": "k%d" % y} for y in YEARS]
        facts["facts"]["us-gaap"]["CommonStockDividendsPerShareCashPaid"] = {"label": "", "units": {"USD/shares": per_share}}
        self.use(build(facts, "reit"))
        self.assertAlmostEqual(self.v(CASH_FLOW, "dividends", 2), -5.0 * 100)
        self.assertBalances(self.model.count)

    def test_a_trust_with_no_real_estate_on_its_balance_sheet_is_an_error(self):
        balances = {k: v for k, v in REIT_BALANCES.items() if k != "RealEstateInvestmentPropertyNet"}
        with self.assertRaises(fm.MissingLines) as caught:
            build(reit_facts(balances=balances), "reit")
        self.assertIn("Real estate investments", str(caught.exception))

    def test_a_company_with_plant_of_its_own_too_has_both_as_the_plant(self):
        balances = dict(REIT_BALANCES, PropertyPlantAndEquipmentNet=lambda y: 40)
        self.use(build(reit_facts(balances=balances), "reit"))
        self.assertAlmostEqual(self.v(BALANCE, "property-plant-equipment", 2), reit_amounts(2023)["real_estate"] + 40)
        self.assertBalances(self.model.count)

    def test_it_is_chosen_by_its_industry_code(self):
        self.assertEqual(fm.kind_for_industry(6798), "reit")


# ---------------------------------------------------------------------------
# A consumer lender, without deposits, that gives its costs in one.
# ---------------------------------------------------------------------------

LENDER_CHARGE_OFF_RATE = 0.08


def lender_amounts(year):
    g = year - 2021
    a = {"loans": 2000 + 200 * g, "cash": 100, "other_assets": 150, "debt": 1700 + 150 * g, "other_liabilities": 100}
    a["allowance"] = 0.10 * a["loans"]
    a["assets"] = a["cash"] + a["loans"] - a["allowance"] + a["other_assets"]
    a["equity"] = a["assets"] - a["debt"] - a["other_liabilities"]
    a["interest_income"] = 0.25 * a["loans"]
    a["interest"] = 0.06 * a["debt"]
    a["provision"] = 160 + 15 * g
    a["costs"] = a["interest"] + a["provision"] + 220 + 10 * g
    a["pretax"] = a["interest_income"] - a["costs"]
    a["tax"] = 0.25 * a["pretax"]
    a["net_income"] = a["pretax"] - a["tax"]
    return a


def lender_flow(key):
    return lambda y: lender_amounts(y)[key]


LENDER_FLOWS = {
    "InterestAndDividendIncomeOperating": lender_flow("interest_income"), "InterestExpenseBorrowings": lender_flow("interest"),
    "ProvisionForLoanLossesExpensed": lender_flow("provision"), "CostsAndExpenses": lender_flow("costs"),
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest": lender_flow("pretax"),
    "IncomeTaxExpenseBenefit": lender_flow("tax"), "NetIncomeLoss": lender_flow("net_income"),
    "NetCashProvidedByUsedInOperatingActivities": lambda y: lender_amounts(y)["net_income"] + 150,
    "NetCashProvidedByUsedInInvestingActivities": lambda y: -300, "NetCashProvidedByUsedInFinancingActivities": lambda y: 200,
    "PaymentsOfDividends": lambda y: 30,
}
LENDER_BALANCES = {
    "CashAndCashEquivalentsAtCarryingValue": lender_flow("cash"), "NotesReceivableGross": lender_flow("loans"),
    "FinancingReceivableAllowanceForCreditLosses": lender_flow("allowance"), "LongTermDebt": lender_flow("debt"),
    "Assets": lender_flow("assets"), "StockholdersEquity": lender_flow("equity"),
    "Liabilities": lambda y: lender_amounts(y)["assets"] - lender_amounts(y)["equity"],
    "LiabilitiesAndStockholdersEquity": lender_flow("assets"),
}


def lender_facts(flows=LENDER_FLOWS, balances=LENDER_BALANCES, **options):
    return company_facts("ABC Finance", flows, balances, **options)


class TestConsumerLenderModel(ModelTestCase):

    def setUp(self):
        super().setUp()
        self.use(build(lender_facts(), "consumer-lender"))

    def test_it_balances_and_its_cash_flow_statement_ends_where_the_balance_sheet_does(self):
        self.assertBalances(self.model.count)
        for i in range(self.model.history_count, self.model.count):
            self.assertAlmostEqual(self.v(BALANCE, "cash-check", i), 0, places=6)
        self.assertNoCircularFormulas()

    def test_interest_on_loans_is_all_its_interest_income_when_it_reports_no_more(self):
        for i, year in enumerate(YEARS):
            self.assertAlmostEqual(self.v(INCOME, "interest-loans", i), lender_amounts(year)["interest_income"])
            self.assertAlmostEqual(self.v(INCOME, "interest-securities", i), 0)

    def test_its_yield_is_not_cut_to_a_banks_limit(self):
        last = self.model.history_count - 1
        yield_on_loans = lender_amounts(2023)["interest_income"] / lender_amounts(2022)["loans"]
        self.assertGreater(yield_on_loans, 0.20)
        self.assertAlmostEqual(self.v(ASSUMPTIONS, "loan-yield", last + 1), yield_on_loans)

    def test_noninterest_expense_is_what_is_left_of_the_costs_after_interest_and_the_provision(self):
        a = lender_amounts(2023)
        self.assertAlmostEqual(self.v(INCOME, "noninterest-expense", 2), a["costs"] - a["interest"] - a["provision"])

    def test_cash_is_a_percentage_of_loans_not_of_deposits(self):
        first = self.model.history_count
        self.assertAlmostEqual(self.v(ASSUMPTIONS, "cash-to-loans", first), lender_amounts(2023)["cash"] / lender_amounts(2023)["loans"])
        self.assertAlmostEqual(self.v(BALANCE, "cash", first), self.v(ASSUMPTIONS, "cash-to-loans", first) * self.v(BALANCE, "loans", first))
        self.assertNotIn("cash-to-deposits", self.model.layouts[ASSUMPTIONS].row_of)

    def test_borrowings_fund_the_rest(self):
        first = self.model.history_count
        self.assertAlmostEqual(self.v(BALANCE, "borrowings", first),
                               self.v(BALANCE, "total-assets", first) - self.v(BALANCE, "other-liabilities", first)
                               - self.v(BALANCE, "equity", first))
        self.assertEqual(self.v(BALANCE, "deposits", first), 0)

    def test_the_provision_is_net_charge_offs_and_the_growth_of_the_allowance(self):
        first = self.model.history_count
        self.assertAlmostEqual(self.v(INCOME, "provision", first),
                               self.v(INCOME, "net-charge-offs", first) + self.v(BALANCE, "allowance", first)
                               - self.v(BALANCE, "allowance", first - 1))

    def test_a_charge_off_tag_of_zero_does_not_hide_the_losses(self):
        flows = dict(LENDER_FLOWS, FinancingReceivableAllowanceForCreditLossesWriteOffs=lambda y: 0)
        self.use(build(lender_facts(flows), "consumer-lender"))
        a, before = lender_amounts(2023), lender_amounts(2022)
        self.assertAlmostEqual(self.v(INCOME, "net-charge-offs", 2), a["provision"] - (a["allowance"] - before["allowance"]))

    def test_other_income_is_held_as_it_was(self):
        flows = dict(LENDER_FLOWS, NetIncomeLoss=lambda y: lender_amounts(y)["net_income"] - 25,
                     IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest=
                     lambda y: lender_amounts(y)["pretax"] - 25, IncomeTaxExpenseBenefit=lambda y: lender_amounts(y)["tax"])
        self.use(build(lender_facts(flows), "consumer-lender"))
        first = self.model.history_count
        self.assertAlmostEqual(self.v(INCOME, "other-income", first - 1), -25)
        self.assertAlmostEqual(self.v(INCOME, "other-income", first), -25)
        self.assertAlmostEqual(self.v(INCOME, "other-income", first + 1), -25)

    def test_the_notes_are_a_lenders(self):
        notes = "\n".join(self.model.sources_for_notes())
        self.assertIn("A lender's drivers", notes)
        self.assertNotIn("A bank's drivers", notes)

    def test_it_has_a_valuation_tab_like_a_banks_and_no_credit_losses_tab(self):
        names = [tab["name"] for tab in self.model.sheets()]
        self.assertIn(self.model.valuation_tab_name, names)
        self.assertNotIn("Credit Losses", names)

    def test_a_lender_that_does_not_report_its_provision_is_an_error(self):
        flows = {k: v for k, v in LENDER_FLOWS.items() if k != "ProvisionForLoanLossesExpensed"}
        with self.assertRaises(fm.MissingLines) as caught:
            build(lender_facts(flows), "consumer-lender")
        self.assertIn("Provision for credit losses", str(caught.exception))

    def test_it_is_chosen_by_its_industry_code(self):
        self.assertEqual(fm.kind_for_industry(6141), "consumer-lender")
        self.assertEqual(fm.kind_for_industry(6153), "consumer-lender")
        self.assertEqual(fm.kind_for_industry(6199), "consumer-lender")


# ---------------------------------------------------------------------------
# A reinsurer: an insurer whose filings tag some lines another way
# ---------------------------------------------------------------------------

class TestReinsurerTags(ModelTestCase):

    def test_net_investment_income_and_investments_may_have_the_tags_a_reinsurer_uses(self):
        flows = {("SupplementaryInsuranceInformationNetInvestmentIncome" if k == "NetInvestmentIncome" else k): v
                 for k, v in INSURER_FLOWS.items()}
        balances = {("SummaryOfInvestmentsOtherThanInvestmentsInRelatedPartiesCarryingAmount" if k == "Investments" else k): v
                    for k, v in INSURER_BALANCES.items()}
        self.use(build(company_facts("ABC Re", flows, balances), "insurer"))
        self.assertBalances(self.model.count)
        self.assertAlmostEqual(self.v(INCOME, "net-investment-income", 2), insurer_amounts(2023)["investment_income"])
        self.assertAlmostEqual(self.v(BALANCE, "investments", 2), insurer_amounts(2023)["investments"])
