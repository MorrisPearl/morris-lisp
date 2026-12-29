"""Companies side by side, in a Google Sheet.

  (compare-companies creds '("ACN" "EFX" "CTSH") [:basis "revenue" :period "annual" :kind "auto" :title t])
  (compare-companies creds "KEY" :peers 5)            the company and the five comparable companies nearest to it in size

takes each company's most recent period from the SEC (as three-statement-model does) and puts them in one sheet,
a column for each, with the same rows for every company: the income statement, the balance sheet, the cash flow
statement, and a few ratios. Two companies' numbers are not comparable until they are the same size, so
`:basis` can show every amount as a percentage of the company's top line ("revenue": for a bank, its net
revenue, net interest income plus noninterest income) or of its balance sheet total ("assets"). Then a column
of medians shows what is typical of the group, and what a company does differently shows.

The rows are those of the company's kind (see lisp_financial_model.py): the ordinary company's, a bank's, or a
property and casualty insurer's. A group must be all one kind, so that the rows can be the same; "auto" chooses
by the SEC's industry codes, and says so if they differ.

With a basis there are two tabs besides the Notes: "Comparison", which is formulas -- each amount over the basis --
and "As reported", the numbers from the SEC in millions (blue), which they refer to, with the ratios. Without a
basis the numbers are on the "Comparison" tab itself.

While the market is open, a section at the top, below the companies' names, has each stock's QUOTE from Schwab -- the bid, the
ask, and how many shares are wanted and offered at them -- and the valuation is at the ask, what buying the stock now would cost.

At the bottom of the sheet are the VALUATION rows (lisp_financial_compare_valuation.py): what the market pays for each
company, against what it earns, owns, and pays out -- market value, enterprise value, and the multiples and yields they
make. They need share prices, which :prices says where to get: a list of them, #t for Alpha Vantage's latest, or (the
default) the asks, while the market is open, and otherwise the closing prices in the table stock_returns of the database
of market history, when it has them all. What a company earns is of the last four quarters it has reported, whatever period
the statements are of. The last rows are the days in the period, which the ratios use to make a quarter's flows a year's, and
whether options on the stock are listed.
:estimates adds what analysts expect the companies to earn (and the forward P/E that makes).

:peers chooses the companies to compare with: given one company, it finds those in its industry, in the table
ticker_industry of the database (lisp_financial_peers.py), nearest to it in market capitalization, and skips those the
SEC's statements cannot be used for (a second share class of the same company, another kind of company, another
currency, a report that is old). The company is the first column, the median column is of its peers alone, a column
beside it says how far the company is from them, and the valuation rows end with what the company would be worth at its
peers' median multiples. The Notes tab says who was chosen, and who was skipped, and why.
"""

import datetime
import math

from lisp_core import NETWORK, LispError, LispString, keyword_options, list_to_pairs
from lisp_data_common import text_list
import lisp_company_screen
import lisp_financial_compare_valuation as valuation
import lisp_house_prices
import lisp_local_economy
import lisp_mortgage_delinquency
import lisp_fed_holding
import lisp_fmp
import lisp_financial_bank as bank
import lisp_financial_model as model
import lisp_financial_peers as peers_module
import lisp_google
import lisp_schwab
import lisp_sec

COMPARISON, AS_REPORTED, NOTES = "Comparison", "As reported", "Notes"
BASES = ("none", "revenue", "assets")
LABEL_WIDTH = 330
COMPANY_WIDTH = 105
LEFT_OUT_WIDTH = 220                   # (wide enough to read why a company was left out)
FIRST_COMPANY_COLUMN = 1               # (column A has the labels)
COMPANY_ROW = 3                        # the sheet row (counted from 1) of the companies' names, below the title and the units
MOST_COMPANIES = 40
DEFAULT_PEERS = 5                      # :peers #t
MOST_PEERS = 15
TRIES_PER_PEER = 4                     # how many of the nearest in size to look at, for each peer wanted
OLDEST_REPORT_DAYS = {"annual": 456, "semiannual": 290, "quarterly": 200}      # a peer's latest period ended no longer ago than this
FAR_IN_SIZE = 4                        # a peer more than this many times as big as the company, or less than a fourth of it, is far from it
ESTIMATE_GAP_DAYS = 180                # an analysts' estimate is of a year after the latest reported if it is this much later


def today():
    return datetime.date.today()


# ---------------------------------------------------------------------------
# The rows of each kind of company
# ---------------------------------------------------------------------------
# A row is one of:
#   ("section", label)
#   ("money", key, label, getter, styles)      an amount, in millions: getter(history, i) -> number
#   ("absolute", key, label, getter, format)   a number that is not an amount to scale: shares, earnings per share
#   ("fact", key, label, getter, format)       something else known of the company: getter(its CompanyColumn) -> a number or
#                                              text, or None; if the format is "percent" it has a median
#   ("ratio", key, label, formula)             worked out on the sheet: formula(cell, year) -> text, where cell(key) is
#                                              the address of a row's cell in this column and year is 365 over the days
# The row with key "basis-revenue" is what "revenue" means for the kind; "total-assets" is what "assets" means.

def attr(name):
    return lambda h, i: getattr(h, name)[i]


def total(*getters):
    return lambda h, i: sum(getter(h, i) or 0.0 for getter in getters)


def ratio_of(numerator, denominator, annual=False):
    """A ratio row's formula: numerator over denominator (a year's, if `annual`), or blank."""
    def formula(cell, year):
        return '=IFERROR(%s%s/%s,"")' % (cell(numerator), "*" + year if annual else "", cell(denominator))
    return formula


def cash_flow_total(*names):
    return lambda h, i: sum((getattr(h, name)[i] or 0.0) for name in names)


GENERAL_ROWS = [
    ("section", "Income statement"),
    ("money", "revenue", "Revenue", attr("revenue"), ("bold",)),
    ("money", "cost-of-revenue", "Cost of revenue", attr("cost_of_revenue"), ()),
    ("money", "gross-profit", "Gross profit", attr("gross_profit"), ("total",)),
    ("money", "research", "Research and development", attr("research"), ()),
    ("money", "selling", "Selling, general and administrative", attr("selling_and_administrative"), ()),
    ("money", "other-operating", "Other operating expenses", attr("other_operating_expenses"), ()),
    ("money", "operating-income", "Operating income", attr("operating_income"), ("total",)),
    ("money", "interest-expense", "Interest expense", attr("interest_expense"), ()),
    ("money", "other-income", "Interest and other income, net", attr("other_income"), ()),
    ("money", "pretax-income", "Income before taxes", attr("pretax_income"), ("total",)),
    ("money", "income-tax", "Income taxes", attr("income_tax"), ()),
    ("money", "other-net-income", "Minority interests, discontinued operations, other", attr("other_net_income"), ()),
    ("money", "net-income", "Net income", attr("net_income"), ("total",)),
    ("absolute", "shares", "Diluted shares, millions", attr("shares"), "decimal"),
    ("absolute", "eps", "Earnings per share, diluted", lambda h, i: h.net_income[i] / h.shares[i] if h.shares[i] else None, "per-share"),
    ("section", "Balance sheet"),
    ("money", "cash", "Cash and equivalents", attr("cash"), ()),
    ("money", "short-term-investments", "Short-term investments", attr("short_term_investments"), ()),
    ("money", "receivables", "Receivables", attr("receivables"), ()),
    ("money", "inventory", "Inventory", attr("inventory"), ()),
    ("money", "other-current-assets", "Other current assets", attr("other_current_assets"), ()),
    ("money", "current-assets", "Total current assets", attr("current_assets"), ("total",)),
    ("money", "property-plant-equipment", "Property, plant and equipment", attr("property_plant_equipment"), ()),
    ("money", "goodwill", "Goodwill", attr("goodwill"), ()),
    ("money", "intangible-assets", "Intangible assets", attr("intangible_assets"), ()),
    ("money", "other-noncurrent-assets", "Other non-current assets", attr("other_noncurrent_assets"), ()),
    ("money", "total-assets", "Total assets", attr("total_assets"), ("total",)),
    ("money", "accounts-payable", "Accounts payable", attr("accounts_payable"), ()),
    ("money", "current-debt", "Current debt", attr("current_debt"), ()),
    ("money", "other-current-liabilities", "Other current liabilities", attr("other_current_liabilities"), ()),
    ("money", "current-liabilities", "Total current liabilities", attr("current_liabilities"), ("total",)),
    ("money", "long-term-debt", "Long-term debt", attr("long_term_debt"), ()),
    ("money", "other-noncurrent-liabilities", "Other non-current liabilities", attr("other_noncurrent_liabilities"), ()),
    ("money", "total-liabilities", "Total liabilities",
     total(attr("current_liabilities"), attr("long_term_debt"), attr("other_noncurrent_liabilities")), ("total",)),
    ("money", "equity", "Stockholders' equity (with minority interests)", attr("equity"), ("total",)),
    # (a number that isn't the company's own: see find_unlisted_debt)
    ("money", "unlisted-debt", "Memo: debt that isn't in the debt lines (from FMP, or estimated; part of the other liabilities)", None, ("italic",)),
    ("section", "Cash flow statement"),
    ("money", "cf-net-income", "Net income", attr("net_income"), ()),
    ("money", "depreciation", "Depreciation (and amortization, if not reported apart)", attr("depreciation"), ()),
    ("money", "amortization", "Amortization of intangible assets", attr("amortization"), ()),
    ("money", "stock-compensation", "Stock-based compensation", attr("stock_compensation"), ()),
    ("money", "change-in-receivables", "Change in receivables", attr("change_in_receivables"), ()),
    ("money", "change-in-inventory", "Change in inventory", attr("change_in_inventory"), ()),
    ("money", "change-in-payables", "Change in payables", attr("change_in_payables"), ()),
    ("money", "other-operating-activities", "Other operating activities", attr("other_operating"), ()),
    ("money", "operating-cash-flow", "Cash from operations",
     cash_flow_total("net_income", "depreciation", "amortization", "stock_compensation", "change_in_receivables",
                     "change_in_inventory", "change_in_payables", "other_operating"), ("total",)),
    ("money", "capital-expenditures", "Capital expenditures", attr("capital_expenditures"), ()),
    ("money", "other-investing", "Other investing activities", attr("other_investing"), ()),
    ("money", "investing-cash-flow", "Cash from investing", cash_flow_total("capital_expenditures", "other_investing"), ("total",)),
    ("money", "borrowing", "Debt borrowed (repaid) and other financing", attr("borrowing_and_other_financing"), ()),
    ("money", "dividends", "Dividends paid", attr("dividends"), ()),
    ("money", "repurchases", "Shares repurchased", attr("repurchases"), ()),
    ("money", "financing-cash-flow", "Cash from financing", cash_flow_total("borrowing_and_other_financing", "dividends", "repurchases"), ("total",)),
    ("section", "Ratios"),
    ("ratio", "gross-margin", "Gross margin", ratio_of("gross-profit", "revenue")),
    ("ratio", "operating-margin", "Operating margin", ratio_of("operating-income", "revenue")),
    ("ratio", "net-margin", "Net margin", ratio_of("net-income", "revenue")),
    ("ratio", "tax-rate", "Tax rate (on income before taxes)", ratio_of("income-tax", "pretax-income")),
    ("ratio", "free-cash-flow-margin", "Free cash flow (cash from operations less capital expenditures) / revenue",
     lambda cell, year: '=IFERROR((%s+%s)/%s,"")' % (cell("operating-cash-flow"), cell("capital-expenditures"), cell("revenue"))),
    ("ratio", "return-on-equity", "Return on equity (a year's net income / equity)", ratio_of("net-income", "equity", annual=True)),
    ("ratio", "return-on-assets", "Return on assets (a year's net income / assets)", ratio_of("net-income", "total-assets", annual=True)),
    ("ratio", "debt-to-equity", "Debt / equity",
     lambda cell, year: '=IFERROR((%s+%s+%s)/%s,"")' % (cell("current-debt"), cell("long-term-debt"), cell("unlisted-debt"),
                                                        cell("equity"))),
    ("ratio", "net-debt-to-operating-income", "Net debt / a year's operating income",
     lambda cell, year: '=IFERROR((%s+%s+%s-%s-%s)/(%s*%s),"")' % (cell("current-debt"), cell("long-term-debt"),
                                                                    cell("unlisted-debt"), cell("cash"),
                                                                    cell("short-term-investments"), cell("operating-income"), year)),
    ("ratio", "current-ratio", "Current assets / current liabilities", ratio_of("current-assets", "current-liabilities")),
    ("ratio", "receivable-days", "Receivables, days of revenue",
     lambda cell, year: '=IFERROR(%s/(%s*%s)*365,"")' % (cell("receivables"), cell("revenue"), year)),
    ("ratio", "capital-expenditures-percent", "Capital expenditures / revenue",
     lambda cell, year: '=IFERROR(-%s/%s,"")' % (cell("capital-expenditures"), cell("revenue"))),
]

BANK_ROWS = [
    ("section", "Income statement"),
    ("money", "interest-loans", "Interest and fees on loans", attr("interest_on_loans"), ()),
    ("money", "interest-securities", "Interest on securities and other", attr("interest_on_securities"), ()),
    ("money", "interest-income", "Total interest income", attr("interest_income"), ("total",)),
    ("money", "interest-deposits", "Interest on deposits", attr("interest_on_deposits"), ()),
    ("money", "interest-borrowings", "Interest on borrowings", attr("interest_on_borrowings"), ()),
    ("money", "interest-expense", "Total interest expense", attr("interest_expense"), ("total",)),
    ("money", "net-interest-income", "Net interest income", attr("net_interest_income"), ("total",)),
    ("money", "noninterest-income", "Noninterest income", attr("noninterest_income"), ()),
    ("money", "basis-revenue", "Net revenue (net interest income plus noninterest income)",
     total(attr("net_interest_income"), attr("noninterest_income")), ("total",)),
    ("money", "noninterest-expense", "Noninterest expense", attr("noninterest_expense"), ()),
    ("money", "pre-provision-profit", "Profit before credit losses",
     lambda h, i: h.net_interest_income[i] + h.noninterest_income[i] - h.noninterest_expense[i], ("total",)),
    ("money", "provision", "Provision for credit losses", attr("provision"), ()),
    ("money", "other-income", "Other income (expense)", attr("other_income"), ()),
    ("money", "pretax-income", "Income before taxes", attr("pretax_income"), ("total",)),
    ("money", "income-tax", "Income taxes", attr("income_tax"), ()),
    ("money", "other-net-income", "Minority interests, preferred dividends, other", attr("other_net_income"), ()),
    ("money", "net-income", "Net income", attr("net_income"), ("total",)),
    ("money", "preferred-dividends", "Preferred dividends", attr("preferred_dividends"), ()),
    ("money", "income-to-common", "Net income to common shareholders",
     lambda h, i: h.net_income[i] - h.preferred_dividends[i], ("total",)),
    ("money", "net-charge-offs", "Memo: net charge-offs", attr("net_charge_offs"), ("italic",)),
    ("absolute", "shares", "Diluted shares, millions", attr("shares"), "decimal"),
    ("absolute", "eps", "Earnings per share, diluted (net income to common shareholders / shares)",
     lambda h, i: (h.net_income[i] - h.preferred_dividends[i]) / h.shares[i] if h.shares[i] else None, "per-share"),
    ("section", "Balance sheet"),
    ("money", "cash", "Cash and equivalents", attr("cash"), ()),
    ("money", "securities", "Securities (available for sale and held to maturity)", attr("securities"), ()),
    ("money", "available-for-sale-gain", bank.AVAILABLE_FOR_SALE_GAIN_LABEL, attr("available_for_sale_gain"), ("italic",)),
    ("money", "held-to-maturity-gain", bank.HELD_TO_MATURITY_GAIN_LABEL, attr("held_to_maturity_gain"), ("italic",)),
    ("money", "loans", "Loans, before the allowance", attr("loans"), ()),
    ("money", "allowance", "Less: allowance for credit losses", attr("allowance"), ()),
    ("money", "net-loans", "Loans, net of the allowance", attr("net_loans"), ("total",)),
    ("money", "goodwill-and-intangibles", "Goodwill and intangible assets", attr("goodwill_and_intangibles"), ()),
    ("money", "other-assets", "Other assets", attr("other_assets"), ()),
    ("money", "total-assets", "Total assets", attr("total_assets"), ("total",)),
    ("money", "deposits", "Deposits", attr("deposits"), ()),
    ("money", "borrowings", "Borrowings", attr("borrowings"), ()),
    ("money", "other-liabilities", "Other liabilities", attr("other_liabilities"), ()),
    ("money", "total-liabilities", "Total liabilities", total(attr("deposits"), attr("borrowings"), attr("other_liabilities")), ("total",)),
    ("money", "equity", "Stockholders' equity (with minority interests)", attr("equity"), ("total",)),
    ("money", "preferred-and-minority", "Memo: preferred stock and minority interests", attr("preferred_and_minority"), ("italic",)),
    ("section", "Cash flow statement"),
    ("money", "cf-net-income", "Net income", attr("net_income"), ()),
    ("money", "other-operating-activities", "Other operating activities", attr("other_operating"), ()),
    ("money", "operating-cash-flow", "Cash from operations", cash_flow_total("net_income", "other_operating"), ("total",)),
    ("money", "change-in-loans", "Increase in loans, net of the allowance", attr("change_in_loans"), ()),
    ("money", "change-in-securities", "Increase in securities", attr("change_in_securities"), ()),
    ("money", "other-investing", "Other investing activities", attr("other_investing"), ()),
    ("money", "investing-cash-flow", "Cash from investing", cash_flow_total("change_in_loans", "change_in_securities", "other_investing"), ("total",)),
    ("money", "change-in-deposits", "Increase in deposits", attr("change_in_deposits"), ()),
    ("money", "change-in-borrowings", "Increase in borrowings", attr("change_in_borrowings"), ()),
    ("money", "dividends", "Dividends paid", attr("dividends"), ()),
    ("money", "repurchases", "Shares repurchased", attr("repurchases"), ()),
    ("money", "other-financing", "Other financing activities", attr("other_financing"), ()),
    ("money", "financing-cash-flow", "Cash from financing",
     cash_flow_total("change_in_deposits", "change_in_borrowings", "dividends", "repurchases", "other_financing"), ("total",)),
    ("section", "Ratios"),
    ("ratio", "efficiency-ratio", "Efficiency ratio (noninterest expense / net revenue)", ratio_of("noninterest-expense", "basis-revenue")),
    ("ratio", "net-interest-margin", "Net interest margin (a year's net interest income / cash, securities, loans)",
     lambda cell, year: '=IFERROR(%s*%s/(%s+%s+%s),"")' % (cell("net-interest-income"), year, cell("cash"), cell("securities"), cell("loans"))),
    ("ratio", "loan-yield", "Interest rate on loans (a year's interest / loans)", ratio_of("interest-loans", "loans", annual=True)),
    ("ratio", "deposit-cost", "Interest rate on deposits (a year's interest / deposits)", ratio_of("interest-deposits", "deposits", annual=True)),
    ("ratio", "return-on-equity", "Return on equity (a year's net income / equity)", ratio_of("net-income", "equity", annual=True)),
    ("ratio", "return-on-assets", "Return on assets (a year's net income / assets)", ratio_of("net-income", "total-assets", annual=True)),
    ("ratio", "loans-to-deposits", "Loans / deposits", ratio_of("loans", "deposits")),
    ("ratio", "equity-to-assets", "Equity / assets", ratio_of("equity", "total-assets")),
    ("ratio", "allowance-to-loans", "Allowance / loans", ratio_of("allowance", "loans")),
    ("ratio", "charge-off-rate", "Net charge-offs (a year's) / loans", ratio_of("net-charge-offs", "loans", annual=True)),
]

INSURER_ROWS = [
    ("section", "Income statement"),
    ("money", "premiums-earned", "Premiums earned", attr("premiums"), ()),
    ("money", "net-investment-income", "Net investment income", attr("investment_income"), ()),
    ("money", "realized-gains", "Realized investment gains (losses)", attr("gains"), ()),
    ("money", "other-revenue", "Other revenue", attr("other_revenue"), ()),
    ("money", "basis-revenue", "Total revenues", attr("revenue"), ("total",)),
    ("money", "losses", "Losses and loss adjustment expense", attr("losses"), ()),
    ("money", "other-expenses", "Policy acquisition, underwriting, and other expenses", attr("other_expenses"), ()),
    ("money", "interest-expense", "Interest expense", attr("interest_expense"), ()),
    ("money", "pretax-income", "Income before taxes", attr("pretax_income"), ("total",)),
    ("money", "income-tax", "Income taxes", attr("income_tax"), ()),
    ("money", "other-net-income", "Minority interests, preferred dividends, other", attr("other_net_income"), ()),
    ("money", "net-income", "Net income", attr("net_income"), ("total",)),
    ("money", "underwriting-income", "Memo: underwriting income (premiums less losses and other expenses)",
     lambda h, i: h.premiums[i] - h.losses[i] - h.other_expenses[i], ("italic",)),
    ("absolute", "shares", "Diluted shares, millions", attr("shares"), "decimal"),
    ("absolute", "eps", "Earnings per share, diluted", lambda h, i: h.net_income[i] / h.shares[i] if h.shares[i] else None, "per-share"),
    ("section", "Balance sheet"),
    ("money", "cash", "Cash and equivalents", attr("cash"), ()),
    ("money", "investments", "Investments", attr("investments"), ()),
    ("money", "premiums-receivable", "Premiums receivable", attr("premiums_receivable"), ()),
    ("money", "reinsurance-recoverable", "Reinsurance recoverables", attr("reinsurance_recoverable"), ()),
    ("money", "deferred-acquisition-costs", "Deferred policy acquisition costs", attr("deferred_acquisition_costs"), ()),
    ("money", "goodwill", "Goodwill", attr("goodwill"), ()),
    ("money", "intangible-assets", "Intangible assets", attr("intangible_assets"), ()),
    ("money", "other-assets", "Other assets", attr("other_assets"), ()),
    ("money", "total-assets", "Total assets", attr("total_assets"), ("total",)),
    ("money", "loss-reserves", "Loss and loss adjustment expense reserves", attr("loss_reserves"), ()),
    ("money", "unearned-premiums", "Unearned premiums", attr("unearned_premiums"), ()),
    ("money", "debt", "Debt", attr("debt"), ()),
    ("money", "other-liabilities", "Other liabilities", attr("other_liabilities"), ()),
    ("money", "total-liabilities", "Total liabilities",
     total(attr("loss_reserves"), attr("unearned_premiums"), attr("debt"), attr("other_liabilities")), ("total",)),
    ("money", "equity", "Stockholders' equity (with minority interests)", attr("equity"), ("total",)),
    ("section", "Cash flow statement"),
    ("money", "cf-net-income", "Net income", attr("net_income"), ()),
    ("money", "change-in-reserves", "Increase in loss reserves", attr("change_in_reserves"), ()),
    ("money", "change-in-unearned", "Increase in unearned premiums", attr("change_in_unearned"), ()),
    ("money", "change-in-receivable", "Increase in premiums receivable", attr("change_in_receivable"), ()),
    ("money", "change-in-reinsurance", "Increase in reinsurance recoverables", attr("change_in_reinsurance"), ()),
    ("money", "change-in-acquisition-costs", "Increase in deferred acquisition costs", attr("change_in_acquisition_costs"), ()),
    ("money", "other-operating-activities", "Other operating activities", attr("other_operating"), ()),
    ("money", "operating-cash-flow", "Cash from operations",
     cash_flow_total("net_income", "change_in_reserves", "change_in_unearned", "change_in_receivable", "change_in_reinsurance",
                     "change_in_acquisition_costs", "other_operating"), ("total",)),
    ("money", "investment-purchases", "Net purchases of investments", attr("investment_purchases"), ()),
    ("money", "other-investing", "Other investing activities", attr("other_investing"), ()),
    ("money", "investing-cash-flow", "Cash from investing", cash_flow_total("investment_purchases", "other_investing"), ("total",)),
    ("money", "borrowing", "Debt borrowed (repaid) and other financing", attr("borrowing_and_other_financing"), ()),
    ("money", "dividends", "Dividends paid", attr("dividends"), ()),
    ("money", "repurchases", "Shares repurchased", attr("repurchases"), ()),
    ("money", "financing-cash-flow", "Cash from financing", cash_flow_total("borrowing_and_other_financing", "dividends", "repurchases"), ("total",)),
    ("section", "Ratios"),
    ("ratio", "loss-ratio", "Loss ratio (losses / premiums earned)", ratio_of("losses", "premiums-earned")),
    ("ratio", "expense-ratio", "Expense ratio (other expenses / premiums earned)", ratio_of("other-expenses", "premiums-earned")),
    ("ratio", "combined-ratio", "Combined ratio (under 100% is an underwriting profit)",
     lambda cell, year: '=IFERROR((%s+%s)/%s,"")' % (cell("losses"), cell("other-expenses"), cell("premiums-earned"))),
    ("ratio", "investment-yield", "Net investment income (a year's) / investments and cash",
     lambda cell, year: '=IFERROR(%s*%s/(%s+%s),"")' % (cell("net-investment-income"), year, cell("investments"), cell("cash"))),
    ("ratio", "return-on-equity", "Return on equity (a year's net income / equity)", ratio_of("net-income", "equity", annual=True)),
    ("ratio", "premiums-to-equity", "A year's premiums earned / equity", ratio_of("premiums-earned", "equity", annual=True)),
    ("ratio", "reserves-to-equity", "Loss reserves / equity", ratio_of("loss-reserves", "equity")),
    ("ratio", "investments-to-equity", "Investments and cash / equity",
     lambda cell, year: '=IFERROR((%s+%s)/%s,"")' % (cell("investments"), cell("cash"), cell("equity"))),
]

ROWS = {"general": GENERAL_ROWS, "bank": BANK_ROWS, "insurer": INSURER_ROWS}

# The rows of the quotes at the top, while the market is open: (key, label, the field of a lisp_schwab.LiveQuote, format).
QUOTE_ROWS = [
    ("bid", "Bid price", "bid", "per-share"),
    ("bid-size", "Bid size, shares", "bid_size", "count"),
    ("ask", "Ask price", "ask", "per-share"),
    ("ask-size", "Ask size, shares", "ask_size", "count"),
]

IMPLIED_KINDS = ("implied", "implied-median", "implied-gap")
BASIS_NAMES = {"general": "revenue", "bank": "net revenue (net interest income plus noninterest income)",
               "insurer": "total revenues"}


# ---------------------------------------------------------------------------
# One company's numbers
# ---------------------------------------------------------------------------

class FourQuartersAmounts:
    """A company's amounts over the last four quarters reported (lisp_sec.last_four_quarters), read as its statements are:
    `end`, the day they end; value(getter), a statement row's amount; and `from_the_year`, the labels of the lines whose
    amounts are the fiscal year's instead, because the latest reports don't give them. (Many companies report some lines,
    such as depreciation, only once a year, or change the concept they report one as.)"""

    def __init__(self, facts, template):
        period = lisp_sec.last_four_quarters(facts)
        year = period.year if isinstance(period, lisp_sec.FourQuarters) else period
        self.end = period.end
        self.from_the_year = []
        reported = model.Reported(facts, [year, period], template.items)
        not_in_four_quarters = set()
        for key, label, statement, _, _ in template.items:
            in_the_year, in_four_quarters = reported.values[key]
            if in_four_quarters is None:
                not_in_four_quarters.add(key)
            if statement != "balance" and in_four_quarters is None and in_the_year:
                reported.values[key][1] = in_the_year
                if not key.startswith("eps") and key != "income-to-common":   # (no use for per-share lines; see below)
                    self.from_the_year.append(label)
        if "income-to-common" in reported.values:
            income_to_common_of_four_quarters(reported.values, not_in_four_quarters)
        self.mistakes = reported.mistake_notes()
        self.history = template.history_class(reported)

    def value(self, getter):
        number = getter(self.history, 1)
        return None if number is None else float(number)


def income_to_common_of_four_quarters(values, not_reported):
    """Many banks tag their income for the common shareholders only in the annual report. The year's amount is no measure
    of the four quarters (First Internet Bancorp's year was a loss, and its four quarters a profit), so the four quarters'
    is their net income less what was not the common shareholders' in the year. values is Reported's, of [the year, the four
    quarters], in which the year's amount has been copied to the four quarters for the lines in not_reported."""
    if "income-to-common" not in not_reported:
        return
    in_the_year, _ = values["income-to-common"]
    net_in_the_year, net_in_four_quarters = values["net-income"]
    if in_the_year is None or net_in_the_year is None or net_in_four_quarters is None or "net-income" in not_reported:
        values["income-to-common"][1] = None
    else:
        values["income-to-common"][1] = net_in_four_quarters - (net_in_the_year - in_the_year)


class CompanyColumn:
    """One company's most recent period: its names, period, currency, and the value of every row."""

    def __init__(self, credentials_path, company, kind_wanted, period, who, source="auto"):
        data = model.company_data(credentials_path, company, source, who)
        facts = data.facts
        self.fdic_certs = data.fdic_certs            # the banks' certificate numbers, if its numbers are from the FDIC
        self.certificates = []          # its banks' certificate numbers, wherever its numbers are from (add_certificates)
        self.shares_traded = None       # its stock's lisp_schwab.SharesTraded
        self.lending = None             # house prices where a bank lends (lisp_house_prices.LendingReport)
        self.economy = None             # jobs and unemployment there (lisp_local_economy.EconomyReport)
        self.delinquency = None         # mortgages late there (lisp_mortgage_delinquency.DelinquencyReport)
        self.ticker = str(company).upper()
        self.cik = facts.get("cik")
        self.name = facts.get("entityName") or self.ticker
        self.note = data.note           # (where its numbers came from, if not the SEC: its banks' Call Reports)
        self.market = {}                # what the market gives (a number for each of the keys): the price, analysts' estimates
        self.quote = None               # its lisp_schwab.LiveQuote, while the market is open
        self.at_the_ask = False         # whether its price is that quote's ask
        self.has_options = None         # whether options on its stock are listed (None: not known)
        sic, self.industry = data.sic, data.description
        guess = model.kind_for_industry(sic)
        # (a company of a kind that has no rows of its own here -- an asset manager, a REIT, a consumer lender -- is compared with the ordinary companies)
        self.industry_kind = guess if guess in ROWS else "general"
        self.kind = kind_wanted if kind_wanted != "auto" else self.industry_kind
        template = model.templates()[self.kind]
        may_use_call_reports = self.kind == "bank" and source == "auto" and not data.fdic_certs
        try:
            periods = list(reversed(lisp_sec.chosen_periods(facts, {"period": period, "count": 2}, who)))
        except lisp_sec.NoPeriods as problem:
            # (a bank that has just sold its stock has filed no annual report yet)
            if may_use_call_reports and self.read_call_reports(credentials_path, company, kind_wanted, period, who,
                                                               "%s: %s" % (self.ticker, why_not(problem, self.ticker))):
                return
            raise
        self.reported = model.Reported(facts, periods, template.items)
        latest = len(periods) - 1
        missing = template.lacking(self.reported, latest)
        # (small banks' statements to the SEC often lack a bank's lines)
        if missing and may_use_call_reports and self.read_call_reports(
                credentials_path, company, kind_wanted, period, who,
                "The SEC's facts for %s lack %s" % (self.ticker, ", ".join(missing))):
            return
        if missing:
            raise LispError('%s: %s: a model of %s needs %s, which the %s facts do not have for the latest %s period; '
                            'compare it as an ordinary company with :kind "general"'
                            % (who, self.ticker, template.description, ", ".join(missing),
                               "FDIC's" if data.fdic_certs else "SEC's", period))
        self.history = template.history_class(self.reported)
        self.latest = latest
        end = periods[latest]
        self.period = end
        self.label = ("FY%s" % (end.fiscal_year or end.end.year) if period == "annual"
                      else "%s FY%s" % (end.fiscal_period, end.fiscal_year or end.end.year))
        self.currency = self.reported.currency
        if end.fiscal_period == "FY":
            self.days = (end.end - end.year_start).days + 1
        elif end.previous_end is not None:
            self.days = (end.end - end.previous_end).days
        else:
            self.days = (end.end - end.year_start).days + 1
        self.four_quarters = FourQuartersAmounts(facts, template)
        self.facts = facts
        if data.fdic_certs and self.kind == "bank":
            self.use_holding_company(lisp_fed_holding.holding_of_banks(credentials_path, data.fdic_certs, who), periods)

    def read_call_reports(self, credentials_path, company, kind_wanted, period, who, reason):
        """Make this column again from its banks' Call Reports (the FDIC's), for a bank whose statements to the SEC can't be
        used, with a note that gives the reason. False if the FDIC's can't be used either."""
        try:
            self.__init__(credentials_path, company, kind_wanted, period, who, "fdic")
        except LispError as problem:
            if problem.kind is not None:
                raise
            return False
        self.note = "%s, so its banks' Call Reports are used. %s" % (reason, self.note)
        return True

    def use_holding_company(self, holding, periods):
        """For a bank read from the FDIC, use its holding company's equity (at each period's end that its reports to the
        Fed have) and net income of the last four quarters, in place of the banks'. The income statement and the cash
        flows stay the banks'. holding is a lisp_fed_holding.HoldingCompany, or None."""
        if holding is None:
            return
        history, equity_dates = self.history, []
        for i, period in enumerate(periods):
            found = holding.equity_at(period.end)
            if found is None:
                continue
            equity, preferred = (amount / model.MILLION for amount in found)
            history.other_liabilities[i] += history.equity[i] - equity          # (so that it still balances)
            history.equity[i], history.preferred_and_minority[i] = equity, preferred
            equity_dates.append(period.end.isoformat())
        used = []
        if equity_dates:
            used.append("equity and preferred stock at %s" % " and ".join(equity_dates))
        four_quarters = holding.four_quarters(self.four_quarters.end)
        if four_quarters is not None:
            income, end = four_quarters
            self.four_quarters.history.net_income[1] = income / model.MILLION
            self.four_quarters.history.preferred_dividends[1] = 0.0
            used.append("net income of the four quarters to %s (which the earnings per share, price/earnings and "
                        "return of the valuation use)" % end.isoformat())
        if used:
            self.note += " From the holding company's reports to the Federal Reserve: %s." % ", and ".join(used)

    def mistakes(self):
        """Lines for the Notes tab on the amounts in the company's filing that its own quarters contradict."""
        lines = self.reported.mistake_notes()
        return ["%s: %s" % (self.ticker, line) for line in lines + [x for x in self.four_quarters.mistakes if x not in lines]]

    def earnings_per_share(self):
        """The last four quarters' earnings per share (a bank's are for the common shareholders), or None."""
        getter = next(row[3] for row in ROWS[self.kind] if row[1] == valuation.INCOME_KEY[self.kind])
        shares = self.four_quarters.value(attr("shares"))
        return self.four_quarters.value(getter) / shares if shares else None

    def find_unlisted_debt(self, fundamental, credentials_path, who):
        """The debt, in millions, of a company that reports no long-term debt under the names this looks for (Ford and Deere, say,
        whose debt is under names for each of their businesses), and where the number is from: ("FMP", its total debt on the same
        balance sheet as Financial Modeling Prep has it, less the debt lines'), or, without that, ("Schwab", an estimate from Schwab's
        ratios: lisp_company_screen.estimated_debt). (0, "") if its debt lines have it all, or it has none; (None, "") if nothing says."""
        values, latest = self.reported.values, self.latest
        if self.kind != "general" or values["long-term-debt"][latest] is not None:
            return 0.0, ""
        current = values["current-debt"][latest]
        if current is not None and not lisp_company_screen.positive(fundamental.get("ltDebtToEquity")):
            return 0.0, ""
        total = lisp_fmp.total_debt_at(credentials_path, self.ticker, self.period.end, lisp_company_screen.SLACK.days, who)
        if total is not None:
            return max(0.0, total / model.MILLION - (current or 0.0)), "FMP"

        def balance(name):
            return lisp_sec.ConceptFacts(self.facts, name).balance_at(self.period.end)
        leases = balance("OperatingLeaseLiability")
        if leases is None:
            leases = (balance("OperatingLeaseLiabilityNoncurrent") or 0.0) + (balance("OperatingLeaseLiabilityCurrent") or 0.0)
        estimate = lisp_company_screen.estimated_debt(
            fundamental, self.history.equity[latest], leases / model.MILLION, values["interest-expense"][latest],
            self.history.total_assets[latest])
        return (None, "") if estimate is None else (max(0.0, estimate - (current or 0.0)), "Schwab")

    @property
    def price(self):
        return self.market.get("price")

    @property
    def has_ask(self):
        return self.quote is not None and self.quote.ask is not None

    def value(self, row):
        """The value of a "money" or "absolute" row for this company: a number, or None."""
        if row[1] in self.market:
            return self.market[row[1]]
        if row[1] == "eps-before":
            before = self.latest - 1
            shares = self.history.shares[before]
            return self.history.net_income[before] / shares if shares else None
        if row[0] == "four-quarters":
            return self.four_quarters.value(row[3])
        if row[3] is None:                       # (a number the market gives, and has not given)
            return None
        number = row[3](self.history, self.latest)
        return None if number is None else float(number)


# ---------------------------------------------------------------------------
# The sheets
# ---------------------------------------------------------------------------

def lending_rows():
    """The rows of house prices where banks lend: ("fact", key, label, what gives a bank's column its value (None if not known), number format)."""
    def house(value_of):
        return lambda column: value_of(column.lending) if column.lending else None

    rows = [("section", "House prices where the banks lend")]
    for years in lisp_house_prices.BANK_YEARS:
        rows.append(("fact", "house-prices-%dyr" % years, "Change in house prices over %d year%s" % (years, "s" if years > 1 else ""),
                     house(lambda report, years=years: fraction(report.overall.changes.get(years))), "percent"))
    rows.append(("fact", "house-price-forecast", "Zillow's forecast of the change over the next year",
                 house(lambda report: fraction(report.overall.forecast)), "percent"))
    rows.append(("fact", "house-prices-weighted-by", "Weighted by", house(lambda report: report.source), "right"))
    return rows


def economy_rows():
    """The rows of jobs and unemployment where banks lend, as lending_rows gives those of house prices."""
    def of(value_of):
        return lambda column: fraction(value_of(column.economy.overall.changes)) if column.economy else None

    rows = [("section", "Jobs and unemployment where the banks lend")]
    for years in lisp_local_economy.YEARS:
        ending = "%d year%s" % (years, "s" if years > 1 else "")
        rows.append(("fact", "job-growth-%dyr" % years, "Growth of jobs over " + ending, of(lambda c, years=years: c.jobs.get(years)), "percent"))
        rows.append(("fact", "employment-growth-%dyr" % years, "Growth of employed residents over " + ending,
                     of(lambda c, years=years: c.employment.get(years)), "percent"))
    rows.append(("fact", "unemployment-rate", "Unemployment rate", of(lambda c: c.rate), "percent"))
    rows.append(("fact", "unemployment-change", "Change in the unemployment rate over 1 year", of(lambda c: c.rate_change), "percent"))
    return rows


def delinquency_rows():
    """The rows of mortgages late where banks lend, as lending_rows gives those of house prices."""
    def of(value_of):
        return lambda column: fraction(value_of(column.delinquency.overall)) if column.delinquency else None

    return [("section", "Mortgages late where the banks lend (all lenders' mortgages)"),
            ("fact", "mortgages-30-days-late", "Mortgages 30-89 days late", of(lambda row: row.late_30), "percent"),
            ("fact", "mortgages-90-days-late", "Mortgages 90+ days late", of(lambda row: row.late_90), "percent"),
            ("fact", "mortgages-90-days-change", "Change in 90+ days late over 1 year", of(lambda row: row.change_90), "percent")]


def fraction(percent):
    return None if percent is None else percent / 100


def stock_and_bank_rows(columns):
    """The last rows: whether options are listed, the shares traded (if they are known of any of the companies), and the FDIC
    certificate numbers of the banks (if any are)."""
    rows = [("fact", "options", "Listed options",
             lambda column: None if column.has_options is None else "yes" if column.has_options else "no", "right")]
    traded = next((column.shares_traded for column in columns if column.shares_traded), None)
    if traded:
        rows.append(("fact", "shares-traded", "Shares traded on %s, the last full business day" % traded.day.isoformat(),
                     lambda column: column.shares_traded and column.shares_traded.last, "count"))
        rows.append(("fact", "average-shares-traded", "Average shares traded a day, last %d business days" % lisp_schwab.AVERAGE_VOLUME_DAYS,
                     lambda column: column.shares_traded and column.shares_traded.average, "count"))
    if any(column.certificates for column in columns):
        rows.append(("fact", "fdic-certificate", "FDIC certificate number", lambda column: certificate_text(column.certificates), "right"))
    return rows


def certificate_text(certificates):
    """A cell with certificate numbers: one as a number, several as text ("628, 21761"), or None if there are none."""
    if not certificates:
        return None
    return certificates[0] if len(certificates) == 1 else ", ".join(str(number) for number in certificates)


class LeftOut:
    """A company given that can't be compared: its ticker, why, and its place (from 0) among the companies given. Its column
    is blank but for its ticker and the reason."""

    def __init__(self, ticker, reason, place):
        self.ticker, self.reason, self.place = ticker, reason, place


class Comparison:
    """The comparison: the companies, the kind, the basis, and the tabs they make."""

    def __init__(self, columns, kind, basis, period, peers=False, estimates=False, notes=(), left_out=()):
        """`peers`: the first column is a company whose peers the others are. `estimates`: the companies have analysts'
        estimates (some of them). `notes`: more lines for the Notes tab, (text, style). `left_out`: the companies (LeftOut)
        that have a blank column."""
        self.columns, self.kind, self.basis, self.period = columns, kind, basis, period
        self.left_out = list(left_out)
        self.peers, self.extra_notes = peers, list(notes)
        self.rows = list(ROWS[kind])
        self.valued = all(column.price is not None for column in columns)         # (the market's rows need every price)
        if self.valued:
            at_the_ask = any(column.at_the_ask for column in columns)
            self.rows += [self.four_quarters_row(row) if row[0] == "four-quarters" else row
                          for row in valuation.rows_for(kind, period, estimates, peers, at_the_ask)]
        if any(column.lending for column in columns):
            self.rows += lending_rows()
        if any(column.economy for column in columns):
            self.rows += economy_rows()
        if any(column.delinquency for column in columns):
            self.rows += delinquency_rows()
        self.count = len(columns) + len(self.left_out)
        blank_places = {company.place for company in self.left_out}
        places = [place for place in range(self.count) if place not in blank_places]
        self.placed_columns = list(zip(places, columns))        # (each company compared, with its place on the sheet)
        self.quoted = any(column.has_ask for column in columns)                  # (the quotes are at the top)
        self.quoted_at = lisp_schwab.new_york_now()
        self.row_of = {}                         # the sheet row number (counted from 1) of each key
        self.header_count = self.place_header()
        self.layout = self.layout_rows()

    def four_quarters_row(self, row):
        """A valuation.py row ("four-quarters", key, statement key), with what it takes from the statements' row of that key:
        its label, the getter of its amount, and its number format."""
        _, key, statement_key = row
        statement_row = next(r for r in self.rows if r[0] in ("money", "absolute") and r[1] == statement_key)
        kind, _, label, getter, styles = statement_row
        if statement_key == "shares":
            label += ", the latest quarter's"
        return ("four-quarters", key, label, getter, "money" if kind == "money" else styles)

    # --- where things are

    def place_header(self):
        """Put the rows of the header below the companies' names in row_of -- why companies were left out, if any were, the
        quotes (a section, with a blank line after it), if there are any, the end of the period, and the fiscal period --
        and give the number of rows the header has."""
        position = COMPANY_ROW + 1
        if self.left_out:
            self.row_of["left-out"] = position
            position += 1
        if self.quoted:
            self.row_of["quotes"] = position
            for key, _, _, _ in QUOTE_ROWS:
                position += 1
                self.row_of[key] = position
            position += 2                            # (a blank line)
        self.row_of["period-end"] = position
        self.row_of["fiscal-period"] = position + 1
        return position + 1

    def layout_rows(self):
        """The rows of the tabs below the header and a blank line: a list of (the row, or None for a blank line); their
        sheet row numbers are put in row_of. The last rows are the days in the period and stock_and_bank_rows."""
        self.implied_keys = []                       # the rows of what the target would be worth, in order
        position = self.header_count + 2
        result = []
        for row in self.rows + [("days", "days")] + stock_and_bank_rows(self.columns):
            if row[0] in ("section", "days") and result:
                result.append(None)
                position += 1
            result.append(row)
            if row[0] != "section":
                self.row_of[row[1]] = position
            if row[0] == "implied":
                self.implied_keys.append(row[1])
            position += 1
        return result

    def column_letter(self, j):
        return model.column_letter(FIRST_COMPANY_COLUMN + j)

    @property
    def median_index(self):
        """The index, in a row, of the median column: after the companies' columns."""
        return FIRST_COMPANY_COLUMN + self.count

    @property
    def median_column(self):
        return model.column_letter(self.median_index)

    @property
    def width(self):
        """How many columns a tab has: the labels, the companies, the median, and (with peers) how far the first company is
        from it."""
        return self.median_index + (2 if self.peers else 1)

    def basis_key(self):
        return {"revenue": "basis-revenue" if "basis-revenue" in self.row_of else "revenue", "assets": "total-assets"}[self.basis]

    # --- the header

    def header(self, title_text, units_text, with_median, quotes_tab=None):
        """The rows at the top of a tab. `quotes_tab`: the (quoted) name of the tab whose quotes this one's are links to;
        without it they are the numbers."""
        rows = [[None] * self.width for _ in range(self.header_count)]
        rows[0][0] = (title_text, ("title",))
        rows[1][0] = (units_text, ("italic",))
        companies = rows[COMPANY_ROW - 1]
        period_ends, fiscal_periods = rows[self.row_of["period-end"] - 1], rows[self.row_of["fiscal-period"] - 1]
        companies[0], period_ends[0], fiscal_periods[0] = ("Company", ("bold",)), ("Period ends", ()), ("Fiscal period, currency", ())
        for j, column in self.placed_columns:
            companies[FIRST_COMPANY_COLUMN + j] = ("%s (%s)" % (column.name, column.ticker), ("header", "wrap"))
            period_ends[FIRST_COMPANY_COLUMN + j] = (column.period.end, ("date",))
            fiscal_periods[FIRST_COMPANY_COLUMN + j] = ("%s, %s" % (column.label, column.currency), ("italic",))
        if self.left_out:
            reasons = rows[self.row_of["left-out"] - 1]
            reasons[0] = ("Left out", ())
            for company in self.left_out:
                companies[FIRST_COMPANY_COLUMN + company.place] = (company.ticker, ("header", "wrap"))
                reasons[FIRST_COMPANY_COLUMN + company.place] = (company.reason, ("italic", "wrap"))
        if with_median:
            companies[self.median_index] = ("Peers' median" if self.peers else "Median", ("header", "wrap"))
            if self.peers:
                companies[self.median_index + 1] = ("%s vs the peers' median" % self.columns[0].ticker, ("header", "wrap"))
        if self.quoted:
            self.add_quotes(rows, quotes_tab)
        return rows

    def add_quotes(self, rows, quotes_tab):
        """Put the section of quotes in the header's rows: each company's bid and ask, and their sizes (empty for a stock
        nobody is quoting)."""
        rows[self.row_of["quotes"] - 1] = self.section_row(
            "Quotes (Schwab, %s New York time)" % self.quoted_at.strftime("%Y-%m-%d %H:%M"))
        for key, label, field, number_format in QUOTE_ROWS:
            row = rows[self.row_of[key] - 1]
            row[0] = (label, ())
            for j, column in self.placed_columns:
                if not column.has_ask:
                    continue
                if quotes_tab:
                    cell = ("=%s!%s%d" % (quotes_tab, self.column_letter(j), self.row_of[key]), ("link", number_format))
                else:
                    cell = (getattr(column.quote, field), ("data", number_format))
                row[FIRST_COMPANY_COLUMN + j] = cell

    def section_row(self, label):
        """A section's heading: the label, and the color across the sheet."""
        return [(label, ("section",))] + [(None, ("section",))] * (self.width - 1)

    # --- the numbers as reported, and the ratios

    def reported_cells(self, with_median):
        """The rows of numbers: each company's value (blue), for the rows that are amounts or numbers, and the ratios
        as formulas of the rows above, in each company's column."""
        cells = self.header("Companies side by side: %s" % self.kind_description(),
                            "%s millions, as reported to the SEC (earnings per share, and shares, as they are)" % self.currency_text(),
                            with_median)
        cells.append([None] * len(cells[0]))
        width = len(cells[0])
        for line in self.layout:
            row = [None] * width
            if line is None:
                cells.append(row)
                continue
            kind = line[0]
            if kind == "section":
                row = self.section_row(line[1])
            elif kind == "days":
                row[0] = ("Days in the period", ())
                for j, column in self.placed_columns:
                    row[FIRST_COMPANY_COLUMN + j] = (float(column.days), ("data", "decimal"))
            elif kind == "four-quarters-end":
                row[0] = (line[2], ())
                for j, column in self.placed_columns:
                    row[FIRST_COMPANY_COLUMN + j] = (column.four_quarters.end, ("date",))
            elif kind == "formula":
                row[0] = (line[2], ())
                for j, column in self.placed_columns:
                    letter = self.column_letter(j)
                    row[FIRST_COMPANY_COLUMN + j] = (line[3](self.cell_function(letter), None), (line[4],))
            elif kind == "fact":
                row[0] = (line[2], ())
                for j, column in self.placed_columns:
                    value = line[3](column)
                    if value is not None:
                        row[FIRST_COMPANY_COLUMN + j] = (value, ("data", line[4]))
                if with_median and line[4] == "percent":
                    self.add_median_cells(row, line[1])
            elif kind in ("money", "absolute", "four-quarters"):
                row[0] = (line[2], line[4] if kind == "money" else ())
                number_format = "money" if kind == "money" else line[4]
                for j, column in self.placed_columns:
                    number = column.value(line)
                    if line[1] == "price" and column.at_the_ask:        # (the ask at the top: change it, and all follows)
                        row[FIRST_COMPANY_COLUMN + j] = ("=%s%d" % (self.column_letter(j), self.row_of["ask"]), (number_format,))
                    elif number is not None:
                        row[FIRST_COMPANY_COLUMN + j] = (number, ("data", number_format) + (line[4] if kind == "money" else ()))
            elif kind in IMPLIED_KINDS:                                 # what the first company would be worth
                row[0] = (line[2], self.implied_label_styles(kind))
                row[FIRST_COMPANY_COLUMN] = (self.implied_formula(line), self.implied_styles(kind))
            else:                                                       # a ratio
                row[0] = (line[2], ("italic",))
                for j, column in self.placed_columns:
                    letter = self.column_letter(j)
                    formula = line[3](self.cell_function(letter), "365/%s%d" % (letter, self.row_of["days"]))
                    row[FIRST_COMPANY_COLUMN + j] = (formula, (self.ratio_format(line[1]),))
                if with_median:
                    self.add_median_cells(row, line[1])
            cells.append(row)
        return cells

    def cell_function(self, letter):
        """A function from a row's key to the address of its cell in the column with this letter."""
        return lambda key: "%s%d" % (letter, self.row_of[key])

    def median(self, key):
        """The median of a row's cells: of the companies (of the peers alone, leaving out the first company, if its peers
        were chosen)."""
        first, last = self.column_letter(1 if self.peers else 0), self.column_letter(self.count - 1)
        return "=IFERROR(MEDIAN(%s%d:%s%d),\"\")" % (first, self.row_of[key], last, self.row_of[key])

    def median_address(self, key):
        """The address of a row's cell in the median column."""
        return "%s%d" % (self.median_column, self.row_of[key])

    def add_median_cells(self, row, key):
        """The median of a ratio's row; and, with peers chosen, for the multiples, how far above (or below) their median
        the first company's multiple is."""
        row[self.median_index] = (self.median(key), (self.ratio_format(key),))
        if self.peers and key in valuation.MULTIPLES:
            target = self.column_letter(0)
            row[self.median_index + 1] = ('=IFERROR(%s%d/%s-1,"")' % (target, self.row_of[key], self.median_address(key)),
                                          ("percent",))

    # --- what the first company would be worth at its peers' median multiples

    def implied_label_styles(self, kind):
        return {"implied": (), "implied-median": ("total",), "implied-gap": ("italic",)}[kind]

    def implied_styles(self, kind, link=False):
        formats = ("percent",) if kind == "implied-gap" else ("per-share",) + (("total",) if kind == "implied-median" else ())
        return (("link",) if link else ()) + formats

    def implied_formula(self, line):
        """A formula, in the first company's column, of a row of what that company would be worth: the price at the
        peers' median of a multiple, the median of those prices, or how far that is above the share price."""
        letter = self.column_letter(0)
        cell = self.cell_function(letter)
        if line[0] == "implied":
            return line[3](cell, self.median_address, "365/%s%d" % (letter, self.row_of["days"]))
        if line[0] == "implied-median":
            return '=IFERROR(MEDIAN(%s%d:%s%d),"")' % (letter, self.row_of[self.implied_keys[0]], letter,
                                                       self.row_of[self.implied_keys[-1]])
        return '=IFERROR(%s/%s-1,"")' % (cell("implied-median"), cell("price"))

    # --- the formats of the ratios

    DECIMAL_RATIOS = ("receivable-days", "debt-to-equity", "net-debt-to-operating-income", "current-ratio", "premiums-to-equity",
                      "reserves-to-equity", "investments-to-equity") + valuation.MULTIPLES

    def is_percent_ratio(self, key):
        return key not in self.DECIMAL_RATIOS and key not in valuation.MONEY_KEYS

    def ratio_format(self, key):
        if key in valuation.MONEY_KEYS:
            return "money"
        return "percent" if self.is_percent_ratio(key) else "decimal"

    # --- the comparison

    def comparison_cells(self):
        """With a basis: each amount over the basis, as a formula referring to the 'As reported' tab, and the ratios
        linked from there; a median for each row."""
        reported = model.quoted_tab(AS_REPORTED)
        basis_row = self.row_of[self.basis_key()]
        basis_name = BASIS_NAMES[self.kind] if self.basis == "revenue" else "total assets"
        cells = self.header("Companies side by side, as a percentage of %s" % basis_name,
                            "Each amount in the company's statements divided by its %s; shares and earnings per share as they are" % basis_name,
                            True, quotes_tab=reported)
        cells.append([None] * len(cells[0]))
        width = len(cells[0])
        for line in self.layout:
            row = [None] * width
            if line is None:
                cells.append(row)
                continue
            kind = line[0]
            if kind == "section":
                row = self.section_row(line[1])
            elif kind == "days":
                row[0] = ("Days in the period", ())
                for j, column in self.placed_columns:
                    row[FIRST_COMPANY_COLUMN + j] = ("=%s!%s%d" % (reported, self.column_letter(j), self.row_of["days"]), ("link", "decimal"))
            elif kind == "fact":
                row[0] = (line[2], ())
                for j, column in self.placed_columns:
                    if line[3](column) is not None:
                        row[FIRST_COMPANY_COLUMN + j] = ("=%s!%s%d" % (reported, self.column_letter(j), self.row_of[line[1]]), ("link", line[4]))
                if line[4] == "percent":
                    self.add_median_cells(row, line[1])
            elif kind in IMPLIED_KINDS:
                row[0] = (line[2], self.implied_label_styles(kind))
                row[FIRST_COMPANY_COLUMN] = ("=%s!%s%d" % (reported, self.column_letter(0), self.row_of[line[1]]),
                                             self.implied_styles(kind, link=True))
            else:
                row[0] = (line[2], line[4] if kind == "money" else (("italic",) if kind == "ratio" else ()))
                for j, column in self.placed_columns:
                    letter = self.column_letter(j)
                    source = "%s!%s%d" % (reported, letter, self.row_of[line[1]])
                    if kind == "money":
                        share = 'IFERROR(%s/%s!%s$%d,"")' % (source, reported, letter, basis_row)
                        if column.value(line) is None:         # (an amount not known is not 0%, unless you type one there)
                            share = 'IF(%s="","",%s)' % (source, share)
                        row[FIRST_COMPANY_COLUMN + j] = ("=" + share,
                                                         ("percent",) + tuple(s for s in line[4] if s in ("total", "bold", "italic")))
                    elif kind in ("absolute", "four-quarters", "formula"):
                        row[FIRST_COMPANY_COLUMN + j] = ("=%s" % source, ("link", line[4]))
                    elif kind == "four-quarters-end":
                        row[FIRST_COMPANY_COLUMN + j] = ("=%s" % source, ("link", "date"))
                    else:
                        row[FIRST_COMPANY_COLUMN + j] = ("=%s" % source, ("link", self.ratio_format(line[1])))
                if kind == "money":
                    row[self.median_index] = (self.median(line[1]), ("percent",))
                elif kind == "ratio":
                    self.add_median_cells(row, line[1])
            cells.append(row)
        return cells

    # --- the notes

    def kind_description(self):
        return {"general": "ordinary companies", "bank": "banks", "insurer": "property and casualty insurers"}[self.kind]

    def currency_text(self):
        currencies = []
        for column in self.columns:
            if column.currency not in currencies:
                currencies.append(column.currency)
        return "/".join(currencies)

    def median_note(self, text):
        """The note on the median column: with peers chosen, it is of the peers alone."""
        if not self.peers:
            return text
        return ("The Peers' median column is the middle peer's value in each row: %s, the first column, is left out of it. "
                "Beside it, for the multiples, is how far %s's is above (or below) the median." % (
                    self.columns[0].ticker, self.columns[0].ticker))

    def valuation_notes(self):
        """The Notes tab's lines on the rows at the bottom of the sheet."""
        lines = [
            ("", "wrap"),
            ("Valuation (the rows at the bottom of the sheet)", "section"),
            ("Each company's market value is its share price times its diluted shares, and its enterprise value that plus its "
             "debt, less its cash and short-term investments: what the whole business is priced at, whoever finances it. "
             "(A bank's or an insurer's debt is its raw material, so they have market value only.) A multiple is the price "
             "over what the company earns or owns, and is empty where that is not above 0: a company that lost money has no "
             "price / earnings. A yield is the inverse, and is not empty: it says what a company that lost money earns on its "
             "price (less than nothing).", "wrap"),
            ("What a company earns, sells, and pays out is of the last four quarters it has reported, which are more recent than "
             "its fiscal year: the year, and the year to date since, less the year to date a year before. The shares are the "
             "latest quarter's. What it owns and owes (book value, debt, cash, deposits) is at the end of the period at the top "
             "of the sheet: :period \"semiannual\" makes that the latest half year, \"quarterly\" the latest quarter.", "wrap"),
            ("A multiple is only as comparable as the companies: a company that grows faster, earns more on its capital, or "
             "carries less risk deserves a higher one. The PEG and the return on invested capital are there to say so; the "
             "peers that were chosen for their size and industry are not twins.", "wrap"),
        ]
        for column in self.columns:
            if column.four_quarters.from_the_year:
                lines.append(("%s's amounts for the fiscal year are used where its latest reports don't give the line: %s." % (
                    column.ticker, ", ".join(column.four_quarters.from_the_year)), "wrap"))
        if self.peers:
            lines.append(("The last section is what %s would be worth per share if it traded at the median of its peers' "
                          "multiples, one way after another, and the median of those: the price it would have if it were "
                          "priced like them. That is a comparison, not a forecast: it says whether the market prices %s above "
                          "or below its peers, not whether it should." % (self.columns[0].ticker, self.columns[0].ticker), "wrap"))
        return lines

    def notes_tab(self):
        lines = [
            ("Companies side by side", "section"),
            ("Each column is one company's most recent %s period from the SEC (its 10-K%s), with the same rows for every company. "
             "Fiscal years end at different times: the dates are at the top." % ({"semiannual": "half-year"}.get(self.period, self.period), "" if self.period == "annual" else " or 10-Q"), "wrap"),
            ("The rows are those of %s: the lines the companies report are put in them, and what a company reports that has no line "
             "of its own is in the 'other' lines, so that every subtotal is the company's." % self.kind_description(), "wrap"),
        ]
        if self.basis != "none":
            what = BASIS_NAMES[self.kind] if self.basis == "revenue" else "total assets"
            lines += [("Comparison is each amount divided by the company's %s, so that companies of different sizes can be compared; "
                       "the 'As reported' tab has the numbers themselves, in millions, and the ratios. Change a number there and "
                       "the Comparison follows." % what, "wrap"),
                      (self.median_note("The Median column is the middle company's value in each row."), "wrap")]
        else:
            lines.append((self.median_note("The Median column, for the ratios, is the middle company's value."), "wrap"))
        if self.kind == "bank":
            lines.append((bank.UNREALIZED_GAINS_NOTE, "wrap"))
        lines.append(("Ratios use the period's end balances, and a year's flows (a quarter's or half year's times 365 over its days, at the bottom).", "wrap"))
        if self.valued:
            lines += self.valuation_notes()
        lines.append(("", "wrap"))
        lines.append(("The companies", "section"))
        for column in self.columns:
            lines.append(("%s (%s): %s, %s ending %s, in %s%s" % (
                column.name, column.ticker, column.industry or "industry unknown", column.label, column.period.end.isoformat(),
                column.currency, "" if column.kind == column.industry_kind else
                "; modeled as %s because you asked" % model.templates()[column.kind].description), "wrap"))
        for company in self.left_out:
            lines.append(("%s: left out, and its column is blank: %s." % (company.ticker, company.reason), "wrap"))
        for text, style in self.extra_notes:
            lines.append((text, style))
        return {"name": NOTES, "cells": [[(("Companies side by side"), ("title",))], [None]] + [[(text, (style,))] if text else [None] for text, style in lines],
                "widths": [(0, 0, 900)]}

    def sheets(self):
        width_settings = [(0, 0, LABEL_WIDTH), (1, self.width - 1, COMPANY_WIDTH)]
        for company in self.left_out:
            index = FIRST_COMPANY_COLUMN + company.place
            width_settings.append((index, index, LEFT_OUT_WIDTH))
        if self.basis == "none":
            tabs = [{"name": COMPARISON, "cells": self.reported_cells(True)}]
        else:
            tabs = [{"name": COMPARISON, "cells": self.comparison_cells()},
                    {"name": AS_REPORTED, "cells": self.reported_cells(True)}]
        # (the header stays in sight as the sheet is scrolled: with quotes or the reasons companies were left out in it, it
        # is too tall, and only the names do)
        frozen = COMPANY_ROW if self.quoted or self.left_out else self.header_count
        for tab in tabs:
            tab.update(frozen_rows=frozen, frozen_columns=1, widths=width_settings)
        return tabs + [self.notes_tab()]


# ---------------------------------------------------------------------------
# The builtin
# ---------------------------------------------------------------------------

def build_comparison(columns, kind, basis, period, who, peers=False, estimates=False, notes=(), left_out=()):
    """The Comparison of these companies (CompanyColumns): checks that they are one kind and can be compared."""
    kinds = []
    for column in columns:
        if column.kind not in kinds:
            kinds.append(column.kind)
    if len(kinds) > 1:
        raise LispError('%s: these companies are not all of one kind (%s), so their statements do not have the same rows: '
                        'compare companies of one kind, or give :kind "general" to compare them all as ordinary companies'
                        % (who, ", ".join("%s: %s" % (c.ticker, c.kind) for c in columns)))
    currencies = {column.currency for column in columns}
    if basis == "none" and len(currencies) > 1:
        raise LispError("%s: these companies report in different currencies (%s), so their amounts cannot be compared "
                        'as they are: give :basis "revenue" or "assets"' % (who, ", ".join(sorted(currencies))))
    return Comparison(columns, kinds[0], basis, period, peers, estimates, notes, left_out)


# ---------------------------------------------------------------------------
# The companies given
# ---------------------------------------------------------------------------

def given_companies(credentials_path, tickers, kind, period, given_prices, source, who, statements="auto"):
    """The CompanyColumns of the companies given, those left out (LeftOut), and the :prices of those kept. With statements
    "auto" (the :source), a bank whose statements the SEC hasn't is read from the FDIC's Call Reports. A company whose
    statements can't be found, or can't be used, is left out: a line printed says why, and it has a blank column. It is an
    error if fewer than two are left, as is a network error (the SEC can't be reached: it would leave every company out)."""
    if source == "list":
        import lisp_financial_asset_manager
        prices = lisp_financial_asset_manager.number_list(given_prices, who, ":prices")
        if len(prices) != len(tickers):
            raise LispError('%s: :prices is the share price of each company, in the order given (%d numbers), #t to get '
                            'them from Alpha Vantage, or "database" to take them from the database' % (who, len(tickers)))
    columns, kept_prices, left_out = [], [], []
    for i, ticker in enumerate(tickers):
        try:
            columns.append(CompanyColumn(credentials_path, ticker, kind, period, who, statements))
        except LispError as problem:
            if problem.kind == NETWORK:
                raise
            left_out.append(LeftOut(ticker.upper(), reason_of(problem, ticker), i))
            continue
        if source == "list":
            kept_prices.append(prices[i])
    if len(columns) < 2:
        raise LispError("%s: fewer than two of the companies can be compared: %s" % (
            who, "; ".join("%s: %s" % (company.ticker, company.reason) for company in left_out)))
    for company in left_out:
        print("%s: left out %s (its column is blank): %s" % (who, company.ticker, company.reason))
    return columns, left_out, (list_to_pairs(kept_prices) if source == "list" else given_prices)


# ---------------------------------------------------------------------------
# The peers
# ---------------------------------------------------------------------------

def peer_count(given, who):
    """How many peers :peers asks for, or None for no peers: a whole number, or #t for DEFAULT_PEERS."""
    if given is None or given is False:
        return None
    if given is True:
        return DEFAULT_PEERS
    if isinstance(given, int) and 1 <= given <= MOST_PEERS:
        return given
    raise LispError("%s: :peers is how many comparable companies to choose, 1 to %d (or #t for %d)"
                    % (who, MOST_PEERS, DEFAULT_PEERS))


def reason_of(problem, ticker):
    """What went wrong building a company's column, without the name of the function and the ticker that go with it."""
    return str(problem).split(": ", 1)[-1].removeprefix(ticker.upper() + ": ")


def why_not(problem, ticker):
    """As reason_of, without the advice to compare the company as an ordinary one."""
    return reason_of(problem, ticker).split("; compare it as an ordinary company")[0]


def unfit(column, target, seen, period):
    """Why a company cannot be one of the target's peers -- or None if it can: it is the target's company, or one
    already chosen (another share class: they share their SEC number), it is another kind of company or reports in
    another currency (its rows would not be the same), or its latest report is old (it has stopped reporting)."""
    if column.cik is not None and column.cik in seen:
        return "it is another stock of a company already here (%s)" % seen[column.cik]
    if column.kind != target.kind:
        return "it is %s, and %s is %s" % (model.templates()[column.kind].description, target.ticker,
                                           model.templates()[target.kind].description)
    if column.currency != target.currency:
        return "it reports in %s, and %s in %s" % (column.currency, target.ticker, target.currency)
    age = (today() - column.period.end).days
    if age > OLDEST_REPORT_DAYS[period]:
        return "its latest %s report is for the period that ended %s, %d days ago" % (period, column.period.end.isoformat(), age)
    return None


def money_text(dollars):
    return "$%.1f billion" % (dollars / 1e9) if dollars >= 1e9 else "$%.0f million" % (dollars / 1e6)


def choose_peers(credentials_path, ticker, count, kind, period, stocks, database, industry, who, statements="auto"):
    """The target's CompanyColumn, and its peers' (nearest in size first), and the lines for the Notes tab on how they
    were chosen: those in the target's industry (or :industry) in the table ticker_industry that trade now, nearest in
    market capitalization first, that the SEC's statements can be used for (see unfit); the others are skipped, and
    the notes say why."""
    target_stock = peers_module.find_target(stocks, ticker, who)
    industries = peers_module.chosen_industries(stocks, target_stock, industry, who)
    target = CompanyColumn(credentials_path, ticker, kind, period, who, statements)
    seen = {target.cik: target.ticker} if target.cik is not None else {}
    chosen, chosen_stocks, skipped = [], [], []
    candidates = peers_module.nearest_in_size(stocks, target_stock, industries)
    for stock in candidates[:TRIES_PER_PEER * count + count]:
        if len(chosen) == count:
            break
        try:
            column = CompanyColumn(credentials_path, stock.ticker, kind, period, who, statements)
        except LispError as problem:
            skipped.append((stock, why_not(problem, stock.ticker)))
            continue
        reason = unfit(column, target, seen, period)
        if reason:
            skipped.append((stock, reason))
            continue
        if column.cik is not None:
            seen[column.cik] = column.ticker
        chosen.append(column)
        chosen_stocks.append(stock)
    if not chosen:
        raise LispError("%s: none of the %d stocks nearest in size to %s in %s could be compared with it: %s" % (
            who, len(skipped), target.ticker, ", ".join(industries),
            "; ".join("%s: %s" % (stock.ticker, reason) for stock, reason in skipped[:4])))
    cap = target_stock.market_cap
    lines = [("", "wrap"), ("How the peers of %s were chosen" % target.ticker, "section"),
             ("From the table ticker_industry of %s: the stocks in the industry %s (%d of them) that trade now, nearest to "
              "%s in market capitalization first. The market capitalizations are from the table stock_returns, as of "
              "%s. A stock is skipped if the SEC's statements cannot be used for it: another stock of a company already "
              "here, another kind of company, another currency, or an old report." % (
                  database, " and ".join('"%s"' % name for name in industries),
                  sum(1 for stock in stocks.values() if stock.industry in industries), target.ticker, price_dates([target_stock])),
              "wrap"),
             ("%s: %s, in %s." % (target.ticker, money_text(cap), target_stock.industry), "wrap")]
    for column, stock in zip(chosen, chosen_stocks):
        lines.append(("%s (%s): %s, %.2f times %s's." % (column.ticker, column.name, money_text(stock.market_cap),
                                                          stock.market_cap / cap, target.ticker), "wrap"))
    farthest = max(chosen_stocks, key=lambda stock: abs(math.log(stock.market_cap / cap)))
    ratio = farthest.market_cap / cap
    if not 1 / FAR_IN_SIZE <= ratio <= FAR_IN_SIZE:
        lines.append(("Note: %s is far from %s in size (%s is %.2f times its market capitalization): few companies in this "
                      "industry are about its size, so the peers are not near it, and a multiple depends on size. Read them "
                      "with that in mind: :industry can look in more industries." % (
                          target.ticker, farthest.ticker, farthest.ticker, ratio), "wrap"))
    if skipped:
        lines.append(("Looked at, and skipped:", "wrap"))
        for stock, reason in skipped:
            lines.append(("%s (%s): %s." % (stock.ticker, money_text(stock.market_cap), reason), "wrap"))
    return [target] + chosen, lines


# ---------------------------------------------------------------------------
# The prices, and what analysts expect
# ---------------------------------------------------------------------------

def price_dates(stocks):
    """The date of the stocks' prices, as text: one date, or the first and the last."""
    dates = sorted({str(stock.price_date) for stock in stocks if stock.price_date})
    return "unknown" if not dates else dates[0] if len(dates) == 1 else "%s to %s" % (dates[0], dates[-1])


def price_source(given):
    """Where the share prices come from, by the option :prices: "none" (#f), "alpha-vantage" (#t), "database" (that
    word), "auto" (not given: the database's, if it has them all), or "list" (a number for each company)."""
    if given is False:
        return "none"
    if given is True:
        return "alpha-vantage"
    if given is None:
        return "auto"
    return "database" if isinstance(given, str) and str(given) == "database" else "list"


def add_quotes_and_options(credentials_path, columns, who):
    """Put in each stock's column, from Schwab, whether options on it are listed (column.has_options) and, while the market
    is open, its quote (column.quote), and give the lines for the Notes tab on them. If Schwab doesn't answer (you aren't
    signed in, say), a line printed says so, and the comparison is made without them."""
    is_open = lisp_schwab.market_is_open()
    try:
        quotes = lisp_schwab.live_quotes(credentials_path, [column.ticker for column in columns], who)
    except LispError as problem:
        reason = str(problem).removeprefix(who + ": ")
        missing = "whether options are listed, or the shares traded"
        if is_open:
            missing = "the bids and asks, " + missing
        print("%s: the sheet won't have %s: %s" % (who, missing, reason))
        return [("Schwab didn't answer, so the sheet doesn't have %s: %s" % (missing, reason), "wrap")]
    for column in columns:
        if column.ticker in quotes:
            column.has_options = quotes[column.ticker].optionable
    notes = add_shares_traded(credentials_path, [column for column in columns if column.ticker in quotes], who)
    if not is_open:
        return notes
    for column in columns:
        column.quote = quotes.get(column.ticker)
    without = [column.ticker for column in columns if not column.has_ask]
    if len(without) == len(columns):
        return notes + [("The market was open, but Schwab had no bid and ask for any of the companies.", "wrap")]
    lines = [("Quotes: the best bid and ask when the sheet was made, from Schwab, and how many shares are wanted and offered at "
              "them. More shares than that cost more than the ask.", "wrap")]
    if without:
        lines.append(("Nobody was quoting %s (or Schwab doesn't know it)." % ", ".join(without), "wrap"))
    return lines + notes


def add_shares_traded(credentials_path, columns, who):
    """Put in each stock's column how many shares traded lately (column.shares_traded), and give the lines for the Notes tab."""
    missing = []
    for column in columns:
        try:
            column.shares_traded = lisp_schwab.shares_traded(credentials_path, column.ticker, who)
        except LispError as problem:
            missing.append(("How many shares of %s traded isn't known: %s" % (column.ticker, reason_of(problem, column.ticker)), "wrap"))
    if not any(column.shares_traded for column in columns):
        return missing
    return [("Shares traded: from Schwab's daily prices, to the last full business day. A day without a trade counts as 0 in the "
             "average.", "wrap")] + missing


def check_against_schwab(credentials_path, columns, who):
    """Check each company's figures against Schwab's, and give the lines for the Notes tab: its earnings per share over the last
    four quarters go in a row beside the company's own (column.market["schwab-eps"]), and a line printed says which disagree; and
    a company whose debt isn't under the names looked for has its debt from FMP, or an estimate of it (column.market["unlisted-debt"])."""
    notes = [(line, "wrap") for column in columns for line in column.mistakes()]
    try:
        fundamentals = lisp_company_screen.schwab_fundamentals(credentials_path, [column.ticker for column in columns], who)
    except LispError:
        return notes                               # (add_quotes_and_options has said that Schwab doesn't answer)
    disagree, unknown = [], []
    found_by = {"FMP": [], "Schwab": []}
    for column in columns:
        fundamental = fundamentals.get(column.ticker)
        if fundamental is None:
            continue
        schwabs, ours = fundamental.get("epsTTM"), column.earnings_per_share()
        if schwabs:
            column.market["schwab-eps"] = float(schwabs)
            if ours is not None and not lisp_company_screen.incomes_agree(ours, schwabs):
                disagree.append("%s (%.2f a share; Schwab has %.2f)" % (column.ticker, ours, schwabs))
        debt, source = column.find_unlisted_debt(fundamental, credentials_path, who)
        if debt is None:
            unknown.append(column.ticker)
        elif debt > 0:
            column.market["unlisted-debt"] = debt
            found_by[source].append(column.ticker)
    if disagree:
        print("%s: the earnings of %s disagree with Schwab's: look into them" % (who, ", ".join(disagree)))
        notes.append(("The last four quarters' earnings disagree with Schwab's (another sign, or more than %g times as large) for %s. "
                      "Schwab's may be older, or of another class of shares, or the company's filing may have a mistake in it."
                      % (lisp_company_screen.INCOME_CHECK_FACTOR, "; ".join(disagree)), "wrap"))
    if found_by["FMP"]:
        notes.append(("%s: the long-term debt isn't under any of the names this looks for in the company's filing, so the memo line "
                      "below the equity has the rest of the debt: the total debt on the same balance sheet as Financial Modeling Prep "
                      "has it, less the debt lines. The enterprise value and the ratios of debt use it. It counts the debt of a "
                      "finance arm (Ford Credit's, say)." % ", ".join(found_by["FMP"]), "wrap"))
    if found_by["Schwab"]:
        notes.append(("%s: the long-term debt isn't under any of the names this looks for in the company's filing, and FMP hasn't "
                      "it, so the memo line below the equity has an estimate of what the debt lines lack, from Schwab's ratio of debt "
                      "to capital, less operating leases. The enterprise value and the ratios of debt use it. Type a better number "
                      "over it if you have one: a manufacturer with a finance business, such as Ford, owes far more than this can tell."
                      % ", ".join(found_by["Schwab"]), "wrap"))
    if unknown:
        notes.append(("%s: no long-term debt was found, and it is taken as zero, though the company may have some."
                      % ", ".join(unknown), "wrap"))
    return notes


def value_at_the_ask(columns):
    """Make each company's share price the ask of its live quote, what buying the stock now would cost -- or, if it has
    no ask, the last price Schwab has. Gives the lines for the Notes tab, and the columns that have no price yet."""
    at_last = []
    for column in columns:
        if column.has_ask:
            column.market["price"], column.at_the_ask = column.quote.ask, True
        elif column.quote is not None and column.quote.last is not None:
            column.market["price"] = column.quote.last
            at_last.append(column.ticker)
    lines = []
    if any(column.at_the_ask for column in columns):
        lines.append(("Share prices: the ask prices at the top of the sheet, so the valuation is of buying the stock then. "
                      "Change an ask there and the valuation follows.", "wrap"))
    if at_last:
        lines.append(("The share price of %s is Schwab's last price: there was no ask." % ", ".join(at_last), "wrap"))
    return lines, [column for column in columns if column.price is None]


def share_prices(credentials_path, given, columns, stocks, database, who):
    """Put each company's share price in its column (column.market["price"]), and give the lines for the Notes tab on
    where they came from. `given` is the option :prices (see price_source). From the database (the table stock_returns
    of the one at `database`, read into `stocks`), it is an error not to have them all if the prices were asked for;
    if they were not, no prices is no valuation rows, and the Notes say how to get them."""
    tickers = [column.ticker for column in columns]
    source = price_source(given)
    if source == "none":
        return []
    if source == "alpha-vantage":
        import lisp_alpha_vantage
        for column in columns:
            column.market["price"] = lisp_alpha_vantage.alpha_vantage_price(credentials_path, column.ticker)
        return [("Share prices: the latest, from Alpha Vantage.", "wrap")]
    if source == "list":
        try:
            import lisp_financial_asset_manager
            prices = lisp_financial_asset_manager.number_list(given, who, ":prices")
        except LispError:
            prices = None
        if prices is None or len(prices) != len(columns) or any(price <= 0 for price in prices):
            raise LispError('%s: :prices is the share price of each company, in the order given (%d numbers), #t to get them '
                            'from Alpha Vantage, or "database" to take them from the database' % (who, len(columns)))
        for column, price in zip(columns, prices):
            column.market["price"] = price
        return [("Share prices: as given.", "wrap")]
    found = [stocks.get(peers_module.normal(ticker)) for ticker in tickers]
    missing = [ticker for ticker, stock in zip(tickers, found) if stock is None or not stock.price or stock.price <= 0]
    from_schwab = schwab_prices(credentials_path, missing, who) if missing and source == "auto" else {}
    if missing and len(from_schwab) == len(missing):
        # (small banks' stocks the database hasn't: Schwab's last prices for them, the database's for the others)
        for column, stock in zip(columns, found):
            column.market["price"] = from_schwab.get(column.ticker) or float(stock.price)
        return [("Share prices: the closing prices on %s from the table stock_returns of %s, and Schwab's last price for "
                 "%s, which the database hasn't." % (price_dates([s for s in found if s is not None]) if any(found) else
                                                     "no day", database, ", ".join(missing)), "wrap")]
    if missing:
        if source == "database":
            raise LispError("%s: the database has no share price for %s (the table stock_returns: stock-returns-update "
                            "gets them from Schwab)" % (who, ", ".join(missing)))
        return [("No valuation rows: there are no share prices%s. Give :prices -- a list, one for each company, or #t for "
                 "Alpha Vantage's latest." % (
                     " in the database for %s" % ", ".join(missing) if database else
                     " (no database of market history is set up: see use-cloud-database)"), "wrap")]
    for column, stock in zip(columns, found):
        column.market["price"] = float(stock.price)
    return [("Share prices: the closing prices on %s from the table stock_returns of %s (:prices #t gets the latest from "
             "Alpha Vantage)." % (price_dates(found), database), "wrap")]


def schwab_prices(credentials_path, tickers, who):
    """Schwab's last prices of the stocks: {ticker: price}, for those Schwab knows; {} if Schwab doesn't answer (you
    aren't signed in: schwab-login)."""
    try:
        answer = lisp_schwab.api_get(credentials_path, "/marketdata/v1/quotes", who,
                                     {"symbols": ",".join(lisp_schwab.market_data_symbol(t) for t in tickers),
                                      "fields": "quote"}) or {}
    except LispError:
        return {}
    prices = {}
    for ticker in tickers:
        quote = (answer.get(lisp_schwab.market_data_symbol(ticker)) or {}).get("quote") or {}
        price = quote.get("lastPrice") or quote.get("closePrice")
        if isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0:
            prices[ticker] = float(price)
    return prices


def add_estimates(credentials_path, columns, who):
    """Put what analysts expect each company to earn, for its next two fiscal years (alpha-vantage-estimates), in its
    column (column.market["eps-forward-1"], "eps-forward-2"), and give the lines for the Notes tab. A fiscal year is the
    next if it ends more than ESTIMATE_GAP_DAYS after the end of the latest period reported (the fiscal year may end a
    few days either side of the date Alpha Vantage gives)."""
    import lisp_alpha_vantage
    without = []
    for column in columns:
        records = lisp_alpha_vantage.estimate_records(credentials_path, column.ticker)
        years = lisp_alpha_vantage.fiscal_year_eps(records, column.period.end + datetime.timedelta(days=ESTIMATE_GAP_DAYS))
        if not years:
            without.append(column.ticker)
        for number, (_, estimate) in enumerate(years[:2], start=1):
            column.market["eps-forward-%d" % number] = estimate
    lines = [("Analysts' estimates: the average of the analysts' estimates of earnings per share for each company's next two "
              "fiscal years, from Alpha Vantage (alpha-vantage-estimates), as of today.", "wrap")]
    if without:
        lines.append(("Alpha Vantage has no estimates for %s." % ", ".join(without), "wrap"))
    return lines


def add_certificates(credentials_path, columns, who):
    """Put in each bank's column its FDIC certificate numbers (column.certificates), if they are found."""
    for column in columns:
        if column.industry_kind != "bank":
            continue
        try:
            column.certificates = sorted(lisp_house_prices.company_certs(credentials_path, column.name, column.ticker,
                                                                         column.fdic_certs, who))
        except LispError:
            pass                                   # (its cell is empty, and add_house_prices's note says why)


def add_house_prices(credentials_path, columns, who):
    """Give each bank's column the house prices where it lends (column.lending), and give the lines for the Notes tab."""
    banks = [column for column in columns if column.kind == "bank"]
    missing = []
    for column in banks:
        column.lending, problem = lisp_house_prices.report_for_company(credentials_path, column.name, column.ticker, column.certificates, who)
        if problem:
            missing.append((problem, "wrap"))
        column.economy, problem = lisp_local_economy.report_for_company(credentials_path, column.lending, column.ticker, who)
        if problem:
            missing.append((problem, "wrap"))
        column.delinquency, problem = lisp_mortgage_delinquency.report_for_company(column.lending, column.ticker, who)
        if problem:
            missing.append((problem, "wrap"))
    if not banks:
        return []
    found = ["%s: %s" % (column.ticker, column.lending.years) for column in banks if column.lending]
    lines = [("", "wrap"), ("House prices", "section")]
    if found:
        lines.append(("Zillow's Home Value Index in the counties where each bank lends, weighted by the dollars of its mortgages there (HMDA, "
                      "those it didn't sell), or, with few of those, of its branches' deposits. The forecast is Zillow's for each county's "
                      "metropolitan area. %s." % "; ".join(found), "wrap"))
    with_economy = [column for column in banks if column.economy]
    if with_economy:
        lines += [("", "wrap"), ("Jobs and unemployment", "section"),
                  ("The BLS's jobs (Quarterly Census of Employment and Wages, to %s) and employed and unemployed residents (Local Area Unemployment "
                   "Statistics, to %s), in the same counties and with the same weights as the house prices."
                   % (with_economy[0].economy.jobs_month, with_economy[0].economy.labor_month), "wrap")]
    with_delinquency = [column for column in banks if column.delinquency]
    if with_delinquency:
        lines += [("", "wrap"), ("Mortgages late", "section"),
                  ("The CFPB's percent of all mortgages (every lender's, not the bank's own) 30-89 days and 90 or more days late in %s, in the "
                   "same counties and with the same weights as the house prices; a county without figures of its own is given its metropolitan "
                   "area's, or its state's rural part's, or its state's. The United States: %s%% and %s%% late."
                   % (with_delinquency[0].delinquency.month, with_delinquency[0].delinquency.national.late_30,
                      with_delinquency[0].delinquency.national.late_90), "wrap")]
    return lines + missing


def compare_companies(credentials_path, companies, *options):
    """(compare-companies creds '("ACN" "EFX" "CTSH") [:basis "revenue" :period "annual" :kind "auto" :prices p
    :estimates #t :peers n :industry i :database path :title t]) -- a new Google spreadsheet with the companies' most
    recent annual (or half-year, or quarterly) statements side by side, a column for each, the same rows for all: the income
    statement, balance sheet, cash flow statement, and ratios, of an ordinary company, a bank, or a property and
    casualty insurer (:kind; "auto" chooses by the SEC's industry codes, and the companies must be all one kind).
    :basis "none" (the default) shows the amounts in millions; "revenue" shows each as a percentage of the company's
    top line (a bank's net revenue), and "assets" of its total assets, so that companies of different sizes compare; a
    column of medians shows what is typical.
    At the bottom are the valuation rows: market value, enterprise value, and the multiples and yields they make
    (enterprise value over EBITDA, operating income, revenue, and free cash flow; price over sales, earnings, cash
    earnings, book, and tangible book; earnings, free cash flow, dividend, buyback, and shareholder yields; return on
    invested capital; PEG; a bank's price over tangible book, return on tangible equity, and price over its profit
    before credit losses and its deposits; an insurer's price over premiums). They need share prices: :prices is a list
    of them, one for each company; #t, the latest from Alpha Vantage; "database", the closing prices in the table
    stock_returns of the database; and #f, none. By default they are, while the market is open, the ask
    prices from Schwab, and otherwise the database's, and Schwab's last price for any the database hasn't (if you are
    signed in to Schwab). :estimates #t adds what analysts expect (from Alpha Vantage) and the forward price over earnings.
    While the market is open, each stock's bid and ask, and their sizes, are at the top, below the company's name.
    :peers chooses the companies to compare with: given one company ("KEY"), n (or #t, for 5) peers -- the stocks in its
    industry in the table ticker_industry, nearest to it in market capitalization, that the SEC's statements can be used
    for. :industry (a name, or a list) looks in other industries than the company's own; :database is the database:
    a path, or (cloud-database creds), which is used if it is not given. The company is the first column,
    the median is of its peers alone, and the valuation ends with what the company would be worth at their median
    multiples. (comparable-companies lists the candidates.)
    What the valuation rows take from the statements is of the last four quarters reported, whatever :period is. The last
    rows say whether options on the stock are listed and how many shares trade in a day (from Schwab), and give a bank's
    FDIC certificate number. An amount in a filing that the company's own quarters contradict
    isn't used, and a line printed says whose earnings disagree with Schwab's.
    Returns the spreadsheet's address. You need to be signed in to Google: (google-login creds)."""
    who = "compare-companies"
    options = keyword_options(options, ["basis", "period", "kind", "prices", "estimates", "peers", "industry", "database",
                                        "source", "title"], who)
    statements = str(options.get("source", "auto"))
    if statements not in model.SOURCES:
        raise LispError('%s: :source is "auto", "sec", or "fdic", not %s' % (who, statements))
    tickers = text_list(companies, who, "the companies")
    peers = peer_count(options.get("peers"), who)
    if peers is None:
        if len(tickers) < 2:
            raise LispError("%s: give at least two companies, such as '(\"ACN\" \"EFX\"), or one with :peers to choose "
                            "its peers" % who)
        if len(tickers) > MOST_COMPANIES:
            raise LispError("%s: at most %d companies" % (who, MOST_COMPANIES))
        if len({t.upper() for t in tickers}) < len(tickers):
            raise LispError("%s: a company is given twice" % who)
        if options.get("industry") is not None:
            raise LispError("%s: :industry says what industries to choose peers from, and goes with :peers" % who)
    elif len(tickers) != 1:
        raise LispError("%s: with :peers give one company, whose peers are chosen (not a list of %d)" % (who, len(tickers)))
    basis = str(options.get("basis", "none"))
    if basis not in BASES:
        raise LispError('%s: :basis is "none", "revenue", or "assets", not %s' % (who, basis))
    period = str(options.get("period", "annual"))
    lisp_sec.check_period(period, who)
    kind = str(options.get("kind", "auto"))
    if kind != "auto" and kind not in ROWS:
        raise LispError('%s: :kind is "auto", "general", "bank", or "insurer", not %s' % (who, kind))
    estimates = options.get("estimates", False) is not False
    if estimates and period != "annual":
        raise LispError('%s: :estimates are of fiscal years, and go with :period "annual"' % who)
    given_prices = options.get("prices")
    source = price_source(given_prices)
    if peers is not None and source == "list":
        raise LispError('%s: with :peers the share prices are the database\'s (the default) or Alpha Vantage\'s (:prices '
                        '#t): the peers are not known until they are chosen, so you cannot give a price for each' % who)
    # the database: it has the industries the peers are chosen from, and the prices unless they are given or from Alpha Vantage
    database = peers_module.locate_database(options.get("database"), credentials_path)
    if database is None and (peers is not None or source == "database" or options.get("database") is not None):
        database = peers_module.find_database(options.get("database"), who, credentials_path)        # (an error that says how to name one)
    stocks = peers_module.load_stocks(database, who) if database and (peers is not None or source in ("auto", "database")) else {}
    if peers is not None:
        left_out = []
        columns, notes = choose_peers(credentials_path, tickers[0], peers, kind, period, stocks, database,
                                      options.get("industry"), who, statements)
    else:
        notes = []
        columns, left_out, given_prices = given_companies(credentials_path, tickers, kind, period, given_prices, source, who,
                                                          statements)
    from_fdic = [column for column in columns if column.note]
    if from_fdic:
        notes += [("", "wrap"), ("From the FDIC", "section")] + [(column.note, "wrap") for column in from_fdic]
        if len(from_fdic) < len(columns):
            notes.append(("The others' numbers are their holding companies' statements to the SEC: to compare all the "
                          "banks on the same footing, their Call Reports, give :source \"fdic\".", "wrap"))
    add_certificates(credentials_path, columns, who)
    notes += add_house_prices(credentials_path, columns, who)
    market_notes = add_quotes_and_options(credentials_path, columns, who)
    checks = check_against_schwab(credentials_path, columns, who)
    if checks:
        notes += [("", "wrap"), ("Checks of the numbers", "section")] + checks
    ask_notes, unpriced = [], columns
    if source == "auto" and any(column.has_ask for column in columns):
        ask_notes, unpriced = value_at_the_ask(columns)
    if unpriced:
        market_notes += share_prices(credentials_path, given_prices, unpriced, stocks, database, who)
    if all(column.price is not None for column in columns):
        market_notes += ask_notes
    if estimates:
        if not all(column.price is not None for column in columns):
            raise LispError("%s: :estimates needs share prices (:prices), for the forward price over earnings" % who)
        market_notes += add_estimates(credentials_path, columns, who)
    if market_notes:
        notes += [("", "wrap"), ("Share prices and estimates", "section")] + market_notes
    comparison = build_comparison(columns, kind, basis, period, who, peers is not None, estimates, notes, left_out)
    if options.get("title"):
        title = options["title"]
    elif peers is not None:
        title = "%s and its peers compared (%s)" % (columns[0].ticker, basis if basis != "none" else period)
    else:
        title = "%s compared (%s)" % (", ".join(c.ticker for c in columns), basis if basis != "none" else period)
    return LispString(lisp_google.google_workbook(credentials_path, str(title), comparison.sheets()))


BUILTINS = {
    "compare-companies": compare_companies,
}
