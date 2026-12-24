"""The purchases of companies' officers and directors: reading them for the database on Cloudflare (lisp_insider_purchases.py), the companies whose
insiders are buying, and the test of whether that foretold anything (lisp_insider_screen.py: insider-screen, insider-screen-backtest) -- with a
small file like the SEC's, a fake SEC and a fake Financial Modeling Prep, and no network."""

import contextlib
import datetime
import io
import sqlite3
import zipfile

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase

import lisp_cloud_database
import lisp_company_screen
import lisp_fmp
import lisp_insider_purchases as purchases
import lisp_insider_screen as screen
import lisp_sec
from lisp_core import LispError

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cloudflare", "schwab-updater", "insiders-schema.sql")) as f:
    TABLES_SQL = f.read()                           # the tables of the database on Cloudflare, which these tests make in a file
INSERT_SQL = "INSERT INTO insider_purchases (%s) VALUES (%s)" % (", ".join(purchases.COLUMNS), ", ".join("?" * len(purchases.COLUMNS)))

SUBMISSION = """ACCESSION_NUMBER\tFILING_DATE\tISSUERCIK\tISSUERNAME\tISSUERTRADINGSYMBOL\tAFF10B5ONE
A-1\t04-MAY-2026\t100\tAcme Corp\tacme\t0
A-2\t05-MAY-2026\t100\tAcme Corp\tACME\t1
A-3\t06-MAY-2026\t200\tBeta Inc\tBETA\t
"""
OWNERS = """ACCESSION_NUMBER\tRPTOWNERCIK\tRPTOWNERNAME\tRPTOWNER_RELATIONSHIP\tRPTOWNER_TITLE
A-1\t1\tLee Pat\tOfficer,Director\tCEO
A-2\t2\tRoe Sam\tDirector\t
A-3\t3\tBeta Fund LP\tTenPercentOwner\t
"""
TRADES = """ACCESSION_NUMBER\tSECURITY_TITLE\tTRANS_DATE\tTRANS_CODE\tTRANS_SHARES\tTRANS_SHARES_FN\tTRANS_PRICEPERSHARE\tTRANS_ACQUIRED_DISP_CD\tSHRS_OWND_FOLWNG_TRANS
A-1\tCommon Stock\t01-MAY-2026\tP\t1000\tF1\t20.5\tA\t5000
A-1\tCommon Stock\t01-MAY-2026\tS\t10\t\t21\tD\t4990
A-2\tCommon Stock\t02-MAY-2026\tP\t100\t\t20\tA\t100
A-3\tCommon Stock\t02-MAY-2026\tP\t9\t\t20\tA\t9
"""
NOTES = """ACCESSION_NUMBER\tFOOTNOTE_ID\tFOOTNOTE_TXT
A-1\tF1\tBought through a dividend reinvestment plan.
A-1\tF2\tSomething about the sale.
"""
FORM_4 = """<SEC-DOCUMENT><XML><?xml version="1.0"?>
<ownershipDocument><issuer><issuerCik>0000000100</issuerCik><issuerName>Acme Corp</issuerName><issuerTradingSymbol>acme</issuerTradingSymbol></issuer>
<reportingOwner><reportingOwnerId><rptOwnerCik>0000000001</rptOwnerCik><rptOwnerName>Lee Pat</rptOwnerName></reportingOwnerId>
<reportingOwnerRelationship><isDirector>1</isDirector><isOfficer>true</isOfficer><officerTitle>CEO</officerTitle></reportingOwnerRelationship></reportingOwner>
<aff10b5One>0</aff10b5One>
<nonDerivativeTable>
<nonDerivativeTransaction><securityTitle><value>Common Stock</value></securityTitle><transactionDate><value>2026-07-01</value></transactionDate>
<transactionCoding><transactionCode>P</transactionCode></transactionCoding><transactionAmounts><transactionShares><value>500</value><footnoteId id="F1"/></transactionShares>
<transactionPricePerShare><value>19.5</value></transactionPricePerShare><transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
<postTransactionAmounts><sharesOwnedFollowingTransaction><value>5500</value></sharesOwnedFollowingTransaction></postTransactionAmounts></nonDerivativeTransaction>
<nonDerivativeTransaction><securityTitle><value>Common Stock</value></securityTitle><transactionDate><value>2026-07-01</value></transactionDate>
<transactionCoding><transactionCode>S</transactionCode></transactionCoding></nonDerivativeTransaction>
</nonDerivativeTable><footnotes><footnote id="F1">An average price.</footnote></footnotes></ownershipDocument></XML>"""


def quarter_file():
    """A zip file laid out as the SEC's."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, text in (("SUBMISSION", SUBMISSION), ("REPORTINGOWNER", OWNERS), ("NONDERIV_TRANS", TRADES), ("FOOTNOTES", NOTES)):
            archive.writestr(name + ".tsv", text)
    return data.getvalue()


class TestReadingThePurchases(LispTestCase):

    def setUp(self):
        super().setUp()
        self.asked = []
        self.refused = set()                        # addresses the SEC doesn't give
        page = 'files: <a href="/files/2026q2_form345.zip">2026 Q2</a> <a href="/files/2015q4_form345.zip">2015 Q4</a>'
        form = "https://www.sec.gov/Archives/edgar/data/100/%s/%s-index.htm"
        self.listed = [{"filingDate": "2026-07-%02d" % (10 - number), "url": form % ("0000000001260000%02d" % number, "0000000001-26-0000%02d" % number)}
                       for number in range(1, 9)]
        self.listed.append({"filingDate": "2026-06-30", "url": form % ("000000000126000009", "0000000001-26-000009")})
        self.form = FORM_4

        def sec_download(url, creds, cache_hours, who):
            self.asked.append(url)
            if url in self.refused:
                raise LispError("the SEC said no")
            return page if url == purchases.SETS_PAGE else quarter_file() if url.endswith(".zip") else self.form

        for target, name, fake in [(purchases, "sec_download", sec_download), (purchases.time, "sleep", lambda seconds: None),
                                   (lisp_fmp, "fmp_list", lambda creds, path, parameters, who, **more: self.listed if parameters["page"] == 0 else []),
                                   (lisp_http, "as_text", lambda data: data if isinstance(data, str) else data.decode())]:
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def new_parts(self, quarters=(), forms=()):
        """What there is that a database with these quarters, and these forms read since, hasn't."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "purchases.db")
            conn = sqlite3.connect(path)
            conn.executescript(TABLES_SQL)
            conn.executemany("INSERT INTO insider_quarters VALUES (?, 0, '')", [(quarter,) for quarter in quarters])
            conn.executemany("INSERT INTO insider_forms_read VALUES (?, ?)", forms)
            conn.commit()
            conn.close()
            return list(purchases.new_parts("creds.json", path, "test"))

    def addresses(self, *numbers):
        return {"https://www.sec.gov/Archives/edgar/data/100/0000000001-26-0000%02d.txt" % number for number in numbers}

    def test_the_quarters_and_then_the_forms_since(self):
        with mock.patch.object(purchases, "FORMS_PER_PART", 5):
            quarter, some, others = self.new_parts()
        self.assertFalse(any("2015q4" in url for url in self.asked))
        self.assertEqual((quarter["quarter"], quarter["first"], quarter["after"], quarter["last_filed"]), ("2026Q2", "2026-04-01", "2026-07-01", "2026-05-06"))
        first, second, third = quarter["purchases"]
        self.assertEqual([row["accession"] for row in quarter["purchases"]], ["A-1", "A-2", "A-3"])
        self.assertEqual((first["filed"], first["traded"], first["ticker"], first["role"], first["title"]),
                         ("2026-05-04", "2026-05-01", "ACME", "officer, director", "CEO"))
        self.assertEqual((first["shares"], first["price"], first["owned_after"]), (1000, 20.5, 5000))
        self.assertEqual(first["footnotes"], "Bought through a dividend reinvestment plan.")
        self.assertEqual((first["planned"], second["planned"]), (0, 1))
        self.assertEqual((len(some["forms"]), len(others["forms"])), (5, 3))                        # (not the one filed in June: the quarter has it)
        self.assertEqual(some["forms"][0], ["0000000001-26-000008", "2026-07-02"])                  # (the oldest first)
        last = some["purchases"][0]
        self.assertEqual((last["filed"], last["traded"], last["cik"], last["insider_cik"], last["role"], last["shares"], last["price"], last["footnotes"]),
                         ("2026-07-02", "2026-07-01", 100, 1, "officer, director", 500, 19.5, "An average price."))

    def test_nothing_is_read_twice(self):
        forms = [("0000000001-26-0000%02d" % number, "2026-07-%02d" % (10 - number)) for number in range(1, 9)]
        self.assertEqual(self.new_parts(["2026Q2"], forms), [])
        self.assertEqual(self.asked, [purchases.SETS_PAGE])
        part, = self.new_parts(["2026Q2"], forms[1:])
        self.assertEqual(part["forms"], [["0000000001-26-000001", "2026-07-09"]])

    def test_forms_that_can_not_be_had_are_left_for_another_day(self):
        self.refused = self.addresses(2, 5)
        part, = self.new_parts(["2026Q2"])
        self.assertEqual(len(part["forms"]), 6)
        self.refused = self.addresses(2, 3, 4, 5, 6)                         # (five in a row: the SEC isn't answering)
        with self.assertRaisesRegex(LispError, "the SEC said no"):
            self.new_parts(["2026Q2"])

    def test_a_form_that_makes_no_sense_does_not_stop_the_others(self):
        for broken in (FORM_4.replace("</issuer>", ""), FORM_4.replace("<issuerCik>0000000100</issuerCik>", "")):
            self.form = broken
            part, = self.new_parts(["2026Q2"])
            self.assertEqual((len(part["forms"]), len(part["unreadable"]), part["purchases"]), (8, 8, []))

    def test_an_address_of_the_sec_without_files(self):
        with mock.patch.object(purchases, "SETS_LINK", purchases.re.compile("(no)(such)(link)")):
            with self.assertRaisesRegex(LispError, "no links"):
                self.new_parts()

    def test_numbers(self):
        self.assertEqual([purchases.number(text) for text in ("20.5", "", None, "n/a", "NaN", "inf")], [20.5, None, None, None, None, None])

    def test_the_database_on_cloudflare(self):
        market = lisp_cloud_database.LispCloudDatabase("https://worker.test", "key")
        with mock.patch.object(lisp_cloud_database, "database_from", lambda creds, who: market):
            database = self.run_lisp('(insiders-database "creds.json")')
        self.assertEqual((database.url, database.name), ("https://worker.test", "insiders"))

    def test_a_plan(self):
        self.assertEqual(purchases.is_planned(False, "Made pursuant to a Rule 10b5-1 trading plan."), 1)
        self.assertEqual(purchases.is_planned(False, "This was not made pursuant to a 10b5-1 plan."), 0)
        self.assertEqual(purchases.is_planned(True, ""), 1)


def a_row(**changes):
    """A row of insider_purchases: $20,000 of Acme (100) bought by its CEO on April 28, 2026, filed on April 30, with changes."""
    row = {"accession": "A", "line": 0, "filed": "2026-04-30", "traded": "2026-04-28", "cik": 100, "company": "Acme Corp", "ticker": "ACME", "insider_cik": 1,
           "insider": "Lee Pat", "role": "officer", "title": "Chief Executive Officer", "owners": "Lee Pat", "security": "Common Stock", "shares": 1000.0,
           "price": 20.0, "owned_after": 5000.0, "planned": 0, "footnotes": ""}
    row.update(changes)
    return row


class ScreenTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.path = os.path.join(self.folder, "purchases.db")
        companies = {"0": {"cik_str": 100, "ticker": "ACME", "title": "Acme"}, "1": {"cik_str": 200, "ticker": "BETA", "title": "Beta"},
                     "2": {"cik_str": 300, "ticker": "CLS-B", "title": "Classes"}}
        patcher = mock.patch.object(lisp_sec, "sec_download", lambda url, creds, who: companies)
        patcher.start()
        self.addCleanup(patcher.stop)

    def save(self, rows):
        conn = sqlite3.connect(self.path)
        conn.executescript(TABLES_SQL)
        for number, row in enumerate(rows):
            row["accession"] = "A-%d" % number
            conn.execute(INSERT_SQL, [row[name] for name in purchases.COLUMNS])
        conn.commit()
        conn.close()

    def rows_of(self, table):
        columns = {str(name): lisp_tables.column_values(vector) for name, vector in lisp_tables.table_columns(table, "test")}
        return [dict(zip(columns, row)) for row in zip(*columns.values())]

    def screen(self, options='(date 2026 5 1)'):
        return self.rows_of(self.run_lisp('(insider-screen "creds.json" :purchases "%s" :day %s)' % (self.path, options)))


class TestWhichPurchasesCount(ScreenTestCase):

    def test_what_says_something_and_what_does_not(self):
        for expected, changes in [
                (1, {}), (1, {"role": "director", "title": ""}), (1, {"security": "Class A Common Shares"}), (1, {"footnotes": "The price is an average."}),
                (0, {"role": "ten-percent owner"}), (0, {"role": "other"}), (0, {"planned": 1}), (0, {"security": "Series B Preferred Stock"}),
                (0, {"security": "Warrants to purchase Common Stock"}), (0, {"footnotes": "Acquired through the dividend reinvestment plan."}),
                (0, {"footnotes": "Bought in the Issuer's public offering."}), (0, {"footnotes": "Under the Employee Stock Purchase Plan."}),
                (0, {"insider": "Big Fund LP", "role": "director, ten-percent owner"}), (1, {"role": "director, ten-percent owner"}),
                (0, {"traded": "2026-02-28"}), (0, {"price": 0.0}), (0, {"price": None}), (0, {"shares": 100.0}), (0, {"price": 5e9})]:
            if os.path.exists(self.path):
                os.remove(self.path)
            self.save([a_row(**changes)])
            self.assertEqual(len(self.screen()), expected, changes)

    def test_a_corrected_form_counts_once(self):
        self.save([a_row(), a_row(filed="2026-04-30")])
        self.assertEqual(self.screen()[0]["bought ($K)"], 20.0)

    def test_nothing_filed_on_the_day_or_after_it_is_known(self):
        self.save([a_row()])
        self.assertEqual(len(self.screen("(date 2026 4 30)")), 0)
        self.assertEqual(len(self.screen("(date 2026 5 1)")), 1)
        self.assertEqual(len(self.screen("(date 2026 8 1)")), 0)            # (more than 90 days ago)

    def test_a_corrected_form_of_a_purchase_filed_before_the_period(self):
        self.save([a_row(filed="2026-04-10", traded="2026-04-09"), a_row(filed="2026-04-28", traded="2026-04-09")])
        self.assertEqual(len(self.screen("(date 2026 5 1) :days 30")), 1)
        self.assertEqual(len(self.screen("(date 2026 5 1) :days 10")), 0)            # (it was known on April 10: nothing new was said on the 28th)

    def test_a_routine_buyer(self):
        years = [a_row(filed="%d-04-30" % year, traded="%d-04-15" % year) for year in (2023, 2024, 2025, 2026)]
        self.save(years)
        self.assertEqual(self.screen()[0]["routine"], 1)
        os.remove(self.path)
        self.save(years[1:])
        self.assertEqual(self.screen()[0]["routine"], 0)


class TestTheScreen(ScreenTestCase):

    def test_a_row(self):
        self.save([a_row(), a_row(insider_cik=2, insider="Roe Sam", role="director", title="", shares=600.0, price=25.0, filed="2026-04-20", traded="2026-04-18"),
                   a_row(cik=200, company="Beta Inc", title="CFO", insider="Kim Lou"), a_row(cik=999, company="Not Listed")])
        acme, beta = self.screen()
        self.assertEqual((acme["ticker"], acme["insiders"], acme["bought ($K)"], acme["CEO or CFO"]), ("ACME", 2, 35.0, "CEO"))
        self.assertEqual(acme["average price"], 35000 / 1600)
        self.assertEqual(acme["who"], "Lee Pat (Chief Executive Officer); Roe Sam")
        self.assertEqual((beta["ticker"], beta["CEO or CFO"], str(beta["last filed"])), ("BETA", "CFO", "2026-04-30"))

    def test_a_split_since_they_bought(self):
        self.save([a_row(), a_row(insider_cik=2, traded="2026-04-15", filed="2026-04-16")])         # 1,000 shares each at $20
        stocks = """(date 2026 5 1) :stocks (make-table "ticker" (vector "ACME") "market cap ($M)" #(10) "price" #(50))"""
        for splits, paid, over in [([(datetime.date(2026, 4, 20), 0.1)], 40000 / 1100, 100 * (50 * 1100 / 40000 - 1)),    # (one bought before it)
                                   ([], 20.0, 150.0), ([(datetime.date(2026, 5, 9), 0.1)], 20.0, 150.0)]:
            with mock.patch.object(screen, "splits_of", lambda creds, ticker, who: splits):
                row, = self.screen(stocks)
            self.assertAlmostEqual(row["average price"], paid)
            self.assertAlmostEqual(row["price over theirs %"], over)
        with mock.patch.object(screen, "splits_of", lambda creds, ticker, who: None):
            row, = self.screen(stocks)
        self.assertNotEqual(row["average price"], 20.0)                      # (empty: it can't say)

    def test_prices_too_far_apart_to_be_of_the_same_share(self):
        self.assertAlmostEqual(screen.price_over(25.0, 20.0), 25.0)
        for price, paid in [(100.0, 20.0), (5.0, 20.0), (None, 20.0), (20.0, None)]:
            self.assertIsNone(screen.price_over(price, paid))

    def test_a_class_of_shares_is_written_as_company_screen_writes_it(self):
        self.save([a_row(cik=300)])
        stocks = """(make-table "ticker" (vector "CLS.B") "market cap ($M)" #(10) "price" #(20))"""
        self.assertEqual(self.screen("(date 2026 5 1) :stocks " + stocks)[0]["ticker"], "CLS.B")

    def test_with_the_stocks_of_a_company_screen(self):
        self.save([a_row(), a_row(cik=200, company="Beta Inc")])
        stocks = """(make-table "ticker" (vector "ACME" "ZZZ") "market cap ($M)" #(10 20) "price" #(15 1) "value rank" #(80 1) "dollar volume a day" #(5000 1))"""
        row, = self.screen("(date 2026 5 1) :stocks " + stocks)
        self.assertEqual((row["ticker"], row["market cap ($M)"], row["value rank"], row["dollar volume a day"]), ("ACME", 10.0, 80.0, 5000.0))
        self.assertAlmostEqual(row["of market cap %"], 0.2)
        self.assertAlmostEqual(row["price over theirs %"], -25.0)

    def test_with_schwabs_prices_when_there_is_no_company_screen(self):
        today = datetime.date.today().isoformat()
        self.save([a_row(filed=today, traded=today)])
        quotes = {"ACME": {"quote": {"lastPrice": 25.0}}}
        with mock.patch.object(lisp_company_screen, "schwab_quotes", lambda creds, tickers, who: quotes), \
                mock.patch.object(lisp_company_screen, "schwab_fundamentals", lambda creds, tickers, who: {"ACME": {"marketCap": 2e6, "avg10DaysVolume": 300}}):
            row, = self.rows_of(self.run_lisp('(insider-screen "creds.json" :purchases "%s")' % self.path))
        self.assertEqual((row["price"], row["market cap ($M)"], row["dollar volume a day"]), (25.0, 2.0, 7500))

    def test_a_purchase_of_too_much_of_the_company_is_a_mistake(self):
        self.save([a_row(price=20000.0)])                                    # $20 million of a company of $10 million
        stocks = """(make-table "ticker" (vector "ACME") "market cap ($M)" #(10) "price" #(20))"""
        self.assertEqual(self.screen("(date 2026 5 1) :stocks " + stocks), [])

    def test_what_it_refuses(self):
        self.save([a_row()])
        self.assertLispError('(insider-screen "c" :purchases "%s" :days 0)' % self.path, "from 1 to")
        self.assertLispError('(insider-screen "c" :purchases "%s" :least-bought -1)' % self.path, "0 or more")
        self.assertLispError('(insider-screen "c" :purchases "%s" :stocks (make-table "ticker" (vector "A")))' % self.path, "company-screen")
        empty = os.path.join(self.folder, "empty.db")
        sqlite3.connect(empty).close()
        self.assertLispError('(insider-screen "c" :purchases "%s")' % empty, "no such table: insider_purchases")


class TestTheBacktest(ScreenTestCase):
    """200 stocks, S0 to S199, worth $400 million and more, each at $10. Every one returns 1% a month, but the six that insiders buy return 3%."""

    MONTHS = 30
    BOUGHT = 6

    def days(self):
        return [datetime.date(2020 + month // 12, month % 12 + 1, 1) for month in range(self.MONTHS)]

    def make_screens(self, gone_after=None, value_at_end=0.0):
        """Saves the past screens. After the month gone_after, S0 isn't in them: it stopped trading."""
        path = os.path.join(self.folder, "screens.db")
        conn = sqlite3.connect(path)
        for month, day in enumerate(self.days()):
            conn.execute('CREATE TABLE "screen %s" ("ticker" TEXT, "market cap ($M)" REAL, "price" REAL, "price as it traded" REAL, "stopped trading" TEXT, "value when it stopped" REAL)' % day)
            for number in range(200):
                if number == 0 and gone_after is not None and month > gone_after:
                    continue
                stopped = (day + datetime.timedelta(days=10)).isoformat() if number == 0 and month == gone_after else None
                price = 10 * (1.03 if number < self.BOUGHT else 1.01) ** month
                conn.execute('INSERT INTO "screen %s" VALUES (?, ?, ?, ?, ?, ?)' % day, ("S%d" % number, 400 + number, price, price, stopped, value_at_end if stopped else None))
        conn.commit()
        conn.close()
        return path

    def make_prices(self):
        path = os.path.join(self.folder, "prices.db")
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE weekly_prices (ticker TEXT, period TEXT, close REAL)")
        conn.execute("CREATE TABLE delisted_stocks (ticker TEXT, cik INT)")
        conn.executemany("INSERT INTO delisted_stocks VALUES (?, ?)", [("S%d" % number, 1000 + number) for number in range(200)])
        conn.commit()
        conn.close()
        return path

    def run_backtest(self, screens):
        filings = [(day - datetime.timedelta(days=5)).isoformat() for day in self.days()]
        self.save([a_row(cik=1000 + number, insider_cik=number, title="Director", role="director", filed=filed, traded=filed)
                   for number in range(self.BOUGHT) for filed in filings])
        table = self.run_lisp('(insider-screen-backtest "creds.json" :screens "%s" :purchases "%s" :database "%s" :days 20)' % (screens, self.path, self.make_prices()))
        return {(row["rule"], row["size"]): row for row in self.rows_of(table)}

    def test_what_the_chosen_returned_beside_stocks_of_the_same_size(self):
        with mock.patch.object(screen, "ROUTINE_YEARS", 100):
            results = self.run_backtest(self.make_screens())
        row = results["one insider or more", "all"]
        self.assertEqual((row["months"], row["stocks a month"]), (self.MONTHS - 1, self.BOUGHT))
        self.assertAlmostEqual(row["return a month %"], 3.0)
        self.assertAlmostEqual(row["same size %"], 1.0 + 5 * 2.0 / 100)       # (the hundred nearest to each have the other five in them)
        self.assertAlmostEqual(row["better %"], row["return a month %"] - row["same size %"])
        self.assertEqual(row["months better %"], 100.0)
        self.assertAlmostEqual(row["better %"] - row["better after costs %"], 0.4 / (self.MONTHS - 1))      # bought once, and held
        self.assertEqual(results["one insider or more", "over $5B"]["months"], 0)
        self.assertEqual(results["two insiders or more", "all"]["months"], 0)

    def test_a_stock_that_failed_counts(self):
        with mock.patch.object(screen, "ROUTINE_YEARS", 100):
            results = self.run_backtest(self.make_screens(gone_after=3))
        row = results["one insider or more", "all"]
        held_after = self.MONTHS - 1 - 4                                        # the months with the other five alone
        self.assertAlmostEqual(row["return a month %"], (3 * 3.0 + (5 * 3.0 - 100.0) / 6 + held_after * 3.0) / (self.MONTHS - 1))

    def test_a_stock_that_left_the_screens_is_followed_in_the_database(self):
        first, second = datetime.date(2026, 1, 1), datetime.date(2026, 2, 1)
        before = screen.PastScreen(first, [("AA", 30.0, 5.0, 5.0, None, None), ("BB", 40.0, 5.0, 5.0, None, None),
                                             ("CC", 40.0, 50.0, 0.5, None, None)])
        after = screen.PastScreen(second, [("BB", 44.0, 5.5, 5.5, None, None), ("CC", 80.0, 100.0, 1.0, None, None)])
        closes = {"AA": {datetime.date(2025, 12, 22): 10.0, datetime.date(2026, 1, 19): 4.0}}
        returns = screen.month_returns(before, after, closes, 1.0)
        self.assertAlmostEqual(returns["AA"], -60.0)
        self.assertAlmostEqual(returns["BB"], 10.0)
        self.assertNotIn("CC", returns)                                         # (under a dollar)
        self.assertAlmostEqual(screen.month_returns(before, after, closes, 0.0)["CC"], 100.0)

    def test_what_trading_is_assumed_to_cost(self):
        self.assertEqual([screen.cost_of(value) for value in (0.5, 50, 100, 999, 4999, 1e6)], [4.0, 2.0, 1.0, 0.4, 0.15, 0.05])

    def test_screens_without_the_price_as_it_traded(self):
        self.save([a_row()])
        old = self.make_screens()
        conn = sqlite3.connect(old)
        conn.execute('ALTER TABLE "screen %s" DROP COLUMN "price as it traded"' % self.days()[0])
        conn.close()
        self.assertLispError('(insider-screen-backtest "c" :screens "%s" :purchases "%s" :database "%s")' % (old, self.path, self.make_prices()), "Make it again")

    def test_too_few_screens(self):
        self.save([a_row()])
        empty = os.path.join(self.folder, "none.db")
        sqlite3.connect(empty).close()
        self.assertLispError('(insider-screen-backtest "c" :screens "%s" :database "x")' % empty, "company-screen-backtest")

    def test_it_reads_cloudflare_unless_told_otherwise(self):
        """The same figures from the three databases on Cloudflare (stand-ins, which read the files) as from the files."""
        screens = self.make_screens()
        from_files = self.run_backtest(screens)
        files = {"past-screens": screens, None: os.path.join(self.folder, "prices.db"), "insiders": self.path}

        def run(database, sql, values=()):
            with contextlib.closing(sqlite3.connect(files[database.name])) as conn:
                return conn.execute(sql, list(values)).fetchall()
        market = lisp_cloud_database.LispCloudDatabase("https://worker.test", "key")
        with mock.patch.object(lisp_cloud_database, "run", run), mock.patch.object(lisp_cloud_database, "database_from", lambda creds, who: market):
            table = self.run_lisp('(insider-screen-backtest "creds.json" :days 20)')
        self.assertEqual(repr({(row["rule"], row["size"]): row for row in self.rows_of(table)}), repr(from_files))       # (some are nan)


if __name__ == "__main__":
    unittest.main()
