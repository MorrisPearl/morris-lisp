"""Every company whose stock trades, in one table to choose from, for the Lisp interpreter.

  (company-screen creds [:industries '("Steel" "Shoe") :least-market-cap 300e6 :most-market-cap 10e9 :database path])
  (rank-in-groups column groups [:lowest-best #t])

compare-companies looks closely at a few companies; company-screen is how to find the few. It is a table with a row for each
stock that trades, of the database's table ticker_industry (about 4,700) and of the SEC's list, and its price, what it is priced at, what it earns, what
it owes, and how it ranks in its own industry: table-filter chooses from it.

Where the numbers come from:

  Schwab: the price, the market value of the whole company (all its classes of shares), the trading volume, growth, gross margin,
      beta, the dividend, and whether options are listed. (schwab-login.) Schwab's answer has ratios of its own that are NOT used,
      because many are wrong: its operating margin is the net margin again for most companies, its total debt is less than its
      long-term debt for most, and its price / earnings for Berkshire's B shares is of the A shares' earnings.
  The SEC: what the companies reported, a line at a time for every company at once (its "frames"). The lines are found under
      the same names as three-statement-model's and compare-companies' (lisp_sec.LINE_ITEMS).
  Financial Modeling Prep (FMP), as the database has it (lisp_company_screen_fmp.py): the sector and industry as FMP names them, what
      analysts say, the next earnings report, and the debt of the companies whose SEC figures don't show it. The updater on Cloudflare
      asks FMP about a share of the stocks each day, so that each is asked every 28 days; a database without its tables (the Mac's own)
      leaves these columns empty.

What periods they are of:

  Revenue, operating income, and net income are of the last four quarters reported: the latest fiscal year, and the
      quarters since, less the same quarters a year before. "income to" is the day they end.
  Cash flows (cash from operations, capital expenditures, shares repurchased, and the depreciation and amortization in EBITDA) are
      of the latest fiscal year: in its quarterly reports a company gives them for the year to date, which the frames leave out. So
      is interest, which many companies report only once a year (and some only as what they paid).
  A company that doesn't report its operating income has its income before taxes and interest for it.
  Cash, debt, and equity are at the end of the latest quarter reported.

What is left empty (NaN), because a number would mislead: a multiple of something that isn't above 0, as in compare-companies (a
company that lost money has no price / earnings, but it has an earnings yield, below 0); enterprise value and the ratios of debt
and operating income for banks, insurers, and other financial companies, whose debt is their raw material, and a bank's revenue,
which banks report in too many ways; and everything the SEC would give for a company it hasn't (a foreign company that reports in
its own currency, say): "SEC" is 0 for it.

Two things to know of the numbers:

  Debt. Companies report it under many names, and for about a third of them none of those looked for is there. Then "debt from" is
      "FMP": the total debt on the company's latest balance sheet (no older than a year) as FMP has it, less the leases FMP counts in
      it. That counts the debt of a company's finance arm (Ford's is $163 billion, most of it Ford Credit's), which is paid with the loans
      it makes, not with EBITDA, so such a company's EV/EBITDA looks high. Without that, it is "Schwab": an estimate, from Schwab's
      ratio of debt to capital, less the company's operating leases (which Schwab counts as debt for some companies and not for
      others), empty if that leaves nothing and yet the company pays interest.
  Mistakes in the filings. A company's figures are typed into its filing's data, and some are typed wrong: a net income in
      thousands called dollars, a loss without its minus sign. A year that contradicts its own quarters is not used; and "income check"
      compares the net income with Schwab's earnings per share: 1 if they agree (the same sign, and within a factor of 2), and 0
      if not. Some of the 0s are right, and Schwab's the older number; but a bargain whose income check is 0 is to be looked into first,
      and a net income that doesn't agree is left out of the ranks.

What analysts say of it, and when it reports next, from FMP. The estimates are of "next year": the first fiscal year that ends at least
six months from today.
  "analysts" is how many analysts estimate its earnings for next year: 0 if none does, and empty if the database hasn't the stock (or the
      tables). A stock followed by few may be one the market has overlooked, but small companies are followed by few, so "usual analysts"
      is how many follow the companies of about its size: the median of the 50 just larger and the 50 just smaller, of the companies asked
      for. The studies disagree on whether few analysts means a bargain: it is a reason to look at a company that ranks well on the rest.
  "analysts buying %" is the part of the firms that rated it in the last year who rate it a buy (by their latest rating); a hold and a
      sell are the rest.
  "price/estimate" is the price over the average estimate of next year's earnings per share; empty if that isn't above 0, or the
      company reports in another currency: the estimates are in it too (Alibaba's are in yuan, and its stock trades in dollars).
  "to price target %" is how far the average of the price targets analysts set most recently is above the price (below 0 if it is
      below): those set in the last quarter, or if none were, in the last year; empty if none was set in the last year. "price targets"
      is how many that average is of, and "targets from" says which ("last quarter" or "last year"). FMP's consensus mixes targets of
      all ages, so a stock whose price has fallen could seem far below targets set before the fall. A stock the updater last asked
      about before it asked for these has the consensus ("consensus (all ages)") until it is asked again, within 28 days.
  "next earnings" and "last earnings" are the days of its next earnings report and its latest, and "beat estimates (last 4)" how many of its last four reports had earnings per
      share above what analysts had estimated.
  "FMP sector" and "FMP industry" are as FMP names them; "industry" is the database's (ticker_industry), which the ranks are within.
  "statement template" is the kind of model three-statement-model uses for it: "bank" (a bank or thrift), "insurer" (a property and casualty
      insurer or reinsurer), "reit" (a real estate investment trust that owns buildings), "consumer-lender" (a lender funded by borrowing, which the SEC
      puts in an industry of lenders: FMP's "Financial - Credit Services" is checked with it, as payment networks are in it too), or "general" (all
      others: life insurers, mortgage REITs, and asset managers, which are modeled so unless you give their assets under management among them). It is by the
      database's industry, so a company the SEC classes differently may be modeled otherwise; and the model itself falls back to "general" for a company
      whose SEC filings lack lines its template needs. compare-companies compares the "reit" and "consumer-lender" with the ordinary companies.

How the price has moved, from the database's weekly prices (lisp_company_screen_prices.py), without dividends.
  "momentum %" is how much it rose over a year, leaving out the latest month, and "momentum rank" its place among ALL the database's stocks,
      whatever industries are asked for, 0 to 100, the best 100. A cheap stock that is still falling is often cheap for a reason that last
      year's earnings don't show, so it goes with the value rank. Stocks that have risen over a year have tended to go on rising over the
      next few months, though not always: after a market's fall it has been the stocks that had fallen most that rose most.
  "volatility %" is the standard deviation of its weekly moves over the latest 26 weeks, as a year's.
  All are empty for a stock that split in the last year, whose prices in the database are from before and after.
"OTC tier" is the tier of OTC Markets that a stock traded over the counter is in, from Schwab (lisp_schwab.otc_tier): "OTCQX U.S.", "OTCQB", "Pink
Limited" and so on. One in the "Expert Market" has no quotes that the public is shown, so its price is only that of its last trade, and it may not be
possible to buy it. It is empty for a stock listed on an exchange, and "unknown" for one that isn't and that Schwab gives no tier for.
"last trade" is the day of the trade that the price is of, from Schwab, and "recent price" is 1 if that is today or the trading day before (on
a weekend or a holiday, the last trading day counts as today), 0 if it is older, and empty if it isn't known. A stock that hardly trades has a price that may be
months old, and everything worked out from it is as old.
"next ex-dividend" is the first day, today or later, that the stock trades without its next dividend, from Schwab: the day declared, or if none is
yet, Schwab's estimate. (covered-call-screen, in covered_call_screen.lsp, goes by it, and by the earnings days.)

The ranks of value and quality are in the company's own industry, from 0 to 100, the best 100: what is a high price or a low margin depends on the
business. Each is the average of the ranks of three measures (two, if one is missing; empty with fewer):

  value rank: the earnings yield, the free cash flow yield, and operating income over enterprise value. The highest is the cheapest.
  quality rank: the operating return on capital, the operating margin, and the share of its capital that is its own (equity over
      equity and debt).
  For banks, insurers, and other financial companies, value is the earnings yield and the book value over the market value, and quality the returns on equity
  and on assets. A bank's book value here is its tangible book value, which is what banks are priced by: the stockholders' equity less goodwill, other
  intangible assets, and preferred stock ("price/tangible book" is over it). A bank that has bought others can have a good part of its
  book value in goodwill, and looks cheaper by its book value than it is. A bank that files with the FDIC or the Federal Reserve, not the SEC, has
  neither here: small-bank-screen and company-brief have its figures.

A company that is cheap and good, by these, is where to begin to look, not the end: a low price is often low for a reason that isn't
in last year's numbers, and an industry's companies aren't all alike.
"""

import datetime

import numpy as np

import lisp_cloud_database
import lisp_company_screen_fmp
import lisp_company_screen_prices
import lisp_financial_model
import lisp_financial_peers
import lisp_schwab
import lisp_sec
from lisp_core import LispError, LispVector, NIL, keyword_options
from lisp_data_common import text_list
from lisp_tables import table_from_tuples

SCREENS_DATABASE_NAME = "screens"      # what the Worker's API calls the database of saved screens
PAST_SCREENS_DATABASE_NAME = "past-screens"
MILLION = 1e6
QUARTERS_PER_YEAR = 4
QUARTERS_READ = 9                       # the quarter it is now, and the two years before: each quarter and the same a year before
YEARS_READ = 2                          # the calendar years whose frames are read: this one and the one before
# As of a day in the past, when a company's report of a period is not in EDGAR's index: the latest a company may file it, and a week more
QUARTER_DEADLINE = datetime.timedelta(days=45)
YEAR_DEADLINE = datetime.timedelta(days=90)     # (a balance sheet's report isn't known: it is taken to be a year's)
DEADLINE_SLACK = datetime.timedelta(days=7)
DAYS_IN_A_QUARTER_AT_MOST = 100
BALANCE_QUARTERS_READ = 5               # a company whose latest balance sheet is older than these has none here (a year of them)
FUNDAMENTALS_AT_ONCE = 200              # how many symbols are asked of Schwab in one request: its fundamental data,
QUOTES_AT_ONCE = 500                    # and its quotes
A_YEAR = datetime.timedelta(days=365)
SLACK = datetime.timedelta(days=7)      # fiscal quarters a year apart, or one after another, meet within this
LEAST_RANKED = 5                        # an industry with fewer companies than this with a measure has no ranks of it
LEAST_MEASURES = 2                      # a company with fewer of a rank's measures than this hasn't the rank
PERCENT = 100.0
NAN = float("nan")

# The companies that the SEC lists and ticker_industry hasn't: their "industry", and the kinds of security, as Schwab names them, that are a company's
# shares (the rest are funds and notes)
NOT_CLASSIFIED = "not classified"
COMMON_STOCK, AN_ADR = "COE", "ADR"

# The industries of ticker_industry whose companies' debt is their raw material, and those of them that are banks.
BANK_INDUSTRIES = {"Bank", "Bank (Regional)", "Thrift"}
FINANCIAL_INDUSTRIES = BANK_INDUSTRIES | {"Insurance (Life)", "Insurance (Prop/Cas.)", "Reinsurance", "Financial Svcs. (Div.)",
                                          "Brokers & Exchanges", "Investment Banking", "Investment Co.", "Investment Co.(Foreign)"}

# The statement template (three-statement-model's :kind) a company gets, as far as the database's industry (ticker_industry) and FMP's say.
# "general" is for any other; and for a company of FMP's "Financial - Credit Services", whose lenders are among payment networks and the like, the
# SEC's industry code decides (CREDIT_SERVICES: see lender_templates).
# Life insurers are "general" too: the insurer template is for property and casualty insurers, which reinsurers mostly are -- but not
# the life reinsurers (LIFE_REINSURERS). A mortgage REIT has no buildings, which the REIT template needs.
BANK_TEMPLATE, INSURER_TEMPLATE, REIT_TEMPLATE, LENDER_TEMPLATE, GENERAL_TEMPLATE = "bank", "insurer", "reit", "consumer-lender", "general"
INSURER_INDUSTRIES = {"Insurance (Prop/Cas.)", "Reinsurance"}
LIFE_REINSURERS = {"RGA", "GWO.TO"}
REIT_INDUSTRY, MORTGAGE_REIT = "R.E.I.T.", "REIT - Mortgage"
CREDIT_SERVICES = "Financial - Credit Services"


def statement_template(ticker, industry, fmp_industry):
    """The statement template a stock gets from its industries (GENERAL_TEMPLATE for a lender not yet found to be one: lender_templates)."""
    if industry in BANK_INDUSTRIES:
        return BANK_TEMPLATE
    if industry in INSURER_INDUSTRIES and ticker not in LIFE_REINSURERS:
        return INSURER_TEMPLATE
    if industry == REIT_INDUSTRY and fmp_industry != MORTGAGE_REIT:
        return REIT_TEMPLATE
    return GENERAL_TEMPLATE


def lender_templates(credentials_path, companies, who):
    """Gives the statement template "consumer-lender" to each company of FMP's "Financial - Credit Services" that the SEC puts in an
    industry (SIC code) of lenders. (Its other companies -- payment networks, brokers of loans, and the like -- are not lenders on their
    own balance sheets.) A company whose industry code can't be found keeps what it has."""
    for company in companies:
        if company.fmp is not None and company.fmp.industry == CREDIT_SERVICES and company.template == GENERAL_TEMPLATE:
            sic, _ = lisp_financial_model.company_industry(credentials_path, company.ticker, who)
            if lisp_financial_model.kind_for_industry(sic) == LENDER_TEMPLATE:
                company.template = LENDER_TEMPLATE


# The lines read from the SEC, by the keys of lisp_sec.LINE_ITEMS.
FOUR_QUARTER_LINES = ("revenue", "operating-income", "net-income", "pretax-income")
YEAR_LINES = ("operating-cash-flow", "capital-expenditures", "share-repurchases", "depreciation-amortization",
              "interest")
BALANCE_LINES = ("total-assets", "stockholders-equity", "cash", "short-term-investments", "current-debt", "long-term-debt",
                 "leases", "leases-noncurrent", "leases-current", "goodwill", "intangible-assets", "all-intangibles",
                 "preferred-stock")
DEBT_LINES = ("current-debt", "long-term-debt")
CARRIED_LINES = ("goodwill", "intangible-assets")       # some companies give these only once a year, and they change little: their latest is used
# The names of lines that LINE_ITEMS hasn't: what a company owes on its operating leases, in all or in two parts; and its
# interest, as an expense or, as most companies give it, what it paid.
OTHER_CONCEPTS = {"leases": ["OperatingLeaseLiability"], "leases-noncurrent": ["OperatingLeaseLiabilityNoncurrent"],
                  "leases-current": ["OperatingLeaseLiabilityCurrent"],
                  "all-intangibles": ["IntangibleAssetsNetIncludingGoodwill"],
                  "preferred-stock": ["PreferredStockValue", "PreferredStockValueOutstanding"],
                  "interest": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestAndDebtExpense",
                               "InterestPaidNet", "InterestPaid"]}

NEARBY_IN_SIZE = 50                     # "usual analysts" is of the companies with this many just larger and this many just smaller
INCOME_CHECK_FACTOR = 2.0               # net incomes from the SEC and Schwab agree if they are within this factor
LEAST_INTEREST = 0.005                  # a company that pays this part of its assets in interest a year has debt


def positive(value):
    """A number above 0, or None."""
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


def over(numerator, denominator):
    """A ratio, or None if either is missing or the denominator isn't above 0."""
    return numerator / denominator if numerator is not None and denominator is not None and denominator > 0 else None


def rounded(value, places=2):
    return None if value is None else round(value, places)


def percent(fraction):
    return None if fraction is None else round(PERCENT * fraction, 2)


# ---------------------------------------------------------------------------
# The SEC's frames
# ---------------------------------------------------------------------------

def today():
    return datetime.date.today()


class AsOf:
    """The day the figures are of, and what had been filed by then. Today, everything the SEC has. A day in the past
    (company-screen-as-of, in lisp_company_screen_history.py): only the periods whose report had been filed before the day, and more
    years are read, since the latest whole one is older. filing_days is {cik: [day, ...]}, the days each company filed its quarterly
    and annual reports (lisp_sec.report_filing_days); a period's figures are known from the first of them after it ended. For a
    company with none, they are known a week after the deadline for its report: 45 days after a quarter, 90 after a year."""

    def __init__(self, day=None, filing_days=None):
        self.past = day is not None
        self.day = day or today()
        self.filing_days = filing_days or {}
        self.years_read = YEARS_READ + 1 if self.past else YEARS_READ

    def known(self, amount, cik):
        """Whether the company's amount had been filed before the day."""
        return not self.past or self.filed_on(amount, cik) < self.day

    def filed_on(self, amount, cik):
        """The day the report with the amount was filed, or if the company's filings aren't known, a week after its deadline; for a
        report not filed yet, a day after all of them."""
        if cik in self.filing_days:
            return next((filed for filed in self.filing_days[cik] if filed > amount.end), datetime.date.max)
        a_year = amount.start is None or (amount.end - amount.start).days > DAYS_IN_A_QUARTER_AT_MOST
        return amount.end + (YEAR_DEADLINE if a_year else QUARTER_DEADLINE) + DEADLINE_SLACK

    def calendar_quarters(self, count):
        """The calendar quarters, from the day's back, as (year, quarter)."""
        index = self.day.year * QUARTERS_PER_YEAR + (self.day.month - 1) // 3
        return [((index - i) // QUARTERS_PER_YEAR, (index - i) % QUARTERS_PER_YEAR + 1) for i in range(count)]

    def year_periods(self):
        """The calendar years whose frames have companies' latest fiscal years: the day's, and the one before (and the one before
        that, for a day in the past)."""
        return ["CY%d" % (self.day.year - back) for back in range(self.years_read)]


def concepts_of(key):
    """The names the SEC may have a line under, in the order they are looked for. (Not the international standards' names: their
    companies mostly report in other currencies.)"""
    if key in OTHER_CONCEPTS:
        return OTHER_CONCEPTS[key]
    names = next(item[3] for item in lisp_sec.LINE_ITEMS if item[0] == key)
    return [name for name in names if ":" not in name]


class Amount:
    """A company's amount of a line: the value, in dollars, and the period's start (None for a balance) and end."""

    def __init__(self, record):
        self.value = float(record["val"])
        self.start = lisp_sec.to_date(record.get("start"))
        self.end = lisp_sec.to_date(record["end"])
        self.accession = record.get("accn")             # the number of the filing the SEC has it from: the last one to give it


def amounts_by_company(credentials_path, concept, periods, who, as_of, unit="USD"):
    """A concept's amounts in each of the periods (such as "CY2025"), those known as of the day: {cik: [Amount, ...]}, latest first."""
    found = {}
    for period in periods:
        for cik, record in lisp_sec.frame(credentials_path, concept, period, who, unit=unit).items():
            amount = Amount(record)
            if as_of.known(amount, cik):
                found.setdefault(cik, []).append(amount)
    for amounts in found.values():
        amounts.sort(key=lambda amount: amount.end, reverse=True)
    return found


def near(one_day, another):
    return abs(one_day - another) <= SLACK


def contradicted(year, quarters):
    """Whether a year's amount can't be right, by three of its own quarters' (lisp_sec.year_mistake)."""
    inside = [q.value for q in quarters if q.start >= year.start - SLACK and q.end <= year.end + SLACK]
    return lisp_sec.year_mistake(year.value, inside) is not None


def last_four_quarters(years, quarters):
    """A company's amount over the last four quarters reported, from its years' amounts and its quarters' (each latest first): (the
    amount, the day they end). That is the latest year, plus the quarters since, less the same quarters a year before; or the
    latest year alone, if a quarter between is missing. None if there is no year, or its quarters contradict it."""
    if not years or contradicted(years[0], quarters):
        return None
    year = years[0]
    total, end = year.value, year.end
    for quarter in reversed([q for q in quarters if q.end > year.end + SLACK]):
        before = next((q for q in quarters if near(q.end, quarter.end - A_YEAR)), None)
        if before is None or not near(quarter.start, end + datetime.timedelta(days=1)):
            return year.value, year.end
        total, end = total + quarter.value - before.value, quarter.end
    return total, end


def latest_of(found_by_concept):
    """Each company's latest amount among the concepts a line may be under, the first of them that is as late: {cik: (value, end)}.
    found_by_concept is a list of such tables, in the order the concepts are looked for."""
    latest = {}
    for found in found_by_concept:
        for cik, (value, end) in found.items():
            if cik not in latest or end > latest[cik][1] + SLACK:
                latest[cik] = (value, end)
    return latest


def four_quarter_line(credentials_path, key, who, as_of):
    """A line over the last four quarters, for every company: {cik: (value, end)}."""
    quarters = ["CY%dQ%d" % quarter for quarter in as_of.calendar_quarters(QUARTERS_READ)]
    found_by_concept = []
    for concept in concepts_of(key):
        years = amounts_by_company(credentials_path, concept, as_of.year_periods(), who, as_of)
        if not years:
            continue
        by_quarter = amounts_by_company(credentials_path, concept, quarters, who, as_of)
        sums = {cik: last_four_quarters(amounts, by_quarter.get(cik, [])) for cik, amounts in years.items()}
        found_by_concept.append({cik: found for cik, found in sums.items() if found is not None})
    return latest_of(found_by_concept)


def year_line(credentials_path, key, who, as_of):
    """A line of the latest fiscal year, for every company: {cik: (value, end)}."""
    return latest_of([{cik: (amounts[0].value, amounts[0].end) for cik, amounts in
                       amounts_by_company(credentials_path, concept, as_of.year_periods(), who, as_of).items()}
                      for concept in concepts_of(key)])


def balance_lines(credentials_path, who, as_of):
    """The lines of every company's latest balance sheet: {cik: {key: value, "end": day}}. Each line is at the day of the latest
    total assets, under the first of its concepts that has it then; a line the company hasn't then is left out. But the debt is
    at the latest day that has long-term debt: some companies, such as Caterpillar, give it only at the end of the year. Goodwill and
    other intangible assets are each at the latest day that has them (CARRIED_LINES)."""
    periods = ["CY%dQ%dI" % quarter for quarter in as_of.calendar_quarters(BALANCE_QUARTERS_READ)]
    amounts = {key: [amounts_by_company(credentials_path, concept, periods, who, as_of) for concept in concepts_of(key)]
               for key in BALANCE_LINES}
    sheets = {}
    for cik, assets in amounts["total-assets"][0].items():
        sheet = {"end": assets[0].end}
        debt_days = [amount.end for found in amounts["long-term-debt"] for amount in found.get(cik, [])]
        for key in BALANCE_LINES:
            days = debt_days if key in DEBT_LINES else []
            if key in CARRIED_LINES:
                days = [amount.end for found in amounts[key] for amount in found.get(cik, [])]
            day = max(days) if days else sheet["end"]
            for found in amounts[key]:
                value = next((amount.value for amount in found.get(cik, []) if amount.end == day), None)
                if value is not None:
                    sheet[key] = value
                    break
        sheets[cik] = sheet
    return sheets


def ciks_of_tickers(credentials_path, who):
    """The SEC number of each stock that trades: {ticker, as the database writes it (BRK.B): number}."""
    listed = lisp_sec.sec_download(lisp_sec.TICKERS_EXCHANGE_URL, credentials_path, who)
    rows = [dict(zip(listed["fields"], row)) for row in listed["data"]]
    return {str(row["ticker"]).replace("-", "."): int(row["cik"]) for row in rows}


class SecFigures:
    """What the SEC has for every company: the lines over the last four quarters, of the latest fiscal year, and of the latest
    balance sheet, as of a day (AsOf: today, unless another is given). `cik_of`: each ticker's company, the ticker as the database
    writes it (BRK.B)."""

    def __init__(self, credentials_path, who, as_of=None):
        as_of = as_of or AsOf()
        self.cik_of = ciks_of_tickers(credentials_path, who)
        self.flows = {key: four_quarter_line(credentials_path, key, who, as_of) for key in FOUR_QUARTER_LINES}
        self.years = {key: year_line(credentials_path, key, who, as_of) for key in YEAR_LINES}
        self.balances = balance_lines(credentials_path, who, as_of)

    def flow(self, cik, key):
        """A line over the last four quarters, or None. One that ends long before the company's net income does is of years ago, when
        it last reported the line, and is None too."""
        value, end = self.flows[key].get(cik, (None, None))
        latest = self.income_to(cik)
        return None if value is None or (latest is not None and end < latest - SLACK) else value

    def income_to(self, cik):
        """The day the company's last four quarters end, or None if the SEC hasn't its net income."""
        return self.flows["net-income"].get(cik, (None, None))[1]

    def year(self, cik, key):
        """A line of the latest fiscal year for which the company has reported its cash from operations, or None."""
        value, end = self.years[key].get(cik, (None, None))
        latest = self.years["operating-cash-flow"].get(cik, (None, None))[1]
        return None if value is None or (latest is not None and end < latest - SLACK) else value

    def balance(self, cik, key):
        return self.balances.get(cik, {}).get(key)

    def intangibles(self, cik):
        """A company's goodwill and other intangible assets. Some give the SEC one amount for them all, some each by itself, and some
        both but only a part of the second: so it is the larger. 0 for a company that gives none."""
        parts = (self.balance(cik, "goodwill") or 0.0) + (self.balance(cik, "intangible-assets") or 0.0)
        return max(parts, self.balance(cik, "all-intangibles") or 0.0)


# ---------------------------------------------------------------------------
# Schwab
# ---------------------------------------------------------------------------

def in_batches(symbols, size):
    return [symbols[start:start + size] for start in range(0, len(symbols), size)]


def schwab_fundamentals(credentials_path, tickers, who):
    """Schwab's fundamental data of the stocks: {ticker: its fields}, for those Schwab knows."""
    found = {}
    for batch in in_batches(tickers, FUNDAMENTALS_AT_ONCE):
        answer = lisp_schwab.api_get(credentials_path, "/marketdata/v1/instruments", who,
                                     {"symbol": ",".join(lisp_schwab.market_data_symbol(t) for t in batch),
                                      "projection": "fundamental"}) or {}
        by_symbol = {item["symbol"]: item["fundamental"] for item in answer.get("instruments", []) if item.get("fundamental")}
        found.update({t: by_symbol[lisp_schwab.market_data_symbol(t)] for t in batch
                      if lisp_schwab.market_data_symbol(t) in by_symbol})
    return found


def schwab_quotes(credentials_path, tickers, who):
    """Schwab's quotes of the stocks: {ticker: its answer, with "quote" and "reference"}, for those Schwab knows."""
    found = {}
    for batch in in_batches(tickers, QUOTES_AT_ONCE):
        answer = lisp_schwab.api_get(credentials_path, "/marketdata/v1/quotes", who,
                                     {"symbols": ",".join(lisp_schwab.market_data_symbol(t) for t in batch),
                                      "fields": "quote,reference"}) or {}
        found.update({t: answer[lisp_schwab.market_data_symbol(t)] for t in batch
                      if (answer.get(lisp_schwab.market_data_symbol(t)) or {}).get("quote")})
    return found


# ---------------------------------------------------------------------------
# A company's measures
# ---------------------------------------------------------------------------

def incomes_agree(ours, schwabs):
    """Whether two measures of the same income, the SEC's and Schwab's, have the same sign and are within INCOME_CHECK_FACTOR."""
    return schwabs != 0 and 1 / INCOME_CHECK_FACTOR <= ours / schwabs <= INCOME_CHECK_FACTOR


def estimated_debt(fundamental, equity, leases, interest, assets):
    """A company's debt by Schwab's ratio of debt to debt and equity (in its `fundamental` data), less its operating leases, which
    Schwab counts as debt for some companies. None if that can't be worked out, or leaves nothing and yet the company pays
    interest (a year's, or None)."""
    share = (positive(fundamental.get("totalDebtToCapital")) or 0.0) / PERCENT
    if equity is None or equity <= 0 or share >= 1:
        return None
    estimate = max(0.0, share / (1 - share) * equity - leases)
    if estimate == 0 and (interest or 0.0) > LEAST_INTEREST * (assets or 0.0):
        return None
    return estimate


class Company:
    """One stock's row: its names, and what Schwab and the SEC have for it, as numbers (None for what is missing)."""

    def __init__(self, ticker, industry, fundamental, answer, sec, fmp=None, prices=None, momentum_rank=None, cik=None):
        quote, reference = answer["quote"], answer.get("reference") or {}
        self.ticker, self.industry = ticker, industry
        self.fmp = fmp                          # what FMP says of it (lisp_company_screen_fmp.StockFacts), or None if the database doesn't say
        # how its price has moved (lisp_company_screen_prices.PriceFacts), unless the database's prices are from before a split, and its rank
        self.prices = prices if prices is not None and prices.fit_the_range(positive(fundamental.get("low52")), positive(fundamental.get("high52"))) else None
        self.momentum_rank = None if self.prices is None else momentum_rank
        self.name, self.exchange = str(reference.get("description") or ""), str(reference.get("exchangeName") or "")
        self.otc_tier = lisp_schwab.otc_tier(reference)
        self.options = reference.get("optionable")
        self.financial = industry in FINANCIAL_INDUSTRIES
        self.template = statement_template(ticker, industry, None if fmp is None else fmp.industry)
        self.fundamental = fundamental
        close = positive(quote.get("closePrice"))
        self.price = positive(quote.get("lastPrice")) or close
        self.trade_day = lisp_schwab.last_trade_day(quote)
        # (Schwab's market value is at the last close: it is moved with the price since)
        value_at_close = positive(fundamental.get("marketCap"))
        self.market_value = value_at_close * self.price / close if value_at_close and self.price and close else value_at_close
        self.cik = cik or sec.cik_of.get(ticker)       # (a stock that no longer trades isn't in the SEC's list: its number is given)
        self.income_to = sec.income_to(self.cik)
        self.net_income = sec.flow(self.cik, "net-income")
        self.revenue = None if industry in BANK_INDUSTRIES else sec.flow(self.cik, "revenue")
        self.interest = None if self.financial else sec.year(self.cik, "interest")
        self.operating_income = None if self.financial else self.find_operating_income(sec)
        self.depreciation = sec.year(self.cik, "depreciation-amortization")
        self.in_sec = self.cik in sec.balances or self.income_to is not None
        self.assets, self.equity = sec.balance(self.cik, "total-assets"), sec.balance(self.cik, "stockholders-equity")
        self.tangible_book = None               # (a bank's: what its common stockholders own, goodwill and other intangible assets aside)
        if industry in BANK_INDUSTRIES and self.equity is not None:
            self.tangible_book = self.equity - sec.intangibles(self.cik) - (sec.balance(self.cik, "preferred-stock") or 0.0)
        self.free_cash_flow = self.buybacks = None
        cash_from_operations, spent = sec.year(self.cik, "operating-cash-flow"), sec.year(self.cik, "capital-expenditures")
        if cash_from_operations is not None:
            self.buybacks = sec.year(self.cik, "share-repurchases") or 0.0          # (a company that buys none says nothing)
            if spent is not None and not self.financial:
                self.free_cash_flow = cash_from_operations - spent
        self.cash = self.debt = self.enterprise_value = None
        self.debt_from = ""
        if not self.financial and self.assets is not None:
            self.cash = (sec.balance(self.cik, "cash") or 0.0) + (sec.balance(self.cik, "short-term-investments") or 0.0)
            self.debt, self.debt_from = self.find_debt(sec)
            if self.debt is not None and self.market_value is not None:
                self.enterprise_value = self.market_value + self.debt - self.cash

    def find_operating_income(self, sec):
        """Operating income, or for a company that doesn't report one (Johnson & Johnson), its income before taxes and interest."""
        reported, pretax = sec.flow(self.cik, "operating-income"), sec.flow(self.cik, "pretax-income")
        if reported is not None or pretax is None:
            return reported
        return pretax + (self.interest or 0.0)

    def find_debt(self, sec):
        """The company's debt, and where it is from: "SEC", if its long-term debt is under one of the names looked for (or it has
        only current debt, and Schwab says no long-term debt); or else "FMP", the total debt on its latest balance sheet as FMP has it;
        or else "Schwab", an estimate. (None, "") if none says."""
        current, long_term = sec.balance(self.cik, "current-debt"), sec.balance(self.cik, "long-term-debt")
        if long_term is not None or (current is not None and not positive(self.fundamental.get("ltDebtToEquity"))):
            return (current or 0.0) + (long_term or 0.0), "SEC"
        if self.fmp is not None and self.fmp.debt is not None:
            return self.fmp.debt, "FMP"
        leases = sec.balance(self.cik, "leases")
        if leases is None:
            leases = (sec.balance(self.cik, "leases-noncurrent") or 0.0) + (sec.balance(self.cik, "leases-current") or 0.0)
        estimate = estimated_debt(self.fundamental, self.equity, leases, self.interest, self.assets)
        return (None, "") if estimate is None else (max(estimate, current or 0.0), "Schwab")

    def income_check(self):
        """1 if the net income agrees with Schwab's earnings per share, 0 if it doesn't, None if one of them is missing. Schwab's is
        compared as earnings over price, since its shares are of one class only."""
        ours, earnings, price = self.earnings_yield(), self.from_schwab("epsTTM"), self.price
        if ours is None or ours == 0 or earnings is None or price is None:
            return None
        return int(incomes_agree(ours, earnings / price))

    def from_schwab(self, field):
        """One of Schwab's percentages (None for 0, which is how Schwab says it hasn't one)."""
        value = self.fundamental.get(field)
        return float(value) if isinstance(value, (int, float)) and value != 0 else None

    @property
    def capital(self):
        """What the owners and the lenders have put in the business, less its cash."""
        if self.equity is None or self.debt is None:
            return None
        return self.equity + self.debt - self.cash

    @property
    def ebitda(self):
        return None if self.operating_income is None or self.depreciation is None else self.operating_income + self.depreciation

    @property
    def estimates_in_dollars(self):
        """Whether the analysts' estimates are in dollars, as the price is: they are in the currency the company reports in."""
        return self.in_sec and self.fmp is not None and self.fmp.currency in (None, lisp_company_screen_fmp.DOLLARS)

    def next_ex_dividend(self):
        """The first day, today or later, that the stock trades without its next dividend, or None. Schwab gives the latest declared
        (dividendDate), which may be past, and its estimate of the one after it."""
        days = [lisp_company_screen_fmp.day(self.fundamental[field]) for field in ("dividendDate", "nextDividendDate") if self.fundamental.get(field)]
        return min((day for day in days if day >= today()), default=None)

    def earnings_yield(self):
        return over(self.net_income, self.market_value)

    # --- the measures of the ranks

    @property
    def trusted_income(self):
        """The net income, unless Schwab's earnings disagree with it."""
        return None if self.income_check() == 0 else self.net_income

    def value_measures(self):
        """The measures of the value rank: the higher, the cheaper."""
        earnings_yield = over(self.trusted_income, self.market_value)
        if self.financial:
            book = self.equity if self.tangible_book is None else self.tangible_book
            return [earnings_yield, over(book, self.market_value)]
        return [earnings_yield, over(self.free_cash_flow, self.market_value), over(self.operating_income, self.enterprise_value)]

    def quality_measures(self):
        """The measures of the quality rank: the higher, the better."""
        if self.financial:
            return [over(self.trusted_income, self.equity), over(self.trusted_income, self.assets)]
        own_share = None if self.equity is None or self.debt is None else over(self.equity, self.equity + self.debt)
        return [over(self.operating_income, self.capital), over(self.operating_income, self.revenue), own_share]


SCREEN_COLUMNS = [
    "ticker", "name", "industry", "statement template", "FMP sector", "FMP industry", "exchange", "OTC tier", "market cap ($M)", "price", "last trade", "recent price", "dollar volume a day",
    "value rank", "quality rank", "momentum rank",
    "price/earnings", "price/book", "price/tangible book", "price/sales", "EV ($M)", "EV/EBITDA", "EV/operating income",
    "earnings yield %", "free cash flow yield %", "dividend yield %", "buyback yield %",
    "revenue ($M)", "net income ($M)", "revenue growth %", "EPS growth %",
    "gross margin %", "operating margin %", "net margin %", "return on equity %", "return on assets %", "operating return on capital %",
    "debt/equity", "net debt/EBITDA", "interest coverage", "current ratio",
    "beta", "volatility %", "momentum %", "below 52-week high %", "next ex-dividend", "options",
    "analysts", "usual analysts", "analysts buying %", "price/estimate", "to price target %", "price targets", "targets from",
    "next earnings", "last earnings", "beat estimates (last 4)",
    "debt from", "SEC", "income check", "income to",
]


class MarketFacts:
    """What Schwab says of a stock: its price, the company's market value in dollars, and the dollars of it traded in a day (the average of the last
    ten). None for what it doesn't say."""

    def __init__(self, quote, fundamental):
        self.price = positive(quote.get("lastPrice")) or positive(quote.get("closePrice"))
        self.market_value = positive(fundamental.get("marketCap"))
        volume = positive(fundamental.get("avg10DaysVolume"))
        self.dollar_volume = round(volume * self.price) if volume and self.price else None


def market_facts(credentials_path, tickers, who):
    """{ticker: MarketFacts} for some stocks. Empty, with a note, if you aren't signed in to Schwab."""
    try:
        quotes = schwab_quotes(credentials_path, tickers, who)
        fundamentals = schwab_fundamentals(credentials_path, tickers, who)
    except LispError as problem:
        print("The prices, market values and trading volumes are empty: %s" % problem)
        return {}
    return {ticker: MarketFacts((quotes.get(ticker) or {}).get("quote") or {}, fundamentals.get(ticker) or {}) for ticker in tickers}


def screen_row(company, value_rank, quality_rank, usual_analysts):
    """A company's row of the table (SCREEN_COLUMNS)."""
    c, f, moves = company, company.fmp, company.prices
    ex_dividend = c.next_ex_dividend()
    volume = positive(c.fundamental.get("avg10DaysVolume"))
    high = positive(c.fundamental.get("high52"))
    income = c.net_income if c.net_income is not None and c.net_income > 0 else None
    net_debt = None if c.debt is None else c.debt - c.cash
    eps_growth = c.from_schwab("epsChangePercentTTM") if income is not None else None       # (from a loss, or to one, it means nothing)
    return (
        c.ticker, c.name, c.industry, c.template, None if f is None else f.sector, None if f is None else f.industry, c.exchange, c.otc_tier, rounded(over(c.market_value, MILLION), 1), c.price,
        None if c.trade_day is None else c.trade_day.isoformat(), lisp_schwab.recent_price(c.trade_day),
        None if volume is None or c.price is None else round(volume * c.price),
        rounded(value_rank, 0), rounded(quality_rank, 0), NAN if c.momentum_rank is None else rounded(c.momentum_rank, 0),
        rounded(over(c.market_value, c.net_income)), rounded(over(c.market_value, c.equity)),
        NAN if c.tangible_book is None else rounded(over(c.market_value, c.tangible_book)), rounded(over(c.market_value, c.revenue)),
        rounded(None if c.enterprise_value is None else c.enterprise_value / MILLION, 1),
        rounded(over(c.enterprise_value, c.ebitda)), rounded(over(c.enterprise_value, c.operating_income)),
        percent(c.earnings_yield()), percent(over(c.free_cash_flow, c.market_value)),
        rounded(c.fundamental.get("dividendYield") or 0.0), percent(over(c.buybacks, c.market_value)),
        rounded(None if c.revenue is None else c.revenue / MILLION, 1), rounded(None if c.net_income is None else c.net_income / MILLION, 1),
        rounded(c.from_schwab("revChangeTTM")), rounded(eps_growth),
        rounded(c.from_schwab("grossMarginTTM")), percent(over(c.operating_income, c.revenue)), percent(over(c.net_income, c.revenue)),
        percent(over(c.net_income, c.equity)), percent(over(c.net_income, c.assets)), percent(over(c.operating_income, c.capital)),
        rounded(over(c.debt, c.equity)), rounded(over(net_debt, c.ebitda)), rounded(over(c.operating_income, c.interest)),
        rounded(c.from_schwab("currentRatio")),
        rounded(c.from_schwab("beta")), NAN if moves is None or moves.volatility is None else percent(moves.volatility),
        NAN if moves is None or moves.momentum is None else percent(moves.momentum), percent(None if high is None or c.price is None else max(0.0, 1 - c.price / high)),
        None if ex_dividend is None else ex_dividend.isoformat(),
        None if c.options is None else int(c.options),
        # (NaN, not '(), for a number FMP hasn't, even when the database has none at all)
        NAN if f is None else f.analysts, NAN if usual_analysts is None else round(usual_analysts, 1),
        NAN if f is None or f.buying_share is None else rounded(PERCENT * f.buying_share, 0),
        NAN if not c.estimates_in_dollars else rounded(over(c.price, f.estimate), 1),
        NAN if f is None or f.target is None or not c.price else rounded(PERCENT * (f.target / c.price - 1), 1),
        NAN if f is None or f.target_count is None else f.target_count,
        None if f is None else f.target_from,
        None if f is None or f.next_earnings is None else f.next_earnings.isoformat(),
        None if f is None or f.last_earnings is None else f.last_earnings.isoformat(),
        NAN if f is None or f.beats is None else f.beats,
        c.debt_from, int(c.in_sec), c.income_check(),
        None if c.income_to is None else c.income_to.isoformat())


# ---------------------------------------------------------------------------
# Ranks
# ---------------------------------------------------------------------------

def usual_analysts(companies):
    """For each company, how many analysts follow the companies of about its size: the median of the NEARBY_IN_SIZE companies just larger and
    as many just smaller (fewer at the ends), among those whose analysts are known. None for a company whose analysts aren't known."""
    known = sorted((i for i, c in enumerate(companies) if c.fmp is not None), key=lambda i: companies[i].market_value)
    count = {i: companies[i].fmp.analysts for i in known}
    usual = [None] * len(companies)
    for place, i in enumerate(known):
        nearby = known[max(0, place - NEARBY_IN_SIZE):place] + known[place + 1:place + 1 + NEARBY_IN_SIZE]
        if nearby:
            usual[i] = float(np.median([count[j] for j in nearby]))
    return usual


def ranks_in_groups(values, groups):
    """Each value's rank among those of its group, from 0 (the lowest) to 100 (the highest), equal values sharing the middle of
    their ranks. None for a missing value, and in a group with fewer than LEAST_RANKED values."""
    members = {}
    for i, (value, group) in enumerate(zip(values, groups)):
        if value is not None:
            members.setdefault(group, []).append(i)
    ranks = [None] * len(values)
    for indices in members.values():
        if len(indices) < LEAST_RANKED:
            continue
        here = np.sort([values[i] for i in indices])
        for i in indices:
            below, not_above = np.searchsorted(here, values[i], "left"), np.searchsorted(here, values[i], "right")
            ranks[i] = float(PERCENT * (below + not_above - 1) / 2 / (len(here) - 1))
    return ranks


def combined_ranks(companies, measures_of):
    """Each company's rank by several measures in its industry: the average of its rank by each (see LEAST_MEASURES)."""
    industries = [company.industry for company in companies]
    measures = [measures_of(company) for company in companies]
    most = max((len(row) for row in measures), default=0)
    by_measure = [ranks_in_groups([row[m] if m < len(row) else None for row in measures], industries) for m in range(most)]
    combined = []
    for i in range(len(companies)):
        known = [ranks[i] for ranks in by_measure if ranks[i] is not None]
        ranked = len(known) >= LEAST_MEASURES and industries[i] != NOT_CLASSIFIED
        combined.append(sum(known) / len(known) if ranked else None)
    return combined


def rank_in_groups(column, groups, *options):
    """(rank-in-groups column groups [:lowest-best #t]) -- each number's rank among those of its group, from 0 (the worst) to
    100 (the best): the highest is the best, or with :lowest-best #t the lowest. column is a vector, or a table's column, of numbers,
    and groups one as long of what each belongs to (an industry's name). NaN for a NaN, and in a group with fewer than 5 numbers.
    (rank-in-groups (table-column stocks "EV/EBITDA") (table-column stocks "industry") :lowest-best #t)"""
    who = "rank-in-groups"
    lowest_best = keyword_options(options, ("lowest-best",), who).get("lowest-best", False) is not False
    if not isinstance(column, LispVector) or not isinstance(groups, LispVector):
        raise LispError("%s: give two vectors (or columns of a table): the numbers, and the group of each" % who)
    numbers, names = list(column.items), [str(group) for group in groups.items]
    if len(numbers) != len(names):
        raise LispError("%s: there are %d numbers and %d groups" % (who, len(numbers), len(names)))
    if any(isinstance(n, bool) or not isinstance(n, (int, float, np.number)) for n in numbers):
        raise LispError("%s: the column must be of numbers" % who)
    values = [None if np.isnan(n) else float(n) * (-1 if lowest_best else 1) for n in numbers]
    return LispVector([float("nan") if rank is None else rank for rank in ranks_in_groups(values, names)])


# ---------------------------------------------------------------------------
# The builtin
# ---------------------------------------------------------------------------

def chosen_industries(given, industries, who):
    """The option :industries: a set of names, each one that the database has; None for all."""
    if given is None or given is NIL:
        return None
    wanted = text_list(given, who, ":industries")
    unknown = [name for name in wanted if name not in industries]
    if unknown:
        raise LispError("%s: the database has no industry %s: it has %s" % (who, ", ".join(unknown), ", ".join(sorted(industries))))
    return set(wanted)


def tickers_not_in_the_list(cik_of, industry_of):
    """A ticker for each company that the SEC lists and the database's table ticker_industry hasn't: the first the SEC gives, which is its common stock's.
    cik_of is {ticker: the company's number}. They are mostly the smallest companies, and the newest."""
    in_the_list = {cik_of[ticker] for ticker in industry_of if ticker in cik_of}
    first_ticker = {}
    for ticker, cik in cik_of.items():
        if cik not in in_the_list:
            first_ticker.setdefault(cik, ticker)
    return list(first_ticker.values())


def company_screen(credentials_path, *options):
    """(company-screen creds [:industries '("Steel") :least-market-cap 0 :most-market-cap 1e15 :database path]) -- every company whose stock
    trades, down to the smallest, to choose from with table-filter: a table with a row for each stock that Schwab knows of the database's table
    ticker_industry and of the SEC's list of companies, the largest first. One that only the SEC lists has the industry "not classified", and no value or
    quality rank, which are places within an industry. Its columns are the stock's name, industry (and FMP's sector and industry), exchange, OTC tier ("Expert Market", "OTCQB", ...; empty for a stock listed on an exchange), market value, price, last trade (the day of the trade the price is of), recent price (1 if that is today or the trading day before, 0 if it is older), and dollars
    traded a day; its value rank and quality rank (its place in its industry, 0 to 100, the best 100: how cheap it is for what it earns, and
    how good a business), and momentum rank (its place among all stocks, by how much it rose over a year, leaving out the latest month); what it is priced at (price/earnings, price/book, a bank's price/tangible book, which its value rank goes by, price/sales, EV/EBITDA, EV/operating income, and the yields of
    earnings, free cash flow, dividends, and buybacks); revenue and net income and their growth; margins and returns; debt; beta; volatility; momentum; how far it
    is below its 52-week high; next ex-dividend (the day); options (1 if options on it are listed); analysts (how many estimate its earnings for next year, from FMP, as
    the database has them), usual analysts (for companies of about its size), analysts buying % (the part of the firms that rated it in the
    last year who rate it a buy), price/estimate (over next year's estimated earnings), to price target % (of the targets set lately; price
    targets and targets from say how many and when), next earnings and last earnings (the days of its next report and its latest), and beat estimates (last 4); debt from ("SEC", "FMP", or "Schwab" for an estimate); SEC (1 if the SEC has its figures);
    income check (0 if Schwab's earnings disagree with the SEC's: look into it); and the day its last four quarters end. Missing numbers are
    NaN. Prices, growth, gross margin, and the current ratio are Schwab's, the rest worked out from what the companies reported to the SEC:
    income over the last four quarters, cash flows of the latest fiscal year, debt and equity at the latest quarter. :industries are names
    of industries, as the database has them; the ranks are of all an industry's companies, whatever the sizes asked for (in dollars). The
    first time in a day it takes a minute or two, to get the SEC's figures; they are kept for the rest of it. You need to be signed in to
    Schwab."""
    who = "company-screen"
    given = keyword_options(options, ("industries", "least-market-cap", "most-market-cap", "database"), who)
    least, most = float(given.get("least-market-cap", 0.0)), float(given.get("most-market-cap", float("inf")))
    database = lisp_financial_peers.find_database(given.get("database"), who, credentials_path)
    industry_rows, _ = lisp_financial_peers.read_tables(database, who)
    industry_of = {str(ticker): str(industry) for ticker, industry in industry_rows}
    sec = SecFigures(credentials_path, who)
    industry_of.update({ticker: NOT_CLASSIFIED for ticker in tickers_not_in_the_list(sec.cik_of, industry_of)})
    wanted = chosen_industries(given.get("industries"), set(industry_of.values()), who)
    tickers = sorted(t for t, industry in industry_of.items() if wanted is None or industry in wanted)
    fundamentals = schwab_fundamentals(credentials_path, tickers, who)
    quotes = {t: answer for t, answer in schwab_quotes(credentials_path, list(fundamentals), who).items()
              if industry_of[t] != NOT_CLASSIFIED or answer.get("assetSubType", COMMON_STOCK) in (COMMON_STOCK, AN_ADR)}
    fmp = lisp_company_screen_fmp.fmp_facts(database, today(), who)
    prices = lisp_company_screen_prices.price_facts(database, today(), who)
    momentum_ranks = lisp_company_screen_prices.momentum_ranks(prices)
    companies = [Company(t, industry_of[t], fundamentals[t], quotes[t], sec, fmp.get(t), prices.get(t), momentum_ranks.get(t)) for t in quotes]
    companies = [c for c in companies if c.market_value is not None]
    lender_templates(credentials_path, companies, who)
    companies.sort(key=lambda c: -c.market_value)
    value_ranks, quality_ranks = combined_ranks(companies, Company.value_measures), combined_ranks(companies, Company.quality_measures)
    usual = usual_analysts(companies)
    rows = [screen_row(c, value, quality, usual_count) for c, value, quality, usual_count in zip(companies, value_ranks, quality_ranks, usual)
            if least <= c.market_value <= most]
    return table_from_tuples(rows, SCREEN_COLUMNS)


def screens_database(credentials_path):
    """(screens-database creds) -- the database on Cloudflare of the company-screen of each month, which the Worker in cloudflare/schwab-updater makes and
    saves by itself: a value to give where the path of a file of screens goes, as in (saved-company-screens (screens-database creds)),
    saved-company-screen and company-screen-results. It is read-only."""
    market = lisp_cloud_database.database_from(credentials_path, "screens-database")
    return lisp_cloud_database.LispCloudDatabase(market.url, market.key, SCREENS_DATABASE_NAME)


def past_screens_database(credentials_path):
    """(past-screens-database creds) -- the database on Cloudflare of the screens of days in the past: the first of each month from January 2019 to
    December 2026, of companies of every size, as company-screen-as-of made them. A value to give where the path of a file of screens goes, as in
    (company-screen-results (past-screens-database creds)). It is read-only."""
    market = lisp_cloud_database.database_from(credentials_path, "past-screens-database")
    return lisp_cloud_database.LispCloudDatabase(market.url, market.key, PAST_SCREENS_DATABASE_NAME)


BUILTINS = {
    "company-screen": company_screen,
    "screens-database": screens_database,
    "past-screens-database": past_screens_database,
    "rank-in-groups": rank_in_groups,
}
