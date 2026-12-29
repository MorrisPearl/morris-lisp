"""Financial statements from the SEC, for the Lisp interpreter.

Every 10-K and 10-Q a company files with the SEC has its numbers tagged in
XBRL -- an XML format in which each number is a "fact": a concept from a
standard list (the US-GAAP taxonomy: NetIncomeLoss, Assets, ...), a value,
a unit, and the period it covers. The SEC collects every fact a company
has ever filed into one JSON file, its "company facts"
(https://www.sec.gov/search-filings/edgar-application-programming-interfaces),
which saves reading the XML filings one by one. These builtins download
that file and put the facts into tables:

  (sec-company creds ticker)            the company's name and CIK number
  (sec-concepts creds ticker)           every concept it has reported
  (sec-facts creds ticker concept)      every value reported for one concept
  (sec-income-statement creds ticker [:period :count :in-millions])
  (sec-balance-sheet creds ticker [...])
  (sec-cash-flow-statement creds ticker [...])
  (sec-financials creds ticker [:period :count])   all three, a row per period
  (sec-values creds ticker concepts [:period :count])   any concepts, a row per period

NORMALIZED: companies don't all tag a number the same way. Revenue is
Revenues for some, RevenueFromContractWithCustomerExcludingAssessedTax for
others -- and Apple switched from one to the other in 2018. So each line
of the statements (LINE_ITEMS, below) has a list of concepts to try, in
order, for each period; and a few lines that a company may not report
directly, such as gross profit or total liabilities, are worked out from
others when they're missing. Companies that file IFRS statements (some
foreign companies) report in the ifrs-full taxonomy instead, and the main
lines try its concepts too.

PERIODS: a fiscal year is the period an annual report (10-K, 20-F, 40-F)
covers. A quarter's income and cash flows come from its 10-Q -- or, when
the 10-Q gives only the year to date (as cash flow statements do), or
there's no 10-Q (the fourth quarter), from the difference of two
year-to-date figures: the fourth quarter is the year less the first
three quarters. A half year (:period "semiannual") is the first six months of a
fiscal year, or the rest of it (the year less the first six months). When a number was reported more than once (as last year's
column of this year's report, say), the most recently filed one is used,
so restatements are picked up.

The SEC asks that every request identify who's making it, with a name
and an email address: the "sec_user_agent" entry in the credentials file,
such as "Jane Smith jane@example.com". Downloads are kept for 12 hours
(in lisp_http's cache, which (http-clear-cache) empties), so asking for
several statements of one company downloads its facts once.
"""

import datetime
import gzip
import io
import json
import time

from lisp_core import LispDate, LispError, LispHashTable, LispString, Pair, keyword_options, list_to_pairs
from lisp_data_common import credential, text_list
from lisp_tables import column_vector, make_table_value
import lisp_http

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK%010d.json"
FRAMES_URL = "https://data.sec.gov/api/xbrl/frames/%s/%s/%s/%s.json"
TICKERS_EXCHANGE_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
FILING_INDEX_URL = "https://www.sec.gov/Archives/edgar/full-index/%d/QTR%d/master.gz"
FINISHED_INDEX_CACHE_HOURS = 24 * 365     # the index of a quarter that is over doesn't change
REPORT_FORMS = {"10-Q", "10-K", "10-KT", "10-QT", "20-F", "40-F"}     # the reports of a quarter or a year, as first filed (not amended)
FORMS_OF_FIGURES = REPORT_FORMS | {form + "/A" for form in REPORT_FORMS} | {"6-K"}      # and those that nearly every figure of a frame is from
CACHE_HOURS = 12

ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "10-KT/A", "20-F", "20-F/A", "40-F", "40-F/A"}
QUARTERLY_FORMS = {"10-Q", "10-Q/A"}
YEAR_DAYS = (340, 390)        # how long a fiscal year can be, in days (52/53-week years, too)
QUARTER_DAYS = (80, 100)      # and a quarter
YEAR_TO_DATE_DAYS = (60, 290)   # and the part of a year, to date, that a quarterly report covers: one to three quarters


# ---------------------------------------------------------------------------
# The line items of the normalized statements
# ---------------------------------------------------------------------------
# Each is (key, label, statement, concepts, difference-of). The concepts
# are tried in order, for each period; a name without a taxonomy is a
# us-gaap concept. If none of them has a value, and difference-of is given
# -- two other items' keys, (a, b) -- the line is worked out as a less b.


LINE_ITEMS = [
    # The income statement, for a period of time
    ("revenue", "Revenue", "income",
     ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
      "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet",
      "SalesRevenueServicesNet", "RevenuesNetOfInterestExpense", "ifrs-full:Revenue",
      "ifrs-full:RevenueFromContractsWithCustomers", "ifrs-full:RevenueFromSaleOfGoods"], None),
    ("cost-of-revenue", "Cost of revenue", "income",
     ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices",
      "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization",
      "CostOfGoodsAndServicesSoldExcludingDepreciationDepletionAndAmortization", "ifrs-full:CostOfSales"], None),
    ("gross-profit", "Gross profit", "income",
     ["GrossProfit", "ifrs-full:GrossProfit"], ("revenue", "cost-of-revenue")),
    ("research-and-development", "Research and development", "income",
     ["ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"], None),
    ("selling-general-and-administrative", "Selling, general and administrative", "income",
     ["SellingGeneralAndAdministrativeExpense"], None),
    ("operating-expenses", "Operating expenses", "income", ["OperatingExpenses"], None),
    ("operating-income", "Operating income", "income",
     ["OperatingIncomeLoss", "ifrs-full:ProfitLossFromOperatingActivities"], None),
    ("interest-expense", "Interest expense", "income",
     ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"], None),
    ("pretax-income", "Income before taxes", "income",
     ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
      "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
      "IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic", "ifrs-full:ProfitLossBeforeTax"], None),
    ("income-tax", "Income tax", "income",
     ["IncomeTaxExpenseBenefit", "ifrs-full:IncomeTaxExpenseContinuingOperations"], None),
    ("net-income", "Net income", "income",
     ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss",
      "ifrs-full:ProfitLossAttributableToOwnersOfParent", "ifrs-full:ProfitLoss"], ("pretax-income", "income-tax")),
    ("eps-basic", "Earnings per share, basic", "income",
     ["EarningsPerShareBasic", "ifrs-full:BasicEarningsLossPerShare"], None),
    ("eps-diluted", "Earnings per share, diluted", "income",
     ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "ifrs-full:DilutedEarningsLossPerShare"], None),
    ("shares-basic", "Average shares, basic", "income",
     ["WeightedAverageNumberOfSharesOutstandingBasic"], None),
    ("shares-diluted", "Average shares, diluted", "income",
     ["WeightedAverageNumberOfDilutedSharesOutstanding"], None),

    # The balance sheet, at a moment
    ("cash", "Cash and equivalents", "balance",
     ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
      "Cash", "ifrs-full:CashAndCashEquivalents"], None),
    ("short-term-investments", "Short-term investments", "balance",
     ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"], None),
    ("receivables", "Receivables", "balance",
     ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent", "ifrs-full:TradeAndOtherCurrentReceivables"], None),
    ("inventory", "Inventory", "balance", ["InventoryNet", "ifrs-full:Inventories"], None),
    ("current-assets", "Total current assets", "balance", ["AssetsCurrent", "ifrs-full:CurrentAssets"], None),
    ("property-plant-equipment", "Property, plant and equipment", "balance",
     ["PropertyPlantAndEquipmentNet", "ifrs-full:PropertyPlantAndEquipment"], None),
    ("goodwill", "Goodwill", "balance", ["Goodwill", "ifrs-full:Goodwill"], None),
    ("intangible-assets", "Intangible assets", "balance",
     ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet",
      "ifrs-full:IntangibleAssetsOtherThanGoodwill"], None),
    ("total-assets", "Total assets", "balance", ["Assets", "ifrs-full:Assets"], None),
    ("accounts-payable", "Accounts payable", "balance",
     ["AccountsPayableCurrent", "ifrs-full:TradeAndOtherCurrentPayables"], None),
    ("current-debt", "Current debt", "balance",
     ["DebtCurrent", "LongTermDebtCurrent", "ShortTermBorrowings", "CommercialPaper"], None),
    ("current-liabilities", "Total current liabilities", "balance",
     ["LiabilitiesCurrent", "ifrs-full:CurrentLiabilities"], None),
    ("long-term-debt", "Long-term debt", "balance",
     ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebt"], None),
    ("total-liabilities", "Total liabilities", "balance",
     ["Liabilities", "ifrs-full:Liabilities"], ("liabilities-and-equity", "equity-including-minority")),
    ("stockholders-equity", "Stockholders' equity", "balance",
     ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
      "ifrs-full:EquityAttributableToOwnersOfParent", "ifrs-full:Equity"], None),
    ("equity-including-minority", "Equity, with minority interests", "balance",
     ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "StockholdersEquity",
      "ifrs-full:Equity"], None),
    ("liabilities-and-equity", "Total liabilities and equity", "balance",
     ["LiabilitiesAndStockholdersEquity", "ifrs-full:EquityAndLiabilities"], None),
    ("shares-outstanding", "Shares outstanding", "balance", ["CommonStockSharesOutstanding"], None),

    # The cash flow statement, for a period of time
    ("operating-cash-flow", "Cash from operations", "cash-flow",
     ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
      "ifrs-full:CashFlowsFromUsedInOperatingActivities"], None),
    ("depreciation-amortization", "Depreciation and amortization", "cash-flow",
     ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
      "DepreciationAndAmortization", "Depreciation"], None),
    ("stock-compensation", "Stock-based compensation", "cash-flow",
     ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"], None),
    ("capital-expenditures", "Capital expenditures", "cash-flow",
     ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
      "ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
      "ifrs-full:PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets"],
     None),
    ("free-cash-flow", "Free cash flow", "cash-flow", [], ("operating-cash-flow", "capital-expenditures")),
    ("investing-cash-flow", "Cash from investing", "cash-flow",
     ["NetCashProvidedByUsedInInvestingActivities", "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations",
      "ifrs-full:CashFlowsFromUsedInInvestingActivities"], None),
    ("financing-cash-flow", "Cash from financing", "cash-flow",
     ["NetCashProvidedByUsedInFinancingActivities", "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations",
      "ifrs-full:CashFlowsFromUsedInFinancingActivities"], None),
    ("dividends-paid", "Dividends paid", "cash-flow",
     ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock", "PaymentsOfOrdinaryDividends",
      "ifrs-full:DividendsPaidClassifiedAsFinancingActivities"], None),
    ("share-repurchases", "Shares repurchased", "cash-flow", ["PaymentsForRepurchaseOfCommonStock"], None),
]

STATEMENT_NAMES = {"income": "sec-income-statement", "balance": "sec-balance-sheet",
                   "cash-flow": "sec-cash-flow-statement"}


# ---------------------------------------------------------------------------
# Downloading
# ---------------------------------------------------------------------------

def user_agent(credentials_path, who):
    """The "sec_user_agent" entry of the credentials file: who's asking."""
    return credential(credentials_path, "sec_user_agent", who, 'the SEC asks for a name and email address, '
                      'such as "Jane Smith jane@example.com"')


def sec_download(url, credentials_path, who):
    """The JSON at an SEC address, as Python data."""
    headers = list_to_pairs([Pair(LispString("User-Agent"), LispString(user_agent(credentials_path, who)))])
    return json.loads(lisp_http.as_text(lisp_http.download(url, CACHE_HOURS, headers, who)))


def company_cik(credentials_path, company, who):
    """The CIK number the SEC knows a company by: from its ticker, such as
    "AAPL", looked up in the SEC's list; or given as a number already."""
    if isinstance(company, (int, float)) and not isinstance(company, bool):
        return int(company)
    text = str(company).strip().upper()
    if text.isdigit():
        return int(text)
    for entry in sec_download(TICKERS_URL, credentials_path, who).values():
        if entry["ticker"].upper() == text.replace(".", "-"):
            return int(entry["cik_str"])
    raise LispError("%s: the SEC has no company with the ticker %s" % (who, text))


# The company facts parsed from the last download of each company, so that
# several statements in a row don't parse the same file again:
# cik -> (time parsed, the facts).
_parsed_facts = {}


def company_facts(credentials_path, company, who):
    """Everything the SEC has for the company, as Python data."""
    cik = company_cik(credentials_path, company, who)
    saved = _parsed_facts.get(cik)
    if saved and time.time() - saved[0] < CACHE_HOURS * 3600:
        return saved[1]
    try:
        facts = sec_download(COMPANY_FACTS_URL % cik, credentials_path, who)
    except LispError as e:
        if "HTTP 404" in str(e):
            raise LispError("%s: the SEC has no XBRL financial data for CIK %d" % (who, cik))
        raise
    _parsed_facts[cik] = (time.time(), facts)
    return facts


def frame(credentials_path, concept, period, who, unit="USD", taxonomy="us-gaap"):
    """The SEC's values of one concept for every company (a "frame"): {cik: record}, each record with entityName, loc (such as
    "US-PA"), end, val, and, for a flow, start. The period is a calendar one, "CY2025" (a year), "CY2026Q3" (a quarter alone), or
    "CY2026Q3I" (a balance at its end), and a company's is the fiscal one nearest to it. Empty if the SEC has none for it."""
    try:
        answer = sec_download(FRAMES_URL % (taxonomy, concept, unit, period), credentials_path, who)
    except LispError as problem:
        if "404" in str(problem):
            return {}
        raise
    return {int(record["cik"]): record for record in answer.get("data", [])}


def filing_index(credentials_path, first_day, last_day, who):
    """EDGAR's index of every filing of each calendar quarter from first_day's to last_day's: (cik, company name, form, day filed as "2026-12-23",
    path) for each. An index of a quarter that is over is kept for a year."""
    headers = list_to_pairs([Pair(LispString("User-Agent"), LispString(user_agent(credentials_path, who)))])
    today = datetime.date.today()
    year, quarter = first_day.year, (first_day.month - 1) // 3 + 1
    while (year, quarter) <= (last_day.year, (last_day.month - 1) // 3 + 1) and datetime.date(year, 3 * quarter - 2, 1) <= today:
        over = (year, quarter) < (today.year, (today.month - 1) // 3 + 1)
        data = lisp_http.download(FILING_INDEX_URL % (year, quarter), FINISHED_INDEX_CACHE_HOURS if over else CACHE_HOURS, headers, who)
        # Each line is CIK|Company Name|Form Type|Date Filed|Filename, after a heading that ends with a line of dashes. (Read a line at a time: a
        # whole index takes hundreds of megabytes.)
        with gzip.open(io.BytesIO(data), "rt", encoding="latin-1") as lines:
            for line in lines:
                fields = line.rstrip("\n").split("|")
                if len(fields) == 5 and fields[0].isdigit():
                    yield int(fields[0]), fields[1], fields[2], fields[3], fields[4]
        year, quarter = (year + 1, 1) if quarter == 4 else (year, quarter + 1)


def report_filing_days(credentials_path, first_day, last_day, who):
    """The days each company filed its quarterly and annual reports (REPORT_FORMS), from EDGAR's index of every filing of each calendar
    quarter from first_day's to last_day's: {cik: [day, ...]}, oldest first."""
    days = {}
    for cik, _, form, filed, _ in filing_index(credentials_path, first_day, last_day, who):
        if form in REPORT_FORMS:
            days.setdefault(cik, []).append(datetime.date.fromisoformat(filed))
    return {cik: sorted(filed) for cik, filed in days.items()}


def days_of_accessions(credentials_path, first_day, last_day, who):
    """The day each report (FORMS_OF_FIGURES) was filed, by its accession number, which a record of a frame has as "accn": {accession number: day}. The
    index's path for a report ends with the number: edgar/data/320193/0000320193-26-000077.txt."""
    return {path.rsplit("/", 1)[-1].removesuffix(".txt"): datetime.date.fromisoformat(filed)
            for _, _, form, filed, path in filing_index(credentials_path, first_day, last_day, who) if form in FORMS_OF_FIGURES}


# ---------------------------------------------------------------------------
# Facts
# ---------------------------------------------------------------------------

def to_date(text):
    return datetime.date.fromisoformat(text) if text else None


def days_between(fact):
    return (to_date(fact["end"]) - to_date(fact["start"])).days if fact.get("start") else 0


def concept_facts(facts, concept):
    """Every fact reported for the concept -- "NetIncomeLoss" (us-gaap), or
    "taxonomy:Name" -- in the unit it has the most facts in: (unit, list of
    facts). (None, []) if the company never reported it."""
    taxonomy, name = concept.split(":", 1) if ":" in concept else ("us-gaap", concept)
    entry = facts.get("facts", {}).get(taxonomy, {}).get(name)
    if not entry:
        return None, []
    unit, unit_facts = max(entry["units"].items(), key=lambda item: len(item[1]))
    return unit, unit_facts


class ConceptFacts:
    """A concept's facts, arranged to find one period's quickly: by the date
    the period ends, each with its start (None for a balance, which is at a
    moment) and end as dates."""

    def __init__(self, facts, concept):
        self.unit, unit_facts = concept_facts(facts, concept)
        self.by_end = {}
        for fact in unit_facts:
            start = to_date(fact.get("start"))
            end = to_date(fact["end"])
            self.by_end.setdefault(end, []).append((start, fact))

    def balance_at(self, end):
        """The value at a moment, end."""
        at_end = [fact for start, fact in self.by_end.get(end, []) if start is None]
        return latest_filed(at_end)["val"] if at_end else None

    def flow(self, start, end, slack=7):
        """The value for the period from start (give or take slack days) to end."""
        matching = [fact for fact_start, fact in self.by_end.get(end, [])
                    if fact_start is not None and abs((fact_start - start).days) <= slack]
        return latest_filed(matching)["val"] if matching else None

    def first_quarters(self, year_start, year_end):
        """The amounts of a year's first three quarters, each reported alone (fewer, if some weren't)."""
        ends = [end for end in self.by_end if year_start < end < year_end - datetime.timedelta(days=QUARTER_DAYS[0])]
        amounts = [self.flow_alone(end, QUARTER_DAYS) for end in sorted(ends)]
        return [amount for amount in amounts if amount is not None]

    def flow_near(self, start, end, slack):
        """The value for a period whose start and end are each within slack days of these."""
        for days in sorted(range(-slack, slack + 1), key=abs):
            value = self.flow(start, end + datetime.timedelta(days=days), slack)
            if value is not None:
                return value
        return None

    def flow_alone(self, end, length):
        """The value for a period of about length days ending at end."""
        matching = [fact for start, fact in self.by_end.get(end, [])
                    if start is not None and length[0] <= (end - start).days <= length[1]]
        return latest_filed(matching)["val"] if matching else None


SCALE_MISTAKE = 0.01                    # a year less than this part of what its quarters say is in the wrong units
SIGN_MISTAKE = 0.25                     # a year this near to minus what its quarters say has the wrong sign
WRONG_UNITS, WRONG_SIGN = "the wrong units", "the wrong sign"


def year_mistake(year, quarters):
    """Whether a year's amount contradicts its first three quarters' amounts: WRONG_UNITS, if it is a hundredth of them or less (a
    net income of $3,511 million typed as $3,511); WRONG_SIGN, if it is about minus what they say the year is (a loss typed without
    its minus sign); or None. Some companies' filings have such mistakes in their data, though not in the pages people read.
    None if there aren't three quarters."""
    if len(quarters) != 3 or sum(quarters) == 0:
        return None
    expected = sum(quarters) * 4 / 3
    if abs(year) < SCALE_MISTAKE * abs(expected):
        return WRONG_UNITS
    return WRONG_SIGN if abs(year + expected) < SIGN_MISTAKE * abs(expected) else None


def latest_filed(facts):
    """Of facts for the same period, the one filed last."""
    return max(facts, key=lambda f: (f.get("filed", ""), f.get("accn", "")))


# ---------------------------------------------------------------------------
# Periods: fiscal years, half years, and quarters
# ---------------------------------------------------------------------------

class Period:
    """A fiscal year, half year, or quarter: its end date, the start of the
    fiscal year it's in, the end of the quarter or half before it in that year
    (None for a year, a first quarter, or a first half), and its fiscal labels."""

    def __init__(self, end, year_start, previous_end, fiscal_year, fiscal_period):
        self.end = end
        self.year_start = year_start
        self.previous_end = previous_end
        self.fiscal_year = fiscal_year
        self.fiscal_period = fiscal_period


# A year and a quarter's dates are this many days from those a year earlier, at most: a fiscal year of 52 weeks is 364 days
# and one of 53 weeks 371.
A_YEAR = datetime.timedelta(days=365)
YEAR_SLACK_DAYS = 7
FOUR_QUARTERS = "four quarters"         # (the fiscal_period of FourQuarters)


class FourQuarters(Period):
    """The last four quarters reported, which end with a quarter after the latest fiscal year: that year, and the year to
    date since, less the year to date a year before (which the latest 10-Q gives beside its own)."""

    def __init__(self, year, quarter):
        super().__init__(quarter.end, quarter.year_start, quarter.previous_end, quarter.fiscal_year, FOUR_QUARTERS)
        self.year = year

    def flow(self, concept):
        """A flow over the four quarters. None if it can't be worked out: the concept isn't reported for the fiscal year
        or since, as when the company has changed the concept it reports the line as. For an average number of shares,
        the latest quarter's; a per-share amount isn't a sum of quarters', and is None."""
        if "/" in (concept.unit or ""):
            return None
        since = concept.flow(self.year_start, self.end)
        if concept.unit == "shares":
            latest = concept.flow_alone(self.end, QUARTER_DAYS)
            return since if latest is None else latest
        year = concept.flow(self.year.year_start, self.year.end)
        year_before = concept.flow_near(self.year_start - A_YEAR, self.end - A_YEAR, YEAR_SLACK_DAYS)
        if since is None or (year is None and year_before is not None):
            return None
        return (year or 0.0) + since - (year_before or 0.0)         # (a line new this year has neither of the others)


def last_four_quarters(facts):
    """The last four quarters the company has reported, as a period: a FourQuarters, or, if it has reported no quarter since
    its latest fiscal year, that year. None if the SEC has no fiscal year of it."""
    years, quarters = fiscal_years(facts), fiscal_quarters(facts)
    if not years:
        return None
    if not quarters or quarters[0].end <= years[0].end:
        return years[0]
    return FourQuarters(years[0], quarters[0])


def main_periods(facts, forms, length):
    """For each filing of these forms, its main period: the latest-ending
    period, among its facts, of about this length in days. A dict from end
    date to (start date, the filing's fiscal year and period)."""
    by_filing = {}
    for taxonomy in facts.get("facts", {}).values():
        for entry in taxonomy.values():
            for unit_facts in entry["units"].values():
                for fact in unit_facts:
                    if fact.get("form") in forms and fact.get("start") and \
                            length[0] <= days_between(fact) <= length[1]:
                        best = by_filing.get(fact["accn"])
                        if best is None or fact["end"] > best["end"]:
                            by_filing[fact["accn"]] = fact
    periods = {}
    for fact in by_filing.values():
        end = to_date(fact["end"])
        if end not in periods or fact.get("filed", "") > periods[end][2]:
            periods[end] = (to_date(fact["start"]), (fact.get("fy"), fact.get("fp")), fact.get("filed", ""))
    return {end: (start, labels) for end, (start, labels, _) in periods.items()}


def fiscal_years(facts):
    """The company's fiscal years, newest first."""
    years = main_periods(facts, ANNUAL_FORMS, YEAR_DAYS)
    return [Period(end, start, None, labels[0], "FY") for end, (start, labels) in sorted(years.items(), reverse=True)]


def fiscal_quarters(facts):
    """The company's fiscal quarters, newest first: the main periods of its
    10-Qs, and the fourth quarters, which end when the fiscal years do -- for
    a year with 10-Qs, since the fourth quarter is worked out as the year less
    the quarters before it. (A company outside the US files only annual
    reports, and so has no quarters here.)"""
    years = fiscal_years(facts)
    quarter_ends = {end: labels for end, (start, labels) in main_periods(facts, QUARTERLY_FORMS, YEAR_TO_DATE_DAYS).items()}
    quarters = []
    for year in years:
        ends = sorted(end for end in quarter_ends if year.year_start < end < year.end)
        previous = None
        for end in ends:
            fiscal_year, fiscal_period = quarter_ends[end]
            quarters.append(Period(end, year.year_start, previous, fiscal_year, fiscal_period))
            previous = end
        if ends:
            quarters.append(Period(year.end, year.year_start, previous, year.fiscal_year, "Q4"))
    # quarters of the current fiscal year, not yet covered by an annual report
    latest_year_end = years[0].end if years else None
    if latest_year_end:
        ends = sorted(end for end in quarter_ends if end > latest_year_end)
        previous = None
        for end in ends:
            fiscal_year, fiscal_period = quarter_ends[end]
            quarters.append(Period(end, latest_year_end + datetime.timedelta(days=1), previous,
                                   fiscal_year, fiscal_period))
            previous = end
    return sorted(quarters, key=lambda q: q.end, reverse=True)


# The first half of a fiscal year ends this many days after the year starts, more or less (26 weeks, or 28 for a company
# whose first quarter is 16).
HALF_YEAR_DAYS = (160, 210)
HALF_YEARS = ("H1", "H2")               # (the fiscal_period of a half)


def fiscal_halves(facts):
    """The company's fiscal half years, newest first: the first ends with the second quarter, and the second when the
    fiscal year does -- both worked out from amounts for the year to date."""
    first_halves = {}                                   # the year's start -> its first half
    for quarter in fiscal_quarters(facts):
        if HALF_YEAR_DAYS[0] <= (quarter.end - quarter.year_start).days <= HALF_YEAR_DAYS[1]:
            first_halves[quarter.year_start] = Period(quarter.end, quarter.year_start, None, quarter.fiscal_year, "H1")
    second_halves = [Period(year.end, year.year_start, first_halves[year.year_start].end, year.fiscal_year, "H2")
                     for year in fiscal_years(facts) if year.year_start in first_halves]
    return sorted(list(first_halves.values()) + second_halves, key=lambda half: half.end, reverse=True)


# ---------------------------------------------------------------------------
# Values for a period
# ---------------------------------------------------------------------------

def flow_value(concept, period):
    """A flow -- income, a cash flow -- for a fiscal year, half, or quarter. A
    quarter's value is reported for the quarter alone, or else worked out as
    the year to date at its end less the year to date at the end of the
    quarter before; a half's, the same way, from the half before. But not for a
    per-share amount or a number of shares -- an average, not a sum, so a
    difference of two means nothing. (A second half's number of shares is its
    last quarter's.)"""
    if period.fiscal_period == "FY":
        return concept.flow(period.year_start, period.end)
    if period.fiscal_period == FOUR_QUARTERS:
        return period.flow(concept)
    # A quarter reported alone ends when a half does, but is only half of it -- though its shares will do for a second half's.
    if period.fiscal_period not in HALF_YEARS or (concept.unit == "shares" and period.previous_end is not None):
        alone = concept.flow_alone(period.end, QUARTER_DAYS)
        if alone is not None:
            return alone
    if period.previous_end is not None and (concept.unit == "shares" or "/" in (concept.unit or "")):
        return None
    to_date_now = concept.flow(period.year_start, period.end)
    if period.previous_end is None:
        return to_date_now
    to_date_before = concept.flow(period.year_start, period.previous_end)
    if to_date_now is None or to_date_before is None:
        return None
    return to_date_now - to_date_before


def flow_mistake(concept, period, line_concepts):
    """The mistake (year_mistake) in the fiscal year's amount that a flow_value of the period is worked out from, or None: the
    year's own, the fourth quarter's (the year less nine months), or the last four quarters'. The year is compared with the
    concept's own quarters, or, if the company reports the line's quarters under another name, those of the first of
    line_concepts (the ConceptFacts a line may be under) that has them."""
    if period.fiscal_period == "FY":
        start, end = period.year_start, period.end
    elif period.fiscal_period == "H2" or period.fiscal_period == "Q4" and concept.flow_alone(period.end, QUARTER_DAYS) is None:
        start, end = period.year_start, period.end
    elif period.fiscal_period == FOUR_QUARTERS:
        start, end = period.year.year_start, period.year.end
    else:
        return None
    year = concept.flow(start, end)
    if year is None or concept.unit == "shares" or "/" in (concept.unit or ""):      # (averages: not a sum of the quarters')
        return None
    quarters = next((found for found in (c.first_quarters(start, end) for c in [concept] + line_concepts) if len(found) == 3), [])
    return year_mistake(year, quarters)


def line_item_values(facts, periods, statement=None, items=None, mistakes=None):
    """For each line item (of one statement, or of all three), its value in
    each period: a list of (item, values, unit, sources), sources being
    the concepts the values came from. `items` is a list like LINE_ITEMS
    (the default) for the lines of some other kind of company, a bank's.
    An amount that contradicts the company's own quarters (flow_mistake) is passed over for the line's next concept, or the
    difference it can be worked out from. If there is neither, one in the wrong units is left out, and one that seems to have the
    wrong sign is kept, since a large loss in the fourth quarter looks the same. `mistakes`, a list, is given a (label, the
    period's end, the concept, what is wrong) for each one passed over."""
    items = LINE_ITEMS if items is None else items
    concepts_seen = {}

    def concept(name):
        if name not in concepts_seen:
            concepts_seen[name] = ConceptFacts(facts, name)
        return concepts_seen[name]

    found = {}                                   # key -> [values, unit, sources]
    doubtful = {}                                # (key, period's index) -> (value, concept's name, label, what is wrong with it)
    for key, label, item_statement, names, _ in items:
        values, unit, sources = [], None, []
        for i, period in enumerate(periods):
            value = None
            for name in names:
                c = concept(name)
                value = c.balance_at(period.end) if item_statement == "balance" else flow_value(c, period)
                mistake = None if value is None or item_statement == "balance" else flow_mistake(c, period, [concept(other) for other in names])
                if mistake:
                    doubtful.setdefault((key, i), (value, name, label, mistake))
                    value = None
                if value is not None:
                    unit = unit or c.unit
                    if name not in sources:
                        sources.append(name)
                    break
            values.append(value)
        found[key] = [values, unit, sources]

    # Then the lines worked out from two others, where they weren't reported.
    for key, label, item_statement, names, difference_of in items:
        if difference_of is None:
            continue
        a, b = difference_of
        values, unit, sources = found[key]
        for i in range(len(periods)):
            if values[i] is None and found[a][0][i] is not None and found[b][0][i] is not None:
                values[i] = found[a][0][i] - found[b][0][i]
                found[key][1] = unit or found[a][1]
                if "%s - %s" % (a, b) not in sources:
                    sources.append("%s - %s" % (a, b))

    for (key, i), (value, name, label, mistake) in doubtful.items():
        values, unit, sources = found[key]
        if values[i] is None and mistake == WRONG_SIGN:             # (nothing else says otherwise: as it was filed)
            values[i] = value
            found[key][1] = unit or concept(name).unit
            if name not in sources:
                sources.append(name)
        elif mistakes is not None:
            mistakes.append((label, periods[i].end, name, mistake))

    return [(item, found[item[0]][0], found[item[0]][1], found[item[0]][2])
            for item in items if statement is None or item[2] == statement]


# ---------------------------------------------------------------------------
# The builtins
# ---------------------------------------------------------------------------

# What :period may be: the function that finds the periods, and how many are reported if :count doesn't say.
PERIOD_KINDS = {"annual": (fiscal_years, 5), "semiannual": (fiscal_halves, 6), "quarterly": (fiscal_quarters, 8)}


def check_period(period, who):
    if period not in PERIOD_KINDS:
        raise LispError('%s: :period is "annual", "semiannual" or "quarterly", not %s' % (who, period))


class NoPeriods(LispError):
    """The SEC has no reports of a company for the kind of period asked for."""


def why_no_periods(facts, period):
    """Why no periods of this kind ("annual", "semiannual" or "quarterly") were found in a company's facts."""
    has_annual_reports = bool(main_periods(facts, ANNUAL_FORMS, YEAR_DAYS))
    has_quarterly_reports = bool(main_periods(facts, QUARTERLY_FORMS, YEAR_TO_DATE_DAYS))
    if has_quarterly_reports and not has_annual_reports:
        return ("the SEC has quarterly reports (10-Qs) from this company but no annual report (10-K) yet, and its fiscal "
                "years and quarters are worked out from its annual reports")
    if period == "annual":
        return "the SEC has no annual reports with XBRL data for this company"
    if not has_quarterly_reports:
        return ("the SEC has no quarterly reports (10-Qs) for this company -- a company outside the US files only "
                "annual reports")
    return "the SEC's quarterly reports (10-Qs) for this company don't make a complete %s period" % period


def chosen_periods(facts, options, who):
    """The company's latest periods, newest first, as the options :period and :count say. Raises NoPeriods if there are none."""
    period = str(options.get("period", "annual"))
    check_period(period, who)
    find_periods, default_count = PERIOD_KINDS[period]
    periods = find_periods(facts)
    count = options.get("count", default_count)
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise LispError("%s: :count is a whole number of periods, 1 or more" % who)
    if not periods:
        raise NoPeriods("%s: %s" % (who, why_no_periods(facts, period)))
    return periods[:count]


def statement_table(credentials_path, company, statement, options):
    """One of the three statements, laid out as the company would: a row
    per line item, a column per period (newest first), and a column of the
    concepts the values came from."""
    who = STATEMENT_NAMES[statement]
    options = keyword_options(options, ["period", "count", "in-millions"], who)
    facts = company_facts(credentials_path, company, who)
    periods = chosen_periods(facts, options, who)
    in_millions = options.get("in-millions", True) is not False
    rows = line_item_values(facts, periods, statement)
    rows = [row for row in rows if any(v is not None for v in row[1])]     # leave out lines with no values

    def shown(value, unit):
        if value is None:
            return None
        if in_millions and unit and "/" not in unit:          # not a per-share number
            return value / 1e6
        return value
    columns = [("item", column_vector([LispString(item[1]) for item, _, _, _ in rows]))]
    for i, period in enumerate(periods):
        columns.append((period.end.isoformat(), column_vector([shown(values[i], unit) for _, values, unit, _ in rows])))
    columns.append(("unit", column_vector([LispString(unit or "") for _, _, unit, _ in rows])))
    columns.append(("source", column_vector([LispString(", ".join(sources)) for _, _, _, sources in rows])))
    return make_table_value(columns)


def sec_income_statement(credentials_path, company, *options):
    """(sec-income-statement creds ticker [:period "annual" :count 5
    :in-millions #t]) -- the income statement, a row per line item and a
    column per period, newest first. :period "semiannual" for half years, "quarterly" for quarters;
    :count how many periods (5 years, 6 half years, or 8 quarters unless given); amounts
    in millions unless :in-millions is #f (per-share amounts never)."""
    return statement_table(credentials_path, company, "income", options)


def sec_balance_sheet(credentials_path, company, *options):
    """(sec-balance-sheet creds ticker [...]) -- the balance sheet at the
    end of each period, as sec-income-statement lays it out."""
    return statement_table(credentials_path, company, "balance", options)


def sec_cash_flow_statement(credentials_path, company, *options):
    """(sec-cash-flow-statement creds ticker [...]) -- the cash flow
    statement, as sec-income-statement lays it out."""
    return statement_table(credentials_path, company, "cash-flow", options)


def sec_financials(credentials_path, company, *options):
    """(sec-financials creds ticker [:period "annual" :count 5]) -- every
    line item of all three statements, a row per period (oldest first) and
    a column per item, in dollars (and shares) as reported: the form to use
    them in, with the table and vector functions."""
    who = "sec-financials"
    options = keyword_options(options, ["period", "count"], who)
    facts = company_facts(credentials_path, company, who)
    periods = list(reversed(chosen_periods(facts, options, who)))
    rows = line_item_values(facts, periods)
    columns = [("period-end", column_vector([LispDate(p.end.year, p.end.month, p.end.day) for p in periods])),
               ("fiscal-year", column_vector([p.fiscal_year for p in periods])),
               ("fiscal-period", column_vector([LispString(p.fiscal_period or "") for p in periods]))]
    for item, values, _, _ in rows:
        columns.append((item[0], column_vector(list(values))))
    return make_table_value(columns)


def sec_values(credentials_path, company, concepts, *options):
    """(sec-values creds ticker concepts [:period "annual" :count 5]) --
    any concepts, laid out as sec-financials lays out the statements: a row
    per period (oldest first) and a column for each concept, named as the
    concept is. A concept with a value at a moment (a balance, such as
    "Assets") has its value at the end of the period; one with a value over
    a time (a flow, such as "Revenues") has its value for the period, worked
    out for a fourth quarter from the year and the nine months before, as
    for the statements. A period, or a concept, the company has no value for
    is missing (NaN). concepts is a list of names, as sec-concepts gives
    them."""
    who = "sec-values"
    options = keyword_options(options, ["period", "count"], who)
    names = text_list(concepts, who, "concepts")
    facts = company_facts(credentials_path, company, who)
    periods = list(reversed(chosen_periods(facts, options, who)))
    columns = [("period-end", column_vector([LispDate(p.end.year, p.end.month, p.end.day) for p in periods])),
               ("fiscal-year", column_vector([p.fiscal_year for p in periods])),
               ("fiscal-period", column_vector([LispString(p.fiscal_period or "") for p in periods]))]
    for name in names:
        concept = ConceptFacts(facts, name)
        is_balance = any(start is None for found in concept.by_end.values() for start, _ in found)
        values = [concept.balance_at(p.end) if is_balance else flow_value(concept, p) for p in periods]
        columns.append((name, column_vector([float("nan") if v is None else v for v in values])))
    return make_table_value(columns)


def sec_facts(credentials_path, company, concept):
    """(sec-facts creds ticker concept) -- every value the company has
    reported for one concept, such as "NetIncomeLoss" (us-gaap) or
    "ifrs-full:Revenue": a table with a row per fact, in the order filed."""
    who = "sec-facts"
    facts = company_facts(credentials_path, company, who)
    unit, unit_facts = concept_facts(facts, str(concept))
    if not unit_facts:
        raise LispError("%s: the company has never reported %s (sec-concepts lists what it has)" % (who, concept))

    def column(name, convert=lambda v: v):
        return column_vector([None if f.get(name) is None else convert(f[name]) for f in unit_facts])
    as_date = lambda text: LispDate(*map(int, text.split("-")))
    return make_table_value([
        ("start", column("start", as_date)), ("end", column("end", as_date)), ("value", column("val")),
        ("unit", column_vector([LispString(unit)] * len(unit_facts))),
        ("fiscal-year", column("fy")), ("fiscal-period", column("fp", LispString)),
        ("form", column("form", LispString)), ("filed", column("filed", as_date)),
        ("frame", column("frame", LispString)), ("accession", column("accn", LispString)),
    ])


def sec_concepts(credentials_path, company):
    """(sec-concepts creds ticker) -- every concept the company has
    reported: a table with its taxonomy, name, label, unit, how many facts,
    and the end of the first and last period."""
    facts = company_facts(credentials_path, company, "sec-concepts")
    rows = []
    for taxonomy, entries in facts.get("facts", {}).items():
        for name, entry in entries.items():
            unit, unit_facts = max(entry["units"].items(), key=lambda item: len(item[1]))
            ends = sorted(f["end"] for f in unit_facts)
            rows.append((taxonomy, name, entry.get("label") or "", unit, len(unit_facts), ends[0], ends[-1]))
    rows.sort(key=lambda r: (r[0], r[1]))
    as_date = lambda text: LispDate(*map(int, text.split("-")))
    return make_table_value([
        ("taxonomy", column_vector([LispString(r[0]) for r in rows])),
        ("concept", column_vector([LispString(r[1]) for r in rows])),
        ("label", column_vector([LispString(r[2]) for r in rows])),
        ("unit", column_vector([LispString(r[3]) for r in rows])),
        ("facts", column_vector([r[4] for r in rows])),
        ("first", column_vector([as_date(r[5]) for r in rows])),
        ("last", column_vector([as_date(r[6]) for r in rows])),
    ])


def sec_company(credentials_path, company):
    """(sec-company creds ticker) -- a hash table with the company's "name"
    and "cik" (the number the SEC knows it by)."""
    facts = company_facts(credentials_path, company, "sec-company")
    result = LispHashTable()
    result.table[LispString("name")] = LispString(facts.get("entityName", ""))
    result.table[LispString("cik")] = int(facts.get("cik", 0))
    return result


BUILTINS = {
    "sec-company": sec_company,
    "sec-concepts": sec_concepts,
    "sec-facts": sec_facts,
    "sec-income-statement": sec_income_statement,
    "sec-balance-sheet": sec_balance_sheet,
    "sec-cash-flow-statement": sec_cash_flow_statement,
    "sec-financials": sec_financials,
    "sec-values": sec_values,
}
