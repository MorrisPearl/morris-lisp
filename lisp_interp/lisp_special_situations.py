"""Special situations: events that move a stock for reasons that have little to do with its business, found in the filings companies make with
the SEC. For the Lisp interpreter.

  (special-situations creds [:kinds k :days n])

Many of them are too small for an institution to bother with, and some are only open to small holders. The kinds, and the forms each is found by:

  "tender offer"     a company offering to buy its own shares, at a price or within a range (form SC TO-I, and its amendments). Many buy all the
                     shares of holders of fewer than 100 first (the "odd lots"), when others may have only part of theirs bought
  "buyout"           a company being bought for cash: the proxy statement for the holders' vote (DEFM14A, or PREM14A while it is a draft; DEFM14C and
                     PREM14C when a holder of most of the shares has agreed already), a tender offer by the buyer (SC TO-T), or a going-private
                     deal with those who control it (SC 13E3). The gap between the offer and the price is what is earned if it goes through
  "spin-off"         a company about to give its holders the shares of a part of it (form 10-12B, and its amendments). Holders often sell the new
                     shares at once, whatever they are worth
  "bank conversion"  a mutual bank selling shares for the first time, or a bank that a mutual holding company owns most of selling the rest (a
                     "second step"): form S-1, prospectus 424B3, and 8-Ks that speak of the plan of conversion
  "liquidation"      a company that asks its holders to vote to sell what it owns and pay out the money (proxy statements with a plan of
                     liquidation or dissolution)
  "activist"         a holder of more than 5% who says they want something changed (SCHEDULE 13D)

The figures are read from the words of the filings, by the ways such filings are usually written. Where they aren't written that way the figure is
left empty: it is never guessed. Every row has the address of its filing. Read it before you do anything.

How the filings are found: EDGAR's index of every filing of the quarter, by form; and its full-text search, for conversions and liquidations,
which have no form of their own. The prices, market values and trading volumes are Schwab's.
"""

import datetime
import json
import re
import statistics
import urllib.parse
import xml.etree.ElementTree as ElementTree

import lisp_company_screen
import lisp_sec
from lisp_company_events import Reader
from lisp_core import LispDate, LispError, keyword_options
from lisp_data_common import text_list
from lisp_sec_filings import plain_text
from lisp_tables import table_from_tuples

SEC_ARCHIVES = "https://www.sec.gov/Archives/"
FULL_TEXT_SEARCH = "https://efts.sec.gov/LATEST/search-index?"
SEARCH_TRIES = 4                                # the SEC's search often fails, and answers a moment later
SEARCH_PAGE_SIZE = 100                          # what it found, a hundred at a time
SEARCH_PAGES_AT_MOST = 20
INDEX_CACHE_HOURS = 6
FILING_CACHE_HOURS = 24 * 7
MILLION = 1e6
PERCENT = 100.0

# How far back each kind is looked for, in days: a tender offer is over in a month or two, and a spin-off takes most of a year
DAYS_BACK = {"tender offer": 120, "buyout": 180, "spin-off": 365, "bank conversion": 365, "liquidation": 365, "activist": 60}
KINDS = list(DAYS_BACK)
LONGEST_DAYS = 730

BLANK_CHECK_SIC = "6770"                        # a company with no business but to merge with another (a SPAC)
SAVINGS_BANK_SICS = {"6035", "6036", "6022", "6021", "6712"}

COLUMNS = ["kind", "filed", "ticker", "company", "market cap ($M)", "dollar volume a day", "price", "offer from ($)", "offer to ($)", "over the price %", "date", "odd lots first",
           "other party", "stake %", "what it says", "form", "link"]

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = r"(?:%s)\s+\d{1,2},?\s+20\d\d" % MONTHS
A_DATE = re.compile(DATE, re.I)
AMOUNT = r"(?<!\bC)(?<!\bA)(?<!HK)(?<!NZ)\$\s?(\d{1,4}(?:,\d{3})*(?:\.\d+)?)"          # US dollars: not C$, A$, HK$ or NZ$
MOST_READ = 2000000                             # characters of a document's HTML: what is looked for comes before this, and a proxy may be 10 times as long
INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff\u2060"))    # characters of no width, which some filings are full of


def today():
    return datetime.date.today()


def a_day(text):
    """A date as filings write it ("January 19, 2027"), as a date; None if there is no such day."""
    words = re.sub(r"[\s,]+", " ", text).strip().title()
    try:
        return datetime.datetime.strptime(words, "%B %d %Y").date()
    except ValueError:
        return None


def dates_in(text):
    return [day for day in map(a_day, A_DATE.findall(text)) if day]


def dollars(text):
    return float(text.replace(",", ""))


# ---------------------------------------------------------------------------
# A filing
# ---------------------------------------------------------------------------

class Filing:
    """A filing in EDGAR's index: its form, its day, the company it is listed under, and, once it is read, its documents."""

    def __init__(self, form, filed, cik, name, path):
        self.form, self.filed, self.cik, self.name, self.path = form, filed, cik, name, path
        self._whole = None

    @property
    def link(self):
        """The address of the filing's page, with links to all of its documents."""
        return SEC_ARCHIVES + self.path.replace(".txt", "-index.htm")

    def read(self, reader):
        """The whole filing, as sent to the SEC: a heading, and then each document in it."""
        if self._whole is None:
            self._whole = reader.sec(SEC_ARCHIVES + self.path, FILING_CACHE_HOURS)
        return self._whole

    def forget(self):
        """Lets go of the filing's text, which may be several megabytes."""
        self._whole = None

    def documents(self, reader):
        """The filing's documents: a list of (type, content), such as ("EX-99.(A)(1)(A)", "<html>..."), the main one first."""
        found = []
        for part in self.read(reader).split("<DOCUMENT>")[1:]:
            kind = re.search(r"<TYPE>([^\n<]*)", part)
            found.append((kind.group(1).strip().upper() if kind else "", part.split("<TEXT>", 1)[-1]))
        return found

    def main_text(self, reader):
        documents = self.documents(reader)
        return words_of(documents[0][1]) if documents else ""

    def heading(self, reader):
        return self.read(reader).split("<DOCUMENT>", 1)[0]

    def subject(self, reader):
        """The company the filing is about, as (cik, name): the one its heading calls the subject, or the one it is listed under."""
        found = re.search(r"SUBJECT COMPANY:.*?CONFORMED NAME:\s*([^\n]+).*?CENTRAL INDEX KEY:\s*(\d+)", self.heading(reader), re.S)
        return (int(found.group(2)), found.group(1).strip()) if found else (self.cik, self.name)

    def industry_code(self, reader):
        found = re.search(r"STANDARD INDUSTRIAL CLASSIFICATION:[^\n]*\[(\d+)\]", self.heading(reader))
        return found.group(1) if found else None

    def is_canadian(self, reader):
        """Whether the heading gives the company a Canadian address."""
        return bool(CANADIAN_PROVINCES & set(re.findall(r"STATE(?: OF INCORPORATION)?:\s*(\w\w)\b", self.heading(reader))))


def words_of(document):
    """The document's words, from its first MOST_READ characters."""
    return plain_text(document[:MOST_READ]).translate(INVISIBLE)


class Situation:
    """A row of the table. What a kind doesn't have, or the filing doesn't say in a way that can be read, is None."""

    def __init__(self, kind, filing, cik, company, ticker=None, low=None, high=None, date=None, odd_lots=None, party=None, stake=None, says="",
                 comparable=True):
        self.kind, self.filing, self.cik, self.company, self.ticker = kind, filing, cik, company, ticker
        self.low, self.high, self.date, self.odd_lots = low, high, date, odd_lots
        self.party, self.stake, self.says = party, stake, says
        self.comparable = comparable            # whether the offer is all of what a share gets, so that it can be set against the price

    def row(self, facts):
        """The table's row (COLUMNS). facts is Schwab's MarketFacts of the stock, or None."""
        price = facts.price if facts else None
        market_cap = facts.market_value / MILLION if facts and facts.market_value else None
        gap = None
        if self.comparable and self.high is not None and price:
            gap = PERCENT * (self.high / price - 1)
            if self.kind == "buyout" and abs(gap) > FAR_FROM_THE_PRICE:
                gap = None
                self.says += "; the offer is far from the price, so check what a share gets"
        return (self.kind, lisp_day(self.filing.filed), self.ticker, self.company, market_cap, facts.dollar_volume if facts else None, price,
                self.low, self.high, gap, lisp_day(self.date), {True: "yes", False: "no", None: None}[self.odd_lots], self.party, self.stake,
                self.says, self.filing.form, self.filing.link)


def lisp_day(day):
    return LispDate(day.year, day.month, day.day) if day else None


# ---------------------------------------------------------------------------
# Finding the filings
# ---------------------------------------------------------------------------

class Finder:
    """Finds filings, by form in EDGAR's index and by their words in its search, and knows each company's ticker."""

    def __init__(self, credentials_path, who, days):
        self.credentials_path, self.who, self.days = credentials_path, who, days
        self.reader = Reader(credentials_path, who)
        self.ticker_of, self.name_of = {}, {}
        for entry in lisp_sec.sec_download(lisp_sec.TICKERS_URL, credentials_path, who).values():
            self.ticker_of.setdefault(int(entry["cik_str"]), entry["ticker"].replace("-", "."))     # (a company's common stock comes before its other securities)
            self.name_of.setdefault(int(entry["cik_str"]), entry["title"])
        self._index = None

    def since(self, kind):
        return today() - datetime.timedelta(days=self.days or DAYS_BACK[kind])

    def by_form(self, kind, forms):
        """The filings of these forms since the kind's first day, newest first, each once (the index has one under every company it names)."""
        if self._index is None:
            first = min(self.since(each) for each in KINDS)
            wanted = {form for forms in FORMS_READ.values() for form in forms}
            self._index = [Filing(form, datetime.date.fromisoformat(filed), cik, name, path)
                           for cik, name, form, filed, path in lisp_sec.filing_index(self.credentials_path, first, today(), self.who) if form in wanted]
            by_number = {filing.path.split("/")[-1]: filing for filing in self._index}
            self._index = sorted(by_number.values(), key=lambda filing: (filing.filed, filing.path), reverse=True)
        return [filing for filing in self._index if filing.form in forms and filing.filed >= self.since(kind)]

    def by_words(self, kind, phrases, forms):
        """What the SEC's full-text search finds for filings of these forms that have all of the phrases: a list of Found, newest first."""
        found = []
        for page in range(SEARCH_PAGES_AT_MOST):
            query = urllib.parse.urlencode({"q": " ".join('"%s"' % phrase for phrase in phrases), "forms": ",".join(forms), "dateRange": "custom",
                                            "startdt": self.since(kind).isoformat(), "enddt": today().isoformat(), "from": page * SEARCH_PAGE_SIZE})
            hits = self.search(query)["hits"]["hits"]
            found += [Found(hit) for hit in hits]
            if len(hits) < SEARCH_PAGE_SIZE:
                break
        return sorted(found, key=lambda one: one.filed, reverse=True)

    def search(self, query):
        """The answer of the SEC's full-text search, asked again if it fails."""
        for _ in range(SEARCH_TRIES - 1):
            try:
                return json.loads(self.reader.sec(FULL_TEXT_SEARCH + query, INDEX_CACHE_HOURS))
            except LispError:
                pass
        return json.loads(self.reader.sec(FULL_TEXT_SEARCH + query, INDEX_CACHE_HOURS))


class Found:
    """A document the full-text search found: its filing's form and day, its company, and its address."""

    def __init__(self, hit):
        source = hit["_source"]
        accession, self.file_name = hit["_id"].split(":", 1)
        self.form, self.document_type = source["form"], source.get("file_type") or ""
        self.filed = datetime.date.fromisoformat(source["file_date"])
        self.cik = int(source["ciks"][0])
        name = re.match(r"(.*?)\s*(?:\(([A-Z0-9, .-]+)\)\s*)?\(CIK", source["display_names"][0])
        self.name = name.group(1).strip() if name else source["display_names"][0]
        self.ticker = name.group(2).split(",")[0].strip() if name and name.group(2) else None
        self.industry_codes = set(source.get("sics") or [])
        self.link = "%sedgar/data/%d/%s/%s" % (SEC_ARCHIVES, self.cik, accession.replace("-", ""), self.file_name)

    def text(self, reader):
        return words_of(reader.sec(self.link, FILING_CACHE_HOURS))


# ---------------------------------------------------------------------------
# Reading the words
# ---------------------------------------------------------------------------

COVER_LENGTH = 9000                             # characters: an offer's price and last day are on its first page or two
LETTER_LENGTH = 60000                           # a proxy statement's letter to the holders, and its summary
SENTENCE = re.compile(r"(?<=[.;])\s+(?=[A-Z\u201c\u2022(])")
SAYS_LONGEST = 300


def shortened(text):
    text = re.sub(r"\s+", " ", text).strip(" \u2022")
    return text if len(text) <= SAYS_LONGEST else text[:SAYS_LONGEST].rsplit(" ", 1)[0] + " ..."


def sentence_with(text, pattern, but_not=r"(?!)"):
    """The first sentence of the text in which the pattern is found, and the words but_not aren't, shortened; "" if there is none."""
    for paragraph in text.split("\n"):
        if re.search(pattern, paragraph, re.I):
            for sentence in SENTENCE.split(paragraph):
                if re.search(pattern, sentence, re.I) and not re.search(but_not, sentence, re.I):
                    return shortened(sentence)
    return ""


def date_after(text, pattern, filed, within=250, but_not=r"(?!)"):
    """The day of something still to come when the filing was made: the first date in the text, later than the day it was filed, within so many
    characters after the pattern, with none of the words but_not between them; None if there is none."""
    for found in re.finditer(pattern, text, re.I):
        date = A_DATE.search(text, found.end(), found.end() + within)
        day = a_day(date.group(0)) if date else None
        if day and day > filed and not re.search(but_not, text[found.end():date.start()], re.I):
            return day
    return None


# --- a company's offer for its own shares

NOT_LESS_THAN = r"(?:not\s+less|no\s+less|nor\s+less|less)\s+than\s+" + AMOUNT
NOT_MORE_THAN = r"(?:not\s+greater|nor\s+greater|greater|not\s+more|nor\s+more|more|not\s+to\s+exceed|exceed(?:ing)?)\s*(?:than\s+)?" + AMOUNT
RANGE_UP = re.compile(NOT_LESS_THAN + r"[^$]{0,60}" + NOT_MORE_THAN, re.I)
RANGE_DOWN = re.compile(NOT_MORE_THAN + r"[^$]{0,60}" + NOT_LESS_THAN, re.I)
ONE_PRICE = re.compile(r"(?:price|cash)\s+(?:equal\s+to|of)\s+" + AMOUNT + r"|" + AMOUNT + r"\s+per\s+(?:share|unit|ADS)", re.I)
OF_ASSET_VALUE = re.compile(r"(\d{2,3}(?:\.\d+)?)\s?%\s+of\s+(?:the\s+|its\s+|our\s+)?(?:[A-Z]\w+(?:'|\u2019)s\s+)?(?:net\s+asset\s+value|NAV)", re.I)
ASSET_VALUE = re.compile(r"price\s+(?:per\s+share\s+)?equal\s+to\s+(?:the\s+|its\s+|our\s+)?net\s+asset\s+value", re.I)
CLASS_OF_SECURITIES = re.compile(r"([^()]{3,400})\(\s*Titles?\s+of\s+Class", re.I)
SHARES_WORDS = re.compile(r"common|ordinary|shares? of beneficial|capital stock|american depositary", re.I)
NOT_SHARES_WORDS = re.compile(r"options?\b|warrants?|preferred|preference|notes|debentures|convertible|\bbonds?\b", re.I)
ODD_LOT_RULE = re.compile(r"odd[\s-]+lots?\W{0,3}\s*(?:priority|holders?|preference|provision|tender)", re.I)
FINAL_AMENDMENT = re.compile(r"final\s+amendment\s+reporting\s+the\s+results\s+of\s+the\s+tender\s+offer\W{0,4}?\s*[\u2611\u2612xX\u00fe]", re.I)
LONGEST_EXTENSION = datetime.timedelta(days=90)     # a later date than this in an amendment is about something else
MOST_BOUGHT = re.compile(r"up\s+to\s+(\$\s?[\d,.]+(?:\s+million|\s+billion)?|[\d,]{5,}|\d+(?:\.\d+)?\s?%)", re.I)


def offer_document(documents):
    """The offer to purchase: the longest of the filing's exhibits 99, or its main document if it has none."""
    exhibits = [content for kind, content in documents if kind.startswith("EX-99")]
    return words_of(max(exhibits, key=len)) if exhibits else words_of(documents[0][1])


def offer_prices(cover):
    """The least and the most an offer pays for a share, from its first pages; (None, None) if they aren't given as usual."""
    up, down = RANGE_UP.search(cover), RANGE_DOWN.search(cover)
    if up:
        return dollars(up.group(1)), dollars(up.group(2))
    if down:
        return dollars(down.group(2)), dollars(down.group(1))
    one = ONE_PRICE.search(cover)
    price = dollars(one.group(1) or one.group(2)) if one else None
    return price, price


def tender_offers(finder):
    """The offers by companies for their own shares that are still open."""
    situations, seen = [], set()
    filings = finder.by_form("tender offer", FORMS_READ["tender offer"])
    for filing in filings:
        if filing.form != "SC TO-I" or filing.cik in seen or filing.cik not in finder.ticker_of:
            continue
        seen.add(filing.cik)
        documents = filing.documents(finder.reader)
        main = words_of(documents[0][1]) if documents else ""
        securities = CLASS_OF_SECURITIES.search(main)
        named = securities.group(1).strip().split("\n")[-1] if securities else ""
        if not SHARES_WORDS.search(named) or NOT_SHARES_WORDS.search(named):
            continue                                        # (an offer for options, warrants, preferred shares or debt)
        offer = offer_document(documents)
        cover = offer[:COVER_LENGTH]
        low, high = offer_prices(cover)
        ends = date_after(cover, r"\bexpir\w*", filing.filed)
        over = False
        for later in filings:
            if later.cik == filing.cik and later.form == "SC TO-I/A" and later.filed >= filing.filed:
                amended = later.main_text(finder.reader)
                over = over or bool(FINAL_AMENDMENT.search(amended))
                extended = date_after(amended, r"\bextend\w*[^$]{0,300}?\b(?:expir\w*|until|to)\b", later.filed)
                if extended and ends and ends < extended <= ends + LONGEST_EXTENSION:
                    ends = extended
                later.forget()
        if over or (ends and ends < today()):
            continue
        says, comparable = tender_words(cover, high)
        situations.append(Situation("tender offer", filing, filing.cik, filing.name, low=low if comparable else None, high=high if comparable else None,
                                    date=ends, odd_lots=bool(ODD_LOT_RULE.search(offer)), says=says, comparable=comparable))
        filing.forget()
    return situations


def tender_words(cover, high):
    """What to say of an offer for a company's own shares, and whether its price is a price in cash, to be set against the stock's."""
    most = MOST_BOUGHT.search(cover)
    says = "for up to %s%s" % (re.sub(r"\s+", " ", most.group(1)).rstrip(".,"), " of its shares" if "$" in most.group(1) or "%" in most.group(1) else " shares") \
        if most else ""
    if re.search(r"offer\s+to\s+exchange", cover[:1500], re.I):
        return "; ".join(filter(None, [says, "in exchange for other securities, not for cash alone"])), False
    of_value = OF_ASSET_VALUE.search(cover)
    if of_value or ASSET_VALUE.search(cover):
        return "; ".join(filter(None, [says, "at %s of net asset value" % (of_value.group(1) + "%" if of_value else "100%")])), False
    return says, True


# --- a company being bought

CASH_A_SHARE = re.compile(AMOUNT + r"\s*(?:per\s+(?:share|ADS)[^.$]{0,60}?,?\s*)?(?:net\s+(?:to\s+[^$.]{0,30}?)?,?\s*)?(?:in\s+cash|per\s+share\s+in\s+cash)", re.I)
A_PART_OF_A_SHARE = r"\b\d*\.\d+\s+(?!per\b)(?:of\s+an?\s+)?(?:[\w-]+,?\s+){0,8}?shares?\b"      # "0.1 of a validly issued share", "1.45 shares"
SHARES_AFTER = re.compile(r"^[^.]{0,200}?\b(?:and|plus)\b[^.]{0,80}?(?:%s|\ba\s+number\s+of\s+shares\b)" % A_PART_OF_A_SHARE, re.I)
SHARES_BEFORE = re.compile(r"\breceive\b[^$]{0,120}?" + A_PART_OF_A_SHARE, re.I)
AT_MOST_BEFORE = re.compile(r"\bup\s+to\s*$", re.I)          # what a right to a later payment may come to, or a loan
RIGHT_TO_A_LATER_PAYMENT = re.compile(r"contingent\s+value\s+right|\bCVRs?\b")
SPEAKS_TO_THE_HOLDERS = re.compile(r"\byou(?:r)?\b|\bour\s+(?:common\s+stock|stockholders|shareholders)|\bCompany\b|\bShares\b", re.I)
PARTY_AFTER = re.compile(r"(?:wholly[\s-]+owned|indirect|direct)\s+subsidiary\s+of\s+([A-Z][\w&.,'\u2019 -]{2,70}?)(?=\s*(?:\(|,\s+(?:a|an|the|with|and|will|which|in)\b|(?<![A-Z])\.\s|;|$|\n))")
WORDS_BEFORE_CASH = 400
WORDS_BEFORE_NAME = 30
HIGHEST_SHARE_PRICE = 10000.0                   # an amount above this is of the whole deal
AN_ADS = re.compile(AMOUNT + r"\s+(?:in\s+cash\s+)?(?:per|for\s+each)\s+(?:\w+\s+){0,2}ADS\b")       # what trades here is the ADS, which may stand for several shares
ADS_FEE_AT_MOST = 0.25                          # dollars an ADS: the depositary bank's fee for cancelling it, not the price
CANADIAN_PROVINCES = {"A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "B0", "Z4"}      # the SEC's codes, in a filing's heading
FOR_SOME_ONLY = re.compile(r"\bpurchase\s+up\s+to\s+(?:a\s+maximum\s+of\s+|an\s+aggregate\s+of\s+)?([\d,]{5,})\s+(?:outstanding\s+|issued\s+)?(?:shares|ordinary|Shares|ADSs)")
FAR_FROM_THE_PRICE = 50.0                       # percent: an offer this far from the price may not be what I take it for
BUYER_DEFINED = re.compile(r"(?<!laws of )(?<!Laws of )(?<!State of )([A-Z][\w&.\u2019' -]{1,70}?(?:,?\s+(?:Inc|LLC|L\.?L\.?C|L\.?P|Ltd|Limited|Corp|Corporation|S\.A|N\.V|plc|LP)\b\.?)?),?\s+(?:an?|the)\s+"
                           r"[^()\u201c\"]{3,160}\(\s*(?:[^()\u201c\"]*)[\u201c\"](?:Parent|Buyer|Purchaser|Acquiror|Acquirer)[\u201d\"]")
A_DEFINED_WORD = re.compile(r"(?:the\s+)?(?:Ultimate\s+)?(?:Parent|Buyer|Purchaser|Acquiror|Acquirer|Company|Merger\s+Sub)\b", re.I)
PAID_IN_ITS_OWN_SHARES = re.compile(r"receive\b[^$]{0,200}\b[\d.]+\s+shares?\s+of\s+(?:newly[\s-]+issued\s+)?common\s+stock\s+of\s+the\s+Company\b", re.I)  # (it is the buyer)
MARKET_PRICE_BEFORE = re.compile(r"\b(?:closing|market|trading|sales?|reported|average)\s+(?:sales?\s+|trading\s+)?prices?\b[^$]*$", re.I)      # what it trades at, not the offer
WORDS_BEFORE_MARKET_PRICE = 120
PAR_VALUE_BEFORE = re.compile(r"par\s+value(?:\s+of)?\s*$", re.I)


def cash_a_share(text, company):
    """What the holder of a share (or of an ADS, if that is what trades) gets in cash, by the amount the first part of the document gives most
    often, and whether shares come with it: (amount, shares too), or (None, False)."""
    of_an_ads = [dollars(found.group(1)) for found in AN_ADS.finditer(text)
                 if not MARKET_PRICE_BEFORE.search(text[max(0, found.start() - WORDS_BEFORE_MARKET_PRICE):found.start()])]
    of_an_ads = [amount for amount in of_an_ads if amount > ADS_FEE_AT_MOST]
    if of_an_ads:
        return statistics.mode(of_an_ads), False
    amounts, with_shares = [], set()
    first_word = re.split(r"\W+", company.strip())[0]
    for found in CASH_A_SHARE.finditer(text):
        before = text[max(0, found.start() - WORDS_BEFORE_CASH):found.start()]
        if dollars(found.group(1)) > HIGHEST_SHARE_PRICE or PAR_VALUE_BEFORE.search(before) or AT_MOST_BEFORE.search(before) \
                or PAID_IN_ITS_OWN_SHARES.search(before):
            continue
        if SPEAKS_TO_THE_HOLDERS.search(before) or first_word.lower() in before.lower():
            amounts.append(dollars(found.group(1)))
            if SHARES_AFTER.search(text[found.end():found.end() + 300]) or SHARES_BEFORE.search(before):
                with_shares.add(amounts[-1])
    if not amounts:
        return None, False
    usual = statistics.mode(amounts)
    return usual, usual in with_shares


def buyouts(finder):
    """The companies being bought for cash."""
    situations, seen = [], set()
    for filing in finder.by_form("buyout", FORMS_READ["buyout"]):
        if filing.form.startswith(("DEF", "PRE")) and filing.cik not in finder.ticker_of:
            continue                                        # (a merged company, or a fund: nothing to buy)
        cik, company = filing.subject(finder.reader)
        if cik in seen or cik not in finder.ticker_of or filing.industry_code(finder.reader) == BLANK_CHECK_SIC:
            filing.forget()
            continue
        documents = filing.documents(finder.reader)
        text = words_of(documents[0][1])[:LETTER_LENGTH] if documents else ""
        if filing.form in ("SC TO-T", "SC 13E3") and documents:
            text += "\n" + offer_document(documents)[:LETTER_LENGTH]
        cash, shares_too = cash_a_share(text, company)
        if cash is not None:
            seen.add(cik)
            held = r"\bexpir\w*" if filing.form == "SC TO-T" else r"meeting[^$]{0,200}?\b(?:held|on)\b"
            party = other_party(filing, cik, company, finder.ticker_of[cik], text, finder.reader)
            says = [{"SC TO-T": "a tender offer by the buyer", "SC 13E3": "a deal with those who control it"}.get(filing.form,
                    "agreed by written consent, so there is no vote" if filing.form.endswith("14C") else "the holders vote")]
            says += ["part of the payment is in shares"] if shares_too else []
            says += ["with a right to a later payment (a CVR), which isn't counted"] if RIGHT_TO_A_LATER_PAYMENT.search(text) else []
            some_only = FOR_SOME_ONLY.search(text) if filing.form == "SC TO-T" else None
            says += ["for up to %s shares only, so some of yours may come back" % some_only.group(1)] if some_only else []
            day = date_after(text, held, filing.filed)
            says += ["that day has passed, so look for what came of it"] if day and day < today() else []
            canadian = filing.is_canadian(finder.reader) and not re.search(r"US\s?\$|U\.S\.\s?\$", text)
            says += ["the price may be in Canadian dollars"] if canadian else []
            situations.append(Situation("buyout", filing, cik, company, low=cash, high=cash, date=day, party=party,
                                        says="; ".join(says), comparable=not (shares_too or canadian)))
        filing.forget()
    return situations


def other_party(filing, subject_cik, company, ticker, text, reader):
    """The buyer: who filed the tender offer; or the company whose subsidiary the filing says merges with this one."""
    for name, cik in re.findall(r"FILED BY:.*?CONFORMED NAME:\s*([^\n]+).*?CENTRAL INDEX KEY:\s*(\d+)", filing.heading(reader), re.S):
        if int(cik) != subject_cik:
            return name.strip()
    for pattern in (BUYER_DEFINED, PARTY_AFTER):
        for found in pattern.finditer(text):
            name = found.group(1).strip(" ,")
            is_a_place = pattern is BUYER_DEFINED and len(name.split()) == 1 and re.search(r"(?:\bof|,)\s*$", text[max(0, found.start(1) - WORDS_BEFORE_NAME):found.start(1)])
            is_the_company = name == ticker or name.split()[0].lower() == company.split()[0].lower()
            if reads_as_a_name(name) and not is_a_place and not is_the_company:
                return name
    return None


def reads_as_a_name(words):
    """Whether the words could be a company's name: they aren't a word the filing defines (Parent, the Company), and each has a capital letter, or
    is a word such as "of" that names have."""
    return not A_DEFINED_WORD.match(words) and all(word in ("of", "and", "the", "de", "&") or re.search(r"[A-Z0-9]", word) for word in words.split())


# --- a part of a company given to its holders

PARENT_LETTER = re.compile(r"\bDear\s+(?:Fellow\s+)?([A-Z][^\n:]{2,80}?)\s*(?:\([^)]*\)\s*)*(?:Stock|Share|Unit)\s?(?:holder|owner)s?\b")
SPUN_OFF_BY = re.compile(r"\b(?:spin[\s-]?off|separation|distribution)\b[^.]{0,80}?\s(?:by|from)\s+([A-Z][^,(\n]{2,60}?)(?=,|\s*\(|\s+(?:of|and\s+the)\b)")
INFORMATION_STATEMENT_LENGTH = 180000           # its letter, questions and answers, and summary
SHARES_GIVEN = r"distribution\s+date|distribution\s+(?:is\s+expected\s+to|will)\s+(?:be\s+made|occur)|will\s+be\s+distributed"
NOT_THE_DAY = r"\b(?:prior|before|not|if|until|ended|announced)\b"          # between "distribution date" and a date that is something else's
NEW_SHARES_RATIO = re.compile(r"(?:for\s+(?:every|each)\s+[\w.]+(?:\s+\([^)]*\))?\s+(?:ordinary\s+)?shares?|one\s+share\s+of[^.]{0,120}?\s+for\s+(?:every|each))[^.\n]{0,260}", re.I)
UNSET = re.compile(r"\[[\s\u2022\u25cf_]*\]|_{3,}")


def spin_offs(finder):
    """The parts of companies that are being given to their holders."""
    situations, seen = [], set()
    for filing in finder.by_form("spin-off", FORMS_READ["spin-off"]):
        if filing.cik in seen:
            continue
        documents = filing.documents(finder.reader)
        filing.forget()
        text = offer_document(documents)[:INFORMATION_STATEMENT_LENGTH] if documents else ""
        parent = PARENT_LETTER.search(text) or SPUN_OFF_BY.search(text)
        if not parent or not re.search(r"spin[\s-]?off|distribution|separation", text, re.I):
            continue                                        # (a company that registers its shares for another reason; or exhibits alone)
        seen.add(filing.cik)
        ratio = next((shortened(found.group(0)) for found in NEW_SHARES_RATIO.finditer(text) if not UNSET.search(found.group(0))), "")
        situations.append(Situation("spin-off", filing, filing.cik, filing.name, date=date_after(text, SHARES_GIVEN, filing.filed, 120, NOT_THE_DAY),
                                    party=parent.group(1).strip(" ,"), says=ratio or "the number of new shares for each isn't set yet"))
    return situations


# --- a bank's conversion from mutual to stock

SHARES_OFFERED_PHRASES = ["plan of conversion", "subscription offering"]     # depositors may subscribe first; a merger has no such offering
CONVERSION_PLANNED_PHRASES = ["plan of conversion", "mutual"]
PLAN_ADOPTED = r"\badopt\w*\b[^.]{0,200}\bplan\s+of\s+conversion|\bplan\s+of\s+conversion\b[^.]{0,200}\b(?:adopted|approv\w+)"
CONVERSION_DONE = re.compile(r"\bannounc\w+\s+(?:the\s+)?(?:closing|completion)\b[^.]{0,80}\bconversion|\b(?:has|have)\s+completed\b[^.]{0,80}\bconversion"
                             r"|\bconversion\b[^.]{0,80}\b(?:has\s+been|was)\s+(?:completed|consummated)", re.I)
SECOND_STEP = re.compile(r"\bexchange\s+ratio\b", re.I)    # the old shares are exchanged for new ones: there are none to exchange in a first sale
PROSPECTUS_AT_LEAST = 50000                     # characters: a filing shorter than this is a supplement, or a notice
PRICE_OF_NEW_SHARES = re.compile(AMOUNT + r"\s+per\s+share", re.I)
OFFERING_ENDS = r"offering[^$]{0,200}?\bexpir\w*|\bexpir\w*[^$]{0,60}?(?:time)"


def bank_conversions(finder):
    """The mutual banks and mutual holding companies that are selling shares, or have said they will: the newest filing of each, with the price and
    kind of sale from its newest prospectus."""
    found = finder.by_words("bank conversion", SHARES_OFFERED_PHRASES, ["S-1", "424B3"])
    found += finder.by_words("bank conversion", CONVERSION_PLANNED_PHRASES, ["8-K"])
    filings_of = {}
    for one in sorted(found, key=lambda one: one.filed, reverse=True):
        is_main = one.document_type.startswith(("S-1", "424B3", "8-K", "EX-99.1"))
        if is_main and (one.industry_codes & SAVINGS_BANK_SICS or not one.industry_codes):
            filings_of.setdefault(re.sub(r"\s*/\w+/?$", "", one.name), []).append(one)       # ("Columbia Financial, Inc./MD/" is the new company)
    situations = []
    for company, filings in filings_of.items():
        newest = filings[0]
        text = newest.text(finder.reader)
        if not re.search(r"\b(?:bank|savings)\b", text[:COVER_LENGTH], re.I):
            continue
        prospectus = text
        for one in filings[1:]:
            if len(prospectus) < PROSPECTUS_AT_LEAST and one.form.startswith(("S-1", "424B3")):
                prospectus = one.text(finder.reader)
        is_long = len(prospectus) >= PROSPECTUS_AT_LEAST
        if not is_long and (not re.search(PLAN_ADOPTED, text, re.I) or re.search(r"\bmerger\s+agreement\b", text, re.I)):
            continue                                        # (a mention of a conversion: another bank's, say, that this one is merging with)
        price = PRICE_OF_NEW_SHARES.search(prospectus[:COVER_LENGTH]) if is_long else None
        price = dollars(price.group(1)) if price else None
        ends = date_after(prospectus[:LETTER_LENGTH], OFFERING_ENDS, filings[-1].filed) if is_long else None
        second = SECOND_STEP.search(prospectus) if is_long else re.search(r"\bMHC\b", text)
        says = "the second step of a mutual holding company's bank" if second else "a mutual bank's first sale of shares"
        situations.append(Situation("bank conversion", newest, newest.cik, company, ticker=newest.ticker, low=price, high=price, date=ends,
                                    says="%s: %s" % (says, conversion_stage(newest, text, ends)), comparable=False))
    return situations


def conversion_stage(newest, text, ends):
    """How far a conversion has come, by its newest filing."""
    if CONVERSION_DONE.search(text) and newest.form.startswith("8-K"):
        return "completed"
    if ends and ends < today():
        return "the time to order shares is over"
    if newest.form == "424B3":
        return "the shares are being offered"
    if newest.form.startswith("8-K"):
        return sentence_with(text, PLAN_ADOPTED) or "planned"
    return "registered, and not offered yet"


# --- a company that sells what it owns and pays out the money

LIQUIDATION_PHRASES = ["plan of dissolution", "plan of liquidation", "plan of complete liquidation"]
PROXY_FORMS = ["DEFM14A", "PREM14A", "DEF 14A", "PRE 14A"]
LIQUIDATION_VOTE = (r"\b(?:to\s+(?:consider\s+and\s+(?:vote\s+(?:up)?on|approve)|approve(?:\s+and\s+adopt)?|adopt)|proposal\s+to\s+(?:approve|adopt))\b"
                    r"[^.]{0,250}?\b(?:plan\s+of\s+(?:complete\s+)?(?:liquidation|dissolution)|voluntary\s+(?:liquidation|dissolution)|dissolution\s+and\s+liquidation"
                    r"|liquidation\s+and\s+dissolution)")
PAID_OUT = re.compile(r"distribut\w*[^.$]{0,250}?" + AMOUNT + r"\s*(?:per\s+share\s*)?(?:to|and|-|\u2013|\u2014)\s*" + AMOUNT + r"\s*(?:per\s+(?:common\s+)?share|per\s+unit)", re.I)


def liquidations(finder):
    """The companies whose holders are asked to vote to wind it up."""
    found = {}
    for phrase in LIQUIDATION_PHRASES:
        for one in finder.by_words("liquidation", [phrase], PROXY_FORMS):
            if one.document_type == one.form and one.industry_codes and BLANK_CHECK_SIC not in one.industry_codes:     # (a fund has no code)
                found[one.link] = one
    situations, seen = [], set()
    for one in sorted(found.values(), key=lambda one: one.filed, reverse=True):
        if one.cik in seen:
            continue
        text = one.text(finder.reader)
        vote = sentence_with(text[:LETTER_LENGTH], LIQUIDATION_VOTE, but_not=r"\badjourn")
        if not vote or re.search(r"\btrust\s+account\b", text[:LETTER_LENGTH], re.I):      # (a mention of one; or a SPAC under another code)
            continue
        seen.add(one.cik)
        paid = PAID_OUT.search(text)
        low, high = (dollars(paid.group(1)), dollars(paid.group(2))) if paid else (None, None)
        meets = date_after(text[:LETTER_LENGTH], r"\bmeeting[^$]{0,200}?\b(?:held|on)\b", one.filed)
        voted = bool(meets and meets < today())             # (some may have been paid out since, so what is left isn't what the filing says)
        situations.append(Situation("liquidation", one, one.cik, one.name, ticker=one.ticker, low=low, high=high, date=meets,
                                    says=("the vote was due by now; " if voted else "") + vote, comparable=not voted))
    return situations


# --- a large holder who wants a change

# What they want, by the words for it, in a sentence that says it as a fact or an intention
DEMANDS = [("says the shares are undervalued", r"undervalued|significant\s+discount|trad\w+\s+(?:well\s+)?below"),
           ("has or wants seats on the board", r"nominat\w+|board\s+representation|(?:seats?|directors?)\s+(?:on|to)\s+the\s+(?:issuer(?:'|\u2019)s\s+)?board|reconstitut\w+"),
           ("wants the company, or a part of it, sold", r"sale\s+of\s+the\s+(?:company|issuer)|strategic\s+(?:alternatives|review)|explor\w+\s+(?:a\s+)?sale"),
           ("wrote to the board", r"(?:sent|deliver\w+|issued)\s+(?:a|an)\s+(?:\w+\s+){0,2}letter|open\s+letter"),
           ("asks for votes", r"solicit\w*\s+(?:of\s+)?(?:proxies|consents)|proxy\s+(?:contest|statement)"),
           ("offers to buy the company", r"proposal\s+to\s+acquire|offer\s+to\s+acquire|acquire\s+all\s+of\s+the\s+(?:outstanding|issued)")]
CONTROL_PERCENT = 50.0                          # a holder of this much needn't ask for anything
ONLY_A_MAYBE = re.compile(r"\b(?:may|might|could|would|reserves?|from\s+time\s+to\s+time|no\s+(?:present|current)|not|without|except|if)\b", re.I)


def demands_in(purpose):
    """What a holder says they want: the labels of DEMANDS whose words are in a sentence that isn't only a maybe, or a denial."""
    sentences = [sentence for sentence in SENTENCE.split(re.sub(r"\s+", " ", purpose)) if not ONLY_A_MAYBE.search(sentence)]
    return [label for label, pattern in DEMANDS if any(re.search(pattern, sentence, re.I) for sentence in sentences)]


def xml_texts(document, name):
    """The texts of every element of this name, in whatever namespace."""
    return [element.text.strip() for element in document.iter() if element.tag.split("}")[-1] == name and element.text and element.text.strip()]


def activists(finder):
    """The new holders of more than 5% who say they want something."""
    situations = []
    for filing in finder.by_form("activist", FORMS_READ["activist"]):
        content = next((content for kind, content in filing.documents(finder.reader) if kind.startswith("SCHEDULE 13D")), "")
        filing.forget()
        xml_text = re.search(r"<edgarSubmission.*</edgarSubmission>", content, re.S)
        if not xml_text:
            continue
        document = ElementTree.fromstring(xml_text.group(0))
        issuer = [int(cik) for cik in xml_texts(document, "issuerCIK") if cik.isdigit()]
        demands = demands_in(" ".join(xml_texts(document, "transactionPurpose")))
        stakes = [float(stake) for stake in xml_texts(document, "percentOfClass") if re.fullmatch(r"\d+(?:\.\d+)?", stake)]
        if not issuer or issuer[0] not in finder.ticker_of or not demands or (stakes and max(stakes) >= CONTROL_PERCENT):
            continue
        holders = xml_texts(document, "reportingPersonName")
        situations.append(Situation("activist", filing, issuer[0], xml_texts(document, "issuerName")[0], party=holders[0] if holders else None,
                                    stake=max(stakes) if stakes else None, says="; ".join(demands)))
    return situations


# ---------------------------------------------------------------------------
# The table
# ---------------------------------------------------------------------------

FORMS_READ = {"tender offer": ["SC TO-I", "SC TO-I/A"], "buyout": ["DEFM14A", "PREM14A", "DEFM14C", "PREM14C", "SC TO-T", "SC 13E3"],
              "spin-off": ["10-12B", "10-12B/A"], "activist": ["SCHEDULE 13D"]}
FINDERS = {"tender offer": tender_offers, "buyout": buyouts, "spin-off": spin_offs, "bank conversion": bank_conversions,
           "liquidation": liquidations, "activist": activists}


def special_situations(credentials_path, *options):
    """(special-situations creds [:kinds k :days n]) -- events that move a stock for reasons that have little to do with its business, found in the
    filings companies make with the SEC: a table with a row for each, by kind, the newest first. :kinds is one or a list of "tender offer" (a
    company's offer for its own shares that is still open), "buyout" (a company being bought for cash), "spin-off", "bank conversion", "liquidation" and
    "activist" (a new holder of more than 5% who says they want something); all of them, unless you say. :days is how many days of filings are
    read: 60 for activists, 120 for tender offers, 180 for buyouts, and a year for the others, unless you say.

    The columns: kind, filed, ticker, company, market cap ($M), dollar volume a day (how much of it trades), price (these three are Schwab's), offer from ($) and offer to ($) (what a share gets; the same if it is
    one price), over the price % (how far the most it may get is above the price), date (when the offer ends, the holders meet, or the shares are given), odd lots first (whether an
    offer takes all the shares of holders of fewer than 100 before the others'), other party (the buyer, the parent, or the holder), stake %, what it
    says, form, and link. A figure that the filing doesn't give in one of the usual ways is left empty. Read the filing before you do
    anything. The first run takes some minutes, and one soon after it a few seconds."""
    who = "special-situations"
    given = keyword_options(options, ("kinds", "days"), who)
    kinds = text_list(given["kinds"], who, ":kinds") if given.get("kinds") else KINDS
    unknown = [kind for kind in kinds if kind not in KINDS]
    if unknown:
        raise LispError('%s: there is no kind "%s" -- the kinds are %s' % (who, unknown[0], ", ".join('"%s"' % kind for kind in KINDS)))
    days = given.get("days")
    if days is not None and (isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= LONGEST_DAYS):
        raise LispError("%s: :days is a whole number of days, from 1 to %d" % (who, LONGEST_DAYS))
    finder = Finder(credentials_path, who, days)
    situations = [situation for kind in KINDS if kind in kinds for situation in finder.reader.attempt("The kind %s" % kind, FINDERS[kind], finder)]
    for note in finder.reader.notes:
        print(note)
    for situation in situations:
        situation.ticker = situation.ticker or finder.ticker_of.get(situation.cik)
        situation.company = finder.name_of.get(situation.cik, situation.company)
    facts = lisp_company_screen.market_facts(credentials_path, sorted({one.ticker for one in situations if one.ticker}), who)
    return table_from_tuples([one.row(facts.get(one.ticker)) for one in situations], COLUMNS)


BUILTINS = {
    "special-situations": special_situations,
}
