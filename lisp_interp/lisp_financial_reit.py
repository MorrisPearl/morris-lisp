"""A three-statement model of a real estate investment trust (REIT), built on the ordinary company's (lisp_financial_model.py).

A REIT owns buildings, rents them, and pays most of what it earns to its shareholders (the law says at least 90% of its taxable
income). Its books differ from an ordinary company's in ways that matter:

  Depreciation is large, and the buildings do not wear out as the books say: they usually rise in value. So net income
    understates what the REIT earns, and the number everyone watches is FUNDS FROM OPERATIONS (FFO): net income plus the
    depreciation and amortization of real estate, plus impairments, less the gains on selling properties (a sale's gain is
    not rent). It is on the income statement, with FFO per share.
  Dividends are a percentage of FFO, not of net income (which can be a small number, or negative, for a REIT that pays well).
  The real estate is the plant: it is last period's plus what is spent on acquiring, developing and improving property (the
    capital expenditures, a percentage of revenue), less depreciation.
  A REIT grows by buying, and pays for it with debt and by selling new shares. The cash flow statement has the money from
    shares sold (in the history, as reported); in the forecast, it and the debt borrowed are amounts you type. Both start
    at the average of the last few years' (the last year's quarters'), so the REIT goes on funding itself as it has; a
    forecast that spends more than that takes the cash below zero: change them, or the spending.
  The rest is the model of an ordinary company: operating costs are a percentage of revenue, interest is a rate on last
    period's debt, and so on.

No DCF tab: a REIT's capital expenditures are mostly purchases of buildings, which are the business, not upkeep, so
"cash from operations less capital expenditures" is not the cash the owners could take out.

A REIT that owns mortgages and not buildings (an mREIT) has no real estate on its balance sheet; the model needs it, so
such a company is modeled as an ordinary one.
"""

import lisp_sec
import lisp_financial_model as model

Line, SheetLayout = model.Line, model.SheetLayout
INCOME, BALANCE, CASH_FLOW, ASSUMPTIONS = model.INCOME, model.BALANCE, model.CASH_FLOW, model.ASSUMPTIONS
safe_ratio = model.safe_ratio

REIT_SIC_CODES = (6798,)                    # real estate investment trusts
FFO_PAYOUT_LIMITS = (0.0, 2.0)              # dividends, as a fraction of FFO

# The revenue of a REIT is often tagged as rent. The first concept of the ordinary company's list that the company reports is used.
REIT_REVENUE = ("revenue", "Revenue", "income",
                ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "OperatingLeaseLeaseIncome",
                 "OperatingLeasesIncomeStatementLeaseRevenue", "RealEstateRevenueNet", "SalesRevenueNet"], None)

# (a partnership's payments to its partners are "capital distributions")
REIT_DIVIDENDS = ("dividends-paid", "Dividends paid", "cash-flow",
                  ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock", "PaymentsOfOrdinaryDividends", "PaymentsOfCapitalDistribution",
                   "ifrs-full:DividendsPaidClassifiedAsFinancingActivities"], None)
REIT_REPLACED = {"revenue": REIT_REVENUE, "dividends-paid": REIT_DIVIDENDS}

REIT_ITEMS = [REIT_REPLACED.get(item[0], item) for item in model.GENERAL_ITEMS] + [
    # (for a REIT whose payments to its shareholders have a tag of its own: what it declared a share, times its shares)
    ("dividends-per-share", "Dividends a share", "income",
     ["CommonStockDividendsPerShareCashPaid", "CommonStockDividendsPerShareDeclared"], None),
    # the buildings and land, after depreciation
    ("real-estate", "Real estate investments, net of depreciation", "balance",
     ["RealEstateInvestmentPropertyNet", "RealEstateInvestmentPropertyNetExcludingHeldForSale", "RealEstateInvestments"], None),
    # what is spent on property: bought, built, and improved
    ("real-estate-acquired", "Real estate acquired", "cash-flow",
     ["PaymentsToAcquireRealEstate", "PaymentsToAcquireCommercialRealEstate", "PaymentsToAcquireRealEstateHeldForInvestment",
      "PaymentsToAcquireRealEstateAndRealEstateJointVentures", "PaymentsToAcquireOtherRealEstate"], None),
    ("real-estate-developed", "Real estate developed", "cash-flow", ["PaymentsToDevelopRealEstateAssets"], None),
    ("real-estate-improved", "Capital improvements to real estate", "cash-flow", ["PaymentsForCapitalImprovements"], None),
    # in net income, and not rent
    ("gains-on-sales", "Gains on sales of properties", "cash-flow",
     ["GainLossOnSaleOfProperties", "GainsLossesOnSalesOfInvestmentRealEstate", "GainLossOnSaleOfRealEstateInvestmentPropertyNetOfTax",
      "GainLossOnSaleOfPropertyPlantEquipment", "GainLossOnDispositionOfAssets"], None),
    ("impairments", "Impairments of real estate", "cash-flow",
     ["ImpairmentOfRealEstate", "AssetImpairmentCharges", "ImpairmentOfLongLivedAssetsHeldForUse"], None),
    ("stock-issued", "Money from selling shares", "cash-flow",
     ["ProceedsFromIssuanceOfCommonStock", "ProceedsFromIssuanceOrSaleOfEquity"], None),
]

REIT_REQUIRED = [
    ("revenue",), ("real-estate", "property-plant-equipment"), ("total-assets",), ("equity-including-minority", "stockholders-equity"),
    ("depreciation-amortization", "depreciation-only"),
]


class REITHistory(model.History):
    """An ordinary company's reported numbers, with the real estate as the plant, the spending on property as capital
    expenditures, and the funds from operations."""

    def __init__(self, reported, segments=None):
        super().__init__(reported, None)
        r = reported
        z = r.zero_filled
        count = self.count
        # --- the real estate is the plant (with the company's own plant, a corporate office or the like, if it reports one)
        real_estate = z("real-estate")
        self.property_plant_equipment = [plant + estate for plant, estate in zip(self.property_plant_equipment, real_estate)]
        self.other_noncurrent_assets = [other - estate for other, estate in zip(self.other_noncurrent_assets, real_estate)]
        # --- what was spent on property (as capital expenditures, if the company reports it so)
        spent = [sum(x) for x in zip(z("real-estate-acquired"), z("real-estate-developed"), z("real-estate-improved"))]
        if any(spent):
            self.capital_expenditures = [-x for x in spent]
            self.other_investing = [cfi - capex for cfi, capex in zip(z("investing-cash-flow"), self.capital_expenditures)]
        # --- dividends: the payments reported, or what was paid a share times the shares (for a company whose payments have no tag of its own)
        for i in range(count):
            if r.values["dividends-paid"][i] is None and r.values["dividends-per-share"][i] is not None:
                self.dividends[i] = -r.values["dividends-per-share"][i] * self.shares[i]
        self.borrowing_and_other_financing = [cff - div - rep for cff, div, rep in
                                              zip(z("financing-cash-flow"), self.dividends, self.repurchases)]
        # --- funds from operations
        self.gains = z("gains-on-sales")
        self.impairments = z("impairments")
        self.ffo = [ni + dep + amort + impairment - gain for ni, dep, amort, impairment, gain in
                    zip(self.net_income, self.depreciation, self.amortization, self.impairments, self.gains)]
        # --- the money from selling shares is not "borrowing and other financing"
        self.stock_issued = z("stock-issued")
        self.borrowing_and_other_financing = [other - issued for other, issued in
                                              zip(self.borrowing_and_other_financing, self.stock_issued)]


class REITModel(model.Model):
    """The model of a REIT: an ordinary company's, with FFO, dividends from FFO, and money from selling shares."""

    has_valuation = False

    # --- Assumptions

    def assumption_series(self):
        h, n = self.h, self.history_count
        cf, inc = self.refs(CASH_FLOW, ASSUMPTIONS), self.refs(INCOME, ASSUMPTIONS)
        rows = []
        for row in super().assumption_series():
            key = row[0]
            if key == "dividend-payout":
                row = (key, "Dividends, % of funds from operations (FFO)", "percent",
                       [safe_ratio(-h.dividends[i], h.ffo[i]) for i in range(n)], FFO_PAYOUT_LIMITS,
                       lambda i: "=IFERROR(-%s/%s,0)" % (cf("dividends", i), inc("ffo", i)))
            elif key == "capital-expenditures-percent":
                row = (key, "Spending on property (acquired, developed, improved), % of revenue") + row[2:]
            elif key == "depreciation-percent":
                row = (key, "Depreciation of real estate (with the amortization, if not reported apart), % of revenue") + row[2:]
            rows.append(row)
        return rows

    def assumptions_layout(self):
        layout = super().assumptions_layout()
        cf = self.refs(CASH_FLOW, ASSUMPTIONS)

        def history(i):
            return "=%s" % cf("stock-issued", i) if i > 0 else None
        issued = Line("stock-issued", "Money from selling shares, millions", "money", (),
                      self.assumption_cells("stock-issued", [None] + list(self.h.stock_issued[1:]), model.NO_LIMITS, True, history))
        issued.editable = True
        return model.inserted_after(layout, "net-borrowing", [issued])

    def net_borrowing_line(self):
        """Debt borrowed (repaid), an amount: what it was in the periods reported; in the forecast, to begin with, the average of
        the last years' (the last year's quarters'), then what it was before."""
        bal = self.refs(BALANCE, ASSUMPTIONS)
        debt = self.h.debt
        series = [None] + [debt[i] - debt[i - 1] for i in range(1, self.history_count)]

        def history(i):
            if i == 0:
                return None
            return "=(%s+%s)-(%s+%s)" % (bal("current-debt", i), bal("long-term-debt", i),
                                        bal("current-debt", i - 1), bal("long-term-debt", i - 1))
        line = Line("net-borrowing", "Debt borrowed (repaid), millions", "money", (),
                    self.assumption_cells("net-borrowing", series, model.NO_LIMITS, True, history))
        line.editable = True
        return line

    # --- Income statement

    def income_layout(self):
        layout = super().income_layout()
        inc = self.refs(INCOME, INCOME)
        cf = self.refs(CASH_FLOW, INCOME)
        h = self.h

        def line(key, label, history_values, forecast, label_style=()):
            return Line(key, label, "money", label_style,
                        lambda i: history_values[i] if not self.is_forecast(i) else forecast(i))
        ffo_lines = [
            None,
            Line("ffo-header", "Funds from operations (FFO)", "money", ("section",), None),
            Line("ffo-net-income", "Net income", "money", (), lambda i: "=%s" % inc("net-income", i)),
            Line("ffo-depreciation", "Depreciation and amortization of real estate", "money", (),
                 lambda i: "=%s+%s" % (cf("depreciation", i), cf("amortization", i))),
            line("ffo-impairments", "Impairments of real estate (none forecast)", h.impairments, lambda i: 0.0),
            line("ffo-gains", "Less: gains on sales of properties (none forecast)", h.gains, lambda i: 0.0),
            Line("ffo", "Funds from operations (FFO)", "money", ("total",),
                 lambda i: "=%s+%s+%s-%s" % (inc("ffo-net-income", i), inc("ffo-depreciation", i), inc("ffo-impairments", i),
                                             inc("ffo-gains", i))),
            Line("ffo-per-share", "FFO per share, diluted", "per-share", (),
                 lambda i: '=IFERROR(%s/%s,"")' % (inc("ffo", i), inc("shares", i))),
        ]
        return model.inserted_after(layout, "eps", ffo_lines)

    # --- Balance sheet

    def balance_layout(self):
        cf = self.refs(CASH_FLOW, BALANCE)

        def equity_with_shares_sold(line):
            earlier = line.cell
            line.cell = lambda i: earlier(i) if not self.is_forecast(i) else earlier(i) + "+" + cf("stock-issued", i)
            line.label = "Stockholders' equity (with minority interests)"
            return line
        return model.replaced(super().balance_layout(), "equity", equity_with_shares_sold)

    # --- Cash flow statement

    def cash_flow_layout(self):
        layout = super().cash_flow_layout()
        a = self.refs(ASSUMPTIONS, CASH_FLOW)
        inc = self.refs(INCOME, CASH_FLOW)
        cf = self.refs(CASH_FLOW, CASH_FLOW)
        h = self.h

        def dividends_from_ffo(line):
            line.label = "Dividends paid"
            earlier = line.cell
            line.cell = lambda i: earlier(i) if not self.is_forecast(i) else \
                "=-%s*MAX(%s,0)" % (a("dividend-payout", i), inc("ffo", i))
            return line

        def financing_with_shares_sold(line):
            line.cell = lambda i: "=SUM(%s:%s)" % (cf("borrowing", i, True), cf("stock-issued", i, True))
            return line
        layout = model.replaced(layout, "dividends", dividends_from_ffo)
        issued = Line("stock-issued", "Money from selling shares", "money", (),
                      lambda i: h.stock_issued[i] if not self.is_forecast(i) else "=%s" % a("stock-issued", i))
        layout = model.inserted_after(layout, "repurchases", [issued])
        return model.replaced(layout, "financing-cash-flow", financing_with_shares_sold)

    def forecast_notes(self):
        return [
            "Revenue (rent) is last year's times one plus the growth assumed. Costs are percentages of revenue, and interest is a rate on last period's debt, as for an ordinary company.",
            "Funds from operations (FFO), on the Income Statement, is net income plus the depreciation and amortization of real estate and impairments, less the gains on selling properties: what the properties earn before depreciation that does not match their wear. Amortization here includes any that is not of real estate, which the company's own FFO leaves out; and a company's own FFO counts other adjustments (its share of joint ventures, for one). Gains and impairments are not forecast.",
            "Dividends are the percentage of FFO assumed (the REIT's payout of FFO, not of net income).",
            "The real estate is the plant: last period's plus what is spent on property (acquired, developed and improved: a percentage of revenue) less depreciation. Sales of property are not forecast.",
            "A REIT pays for what it buys with debt and with new shares. Debt borrowed and the money from selling shares are amounts on the Assumptions tab, starting at the average of the last few years' (the last year's quarters'), so the REIT goes on funding itself as it has: a forecast that spends more than that takes its cash below zero, so change them, or the spending. Shares sold add to equity but not to the share count, which grows at the rate assumed.",
            "Receivables and payables follow days of revenue. Equity is last period's plus net income, stock compensation and shares sold, less dividends and repurchases. Cash is last period's plus the net change in cash on the Cash Flow tab. Goodwill, intangibles, and the other assets and liabilities stay as they were.",
        ]

    def valuation_notes(self):
        return ["No DCF tab",
                "A REIT's capital expenditures are mostly purchases of buildings, which are its business, not upkeep, so cash from operations less capital expenditures is not what the owners could take out, and a discounted free cash flow means nothing for it: compare the price with FFO per share instead. (A share price given with :price was not used.)"]


TEMPLATE = model.Template("reit", "a real estate investment trust", REIT_ITEMS, REITHistory, REITModel, REIT_REQUIRED,
                          REIT_SIC_CODES)
