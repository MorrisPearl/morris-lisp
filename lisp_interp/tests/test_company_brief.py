"""company-brief and company-red-flags (lisp_company_brief.py), with a fake FMP and a fake SEC -- no network.

It is December 15, 2026. GOOD is a steady company with nothing wrong; BAD has every red flag the checks look for; LOSS loses money and is
running out of cash; and RICH earns money that doesn't come in as cash. Each company's answers are made from a few numbers (see company).
BANK, a small bank that doesn't file with the SEC, has no statements at FMP, only a profile; its Call Report is report_of_the_bank's.
"""

import datetime
import io

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_bank_screen
import lisp_company_brief as brief
import lisp_company_brief_bank as brief_bank
import lisp_company_events
import lisp_fdic_facts
import lisp_fed_holding
import lisp_fmp
import lisp_sec_filings
from lisp_core import LispError

TODAY = datetime.date(2026, 12, 15)
M = 1e6
QUARTER_ENDS = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30", "2025-06-30", "2025-03-31", "2024-12-31", "2024-09-30"]


def quarters(revenue, net_income, operating_cash, shares, ebitda=None, interest=1 * M, stock_pay=1 * M, dividends=0.0, revenue_before=None,
             shares_before=None):
    """Nine quarters of income and cash-flow statements, newest first: the latest four have these numbers (a quarter's share of each
    year's amount), the older ones revenue_before and shares_before."""
    income, cash = [], []
    for i, end in enumerate(QUARTER_ENDS):
        recent = i < 4
        income.append({"date": end, "reportedCurrency": "USD", "revenue": (revenue if recent else (revenue_before or revenue)) / 4,
                       "grossProfit": revenue / 4 * 0.4, "operatingIncome": net_income / 4 * 1.3, "ebit": net_income / 4 * 1.3,
                       "netIncome": net_income / 4, "ebitda": (ebitda if ebitda is not None else net_income * 1.6) / 4,
                       "interestExpense": interest / 4,
                       "weightedAverageShsOutDil": shares if i == 0 else (shares if recent else (shares_before or shares))})
        cash.append({"date": end, "netCashProvidedByOperatingActivities": operating_cash / 4, "capitalExpenditure": -operating_cash / 8,
                     "stockBasedCompensation": stock_pay / 4, "commonDividendsPaid": -dividends / 4, "commonStockRepurchased": 0.0})
    return income, cash


def company(market_cap, price, volume, sector="Industrials", ipo="2001-05-01", trading=True, **numbers):
    """FMP's answers for a company, by path."""
    income, cash = quarters(**numbers)
    debt = numbers.pop("debt", None)
    return {
        "/stable/profile": [{"companyName": "A Company", "price": price, "marketCap": market_cap, "averageVolume": volume, "beta": 1.0,
                             "range": "%g-%g" % (price * 0.8, price * 1.2), "sector": sector, "industry": "Widgets", "country": "US",
                             "ipoDate": ipo, "fullTimeEmployees": "1200", "ceo": "A. Person", "website": "https://a.example",
                             "description": "Makes widgets.", "exchange": "NYSE", "cik": "0000000123", "isActivelyTrading": trading,
                             "lastDividend": 1.0}],
        "/stable/income-statement": income,
        "/stable/cash-flow-statement": cash,
        "/stable/balance-sheet-statement": [{"date": "2026-09-30", "reportedCurrency": "USD", "totalDebt": 100 * M, "capitalLeaseObligations": 20 * M,
                                             "cashAndShortTermInvestments": 50 * M, "totalStockholdersEquity": 400 * M}],
        "/stable/analyst-estimates": [{"date": "2027-12-31", "epsAvg": 2.0, "numAnalystsEps": 6}, {"date": "2026-12-31", "epsAvg": 1.8, "numAnalystsEps": 7}],
        "/stable/grades": [{"date": "2026-11-01", "gradingCompany": "Firm A", "newGrade": "Overweight"},
                           {"date": "2026-06-01", "gradingCompany": "Firm B", "newGrade": "Neutral"}],
        "/stable/price-target-consensus": [{"targetConsensus": price * 1.2, "targetLow": price, "targetHigh": price * 1.5}],
        "/stable/price-target-summary": [{"lastMonthCount": 0, "lastMonthAvgPriceTarget": 0, "lastQuarterCount": 2,
                                          "lastQuarterAvgPriceTarget": price * 1.1, "lastYearCount": 5, "lastYearAvgPriceTarget": price * 1.3}],
        "/stable/earnings": [{"date": "2027-02-01", "epsActual": None, "epsEstimated": 0.5}] +
                            [{"date": d, "epsActual": 0.5, "epsEstimated": 0.4} for d in ("2026-11-01", "2026-08-01", "2026-05-01", "2026-02-01")],
        "/stable/insider-trading/search": [],
        "/stable/splits": [],
    }


COMPANIES = {
    "GOOD": company(1000 * M, 50.0, 1 * M, revenue=800 * M, net_income=80 * M, operating_cash=110 * M, shares=20 * M, dividends=20 * M),
    "LOSS": company(300 * M, 10.0, 1 * M, revenue=100 * M, net_income=-60 * M, operating_cash=-80 * M, shares=30 * M, ebitda=-50 * M),
    "RICH": company(500 * M, 25.0, 1 * M, revenue=300 * M, net_income=60 * M, operating_cash=10 * M, shares=20 * M),
    "BAD": company(30 * M, 0.5, 100_000, ipo="2025-09-01", trading=False, revenue=50 * M, revenue_before=80 * M, net_income=2 * M,
                   operating_cash=4 * M, shares=60 * M, shares_before=30 * M, ebitda=5 * M, interest=4 * M, stock_pay=8 * M, dividends=10 * M),
}
COMPANIES["BAD"]["/stable/insider-trading/search"] = [
    {"transactionDate": "2026-10-01", "transactionType": "S-Sale", "securitiesTransacted": 1_000_000, "price": 0.6, "reportingName": "Officer"},
    {"transactionDate": "2025-01-01", "transactionType": "P-Purchase", "securitiesTransacted": 1000, "price": 1.0, "reportingName": "Old"}]
COMPANIES["BAD"]["/stable/splits"] = [{"date": "2026-03-01", "numerator": 1, "denominator": 20}]

COMPANIES["BANK"] = {"/stable/profile": [{"companyName": "Small Town Bancorp, Inc.", "price": 20.0, "marketCap": 60 * M, "averageVolume": 100,
                                          "sector": "Financial Services", "industry": "Banks - Regional", "country": "US", "state": "PA", "cik": None}]}


def report_of_the_bank(**amounts):
    """The Call Report of BANK's one bank, in thousands of dollars: $500 million of assets, and nothing wrong with it unless amounts say."""
    report = {"CERT": 77, "NAME": "Small Town Bank", "CITY": "Town", "STALP": "PA", "NAMEHCR": "SMALL TOWN BCORP INC", "RSSDHCR": "900",
              "STALPHCR": "PA", "REPDTE": "20260930", "ASSET": 500000, "EQ": 50000, "INTAN": 0, "INTANGW": 0, "INTANMSR": 0, "LNLSGR": 300000, "LNATRES": 3000, "NCLNLS": 1500,
              "ORE": 0, "DEP": 400000, "DEPUNINS": 80000, "BRO": 0, "RBC": 55000, "LNRECONS": 10000, "LNREMULT": 20000, "LNRENROT": 50000,
              "LNCOMRE": 0, "SCHA": 0, "SCHF": 0,
              lisp_bank_screen.FOUR_QUARTERS: {"NTLNLS": 300, "NETINC": 5000, "NIM": 16000, "NONII": 4000, "NONIX": 12000, "EDEP": 6000},
              lisp_bank_screen.YEAR_BEFORE: {"EQ": 46000, "INTAN": 0, "DEP": 380000}}
    report.update(amounts)
    return report


FILINGS = {
    "GOOD": [("10-Q", "2026-11-05", ""), ("8-K", "2026-11-05", "2.02,9.01"), ("10-K", "2026-02-20", "")],
    "BAD": [("10-Q", "2026-04-01", ""), ("NT 10-Q", "2026-11-16", ""), ("NT 10-K", "2026-03-31", ""), ("8-K", "2026-05-01", "4.02,9.01"),
            ("8-K", "2026-06-01", "4.01")],
}


class BriefTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        for target, name, fake in ((lisp_fmp, "fmp_list", self.fmp_answer), (lisp_sec_filings, "sec_json", self.sec_answer),
                                   (brief, "today", lambda: TODAY)):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.setUp_no_network()

    def setUp_no_network(self):
        """The regulators', news and SEC pages company-brief also reads (lisp_company_events.py; test_company_events.py fakes them) are down."""
        def down(reader, address, cache_hours=0):
            raise LispError("test: no network (%s)" % address)
        for name in ("web", "sec"):
            patcher = mock.patch.object(lisp_company_events.Reader, name, down)
            patcher.start()
            self.addCleanup(patcher.stop)

    def fmp_answer(self, credentials_path, path, parameters, who, cache_hours=None):
        return COMPANIES.get(parameters.get("symbol") or parameters.get("symbols"), {}).get(path, [])

    def sec_answer(self, url, credentials_path, who):
        filings = FILINGS.get(self.asking, FILINGS["GOOD"])
        return {"filings": {"recent": {"form": [f[0] for f in filings], "filingDate": [f[1] for f in filings], "items": [f[2] for f in filings],
                                       "reportDate": [""] * len(filings), "accessionNumber": ["0000000123-26-%06d" % i for i in range(len(filings))],
                                       "primaryDocument": ["doc.htm"] * len(filings), "primaryDocDescription": [""] * len(filings)}}}

    def flags(self, ticker):
        self.asking = ticker
        return [str(flag) for flag in lisp_core.pairs_to_list(self.run_lisp('(company-red-flags "creds.json" "%s")' % ticker))]


class TestRedFlags(BriefTestCase):

    def test_a_steady_company_has_none(self):
        self.assertEqual(self.flags("GOOD"), [])

    def test_losing_money_and_how_long_the_cash_lasts(self):
        flags = self.flags("LOSS")
        self.assertIn("It lost $60 million over the last four quarters, and its operations used $80 million of cash. At that rate its cash "
                      "($50 million) lasts about 8 months: it will need to borrow or sell shares soon", flags[0])
        self.assertTrue(any("less than 2 times its interest" in flag for flag in flags))

    def test_earnings_that_dont_come_in_as_cash(self):
        self.assertEqual(len(self.flags("RICH")), 1)
        self.assertIn("Its net income ($60 million) came with far less cash from operations ($10 million)", self.flags("RICH")[0])

    def test_every_other_check(self):
        flags = "\n".join(self.flags("BAD"))
        for said in ("It no longer trades", "Its revenue fell 38% on the four quarters before", "Its shares outstanding rose 100% in two years",
                     "It paid $8.0 million in stock, 16% of its revenue", "($30 million) is 6.0 times its EBITDA",
                     "Its operating profit ($2.6 million) is less than 2 times its interest ($4.0 million)",
                     "It paid $10 million in dividends, more than its free cash flow ($2.0 million)",
                     "Insiders sold $600,000 of its stock on the open market in the last year (1 of them), and none bought",
                     "Its market value is only $30 million", "Only about $50,000 of its stock trades a day", "Its price is under $1",
                     "It was listed on 2025-09-01", "It had a reverse split on 2026-03-01, 1 share for every 20",
                     "It said it would file late 2 times in the last 3 years (10-Q on 2026-11-16; 10-K on 2026-03-31)",
                     "On 2026-05-01 it said its earlier statements can no longer be relied on", "It changed its auditor (an 8-K, item 4.01, on 2026-06-01)",
                     "It hasn't filed a 10-K or 10-Q with the SEC since 2026-04-01"):
            self.assertIn(said, flags)

    def test_a_bank_isnt_judged_by_its_debt_or_cash_flow(self):
        COMPANIES["BANK"] = company(1000 * M, 50.0, 1 * M, sector="Financial Services", revenue=200 * M, net_income=50 * M,
                                    operating_cash=1 * M, shares=20 * M, ebitda=1 * M, interest=100 * M)
        self.addCleanup(COMPANIES.pop, "BANK")
        self.assertEqual(self.flags("BANK"), [])

    def test_a_company_fmp_doesnt_know(self):
        self.asking = "NOPE"
        self.assertLispError('(company-brief "creds.json" "NOPE")', "FMP has no company NOPE")


class TestTheBrief(BriefTestCase):

    def test_what_it_says(self):
        self.asking = "GOOD"
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertIs(self.run_lisp('(company-brief "creds.json" "GOOD")'), lisp_core.NIL)
        printed = " ".join(out.getvalue().split())
        for said in ("A Company (GOOD), NYSE", "Widgets (Industrials); US; listed since 2001-05-01; 1,200 employees; CEO A. Person",
                     "What it does", "Makes widgets.", "market value $1.0 billion", "About $50 million trades a day",
                     "The last four quarters (to 2026-09-30)", "Revenue $800 million (up 0% on the four before)", "net income $80 million",
                     "debt $80 million (leases left out)", "12.5 times its last four quarters' earnings",
                     "25.0 times next year's estimated earnings ($2.00 a share)", "6 analysts estimate next year's earnings",
                     "2 firms rated it in the last year: 1 buy, 1 hold, 0 sell",
                     "the 2 price targets set in the last quarter average $55.00 (10% above the price)",
                     "the consensus of all their targets, old ones too, is $60.00 (from $50.0 to $75.0)", "next earnings report 2027-02-01",
                     "it beat the estimate 4 of the last 4 times", "Red flags: none found"):
            self.assertIn(said, printed)

    def test_price_targets_only_from_the_last_year(self):
        self.asking = "GOOD"
        summary = COMPANIES["GOOD"]["/stable/price-target-summary"][0]
        with mock.patch.dict(summary, lastQuarterCount=0, lastQuarterAvgPriceTarget=0, lastYearCount=1, lastYearAvgPriceTarget=40.0):
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                self.run_lisp('(company-brief "creds.json" "GOOD")')
            self.assertIn("the 1 price target set in the last year is $40.00 (20% below the price)", " ".join(out.getvalue().split()))
        with mock.patch.dict(summary, lastQuarterCount=0, lastQuarterAvgPriceTarget=0, lastYearCount=0, lastYearAvgPriceTarget=0):
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                self.run_lisp('(company-brief "creds.json" "GOOD")')
            self.assertIn("no price target was set in the last year; the consensus of all their targets", " ".join(out.getvalue().split()))


class BankBriefTestCase(BriefTestCase):
    """BANK, with its bank's Call Report as each test wants it."""

    def setUp(self):
        super().setUp()
        self.schwab_shares = 3 * M
        self.groups = []
        for target, name, fake in (
                (lisp_fdic_facts, "bank_groups_with_tickers", lambda credentials_path, who: self.groups),
                (lisp_fdic_facts, "banks_of", self.no_bank),
                (lisp_bank_screen, "give_local_figures", lambda credentials_path, groups, house_database, who: None),
                (lisp_bank_screen, "schwab_quotes", lambda credentials_path, tickers, who:
                 {ticker: lisp_bank_screen.Quote(20.0, shares=self.schwab_shares) for ticker in tickers})):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def no_bank(self, credentials_path, company, who):
        raise LispError("%s: the FDIC has no one bank for %s" % (who, company))

    def bank(self, ticker="BANK", **amounts):
        """The bank's group, the only one there is."""
        group = lisp_bank_screen.BankGroup([report_of_the_bank(**amounts)])
        group.ticker = ticker
        self.groups[:] = [group]
        return group

    def brief(self, ticker="BANK"):
        """What company-brief prints, as one line."""
        self.asking = ticker
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.run_lisp('(company-brief "creds.json" "%s")' % ticker)
        return " ".join(out.getvalue().split())


class TestABanksBrief(BankBriefTestCase):

    def test_a_bank_that_doesnt_file_with_the_sec_has_its_call_reports_figures(self):
        self.bank()
        text = self.brief()
        self.assertIn("SMALL TOWN BCORP INC, PA: 1 bank (FDIC certificate 77), with $500 million of assets, $300 million of loans, and $400 million "
                      "of deposits.", text)
        self.assertIn("Earnings: $5.0 million over four quarters (FDIC banks), 10.0% of its tangible equity. The banking alone: a return of 1.00% on "
                      "assets, costs of 60% of revenue, and 1.54% paid on deposits.", text)
        self.assertIn("Capital: tangible equity is 10.0% of tangible assets. Tangible book value grew 8.7% in a year (all shares, FDIC banks).", text)
        self.assertIn("The allowance for losses is 200% of the noncurrent loans. Commercial real estate is 145% of capital, and construction 18%.", text)
        self.assertIn("Deposits: loans are 75% of them; 20% are uninsured (an estimate), and 0.0% are brokered.", text)
        self.assertIn("What it is priced at 1.20 times its tangible book value (FDIC banks: $50 million); 12.0 times the earnings of four quarters (FDIC "
                      "banks: $5.0 million).", text)
        self.assertIn("It files no annual or quarterly reports with the SEC", text)
        self.assertIn("Read its banks' Call Reports", text)
        self.assertNotIn("Careful", text)
        self.assertNotIn("Losses on bonds", text)

    def test_the_holding_companys_figures_where_the_fed_has_them(self):
        june = datetime.date(2026, 6, 30)
        self.bank().fed = lisp_fed_holding.HoldingCompany({
            june: (2 * M, 40 * M, 0.0), datetime.date(2025, 12, 31): (3.5 * M, 38 * M, 0.0), datetime.date(2025, 6, 30): (1.5 * M, 36 * M, 0.0)})
        text = self.brief()
        self.assertIn("1.50 times its tangible book value (Fed holding company: $40 million); 15.0 times the earnings of four quarters (Fed holding "
                      "company, to 2026-06-30: $4.0 million)", text)

    def test_losses_on_bonds_and_where_it_lends(self):
        group = self.bank(SCHA=100000, SCHF=90000)              # a loss of 10 million, 7.9 after tax, on a book of 50
        group.house_prices = mock.Mock(changes={1: -2.5, 2: 0.0, 3: 0.0})
        group.delinquency = mock.Mock(late_90=1.25)
        text = self.brief()
        self.assertIn("Losses on bonds held to maturity, after tax, are 15.8% of it", text)
        self.assertIn("1.43 times what is left of it after the losses on bonds held to maturity", text)
        self.assertIn("Where it lends: house prices fell 2.5% in a year, and 1.2% of all mortgages are 90 or more days late.", text)

    def test_a_wrong_number_of_shares_is_doubted(self):
        self.schwab_shares = 1 * M
        self.bank()
        self.assertIn("Careful: FMP has its market value as $60 million, but Schwab's price and shares make it $20 million", self.brief())
        self.schwab_shares = 3 * M
        self.bank(**{lisp_bank_screen.FOUR_QUARTERS: {"NTLNLS": 0, "NETINC": 40000, "NIM": 60000, "NONII": 0, "NONIX": 10000, "EDEP": 0}})
        self.assertIn("Careful: at under 2 times its earnings, it may have another class of shares that isn't counted", self.brief())

    def test_the_bank_is_found_by_the_name_and_state_fmp_has(self):
        self.bank(ticker=None)
        self.assertIn("FDIC certificate 77", self.brief())
        self.bank(ticker=None, STALPHCR="OH")                   # (another of the name, in another state)
        self.assertIn("(Their Call Reports weren't found: the FDIC has no one bank for BANK.)", self.brief())

    def test_statements_of_years_ago_arent_used(self):
        self.bank()
        old = [dict(quarter, date=str(int(quarter["date"][:4]) - 17) + quarter["date"][4:]) for quarter in COMPANIES["LOSS"]["/stable/income-statement"]]
        with mock.patch.dict(COMPANIES["BANK"], {"/stable/income-statement": old}):
            text = self.brief()
            self.assertFalse([flag for flag in self.flags("BANK") if "It lost" in flag])
        self.assertIn("The latest statements FMP has of it are of 2009-09-30, so they aren't used.", text)
        self.assertIn("12.0 times the earnings of four quarters (FDIC banks", text)

    def test_other_companies_have_no_such_section(self):
        self.bank(ticker="GOOD")
        self.assertNotIn("FDIC certificate", self.brief("GOOD"))

    def test_which_companies_are_banks(self):
        def profile(industry, cik="1", sector="Financial Services"):
            return {"sector": sector, "industry": industry, "cik": cik}
        self.assertTrue(brief_bank.is_bank(profile("Banks - Diversified")))
        self.assertTrue(brief_bank.is_bank(profile("Financial - Mortgages", cik=None)))
        self.assertFalse(brief_bank.is_bank(profile("Financial - Credit Services")))          # (American Express has a bank, but isn't one)
        self.assertFalse(brief_bank.is_bank(profile("Widgets", cik=None, sector="Industrials")))


class TestABanksRedFlags(BankBriefTestCase):

    def test_a_sound_bank_has_none_of_its_own(self):
        self.bank()
        self.assertFalse([flag for flag in self.flags("BANK") if "market value" not in flag and "trades a day" not in flag])

    def test_every_warning_sign_has_its_flag(self):
        group = self.bank(LNRENROT=150000, LNRECONS=60000, NCLNLS=16000, DEPUNINS=250000, BRO=60000, LNLSGR=410000, EQ=30000, SCHA=100000,
                          SCHF=90000, **{lisp_bank_screen.FOUR_QUARTERS: {"NTLNLS": 9000, "NETINC": -4000, "NIM": 16000, "NONII": 4000,
                                                                          "NONIX": 15000, "EDEP": 6000}})
        group.house_prices = mock.Mock(changes={1: -2.5, 2: 0.0, 3: 0.0})
        signs = ["CRE", "construction", "reserves", "nonperforming", "uninsured", "brokered", "loans/deposits", "thin capital", "bond losses",
                 "losing money", "house prices"]
        self.assertEqual(group.warnings(), signs)               # (all there are)
        said = brief_bank.bank_red_flags(brief_bank.Bank(group, 60 * M))
        self.assertEqual(len(said), len(signs))
        for text, words in zip(said, ("commercial real estate loans are 418% of its capital. Above 300%", "construction and land loans are 109%",
                                      "allowance for loan losses ($3.0 million) is less than its loans that are already noncurrent ($16 million)",
                                      "of its loans and foreclosed property is nonperforming",
                                      "62% of its deposits are above", "15% of its deposits came through brokers",
                                      "lent more than its deposits (102% of them)", "only 6.0% of its tangible assets", "26.3% of its tangible book value",
                                      "lost $4.0 million over four quarters (FDIC banks)", "fell 2.5% in the last year")):
            self.assertIn(words, text)
        flags = self.flags("BANK")
        self.assertTrue(all(text in flags for text in said))

    def test_a_loss_told_already_isnt_told_again(self):
        group = self.bank(**{lisp_bank_screen.FOUR_QUARTERS: {"NTLNLS": 0, "NETINC": -4000, "NIM": 1, "NONII": 0, "NONIX": 0, "EDEP": 0}})
        self.assertEqual(brief_bank.bank_red_flags(brief_bank.Bank(group, 60 * M), loss_told=True), [])

    def test_a_book_value_below_zero(self):
        group = self.bank()
        group.fed = lisp_fed_holding.HoldingCompany({datetime.date(2026, 6, 30): (1 * M, 30 * M, 35 * M), datetime.date(2025, 6, 30): (1 * M, 30 * M, 0.0),
                                                     datetime.date(2025, 12, 31): (2 * M, 30 * M, 0.0)})
        self.assertIsNone(group.return_on_tangible_equity())
        self.assertEqual(group.tangible_book_growth(), (None, ""))
        self.assertIn("Nothing is left of its common stockholders' tangible book value (-$5.0 million, Fed holding company)", " ".join(self.flags("BANK")))


class TestRatings(unittest.TestCase):

    def test_the_recent_targets(self):
        recent = lisp_fmp.recent_target(3, 70.0, 9, 80.0)
        self.assertEqual((recent.average, recent.count, recent.period), (70.0, 3, "last quarter"))
        recent = lisp_fmp.recent_target(0, 0, 4, 80.0)
        self.assertEqual((recent.average, recent.count, recent.period), (80.0, 4, "last year"), "none last quarter: the year's")
        self.assertIsNone(lisp_fmp.recent_target(0, 0, 0, 0), "none in a year")
        self.assertIsNone(lisp_fmp.recent_target(None, None, None, None))

    def test_each_firm_by_its_latest_rating_in_the_last_year(self):
        grades = [{"date": "2026-11-01", "gradingCompany": "A", "newGrade": "Buy"}, {"date": "2026-01-01", "gradingCompany": "A", "newGrade": "Sell"},
                  {"date": "2026-05-01", "gradingCompany": "B", "newGrade": "Sector Perform"},
                  {"date": "2026-05-01", "gradingCompany": "C", "newGrade": "Speculative Hold"},
                  {"date": "2025-05-01", "gradingCompany": "D", "newGrade": "Buy"}]
        self.assertEqual(lisp_fmp.rating_counts(grades, TODAY), {"firms": 3, "buy": 1, "hold": 1, "sell": 0, "other": 1})


if __name__ == "__main__":
    unittest.main()
