"""Small banks whose stock trades, for the Lisp interpreter: the FDIC's Call Reports put beside the stocks' prices, to
find banks that are cheap for how sound they are.

  (small-bank-screen creds [:most-assets 2e9 :least-assets 0 :states '("PA" "OH") :all #f :quotes #t :database path])
  (mutual-banks creds [:least-assets 0 :states '("MA")])

There are about 4,400 banks in the United States, and most are small: about 3,800 of them have less than $3 billion of
assets. A few hundred of those belong to a company whose stock trades, many of them over the counter, few followed by
any analyst, and their stocks trade a few thousand dollars a day -- too little for a fund of any size to bother with.
That is the reason to look at them: a bank's books are public every quarter (the Call Report), and a bank is valued by
its tangible book value and what it earns on it, so a cheap bank is easy to see once the numbers are side by side.

small-bank-screen works it out in four steps:

  1. The FDIC's latest Call Reports, for every bank. The banks of one holding company are added up, and those with more
     than :most-assets (or less than :least-assets) in all are left out.
  2. A ticker for each holding company: the SEC's list of companies with their tickers, compared by name (lisp_fdic's
     name_key: "First Keystone Corp" and "FIRST KEYSTONE CORP" are the same) and by state; and the stocks of the
     industries "Bank", "Bank (Regional)", and "Thrift" in the database's table ticker_industry that the SEC doesn't
     list (banks that stopped filing with the SEC), by the name Schwab gives them. A name that two holding companies
     share, in the same state, isn't used.
  3. Tangible book value: the holding company's, from the SEC's financial data (stockholders' equity less goodwill,
     other intangible assets, and preferred stock), for the same quarter, if the company files with the SEC; or else
     the banks' own, from the Call Reports (equity less intangible assets). A holding company that has borrowed has
     less than its banks have: the column "book from" says which was used.
  4. A price and the number of shares: from Schwab (with :quotes #t, the default, if you are signed in: (schwab-login
     creds)), which also gives the average volume and, while the market is open, the bid and ask; or else the last price in the database
     of market history (the one on Cloudflare, unless :database gives another) and the shares the SEC has.

The table has a row for each holding company with a ticker (with :all #t, for every one, ticker or not), cheapest
first by price to tangible book. Its measures of soundness are those the regulators watch (lisp_financial_credit.py's
WARNING_SIGNS), and "warnings" counts those past the regulators' guide or a rule of thumb:

  CRE: commercial real estate more than 300% of total risk-based capital (the concentration guidance's measure:
       construction, multifamily, nonfarm nonresidential not occupied by its owner, and loans for real estate not
       secured by it)
  construction: construction and land loans more than 100% of total risk-based capital
  reserves: an allowance for credit losses less than the loans that are noncurrent
  nonperforming: noncurrent loans and foreclosed real estate more than 3% of loans and foreclosed real estate
  uninsured: uninsured deposits more than half of all deposits
  brokered: brokered deposits more than 10% of deposits
  loans/deposits: more loans than deposits
  thin capital: tangible equity less than 7% of tangible assets
  losing money: a loss over the last four quarters
  house prices: house prices where it lends have fallen over the last year (lisp_house_prices.py: each
       county's change, weighted by the dollars of its HMDA mortgages there, or else its branches' deposits).
       Falling prices weaken what stands behind its loans

Beside the house prices are the CFPB's percents of all mortgages 30-89 and 90+ days late where it lends, weighted the same
way (lisp_mortgage_delinquency.py). They are of every lender's mortgages there, not its own, and about six months old.

Income (and net charge-offs) are of the last four quarters reported. A Call Report's income is for the year to date, so
that is last year's, and this year's to date, less last year's to the same date.

mutual-banks lists the banks that have no stockholders -- owned, in effect, by their depositors -- and those held by a
mutual holding company (MHC), which may have sold a minority of the bank's stock. When a mutual converts to stock, it
sells its shares first to its depositors, at a price set by an appraisal, usually 60% to 75% of the tangible book
value it will have afterwards; the right to buy goes to those who were depositors before a date set well before the
conversion is announced. So the list is of banks to have deposits at, if their conversions are to be bought into.
The FDIC's flag for a mutual isn't always current (Needham Bank's holding company sold its stock in 2023), so the
table gives a ticker where one is found: such a bank has converted already.
"""

import re

import lisp_fdic
import lisp_fed_holding
import lisp_financial_peers
import lisp_house_prices
import lisp_mortgage_delinquency
import lisp_schwab
import lisp_sec
from lisp_core import LispError, NIL, Pair, keyword_options, pairs_to_list
from lisp_tables import table_from_tuples

MILLION = 1e6
THOUSAND = 1000                         # the FDIC gives amounts in thousands of dollars
QUARTERS_PER_YEAR = 4
MONTHS_PER_QUARTER = 3
DEFAULT_MOST_ASSETS = 2e9               # small-bank-screen: a holding company with more than this ($) is left out
QUOTES_AT_ONCE = 100                    # how many symbols are asked of Schwab in one request
NAME_MATCH_SIZE = 1.5                   # a holding company matched by name has assets within this factor of its banks'
SIZE_MATCH_SIZE = 1.03                  # one matched by size alone (and state), within this factor
SCHWAB_NAME_LENGTH = 20                 # Schwab cuts a company's name off after this many characters
# Abbreviations in Schwab's names that the FDIC writes out (or the other way), besides lisp_fdic.SAME_WORDS
SCHWAB_WORDS = {"CNTY": "COUNTY", "CMNTY": "COMMUNITY", "CMTY": "COMMUNITY"}

# The FDIC's fields that are used, from each bank's latest Call Report (amounts in thousands of dollars).
IDENTIFYING_FIELDS = ["CERT", "NAME", "CITY", "STALP", "NAMEHCR", "RSSDHCR", "STALPHCR", "REPDTE"]
SUMMED_FIELDS = [
    "ASSET", "EQ", "INTAN",                    # total assets, equity capital, intangible assets (goodwill too)
    "LNLSGR", "LNATRES", "NCLNLS", "ORE",      # loans, their allowance, noncurrent loans, foreclosed real estate
    "NTLNLS", "NETINC", "NIM", "NONII", "NONIX",   # for the year to date: net charge-offs, net income, net interest
                                               # income, noninterest income and expense
    "DEP", "DEPUNINS", "BRO",                  # deposits, uninsured deposits (estimated), brokered deposits
    "RBC",                                     # total risk-based capital
    "LNRECONS", "LNREMULT", "LNRENROT", "LNCOMRE",  # the commercial real estate of the concentration guidance
]
CALL_REPORT_FIELDS = IDENTIFYING_FIELDS + SUMMED_FIELDS
INCOME_FIELDS = ["NTLNLS", "NETINC", "NIM", "NONII", "NONIX"]      # those for the year to date
FOUR_QUARTERS = "four quarters"         # (where a report keeps its income fields' amounts over the last four quarters)

STATES = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY",
          "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH",
          "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "PR"}

# The industries of the database's table ticker_industry whose stocks are banks.
BANK_INDUSTRIES = ("Bank", "Bank (Regional)", "Thrift")

# The SEC's figures for a holding company's tangible book value, and its shares.
ASSETS_CONCEPT = ("us-gaap", "Assets", "USD")
EQUITY_CONCEPT = ("us-gaap", "StockholdersEquity", "USD")
SUBTRACTED_CONCEPTS = [("us-gaap", "Goodwill", "USD"),
                       ("us-gaap", "IntangibleAssetsNetExcludingGoodwill", "USD"),
                       ("us-gaap", "PreferredStockValue", "USD")]
SHARES_CONCEPT = ("dei", "EntityCommonStockSharesOutstanding", "shares")

# The warning signs: (name, what it says, test on a holding company's measures). The guides are the regulators'
# (commercial real estate, construction) or rules of thumb, as lisp_financial_credit.WARNING_SIGNS has them.
CRE_GUIDE = 3.0                         # commercial real estate / total risk-based capital
CONSTRUCTION_GUIDE = 1.0                # construction and land loans / total risk-based capital
NONPERFORMING_GUIDE = 0.03              # (noncurrent loans + foreclosed real estate) / (loans + foreclosed real estate)
UNINSURED_GUIDE = 0.5                   # uninsured deposits / deposits
BROKERED_GUIDE = 0.1                    # brokered deposits / deposits
LOANS_TO_DEPOSITS_GUIDE = 1.0
TANGIBLE_EQUITY_GUIDE = 0.07            # tangible equity / tangible assets
HOUSE_PRICE_GUIDE = 0.0                 # the change (percent) over a year of house prices where its branches are


def ratio(part, whole):
    """part / whole, or None if whole is nothing."""
    return part / whole if whole else None


def percent(fraction):
    """A fraction as a percent, rounded to a hundredth; None stays None."""
    return None if fraction is None else round(100 * fraction, 2)


# ---------------------------------------------------------------------------
# A holding company's banks, added up
# ---------------------------------------------------------------------------

def four_quarters_income(report, last_year, year_before):
    """The income fields of a bank over the four quarters that end with `report`, its latest: {field: thousands of dollars}.
    The other two are its reports of last December and of the same quarter a year before, or None if it made none (a new
    bank): then its income since is put at a year's rate. A field that is missing is taken as 0."""
    def amount(a_report, field):
        return a_report.get(field) or 0

    quarters = lisp_fdic.report_date(str(report["REPDTE"])).date.month // MONTHS_PER_QUARTER
    if quarters == QUARTERS_PER_YEAR:
        return {field: amount(report, field) for field in INCOME_FIELDS}
    if last_year is None or year_before is None:
        return {field: amount(report, field) * QUARTERS_PER_YEAR / quarters for field in INCOME_FIELDS}
    return {field: amount(last_year, field) + amount(report, field) - amount(year_before, field) for field in INCOME_FIELDS}


class BankGroup:
    """The banks of one holding company (or one bank that has none), from their latest Call Reports: their amounts
    added up, in dollars, and the measures of them."""

    def __init__(self, reports):
        self.reports = sorted(reports, key=lambda r: -(r.get("ASSET") or 0))
        largest = self.reports[0]
        self.holder = str(largest.get("NAMEHCR") or "").strip()
        self.name = self.holder or str(largest["NAME"])
        holder_state = str(largest.get("STALPHCR") or "").strip()
        # (the holding company's state, or the bank's if it has none; a holding company abroad has none of ours)
        self.state = holder_state if self.holder and holder_state in STATES else str(largest.get("STALP") or "")
        self.foreign = bool(self.holder) and holder_state not in STATES
        self.city = str(largest.get("CITY") or "")
        self.certs = [int(r["CERT"]) for r in self.reports]
        self.report_date = lisp_fdic.report_date(str(largest["REPDTE"])).date
        self.amounts = {field: THOUSAND * sum(r.get(field) or 0 for r in self.reports) for field in SUMMED_FIELDS}
        self.year_amounts = {field: THOUSAND * sum(r[FOUR_QUARTERS][field] for r in self.reports) for field in INCOME_FIELDS}
        self.ticker = self.exchange = None
        self.filer = None                   # the SEC's Filer of its ticker, if it has one
        rssd = str(largest.get("RSSDHCR") or "").strip()
        self.rssd = int(rssd) if self.holder and rssd.isdigit() else None       # the Fed's number of the holding company
        self.fed = None                     # its lisp_fed_holding.HoldingCompany, if the Fed's reports have it
        self.house_prices = None            # its lisp_house_prices.BankPrices, if the house price database is there
        self.delinquency = None             # its lisp_mortgage_delinquency.BankDelinquency, if the CFPB's figures are there

    def amount(self, field):
        return self.amounts[field]

    @property
    def assets(self):
        return self.amount("ASSET")

    def annual(self, field):
        """An income field over the last four quarters."""
        return self.year_amounts[field]

    @property
    def tangible_equity(self):
        return self.amount("EQ") - self.amount("INTAN")

    def house_price_change(self, years):
        """The change (percent) over this many years of house prices where its branches are, or None if not known."""
        return None if self.house_prices is None else self.house_prices.changes[years]

    def measures(self):
        """The measures of soundness and earnings, as fractions (None where they can't be worked out)."""
        loans_and_foreclosed = self.amount("LNLSGR") + self.amount("ORE")
        commercial_real_estate = (self.amount("LNRECONS") + self.amount("LNREMULT") + self.amount("LNRENROT")
                                  + self.amount("LNCOMRE"))
        return {
            "return-on-assets": ratio(self.annual("NETINC"), self.assets),
            "return-on-tangible-equity": ratio(self.annual("NETINC"), self.tangible_equity),
            "tangible-equity-ratio": ratio(self.tangible_equity, self.assets - self.amount("INTAN")),
            "nonperforming": ratio(self.amount("NCLNLS") + self.amount("ORE"), loans_and_foreclosed),
            "reserves-to-noncurrent": ratio(self.amount("LNATRES"), self.amount("NCLNLS")),
            "net-charge-offs": ratio(self.annual("NTLNLS"), self.amount("LNLSGR")),
            "cre-to-capital": ratio(commercial_real_estate, self.amount("RBC")),
            "construction-to-capital": ratio(self.amount("LNRECONS"), self.amount("RBC")),
            "uninsured": ratio(self.amount("DEPUNINS"), self.amount("DEP")),
            "brokered": ratio(self.amount("BRO"), self.amount("DEP")),
            "loans-to-deposits": ratio(self.amount("LNLSGR"), self.amount("DEP")),
            "efficiency": ratio(self.annual("NONIX"), self.annual("NIM") + self.annual("NONII")),
        }

    def warnings(self):
        """The names of the warning signs this holding company's banks show (see the module's docstring)."""
        m = self.measures()

        def past(key, guide):
            return m[key] is not None and m[key] > guide

        signs = [("CRE", past("cre-to-capital", CRE_GUIDE)),
                 ("construction", past("construction-to-capital", CONSTRUCTION_GUIDE)),
                 ("reserves", self.amount("NCLNLS") > self.amount("LNATRES")),
                 ("nonperforming", past("nonperforming", NONPERFORMING_GUIDE)),
                 ("uninsured", past("uninsured", UNINSURED_GUIDE)),
                 ("brokered", past("brokered", BROKERED_GUIDE)),
                 ("loans/deposits", past("loans-to-deposits", LOANS_TO_DEPOSITS_GUIDE)),
                 ("thin capital", m["tangible-equity-ratio"] is not None
                  and m["tangible-equity-ratio"] < TANGIBLE_EQUITY_GUIDE),
                 ("losing money", self.annual("NETINC") < 0),
                 ("house prices", self.house_price_change(1) is not None and self.house_price_change(1) < HOUSE_PRICE_GUIDE)]
        return [name for name, shown in signs if shown]


def bank_groups(reports):
    """The Call Reports put together by holding company (a bank without one is a group of its own)."""
    by_holder = {}
    for report in reports:
        holder = str(report.get("RSSDHCR") or "").strip()
        key = ("holder", holder) if holder and holder != "0" else ("bank", report["CERT"])
        by_holder.setdefault(key, []).append(report)
    return [BankGroup(group) for group in by_holder.values()]


def latest_call_reports(credentials_path, who):
    """Every bank's latest Call Report: a list of dicts of CALL_REPORT_FIELDS, each with its income over the last four
    quarters as well, under FOUR_QUARTERS."""
    newest = lisp_fdic.fdic_records(credentials_path, "financials",
                                    {"fields": "REPDTE", "sort_by": "REPDTE", "sort_order": "DESC", "limit": 1}, who)
    if not newest:
        raise LispError("%s: the FDIC sent no Call Reports" % who)
    date = str(newest[0]["REPDTE"])                            # (YYYYMMDD)

    def reports_of(date, fields):
        return lisp_fdic.fdic_records(credentials_path, "financials",
                                      {"filters": "REPDTE:%s" % date, "fields": ",".join(fields)}, who)

    def income_by_bank(date):
        return {report["CERT"]: report for report in reports_of(date, ["CERT", "REPDTE"] + INCOME_FIELDS)}

    reports = reports_of(date, CALL_REPORT_FIELDS)
    a_year_before = int(date[:4]) - 1
    last_year = income_by_bank("%d1231" % a_year_before)
    year_before = income_by_bank("%d%s" % (a_year_before, date[4:]))
    for report in reports:
        report[FOUR_QUARTERS] = four_quarters_income(report, last_year.get(report["CERT"]), year_before.get(report["CERT"]))
    return reports


# ---------------------------------------------------------------------------
# The SEC: tickers, and holding companies' book values
# ---------------------------------------------------------------------------

def frame(credentials_path, concept, date, who):
    """The SEC's values of one concept for every company, at the end of the calendar quarter of date (lisp_sec.frame)."""
    taxonomy, name, unit = concept
    quarter = (date.month - 1) // MONTHS_PER_QUARTER + 1
    return lisp_sec.frame(credentials_path, name, "CY%dQ%dI" % (date.year, quarter), who, unit, taxonomy)


class Filer:
    """What the SEC has for a company with a ticker: its CIK (None for a company named some other way, such as by
    Schwab), name, ticker, exchange, state (from the SEC's loc, such as "US-PA"), total assets, tangible book value
    for common stock, and shares (None for those it hasn't, for the quarter)."""

    def __init__(self, cik, name, ticker, exchange="", state=None, assets=None, book=None, shares=None):
        self.cik, self.name, self.ticker, self.exchange = cik, name, ticker, exchange
        self.state, self.assets, self.book, self.shares = state, assets, book, shares


def sec_filers(credentials_path, date, who):
    """The SEC's companies with tickers, with what its financial data has for each at the end of date's quarter: a
    list of Filer. The tangible book value is stockholders' equity less goodwill, other intangible assets, and
    preferred stock."""
    answer = lisp_sec.sec_download(lisp_sec.TICKERS_EXCHANGE_URL, credentials_path, who)
    listed = [dict(zip(answer["fields"], row)) for row in answer["data"]]
    assets = frame(credentials_path, ASSETS_CONCEPT, date, who)
    equity = frame(credentials_path, EQUITY_CONCEPT, date, who)
    subtracted = [frame(credentials_path, concept, date, who) for concept in SUBTRACTED_CONCEPTS]
    shares = frame(credentials_path, SHARES_CONCEPT, date, who)
    filers = []
    for row in listed:
        cik = int(row["cik"])
        record = equity.get(cik) or assets.get(cik) or {}
        location = str(record.get("loc") or "")
        book = None
        if cik in equity:
            book = equity[cik]["val"] - sum(values[cik]["val"] for values in subtracted if cik in values)
        filers.append(Filer(cik, str(row["name"]), str(row["ticker"]), row.get("exchange") or "",
                            location[len("US-"):] if location.startswith("US-") else None,
                            assets[cik]["val"] if cik in assets else None, book,
                            shares[cik]["val"] if cik in shares else None))
    return filers


def matching_name(name):
    """The name_key of a company's name, without the words that say it is a mutual holding company -- the stock that
    trades is the middle company's (Lake Shore Bancorp), not the MHC's (Lake Shore MHC) -- and without a state at
    the end, as the SEC writes some (BROADWAY FINANCIAL CORP DE, California BanCorp \\ CA)."""
    words = [w for w in re.findall(r"[A-Z0-9&.]+", str(name).upper()) if w not in ("MHC", "M.H.C.")]
    if len(words) > 2 and words[-1] in STATES:
        words = words[:-1]
    return lisp_fdic.name_key(" ".join(words))


def plain_ticker(ticker):
    """Whether a ticker is a common stock's, as far as its spelling tells: not a preferred stock's (BANC-PA) or a
    warrant's (with a dash or a dot followed by letters)."""
    return "-" not in ticker and "." not in ticker


def near_in_size(filer_assets, group_assets, tolerance):
    """Whether a holding company's assets (from the SEC) and its banks' (from the FDIC) are near enough to be the same
    company's: within the tolerance either way (1.3: one is less than 1.3 times the other)."""
    return bool(filer_assets) and bool(group_assets) and 1 / tolerance < filer_assets / group_assets < tolerance


def give_ticker(group, filer):
    """Give the group the filer's ticker, unless it has a common stock's already."""
    if group.ticker is None or (plain_ticker(filer.ticker) and not plain_ticker(group.ticker)):
        group.ticker, group.exchange, group.filer = filer.ticker, filer.exchange, filer


def match_by_name(groups, filers):
    """Give each group the ticker of the filer whose name is the group's (see matching_name). Where the SEC has the
    filer's assets, the group's must be near them (NAME_MATCH_SIZE), and of two groups with the name, the one in the
    filer's state is taken; without them, the group must be the only one of the name (in the filer's state, if it has
    one)."""
    groups_by_key = {}
    for group in groups:
        groups_by_key.setdefault(matching_name(group.name), []).append(group)
    for filer in filers:
        candidates = groups_by_key.get(matching_name(filer.name), [])
        if filer.assets:
            candidates = [g for g in candidates if near_in_size(filer.assets, g.assets, NAME_MATCH_SIZE)]
        if len(candidates) > 1 or (not filer.assets and filer.state):
            candidates = [g for g in candidates if g.state == filer.state]
        if len(candidates) == 1:
            give_ticker(candidates[0], filer)


def comparable_word(word):
    """A word of a company's name, written one way."""
    word = SCHWAB_WORDS.get(word, word)
    return lisp_fdic.SAME_WORDS.get(word, word)


def name_words(name):
    """The words of a company's name that tell it apart, in order: each as (as written, written one way)."""
    words = re.findall(r"[A-Z0-9]+", str(name).upper().replace("&", " AND "))
    return [(w, comparable_word(w)) for w in words if comparable_word(w) not in lisp_fdic.EMPTY_WORDS]


def schwab_name_is(schwab_name, name):
    """Whether a name as Schwab gives it is this company's. Schwab cuts names off after SCHWAB_NAME_LENGTH characters, so
    the last word of a name that long may be only the start of one ("FIRST BANKERS TRUSTS" for Trustshares, "MADISON CNTY
    FINL IN" for ... Financial Inc), and the company's name may have more words after it."""
    cut_off = len(schwab_name) >= SCHWAB_NAME_LENGTH
    theirs = re.findall(r"[A-Z0-9]+", schwab_name.upper().replace("&", " AND "))
    part = theirs.pop() if cut_off and theirs else None
    full = [comparable_word(w) for w in theirs if comparable_word(w) not in lisp_fdic.EMPTY_WORDS]
    words = name_words(name)
    if len(full) < 1 or [one_way for _, one_way in words[:len(full)]] != full:
        return False
    rest = words[len(full):]
    if part is None:
        return not rest
    if rest:
        return rest[0][0].startswith(part) or rest[0][1].startswith(part)
    return any(empty.startswith(part) for empty in lisp_fdic.EMPTY_WORDS)       # (the cut-off word was Inc or Corp)


def groups_named_by_schwab(groups, schwab_name):
    """The groups of banks whose holding company (or bank) Schwab's name is."""
    return [group for group in groups if schwab_name_is(schwab_name, group.name)]


def match_by_schwab_name(groups, filers):
    """Give the groups without a ticker that of the filer whose name, as Schwab cuts it off, is only theirs."""
    for filer in filers:
        candidates = groups_named_by_schwab([g for g in groups if g.ticker is None], filer.name)
        if len(candidates) == 1:
            give_ticker(candidates[0], filer)


def match_by_size(groups, filers):
    """Give a group without a ticker that of a bank's filer without one (filers are banks' stocks only) whose
    holding company has very nearly the group's assets (SIZE_MATCH_SIZE) and is in its state, when just one group is
    that near: for a company whose name is not its holding company's at the FDIC (a mid-tier company that an MHC
    holds, or one that has changed its name)."""
    matched = {id(g.filer) for g in groups if g.ticker}
    loose = [g for g in groups if g.ticker is None]
    for filer in filers:
        if id(filer) in matched or not filer.assets or not filer.state:
            continue
        candidates = [g for g in loose if g.state == filer.state and near_in_size(filer.assets, g.assets, SIZE_MATCH_SIZE)]
        if len(candidates) == 1:
            give_ticker(candidates[0], filer)
            loose.remove(candidates[0])


# ---------------------------------------------------------------------------
# Prices
# ---------------------------------------------------------------------------

class Quote:
    """A stock's price, from Schwab or the database: the price, bid, ask, shares outstanding, and average shares
    traded a day (None for those not known)."""

    def __init__(self, price, bid=None, ask=None, shares=None, volume=None, description="", source=""):
        self.price, self.bid, self.ask, self.shares, self.volume = price, bid, ask, shares, volume
        self.description, self.source = description, source


def positive(value):
    """value if it is a number above 0, or else None (Schwab gives 0 or -999 when it has none)."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


def schwab_quotes(credentials_path, tickers, who):
    """Schwab's quotes for the tickers: {ticker: Quote}, for those Schwab knows."""
    quotes = {}
    for start in range(0, len(tickers), QUOTES_AT_ONCE):
        asked = tickers[start:start + QUOTES_AT_ONCE]
        answer = lisp_schwab.api_get(credentials_path, "/marketdata/v1/quotes", who,
                                     {"symbols": ",".join(lisp_schwab.market_data_symbol(t) for t in asked),
                                      "fields": "quote,reference,fundamental"}) or {}
        for ticker in asked:
            found = answer.get(lisp_schwab.market_data_symbol(ticker)) or {}
            quote, fundamental = found.get("quote") or {}, found.get("fundamental") or {}
            price = positive(quote.get("lastPrice")) or positive(quote.get("mark")) or positive(quote.get("closePrice"))
            if price:
                live = lisp_schwab.quoted_in_market_hours(quote)
                quotes[ticker] = Quote(price, positive(quote.get("bidPrice")) if live else None,
                                       positive(quote.get("askPrice")) if live else None,
                                       positive(fundamental.get("sharesOutstanding")),
                                       positive(fundamental.get("avg10DaysVolume")),
                                       str((found.get("reference") or {}).get("description") or ""), "Schwab")
    return quotes


def database_quotes(database, who):
    """The last price of each stock in the database's stock_returns, and its industry: ({ticker: Quote}, {ticker:
    industry}). Empty if there is no database."""
    if database is None:
        return {}, {}
    industries, returns = lisp_financial_peers.read_tables(database, who)
    quotes = {}
    for ticker, market_cap, price, _price_date, _dividend in returns:
        if positive(price):
            shares = market_cap / price if positive(market_cap) else None
            quotes[str(ticker)] = Quote(price, shares=shares, source="database")
    return quotes, {str(ticker): str(industry) for ticker, industry in industries}


# ---------------------------------------------------------------------------
# small-bank-screen
# ---------------------------------------------------------------------------

SCREEN_COLUMNS = ["ticker", "name", "state", "assets ($M)", "market cap ($M)", "price", "price/tangible book",
                  "price/earnings", "return on assets %", "return on tangible equity %", "tangible equity/assets %",
                  "nonperforming %", "reserves/noncurrent %", "net charge-offs %", "CRE/capital %",
                  "construction/capital %", "uninsured deposits %", "brokered deposits %", "loans/deposits %",
                  "efficiency %", "house prices 1yr %", "house prices 2yr %", "house prices 3yr %", "house price forecast %", "house prices weighted by",
                  "mortgages 30-89 days late %", "mortgages 90+ days late %", "mortgages 90+ change 1yr", "warnings", "warning signs", "book from", "SEC", "dollar volume a day", "spread %",
                  "price from", "exchange", "report date", "certs"]


def screen_row(group, quote):
    """A row of the screen for one group, with its quote (or None)."""
    m = group.measures()
    filer = group.filer
    earnings, return_on_tangible = group.annual("NETINC"), m["return-on-tangible-equity"]
    if filer is not None and filer.book is not None:
        book, book_from = filer.book, "SEC holding company"
    else:
        book, book_from = group.tangible_equity, "FDIC banks"
        if group.fed is not None:           # (the holding company's own earnings and book, from its reports to the Fed)
            equity = group.fed.latest_equity(group.report_date)
            if equity is not None:
                book, book_from = equity[0] - equity[1] - group.amount("INTAN"), "Fed holding company"
            four_quarters = group.fed.four_quarters(group.report_date)
            if four_quarters is not None:
                earnings = four_quarters[0]
            return_on_tangible = ratio(earnings, book)
    market_cap = price_to_book = price_to_earnings = dollar_volume = spread = None
    if quote is not None:
        shares = quote.shares or (filer.shares if filer is not None else None)
        if shares:
            market_cap = quote.price * shares
            price_to_book = round(market_cap / book, 3) if book > 0 else None
            price_to_earnings = round(market_cap / earnings, 2) if earnings > 0 else None
        if quote.volume:
            dollar_volume = round(quote.volume * quote.price)
        if quote.bid and quote.ask:
            spread = percent((quote.ask - quote.bid) / ((quote.ask + quote.bid) / 2))
    signs = group.warnings()
    return (group.ticker or "", group.name, group.state, round(group.assets / MILLION, 1),
            None if market_cap is None else round(market_cap / MILLION, 1), None if quote is None else quote.price,
            price_to_book, price_to_earnings, percent(m["return-on-assets"]), percent(return_on_tangible),
            percent(m["tangible-equity-ratio"]), percent(m["nonperforming"]), percent(m["reserves-to-noncurrent"]),
            percent(m["net-charge-offs"]), percent(m["cre-to-capital"]), percent(m["construction-to-capital"]),
            percent(m["uninsured"]), percent(m["brokered"]), percent(m["loans-to-deposits"]), percent(m["efficiency"]),
            lisp_house_prices.rounded(group.house_price_change(1)), lisp_house_prices.rounded(group.house_price_change(2)),
            lisp_house_prices.rounded(group.house_price_change(3)),
            None if group.house_prices is None else lisp_house_prices.rounded(group.house_prices.forecast),
            "" if group.house_prices is None else group.house_prices.source,
            *mortgage_delinquency_cells(group.delinquency),
            len(signs), ", ".join(signs), book_from, 1 if filer is not None and filer.cik is not None else 0,
            dollar_volume, spread,
            "" if quote is None else quote.source, group.exchange or "", group.report_date.isoformat(),
            " ".join(str(c) for c in group.certs))


def mortgage_delinquency_cells(delinquency):
    """The screen's cells of mortgage delinquency where a group lends (a BankDelinquency, or None): 30-89 and 90+ days late, and the 90+ change."""
    if delinquency is None:
        return None, None, None
    return (lisp_house_prices.rounded(delinquency.late_30), lisp_house_prices.rounded(delinquency.late_90),
            lisp_house_prices.rounded(delinquency.change_90))


def chosen_states(value):
    """The :states option: a list of two-letter states, or one; None for all."""
    if value is None or value is NIL:
        return None
    states = pairs_to_list(value) if isinstance(value, Pair) else [value]
    return {str(s).strip().upper() for s in states}


def in_size(group, least, most, states):
    """Whether a group's assets are from least to most dollars, and it is in one of the states (None: any)."""
    return least <= group.assets <= most and (states is None or group.state in states)


def database_ticker(ticker):
    """A ticker as the database writes it (BRK.B), from the SEC's (BRK-B)."""
    return ticker.replace("-", ".")


def match_tickers(groups, filers, bank_tickers, others=()):
    """Give the groups (every bank's, not only those to be shown: a name is matched to the right one only if the
    others are there too) their tickers: by name, then the banks' (bank_tickers, as the database writes them) by size
    and state, and then the others (Filers named by Schwab, of banks the SEC doesn't list) by name."""
    domestic = [g for g in groups if not g.foreign]       # (a bank owned abroad isn't its owner's stock)
    match_by_name(domestic, filers)
    match_by_size(domestic, [f for f in filers if database_ticker(f.ticker) in bank_tickers])
    match_by_name([g for g in domestic if g.ticker is None], list(others))
    match_by_schwab_name(domestic, others)


def screen_rows(groups, quotes, all_groups=False):
    """The screen's rows for the groups (with their tickers matched), with {ticker: Quote}: cheapest first by price
    to tangible book (those with none last, largest first). Those without a ticker only if all_groups."""
    rows = [screen_row(group, quotes.get(group.ticker) if group.ticker else None)
            for group in groups if group.ticker is not None or all_groups]
    price_to_book = SCREEN_COLUMNS.index("price/tangible book")
    assets = SCREEN_COLUMNS.index("assets ($M)")
    rows.sort(key=lambda row: (row[price_to_book] is None, row[price_to_book] or 0, -row[assets]))
    return rows


def banks_with_tickers(credentials_path, database_given, use_schwab, who):
    """Every bank's group (BankGroup) with its ticker where one is found, and the quotes: (groups, {ticker: Quote}).
    The quotes are the database's last prices, and Schwab's if use_schwab and Schwab answers."""
    groups = bank_groups(latest_call_reports(credentials_path, who))
    filers = sec_filers(credentials_path, groups[0].report_date, who)
    database = lisp_financial_peers.locate_database(database_given, credentials_path)
    quotes, industries = database_quotes(database, who)
    bank_tickers = {t for t, industry in industries.items() if industry in BANK_INDUSTRIES}
    match_tickers(groups, filers, bank_tickers)
    if use_schwab:
        listed = {database_ticker(f.ticker) for f in filers}
        unlisted = sorted(bank_tickers - listed)        # (banks that stopped filing with the SEC: named by Schwab)
        wanted = sorted({g.ticker for g in groups if g.ticker} | set(unlisted))
        try:
            quotes.update(schwab_quotes(credentials_path, wanted, who))
        except LispError as problem:
            print("%s: no quotes from Schwab, so the database's last prices are used. (%s)"
                  % (who, str(problem).split(" -- ")[-1]))
        others = [Filer(None, quotes[t].description, t) for t in unlisted if t in quotes and quotes[t].description]
        unmatched = [g for g in groups if g.ticker is None and not g.foreign]
        match_by_name(unmatched, others)
        match_by_schwab_name(unmatched, others)
    return groups, quotes


def give_local_figures(credentials_path, groups, house_database, who):
    """Give each group shown (those with tickers) the house prices (lisp_house_prices.BankPrices) and the mortgage delinquency
    (lisp_mortgage_delinquency.BankDelinquency) where it lends or has its branches, from the house price database, the CFPB's
    figures, HMDA, and the FDIC's Summary of Deposits. What can't be read is left out, and a note says so."""
    try:
        prices = lisp_house_prices.CountyPrices(lisp_house_prices.housing_database(credentials_path, who, house_database), who)
    except LispError as problem:
        print("%s: no house prices. (%s)" % (who, problem))
        prices = None
    try:
        late = lisp_mortgage_delinquency.delinquency(who)
    except LispError as problem:
        print("%s: no mortgage delinquency. (%s)" % (who, problem))
        late = None
    if prices is None and late is None:
        return
    try:
        locations = lisp_house_prices.BankLocations(credentials_path, None, who)
    except LispError as problem:
        print("%s: where the banks lend isn't known, so no house prices or mortgage delinquency. (%s)" % (who, problem))
        return
    shown = [group for group in groups if group.ticker]        # (only those shown: each is a download)
    locations.download([group.certs for group in shown])
    for group in shown:
        lending = locations.lending(group.certs)
        if prices is not None:
            group.house_prices = lisp_house_prices.BankPrices(lending, prices)
        if late is not None:
            group.delinquency = lisp_mortgage_delinquency.BankDelinquency(lending, late)


def small_bank_screen(credentials_path, *options):
    """(small-bank-screen creds [:most-assets 2e9 :least-assets 0 :states '("PA") :all #f :quotes #t :database path])
    -- the holding companies of small banks whose stock trades, beside the measures of their banks' soundness from
    the FDIC's latest Call Reports, cheapest first by price to tangible book: a table of ticker, name, state, assets
    and market cap ($ millions), price, price/tangible book, price/earnings, return on assets and on tangible equity,
    tangible equity/assets, nonperforming loans, reserves/noncurrent loans, net charge-offs, commercial real estate
    and construction loans as a percent of capital, uninsured and brokered deposits, loans/deposits, the efficiency
    ratio (percents), what house prices where it lends (or has branches) have done over 1, 2 and 3 years and are forecast
    to do in the next (percents, weighted by deposits; see bank-house-prices), the percent of all mortgages there 30-89 and 90+ days late in the
    CFPB's latest month and the change in the 90+ percent over the year before (points, weighted the same way; see bank-mortgage-delinquency),
    the number of warning signs and their names, where the book value is from, SEC (1 if the company
    files with the SEC, so that compare-companies and three-statement-model can read its statements; 0 for a bank
    that reports only to the FDIC, found by the name Schwab gives it), the dollars traded
    a day and the bid-ask spread (from Schwab), and the FDIC certificate numbers of the banks. :most-assets and
    :least-assets are the holding company's banks' assets in dollars; :states a state or list of them; :all #t keeps
    those with no ticker too. :quotes #f uses only the database's last prices (no Schwab). :database is the database
    (the one on Cloudflare, unless you give another) whose ticker_industry and stock_returns are used.
    :house-database is a house price database of your own, in place of the one on Cloudflare."""
    who = "small-bank-screen"
    given = keyword_options(options, ("most-assets", "least-assets", "states", "all", "quotes", "database",
                                      "house-database"), who)
    most = float(given.get("most-assets", DEFAULT_MOST_ASSETS))
    least = float(given.get("least-assets", 0))
    states = chosen_states(given.get("states"))
    groups, quotes = banks_with_tickers(credentials_path, given.get("database"),
                                        given.get("quotes", True) not in (False, NIL), who)
    chosen = [g for g in groups if in_size(g, least, most, states)]
    holding_companies = lisp_fed_holding.holding_companies(credentials_path, who)
    for group in chosen:
        group.fed = holding_companies.get(group.rssd)
    give_local_figures(credentials_path, chosen, given.get("house-database"), who)
    return table_from_tuples(screen_rows(chosen, quotes, given.get("all") not in (None, False, NIL)), SCREEN_COLUMNS)


# ---------------------------------------------------------------------------
# mutual-banks
# ---------------------------------------------------------------------------

MUTUAL_COLUMNS = ["name", "city", "state", "kind", "assets ($M)", "deposits ($M)", "tangible equity/assets %",
                  "return on assets %", "nonperforming %", "holding company", "ticker", "cert"]
MUTUAL_HOLDING_WORDS = ("MHC", "M.H.C.", "MUTUAL HOLDING")


def mutual_kind(report, mutual_certs):
    """"mutual" for a bank with no stockholders, "MHC" for one held by a mutual holding company, or None."""
    holder = str(report.get("NAMEHCR") or "").upper()
    if any(word in holder for word in MUTUAL_HOLDING_WORDS):
        return "MHC"
    if int(report["CERT"]) in mutual_certs:
        return "mutual"
    return None


def mutual_rows(groups, mutual_certs, least, states):
    """The rows of mutual-banks: a row per mutual bank, or bank held by an MHC, largest first. groups are every bank's
    BankGroup, with tickers matched, to find the ticker of a bank's holding company."""
    rows = []
    for group in groups:
        for report in group.reports:
            kind = mutual_kind(report, mutual_certs)
            if kind is None:
                continue
            bank = BankGroup([report])
            if not in_size(bank, least, float("inf"), states):
                continue
            m = bank.measures()
            rows.append((str(report["NAME"]), bank.city, bank.state, kind, round(bank.assets / MILLION, 1),
                         round(bank.amount("DEP") / MILLION, 1), percent(m["tangible-equity-ratio"]),
                         percent(m["return-on-assets"]), percent(m["nonperforming"]), bank.holder,
                         group.ticker or "", bank.certs[0]))
    assets = MUTUAL_COLUMNS.index("assets ($M)")
    rows.sort(key=lambda row: -row[assets])
    return rows


def mutual_banks(credentials_path, *options):
    """(mutual-banks creds [:least-assets 0 :states '("MA")]) -- the banks with no stockholders (owned, in effect, by
    their depositors) and those held by a mutual holding company, which may have sold some of the bank's stock: a
    table of name, city, state, kind ("mutual" or "MHC"), assets and deposits ($ millions), tangible equity/assets,
    return on assets, nonperforming loans (percents), the holding company, a ticker if one is found (the bank has
    sold stock already), and the FDIC certificate number, largest first. A mutual that converts to stock sells it
    first to its depositors."""
    who = "mutual-banks"
    given = keyword_options(options, ("least-assets", "states"), who)
    least = float(given.get("least-assets", 0))
    states = chosen_states(given.get("states"))
    groups, _ = banks_with_tickers(credentials_path, None, False, who)
    mutuals = lisp_fdic.fdic_records(credentials_path, "institutions",
                                     {"filters": "ACTIVE:1 AND MUTUAL:1", "fields": "CERT"}, who)
    return table_from_tuples(mutual_rows(groups, {int(r["CERT"]) for r in mutuals}, least, states), MUTUAL_COLUMNS)


BUILTINS = {
    "small-bank-screen": small_bank_screen,
    "mutual-banks": mutual_banks,
}
