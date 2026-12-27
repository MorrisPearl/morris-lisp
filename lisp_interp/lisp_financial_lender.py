"""A three-statement model of a consumer lender (see lisp_financial_bank.py, which this builds on).

A consumer lender (a credit card issuer, an installment lender, a car-title or payday lender, a student lender) is a
bank's business with different funding: it lends at high rates to people who sometimes do not repay, and funds what it lends
by borrowing -- bonds, bank lines, securitizations -- more than by deposits, which many have none of. So the model is a
bank's (a lender's drivers are its loans, the rates on them, its losses, and what it pays for funds), with these
differences:

  Cash and securities are percentages of LOANS, not of deposits. A lender without deposits has none to be a percentage of.
  Borrowings are, as for a bank, what is needed to fund the rest of the balance sheet; with no deposits, they fund all of it
    that the equity does not.
  The losses are the point. The allowance for credit losses is a percentage of loans, charge-offs a percentage of last
    period's loans (a card lender's are 3% to 6% a year, a subprime lender's 10% to 30%), and the provision is the charge-offs
    plus the growth of the allowance. A lender that grows fast must reserve for the loans it has not yet lost: its
    provision runs ahead of its charge-offs.
  The other costs (salaries, marketing, servicing) are, for a lender whose filings give only a total of costs, what is left
    of the costs after interest and the provision.

THE SEC'S FACTS for lenders vary: a card issuer tags its interest and fees on loans, an installment lender its "finance
charges" or revenues, and the loans may be notes receivable. The model needs interest (or revenue) and interest expense, the
provision for credit losses, the costs other than interest and the provision, the loans, total assets and equity, for every period;
without them the company is modeled as an ordinary one. There is no FDIC data for a lender that is not a bank, so no Credit Losses
tab; and the interest rates do not follow the federal funds rate (a lender's rates follow its own market, and most are fixed).
"""

import lisp_sec
import lisp_financial_bank as bank
import lisp_financial_model as model

Line, SheetLayout = model.Line, model.SheetLayout
INCOME, BALANCE, CASH_FLOW, ASSUMPTIONS = model.INCOME, model.BALANCE, model.CASH_FLOW, model.ASSUMPTIONS

LENDER_SIC_CODES = (6141, 6153, 6199)   # personal credit institutions; short-term business credit institutions; finance services (Synchrony's)
# (a company of the last, which is a catch-all, that has no loans and no provision is modeled as an ordinary company)

# A lender charges more, and loses more, than a bank: the bank model's limits on the starting guesses are too low for it.
LENDER_LIMITS = {
    "loan-yield": (0.0, 0.60),          # a year's interest and fees, of loans (payday loans: more)
    "allowance-ratio": (0.0, 0.40),     # of loans (a subprime lender's, under CECL: a quarter of its loans)
    "charge-off-rate": (-0.01, 0.40),   # a year's, of loans
}


def with_concepts(item, *more):
    """The bank's item with other concepts it may be reported under (after its own)."""
    return item[:3] + (item[3] + list(more), item[4])


MORE_CONCEPTS = {
    "interest-income": ["InterestAndFeeIncomeLoansConsumer", "InterestAndFeeIncomeLoansAndLeases"],
    "loan-interest": ["InterestAndFeeIncomeLoansConsumer", "InterestAndFeeIncomeLoansConsumerInstallment"],
    "interest-expense": ["InterestExpenseBorrowings", "InterestExpenseDebt"],
    "provision": ["ProvisionForLoanLossesExpensed", "ProvisionForLoanAndLeaseLosses"],
    "loans": ["NotesReceivableGross", "FinancingReceivableBeforeAllowanceForCreditLossAndFee"],
    "loans-net": ["NotesReceivableNet", "LoansReceivableNet"],
    "long-term-debt": ["DebtInstrumentCarryingAmount"],
}

LENDER_ITEMS = [with_concepts(item, *MORE_CONCEPTS[item[0]]) if item[0] in MORE_CONCEPTS else item for item in bank.BANK_ITEMS] + [
    # (a lender that gives its costs in one: all of them, interest and the provision too)
    ("costs-and-expenses", "Costs and expenses", "income", ["CostsAndExpenses", "OperatingExpenses"], None),
    ("revenue", "Revenues", "income", ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"], None),
]

LENDER_REQUIRED = [
    ("interest-income", "loan-interest", "revenue"), ("interest-expense",), ("provision",),
    ("noninterest-expense", "costs-and-expenses"), ("loans", "loans-net"), ("total-assets",),
    ("equity-including-minority", "stockholders-equity"),
]


class LenderHistory(bank.BankHistory):
    """A bank's reported numbers, filled in for a lender that reports its income in fewer parts: its revenues for its
    interest income; all of its interest income as interest on loans; and what is left of its costs for its noninterest expense."""

    def __init__(self, reported, segments=None):
        r = reported
        values = r.values
        for i in range(len(r.periods)):
            if values["interest-income"][i] is None:
                values["interest-income"][i] = values["loan-interest"][i] if values["loan-interest"][i] is not None \
                    else values["revenue"][i]
            if values["loan-interest"][i] is None:
                values["loan-interest"][i] = values["interest-income"][i]
            # (a company's tag for what it wrote off may be of a part, and say 0: where the allowance and the provision say
            # more was lost, the loss is what they say: BankHistory works it out when there are no charge-offs)
            if i >= 1 and not values["charge-offs"][i] and values["net-charge-offs"][i] is None:
                values["charge-offs"][i] = None
            if values["noninterest-expense"][i] is None and values["costs-and-expenses"][i] is not None:
                values["noninterest-expense"][i] = max(values["costs-and-expenses"][i] - (values["interest-expense"][i] or 0.0)
                                                       - (values["provision"][i] or 0.0), 0.0)
        super().__init__(reported, segments)


class LenderModel(bank.BankModel):
    """The model of a consumer lender: a bank's, with cash and securities as percentages of loans."""

    scale_key = "loans"

    def assumption_series(self):
        return [row[:4] + (LENDER_LIMITS.get(row[0], row[4]),) + row[5:] for row in super().assumption_series()]

    def income_layout(self):
        """A lender's other income (expense) is held as it was in the last period, not taken as 0: it can be large (a card issuer's
        share of its retail partners' profits is an expense of billions)."""
        inc = self.refs(INCOME, INCOME)

        def held(line):
            reported = line.cell
            line.cell = lambda i: reported(i) if not self.is_forecast(i) else "=%s" % inc("other-income", i - 1)
            line.label = "Other income (expense), held as it was in the period before"
            return line
        return model.replaced(super().income_layout(), "other-income", held)

    def find_house_prices(self, credentials_path, fdic_certs, who):
        """A lender is not in the FDIC's lists: no house prices where it lends."""

    def forecast_notes(self):
        return [
            "A lender's drivers are its loans, the rates on them, its losses, and the cost of what it borrows. Loans grow from the period before at the rate on the Assumptions tab (a year's rate, for quarters and half years too: a quarter's growth is (1 + the rate)^(its days / 365)). Cash and securities are percentages of loans. Deposits (if the lender has any) grow at their own rate.",
            "Borrowings are what funds the rest of the balance sheet: total assets less deposits, other liabilities, and equity. If loans grow faster than equity and deposits do, they grow; nothing keeps them from going negative: change the growth rates.",
            bank.UNREALIZED_GAINS_NOTE,
            "Interest is a rate times the balance at the end of the period before, so no formula refers to itself: on loans (the yield: interest and fees, or the revenues, if the lender gives no more), on securities and cash, on deposits, on borrowings. Net interest income is the difference. The rates do not follow the federal funds rate: type the rates you expect.",
            "The allowance for credit losses is a percentage of loans. Net charge-offs are a percentage of last period's loans. The provision is the charge-offs plus the growth of the allowance, so a lender that grows fast reserves for losses its new loans have not yet had.",
            "Noninterest income grows at the rate assumed (from the same period a year before, for quarters and half years). Noninterest expense (salaries, marketing, servicing: for a lender that gives only its total costs, what is left after interest and the provision) is the efficiency ratio times net revenue.",
            "Equity is last period's plus net income, less dividends and repurchases. The Cash Flow tab is the balance sheet seen as flows, and ends with the cash the balance sheet has: the second check line on the Balance Sheet says so.",
            "Other assets and liabilities (goodwill, and the rest) stay as they were, and so does other income (expense), the difference between the lines shown and the company's income before taxes: for a card issuer it is mostly what it pays its retail partners for a share of the profit. Regulatory capital ratios are not modeled.",
        ]


TEMPLATE = model.Template("consumer-lender", "a consumer lender", LENDER_ITEMS, LenderHistory, LenderModel, LENDER_REQUIRED,
                          LENDER_SIC_CODES)
