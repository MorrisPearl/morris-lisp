"""Small banks whose stock trades, for the Lisp interpreter: the FDIC's Call Reports put beside the stocks' prices, to
find banks that are cheap for how sound they are.

  (small-bank-screen creds [:most-assets 2e9 :least-assets 0 :states '("PA" "OH") :all #f :quotes #t :to-buy 1e5 :grace-days 1
                                 :expert-market #f :database path])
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
     industries "Bank", "Bank (Regional)", and "Thrift" in the database's table ticker_industry, and the banks that
     Financial Modeling Prep (FMP) lists as trading over the counter, that the SEC doesn't list (banks that don't file
     with the SEC), by the names FMP and Schwab give them, and the state FMP gives. A name that two holding companies
     share, in the same state, isn't used.
  3. Tangible book value: the holding company's, from the SEC's financial data (stockholders' equity less goodwill,
     other intangible assets, and preferred stock), for the same quarter, if the company files with the SEC (its banks' goodwill and
     other intangible assets, from their Call Reports, where the SEC's data for the quarter hasn't the company's: see SecBook); or else
     the holding company's from its reports to the Federal Reserve (lisp_fed_holding.py); or else the banks' own, from
     the Call Reports (equity less intangible assets). A holding company that has borrowed has less than its banks have:
     the column "book from" says which was used. Its earnings are less than its banks' too, by the interest on what it
     borrowed and its own costs, so they are from the Fed's reports where those are of the company whose stock trades,
     and "earnings from" says so (see BankGroup.fed_figures).
  4. A price and the number of shares: from Schwab (with :quotes #t, the default, if you are signed in: (schwab-login
     creds)), which also gives the average volume and, while the market is open, the bid and ask; or else the last price in the database
     of market history (the one on Cloudflare, unless :database gives another) and the shares the SEC has, or else FMP's
     price and market value. The number of shares of a stock that hardly trades is sometimes wrong at Schwab or at FMP, and
     a bank with too few shares looks cheap: where their market values are far apart, "market cap check" says so. A bank may
     have two classes of shares (Bank of Utica has 50,000 that vote, BKUT, and 200,000 that don't, BKUTK). FMP counts only the
     one; Schwab's number of shares does too, but its market value is of both, and is used where it comes to many more
     shares (see all_shares). The check says so too where the price/earnings is under 2, which is more likely shares
     that nobody counted than a bargain. And its price may be an old one: "last trade" is the day of it, and "recent price"
     is 1 if Schwab has a trade today or on the trading day before, 0 if its last trade is older, and empty if the price isn't Schwab's.

A bank's bonds that it means to hold to maturity are in its books at what they cost, not at what they would sell for. When
interest rates have risen since it bought them, the difference is a loss that its book value doesn't show. The column "bond
losses/tangible book %" is that loss, less the tax it would save, and "price/book after bond losses" is the price to what is
left. (The losses on its other bonds, those available for sale, are taken out of its equity already.)

Three columns say more of what the bank is worth, and whether its stock can be bought:

  "deposit cost %": the interest it paid on its deposits over the last four quarters, over the average of its deposits now and a
      year before. Cheap deposits that stay are most of what a small bank is worth to a buyer.
  "tangible book growth 1yr %": how much tangible book value grew in a year -- a share's, if the SEC has the company's shares at
      both ends of the year ("book growth from" is then "per share, SEC"), allowing for the splits that the database lists. A split it
      doesn't list looks like a fall by half, so where the shares and a share's book value moved far in opposite directions
      (SHARES_CHANGE_AT_MOST), and for a bank that doesn't file with the SEC, it is the growth of the whole book value ("all shares, ..."),
      which is more than a share's if the company sold shares in the year, and less if it bought some back.
  "days to buy": how many days it would take to buy :to-buy dollars of the stock (100,000 unless you say) by buying a fifth of what
      trades (SHARE_OF_VOLUME). It goes by a year's average volume: in ten days a stock like these may trade once, or not at all.

"OTC tier" is the tier of OTC Markets that the stock is in, from Schwab (lisp_schwab.otc_tier). The brokers' quotes for a stock in the "Expert Market"
aren't shown to the public, mostly because the company doesn't publish what SEC Rule 15c2-11 asks for, and many brokers won't take an order to buy it. So a
bank there may look cheap only because its price is of a trade long ago; :expert-market #f leaves those banks out.

A stock that hasn't traded lately has no price worth comparing with its book value, so it is left out: one is kept if it traded today or on the
trading day before, by the day of its last trade at Schwab. :grace-days is how many trading days before today are allowed: 1 unless you say, 0 for
today only, and #f to keep every stock, however long ago it traded. A line says how many were left out. (On a weekend or a holiday, the last
trading day counts as today.) Where the price isn't Schwab's, the day of the last trade isn't known, and the stock is kept.

The table has a row for each holding company with a ticker (with :all #t, for every one, ticker or not), cheapest
first by price to tangible book. Its measures of soundness are those the regulators watch (lisp_financial_credit.py's
WARNING_SIGNS), and "warnings" counts those past the regulators' guide or a rule of thumb:

  CRE: commercial real estate more than 300% of total risk-based capital (the concentration guidance's measure:
       construction, multifamily, nonfarm nonresidential not occupied by its owner, and loans for real estate not
       secured by it). Nearly half of all banks don't report that capital, under the simpler rule for community banks:
       theirs is tier 1 capital and the allowance for loan losses, as examiners have it (lisp_fdic.risk_based_capital)
  construction: construction and land loans more than 100% of total risk-based capital
  reserves: an allowance for credit losses less than the loans that are noncurrent
  nonperforming: noncurrent loans and foreclosed real estate more than 3% of loans and foreclosed real estate
  uninsured: uninsured deposits more than half of all deposits
  brokered: brokered deposits more than 10% of deposits
  loans/deposits: more loans than deposits
  thin capital: tangible equity less than 7% of tangible assets
  bond losses: losses on bonds held to maturity, after tax, more than 10% of tangible book value (our rule of thumb)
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

import datetime
import re

import lisp_company_screen
import lisp_fdic
import lisp_fed_holding
import lisp_financial_peers
import lisp_fmp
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

# What FMP is asked for the bank stocks that trade over the counter, and how long its answer about where one is is kept
FMP_BANKS = {"exchange": "OTC", "industry": "Banks - Regional", "country": "US", "isActivelyTrading": "true", "limit": 5000}
ADDRESS_CACHE_HOURS = 24 * 30
MARKET_CAPS_AGREE = 1.25                # Schwab's market value and FMP's within this factor of each other agree
ANOTHER_CLASS = 1.1                     # Schwab's market value is of this many times its number of shares, or more, if there is another class
LEAST_PRICE_TO_EARNINGS = 2             # a price/earnings under this is more likely a wrong number of shares than a bargain
FED_BOOK_AGREES = 1.25                  # the Fed's and the SEC's book values within this factor are of the same company
DEFAULT_TO_BUY = 1e5                    # "days to buy" is for this many dollars of the stock, unless :to-buy gives another amount,
SHARE_OF_VOLUME = 0.2                   # buying this part of what trades in a day: more would move the price
SHARES_CHANGE_AT_MOST = 1.25            # shares up by more than this factor while a share's book value fell as much: a split

# The FDIC's fields that are used, from each bank's latest Call Report (amounts in thousands of dollars).
IDENTIFYING_FIELDS = ["CERT", "NAME", "CITY", "STALP", "NAMEHCR", "RSSDHCR", "STALPHCR", "REPDTE"]
SUMMED_FIELDS = [
    "ASSET", "EQ", "INTAN",                    # total assets, equity capital, intangible assets (goodwill too),
    "INTANGW", "INTANMSR",                     # and those of them that are goodwill, and rights to service mortgages
    "LNLSGR", "LNATRES", "NCLNLS", "ORE",      # loans, their allowance, noncurrent loans, foreclosed real estate
    "NTLNLS", "NETINC", "NIM", "NONII", "NONIX",   # for the year to date: net charge-offs, net income, net interest
                                               # income, noninterest income and expense
    "EDEP",                                    # and interest paid on deposits
    "DEP", "DEPUNINS", "BRO",                  # deposits, uninsured deposits (estimated), brokered deposits
    "RBC",                                     # total risk-based capital (see lisp_fdic.risk_based_capital)
    "LNRECONS", "LNREMULT", "LNRENROT", "LNCOMRE",  # the commercial real estate of the concentration guidance
]
BONDS_COST, BONDS_VALUE = "SCHA", "SCHF"     # bonds held to maturity: what they cost, and what they would sell for
TIER_1_CAPITAL = "RBCT1"
CALL_REPORT_FIELDS = IDENTIFYING_FIELDS + SUMMED_FIELDS + [BONDS_COST, BONDS_VALUE, TIER_1_CAPITAL]
INCOME_FIELDS = ["NTLNLS", "NETINC", "NIM", "NONII", "NONIX", "EDEP"]      # those for the year to date
YEAR_BEFORE_FIELDS = ["EQ", "INTAN", "INTANGW", "INTANMSR", "DEP"]     # those compared with a year before
FOUR_QUARTERS = "four quarters"         # (where a report keeps its income fields' amounts over the last four quarters,
YEAR_BEFORE = "year before"             # and the bank's report of a year before, or None if it made none)

STATES = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY",
          "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH",
          "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "PR"}

# The industries of the database's table ticker_industry whose stocks are banks.
BANK_INDUSTRIES = ("Bank", "Bank (Regional)", "Thrift")

# The SEC's figures for a holding company's tangible book value, and its shares.
ASSETS_CONCEPT = ("us-gaap", "Assets", "USD")
EQUITY_CONCEPT = ("us-gaap", "StockholdersEquity", "USD")
PREFERRED_CONCEPT = ("us-gaap", "PreferredStockValue", "USD")
PREFERRED_OUTSTANDING_CONCEPT = ("us-gaap", "PreferredStockValueOutstanding", "USD")        # (what a few give instead)
GOODWILL_CONCEPT = ("us-gaap", "Goodwill", "USD")
OTHER_INTANGIBLES_CONCEPT = ("us-gaap", "IntangibleAssetsNetExcludingGoodwill", "USD")
ALL_INTANGIBLES_CONCEPT = ("us-gaap", "IntangibleAssetsNetIncludingGoodwill", "USD")       # (some banks give only this, the two together)
SHARES_CONCEPT = ("dei", "EntityCommonStockSharesOutstanding", "shares")
# (the shares on the day of the balance sheet; those of SHARES_CONCEPT are of the weeks after, when more may have been sold)
BALANCE_SHARES_CONCEPT = ("us-gaap", "CommonStockSharesOutstanding", "shares")

# The warning signs: (name, what it says, test on a holding company's measures). The guides are the regulators'
# (commercial real estate, construction) or rules of thumb, as lisp_financial_credit.WARNING_SIGNS has them.
CRE_GUIDE = 3.0                         # commercial real estate / total risk-based capital
CONSTRUCTION_GUIDE = 1.0                # construction and land loans / total risk-based capital
NONPERFORMING_GUIDE = 0.03              # (noncurrent loans + foreclosed real estate) / (loans + foreclosed real estate)
UNINSURED_GUIDE = 0.5                   # uninsured deposits / deposits
BROKERED_GUIDE = 0.1                    # brokered deposits / deposits
LOANS_TO_DEPOSITS_GUIDE = 1.0
TANGIBLE_EQUITY_GUIDE = 0.07            # tangible equity / tangible assets
BOND_LOSS_GUIDE = 0.1                   # losses on bonds held to maturity, after tax / tangible book value
TAX_RATE = 0.21                         # the federal tax a loss would save
HOUSE_PRICE_GUIDE = 0.0                 # the change (percent) over a year of house prices where its branches are


def ratio(part, whole):
    """part / whole, or None if whole is nothing, or less (a return on an equity below 0 would look like a profit)."""
    return part / whole if whole > 0 else None


def within(factor, amount, other):
    """Whether two amounts above 0 are within a factor of each other (1.25: neither is over 1.25 times the other)."""
    return amount > 0 and other > 0 and 1 / factor <= amount / other <= factor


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
        self.amounts_before = {field: THOUSAND * sum((r[YEAR_BEFORE] or {}).get(field) or 0 for r in self.reports)
                               for field in YEAR_BEFORE_FIELDS}         # (a year before)
        self.bond_losses = THOUSAND * (1 - TAX_RATE) * sum(r[BONDS_COST] - r[BONDS_VALUE] for r in self.reports
                                                           if r.get(BONDS_COST) and r.get(BONDS_VALUE))
        self.ticker = self.exchange = None
        self.filer = None                   # the SEC's Filer of its ticker, if it has one
        self.fmp_market_cap = None          # its market value in dollars as FMP has it, if FMP lists it over the counter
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

    def sec_book(self):
        """The holding company's tangible book value from the SEC, in dollars, or None."""
        if self.filer is None or self.filer.book is None:
            return None
        return self.filer.book.tangible(self.amounts)

    def fed_figures(self):
        """The Fed's figures of its holding company, if they are of the company whose stock trades; or else None. The Fed's are
        of the highest holding company. If that is a mutual holding company, or another that owns only part of the one whose
        stock trades, its earnings and equity are only its own part of them. So a mutual's aren't used, nor any whose book
        value isn't near the one the SEC has for the stock (FED_BOOK_AGREES)."""
        if self.fed is None or is_mutual_holder(self.holder):
            return None
        fed_book, sec_book = self.fed_book(), self.sec_book()
        if sec_book is not None and (fed_book is None or not within(FED_BOOK_AGREES, fed_book, sec_book)):
            return None
        return self.fed

    def fed_book(self):
        """The tangible book value in the holding company's latest report to the Fed (less the banks' intangible assets), or None."""
        latest = self.fed.latest_equity(self.report_date)
        if latest is None:
            return None
        equity, preferred, _ = latest
        return equity - preferred - self.amount("INTAN")

    def tangible_book(self):
        """The tangible book value behind the stock, in dollars, and where it is from."""
        if self.sec_book() is not None:
            return self.sec_book(), "SEC holding company"
        if self.fed_figures() is not None and self.fed_book() is not None:
            return self.fed_book(), "Fed holding company"
        return self.tangible_equity, "FDIC banks"

    def earnings(self):
        """The net income behind the stock over four quarters, in dollars, and where it is from: the holding company's, with
        the day those quarters end (a small one reports to the Fed only as of June and December), or the banks' own."""
        fed = self.fed_figures()
        four_quarters = None if fed is None else fed.four_quarters(self.report_date)
        if four_quarters is None:
            return self.annual("NETINC"), "FDIC banks"
        income, end = four_quarters
        return income, "Fed holding company, to %s" % end.isoformat()

    def tangible_book_growth(self):
        """The growth of the tangible book value over a year, as a fraction, and what of: a share's, from the SEC, if it can be known; or
        else all the shares', from the holding company's reports to the Fed, or its banks'. (None, "") if there is nothing to compare, or
        nothing is left of it."""
        if self.tangible_book()[0] <= 0:
            return None, ""
        if self.sec_book() is not None and self.filer.book_before is not None:
            growth = growth_per_share(self.sec_book(), self.filer.book.shares, self.filer.book_before.tangible(self.amounts_before),
                                      self.filer.book_before.shares)
            if growth is not None:
                return growth, "per share, SEC"
        fed = self.fed_figures()
        latest = None if fed is None else fed.latest_equity(self.report_date)
        if latest is not None:
            equity, preferred, day = latest
            before = fed.equity_at(day.replace(year=day.year - 1))
            if before is not None:
                book_before = before[0] - before[1] - self.amounts_before["INTAN"]
                if book_before > 0:
                    return (equity - preferred - self.amount("INTAN")) / book_before - 1, "all shares, Fed holding company"
        book_before = self.amounts_before["EQ"] - self.amounts_before["INTAN"]
        if book_before > 0:
            return self.tangible_equity / book_before - 1, "all shares, FDIC banks"
        return None, ""

    def deposit_cost(self):
        """The interest paid on deposits over four quarters, over the average of the deposits now and a year before (or those now,
        for a bank that had none then)."""
        now, before = self.amount("DEP"), self.amounts_before["DEP"]
        return ratio(self.annual("EDEP"), (now + before) / 2 if before else now)

    def return_on_tangible_equity(self):
        """The earnings over the tangible book value, both of the holding company if its earnings are known, or else both of its banks."""
        earnings, source = self.earnings()
        return ratio(earnings, self.tangible_equity if source == "FDIC banks" else self.tangible_book()[0])

    def bond_loss_share(self):
        """The losses on bonds held to maturity, after tax, as a share of the tangible book value; None if that is nothing or less."""
        book, _ = self.tangible_book()
        return self.bond_losses / book if book > 0 else None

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
            "return-on-tangible-equity": self.return_on_tangible_equity(),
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
            "deposit-cost": self.deposit_cost(),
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
                 ("bond losses", self.bond_loss_share() is not None and self.bond_loss_share() > BOND_LOSS_GUIDE),
                 ("losing money", self.earnings()[0] < 0),
                 ("house prices", self.house_price_change(1) is not None and self.house_price_change(1) < HOUSE_PRICE_GUIDE)]
        return [name for name, shown in signs if shown]


MUTUAL_HOLDING_WORDS = ("MHC", "M.H.C.", "MUTUAL HOLDING")


def is_mutual_holder(holder):
    """Whether a holding company's name says it is a mutual holding company."""
    return any(word in holder.upper() for word in MUTUAL_HOLDING_WORDS)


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
    quarters as well, under FOUR_QUARTERS, and its report of a year before, under YEAR_BEFORE."""
    newest = lisp_fdic.fdic_records(credentials_path, "financials",
                                    {"fields": "REPDTE", "sort_by": "REPDTE", "sort_order": "DESC", "limit": 1}, who)
    if not newest:
        raise LispError("%s: the FDIC sent no Call Reports" % who)
    date = str(newest[0]["REPDTE"])                            # (YYYYMMDD)

    def reports_of(date, fields):
        return lisp_fdic.fdic_records(credentials_path, "financials",
                                      {"filters": "REPDTE:%s" % date, "fields": ",".join(fields)}, who)

    def by_bank(date):
        return {report["CERT"]: report for report in reports_of(date, ["CERT", "REPDTE"] + INCOME_FIELDS + YEAR_BEFORE_FIELDS)}

    reports = reports_of(date, CALL_REPORT_FIELDS)
    a_year_before = int(date[:4]) - 1
    last_year = by_bank("%d1231" % a_year_before)
    year_before = by_bank("%d%s" % (a_year_before, date[4:]))
    for report in reports:
        report["RBC"] = lisp_fdic.risk_based_capital(report)
        report[YEAR_BEFORE] = year_before.get(report["CERT"])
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


class SecBook:
    """What the SEC has of a company's book value on a day: its common stock's (stockholders' equity less preferred stock), its
    goodwill, its other intangible assets, and the two as one amount (None for one it hasn't), and its shares (or None), counted
    as they would be now."""

    def __init__(self, common_equity, goodwill, other_intangibles, all_intangibles, shares):
        self.common_equity, self.shares = common_equity, shares
        self.goodwill, self.other_intangibles, self.all_intangibles = goodwill, other_intangibles, all_intangibles

    def tangible(self, amounts):
        """The tangible book value. Many banks give their goodwill by itself only once a year, and without it a bank that has bought
        others would look very cheap. So it is the one amount for all the intangible assets, if the company gives that instead; and an
        amount the SEC hasn't is the banks', from their Call Reports of the day (amounts, by the FDIC's fields, in dollars). Rights
        to service mortgages aren't taken off: they can be sold."""
        if self.goodwill is None and self.all_intangibles is not None:
            return self.common_equity - self.all_intangibles
        goodwill, others = self.goodwill, self.other_intangibles
        if goodwill is None:
            goodwill = amounts["INTANGW"]
        if others is None:
            others = max(0, amounts["INTAN"] - amounts["INTANGW"] - amounts["INTANMSR"])
        return self.common_equity - goodwill - others


class Filer:
    """What the SEC has for a company with a ticker: its CIK (None for a company named some other way, such as by
    Schwab), name, ticker, exchange, state (from the SEC's loc, such as "US-PA"), total assets, shares, and its book value now and
    a year before (a SecBook) (None for those it hasn't, for the quarter)."""

    def __init__(self, cik, name, ticker, exchange="", state=None, assets=None, shares=None, book=None, book_before=None):
        self.cik, self.name, self.ticker, self.exchange = cik, name, ticker, exchange
        self.state, self.assets, self.shares, self.book, self.book_before = state, assets, shares, book, book_before


def growth_per_share(book, shares, book_before, shares_before):
    """How much a share's book value grew, as a fraction, from (book value, shares) before to now, the shares before counted as they
    would be after any split since. None if one of them is missing, or if it looks as if there was a split that isn't known: many
    more shares, each with that much less book value, or many fewer with more."""
    if not shares or not shares_before or book is None or book_before is None or book_before <= 0:
        return None
    more_shares = shares / shares_before
    growth = (book / shares) / (book_before / shares_before)
    if more_shares > SHARES_CHANGE_AT_MOST and growth < 1 / SHARES_CHANGE_AT_MOST:
        return None
    if more_shares < 1 / SHARES_CHANGE_AT_MOST and growth > SHARES_CHANGE_AT_MOST:
        return None
    return growth - 1


def shares_after_splits(shares, splits, start, end):
    """A number of shares on the day `start`, as they would be counted on the day `end`: splits are [(day, shares for each one)]."""
    for day, new_for_one in splits:
        if start < day <= end:
            shares *= new_for_one
    return shares


def sec_books(credentials_path, date, who):
    """Every company's book value at the end of date's quarter, from the SEC: {cik: SecBook}."""
    def values(concept):
        return {cik: record["val"] for cik, record in frame(credentials_path, concept, date, who).items()}

    equity, preferred = values(EQUITY_CONCEPT), {**values(PREFERRED_OUTSTANDING_CONCEPT), **values(PREFERRED_CONCEPT)}
    goodwill, others, both = values(GOODWILL_CONCEPT), values(OTHER_INTANGIBLES_CONCEPT), values(ALL_INTANGIBLES_CONCEPT)
    shares = values(BALANCE_SHARES_CONCEPT)
    return {cik: SecBook(equity[cik] - preferred.get(cik, 0.0), goodwill.get(cik), others.get(cik), both.get(cik), shares.get(cik))
            for cik in equity}


def sec_filers(credentials_path, date, who, splits=None):
    """The SEC's companies with tickers, with what its financial data has for each at the end of date's quarter, and a year
    before: a list of Filer. splits, to count the shares of a year before as they would be now, are {ticker, as the database
    writes it: [(day, shares for each one)]}."""
    a_year_before = date.replace(year=date.year - 1)
    answer = lisp_sec.sec_download(lisp_sec.TICKERS_EXCHANGE_URL, credentials_path, who)
    listed = [dict(zip(answer["fields"], row)) for row in answer["data"]]
    assets = frame(credentials_path, ASSETS_CONCEPT, date, who)
    shares = frame(credentials_path, SHARES_CONCEPT, date, who)
    equity = frame(credentials_path, EQUITY_CONCEPT, date, who)             # (for where a company is, if its assets don't say)
    books, books_before = sec_books(credentials_path, date, who), sec_books(credentials_path, a_year_before, who)
    filers = []
    for row in listed:
        cik, ticker = int(row["cik"]), str(row["ticker"])
        location = str((equity.get(cik) or assets.get(cik) or {}).get("loc") or "")
        before = books_before.get(cik)
        if before is not None and before.shares:
            shares_then = shares_after_splits(before.shares, (splits or {}).get(database_ticker(ticker), []), a_year_before, date)
            before = SecBook(before.common_equity, before.goodwill, before.other_intangibles, before.all_intangibles, shares_then)
        filers.append(Filer(cik, str(row["name"]), ticker, row.get("exchange") or "",
                            location[len("US-"):] if location.startswith("US-") else None,
                            assets[cik]["val"] if cik in assets else None, shares[cik]["val"] if cik in shares else None,
                            books.get(cik), before))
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
    """A stock's price, from Schwab, the database, or FMP: the price, bid, ask, shares outstanding, average shares traded a
    day, over ten days and over a year, and the day it last traded, YYYY-MM-DD (None for those not known); and the tier it is in
    if it trades over the counter (lisp_schwab.otc_tier; None if the quote isn't Schwab's, which is the only one to say)."""

    def __init__(self, price, bid=None, ask=None, shares=None, volume=None, description="", source="", last_trade=None, year_volume=None,
                 otc_tier=None):
        self.price, self.bid, self.ask, self.shares, self.volume, self.year_volume = price, bid, ask, shares, volume, year_volume
        self.description, self.source, self.last_trade, self.otc_tier = description, source, last_trade, otc_tier


def positive(value):
    """value if it is a number above 0, or else None (Schwab gives 0 or -999 when it has none)."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


def all_shares(fundamental, close):
    """How many shares a company has, of every class, from Schwab's fundamental data (lisp_company_screen.schwab_fundamentals: a
    quote's has no market value) and the last closing price, or None if Schwab doesn't say. Schwab's sharesOutstanding is the number of the one class; its marketCap, at the last close, is of them all."""
    one_class, market_cap = positive(fundamental.get("sharesOutstanding")), positive(fundamental.get("marketCap"))
    if market_cap is None or close is None:
        return one_class
    in_market_cap = market_cap / close
    return in_market_cap if one_class is None or in_market_cap >= ANOTHER_CLASS * one_class else one_class


def schwab_quotes(credentials_path, tickers, who):
    """Schwab's quotes for the tickers: {ticker: Quote}, for those Schwab knows."""
    fundamentals = lisp_company_screen.schwab_fundamentals(credentials_path, tickers, who)
    quotes = {}
    for start in range(0, len(tickers), QUOTES_AT_ONCE):
        asked = tickers[start:start + QUOTES_AT_ONCE]
        answer = lisp_schwab.api_get(credentials_path, "/marketdata/v1/quotes", who,
                                     {"symbols": ",".join(lisp_schwab.market_data_symbol(t) for t in asked),
                                      "fields": "quote,reference,fundamental"}) or {}
        for ticker in asked:
            found = answer.get(lisp_schwab.market_data_symbol(ticker)) or {}
            quote, fundamental, reference = (found.get(part) or {} for part in ("quote", "fundamental", "reference"))
            price = positive(quote.get("lastPrice")) or positive(quote.get("mark")) or positive(quote.get("closePrice"))
            if price:
                live = lisp_schwab.quoted_in_market_hours(quote)
                trade_day = lisp_schwab.last_trade_day(quote)
                quotes[ticker] = Quote(price, positive(quote.get("bidPrice")) if live else None,
                                       positive(quote.get("askPrice")) if live else None,
                                       all_shares({**fundamental, **fundamentals.get(ticker, {})}, positive(quote.get("closePrice"))),
                                       positive(fundamental.get("avg10DaysVolume")),
                                       str(reference.get("description") or ""), "Schwab",
                                       None if trade_day is None else trade_day.isoformat(), positive(fundamental.get("avg1YearVolume")),
                                       lisp_schwab.otc_tier(reference))
    return quotes


def database_quotes(database, who):
    """The last price of each stock in the database's stock_returns, and its industry: ({ticker: Quote}, {ticker:
    industry}). Empty if there is no database."""
    if database is None:
        return {}, {}
    industries, returns = lisp_financial_peers.read_tables(database, who)
    quotes = {}
    for ticker, market_cap, price, price_date, _dividend in returns:
        if positive(price):
            shares = market_cap / price if positive(market_cap) else None
            quotes[str(ticker)] = Quote(price, shares=shares, source="database", last_trade=str(price_date or "") or None)
    return quotes, {str(ticker): str(industry) for ticker, industry in industries}


# ---------------------------------------------------------------------------
# The banks that trade over the counter, from FMP
# ---------------------------------------------------------------------------

def over_the_counter_banks(credentials_path, who):
    """The US banks whose stock trades over the counter, as FMP lists them: {ticker: FMP's record}. Empty, with a line saying
    why, if FMP can't be asked (it needs a key, "fmp_api_key" in the credentials file)."""
    try:
        listed = lisp_fmp.fmp_list(credentials_path, "/stable/company-screener", FMP_BANKS, who)
    except LispError as problem:
        print("%s: FMP's list of banks that trade over the counter wasn't read, so most banks that don't file with the SEC are left "
              "out. (%s)" % (who, problem))
        return {}
    return {str(bank["symbol"]): bank for bank in listed}


def state_of_stock(credentials_path, ticker, who):
    """The two-letter state FMP has for a company, or None."""
    profiles = lisp_fmp.fmp_list(credentials_path, "/stable/profile", {"symbol": ticker}, who, cache_hours=ADDRESS_CACHE_HOURS)
    state = str(profiles[0].get("state") or "").upper() if profiles else ""
    return state if state in STATES else None


def filers_named_by_fmp(credentials_path, groups, banks, who):
    """A Filer for each of FMP's banks that has a group's name, with its state: many banks have the same name, so without the
    state a bank could be given another's stock. None at all, with a line saying why, if FMP stops answering."""
    names = {matching_name(group.name) for group in groups}
    try:
        return [Filer(None, bank["companyName"], ticker, "OTC", state_of_stock(credentials_path, ticker, who))
                for ticker, bank in banks.items() if matching_name(bank["companyName"]) in names]
    except LispError as problem:
        print("%s: FMP didn't say which states the banks that trade over the counter are in, so most of them are left out. (%s)"
              % (who, problem))
        return []


def fmp_quote(bank):
    """A Quote of FMP's price and market value, or None if it hasn't a price."""
    price, market_cap = positive(bank.get("price")), positive(bank.get("marketCap"))
    return None if price is None else Quote(price, shares=market_cap / price if market_cap else None, source="FMP")


def market_cap_check(market_cap, earnings, fmp_market_cap, source):
    """What to be told about a market value (dollars, or None) from its source, beside the earnings and FMP's market value (or
    None): "" if there is nothing wrong with it that can be seen."""
    notes = []
    fmp_text = "" if fmp_market_cap is None else "FMP has $%.1fM" % (fmp_market_cap / MILLION)
    if market_cap is None:
        notes.append("no share count")
        if fmp_text:
            notes.append(fmp_text)
    elif source == "FMP":
        notes.append("only FMP's")
    elif fmp_text and not within(MARKET_CAPS_AGREE, market_cap, fmp_market_cap):
        notes.append(fmp_text)
    if market_cap is not None and earnings > 0 and market_cap < LEAST_PRICE_TO_EARNINGS * earnings:
        notes.append("price/earnings under %d: some shares not counted?" % LEAST_PRICE_TO_EARNINGS)
    return "; ".join(notes)


# ---------------------------------------------------------------------------
# small-bank-screen
# ---------------------------------------------------------------------------

SCREEN_COLUMNS = ["ticker", "name", "state", "assets ($M)", "market cap ($M)", "price", "price/tangible book",
                  "price/book after bond losses", "bond losses/tangible book %",
                  "price/earnings", "tangible book growth 1yr %", "return on assets %", "return on tangible equity %", "tangible equity/assets %",
                  "nonperforming %", "reserves/noncurrent %", "net charge-offs %", "CRE/capital %",
                  "construction/capital %", "deposit cost %", "uninsured deposits %", "brokered deposits %", "loans/deposits %",
                  "efficiency %", "house prices 1yr %", "house prices 2yr %", "house prices 3yr %", "house price forecast %", "house prices weighted by",
                  "mortgages 30-89 days late %", "mortgages 90+ days late %", "mortgages 90+ change 1yr",
                  "warnings", "warning signs", "book from", "earnings from", "book growth from", "SEC",
                  "dollar volume a day", "days to buy", "spread %", "price from", "last trade", "recent price", "market cap check", "exchange", "OTC tier", "report date", "certs"]


def days_to_buy(quote, dollars):
    """How many days it takes to buy this many dollars of a stock, by buying SHARE_OF_VOLUME of the shares that trade in a day of the
    last year (or of the last ten days, if that is all that is known). None if no trades are known."""
    volume = quote.year_volume or quote.volume
    return None if not volume else dollars / (SHARE_OF_VOLUME * volume * quote.price)


def recent_price(quote):
    """1 if a quote's price is of a trade today or on the trading day before, 0 if it is older, and NaN if that isn't known: only Schwab
    says when a stock last traded (the database's day is that of the price it kept, which may be of an earlier trade)."""
    if quote is None or quote.source != "Schwab" or quote.last_trade is None:
        return float("nan")
    return lisp_schwab.recent_price(datetime.date.fromisoformat(quote.last_trade))


def otc_tier(group, quote):
    """The tier a group's stock is in if it trades over the counter, from its quote (or None): "" if it is listed on an exchange, or
    the group has no ticker, and "unknown" if Schwab hasn't said."""
    if group.ticker is None:
        return ""
    if quote is not None and quote.otc_tier is not None:
        return quote.otc_tier
    listed = group.exchange and group.exchange not in lisp_schwab.OVER_THE_COUNTER       # (the SEC's list says where most trade)
    return "" if listed else lisp_schwab.UNKNOWN_TIER


def without_expert_market(groups, quotes, who):
    """The groups whose stock isn't in the Expert Market. Those whose tier isn't known are kept, and a line says how many they are."""
    tiers = [otc_tier(group, quotes.get(group.ticker)) for group in groups]
    unknown = tiers.count(lisp_schwab.UNKNOWN_TIER)
    if unknown:
        print("%s: Schwab didn't give the OTC tier of %s, kept with the \"OTC tier\" \"%s\", which could be in the Expert Market."
              % (who, counted(unknown, "stock"), lisp_schwab.UNKNOWN_TIER))
    return [group for group, tier in zip(groups, tiers) if tier != lisp_schwab.EXPERT_MARKET]


def grace_days_option(value, who):
    """The :grace-days option: a whole number of trading days, or None (for #f) if a stock may have traded however long ago."""
    if value is False or value is NIL:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0 or value != int(value):
        raise LispError("%s: :grace-days is a whole number of trading days, 0 or more, or #f to keep every stock" % who)
    return int(value)


def counted(count, thing):
    """A number of things, in words: "1 stock", "2 stocks"."""
    return "%d %s%s" % (count, thing, "" if count == 1 else "s")


def without_old_trades(groups, quotes, grace_days, who):
    """The groups whose stock last traded today or on one of the grace_days trading days before, and those that have no ticker. One whose
    price isn't Schwab's is kept too, as the day of its last trade isn't known. A line says how many were left out, and how many of these there are."""
    kept, left_out, not_known = [], 0, 0
    for group in groups:
        quote = quotes.get(group.ticker) if group.ticker else None
        if group.ticker and (quote is None or quote.source != "Schwab"):
            not_known += 1
        elif group.ticker and (quote.last_trade is None
                               or not lisp_schwab.traded_within(datetime.date.fromisoformat(quote.last_trade), grace_days)):
            left_out += 1
            continue
        kept.append(group)
    if left_out:
        allowed = "today" if grace_days == 0 else "today or on the %s before" % counted(grace_days, "trading day")
        print("%s: left out %s that didn't trade %s (:grace-days allows more days, and :grace-days #f keeps them all)."
              % (who, counted(left_out, "stock"), allowed))
    if not_known:
        print("%s: kept %s without knowing the day of the last trade, since the price isn't from Schwab." % (who, counted(not_known, "stock")))
    return kept


def screen_row(group, quote, to_buy=DEFAULT_TO_BUY):
    """A row of the screen for one group, with its quote (or None), and the days it takes to buy to_buy dollars of its stock."""
    m = group.measures()
    filer = group.filer
    book, book_from = group.tangible_book()
    earnings, earnings_from = group.earnings()
    bond_loss_share = group.bond_loss_share()
    growth, growth_from = group.tangible_book_growth()
    market_cap = price_to_book = price_after_losses = price_to_earnings = dollar_volume = days = spread = None
    if quote is not None:
        shares = quote.shares or (filer.shares if filer is not None else None)
        if shares:
            market_cap = quote.price * shares
            price_to_book = round(market_cap / book, 3) if book > 0 else None
            price_after_losses = round(market_cap / (book - group.bond_losses), 3) if book > max(group.bond_losses, 0) else None
            price_to_earnings = round(market_cap / earnings, 2) if earnings > 0 else None
        if quote.volume:
            dollar_volume = round(quote.volume * quote.price)
        if days_to_buy(quote, to_buy) is not None:
            days = round(days_to_buy(quote, to_buy), 1)
        if quote.bid and quote.ask:
            spread = percent((quote.ask - quote.bid) / ((quote.ask + quote.bid) / 2))
    signs = group.warnings()
    return (group.ticker or "", group.name, group.state, round(group.assets / MILLION, 1),
            None if market_cap is None else round(market_cap / MILLION, 1), None if quote is None else quote.price,
            price_to_book, price_after_losses, percent(bond_loss_share),
            price_to_earnings, percent(growth), percent(m["return-on-assets"]), percent(m["return-on-tangible-equity"]),
            percent(m["tangible-equity-ratio"]), percent(m["nonperforming"]), percent(m["reserves-to-noncurrent"]),
            percent(m["net-charge-offs"]), percent(m["cre-to-capital"]), percent(m["construction-to-capital"]),
            percent(m["deposit-cost"]), percent(m["uninsured"]), percent(m["brokered"]), percent(m["loans-to-deposits"]), percent(m["efficiency"]),
            lisp_house_prices.rounded(group.house_price_change(1)), lisp_house_prices.rounded(group.house_price_change(2)),
            lisp_house_prices.rounded(group.house_price_change(3)),
            None if group.house_prices is None else lisp_house_prices.rounded(group.house_prices.forecast),
            "" if group.house_prices is None else group.house_prices.source,
            *mortgage_delinquency_cells(group.delinquency),
            len(signs), ", ".join(signs), book_from, earnings_from, growth_from, 1 if filer is not None and filer.cik is not None else 0,
            dollar_volume, days, spread, "" if quote is None else quote.source, "" if quote is None else quote.last_trade or "", recent_price(quote),
            "" if quote is None else market_cap_check(market_cap, earnings, group.fmp_market_cap, quote.source),
            group.exchange or "", otc_tier(group, quote), group.report_date.isoformat(),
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


def screen_rows(groups, quotes, all_groups=False, to_buy=DEFAULT_TO_BUY):
    """The screen's rows for the groups (with their tickers matched), with {ticker: Quote}: cheapest first by price
    to tangible book (those with none last, largest first). Those without a ticker only if all_groups."""
    rows = [screen_row(group, quotes.get(group.ticker) if group.ticker else None, to_buy)
            for group in groups if group.ticker is not None or all_groups]
    price_to_book = SCREEN_COLUMNS.index("price/tangible book")
    assets = SCREEN_COLUMNS.index("assets ($M)")
    rows.sort(key=lambda row: (row[price_to_book] is None, row[price_to_book] or 0, -row[assets]))
    return rows


def banks_with_tickers(credentials_path, database_given, use_schwab, who):
    """Every bank's group (BankGroup) with its ticker where one is found, and the Fed's figures of its holding company; and the
    quotes: (groups, {ticker: Quote}). The quotes are Schwab's if use_schwab and Schwab answers, or else the database's last
    prices, or else FMP's."""
    groups = bank_groups(latest_call_reports(credentials_path, who))
    database = lisp_financial_peers.locate_database(database_given, credentials_path)
    filers = sec_filers(credentials_path, groups[0].report_date, who, lisp_financial_peers.read_splits(database, who))
    quotes, industries = database_quotes(database, who)
    bank_tickers = {t for t, industry in industries.items() if industry in BANK_INDUSTRIES}
    match_tickers(groups, filers, bank_tickers)

    # The banks the SEC doesn't list: those FMP lists, by the names it gives them, and then, with those of the database's
    # industries, by the names Schwab gives them.
    listed = {database_ticker(f.ticker) for f in filers}
    over_the_counter = over_the_counter_banks(credentials_path, who)
    not_filing = {ticker: bank for ticker, bank in over_the_counter.items() if ticker not in listed}
    unmatched = [g for g in groups if g.ticker is None and not g.foreign]
    match_by_name(unmatched, filers_named_by_fmp(credentials_path, unmatched, not_filing, who))
    for ticker, bank in over_the_counter.items():
        quote = fmp_quote(bank)
        if quote is not None:
            quotes.setdefault(ticker, quote)
    if use_schwab:
        matched = {g.ticker for g in groups if g.ticker}
        unlisted = sorted(((bank_tickers - listed) | set(not_filing)) - matched)
        try:
            quotes.update(schwab_quotes(credentials_path, sorted(matched) + unlisted, who))
        except LispError as problem:
            print("%s: no quotes from Schwab, so the database's last prices are used. (%s)"
                  % (who, str(problem).split(" -- ")[-1]))
        others = [Filer(None, quotes[t].description, t) for t in unlisted if t in quotes and quotes[t].description]
        unmatched = [g for g in groups if g.ticker is None and not g.foreign]
        match_by_name(unmatched, others)
        match_by_schwab_name(unmatched, others)

    holding_companies = lisp_fed_holding.holding_companies(credentials_path, who)
    for group in groups:
        group.fed = holding_companies.get(group.rssd)
        group.fmp_market_cap = positive((over_the_counter.get(group.ticker) or {}).get("marketCap"))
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
    """(small-bank-screen creds [:most-assets 2e9 :least-assets 0 :states '("PA") :all #f :quotes #t :to-buy 1e5 :grace-days 1
    :expert-market #t :database path])
    -- the holding companies of small banks whose stock has traded today or on the trading day before, beside the measures of their banks' soundness from
    the FDIC's latest Call Reports, cheapest first by price to tangible book: a table of ticker, name, state, assets
    and market cap ($ millions), price, price/tangible book, the same after the losses on bonds held to maturity and those
    losses as a percent of the tangible book, price/earnings, the growth of tangible book value over a year (a share's, where the SEC has
    the shares; book growth from says), return on assets and on tangible equity,
    tangible equity/assets, nonperforming loans, reserves/noncurrent loans, net charge-offs, commercial real estate
    and construction loans as a percent of capital, deposit cost (interest paid over deposits), uninsured and brokered deposits, loans/deposits, the efficiency
    ratio (percents), what house prices where it lends (or has branches) have done over 1, 2 and 3 years and are forecast
    to do in the next (percents, weighted by deposits; see bank-house-prices), the percent of all mortgages there 30-89 and 90+ days late in the
    CFPB's latest month and the change in the 90+ percent over the year before (points, weighted the same way; see bank-mortgage-delinquency),
    the number of warning signs and their names, where the book value and the earnings are from, SEC (1 if the company
    files with the SEC, so that compare-companies and three-statement-model can read its statements; 0 for a bank
    that doesn't, found by the name Financial Modeling Prep or Schwab gives it), the dollars traded
    a day, the days it would take to buy :to-buy dollars of the stock ($100,000 unless you say) by buying a fifth of what trades,
    and the bid-ask spread (from Schwab), where the price is from, the day of the last trade, recent price (1 if that is today or the trading day before, 0 if it is older), a note if the market
    value looks wrong (FMP's is far from it, or it is under twice the earnings), the exchange, the OTC tier of a stock traded over the counter
    ("OTCQX U.S.", "OTCQB", "Pink Limited", "Expert Market", ..., or "unknown"), and the FDIC certificate numbers of the banks. :grace-days is how many trading
    days before today a stock may have last traded on: 1 unless you say, 0 for today only, #f to keep every stock (one whose price isn't Schwab's is always kept). :expert-market #f
    leaves out the stocks in the Expert Market, whose quotes the public isn't shown and which are hard to buy. :most-assets and
    :least-assets are the holding company's banks' assets in dollars; :states a state or list of them; :all #t keeps
    those with no ticker too. :quotes #f uses only the database's last prices (no Schwab). :database is the database
    (the one on Cloudflare, unless you give another) whose ticker_industry and stock_returns are used.
    :house-database is a house price database of your own, in place of the one on Cloudflare."""
    who = "small-bank-screen"
    given = keyword_options(options, ("most-assets", "least-assets", "states", "all", "quotes", "to-buy", "grace-days", "expert-market",
                                      "database", "house-database"), who)
    most = float(given.get("most-assets", DEFAULT_MOST_ASSETS))
    least = float(given.get("least-assets", 0))
    states = chosen_states(given.get("states"))
    grace_days = grace_days_option(given.get("grace-days", lisp_schwab.RECENT_GRACE_DAYS), who)
    groups, quotes = banks_with_tickers(credentials_path, given.get("database"),
                                        given.get("quotes", True) not in (False, NIL), who)
    chosen = [g for g in groups if in_size(g, least, most, states)]
    if given.get("expert-market", True) in (False, NIL):
        chosen = without_expert_market(chosen, quotes, who)
    if grace_days is not None:
        chosen = without_old_trades(chosen, quotes, grace_days, who)
    give_local_figures(credentials_path, chosen, given.get("house-database"), who)
    rows = screen_rows(chosen, quotes, given.get("all") not in (None, False, NIL), float(given.get("to-buy", DEFAULT_TO_BUY)))
    return table_from_tuples(rows, SCREEN_COLUMNS)


# ---------------------------------------------------------------------------
# mutual-banks
# ---------------------------------------------------------------------------

MUTUAL_COLUMNS = ["name", "city", "state", "kind", "assets ($M)", "deposits ($M)", "tangible equity/assets %",
                  "return on assets %", "nonperforming %", "holding company", "ticker", "cert"]


def mutual_kind(report, mutual_certs):
    """"mutual" for a bank with no stockholders, "MHC" for one held by a mutual holding company, or None."""
    if is_mutual_holder(str(report.get("NAMEHCR") or "")):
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
