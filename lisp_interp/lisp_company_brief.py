"""A brief on a company you don't know, with its red flags, for the Lisp interpreter.

  (company-brief creds ticker)         prints the brief: what the company is and does, its size and trading, its last four quarters,
                                       what it is priced at, what analysts and insiders are doing, and the red flags found
  (company-red-flags creds ticker)     just the red flags, a list of text, each saying what was found and why it matters ('() if none)

Most of it is from Financial Modeling Prep (lisp_fmp.py: a paid plan's key, "fmp_api_key"): the profile, the statements of the last eight
quarters, the estimates, ratings, price targets, earnings reports, insiders' trades, and splits. The filings that are red flags in themselves
(late filings, restatements, a change of auditor) are from the SEC's list of the company's filings (sec-filings), and need "sec_user_agent".

A red flag is a reason to look harder, not a reason not to buy: each says what was found, and why it may matter. The checks, and the line
each draws (the names below):

  Losing money, and how long the cash lasts at the rate it is used (RUNWAY_YEARS)
  Earnings without cash: net income above 0, but cash from operations less than CASH_SHARE_OF_EARNINGS of it
  Revenue falling by more than REVENUE_FALL
  Dilution: shares outstanding up more than DILUTION in two years; and pay in stock above STOCK_PAY_SHARE of revenue
  Debt: net debt more than DEBT_TO_EBITDA times EBITDA, or operating profit less than INTEREST_COVERAGE times the interest
  A dividend larger than the free cash flow
  Insiders selling on the open market (more than INSIDER_SALES_SHARE of the company's value in a year) with none buying
  Small and hard to trade: a market value under MICRO_CAP, trading under DOLLAR_VOLUME a day, a price under PENNY
  New, or shrinking: listed less than RECENT_LISTING_YEARS ago; a reverse split in the last FILINGS_YEARS
  The SEC filings: a late annual or quarterly report (NT 10-K, NT 10-Q), a restatement (an 8-K's item 4.02: the old statements can't be
      relied on), or a change of auditor (item 4.01), in the last FILINGS_YEARS; or no 10-K or 10-Q in over STALE_REPORT_DAYS days
  A stock that no longer trades

Banks, insurers and other financial companies are not judged by their debt (it is their raw material) or their cash flow. A bank is judged
by the Call Reports its banks send the FDIC, and its holding company's reports to the Federal Reserve (lisp_company_brief_bank.py), whether or not
it files with the SEC: the brief has a section on them, and the red flags have small-bank-screen's warning signs.
"""

import datetime
import textwrap

import lisp_company_brief_bank
import lisp_company_events
import lisp_company_screen_fmp as screen_fmp
import lisp_fmp
import lisp_sec_filings
from lisp_core import LispError, LispString, NIL, list_to_pairs

MILLION = 1e6
QUARTERS_IN_A_YEAR = 4
QUARTERS_READ = 9                       # the last four quarters, the four before them, and one more for the shares two years ago
FOUR_QUARTERS_SPAN = datetime.timedelta(days=300)   # four quarters one after another end within this of each other
TWO_YEARS = datetime.timedelta(days=730)
A_YEAR = datetime.timedelta(days=365)
MONTHS_IN_A_YEAR = 12
INSIDER_TRADES_READ = 500
WRAP_WIDTH = 100
PERCENT = 100.0

# The red flags' lines
RUNWAY_YEARS = 1.0                      # cash that lasts less than this, at the rate it is being used
CASH_SHARE_OF_EARNINGS = 0.5            # cash from operations below this part of net income
REVENUE_FALL = 0.10                     # revenue down more than this on the four quarters before
DILUTION = 0.10                         # shares up more than this in two years
STOCK_PAY_SHARE = 0.10                  # pay in stock above this part of revenue
DEBT_TO_EBITDA = 4.0                    # net debt above this many years of EBITDA
INTEREST_COVERAGE = 2.0                 # operating profit below this many times the interest
INSIDER_SALES_SHARE = 0.01              # insiders' sales above this part of the company's value in a year, with no purchases
MICRO_CAP = 50 * MILLION
DOLLAR_VOLUME = 1 * MILLION             # dollars traded a day
PENNY = 1.0                             # a price under this can be delisted by the NYSE and Nasdaq
RECENT_LISTING_YEARS = 2
FILINGS_YEARS = 3
STALE_REPORT_DAYS = 200                 # a company that files 10-Qs files one every quarter
STALE_STATEMENTS = datetime.timedelta(days=400)     # FMP's statements of a company are not used if its latest are older than this

FINANCIAL_SECTOR = "Financial Services"
DOLLARS = "USD"
LATE_FILINGS = {"NT 10-K", "NT 10-Q", "NT 10-K/A", "NT 10-Q/A", "NT 20-F"}
RESTATEMENT_ITEM, AUDITOR_ITEM = "4.02", "4.01"
REGULAR_REPORTS = {"10-K", "10-Q", "10-K/A", "10-Q/A", "20-F", "40-F"}


def today():
    return datetime.date.today()


def day(text):
    try:
        return datetime.date.fromisoformat(str(text)[:len("YYYY-MM-DD")])
    except ValueError:
        return None


def number(record, *fields):
    """The first of the fields the record has as a number, or None."""
    for field in fields:
        value = record.get(field)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return None


def money(dollars):
    """Dollars as people say them: $4.5 billion, $320 million, $85,000."""
    if dollars is None:
        return "?"
    size = abs(dollars)
    sign = "-" if dollars < 0 else ""
    if size >= 1e9:
        return "%s$%.1f billion" % (sign, size / 1e9)
    if size >= MILLION:
        return "%s$%.0f million" % (sign, size / MILLION) if size >= 10 * MILLION else "%s$%.1f million" % (sign, size / MILLION)
    return "%s$%s" % (sign, format(round(size), ","))


def percent(fraction, places=0):
    return "?" if fraction is None else "%.*f%%" % (places, PERCENT * fraction)


def ratio(numerator, denominator):
    return None if numerator is None or not denominator else numerator / denominator


class Quarters:
    """The sum of a line over the last four quarters, and over the four before them, from FMP's quarterly statements (newest first)."""

    def __init__(self, statements):
        self.statements = statements
        self.last_four = self.four(0)
        self.four_before = self.four(QUARTERS_IN_A_YEAR)

    def four(self, start):
        chosen = self.statements[start:start + QUARTERS_IN_A_YEAR]
        ends = [day(statement.get("date")) for statement in chosen]
        if len(chosen) < QUARTERS_IN_A_YEAR or None in ends or ends[0] - ends[-1] > FOUR_QUARTERS_SPAN:
            return None
        return chosen

    @property
    def ends(self):
        return day(self.last_four[0].get("date")) if self.last_four else None

    def total(self, *fields, before=False):
        """The line's total over the last four quarters (or the four before), None if a quarter lacks it."""
        quarters = self.four_before if before else self.last_four
        if quarters is None:
            return None
        values = [number(quarter, *fields) for quarter in quarters]
        return None if None in values else sum(values)


class Company:
    """What is known of the company: FMP's answers, and the SEC's list of its filings."""

    def __init__(self, credentials_path, ticker, who, today):
        self.ticker, self.today = str(ticker).upper(), today

        def ask(path, **parameters):
            return lisp_fmp.fmp_list(credentials_path, path, dict(parameters, symbol=lisp_fmp.fmp_symbol(ticker)), who)

        profiles = ask("/stable/profile")
        if not profiles:
            raise LispError("%s: FMP has no company %s" % (who, ticker))
        self.profile = profiles[0]
        self.old_statements = None                  # the day of the latest statements FMP has, if they are too old to use

        def recent_statements(path, count):
            """The latest quarterly statements, newest first; none if they stopped long ago (a company that left the SEC in 2009, say)."""
            statements = ask(path, period="quarter", limit=count)
            latest = day(statements[0].get("date")) if statements else None
            if latest is not None and today - latest > STALE_STATEMENTS:
                self.old_statements = latest
                return []
            return statements

        self.income = Quarters(recent_statements("/stable/income-statement", QUARTERS_READ))
        self.cash_flow = Quarters(recent_statements("/stable/cash-flow-statement", QUARTERS_READ))
        sheets = recent_statements("/stable/balance-sheet-statement", 1)
        self.balance = sheets[0] if sheets else {}
        self.estimates = ask("/stable/analyst-estimates", period="annual", page=0, limit=10)
        self.grades = ask("/stable/grades")
        targets = ask("/stable/price-target-consensus")
        self.target = targets[0] if targets else {}
        summaries = ask("/stable/price-target-summary")
        self.recent_target = lisp_fmp.recent_target_of_summary(summaries[0]) if summaries else None
        self.reports = ask("/stable/earnings")
        self.insider_trades = ask("/stable/insider-trading/search", page=0, limit=INSIDER_TRADES_READ)
        self.splits = ask("/stable/splits")
        self.filings, self.filings_problem = self.read_filings(credentials_path, who)
        self.bank = self.bank_problem = None        # (see read_bank)

    def read_bank(self, credentials_path, who):
        """If the company is a bank, find its banks' reports: a lisp_company_brief_bank.Bank, or a note of why they weren't found."""
        self.bank, self.bank_problem = lisp_company_brief_bank.find_bank(credentials_path, self.ticker, self.profile, who)

    def read_filings(self, credentials_path, who):
        """The SEC's list of the company's recent filings (form, filing date, 8-K items), or a note of why there isn't one."""
        cik = self.profile.get("cik")
        if not cik:
            return None, "FMP knows of no SEC number for it: it may not file with the SEC"
        try:
            answer = lisp_sec_filings.sec_json(lisp_sec_filings.SUBMISSIONS_URL % int(cik), credentials_path, who)
            return lisp_sec_filings.filing_rows(int(cik), answer["filings"]["recent"]), None
        except (LispError, KeyError, ValueError) as problem:
            return None, "the SEC's list of its filings couldn't be read (%s)" % problem

    # --- what is worked out from it

    @property
    def name(self):
        return self.profile.get("companyName") or self.ticker

    @property
    def price(self):
        return number(self.profile, "price")

    @property
    def market_value(self):
        return number(self.profile, "marketCap")

    @property
    def financial(self):
        return self.profile.get("sector") == FINANCIAL_SECTOR

    @property
    def currency(self):
        return self.balance.get("reportedCurrency") or (self.income.last_four[0].get("reportedCurrency") if self.income.last_four else None)

    @property
    def in_dollars(self):
        return self.currency in (None, DOLLARS)

    @property
    def debt(self):
        """Debt, less the leases FMP counts in it (as the SEC's debt lines leave them out)."""
        total = number(self.balance, "totalDebt")
        return None if total is None else total - (number(self.balance, "capitalLeaseObligations") or 0.0)

    @property
    def cash(self):
        return number(self.balance, "cashAndShortTermInvestments", "cashAndCashEquivalents")

    def operating_cash(self):
        return self.cash_flow.total("netCashProvidedByOperatingActivities", "operatingCashFlow")

    def free_cash_flow(self):
        operating, spent = self.operating_cash(), self.cash_flow.total("capitalExpenditure", "investmentsInPropertyPlantAndEquipment")
        return None if operating is None or spent is None else operating + spent          # (capital spending is below 0)

    def dividends_paid(self):
        paid = self.cash_flow.total("commonDividendsPaid", "netDividendsPaid")
        return None if paid is None else -paid

    def shares_now_and_two_years_ago(self):
        """Diluted shares outstanding in the latest quarter and in the quarter about two years before it (None if not known)."""
        statements = self.income.statements
        if not statements:
            return None, None
        latest_day = day(statements[0].get("date"))
        now = number(statements[0], "weightedAverageShsOutDil", "weightedAverageShsOut")
        before = [s for s in statements if latest_day and day(s.get("date")) and latest_day - day(s.get("date")) >= TWO_YEARS - datetime.timedelta(days=45)]
        then = number(before[0], "weightedAverageShsOutDil", "weightedAverageShsOut") if before else None
        return now, then

    def insiders(self):
        """Open-market purchases and sales by insiders in the last year: (dollars bought, buyers, dollars sold, sellers)."""
        since = self.today - A_YEAR
        bought, sold, buyers, sellers = 0.0, 0.0, set(), set()
        for trade in self.insider_trades:
            when = day(trade.get("transactionDate"))
            kind = str(trade.get("transactionType") or "")
            value = (number(trade, "securitiesTransacted") or 0.0) * (number(trade, "price") or 0.0)
            if when is None or when < since:
                continue
            if kind.startswith("P-"):
                bought += value
                buyers.add(trade.get("reportingName"))
            elif kind.startswith("S-"):
                sold += value
                sellers.add(trade.get("reportingName"))
        return bought, len(buyers), sold, len(sellers)

    def regular_report_days(self):
        """The days it filed its annual and quarterly reports with the SEC."""
        return [day(f["filing-date"]) for f in (self.filings or []) if f["form"] in REGULAR_REPORTS and day(f["filing-date"])]

    @property
    def reports_to_bank_regulators_only(self):
        """Whether it is a bank with no annual or quarterly reports at the SEC."""
        return self.bank is not None and not self.regular_report_days()

    def recent_filings(self, years):
        since = self.today - datetime.timedelta(days=round(years * 365.25))
        return [f for f in (self.filings or []) if day(f["filing-date"]) and day(f["filing-date"]) >= since]


# ---------------------------------------------------------------------------
# The red flags
# ---------------------------------------------------------------------------

def red_flags(company):
    """The red flags found, each a sentence or two: what was found, and why it may matter."""
    c, flags = company, []
    income, net_income = c.income, c.income.total("netIncome")
    revenue, revenue_before = income.total("revenue"), income.total("revenue", before=True)
    operating_cash, free_cash = c.operating_cash(), c.free_cash_flow()

    if c.profile.get("isActivelyTrading") is False:
        flags.append("It no longer trades, as FMP has it: it may have been delisted, bought, or gone bankrupt.")
    if net_income is not None and net_income < 0:
        if operating_cash is not None and operating_cash < 0 and c.cash is not None and not c.financial:
            months = MONTHS_IN_A_YEAR * c.cash / -operating_cash
            text = ("It lost %s over the last four quarters, and its operations used %s of cash. At that rate its cash (%s) lasts about "
                    "%.0f months" % (money(-net_income), money(-operating_cash), money(c.cash), months))
            flags.append(text + (": it will need to borrow or sell shares soon, which can mean new shares sold cheaply."
                                 if months < MONTHS_IN_A_YEAR * RUNWAY_YEARS else "."))
        else:
            flags.append("It lost %s over the last four quarters." % money(-net_income))
    if not c.financial and net_income is not None and net_income > 0 and operating_cash is not None \
            and operating_cash < CASH_SHARE_OF_EARNINGS * net_income:
        flags.append("Its net income (%s) came with far less cash from operations (%s): earnings that don't turn into cash can be "
                     "one-time gains, or sales booked before they are paid for." % (money(net_income), money(operating_cash)))
    change = ratio(revenue, revenue_before)
    if change is not None and change - 1 < -REVENUE_FALL:
        flags.append("Its revenue fell %s on the four quarters before (%s from %s)." % (percent(1 - change), money(revenue), money(revenue_before)))
    now, then = c.shares_now_and_two_years_ago()
    if now and then and now / then - 1 > DILUTION:
        flags.append("Its shares outstanding rose %s in two years (%.0f million from %.0f million): each share owns less of the company."
                     % (percent(now / then - 1), now / MILLION, then / MILLION))
    stock_pay = c.cash_flow.total("stockBasedCompensation")
    if stock_pay and revenue and revenue > 0 and stock_pay / revenue > STOCK_PAY_SHARE:
        flags.append("It paid %s in stock, %s of its revenue: a cost its earnings before such pay leave out, paid for by diluting the "
                     "owners." % (money(stock_pay), percent(stock_pay / revenue)))
    if not c.financial:
        ebitda, ebit, interest = income.total("ebitda"), income.total("ebit", "operatingIncome"), income.total("interestExpense")
        net_debt = None if c.debt is None else c.debt - (c.cash or 0.0)
        if net_debt is not None and net_debt > 0 and ebitda is not None and (ebitda <= 0 or net_debt / ebitda > DEBT_TO_EBITDA):
            flags.append("Its debt less its cash (%s) is %s its EBITDA of the last four quarters (%s): debt that large leaves little room "
                         "for a bad year." % (money(net_debt), "more than" if ebitda <= 0 else "%.1f times" % (net_debt / ebitda), money(ebitda)))
        if interest and interest > 0 and ebit is not None and ebit < INTEREST_COVERAGE * interest:
            flags.append("Its operating profit (%s) is less than %g times its interest (%s)." % (money(ebit), INTEREST_COVERAGE, money(interest)))
        dividends = c.dividends_paid()
        if dividends and dividends > 0 and free_cash is not None and dividends > free_cash:
            flags.append("It paid %s in dividends, more than its free cash flow (%s): a dividend not paid for by the business may be cut."
                         % (money(dividends), money(free_cash)))
    bought, buyers, sold, sellers = c.insiders()
    if c.market_value and sold > INSIDER_SALES_SHARE * c.market_value and bought == 0:
        flags.append("Insiders sold %s of its stock on the open market in the last year (%d of them), and none bought." % (money(sold), sellers))
    if c.market_value is not None and c.market_value < MICRO_CAP:
        flags.append("Its market value is only %s: a company this small is followed by few, and its numbers can swing." % money(c.market_value))
    volume = number(c.profile, "averageVolume")
    if volume is not None and c.price and volume * c.price < DOLLAR_VOLUME:
        flags.append("Only about %s of its stock trades a day: buying or selling much moves the price, and the spread can be wide."
                     % money(volume * c.price))
    if c.price is not None and c.price < PENNY:
        flags.append("Its price is under $1: the NYSE and Nasdaq delist a stock that stays there, and penny stocks are easy to manipulate.")
    listed = day(c.profile.get("ipoDate"))
    if listed and c.today - listed < datetime.timedelta(days=round(RECENT_LISTING_YEARS * 365.25)):
        flags.append("It was listed on %s: a new company has little history, and insiders' shares are often freed to sell after the first "
                     "months." % listed.isoformat())
    since = c.today - datetime.timedelta(days=round(FILINGS_YEARS * 365.25))
    for split in c.splits:
        when, new, old = day(split.get("date")), number(split, "numerator"), number(split, "denominator")
        if when and when >= since and new and old and new < old:
            flags.append("It had a reverse split on %s, %g share for every %g: a company does that to keep its price up, often after a "
                         "long fall." % (when.isoformat(), new, old))
    late = ["%s on %s" % (f["form"][len("NT "):], f["filing-date"]) for f in c.recent_filings(FILINGS_YEARS) if f["form"] in LATE_FILINGS]
    if late:
        flags.append("It said it would file late %s in the last %d years (%s): a company that can't file on time may have trouble with "
                     "its accounts." % ("once" if len(late) == 1 else "%d times" % len(late), FILINGS_YEARS, "; ".join(late)))
    for filing in c.recent_filings(FILINGS_YEARS):
        items = str(filing.get("items") or "").split(",")
        if filing["form"].startswith("8-K") and RESTATEMENT_ITEM in items:
            flags.append("On %s it said its earlier statements can no longer be relied on (an 8-K, item 4.02): a restatement."
                         % filing["filing-date"])
        if filing["form"].startswith("8-K") and AUDITOR_ITEM in items:
            flags.append("It changed its auditor (an 8-K, item 4.01, on %s): read the 8-K, since a change sometimes follows a "
                         "disagreement." % filing["filing-date"])
    if c.filings is not None and not c.reports_to_bank_regulators_only:
        reports = c.regular_report_days()
        if not reports or c.today - max(reports) > datetime.timedelta(days=STALE_REPORT_DAYS):
            flags.append("It hasn't filed a 10-K or 10-Q with the SEC since %s." % (max(reports).isoformat() if reports else "its list began"))
    if c.bank is not None:
        flags += lisp_company_brief_bank.bank_red_flags(c.bank, loss_told=net_income is not None and net_income < 0)
    return flags


# ---------------------------------------------------------------------------
# The brief
# ---------------------------------------------------------------------------

def paragraph(text, indent="  "):
    return textwrap.fill(" ".join(str(text).split()), WRAP_WIDTH, initial_indent=indent, subsequent_indent=indent)


def brief_lines(c, flags, found=None):
    p = c.profile
    lines = ["%s (%s), %s" % (c.name, c.ticker, p.get("exchangeFullName") or p.get("exchange") or "")]
    about = [p.get("industry"), p.get("sector") and "(%s)" % p["sector"]]
    facts = [" ".join(x for x in about if x)]
    if p.get("country"):
        facts.append(str(p["country"]))
    if day(p.get("ipoDate")):
        facts.append("listed since %s" % p["ipoDate"])
    if p.get("fullTimeEmployees"):
        facts.append("%s employees" % format(int(float(p["fullTimeEmployees"])), ","))
    if p.get("ceo"):
        facts.append("CEO %s" % p["ceo"])
    if p.get("website"):
        facts.append(str(p["website"]))
    lines += [paragraph("; ".join(f for f in facts if f)), "", "What it does", paragraph(p.get("description") or "FMP has no description."), ""]

    lines.append("Size and trading")
    low_high = str(p.get("range") or "").split("-")
    high = float(low_high[-1]) if len(low_high) == 2 and low_high[-1].replace(".", "", 1).isdigit() else None
    below = "" if not high or not c.price else " (%s below the high)" % percent(max(0.0, 1 - c.price / high))
    volume = number(p, "averageVolume")
    lines.append(paragraph("Price $%.2f; market value %s; the last year's range $%s%s. About %s trades a day; beta %s."
                           % (c.price or 0, money(c.market_value), str(p.get("range") or "?").replace("-", " to $"), below,
                              money(volume * c.price) if volume and c.price else "?",
                              "?" if number(p, "beta") is None else "%.2f" % number(p, "beta"))))
    lines.append("")

    income = c.income
    if income.last_four:
        lines.append("The last four quarters (to %s)%s" % (income.ends.isoformat(), "" if c.in_dollars else ", in %s" % c.currency))
        revenue, before, net_income = income.total("revenue"), income.total("revenue", before=True), income.total("netIncome")
        growth = ratio(revenue, before)
        parts = ["Revenue %s%s" % (money(revenue), "" if growth is None else " (%s %s on the four before)"
                                   % ("up" if growth >= 1 else "down", percent(abs(growth - 1))))]
        for label, line in (("gross margin", "grossProfit"), ("operating margin", "operatingIncome")):
            share = ratio(income.total(line), revenue)
            if share is not None:
                parts.append("%s %s" % (label, percent(share)))
        parts.append("net income %s" % money(net_income))
        lines.append(paragraph("; ".join(parts) + "."))
        if not c.financial:
            parts = ["Cash from operations %s" % money(c.operating_cash()), "free cash flow %s" % money(c.free_cash_flow())]
            stock_pay = c.cash_flow.total("stockBasedCompensation")
            if stock_pay:
                parts.append("pay in stock %s" % money(stock_pay))
            dividends, buybacks = c.dividends_paid(), c.cash_flow.total("commonStockRepurchased")
            parts.append("dividends %s, buybacks %s" % (money(dividends or 0.0), money(-(buybacks or 0.0))))
            lines.append(paragraph("; ".join(parts) + "."))
        lines.append(paragraph("At the end: cash %s; debt %s (leases left out); equity %s."
                               % (money(c.cash), money(c.debt), money(number(c.balance, "totalStockholdersEquity")))))
        lines.append("")

    if c.old_statements is not None and not income.last_four:
        lines += [paragraph("(The latest statements FMP has of it are of %s, so they aren't used.)" % c.old_statements.isoformat()), ""]
    if c.bank is not None:
        title, paragraphs = lisp_company_brief_bank.bank_lines(c.bank)
        lines += [title, *(paragraph(text) for text in paragraphs), ""]
    elif c.bank_problem:
        lines += ["Its banks", paragraph("(Their Call Reports weren't found: %s.)" % c.bank_problem), ""]

    lines.append("What it is priced at")
    parts = []
    net_income = income.total("netIncome")
    if c.in_dollars and net_income and net_income > 0 and c.market_value:
        parts.append("%.1f times its last four quarters' earnings" % (c.market_value / net_income))
    years = [(day(e.get("date")), e.get("numAnalystsEps"), e.get("epsAvg")) for e in c.estimates if day(e.get("date"))]
    analysts, estimate = screen_fmp.next_years_estimate(years, c.today)
    if c.in_dollars and estimate and estimate > 0 and c.price:
        parts.append("%.1f times next year's estimated earnings ($%.2f a share)" % (c.price / estimate, estimate))
    ebitda = income.total("ebitda")
    if c.in_dollars and not c.financial and ebitda and ebitda > 0 and c.market_value and c.debt is not None:
        parts.append("%.1f times EBITDA, counting its debt less cash" % ((c.market_value + c.debt - (c.cash or 0.0)) / ebitda))
    dividend = number(p, "lastDividend")
    if dividend and c.price:
        parts.append("a dividend of %s a year" % percent(dividend / c.price, 1))
    if c.bank is not None:
        parts = lisp_company_brief_bank.price_parts(c.bank, net_income is not None) + parts
    lines.append(paragraph(("; ".join(parts) + ".") if parts else "Nothing to price it by: it has no earnings, or they aren't in dollars."))
    if c.bank is not None and lisp_company_brief_bank.price_doubt(c.bank):
        lines.append(paragraph("(Careful: %s.)" % lisp_company_brief_bank.price_doubt(c.bank)))
    lines.append("")

    lines.append("Analysts")
    ratings = lisp_fmp.rating_counts(c.grades, c.today)
    target = number(c.target, "targetConsensus")
    next_report, _, beats = screen_fmp.earnings_facts(sorted((day(r.get("date")), number(r, "epsActual"), number(r, "epsEstimated"))
                                                             for r in c.reports if day(r.get("date"))), c.today)
    parts = ["%s next year's earnings" % ("1 analyst estimates" if analysts == 1 else "%d analysts estimate" % analysts)]
    if ratings["firms"]:
        parts.append("%s rated it in the last year: %d buy, %d hold, %d sell"
                     % ("1 firm" if ratings["firms"] == 1 else "%d firms" % ratings["firms"], ratings["buy"], ratings["hold"], ratings["sell"]))
    recent = c.recent_target
    if recent and c.price:
        parts.append("the %s set in the %s %s $%.2f (%s %s the price)"
                     % ("1 price target" if recent.count == 1 else "%d price targets" % recent.count, recent.period,
                        "is" if recent.count == 1 else "average", recent.average, percent(abs(recent.average / c.price - 1)),
                        "above" if recent.average >= c.price else "below"))
    elif target:
        parts.append("no price target was set in the last year")
    if target and c.price:
        parts.append("the consensus of all their targets, old ones too, is $%.2f (from $%s to $%s)"
                     % (target, c.target.get("targetLow"), c.target.get("targetHigh")))
    if next_report:
        parts.append("next earnings report %s" % next_report.isoformat())
    if beats is not None:
        parts.append("it beat the estimate %d of the last 4 times" % beats)
    lines += [paragraph("; ".join(parts) + "."), ""]

    bought, buyers, sold, sellers = c.insiders()
    lines.append("Insiders, on the open market in the last year")
    lines += [paragraph("Bought %s (%d of them); sold %s (%d of them). (Sales are often planned, or for taxes; purchases are rarer, and "
                        "say more.)" % (money(bought), buyers, money(sold), sellers)), ""]

    if found is not None:
        lines += lisp_company_events.brief_lines(found, c.name)
        for note in found.notes:
            lines.append(paragraph("(Not checked, or only partly: %s.)" % note))
        lines.append(paragraph("(Looked at: the SEC's, the Federal Reserve's, the OCC's, the CFPB's and the Department of Justice's own lists, "
                               "and the news for the FDIC, FINRA and the states, whose own lists can't be read by a program.)"))
        lines.append("")

    lines.append("Red flags" if flags else "Red flags: none found")
    for flag in flags:
        lines.append(textwrap.fill(flag, WRAP_WIDTH, initial_indent="  - ", subsequent_indent="    "))
    if c.reports_to_bank_regulators_only:
        lines.append(paragraph("(It files no annual or quarterly reports with the SEC, so there were none to check: it reports to its bank regulators.)"))
    elif c.filings_problem:
        lines.append(paragraph("(The SEC's filings weren't checked: %s.)" % c.filings_problem))
    if c.reports_to_bank_regulators_only:
        to_read = "Read its banks' Call Reports (fdic-financials) and the annual report it sends its stockholders"
    else:
        to_read = "Read the latest 10-K's risk factors (sec-filing-text)"
    lines.append(paragraph("A red flag is a reason to look harder, not a verdict. %s before buying." % to_read))
    return lines


def company_brief(credentials_path, ticker):
    """(company-brief creds ticker) -- prints a brief on a company you don't know: what it is and does (its sector and industry, country,
    years listed, employees, chief executive, and FMP's description), its size and how much of its stock trades, its last four
    quarters (revenue and its growth, margins, net income, cash flow, pay in stock, dividends and buybacks, cash and debt), what it is
    priced at (on its earnings, next year's estimate, and EBITDA), what analysts say (how many follow it, their ratings and price target,
    its next earnings report, and how often it beat the estimate), what its insiders bought and sold, and the red flags found, each with
    why it matters (company-red-flags lists them). For a bank there is a section from its Call Reports to the FDIC and its holding company's
    reports to the Federal Reserve, with its price to tangible book value and the warning signs of small-bank-screen, whether or not it files
    with the SEC. It also lists what has happened around the company: actions by its regulators, the headlines of its press releases, its 8-Ks by item, and the news (company-events gives these as a table). From Financial Modeling Prep (an "fmp_api_key") and the SEC's list of filings, and the free lists and feeds of the regulators and news sources."""
    who = "company-brief"
    company = Company(credentials_path, ticker, who, today())
    company.read_bank(credentials_path, who)
    print("\n".join(brief_lines(company, red_flags(company), events_of(company, credentials_path, who))))
    return NIL


def events_of(company, credentials_path, who):
    """What has happened around the company (lisp_company_events.py)."""
    return lisp_company_events.read_events(credentials_path, who, company.name, company.ticker, company.profile.get("cik"),
                                           company.filings, company.today)


def company_events(credentials_path, ticker):
    """(company-events creds ticker) -- a table of what has happened around a company, newest first: its regulators' actions (the SEC, the
    Federal Reserve, the OCC, the CFPB, the Department of Justice, and enforcement in the news), the headlines of its press releases, its
    8-Ks by item, other filings (late notices, comment letters from the SEC's staff), and news (FMP, Google News, The Motley Fool). Columns:
    date, kind, source, headline, link, serious ("!" for a serious one). company-brief prints the same, in sections."""
    who = "company-events"
    company = Company(credentials_path, ticker, who, today())
    return lisp_company_events.table_of(events_of(company, credentials_path, who))


def company_red_flags(credentials_path, ticker):
    """(company-red-flags creds ticker) -- the red flags company-brief finds, a list of text, each saying what was found and why it may
    matter; '() if none. A bank's have the warning signs of its Call Reports too. To check several stocks: (map (lambda (t) (cons t (company-red-flags creds t))) '("HFFG" "SFM"))."""
    who = "company-red-flags"
    company = Company(credentials_path, ticker, who, today())
    company.read_bank(credentials_path, who)
    return list_to_pairs([LispString(flag) for flag in red_flags(company)])


BUILTINS = {
    "company-brief": company_brief,
    "company-red-flags": company_red_flags,
    "company-events": company_events,
}
