"""A bank's statements from the FDIC's Call Reports, in the form of the SEC's financial data, so that three-statement-model
and compare-companies can model and compare a bank that doesn't file with the SEC -- most small banks don't -- or compare
banks on the same footing, their Call Reports.

The SEC's financial data for a company ("company facts") is, for each concept -- NetIncomeLoss, Deposits, ... -- a list
of values, each for a date (a balance) or a period (income, for the year to date), with the form it was reported on
(10-Q, 10-K). lisp_financial_model reads it by concept. This makes the same from the FDIC's Call Reports, quarter by
quarter since 2000: each Call Report field is put under the concept the bank model reads (CALL_REPORT_CONCEPTS) --
INTINC, total interest income, as InterestAndDividendIncomeOperating -- in dollars (the FDIC gives thousands), each
December's report as a 10-K and the others as 10-Qs, income for the year to date, as the Call Report has it. The banks of
a holding company are added up.

What it differs in from a holding company's statements to the SEC:

  - It is the banks', not the holding company's: a holding company that has borrowed, or owns more than its banks,
    has other numbers (its debt is not in its banks' Call Reports, and its equity is less by what it borrowed).
  - There is no cash flow statement in a Call Report, so the cash flow lines are missing (dividends paid are there).
  - There are no shares in a Call Report. Today's shares outstanding -- from Schwab, or the database's market value over
    its price -- are put in every period, so that the per-share lines and the valuation work: earnings per share in
    the past are then as if the shares had always been as many as now.
  - Its industry is a bank's (SIC 6022), so three-statement-model and compare-companies choose the bank model.

  (fdic-company-facts creds bank)     the facts, to look at: a hash table of concept -> table of its values

A bank is given as a ticker (one that small-bank-screen finds: an FDIC-only bank is matched by the name FMP or Schwab gives it),
an FDIC certificate number or a list of them, or the name of a bank or holding company as the FDIC has it.
"""

import datetime
import re

import lisp_bank_screen
import lisp_fdic
import lisp_financial_peers
import lisp_schwab
from lisp_core import LispError, LispHashTable, LispString, NIL, Pair, pairs_to_list
from lisp_tables import table_from_tuples

THOUSAND = 1000
FIRST_REPORT = "20000101"               # the Call Reports read: from 2000 on
FILED_DAYS_LATER = 45                   # a Call Report is due about 30 days after the quarter, published by the FDIC after
BANK_SIC = 6022                         # the SEC's industry code for a state commercial bank (one the bank model is for)
BANK_INDUSTRY = "State commercial banks (from the FDIC's Call Reports)"
MONTHS_PER_QUARTER = 3
DECEMBER = 12

# Each Call Report field and the concept it is put under: (concept, field, "balance" or "income"). A field may be a
# difference of two ("INTAN-INTANGW": intangible assets less goodwill). Income is for the year to date.
CALL_REPORT_CONCEPTS = [
    # The income statement
    ("InterestAndDividendIncomeOperating", "INTINC", "income"),
    ("InterestAndFeeIncomeLoansAndLeases", "ILNLS", "income"),
    ("InterestExpenseOperating", "EINTEXP", "income"),
    ("InterestExpenseDeposits", "EDEP", "income"),
    ("ProvisionForLoanLeaseAndOtherLosses", "ELNATR", "income"),
    ("NoninterestIncome", "NONII", "income"),
    ("NoninterestExpense", "NONIX", "income"),
    ("AllowanceForLoanAndLeaseLossesWriteOffs", "DRLNLS", "income"),
    ("AllowanceForLoanAndLeaseLossesRecoveriesOfBadDebts", "CRLNLS", "income"),
    ("FinancingReceivableExcludingAccruedInterestAllowanceForCreditLossWriteoffAfterRecovery", "NTLNLS", "income"),
    ("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", "PTAXNETINC",
     "income"),
    ("IncomeTaxExpenseBenefit", "ITAX", "income"),
    ("NetIncomeLoss", "NETINC", "income"),
    ("PaymentsOfDividends", "EQCDIV", "income"),
    ("DividendsPreferredStock", "EQCDIVP", "income"),
    # The balance sheet
    ("CashAndDueFromBanks", "CHBAL", "balance"),
    ("AvailableForSaleSecuritiesDebtSecurities", "SCAF", "balance"),
    ("AvailableForSaleDebtSecuritiesAmortizedCostBasis", "SCAA", "balance"),
    ("HeldToMaturitySecurities", "SCHA", "balance"),
    ("HeldToMaturitySecuritiesFairValue", "SCHF", "balance"),
    ("LoansAndLeasesReceivableGrossCarryingAmount", "LNLSGR", "balance"),
    ("LoansAndLeasesReceivableNetReportedAmount", "LNLSNET", "balance"),
    ("LoansAndLeasesReceivableAllowance", "LNATRES", "balance"),
    ("Deposits", "DEP", "balance"),
    ("FederalFundsPurchasedAndSecuritiesSoldUnderAgreementsToRepurchase", "FREPP", "balance"),
    ("ShortTermBorrowings", "OTHBOR", "balance"),        # (other borrowed money: Home Loan Bank advances, of any term)
    ("LongTermDebt", "SUBND", "balance"),                # (subordinated notes and debentures)
    ("Assets", "ASSET", "balance"),
    ("Liabilities", "LIAB", "balance"),
    ("StockholdersEquity", "EQ", "balance"),
    ("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "EQTOT", "balance"),
    ("LiabilitiesAndStockholdersEquity", "LIABEQ", "balance"),
    ("Goodwill", "INTANGW", "balance"),
    ("IntangibleAssetsNetExcludingGoodwill", "INTAN-INTANGW", "balance"),
    ("PreferredStockValue", "EQPP", "balance"),
]
# The concepts of shares, when the shares are known (today's, for every period)
SHARE_CONCEPTS = [("WeightedAverageNumberOfSharesOutstandingBasic", "income"),
                  ("WeightedAverageNumberOfDilutedSharesOutstanding", "income"),
                  ("CommonStockSharesOutstanding", "balance")]


def fields_needed():
    """The FDIC fields to ask for: those of CALL_REPORT_CONCEPTS (a difference's two), and the report date."""
    fields = ["CERT", "REPDTE"]
    for _, field, _ in CALL_REPORT_CONCEPTS:
        for part in field.split("-"):
            if part not in fields:
                fields.append(part)
    return fields


def field_value(report, field):
    """A field of one Call Report, in dollars: a field, or a difference of two ("INTAN-INTANGW"). None if missing."""
    parts = [report.get(part) for part in field.split("-")]
    if any(part is None for part in parts):
        return None
    return THOUSAND * (parts[0] - sum(parts[1:]))


def summed_reports(reports):
    """The Call Reports of several banks added up, date by date: {report date (YYYYMMDD): {field: dollars}}. A date is
    kept if every bank that had begun to report by then reported on it: a bank opened later is left out of the dates
    before it, and a date not every bank's report is in for yet (the FDIC publishes them over a few weeks) is left out."""
    by_date, first_report = {}, {}
    for report in reports:
        date = str(report["REPDTE"])
        by_date.setdefault(date, []).append(report)
        first_report[report["CERT"]] = min(first_report.get(report["CERT"], date), date)
    summed = {}
    for date, group in by_date.items():
        existing = {cert for cert, first in first_report.items() if first <= date}
        if {report["CERT"] for report in group} != existing:
            continue
        summed[date] = {}
        for _, field, _ in CALL_REPORT_CONCEPTS:
            values = [field_value(report, field) for report in group]
            summed[date][field] = None if any(v is None for v in values) else sum(values)
    return summed


def fact(report_date, value, kind):
    """One value as the SEC's facts have it: for a balance, at the report date; for income, for the year to date. Its
    "form" is 10-K for a December report and 10-Q for the others; its "accn" (the filing's number) is the report's."""
    end = datetime.date(int(report_date[:4]), int(report_date[4:6]), int(report_date[6:]))
    december = end.month == DECEMBER
    entry = {"end": end.isoformat(), "val": value, "accn": "FDIC-" + report_date,
             "form": "10-K" if december else "10-Q", "fy": end.year,
             "fp": "FY" if december else "Q%d" % (end.month // MONTHS_PER_QUARTER),
             "filed": (end + datetime.timedelta(days=FILED_DAYS_LATER)).isoformat()}
    if kind == "income":
        entry["start"] = datetime.date(end.year, 1, 1).isoformat()
    return entry


def quarter_start(report_date):
    """The first day of the quarter that ends on a report date (YYYYMMDD), as the SEC writes it."""
    return datetime.date(int(report_date[:4]), int(report_date[4:6]) - MONTHS_PER_QUARTER + 1, 1).isoformat()


def facts_from_reports(summed, name, shares=None):
    """The SEC-shaped facts of the summed Call Reports (see summed_reports) of a bank or holding company called name;
    shares, if given, are put in every period."""
    concepts = {}
    for concept, field, kind in CALL_REPORT_CONCEPTS:
        values = [fact(date, report[field], kind) for date, report in sorted(summed.items()) if report[field] is not None]
        if values:
            concepts[concept] = {"units": {"USD": values}}
    if shares:
        for concept, kind in SHARE_CONCEPTS:
            values = [fact(date, shares, kind) for date in sorted(summed)]
            if kind == "income":
                # (the average of each quarter alone too: unlike an amount, it isn't the year to date's less the quarter before's)
                values += [dict(fact(date, shares, kind), start=quarter_start(date)) for date in sorted(summed)]
            concepts[concept] = {"units": {"shares": values}}
    return {"cik": None, "entityName": name, "facts": {"us-gaap": concepts}, "source": "fdic"}


# ---------------------------------------------------------------------------
# Which banks
# ---------------------------------------------------------------------------

_groups_with_tickers = []               # (the bank screen's groups, matched to tickers once a session: it takes a while)


def bank_groups_with_tickers(credentials_path, who):
    """Every bank's group (lisp_bank_screen.BankGroup), with its ticker where one is found (by FMP's and Schwab's names too)."""
    if not _groups_with_tickers:
        groups, _ = lisp_bank_screen.banks_with_tickers(credentials_path, None, True, who)
        _groups_with_tickers.append(groups)
    return _groups_with_tickers[0]


def looks_like_a_ticker(text):
    return re.fullmatch(r"[A-Za-z]{1,5}([./][A-Za-z]{1,3})?", text) is not None


def group_with_ticker(credentials_path, ticker, who):
    """The bank screen's group (a holding company's banks, or a bank) whose stock has this ticker, or None."""
    for group in bank_groups_with_tickers(credentials_path, who):
        if group.ticker and group.ticker.upper() == ticker.upper():
            return group
    return None


def is_certificate(value):
    return (isinstance(value, int) and not isinstance(value, bool)) or str(value).strip().isdigit()


def banks_of(credentials_path, company, who):
    """The banks a company is, and its name: ([(certificate number, bank name)], name). company is a certificate number,
    a list of them, a ticker that small-bank-screen finds (a bank that doesn't file with the SEC too, by the name FMP or Schwab gives it), or a
    name of a bank or holding company as the FDIC has it."""
    if isinstance(company, Pair) or is_certificate(company):
        banks = lisp_fdic.banks_given(credentials_path, company, who)
        reports = lisp_fdic.fdic_records(credentials_path, "institutions",
                                         {"filters": "CERT:%d" % banks[0][0], "fields": "CERT,NAME,NAMEHCR"}, who)
        holder = reports[0].get("NAMEHCR") if reports else ""
        name = holder or (reports[0]["NAME"] if reports else banks[0][1])
        return banks, str(name)
    text = str(company).strip()
    if looks_like_a_ticker(text):
        group = group_with_ticker(credentials_path, text, who)
        if group is not None:
            return [(cert, "") for cert in group.certs], group.name
        return banks_of_a_ticker(credentials_path, text, bank_groups_with_tickers(credentials_path, who), who)
    banks = lisp_fdic.banks_of_company(credentials_path, text, who)
    if banks:
        return banks, text
    try:
        return [(lisp_fdic.bank_cert(credentials_path, text, who), text)], text
    except LispError:
        raise LispError("%s: the FDIC has no bank for %s -- give a ticker of a bank whose stock trades "
                        "(small-bank-screen lists them), a certificate number, or a name as the FDIC has it "
                        "(fdic-find-bank finds them)" % (who, text))


def banks_of_a_ticker(credentials_path, text, groups, who):
    """The banks of a short name that small-bank-screen gives no bank's group. If Schwab knows it as a stock's ticker, the
    group is the one with the name Schwab gives it. If not, it may be a bank's name ("Chase"), and it is that bank only if
    it is a whole word of the bank's or its holding company's name: the FDIC's search also finds names that only look
    like it (MCBK found Morton Community Bank)."""
    ticker = text.upper()
    try:
        quote = lisp_bank_screen.schwab_quotes(credentials_path, [ticker], who).get(ticker)
    except LispError:
        quote = None
    if quote is not None and quote.description:
        found = lisp_bank_screen.groups_named_by_schwab([g for g in groups if g.ticker is None and not g.foreign],
                                                        quote.description)
        if len(found) == 1:
            return [(cert, "") for cert in found[0].certs], found[0].name
        raise LispError('%s: the FDIC has no one bank or holding company for %s, which Schwab calls "%s" -- give its '
                        'certificate number (fdic-find-bank finds it)' % (who, ticker, quote.description))
    named = [bank for bank in lisp_fdic.find_banks(credentials_path, text, who)
             if bank.get("ACTIVE") == 1 and any(ticker in lisp_fdic.name_key(bank.get(field) or "")
                                                for field in ("NAME", "NAMEHCR"))]
    if len(named) == 1:
        return [(int(named[0]["CERT"]), text)], text
    raise LispError("%s: the FDIC has no %sbank open now for %s -- give a certificate number (fdic-find-bank "
                    "finds it)" % (who, "one " if named else "", text))


def ticker_of_banks(credentials_path, certs, who):
    """The ticker of the company whose banks these are (certificate numbers), as small-bank-screen finds it: "" if its
    stock doesn't trade, or isn't found."""
    for group in bank_groups_with_tickers(credentials_path, who):
        if group.ticker and set(certs) <= set(group.certs):
            return group.ticker
    return ""


# ---------------------------------------------------------------------------
# Shares
# ---------------------------------------------------------------------------

def shares_now(credentials_path, ticker, who):
    """A stock's shares outstanding now, and where they came from: Schwab's quote, or else the database's market value
    over its price. (None, "") if neither has them."""
    if not ticker:
        return None, ""
    try:
        answer = lisp_schwab.api_get(credentials_path, "/marketdata/v1/quotes", who,
                                     {"symbols": lisp_schwab.market_data_symbol(ticker), "fields": "fundamental"}) or {}
        found = answer.get(lisp_schwab.market_data_symbol(ticker)) or {}
        shares = lisp_bank_screen.positive((found.get("fundamental") or {}).get("sharesOutstanding"))
        if shares:
            return shares, "Schwab's quote"
    except LispError:
        pass
    database = lisp_financial_peers.locate_database(None, credentials_path)
    if database is not None:
        quotes, _ = lisp_bank_screen.database_quotes(database, who)
        quote = quotes.get(lisp_financial_peers.normal(ticker))
        if quote is not None and quote.shares:
            return quote.shares, "the database's market value over its price"
    return None, ""


# ---------------------------------------------------------------------------
# The facts
# ---------------------------------------------------------------------------

class FdicCompany:
    """A bank or holding company, from the FDIC: its facts (SEC-shaped), its banks [(cert, name)], and a note for the
    model or the comparison on where its numbers came from."""

    def __init__(self, facts, banks, note):
        self.facts, self.banks, self.note = facts, banks, note


def fdic_company(credentials_path, company, who):
    """The FdicCompany of a company (see banks_of): its Call Reports since 2000, added up, as SEC-shaped facts, with
    today's shares if its stock trades."""
    banks, name = banks_of(credentials_path, company, who)
    certs = [cert for cert, _ in banks]
    reports = lisp_fdic.fdic_records(
        credentials_path, "financials",
        {"filters": "(%s) AND REPDTE:[%s TO *]" % (" OR ".join("CERT:%d" % c for c in certs), FIRST_REPORT),
         "fields": ",".join(fields_needed()), "sort_by": "REPDTE", "sort_order": "ASC"}, who)
    if not reports:
        raise LispError("%s: the FDIC has no Call Reports for %s" % (who, company))
    ticker = "" if isinstance(company, Pair) or is_certificate(company) else str(company).strip().upper()
    if not ticker:
        ticker = ticker_of_banks(credentials_path, certs, who)        # (given certificate numbers: its stock's, if it trades)
    shares, shares_from = shares_now(credentials_path, ticker, who) if ticker else (None, "")
    facts = facts_from_reports(summed_reports(reports), name, shares)
    note = ("%s's numbers are the FDIC's Call Reports of its bank%s (certificate%s %s), added up -- not a holding "
            "company's statements: a holding company's own debt and other businesses are not in them, and there is no "
            "cash flow statement." % (name, "s" if len(certs) > 1 else "", "s" if len(certs) > 1 else "",
                                      ", ".join(str(c) for c in certs)))
    if shares:
        note += (" The FDIC has no shares: today's %s million (from %s) are used for every period, so earnings per share "
                 "in the past are as if there had always been as many." % (round(shares / 1e6, 2), shares_from))
    elif ticker:
        note += " The FDIC has no shares, and neither Schwab nor the database had them: there are no per-share values."
    else:
        note += " Its stock doesn't trade (no ticker was found for it), so there are no shares, and no per-share values."
    return FdicCompany(facts, banks, note)


def fdic_company_facts(credentials_path, bank):
    """(fdic-company-facts creds bank) -- a bank's Call Reports since 2000 as three-statement-model and compare-companies
    read them, to look at: a hash table of each concept (as the SEC names it: Deposits, NetIncomeLoss, ...) -> a table
    of its values (end, start for income for the year to date, value in dollars, form). bank is a ticker, a certificate
    number or a list of them, or a name as the FDIC has it."""
    company = fdic_company(credentials_path, bank, "fdic-company-facts")
    table = LispHashTable()
    for concept, entry in company.facts["facts"]["us-gaap"].items():
        values = next(iter(entry["units"].values()))
        table.table[LispString(concept)] = table_from_tuples(
            [(v["end"], v.get("start", ""), v["val"], v["form"]) for v in values], ["end", "start", "value", "form"])
    return table


BUILTINS = {
    "fdic-company-facts": fdic_company_facts,
}
