"""special-situations (lisp_special_situations.py): what it reads in filings, with sentences like those of real ones (Gran Tierra's, BARK's, Seer's,
GoPro's, Lantheus's, Silence Therapeutics's, KBR's, Rhinebeck's, Stratus's), and the table, with a fake SEC and a fake Schwab -- no network.

It is December 24, 2026."""

import datetime
import json

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase

import lisp_company_events as events
import lisp_company_screen
import lisp_sec
import lisp_special_situations as situations
from lisp_core import LispError

TODAY = datetime.date(2026, 12, 24)
FILED = datetime.date(2026, 12, 1)

TENDER_COVER = """Offer to Purchase for Cash up to $80 million of its Shares of Common Stock at a Purchase Price of Not Less Than $9.95 and Not Greater Than
$10.95 Per Share. THE OFFER WILL EXPIRE AT 11:59 P.M., NEW YORK CITY TIME, ON JANUARY 19, 2027, UNLESS THE OFFER IS EXTENDED.
Odd Lot Holders who tender all of their shares will have them purchased first, without proration."""
TENDER_MAIN = "<p>Common Stock, par value $0.001 per share</p><p>(Title of Class of Securities)</p>"
ADDRESS = "edgar/data/%d/0000000001-26-%06d.txt"


def filing_text(documents, heading=""):
    """A filing as sent to the SEC: the heading, and then each document, given as (type, HTML)."""
    return heading + "".join("<DOCUMENT>\n<TYPE>%s\n<SEQUENCE>1\n<TEXT>\n%s\n</TEXT>\n</DOCUMENT>\n" % document for document in documents)


def a_13d(purpose, percent="7.2"):
    return """<edgarSubmission xmlns="http://www.sec.gov/edgar/schedule13D"><formData><coverPageHeader><issuerInfo><issuerCIK>0000000040</issuerCIK>
<issuerName>Bakery Co</issuerName></issuerInfo></coverPageHeader><reportingPersons><reportingPersonInfo><reportingPersonName>Hestia Partners LP</reportingPersonName>
<percentOfClass>%s</percentOfClass></reportingPersonInfo></reportingPersons><items1To7><item4><transactionPurpose>%s</transactionPurpose></item4></items1To7>
</formData></edgarSubmission>""" % (percent, purpose)


class TestReadingWords(LispTestCase):

    def test_a_range_of_prices_either_way_round(self):
        self.assertEqual(situations.offer_prices(TENDER_COVER), (9.95, 10.95))
        self.assertEqual(situations.offer_prices("at a price not greater than $10.50 nor less than $9.50 per share"), (9.50, 10.50))

    def test_one_price(self):
        self.assertEqual(situations.offer_prices("at a purchase price equal to $25.00 per share, net to the seller in cash"), (25.0, 25.0))
        self.assertEqual(situations.offer_prices("the price is to be determined"), (None, None))

    def test_an_offer_at_net_asset_value_has_no_price(self):
        says, comparable = situations.tender_words("up to 1,621,557 shares at a price equal to 95% of the Fund's net asset value", None)
        self.assertEqual((says, comparable), ("for up to 1,621,557 shares; at 95% of net asset value", False))

    def test_a_date_is_later_than_the_filing(self):
        text = "The special meeting will be held on November 30, 2026, or if adjourned the meeting will be held on January 12, 2027."
        self.assertEqual(situations.date_after(text, r"\bheld\b", datetime.date(2026, 11, 30)), datetime.date(2027, 1, 12))
        self.assertIsNone(situations.date_after("The offer expires soon.", r"\bexpires\b", FILED))

    def test_words_that_make_a_date_something_elses(self):
        text = "distribution date, but not before March 1, 2027"
        self.assertIsNone(situations.date_after(text, "distribution date", FILED, 120, situations.NOT_THE_DAY))

    def test_a_day_that_does_not_exist(self):
        self.assertIsNone(situations.date_after("expires on February 30, 2027", "expires", FILED))

    def test_cash_for_a_share(self):
        text = ("you will be entitled to receive $20.35 per share of common stock of the Company, par value $0.01 per share, in cash, without interest. "
                "You will only be entitled to receive $20.35 per share in cash.")
        self.assertEqual(situations.cash_a_share(text, "Mistras Group"), (20.35, False))

    def test_cash_with_shares(self):
        after = "each share of the Company will be converted into the right to receive (i) $27.00 in cash and (ii) a number of shares of Rocket Lab stock"
        before = "each share of the Company will be converted into the right to receive 0.1 of a validly issued, fully paid share and $1.14 in cash"
        self.assertEqual(situations.cash_a_share(after, "Iridium"), (27.0, True))
        self.assertEqual(situations.cash_a_share(before, "GoPro"), (1.14, True))

    def test_a_right_to_a_later_payment_is_not_the_price(self):
        text = "you will receive $102.50 per share in cash and one contingent value right, for you to receive up to $12.00 in cash, up to $12.00 in cash"
        self.assertEqual(situations.cash_a_share(text, "Lantheus"), (102.50, False))

    def test_the_price_of_an_ads_and_not_of_the_share_under_it(self):
        text = ("holders of ordinary shares will receive for each Silence share $6.6667 in cash; holders of ADSs three times that (i.e. equal to $20.00 per "
                "Silence ADS), less a $0.05 per Silence ADS cancellation fee")
        self.assertEqual(situations.cash_a_share(text, "Silence Therapeutics"), (20.0, False))

    def test_what_a_buyer_pays_for_another_company_is_not_an_offer_for_it(self):
        text = ("you: each share of the other company will be converted into the right to receive 1.45 shares of newly issued common stock of the Company, "
                "par value $0.01 per share; and $0.05 in cash per share")
        self.assertEqual(situations.cash_a_share(text, "Sunrise"), (None, False))
        text = "you: each share of common stock of the Company will be converted into the right to receive 1.45 shares of Parent and $5.00 in cash"
        self.assertEqual(situations.cash_a_share(text, "Sunrise")[0], 5.0)

    def test_what_an_ads_trades_at_is_not_the_offer(self):
        text = "the closing price of the ADSs on October 28, 2026 was $1.10 per ADS. Upon completion of the merger you will receive shares"
        self.assertEqual(situations.cash_a_share(text, "Chemomab"), (None, False))
        self.assertEqual(situations.cash_a_share(text + ". Holders will receive $2.00 in cash per ADS", "Chemomab"), (2.0, False))

    def test_the_price_of_the_whole_deal_is_not_a_share_price(self):
        self.assertEqual(situations.cash_a_share("the Company will sell its business for $1,420,000 in cash", "Global Arena"), (None, False))

    def test_other_countries_dollars(self):
        self.assertEqual(situations.cash_a_share("you will receive C$11.00 in cash", "Greenfire"), (None, False))

    def test_names(self):
        for words, is_name in [("Spyglass Topco, LLC", True), ("Bank of Montreal", True), ("Parent, as described", False),
                               ("MITT or CHMI immediately prior", False), ("the Company", False)]:
            self.assertEqual(situations.reads_as_a_name(words), is_name, words)

    def test_what_an_activist_says_and_what_it_only_might(self):
        says = "The Reporting Persons believe the Shares are undervalued. On December 1 they sent a letter to the Board."
        might = "The Reporting Persons may nominate directors. They have no present plans for a sale of the Company."
        self.assertEqual(situations.demands_in(says), ["says the shares are undervalued", "wrote to the board"])
        self.assertEqual(situations.demands_in(might), [])

    def test_a_long_sentence_is_shortened_at_a_word(self):
        said = situations.shortened("word " * 100)
        self.assertTrue(said.endswith("word ...") and len(said) <= situations.SAYS_LONGEST + 4)


class SituationsTestCase(LispTestCase):
    """A fake SEC whose index has the filings of self.filings, whose search finds those of self.found, and a fake Schwab."""

    def setUp(self):
        super().setUp()
        self.filings, self.pages, self.found, self.searches = [], {}, [], []
        self.companies = {10: ("GTE", "Gran Tierra Energy"), 20: ("MG", "Mistras Group"), 30: ("KBR", "KBR Inc"), 40: ("FLO", "Bakery Co"),
                          50: ("RBKB", "Rhinebeck Bancorp"), 60: ("STRS", "Stratus Properties")}
        self.prices = {"GTE": 10.0, "MG": 20.0, "FLO": 5.0, "RBKB": 12.0, "STRS": 17.0}
        tickers = {str(row): {"cik_str": cik, "ticker": ticker, "title": name} for row, (cik, (ticker, name)) in enumerate(self.companies.items())}
        for target, name, fake in [
                (situations, "today", lambda: TODAY),
                (lisp_sec, "sec_download", lambda url, creds, who: tickers),
                (lisp_sec, "filing_index", lambda creds, first, last, who: [one for one in self.filings if first.isoformat() <= one[3] <= last.isoformat()]),
                (events.Reader, "sec", lambda reader, address, cache_hours=0: self.answer(address)),
                (lisp_company_screen, "schwab_quotes",
                 lambda creds, wanted, who: {ticker: {"quote": {"lastPrice": self.prices[ticker]}} for ticker in wanted if ticker in self.prices}),
                (lisp_company_screen, "schwab_fundamentals", lambda creds, wanted, who: {ticker: {"marketCap": 350e6, "avg10DaysVolume": 1000} for ticker in wanted})]:
            patcher = mock.patch.object(target, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def answer(self, address):
        if address.startswith(situations.FULL_TEXT_SEARCH):
            self.searches.append(address)
            start = int(address.split("from=")[1])
            forms = address.split("forms=")[1].split("&")[0].replace("%2C", ",").replace("+", " ").split(",")
            hits = [hit for hit in self.found if hit["_source"]["form"] in forms]
            return json.dumps({"hits": {"hits": hits[start:start + situations.SEARCH_PAGE_SIZE]}})
        return self.pages[address]

    def file(self, form, filed, cik, documents, heading=""):
        """Puts a filing in the index."""
        path = ADDRESS % (cik, len(self.filings))
        self.filings.append((cik, self.companies.get(cik, ("", "New Co"))[1].upper(), form, filed, path))
        self.pages[situations.SEC_ARCHIVES + path] = filing_text(documents, heading)

    def find(self, form, filed, cik, name, text, industry="6022"):
        """Makes the search find a document."""
        accession, file_name = "0000000002-26-%06d" % len(self.found), "doc%d.htm" % len(self.found)
        self.found.append({"_id": "%s:%s" % (accession, file_name),
                           "_source": {"form": form, "file_type": form, "file_date": filed, "ciks": ["%010d" % cik], "sics": [industry],
                                       "display_names": ["%s  (CIK %010d)" % (name, cik)]}})
        self.pages["%sedgar/data/%d/%s/%s" % (situations.SEC_ARCHIVES, cik, accession.replace("-", ""), file_name)] = "<p>%s</p>" % text

    def rows(self, kinds, options=""):
        """The table's rows, each a dictionary by column."""
        return self.rows_of(self.run_lisp('(special-situations "creds.json" :kinds "%s" %s)' % (kinds, options)))

    def rows_of(self, table):
        columns = {str(name): lisp_tables.column_values(vector) for name, vector in lisp_tables.table_columns(table, "test")}
        return [dict(zip(columns, row)) for row in zip(*columns.values())]


class TestTheTable(SituationsTestCase):

    def test_an_open_tender_offer(self):
        self.file("SC TO-I", "2026-12-18", 10, [("SC TO-I", TENDER_MAIN), ("EX-99.(A)(1)(A)", "<p>%s</p>" % TENDER_COVER)])
        row, = self.rows("tender offer")
        self.assertEqual((row["ticker"], row["offer from ($)"], row["offer to ($)"], row["odd lots first"]), ("GTE", 9.95, 10.95, "yes"))
        self.assertEqual(str(row["date"]), "2027-01-19")
        self.assertAlmostEqual(row["over the price %"], 9.5)
        self.assertEqual((row["market cap ($M)"], row["dollar volume a day"]), (350.0, 10000))
        self.assertTrue(row["link"].endswith("-index.htm"))

    def test_an_offer_that_is_over_is_left_out(self):
        documents = [("SC TO-I", TENDER_MAIN), ("EX-99.(A)(1)(A)", "<p>%s</p>" % TENDER_COVER)]
        self.file("SC TO-I", "2026-11-18", 10, documents)
        self.file("SC TO-I/A", "2026-12-22", 10, [("SC TO-I/A", "<p>final amendment reporting the results of the tender offer: \u2612</p>")])
        self.assertEqual(self.rows("tender offer"), [])

    def test_an_offer_that_was_extended(self):
        documents = [("SC TO-I", TENDER_MAIN), ("EX-99.(A)(1)(A)", "<p>%s</p>" % TENDER_COVER.replace("JANUARY 19, 2027", "DECEMBER 20, 2026"))]
        self.file("SC TO-I", "2026-11-18", 10, documents)
        self.assertEqual(self.rows("tender offer"), [])
        self.file("SC TO-I/A", "2026-12-19", 10, [("SC TO-I/A", "<p>The Company has extended the offer, which will now expire on January 8, 2027.</p>")])
        self.assertEqual(str(self.rows("tender offer")[0]["date"]), "2027-01-08")

    def test_an_offer_for_options_is_left_out(self):
        self.file("SC TO-I", "2026-12-18", 10, [("SC TO-I", TENDER_MAIN.replace("Common Stock", "Options to Purchase Common Stock"))])
        self.assertEqual(self.rows("tender offer"), [])

    def test_a_buyout(self):
        text = ("<p>The special meeting will be held on January 24, 2027. Athena Purchaser, LLC, a Delaware limited liability company (\u201cParent\u201d), will buy "
                "the Company. You will be entitled to receive $20.35 per share in cash, without interest.</p>")
        self.file("DEFM14A", "2026-12-03", 20, [("DEFM14A", text)])
        self.file("PREM14A", "2026-11-03", 20, [("PREM14A", text)])
        row, = self.rows("buyout")                              # (the draft of the same proxy statement isn't a second row)
        self.assertEqual((row["ticker"], row["offer to ($)"], row["other party"], row["what it says"]),
                         ("MG", 20.35, "Athena Purchaser, LLC", "the holders vote"))
        self.assertAlmostEqual(row["over the price %"], 1.75)
        self.assertEqual(str(row["date"]), "2027-01-24")

    def test_a_tender_offer_by_a_buyer_for_some_of_the_shares(self):
        heading = """SUBJECT COMPANY:
COMPANY CONFORMED NAME: MISTRAS GROUP
CENTRAL INDEX KEY: 0000000020
FILED BY:
COMPANY CONFORMED NAME: BERETTA HOLDING S.A.
CENTRAL INDEX KEY: 0000000099
"""
        text = "<p>offer to purchase up to 2,400,184 outstanding shares of the Company at $44.80 per Share, net to the seller in cash. It expires on January 5, 2027</p>"
        self.file("SC TO-T", "2026-12-03", 99, [("SC TO-T", text)], heading)
        row, = self.rows("buyout")
        self.assertEqual((row["ticker"], row["other party"]), ("MG", "BERETTA HOLDING S.A."))
        self.assertIn("for up to 2,400,184 shares only", row["what it says"])
        self.assertIn("far from the price", row["what it says"])        # (44.80 for a share at 20)
        self.assertIsNone(self.missing(row["over the price %"]))
        self.assertNotIn("has passed", row["what it says"])

    def test_a_buyout_whose_day_has_passed(self):
        self.file("DEFM14A", "2026-10-03", 20, [("DEFM14A", "<p>The special meeting will be held on December 4, 2026. You will receive $20.35 in cash.</p>")])
        self.assertIn("that day has passed", self.rows("buyout")[0]["what it says"])

    def test_an_offer_in_canadian_dollars_is_not_set_against_the_price(self):
        self.file("SC 13E3", "2026-12-03", 20, [("SC 13E3", "<p>You will receive $26.00 in cash.</p>")], "BUSINESS ADDRESS:\nSTATE: A0\nZIP: T2P\n")
        row, = self.rows("buyout")
        self.assertIsNone(self.missing(row["over the price %"]))
        self.assertIn("Canadian dollars", row["what it says"])

    def missing(self, value):
        """None for a cell that is empty, however the table keeps it."""
        return None if value is None or value != value or value is lisp_core.NIL else value

    def test_a_spin_off(self):
        letter = ("<p>Dear KBR, Inc. Stockholder:</p><p>In the spin-off you will receive one share of Trinzic common stock for every two shares of KBR common stock. "
                  "The distribution date will be January 4, 2027.</p>")
        self.file("10-12B/A", "2026-11-24", 70, [("10-12B/A", "<p>Form 10</p>"), ("EX-99.1", letter)])
        self.file("10-12B", "2026-10-24", 70, [("10-12B", "<p>Form 10</p>"), ("EX-99.1", letter.replace("one share", "[\u25cf] shares"))])
        row, = self.rows("spin-off")
        self.assertEqual((row["other party"], str(row["date"])), ("KBR, Inc.", "2027-01-04"))
        self.assertIn("for every two shares of KBR", row["what it says"])

    def test_bank_conversions(self):
        prospectus = ("Rhinebeck Bank. The shares are offered at $10.00 per share. The subscription offering will expire on December 18, 2026. "
                      "The exchange ratio is 1.2. " + "words " * 10000)
        self.find("424B3", "2026-11-22", 50, "Rhinebeck Bancorp, Inc.", prospectus)
        self.find("S-1", "2026-12-11", 80, "KeySavings Bancorp, Inc.", "KeySavings Bank. Shares at $10.00 per share. " + "words " * 10000)
        self.find("8-K", "2026-12-01", 90, "Merging Bancorp", "The bank has a merger agreement with one that has adopted a plan of conversion.")
        first, second = self.rows("bank conversion")
        self.assertEqual((first["company"], first["what it says"]),
                         ("KeySavings Bancorp, Inc.", "a mutual bank's first sale of shares: registered, and not offered yet"))
        self.assertEqual((second["ticker"], second["offer to ($)"], str(second["date"])), ("RBKB", 10.0, "2026-12-18"))
        self.assertEqual(second["what it says"], "the second step of a mutual holding company's bank: the time to order shares is over")

    def test_a_liquidation_before_and_after_the_vote(self):
        text = ("The special meeting will be held on %s. You are asked to consider and vote on a proposal to approve the plan of dissolution. "
                "We estimate that distributions to you will be $29.73 to $37.69 per share.")
        self.find("DEFM14A", "2026-12-01", 60, "Stratus Properties", text % "January 20, 2027", industry="6500")
        row, = self.rows("liquidation")
        self.assertEqual((row["offer from ($)"], row["offer to ($)"]), (29.73, 37.69))
        self.assertAlmostEqual(row["over the price %"], 100 * (37.69 / 17 - 1))
        self.found, self.pages = [], {}
        self.find("DEFM14A", "2026-11-01", 60, "Stratus Properties", text % "December 1, 2026", industry="6500")
        row, = self.rows("liquidation")
        self.assertIsNone(self.missing(row["over the price %"]))         # (some may have been paid out)
        self.assertTrue(row["what it says"].startswith("the vote was due by now"))

    def test_every_page_of_the_search_is_read(self):
        for number in range(situations.SEARCH_PAGE_SIZE + 1):
            self.find("DEFM14A", "2026-12-01", 1000 + number, "Fund %d" % number, "A plan of liquidation is mentioned.", industry="6500")
        self.assertEqual(self.rows("liquidation"), [])                  # (a mention isn't a vote)
        self.assertEqual(len([one for one in self.searches if "from=100" in one]), len(situations.LIQUIDATION_PHRASES))

    def test_an_activist(self):
        self.file("SCHEDULE 13D", "2026-12-22", 40, [("SCHEDULE 13D", a_13d("The shares are undervalued. A letter: they sent a letter to the Board."))])
        self.file("SCHEDULE 13D", "2026-12-21", 40, [("SCHEDULE 13D", a_13d("They hold the shares as an investment."))])
        self.file("SCHEDULE 13D", "2026-12-20", 40, [("SCHEDULE 13D", a_13d("The shares are undervalued.", percent="62.0"))])
        row, = self.rows("activist")
        self.assertEqual((row["ticker"], row["other party"], row["stake %"]), ("FLO", "Hestia Partners LP", 7.2))
        self.assertEqual(row["what it says"], "says the shares are undervalued; wrote to the board")

    def test_days(self):
        self.file("SCHEDULE 13D", "2026-12-01", 40, [("SCHEDULE 13D", a_13d("The shares are undervalued."))])
        self.assertEqual(len(self.rows("activist")), 1)
        self.assertEqual(len(self.rows("activist", ":days 10")), 0)

    def test_a_kind_that_cannot_be_read_leaves_the_others(self):
        self.file("SCHEDULE 13D", "2026-12-22", 40, [("SCHEDULE 13D", a_13d("The shares are undervalued."))])
        with mock.patch.dict(situations.FINDERS, {"buyout": mock.Mock(side_effect=LispError("HTTP 503"))}), mock.patch("builtins.print") as printed:
            table = situations.special_situations("creds.json")
        self.assertEqual(len(self.rows_of(table)), 1)
        self.assertIn("buyout", printed.call_args_list[0].args[0])

    def test_without_schwab_the_prices_are_empty(self):
        self.file("SCHEDULE 13D", "2026-12-22", 40, [("SCHEDULE 13D", a_13d("The shares are undervalued."))])
        with mock.patch.object(lisp_company_screen, "schwab_quotes", side_effect=LispError("sign in")), mock.patch("builtins.print"):
            row, = self.rows("activist")
        self.assertIsNone(self.missing(row["price"]))

    def test_what_it_refuses(self):
        self.assertLispError('(special-situations "creds.json" :kinds "raffles")', "there is no kind")
        self.assertLispError('(special-situations "creds.json" :days 0)', "from 1 to")
        self.assertLispError('(special-situations "creds.json" :depth 3)', "depth")


if __name__ == "__main__":
    unittest.main()
