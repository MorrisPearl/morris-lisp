"""company-events, and the sections of company-brief that come from it (lisp_company_events.py), with every address faked -- no network.

It is December 23, 2026. The company is Westfield Financial Corporation (WFC), CIK 123, whose bank is Westfield Bank, N.A.
"""

import datetime
import io
import json

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_company_events as events
import lisp_fmp
import lisp_http
from lisp_core import LispError
from test_company_brief import BriefTestCase, COMPANIES, FILINGS

TODAY = datetime.date(2026, 12, 23)
SEC_LIST = """<table><tbody>
<tr class="pr-list-page-row"><td><time datetime="2026-12-01T10:00:00Z" class="datetime">Dec. 1, 2026</time></td>
<td><div class='release-view__respondents'><a href='/enforcement-litigation/litigation-releases/lr-26700'>Westfield Bank, N.A. and John Smith</a></div>
<span class="view-table_subfield_value">LR-26700</span></td></tr>
<tr class="pr-list-page-row"><td><time datetime="2026-11-30T10:00:00Z" class="datetime">Nov. 30, 2026</time></td>
<td><div class='release-view__respondents'><a href='/enforcement-litigation/litigation-releases/lr-26699'>John Westfield</a></div>
<span class="view-table_subfield_value">LR-26699</span></td></tr>
</tbody></table>"""
FED_FEED = """<?xml version="1.0"?><rss version="2.0"><channel><title>FRB</title>
<item><title>Federal Reserve Board announces enforcement action with Westfield Financial Corporation</title>
<link>https://www.federalreserve.gov/newsevents/pressreleases/enforcement20261110a.htm</link>
<description>an order</description><pubDate>Tue, 10 Nov 2026 16:00:00 GMT</pubDate></item>
<item><title>Board issues action against Other Bancorp</title><link>https://fed.example/other</link><pubDate>Tue, 10 Nov 2026 16:00:00 GMT</pubDate></item>
</channel></rss>"""
OCC_ANSWER = [{"BankName": "Westfield Bank, National Association", "CompleteDate": "2026-05-04T00:00:00-04:00", "DocumentNumber": "2026-020",
               "EnforcementTypeDescription": "Civil Money Penalty (CMP)", "Amount": 250000.0},
              {"BankName": "Westfield Bank, National Association", "CompleteDate": "2019-05-04T00:00:00-04:00", "DocumentNumber": "2019-020",
               "EnforcementTypeDescription": "Formal Agreement", "Amount": 0.0}]
CFPB_PAGE = """<article class="o-post-preview" lang="en"><div><span class="datetime"><time datetime="2026-03-02T00:00:00">MAR 2, 2026</time></span></div>
<h3 class="o-post-preview__title"><a href="/enforcement/actions/westfield-bank-na/">Westfield Bank, N.A.</a></h3>
<div class="o-post-preview__description"> On March 2, 2026, the Bureau issued an order against Westfield Bank, N.A. </div></article>
<article class="o-post-preview" lang="en"><div><span class="datetime"><time datetime="2026-03-01T00:00:00">MAR 1, 2026</time></span></div>
<h3 class="o-post-preview__title"><a href="/enforcement/actions/apple-inc/">Apple Inc.</a></h3>
<div class="o-post-preview__description"> On March 1, 2026, the Bureau issued an order against Apple Inc. </div></article>"""
DOJ_ANSWER = {"results": [
    {"title": "Westfield Financial Corporation Agrees to Pay $5 Million to Resolve False Claims Act Allegations", "date": "1790000000",
     "url": "https://www.justice.gov/opa/pr/westfield-pays"},
    {"title": "Man Sentenced for Robbery of Westfield Financial Corporation Branch", "date": "1790000000", "url": "https://www.justice.gov/robbery"}]}


def google_feed(*stories):
    items = "".join("<item><title>%s - %s</title><link>%s</link><pubDate>%s</pubDate><source url='https://x'>%s</source></item>" % story
                    for story in stories)
    return '<?xml version="1.0"?><rss version="2.0"><channel><title>Google News</title>%s</channel></rss>' % items


FOOL_FEED = """<?xml version="1.0"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
<item><title>Why Westfield Stock Jumped</title><link>https://www.fool.com/investing/2026/12/22/why-westfield/?source=abc</link>
<pubDate>Tue, 22 Dec 2026 10:00:00 -0500</pubDate><content:encoded>&lt;span class="ticker"&gt;(NASDAQ:WFC)&lt;/span&gt;</content:encoded></item>
<item><title>Three tech stocks</title><link>https://www.fool.com/tech</link><pubDate>Tue, 22 Dec 2026 10:00:00 -0500</pubDate>
<content:encoded>&lt;span&gt;(NASDAQ:NVDA)&lt;/span&gt;</content:encoded></item></channel></rss>"""

INDEX_PAGE = """<table><tr><td>1</td><td>8-K</td><td><a href="/Archives/edgar/data/123/000000012326000000/main.htm">main.htm</a></td><td>8-K</td><td>10</td></tr>
<tr><td>2</td><td>Press release</td><td><a href="/ix?doc=/Archives/edgar/data/123/000000012326000000/pr.htm">pr.htm</a></td>
<td>EX-99.1</td><td>20</td></tr></table>"""
PRESS_RELEASE = """<html><body><p>EX-99.1 2 pr.htm EX-99.1</p><p>FOR IMMEDIATE RELEASE</p><p>Westfield, MA, December 10, 2026</p>
<p>Westfield Financial Reports Record Fourth Quarter Earnings and Raises Dividend</p><p>Westfield Financial today reported...</p></body></html>"""
OFFICER_DOCUMENT = """<html><body><p>Item 5.02 Departure of Directors or Certain Officers; Election of Directors; Appointment of Certain Officers;
Compensatory Arrangements of Certain Officers</p><p>On December 1, 2026, Pat Lee, the Chief Financial Officer, resigned effective January 1.</p>
<p>Item 9.01 Financial Statements and Exhibits</p></body></html>"""
DIRECTOR_DOCUMENT = """<html><body><p>Item 5.02 Departure of Directors or Certain Officers; Election of Directors; Appointment of Certain Officers;
Compensatory Arrangements of Certain Officers</p><p>The board elected Sam Roe, formerly Chief Executive Officer of Other Co, as a director.</p>
<p>Item 9.01 Financial Statements and Exhibits</p></body></html>"""

WEBSTER_LIKE_FILINGS = [  # (form, filing date, items, accession)
    ("8-K", "2026-12-10", "2.02,9.01", "0000000123-26-000000"), ("8-K", "2026-12-01", "5.02", "0000000123-26-000001"),
    ("8-K", "2026-11-20", "5.02", "0000000123-26-000002"), ("8-K", "2026-09-01", "4.02,9.01", "0000000123-26-000003"),
    ("8-K", "2026-06-01", "5.07", "0000000123-26-000004"), ("NT 10-Q", "2026-08-15", "", "0000000123-26-000005"),
    ("25-NSE", "2026-07-01", "", "0000000123-26-000006"), ("UPLOAD", "2026-04-01", "", "0000000123-26-000007"),
    ("10-Q", "2026-11-05", "", "0000000123-26-000008")]


def filings():
    return [{"filing-date": d, "form": f, "items": i, "accession": a, "url": "https://www.sec.gov/Archives/edgar/data/123/%s/doc.htm" % a.replace("-", "")}
            for f, d, i, a in WEBSTER_LIKE_FILINGS]


class FakeWeb:
    """The web, by the start of the address. An address that isn't here, or whose answer is an error, is a site that is down."""

    def __init__(self):
        self.pages = {
            "https://www.sec.gov/enforcement-litigation/litigation-releases": SEC_LIST,
            "https://www.sec.gov/enforcement-litigation/administrative-proceedings": "<tbody></tbody>",
            "https://www.sec.gov/enforcement-litigation/trading-suspensions": "<tbody></tbody>",
            events.FED_ENFORCEMENT_FEED: FED_FEED,
            events.OCC_SEARCH_URL: json.dumps(OCC_ANSWER),
            events.CFPB_LIST_URL: CFPB_PAGE,
            events.DOJ_SEARCH_URL: json.dumps(DOJ_ANSWER),
            events.FOOL_FEED: FOOL_FEED,
            "https://www.sec.gov/Archives/edgar/data/123/000000012326000000/0000000123-26-000000-index.htm": INDEX_PAGE,   # (the first filing)
            "https://www.sec.gov/Archives/edgar/data/123/000000012326000000/pr.htm": PRESS_RELEASE,
            "https://www.sec.gov/Archives/edgar/data/123/000000012326000001/doc.htm": OFFICER_DOCUMENT,
            "https://www.sec.gov/Archives/edgar/data/123/000000012326000002/doc.htm": DIRECTOR_DOCUMENT,
        }
        self.google = {"consent": google_feed(("Westfield Financial fined by state regulator", "Banking Dive", "https://g/1", "Mon, 02 Nov 2026 10:00:00 GMT", "Banking Dive"),
                                              ("Westfield Financial opens a branch", "Banking Dive", "https://g/9", "Mon, 02 Nov 2026 10:00:00 GMT", "Banking Dive"),
                                              ("Some other bank is fined", "Banking Dive", "https://g/2", "Mon, 02 Nov 2026 10:00:00 GMT", "Banking Dive")),
                       "site:fool.com": google_feed(("Westfield Financial: a buy?", "The Motley Fool", "https://g/3", "Mon, 21 Dec 2026 10:00:00 GMT", "The Motley Fool")),
                       "": google_feed(("Westfield Financial raises dividend", "Reuters", "https://g/4", "Tue, 22 Dec 2026 10:00:00 GMT", "Reuters"),
                                       ("Westfield Financial raises dividend!", "Bloomberg", "https://g/5", "Tue, 22 Dec 2026 11:00:00 GMT", "Bloomberg"),
                                       ("Shares (NYSE:WFC) cross their 200-day average", "Ticker Report", "https://g/6", "Tue, 22 Dec 2026 09:00:00 GMT", "Ticker Report"),
                                       ("Bank of Gansu seasonal returns chart", "Charts Daily", "https://g/7", "Tue, 22 Dec 2026 09:00:00 GMT", "Charts Daily"))}
        self.down = []

    def answer(self, address):
        if any(part in address for part in self.down):
            raise LispError("web: couldn't download %s: HTTP 503" % address)
        if address.startswith(events.GOOGLE_NEWS_URL):
            query = address.split("q=")[1].split("&")[0]
            if "consent" in query:
                return self.google["consent"]
            return self.google["site:fool.com"] if "site%3Afool.com" in query else self.google[""]
        for start, page in self.pages.items():
            if address.startswith(start):
                return page
        raise LispError("web: couldn't download %s: HTTP 404" % address)


class EventsTestCase(BriefTestCase):

    def setUp(self):
        super().setUp()
        self.web = FakeWeb()
        for name in ("web", "sec"):
            patcher = mock.patch.object(events.Reader, name, lambda reader, address, cache_hours=0, _web=self.web: _web.answer(address))
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(events, "today", lambda: TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)
        COMPANIES["WFC"] = dict(COMPANIES["GOOD"])
        COMPANIES["WFC"]["/stable/profile"] = [dict(COMPANIES["GOOD"]["/stable/profile"][0], companyName="Westfield Financial Corporation", cik="0000000123")]
        COMPANIES["WFC"]["/stable/news/stock"] = [{"publishedDate": "2026-12-20 10:00:00", "publisher": "Zacks", "title": "WFC beats estimates",
                                                   "url": "https://zacks.example/1"}]
        self.addCleanup(COMPANIES.pop, "WFC")
        FILINGS["WFC"] = [(f, d, i) for f, d, i, _ in WEBSTER_LIKE_FILINGS]
        self.addCleanup(FILINGS.pop, "WFC")

    def found(self):
        reader = events.Reader("creds.json", "test")
        return events.CompanyEvents(reader, "Westfield Financial Corporation", "WFC", "0000000123", filings(), TODAY)


class TestNames(unittest.TestCase):

    def test_a_name_without_inc_and_the_bank_it_owns(self):
        names = events.CompanyNames("Westfield Financial Corporation")
        self.assertEqual(names.display, "Westfield Financial")
        self.assertEqual(names.search_text, "westfield")
        self.assertTrue(names.named_in("Westfield Bank, N.A."))
        self.assertTrue(names.named_in("WESTFIELD FINANCIAL CORP"))
        self.assertFalse(names.named_in("John Westfield"), "a one-word name needs a word that says it is a company")
        self.assertFalse(names.named_in("Westfield Man Pleads Guilty", exactly=True))
        self.assertTrue(events.CompanyNames("Wells Fargo & Company").named_in("Wells Fargo Bank, National Association"))

    def test_a_common_word_isnt_a_name(self):
        names = events.CompanyNames("First Financial Bancorp")
        self.assertEqual(names.search_text, "first financial bancorp", "'first' alone is too common to search for")
        self.assertFalse(names.named_in("First National Bank of Somewhere"))


class TestSources(EventsTestCase):

    def test_what_each_regulator_says(self):
        found = self.found()
        said = {(e.source, e.headline[:40]) for e in found.regulators}
        self.assertIn(("SEC", "litigation release LR-26700: Westfield B"), said)
        self.assertNotIn("John Westfield", " ".join(e.headline for e in found.regulators))
        self.assertTrue(any(e.source == "Federal Reserve" and "Westfield Financial Corporation" in e.headline for e in found.regulators))
        occ = [e for e in found.regulators if e.source == "OCC"]
        self.assertEqual([(e.date.isoformat(), e.url) for e in occ], [("2026-05-04", "https://www.occ.gov/static/enforcement-actions/ea2026-020.pdf")],
                         "the action of 2019 is older than the three years")
        self.assertIn("penalty of $250,000", occ[0].headline)
        self.assertEqual([e.url for e in found.regulators if e.source == "CFPB"],
                         ["https://www.consumerfinance.gov/enforcement/actions/westfield-bank-na/"])
        justice = [e.headline for e in found.regulators if e.source == "Department of Justice"]
        self.assertEqual(len(justice), 1, "the robbery of a branch is not the company's conduct")
        self.assertIn("Agrees to Pay $5 Million", justice[0])
        self.assertIn("news (Banking Dive)", {e.source for e in found.regulators})
        self.assertNotIn("Some other bank", " ".join(e.headline for e in found.regulators))
        self.assertNotIn("opens a branch", " ".join(e.headline for e in found.regulators), "a headline with no word of enforcement")
        self.assertEqual(found.regulators, sorted(found.regulators, key=lambda e: e.date, reverse=True))

    def test_8ks_by_item_and_the_serious_ones(self):
        found = self.found()
        by_day = {e.date.isoformat(): e for e in found.eight_ks}
        self.assertTrue(by_day["2026-09-01"].serious)
        self.assertIn("4.02 earlier statements can't be relied on", by_day["2026-09-01"].headline)
        self.assertFalse(by_day["2026-12-10"].serious)
        self.assertEqual(by_day["2026-12-10"].headline, "2.02 results of operations")
        self.assertTrue(by_day["2026-12-01"].serious, "its 5.02 has the chief financial officer resigning")
        self.assertIn("a chief executive or financial officer is changing", by_day["2026-12-01"].headline)
        self.assertFalse(by_day["2026-11-20"].serious, "a director elected, who was once a chief executive")
        self.assertNotIn("2026-11-05", by_day, "a 10-Q is not an 8-K")

    def test_press_release_headlines_from_the_exhibit(self):
        found = self.found()
        self.assertEqual([(e.date.isoformat(), e.headline) for e in found.press_releases],
                         [("2026-12-10", "Westfield Financial Reports Record Fourth Quarter Earnings and Raises Dividend")])
        self.assertEqual(found.press_releases[0].url, "https://www.sec.gov/Archives/edgar/data/123/000000012326000000/pr.htm")

    def test_other_forms(self):
        found = self.found()
        said = {(e.kind, e.headline[:5]) for e in found.other_forms}
        self.assertEqual(said, {("other filing", "NT 10"), ("other filing", "25-NS"), ("SEC staff", "a com")})

    def test_news_from_each_source_without_repeats(self):
        found = self.found()
        sources = {e.source for e in found.news}
        self.assertTrue({"Zacks", "The Motley Fool", "Reuters"} <= sources)
        self.assertEqual(len([e for e in found.news if "raises dividend" in e.headline.lower()]), 1, "one story from two publishers")
        fool = [e.url for e in found.news if e.source == "The Motley Fool"]
        self.assertIn("https://www.fool.com/investing/2026/12/22/why-westfield/", fool, "the feed's address without its tracking")
        self.assertNotIn("https://www.fool.com/tech", fool)

    def test_a_story_google_finds_whose_headline_isnt_about_the_company_is_left_out(self):
        headlines = [e.headline for e in self.found().news]
        self.assertIn("Shares (NYSE:WFC) cross their 200-day average", headlines, "it gives the ticker")
        self.assertNotIn("Bank of Gansu seasonal returns chart", headlines)

    def test_which_headlines_are_about_a_company(self):
        ford = events.CompanyNames("Ford Motor Company")
        for headline in ("Ford to end vehicle production in Germany", "Ford’s Quality Problems Spur High Stakes Overhaul", "Buy Detroit? (NYSE: F) and others"):
            self.assertTrue(ford.in_headline_of_found_story(headline, "F"), headline)
        for headline in ("Car makers cut prices (NYSE:FCX)", "F-150 sales fall", "Affordability worsens", "How to ford a river"):
            self.assertFalse(ford.in_headline_of_found_story(headline, "F"), headline)
        citizens = events.CompanyNames("Citizens & Northern Corporation")
        self.assertTrue(citizens.in_headline_of_found_story("Citizens & Northern raises its dividend", "CZNC"))
        self.assertFalse(citizens.in_headline_of_found_story("Citizens Financial Group beats estimates", "CZNC"), "many banks are Citizens")
        self.assertFalse(events.CompanyNames("Juniata Valley Financial Corp.").in_headline_of_found_story("CNB Community Bancorp (CNBB) chart", None))

    def test_a_source_that_is_down_is_a_note(self):
        self.web.down = ["federalreserve.gov", "consumerfinance.gov", "occ.gov"]
        found = self.found()
        self.assertEqual(len(found.notes), 3)
        self.assertIn("the Federal Reserve's enforcement feed couldn't be read", found.notes[0])
        self.assertTrue(any(e.source == "SEC" for e in found.regulators), "the others are still read")

    def test_the_sec_down_leaves_the_news(self):
        self.web.down = ["sec.gov"]
        found = self.found()
        self.assertTrue(found.news)
        self.assertEqual(found.press_releases, [])
        self.assertTrue(any("the 8-Ks" in note or "the SEC's enforcement lists" in note for note in found.notes))


class TestInTheBrief(EventsTestCase):

    def test_company_brief_prints_the_sections(self):
        self.asking = "WFC"
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.run_lisp('(company-brief "creds.json" "WFC")')
        printed = out.getvalue()
        for said in ("Actions by regulators, the last 3 years", "SEC: litigation release LR-26700", "https://www.occ.gov/static/enforcement-actions/ea2026-020.pdf",
                     "Press releases, the last 6 months", "Westfield Financial Reports Record Fourth Quarter Earnings",
                     "8-Ks, the last 12 months, by item", "2026-09-01 ! SEC filing: 4.02", "In the news, the last 45 days", "Zacks: WFC beats estimates",
                     "Red flags"):
            self.assertIn(said, printed)
        self.assertLess(printed.index("Actions by regulators"), printed.index("Red flags"))

    def test_company_brief_says_what_it_could_not_read(self):
        self.asking = "WFC"
        self.web.down = ["justice.gov", "news.google.com"]
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.run_lisp('(company-brief "creds.json" "WFC")')
        printed = " ".join(out.getvalue().split())
        self.assertIn("(Not checked, or only partly: the Department of Justice's press releases couldn't be read", printed)
        self.assertIn("Zacks: WFC beats estimates", printed, "the news that was read")

    def test_company_events_is_a_table_newest_first(self):
        self.asking = "WFC"
        dates = [str(d) for d in self.run_lisp('(table-column (company-events "creds.json" "WFC") "date")').items]
        self.assertEqual(dates, sorted(dates, reverse=True))
        kinds = {str(kind) for kind in self.run_lisp('(table-column (company-events "creds.json" "WFC") "kind")').items}
        self.assertEqual(kinds, {"regulator", "press release", "8-K", "other filing", "SEC staff", "news"})


if __name__ == "__main__":
    unittest.main()
