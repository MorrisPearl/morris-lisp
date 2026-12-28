"""small-bank-screen and mutual-banks (lisp_bank_screen.py), with a fake FDIC, SEC, Schwab, and database -- no network.

The fake FDIC has these holding companies (amounts in the FDIC's thousands of dollars):

  ALPHA BCORP INC (PA)      two banks, $600 and $400 million: the SEC's Alpha Bancorp, ticker ALPH
  ALPHA BCORP INC (TX)      another of the same name, $300 million: not the SEC's (whose assets and state are the PA one's)
  BETA FINANCIAL CORP (OH)  one bank, $500 million, heavy in commercial real estate and losing money: BETA
  GAMMA BCORP MHC (NY)      a mutual holding company's bank, $200 million: its middle company, Gamma Bancorp, trades
  OLD NAME HOLDING CO (VA)  $800 million, whose stock trades under a new name, NWNM (matched by size and state)
  TOKYO BANK LTD (abroad)   a bank owned abroad, $300 million: never its owner's stock
  HUGE BCORP (NC)           $5 billion: more than :most-assets
  Delta Savings Bank (MA)   a mutual with no holding company, $250 million
  Epsilon Bank (OK)         no holding company; the SEC doesn't list its stock, ZETA: only Schwab's name for it says whose it is
  THETA BCORP INC (IA)      $400 million, whose stock, THTA, trades over the counter and is only in FMP's list
  THETA BCORP INC (KS)      another of the same name, $350 million: not THTA, which FMP says is in Iowa
"""

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase
from lisp_core import LispError

import datetime
import sqlite3

import lisp_bank_screen as screen
import lisp_fdic
import lisp_fed_holding
import lisp_financial_peers
import lisp_fmp
import lisp_hmda
import lisp_mortgage_delinquency
import lisp_schwab
import lisp_sec

REPORT_DATE = "20260930"
THOUSAND = 1000


def report(cert, name, state, holder, holder_id, holder_state, assets, **amounts):
    """One bank's Call Report, as the FDIC's API gives it: amounts in thousands, the rest ordinary for a sound bank
    unless given."""
    record = {"CERT": cert, "NAME": name, "CITY": "Town", "STALP": state, "NAMEHCR": holder, "RSSDHCR": holder_id,
              "STALPHCR": holder_state, "REPDTE": REPORT_DATE, "ASSET": assets, "INTANGW": 0.0, "INTANMSR": 0.0}
    ordinary = {"EQ": 0.10 * assets, "INTAN": 0.0, "LNLSGR": 0.70 * assets, "LNATRES": 0.01 * assets,
                "NCLNLS": 0.004 * assets, "ORE": 0.0, "NTLNLS": 0.0006 * assets, "NETINC": 0.0075 * assets,
                "NIM": 0.024 * assets, "NONII": 0.006 * assets, "NONIX": 0.018 * assets, "EDEP": 0.012 * assets, "DEP": 0.85 * assets,
                "DEPUNINS": 0.25 * assets, "BRO": 0.0, "RBC": 0.11 * assets, "LNRECONS": 0.03 * assets,
                "LNREMULT": 0.03 * assets, "LNRENROT": 0.10 * assets, "LNCOMRE": 0.0, "SCHA": 0.0, "SCHF": 0.0}
    ordinary.update(amounts)
    record.update(ordinary)
    return record


REPORTS = [
    report(1, "Alpha Bank", "PA", "ALPHA BCORP INC", "100", "PA", 600000),
    report(2, "Alpha Bank West", "PA", "ALPHA BCORP INC", "100", "PA", 400000),
    report(3, "Alpha Bank of Texas", "TX", "ALPHA BCORP INC", "300", "TX", 300000),
    report(4, "Beta Bank", "OH", "BETA FINANCIAL CORP", "200", "OH", 500000,
           LNRENROT=0.25 * 500000, LNRECONS=0.08 * 500000, NETINC=-1000.0, NCLNLS=0.03 * 500000),
    report(5, "Gamma Savings Bank", "NY", "GAMMA BCORP MHC", "400", "NY", 200000),
    report(6, "Newname Bank", "VA", "OLD NAME HOLDING CO", "600", "VA", 800000),
    report(7, "Tokyo Bank USA", "NY", "TOKYO BANK LTD", "700", "0", 300000),
    report(8, "Huge Bank", "NC", "HUGE BCORP", "800", "NC", 5000000),
    report(9, "Delta Savings Bank", "MA", "", "0", "", 250000),
    report(10, "Epsilon Bank", "OK", "", "0", "", 150000),
    report(11, "Theta Bank", "IA", "THETA BCORP INC", "1100", "IA", 400000),
    report(12, "Theta Bank of Kansas", "KS", "THETA BCORP INC", "1200", "KS", 350000),
]
MUTUAL_CERTS = [9]
NEW_BANK_CERT = 10                      # Epsilon Bank opened this year: it has no reports from last year


def income_share(date):
    """A report's income for the year to date, as a share of that of REPORT_DATE (three quarters of 2026): last year the
    banks earned half as much a quarter, so the whole of 2025 is 4/3 of a half, and its first three quarters a half."""
    return {REPORT_DATE: 1.0, "20251231": 0.5 * 4 / 3, "20250930": 0.5}[date]


YEAR_BEFORE_SHARE = 0.9                 # a year before, the banks' equity and deposits were this part of what they are now


def report_on(report, date):
    """A bank's report on another date: its income for the year to that date, and its equity and deposits then."""
    then = 1.0 if date == REPORT_DATE else YEAR_BEFORE_SHARE
    return dict(report, REPDTE=date, EQ=report["EQ"] * then, DEP=report["DEP"] * then,
                **{field: report[field] * income_share(date) for field in ("NETINC", "NTLNLS", "EDEP")})


def latest_reports():
    """The banks' latest reports, with their income over the last four quarters."""
    return screen.latest_call_reports("creds.json", "test")

# The SEC's companies with tickers: (cik, name, ticker, exchange), and what its frames have for each: state, assets,
# stockholders' equity, goodwill, and shares.
SEC_COMPANIES = [
    (11, "Alpha Bancorp, Inc.", "ALPH", "OTC", "PA", 1.01e9, 120e6, 10e6, 10e6),
    (12, "BETA FINANCIAL CORP /OH/", "BETA", "Nasdaq", "OH", 0.5e9, 45e6, 0.0, 5e6),
    (13, "Gamma Bancorp, Inc.", "GAMB", "Nasdaq", "NY", 0.2e9, 30e6, 0.0, 2e6),
    (14, "Newname Financial Corp", "NWNM", "Nasdaq", "VA", 0.805e9, 90e6, None, 6e6),
    (15, "Tokyo Bank Ltd", "TKB", "NYSE", None, None, None, None, None),
    (16, "Huge Bancorp", "HUGE", "NYSE", "NC", 5e9, 500e6, 0.0, 50e6),
]
# What the SEC has for a year before: {cik: (stockholders' equity, goodwill, shares)}. Beta's shares have split 2 for 1 since.
SEC_YEAR_BEFORE = {11: (100e6, 10e6, 10e6), 12: (44e6, 0.0, 2.5e6), 13: (28e6, 0.0, 2e6), 14: (80e6, None, 6e6)}
# The database's stocks: (ticker, industry, market cap, last price).
DATABASE_STOCKS = [("ALPH", "Bank", 99e6, 9.9), ("BETA", "Bank", 30e6, 6.0), ("GAMB", "Thrift", 20e6, 10.0),
                   ("NWNM", "Bank (Regional)", 72e6, 12.0), ("HUGE", "Bank", 600e6, 12.0),
                   ("ZETA", "Bank", 15e6, 30.0)]


def frame_answer(index):
    """The SEC's frame of one concept: index into the facts of SEC_COMPANIES (4 assets, 5 equity, 6 goodwill, 8
    shares)."""
    data = [{"cik": c[0], "entityName": c[1], "loc": "US-" + c[4], "end": "2026-09-30", "val": c[index]}
            for c in SEC_COMPANIES if c[index] is not None and c[4] is not None]
    return {"data": data}


def frame_a_year_before(index):
    """The same, of a year before: index into the facts of SEC_YEAR_BEFORE."""
    return {"data": [{"cik": cik, "entityName": "", "end": "2025-09-30", "val": facts[index]} for cik, facts in SEC_YEAR_BEFORE.items()
                     if facts[index] is not None]}


def fake_sec_download(url, credentials_path, who):
    if url.endswith("CY2025Q3I.json"):
        for index, concept in enumerate(("StockholdersEquity", "Goodwill", "CommonStockSharesOutstanding")):
            if "/%s/" % concept in url:
                return frame_a_year_before(index)
    if url == lisp_sec.TICKERS_EXCHANGE_URL:
        return {"fields": ["cik", "name", "ticker", "exchange"], "data": [list(c[:4]) for c in SEC_COMPANIES]}
    if "/StockholdersEquity/" in url:
        return frame_answer(6)
    if "/Assets/" in url:
        return frame_answer(5)
    if "/Goodwill/" in url:
        return frame_answer(7)
    if "/EntityCommonStockSharesOutstanding/" in url or "/CommonStockSharesOutstanding/" in url:
        return frame_answer(8)
    raise LispError("%s: HTTP 404 for %s" % (who, url))


def fake_fdic_records(credentials_path, dataset, params, who):
    if dataset == "sod":                    # (Alpha's branches are in one county, Beta's in another)
        if params.get("limit") == 1:
            return [{"YEAR": 2026}]
        return [{"CERT": 1, "STCNTYBR": 34003, "DEPSUMBR": 100}, {"CERT": 4, "STCNTYBR": 34009, "DEPSUMBR": 100}]
    if dataset == "financials" and params.get("limit") == 1:
        return [{"REPDTE": REPORT_DATE}]
    if dataset == "financials":
        date = params["filters"].split(":")[1]
        return [report_on(r, date) for r in REPORTS if date == REPORT_DATE or r["CERT"] != NEW_BANK_CERT]
    if dataset == "institutions":
        return [{"CERT": c} for c in MUTUAL_CERTS]
    raise AssertionError("unexpected FDIC request: %s %s" % (dataset, params))


# 11 am in New York on Wednesday, December 9, 2026, in milliseconds since 1970 (as Schwab gives a quote's time)
QUOTE_TIME = int(datetime.datetime(2026, 12, 9, 16, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)

TRADE_TIME = QUOTE_TIME - 24 * 60 * 60 * 1000       # the day before


OTC_TIERS = {}                                  # the OTC tiers Schwab gives, by ticker (none, unless a test gives some)
MARKET_VALUES = {}                              # the market values Schwab has, by ticker (none, unless a test gives some)


def schwab_answer(credentials_path, path, who, params):
    """Schwab's quotes: ZETA, a bank the SEC doesn't list, is named Epsilon Bank (so its ticker goes to that bank). And its
    fundamental data, which has the market values."""
    if path.endswith("/instruments"):
        return {"instruments": [{"symbol": t, "fundamental": {"symbol": t, "marketCap": MARKET_VALUES[t]}}
                                for t in params["symbol"].split(",") if t in MARKET_VALUES]}
    quotes = {"ALPH": (10.0, 9.8, 10.2, 10e6, 2000, "Alpha Bancorp Inc"),
              "ZETA": (31.0, 30.0, 32.0, 1e6, 500, "Epsilon Bank")}
    answer = {}
    for symbol in params["symbols"].split(","):
        if symbol in quotes:
            last, bid, ask, shares, volume, description = quotes[symbol]
            answer[symbol] = {"quote": {"lastPrice": last, "closePrice": last, "bidPrice": bid, "askPrice": ask, "bidSize": 100,
                                        "askSize": 100, "quoteTime": QUOTE_TIME, "tradeTime": TRADE_TIME},
                              "fundamental": {"sharesOutstanding": shares, "avg10DaysVolume": volume, "avg1YearVolume": volume / 2},
                              "reference": {"description": description}}
            if symbol in OTC_TIERS:
                answer[symbol]["reference"].update(exchangeName="OTC Markets", otcMarketTier=OTC_TIERS[symbol])
    return answer


# FMP's list of banks that trade over the counter: Theta; ALPH, which the SEC lists too; and one of a name no bank has.
FMP_BANKS = [{"symbol": "THTA", "companyName": "Theta Bancorp, Inc.", "price": 20.0, "marketCap": 30e6},
             {"symbol": "ALPH", "companyName": "Alpha Bancorp, Inc.", "price": 10.0, "marketCap": 250e6},
             {"symbol": "GONE", "companyName": "Failed Bancorp", "price": 0.01, "marketCap": 1e3}]


def fake_fmp_list(credentials_path, path, parameters, who, cache_hours=24):
    if path == "/stable/company-screener":
        return FMP_BANKS
    if path == "/stable/profile" and parameters["symbol"] == "THTA":
        return [{"symbol": "THTA", "city": "Ames", "state": "IA"}]
    raise AssertionError("unexpected FMP request: %s %s" % (path, parameters))


def no_delinquency(who):
    raise LispError("%s: the CFPB's figures aren't read in these tests" % who)


class FakeDelinquency:
    """In place of lisp_mortgage_delinquency's Delinquency: Bergen (34003) and Sussex (34009 here) counties' latest figures."""
    latest = "2026-03"
    FIGURES = {"34003": (1.2, 0.8, 0.3), "34009": (2.0, 1.5, -0.2)}

    def latest_figures(self, county):
        return (*self.FIGURES.get(county, (None, None, None)), None)


class BankScreenTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        self.database = os.path.join(folder, "financial_data.db")
        connection = sqlite3.connect(self.database)
        connection.execute("CREATE TABLE ticker_industry (ticker TEXT, industry TEXT)")
        connection.execute("CREATE TABLE stock_returns (ticker TEXT, market_cap REAL, end_price REAL, end_date TEXT, "
                           "dividend REAL)")
        for ticker, industry, cap, price in DATABASE_STOCKS:
            connection.execute("INSERT INTO ticker_industry VALUES (?, ?)", (ticker, industry))
            connection.execute("INSERT INTO stock_returns VALUES (?, ?, ?, '2026-12-08', 0)", (ticker, cap, price))
        connection.commit()
        connection.close()
        for target, name, fake in ((lisp_fdic, "fdic_records", fake_fdic_records),
                                   (lisp_sec, "sec_download", fake_sec_download),
                                   (lisp_schwab, "api_get", schwab_answer),
                                   (lisp_schwab, "new_york_now", lambda: datetime.datetime(2026, 12, 9, 11, 0)),
                                   (lisp_fmp, "fmp_list", fake_fmp_list),
                                   (lisp_fed_holding, "holding_companies", lambda credentials_path, who: {}),
                                   (lisp_mortgage_delinquency, "delinquency", no_delinquency)):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.env_set("db", self.database)

    def env_set(self, name, value):
        self.env[name] = lisp_core.LispString(value)

    def screen_rows(self, source):
        """The table a Lisp call returns, as a list of dicts, one per row."""
        table = self.run_lisp(source)
        columns = [(str(pair.car), pair.cdr.items) for pair in lisp_core.pairs_to_list(table)]
        count = len(columns[0][1]) if columns else 0
        return [{name: (str(values[i]) if isinstance(values[i], lisp_core.LispString) else values[i])
                 for name, values in columns} for i in range(count)]


class TestBankGroups(BankScreenTestCase):

    def test_a_holding_companys_banks_are_added_up(self):
        groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        alpha = groups[1]
        self.assertEqual(alpha.certs, [1, 2])
        self.assertEqual(alpha.assets, 1000000 * THOUSAND)
        self.assertEqual(alpha.state, "PA")
        self.assertEqual(groups[9].name, "Delta Savings Bank")      # (no holding company: the bank's own name)

    def test_income_is_of_the_last_four_quarters(self):
        groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        # three quarters at 0.25% of assets a quarter, and the last quarter of 2025 at half that
        self.assertAlmostEqual(groups[1].measures()["return-on-assets"], 3 * 0.0025 + 0.5 * 0.0025)

    def test_a_new_banks_income_is_put_at_a_years_rate(self):
        groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        self.assertAlmostEqual(groups[NEW_BANK_CERT].measures()["return-on-assets"], 0.0075 * 4 / 3)

    def test_a_december_report_is_the_four_quarters(self):
        december = {"REPDTE": "20251231", "NETINC": 8.0}
        self.assertEqual(screen.four_quarters_income(december, None, None)["NETINC"], 8.0)

    def test_a_bank_owned_abroad_is_foreign(self):
        groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        self.assertTrue(groups[7].foreign)
        self.assertFalse(groups[1].foreign)
        self.assertFalse(groups[9].foreign)

    def test_warning_signs(self):
        groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        self.assertEqual(groups[1].warnings(), [])
        # Beta: CRE (3% + 3% + 25% of assets on 11% of capital = 282%? no: 8% + 3% + 25% = 36% / 11% = 327%), the
        # allowance less than the noncurrent loans, noncurrent loans 3% of loans... and a loss
        self.assertEqual(groups[4].warnings(), ["CRE", "reserves", "nonperforming", "losing money"])


class TestCapital(BankScreenTestCase):

    def test_a_bank_under_the_simpler_rule_has_tier_1_capital_and_the_allowance(self):
        self.assertEqual(lisp_fdic.risk_based_capital({"RBC": 55.0, "RBCT1": 50.0, "LNATRES": 4.0}), 55.0)
        self.assertEqual(lisp_fdic.risk_based_capital({"RBC": 0, "RBCT1": 50.0, "LNATRES": 4.0}), 54.0)
        self.assertIsNone(lisp_fdic.risk_based_capital({"RBC": None}))
        reports = [dict(r, RBC=0, RBCT1=r["RBC"] - r["LNATRES"]) for r in REPORTS]
        with mock.patch.dict(globals(), REPORTS=reports):
            groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        self.assertEqual(groups[4].warnings(), ["CRE", "reserves", "nonperforming", "losing money"])        # (as in test_warning_signs)


class TestMatching(BankScreenTestCase):

    def groups_with_tickers(self):
        return {g.certs[0]: g for g in screen.banks_with_tickers("creds.json", self.database, False, "test")[0]}

    def test_a_name_two_holding_companies_share_goes_to_the_one_of_the_right_size(self):
        groups = self.groups_with_tickers()
        self.assertEqual(groups[1].ticker, "ALPH")
        self.assertIsNone(groups[3].ticker)

    def test_a_mutual_holding_companys_bank_has_its_middle_companys_ticker(self):
        self.assertEqual(self.groups_with_tickers()[5].ticker, "GAMB")

    def test_a_bank_stock_with_another_name_is_found_by_size_and_state(self):
        self.assertEqual(self.groups_with_tickers()[6].ticker, "NWNM")

    def test_a_bank_owned_abroad_isnt_its_owners_stock(self):
        self.assertIsNone(self.groups_with_tickers()[7].ticker)

    def test_the_state_at_the_end_of_an_sec_name_is_left_out(self):
        self.assertEqual(screen.matching_name("BROADWAY FINANCIAL CORP DE"), screen.matching_name("Broadway Financial"))
        self.assertEqual(screen.matching_name("GREENE COUNTY BCORP MHC"), screen.matching_name("Greene County Bancorp"))

    def test_banks_the_sec_doesnt_list_are_named_by_schwab(self):
        groups = {g.certs[0]: g for g in screen.banks_with_tickers("creds.json", self.database, True, "test")[0]}
        self.assertEqual(groups[10].ticker, "ZETA")

    def test_banks_only_fmp_lists_are_found_by_its_name_and_state(self):
        groups = self.groups_with_tickers()
        self.assertEqual(groups[11].ticker, "THTA")
        self.assertIsNone(groups[12].ticker)                # (Theta of Kansas)
        self.assertNotIn("GONE", [g.ticker for g in groups.values()])

    def test_without_fmp_the_screen_carries_on_and_says_so(self):
        def refuse(*args, **options):
            raise LispError("small-bank-screen: no fmp_api_key in creds.json")
        with mock.patch.object(lisp_fmp, "fmp_list", refuse), mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            groups = self.groups_with_tickers()
        self.assertIn("banks that trade over the counter wasn't read", out.getvalue())
        self.assertEqual(groups[1].ticker, "ALPH")
        self.assertIsNone(groups[11].ticker)

    def test_if_fmp_doesnt_give_the_states_the_screen_carries_on_and_says_so(self):
        def no_profiles(credentials_path, path, parameters, who, cache_hours=24):
            if path == "/stable/profile":
                raise LispError("small-bank-screen: FMP says too many requests")
            return FMP_BANKS
        with mock.patch.object(lisp_fmp, "fmp_list", no_profiles), mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            groups = self.groups_with_tickers()
        self.assertIn("didn't say which states", out.getvalue())
        self.assertIsNone(groups[11].ticker)
        self.assertEqual(groups[1].ticker, "ALPH")


class TestTheHoldingCompanysFigures(BankScreenTestCase):
    """The earnings and book value behind a stock are its holding company's, which are less than its banks'."""

    def group(self, cert, fed_equity=None, fed_income=None):
        """The group with a bank, matched to its ticker, and given a holding company with that equity and four quarters' income."""
        found = {c: g for g in screen.banks_with_tickers("creds.json", self.database, False, "test")[0] for c in g.certs}[cert]
        if fed_equity is not None:
            june = datetime.date(2026, 6, 30)
            found.fed = mock.Mock()
            found.fed.latest_equity.return_value = (fed_equity, 0.0, june)
            found.fed.four_quarters.return_value = None if fed_income is None else (fed_income, june)
        return found

    def test_an_sec_filers_earnings_are_the_holding_companys(self):
        # Alpha's banks earned 8.75 million; the holding company, which pays interest on its debt, 6.
        alpha = self.group(1, fed_equity=112e6, fed_income=6e6)
        self.assertEqual(alpha.earnings(), (6e6, "Fed holding company, to 2026-06-30"))
        self.assertEqual(alpha.tangible_book(), (110e6, "SEC holding company"))
        row = dict(zip(screen.SCREEN_COLUMNS, screen.screen_row(alpha, screen.Quote(12.0, shares=10e6))))
        self.assertEqual(row["price/earnings"], 20.0)               # 120 million over 6, not over 8.75
        self.assertEqual(row["return on tangible equity %"], round(100 * 6 / 110, 2))
        self.assertEqual(row["earnings from"], "Fed holding company, to 2026-06-30")

    def test_without_the_feds_figures_the_earnings_and_return_are_the_banks(self):
        alpha = self.group(1)
        earnings, source = alpha.earnings()
        self.assertAlmostEqual(earnings, 8.75e6)
        self.assertEqual(source, "FDIC banks")
        self.assertAlmostEqual(alpha.return_on_tangible_equity(), 8.75 / 100)       # (over the banks' equity, not the SEC's book)

    def test_a_bank_that_doesnt_file_with_the_sec_has_its_holding_companys_book(self):
        theta = self.group(11, fed_equity=30e6, fed_income=2e6)
        self.assertEqual(theta.tangible_book(), (30e6, "Fed holding company"))
        self.assertEqual(theta.earnings()[0], 2e6)

    def test_a_mutual_holding_companys_own_figures_arent_the_stocks(self):
        gamma = self.group(5, fed_equity=30e6, fed_income=0.5e6)     # (GAMMA BCORP MHC owns only part of Gamma Bancorp)
        self.assertEqual(gamma.earnings()[1], "FDIC banks")

    def test_nor_are_those_of_a_company_of_another_size(self):
        alpha = self.group(1, fed_equity=50e6, fed_income=3e6)       # (the SEC has 110 million of tangible book)
        self.assertEqual(alpha.earnings()[1], "FDIC banks")

    def test_a_holding_company_that_loses_money_has_the_warning_sign(self):
        self.assertIn("losing money", self.group(1, fed_equity=110e6, fed_income=-1e6).warnings())


class TestGrowthInBookValue(BankScreenTestCase):

    def growth_of(self, ticker):
        row = next(r for r in self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f)') if r["ticker"] == ticker)
        return row["tangible book growth 1yr %"], row["book growth from"]

    def test_a_shares_book_value_from_the_sec(self):
        # Alpha: 110 million of tangible book on 10 million shares, from 90 million on as many
        self.assertEqual(self.growth_of("ALPH"), (22.22, "per share, SEC"))

    def test_a_split_the_database_lists_is_allowed_for(self):
        connection = sqlite3.connect(self.database)
        connection.execute("CREATE TABLE stock_splits (ticker TEXT, date TEXT, numerator REAL, denominator REAL)")
        connection.executemany("INSERT INTO stock_splits VALUES (?, ?, ?, ?)",
                               [("BETA", "2026-03-02", 2, 1), ("BETA", "2025-03-03", 3, 1), ("BETA", "2026-11-02", 3, 1)])   # (one in the year)
        connection.commit()
        connection.close()
        self.assertEqual(self.growth_of("BETA"), (round(100 * (45 / 44 - 1), 2), "per share, SEC"))

    def test_a_split_it_doesnt_list_is_not_taken_for_a_fall(self):
        self.assertEqual(self.growth_of("BETA"), (11.11, "all shares, FDIC banks"))        # (its banks' equity: 1 over 0.9)

    def test_goodwill_the_sec_hasnt_is_the_banks(self):
        """Newname, which bought a bank, has $90 million of equity at the SEC and no goodwill there; its bank's Call Report has 30."""
        reports = [dict(r, INTAN=36000, INTANGW=30000, INTANMSR=2000) if r["CERT"] == 6 else r for r in REPORTS]
        with mock.patch.dict(globals(), REPORTS=reports):
            groups = {g.certs[0]: g for g in screen.banks_with_tickers("creds.json", self.database, False, "test")[0]}
        self.assertEqual(groups[6].tangible_book(), (56e6, "SEC holding company"))         # 90 less 30, and 4 of other intangible assets
        self.assertAlmostEqual(groups[6].tangible_book_growth()[0], 56 / 46 - 1)           # (from 80 less the same, on as many shares)
        self.assertEqual(groups[1].tangible_book(), (110e6, "SEC holding company"))        # Alpha's goodwill, 10, is the SEC's

    def test_one_amount_for_all_the_intangible_assets(self):
        call_report = {"INTAN": 5e6, "INTANGW": 4e6, "INTANMSR": 0.5e6}
        self.assertEqual(screen.SecBook(100e6, None, None, 30e6, 1e6).tangible(call_report), 70e6)      # all of it, given as one
        self.assertEqual(screen.SecBook(100e6, 20e6, 8e6, 30e6, 1e6).tangible(call_report), 72e6)       # goodwill by itself comes first
        self.assertEqual(screen.SecBook(100e6, 20e6, None, None, 1e6).tangible(call_report), 79.5e6)    # the banks' others: 5 less 4 and 0.5
        self.assertEqual(screen.SecBook(100e6, None, None, None, 1e6).tangible(call_report), 95.5e6)    # both the banks'

    def test_a_bank_that_doesnt_file_with_the_sec_has_the_growth_of_all_its_shares(self):
        groups = {g.certs[0]: g for g in screen.banks_with_tickers("creds.json", self.database, False, "test")[0]}
        theta = groups[11]
        self.assertAlmostEqual(theta.tangible_book_growth()[0], 1 / 0.9 - 1)
        theta.fed = lisp_fed_holding.HoldingCompany({datetime.date(2026, 6, 30): (1e6, 33e6, 1e6), datetime.date(2025, 6, 30): (1e6, 26e6, 1e6)})
        growth, source = theta.tangible_book_growth()
        self.assertAlmostEqual(growth, 32 / 25 - 1)
        self.assertEqual(source, "all shares, Fed holding company")

    def test_a_new_bank_has_none(self):
        groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        self.assertEqual(groups[NEW_BANK_CERT].tangible_book_growth(), (None, ""))

    def test_a_sale_or_purchase_of_shares_is_not_a_split(self):
        self.assertAlmostEqual(screen.growth_per_share(300, 15, 200, 10), 0.0)             # shares sold at their book value
        self.assertIsNone(screen.growth_per_share(200, 20, 200, 10))                       # as much in all, twice the shares
        self.assertIsNone(screen.growth_per_share(200, 1, 200, 10))                        # a reverse split
        self.assertIsNone(screen.growth_per_share(200, 10, 200, None))


class TestDepositCost(BankScreenTestCase):

    def test_the_interest_paid_over_the_average_deposits(self):
        groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        # three quarters at 0.4% of assets and the last of 2025 at half that, over deposits that grew from 0.765 to 0.85 of assets
        self.assertAlmostEqual(groups[1].measures()["deposit-cost"], (0.012 + 0.002) / ((0.85 + 0.765) / 2))

    def test_a_new_banks_is_over_its_deposits_now(self):
        groups = {g.certs[0]: g for g in screen.bank_groups(latest_reports())}
        self.assertAlmostEqual(groups[NEW_BANK_CERT].measures()["deposit-cost"], 0.012 * 4 / 3 / 0.85)


class TestDaysToBuy(BankScreenTestCase):

    def test_a_fifth_of_what_trades_in_a_day_of_the_last_year(self):
        rows = {r["ticker"]: r for r in self.screen_rows('(small-bank-screen "creds.json" :database db)')}
        self.assertEqual(rows["ALPH"]["days to buy"], 50.0)                # 100,000 over a fifth of 1,000 shares a day at 10
        self.assertTrue(math.isnan(rows["BETA"]["days to buy"]))           # (its price is the database's, which has no volume)
        rows = {r["ticker"]: r for r in self.screen_rows('(small-bank-screen "creds.json" :database db :to-buy 1e6)')}
        self.assertEqual(rows["ALPH"]["days to buy"], 500.0)

    def test_without_a_years_volume_it_goes_by_ten_days(self):
        self.assertAlmostEqual(screen.days_to_buy(screen.Quote(10.0, volume=5000), 1e5), 10.0)


class TestBondLosses(BankScreenTestCase):
    """Losses on bonds held to maturity, which the book value doesn't show."""

    def alpha_row(self, cost, value):
        reports = [dict(r, SCHA=cost, SCHF=value) if r["CERT"] == 1 else r for r in REPORTS]
        with mock.patch.dict(globals(), REPORTS=reports):
            rows = self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f)')
        return next(row for row in rows if row["ticker"] == "ALPH")

    def test_the_loss_after_tax_is_taken_from_the_book(self):
        row = self.alpha_row(100000, 80000)         # a loss of 20 million, 15.8 after tax at 21%, on a tangible book of 110
        self.assertEqual(row["bond losses/tangible book %"], round(100 * 15.8 / 110, 2))
        self.assertEqual(row["price/tangible book"], round(99 / 110, 3))
        self.assertEqual(row["price/book after bond losses"], round(99 / (110 - 15.8), 3))
        self.assertIn("bond losses", row["warning signs"])

    def test_a_small_loss_isnt_a_warning_sign(self):
        self.assertNotIn("bond losses", self.alpha_row(100000, 95000)["warning signs"])

    def test_bonds_worth_more_than_they_cost_add_to_the_book(self):
        row = self.alpha_row(100000, 110000)
        self.assertLess(row["price/book after bond losses"], row["price/tangible book"])

    def test_a_loss_of_more_than_the_book_leaves_no_ratio(self):
        self.assertTrue(math.isnan(self.alpha_row(400000, 200000)["price/book after bond losses"]))


class TestMarketCapCheck(unittest.TestCase):

    def test_the_shares_of_every_class_are_counted(self):
        """Schwab's number of shares is of one class, and its market value of all: Bank of Utica's 50,000 that vote, and 200,000 that don't."""
        self.assertEqual(screen.all_shares({"sharesOutstanding": 50000, "marketCap": 125e6}, 500.0), 250000)
        self.assertEqual(screen.all_shares({"sharesOutstanding": 50000, "marketCap": 26e6}, 500.0), 50000)       # (about the same: one class)
        self.assertEqual(screen.all_shares({"sharesOutstanding": 50000, "marketCap": 20e6}, 500.0), 50000)
        self.assertEqual(screen.all_shares({"sharesOutstanding": 50000, "marketCap": 0.0}, 500.0), 50000)        # (Schwab hasn't it)
        self.assertEqual(screen.all_shares({"sharesOutstanding": 0, "marketCap": 125e6}, 500.0), 250000)
        self.assertIsNone(screen.all_shares({}, 500.0))

    def test_market_values_that_agree_need_no_note(self):
        self.assertEqual(screen.market_cap_check(100e6, 8e6, 110e6, "Schwab"), "")
        self.assertEqual(screen.market_cap_check(100e6, 8e6, None, "Schwab"), "")

    def test_what_looks_wrong_is_said(self):
        self.assertEqual(screen.market_cap_check(100e6, 8e6, 250e6, "Schwab"), "FMP has $250.0M")
        self.assertEqual(screen.market_cap_check(100e6, 8e6, 100e6, "FMP"), "only FMP's")
        self.assertEqual(screen.market_cap_check(None, 8e6, 250e6, "Schwab"), "no share count; FMP has $250.0M")

    def test_a_price_under_twice_the_earnings_is_doubted(self):
        # Bank of Utica: Schwab and FMP agree, but count only the shares that vote
        self.assertIn("some shares not counted?", screen.market_cap_check(34e6, 50e6, 34e6, "Schwab"))
        self.assertEqual(screen.market_cap_check(34e6, -50e6, 34e6, "Schwab"), "")


class TestHousePricesInTheScreen(BankScreenTestCase):

    def setUp(self):
        super().setUp()
        for name, fake in (("lenders_by_rssd", lambda who: {}), ("latest_year", lambda who: 2025)):
            patcher = mock.patch.object(lisp_hmda, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_falling_house_prices_are_a_warning_sign(self):
        houses = os.path.join(os.path.dirname(self.database), "houses.db")
        connection = sqlite3.connect(houses)
        with open(os.path.join(os.path.dirname(__file__), "..", "..", "cloudflare", "schwab-updater", "house-schema.sql")) as schema:
            connection.executescript(schema.read())
        connection.execute("INSERT INTO places VALUES (1, 'us', 'United States', NULL, NULL, NULL)")
        connection.execute("INSERT INTO house_prices VALUES (1, '2026-11', 100)")
        for place, fips, now in ((2, "34003", 104.0), (3, "34009", 95.0)):
            connection.execute("INSERT INTO places VALUES (?, 'county', 'A', 'NJ', ?, NULL)", (place, fips))
            connection.executemany("INSERT INTO house_prices VALUES (?, ?, ?)", [(place, "2025-11", 100), (place, "2026-11", now)])
        connection.commit()
        connection.close()
        self.env_set("houses", houses)
        rows = self.screen_rows('(small-bank-screen "creds.json" :database db :house-database houses)')
        by_ticker = {row["ticker"]: row for row in rows}
        self.assertEqual(by_ticker["ALPH"]["house prices 1yr %"], 4.0)
        self.assertEqual(by_ticker["BETA"]["house prices 1yr %"], -5.0)
        self.assertIn("house prices", by_ticker["BETA"]["warning signs"])
        self.assertNotIn("house prices", by_ticker["ALPH"]["warning signs"])


class TestMortgageDelinquencyInTheScreen(BankScreenTestCase):

    def setUp(self):
        super().setUp()
        for target, name, fake in ((lisp_hmda, "lenders_by_rssd", lambda who: {}), (lisp_hmda, "latest_year", lambda who: 2025),
                                   (lisp_mortgage_delinquency, "delinquency", lambda who: FakeDelinquency())):
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_each_bank_has_the_delinquency_where_its_branches_are(self):
        rows = self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f)')
        by_ticker = {row["ticker"]: row for row in rows}
        self.assertEqual(by_ticker["ALPH"]["mortgages 30-89 days late %"], 1.2)
        self.assertEqual(by_ticker["ALPH"]["mortgages 90+ days late %"], 0.8)
        self.assertEqual(by_ticker["BETA"]["mortgages 90+ days late %"], 1.5)
        self.assertEqual(by_ticker["BETA"]["mortgages 90+ change 1yr"], -0.2)

    def test_without_the_cfpbs_figures_the_columns_are_empty_and_it_says_so(self):
        with mock.patch.object(lisp_mortgage_delinquency, "delinquency", no_delinquency), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            rows = self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f)')
        self.assertIn("no mortgage delinquency", out.getvalue())
        self.assertTrue(all(row["mortgages 90+ days late %"] is None for row in rows))


class TestSchwabNames(unittest.TestCase):

    def test_a_name_schwab_cuts_off_after_20_characters(self):
        self.assertTrue(screen.schwab_name_is("FIRST BANKERS TRUSTS", "FIRST BANKERS TRUSTSHARES INC"))
        self.assertTrue(screen.schwab_name_is("MADISON CNTY FINL IN", "MADISON COUNTY FINANCIAL INC"))

    def test_other_banks_are_not_it(self):
        self.assertFalse(screen.schwab_name_is("MADISON CNTY FINL IN", "Morton Community Bank"))
        self.assertFalse(screen.schwab_name_is("MADISON CNTY FINL IN", "MADISON COUNTY COMMUNITY BANCSHARES CORP"))
        self.assertFalse(screen.schwab_name_is("FIRST BANKERS TRUSTS", "FBT BANCSHARES INC"))

    def test_a_short_name_is_whole(self):
        self.assertTrue(screen.schwab_name_is("ZETA BANCORP", "Zeta Bancorp Inc"))
        self.assertFalse(screen.schwab_name_is("ZETA BANCORP", "Zeta Bancorp of Ohio"))


class TestScreen(BankScreenTestCase):

    def test_the_screen_has_the_small_banks_with_tickers_cheapest_first(self):
        rows = self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f)')
        self.assertEqual([r["ticker"] for r in rows], ["BETA", "GAMB", "THTA", "NWNM", "ALPH"])
        alpha = rows[-1]
        # the SEC's tangible book: 120 less 10 of goodwill; the market cap 99 (the database's)
        self.assertEqual(alpha["book from"], "SEC holding company")
        self.assertAlmostEqual(alpha["price/tangible book"], round(99 / 110, 3))
        self.assertAlmostEqual(alpha["market cap ($M)"], 99.0)
        self.assertEqual(alpha["assets ($M)"], 1000.0)
        self.assertEqual(alpha["price from"], "database")

    def test_schwabs_quotes_are_used_when_it_answers(self):
        rows = {r["ticker"]: r for r in self.screen_rows('(small-bank-screen "creds.json" :database db)')}
        alpha = rows["ALPH"]
        self.assertEqual(alpha["price from"], "Schwab")
        self.assertAlmostEqual(alpha["price/tangible book"], round(100 / 110, 3))
        self.assertEqual(alpha["dollar volume a day"], 20000)
        self.assertAlmostEqual(alpha["spread %"], 4.0)
        self.assertEqual(alpha["last trade"], "2026-12-08")
        self.assertEqual(alpha["market cap check"], "FMP has $250.0M")
        # Epsilon Bank has no SEC filings: its book is the bank's own, from the FDIC
        self.assertEqual(rows["ZETA"]["book from"], "FDIC banks")
        self.assertAlmostEqual(rows["ZETA"]["price/tangible book"], round(31 / 15, 3))

    def test_a_second_class_of_shares_is_in_the_market_value(self):
        """Alpha has 10 million shares at $10 by Schwab's quote, but its market value is of 15 million: another class has 5."""
        for market_value, millions in ((100.5e6, 100.0), (150e6, 150.0)):
            with mock.patch.dict(MARKET_VALUES, ALPH=market_value):
                rows = {r["ticker"]: r for r in self.screen_rows('(small-bank-screen "creds.json" :database db)')}
            self.assertEqual(rows["ALPH"]["market cap ($M)"], millions)

    def test_a_recent_price_is_of_a_trade_today_or_the_trading_day_before(self):
        for today, recent in ((9, 1), (10, 0)):                                 # (the last trade was on December 8)
            with mock.patch.object(lisp_schwab, "new_york_now", lambda: datetime.datetime(2026, 12, today, 11, 0)):
                rows = {r["ticker"]: r for r in self.screen_rows('(small-bank-screen "creds.json" :database db :grace-days #f)')}
            self.assertEqual(rows["ALPH"]["recent price"], recent)
            self.assertTrue(math.isnan(rows["BETA"]["recent price"]))           # (its price is the database's)

    def test_a_stock_that_hasnt_traded_lately_is_left_out(self):
        """ALPH and ZETA have Schwab's quotes, and last traded on Tuesday, December 8; the others' prices aren't Schwab's."""
        def tickers(day, options=""):
            with mock.patch.object(lisp_schwab, "new_york_now", lambda: datetime.datetime(2026, 12, day, 11, 0)), \
                    mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                rows = self.screen_rows('(small-bank-screen "creds.json" :database db %s)' % options)
            self.said = out.getvalue()
            return {r["ticker"] for r in rows}

        everyone = tickers(9)
        self.assertLessEqual({"ALPH", "ZETA"}, everyone)
        self.assertNotIn("left out", self.said)
        self.assertIn("kept %d stocks without knowing the day of the last trade" % (len(everyone) - 2), self.said)
        self.assertEqual(everyone - tickers(10), {"ALPH", "ZETA"})
        self.assertIn("left out 2 stocks that didn't trade today or on the 1 trading day before", self.said)
        self.assertEqual(tickers(10, ":grace-days 2"), everyone)
        self.assertEqual(tickers(31, ":grace-days #f"), everyone)
        self.assertEqual(tickers(8, ":grace-days 0"), everyone)
        self.assertEqual(everyone - tickers(9, ":grace-days 0"), {"ALPH", "ZETA"})
        self.assertIn("didn't trade today (:grace-days", self.said)
        self.assertIn("", tickers(10, ":all #t"))                               # (a bank with no ticker isn't one that hasn't traded)

    def test_a_stock_schwab_has_no_trade_of_is_left_out(self):
        def without_trades(*arguments):
            answer = schwab_answer(*arguments)
            for found in answer.values():
                if isinstance(found, dict):
                    found["quote"]["tradeTime"] = 0
            return answer

        with mock.patch.object(lisp_schwab, "api_get", without_trades):
            rows = self.screen_rows('(small-bank-screen "creds.json" :database db)')
        self.assertNotIn("ALPH", [r["ticker"] for r in rows])

    def test_the_grace_days_are_a_whole_number(self):
        for wrong in ("-1", "1.5", '"two"', "#t"):
            self.assertLispError('(small-bank-screen "creds.json" :database db :grace-days %s)' % wrong, "whole number of trading days")

    def test_the_otc_tier_and_leaving_out_the_expert_market(self):
        with mock.patch.dict(OTC_TIERS, ZETA="Expert Market"), mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            rows = {r["ticker"]: r for r in self.screen_rows('(small-bank-screen "creds.json" :database db)')}
            self.assertNotIn("OTC tier", out.getvalue())
            without = {r["ticker"]: r for r in self.screen_rows('(small-bank-screen "creds.json" :database db :expert-market #f)')}
        self.assertEqual(rows["ZETA"]["OTC tier"], "Expert Market")
        self.assertEqual(rows["ALPH"]["OTC tier"], "")                          # (listed on an exchange)
        self.assertEqual(rows["THTA"]["OTC tier"], "unknown")                   # (Schwab doesn't know it)
        self.assertEqual(set(rows) - set(without), {"ZETA"})
        self.assertEqual([ticker for ticker, row in without.items() if row["OTC tier"] == "unknown"], ["THTA"])
        self.assertIn("didn't give the OTC tier of 1 stock,", out.getvalue())

    def test_a_bank_with_no_ticker_is_not_in_a_tier(self):
        with mock.patch.dict(OTC_TIERS, ZETA="Expert Market"), mock.patch("sys.stdout", new_callable=io.StringIO):
            everyone = self.screen_rows('(small-bank-screen "creds.json" :database db :all #t)')
            without = self.screen_rows('(small-bank-screen "creds.json" :database db :all #t :expert-market #f)')
        self.assertEqual({r["OTC tier"] for r in everyone if not r["ticker"]}, {""})
        self.assertEqual(len(without), len(everyone) - 1)

    def test_without_schwab_the_database_is_used_and_it_says_so(self):
        def refuse(*args):
            raise LispError("small-bank-screen: Schwab says (HTTP 401) -- sign in again with (schwab-login creds)")
        with mock.patch.object(lisp_schwab, "api_get", refuse), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            rows = self.screen_rows('(small-bank-screen "creds.json" :database db)')
        self.assertIn("no quotes from Schwab", out.getvalue())
        self.assertEqual({r["ticker"]: r["price from"] for r in rows if r["price from"] != "database"}, {"THTA": "FMP"})

    def test_size_and_states_choose_the_banks(self):
        rows = self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f :states \'("PA" "OH"))')
        self.assertEqual(sorted(r["ticker"] for r in rows), ["ALPH", "BETA"])
        rows = self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f :most-assets 1e10)')
        self.assertIn("HUGE", [r["ticker"] for r in rows])
        rows = self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f :all #t)')
        self.assertEqual(len(rows), 10)        # every group up to $2 billion, ticker or not

    def test_the_warning_signs_are_in_the_table(self):
        rows = {r["ticker"]: r for r in self.screen_rows('(small-bank-screen "creds.json" :database db :quotes #f)')}
        self.assertEqual(rows["BETA"]["warnings"], 4)
        self.assertEqual(rows["BETA"]["warning signs"], "CRE, reserves, nonperforming, losing money")
        self.assertTrue(math.isnan(rows["BETA"]["price/earnings"]))       # (a loss has no price/earnings)


class TestQuoteHours(unittest.TestCase):

    def test_a_quote_counts_only_in_market_hours_with_shares_on_both_sides(self):
        def quote(hour_utc, sizes=100, day=9):
            when = datetime.datetime(2026, 12, day, hour_utc, 0, tzinfo=datetime.timezone.utc)
            return {"quoteTime": int(when.timestamp() * 1000), "bidSize": sizes, "askSize": sizes}
        self.assertTrue(lisp_schwab.quoted_in_market_hours(quote(16)))            # 11 am in New York
        self.assertFalse(lisp_schwab.quoted_in_market_hours(quote(12)))           # 7 am
        self.assertFalse(lisp_schwab.quoted_in_market_hours(quote(22)))           # 5 pm
        self.assertFalse(lisp_schwab.quoted_in_market_hours(quote(16, sizes=0)))  # nothing bid or offered
        self.assertFalse(lisp_schwab.quoted_in_market_hours(quote(16, day=12)))   # a Saturday


class TestMutualBanks(BankScreenTestCase):

    def test_mutuals_and_mhc_banks_largest_first(self):
        rows = self.screen_rows('(mutual-banks "creds.json")')
        self.assertEqual([(r["name"], r["kind"], r["ticker"]) for r in rows],
                         [("Delta Savings Bank", "mutual", ""), ("Gamma Savings Bank", "MHC", "GAMB")])
        self.assertEqual(rows[0]["assets ($M)"], 250.0)

    def test_least_assets_and_states(self):
        self.assertEqual(len(self.screen_rows('(mutual-banks "creds.json" :least-assets 225e6)')), 1)
        self.assertEqual(len(self.screen_rows('(mutual-banks "creds.json" :states "NY")')), 1)


if __name__ == "__main__":
    unittest.main()
