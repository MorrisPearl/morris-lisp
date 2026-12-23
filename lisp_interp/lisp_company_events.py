"""What has happened around a company: its regulators' actions, press releases, 8-Ks, and the news. For company-brief (lisp_company_brief.py).

  (company-events creds ticker)        a table of everything found, newest first: date, kind, source, headline, link, and a "!" where it is serious

Every source is free, and read the way a person would read it (an address anyone can open; nothing past a paywall, and no sign-in):

  Regulators   the SEC's lists of litigation releases, administrative proceedings and trading suspensions (sec.gov), and the staff's comment
               letters (in the company's own list of filings); the Federal Reserve's feed of enforcement actions; the OCC's search of enforcement
               actions; the CFPB's list of enforcement actions; the Department of Justice's press releases with the company's name in the title
               (those that settle, charge or fine); and a news search for words such as "consent order" or "civil penalty", which is how
               the rest (the FDIC, FINRA, the states) are found when the press covers them. The FDIC's own list (orders.fdic.gov) has no
               certificate chain a program can verify, and fdic.gov refuses programs, so the FDIC is left to the news search.
  Press        the headline of each press release the company filed as an exhibit (99.1) to an 8-K, linked to the exhibit
  8-Ks         each 8-K of the last year by its item numbers (what each is for), the serious ones marked
  News         FMP's news, Google News, and The Motley Fool (its public feed, and Google News's list of its articles: the headline and a
               link, and no more; reading an article is up to you and your membership)
  Other forms  late-filing notices, notices of leaving an exchange or of deregistration, and the staff's comment letters

A source that is down or refuses is a note in the brief, not an error. A regulator's list names a company in different ways, so a name is
matched by its words (see CompanyNames): an action against "Wells Fargo Bank, N.A." is found for "Wells Fargo & Company". Check what is shown.
"""

import datetime
import email.utils
import html
import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ElementTree

import lisp_fmp
import lisp_http
import lisp_sec
import lisp_sec_filings
from lisp_core import LispError, LispString, Pair, list_to_pairs
from lisp_tables import column_vector, make_table_value

SECONDS_BETWEEN_REQUESTS = 0.3          # the SEC allows 10 a second and blocks for going over; the others are asked as gently
LIST_CACHE_HOURS = 6
DOCUMENT_CACHE_HOURS = 24 * 7
DAYS_IN_A_MONTH = 30.4
DAYS_IN_A_YEAR = 365.25

REGULATOR_YEARS = 3                     # actions older than this are left out
REGULATOR_ITEMS = 12                    # the newest this many are shown
SEC_LIST_PAGES = {"litigation-releases": 3, "administrative-proceedings": 3, "trading-suspensions": 1}   # 100 a page
EIGHT_K_MONTHS = 12
EIGHT_K_SHOWN = 12                      # in the brief: all the serious ones, and the newest of the others that tell of a change, to this many
EIGHT_K_PRESS_RELEASES_READ = 8         # the newest 8-Ks with results or an announcement, whose exhibit is read for a headline
OFFICER_FILINGS_READ = 6                # the newest item 5.02 8-Ks, read to see whether a chief executive or financial officer is changing
PRESS_RELEASE_MONTHS = 6
HEADLINE_SHORTEST, HEADLINE_LONGEST = 25, 250   # characters: a press release's headline is a line of about this length
HEADLINE_SHOWN = 160                    # a longer one is cut here (a first line may run into the names of those who speak)
NEWS_DAYS = 45
NEWS_READ = 30                          # asked of FMP
NEWS_SHOWN = 15
COMMENT_LETTERS_SHOWN = 4
COMMENT_LETTER_YEARS = 2
OTHER_FORM_YEARS = 3
WORDS_FOR_SAME_HEADLINE = 8             # two headlines that begin with the same words are one story
MAX_STEM_LENGTH_TO_REJECT = 4           # a one-word name this short or shorter is too common to look for alone

SEC_SITE = "https://www.sec.gov"
SEC_LIST_URL = SEC_SITE + "/enforcement-litigation/%s?page=%d"
FED_ENFORCEMENT_FEED = "https://www.federalreserve.gov/feeds/press_enforcement.xml"
OCC_SEARCH_URL = "https://apps.occ.gov/EASearch/api/WebSearch/Actions?"
OCC_DOCUMENT_URL = "https://www.occ.gov/static/enforcement-actions/ea%s.pdf"
OCC_PAGE_URL = "https://apps.occ.gov/EASearch/?"
CFPB_SITE = "https://www.consumerfinance.gov"
CFPB_LIST_URL = CFPB_SITE + "/enforcement/actions/"
DOJ_SEARCH_URL = "https://www.justice.gov/api/v1/press_releases.json?"
GOOGLE_NEWS_URL = "https://news.google.com/rss/search?"
FOOL_FEED = "https://www.fool.com/feeds/index.aspx"
FOOL_SITE = "fool.com"
DOJ_ITEMS_READ = 40

# Words in a Department of Justice title that say it is about the company's own conduct, not (say) a robbery of one of its branches
DOJ_CONDUCT_WORDS = ("agree", "settle", "pay", "resolve", "penalt", "fine", "forfeit", "plead", "guilty", "deferred prosecution",
                     "non-prosecution", "false claims", "to resolve", "charged", "investigation")
ENFORCEMENT_HEADLINE = re.compile(r"consent|cease|penalt|\bfin(?:e|ed|es)\b|enforcement|subpoena|settle|sanction|probe|investigat|charges|order|violat|"
                                  r"lawsuit|sues|\bsued\b|indict|plead|fraud", re.I)
ENFORCEMENT_NEWS_WORDS = '"consent order" OR "cease and desist" OR "civil penalty" OR fined OR "enforcement action" OR subpoena OR "settles with"'

# The words that end a company's name without being its name (Inc, Corporation, & Co), and those that say what kind of company it is
LEGAL_WORDS = {"inc", "incorporated", "corp", "corporation", "company", "co", "ltd", "limited", "plc", "llc", "lp", "the", "na", "nv", "sa",
               "ag", "and", "de"}
KIND_WORDS = {"financial", "bancorp", "bancorporation", "bancshares", "holdings", "holding", "group", "bank", "banks", "trust", "services",
              "international", "technologies", "capital", "corp", "bankshares"}
COMPANY_WORDS = LEGAL_WORDS | KIND_WORDS | {"n", "a", "association", "national", "savings", "bancorp", "partners"}
COMMON_NAMES = {"first", "united", "american", "national", "community", "citizens", "peoples", "southern", "northern", "western", "eastern",
                "central", "pacific", "atlantic", "home", "heritage", "security", "summit", "premier", "independent", "valley", "state",
                "farmers", "merchants", "commerce", "republic", "century", "liberty", "union", "federal", "mutual", "great", "new"}

# 8-K items: what each is, and whether it is serious (HIGH: read it now; MEDIUM: a change in the company; the others are routine)
HIGH, MEDIUM, ROUTINE = 2, 1, 0
EIGHT_K_ITEMS = {
    "1.01": ("a material agreement entered into", MEDIUM), "1.02": ("a material agreement terminated", HIGH),
    "1.03": ("bankruptcy or receivership", HIGH), "1.04": ("a mine safety notice", MEDIUM), "1.05": ("a cybersecurity incident", HIGH),
    "2.01": ("an acquisition or sale of assets completed", MEDIUM), "2.02": ("results of operations", ROUTINE),
    "2.03": ("a direct financial obligation created", MEDIUM), "2.04": ("an event that makes a debt due early", HIGH),
    "2.05": ("exit or disposal costs", MEDIUM), "2.06": ("a material impairment", HIGH),
    "3.01": ("a notice of delisting, or of failing a listing rule", HIGH), "3.02": ("an unregistered sale of shares", MEDIUM),
    "3.03": ("a change in the rights of shareholders", MEDIUM), "4.01": ("a change of auditor", HIGH),
    "4.02": ("earlier statements can't be relied on (a restatement)", HIGH), "5.01": ("a change in control", HIGH),
    "5.02": ("an officer or director leaving, or joining, or pay", MEDIUM), "5.03": ("a change in the charter or bylaws", ROUTINE),
    "5.04": ("a pause in employees' share plans", MEDIUM), "5.05": ("a change in the code of ethics", MEDIUM),
    "5.06": ("a change in shell company status", MEDIUM), "5.07": ("the results of a shareholder vote", ROUTINE),
    "5.08": ("the date of a shareholder meeting", ROUTINE), "6.01": ("an asset-backed report", ROUTINE),
    "7.01": ("a disclosure (Regulation FD)", ROUTINE), "8.01": ("other events", ROUTINE), "9.01": ("exhibits", ROUTINE),
}
PRESS_RELEASE_ITEMS = {"2.02", "7.01", "8.01"}
OFFICER_ITEM = "5.02"
OFFICER_TITLES = re.compile(r"chief executive officer|chief financial officer|\bCEO\b|\bCFO\b|president and chief|chairman and chief", re.I)
OFFICER_LEAVES = re.compile(r"resign|terminat|retire|step(?:s|ping)? down|depart|removed|will leave|no longer serve|separat", re.I)
OFFICER_WINDOW = 400                    # characters around a title in which a departure word makes it a departure
EXHIBIT_PATTERN = re.compile(r'<a href="([^"]+)"[^>]*>[^<]*</a>\s*</td>\s*<td[^>]*>\s*(EX-99\.1)\s*</td>', re.I)
ITEM_502_HEADING = re.compile(r"Departure of Directors or Certain Officers;.*?Compensatory Arrangements of Certain Officers", re.I | re.S)
PRESS_RELEASE_SKIP = re.compile(r"^(for )?immediate release|^ex-\d|\.html?\b|^news release|^press release|^contact|^media|^investor|^exhibit|^\W*$|"
                                r"^(january|february|march|april|may|june|july|august|september|october|november|december)\b|"
                                r"^\(?(nyse|nasdaq)|^[A-Za-z .,]+, [A-Z]{2}\b|^\d|^https?:|^@", re.I)

LATE_FORMS = ("NT ",)
LEAVING_FORMS = ("15-", "25")           # 15-12B, 15-12G: no longer registered; 25, 25-NSE: leaving an exchange
LEAVING_MEANINGS = {"25": "notice of removal of a class of its securities from an exchange (a redeemed preferred series is common)",
                    "15": "a class of its securities is no longer registered with the SEC"}
COMMENT_LETTER_FORM = "UPLOAD"


def today():
    return datetime.date.today()


# ---------------------------------------------------------------------------
# What is found
# ---------------------------------------------------------------------------

class Event:
    """One thing that happened: when, what kind (regulator, press release, 8-K, news, other), who says so, the headline, a link, and
    whether it is serious (a "!")."""

    def __init__(self, date, kind, source, headline, url, serious=False, level=ROUTINE):
        self.date, self.kind, self.source, self.level = date, kind, source, level
        self.headline = " ".join(str(headline).split())
        self.url, self.serious = url, serious


def parse_day(text):
    try:
        return datetime.date.fromisoformat(str(text)[:len("YYYY-MM-DD")])
    except ValueError:
        return None


def rfc_day(text):
    """The day of an RSS feed's date (Wed, 23 Dec 2026 00:30:01 -0500, or 20 Dec 2026 20:51:40 -0500), or None."""
    try:
        return email.utils.parsedate_to_datetime(str(text)).date()
    except (TypeError, ValueError):
        return None


def clean(text):
    """Text from markup: tags gone, entities read, spaces joined."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(text or ""))).split())


# ---------------------------------------------------------------------------
# A company's name, as others write it
# ---------------------------------------------------------------------------

def name_words(text):
    return re.findall(r"[a-z0-9]+", str(text).lower().replace("&", " and "))


def without_trailing(words, endings):
    words = list(words)
    while len(words) > 1 and words[-1] in endings:
        words.pop()
    return words


class CompanyNames:
    """The ways to look for a company: its name without Inc, Corp or & Co ("wells fargo"), and, if what is left is distinctive,
    without words such as Financial or Bancorp too ("webster", for Webster Financial). A text names the company if it has either, as words."""

    def __init__(self, name):
        self.full = without_trailing(name_words(name), LEGAL_WORDS)
        short = without_trailing(self.full, LEGAL_WORDS | KIND_WORDS)
        distinctive = len(short) > 1 or (short[0] not in COMMON_NAMES and len(short[0]) > MAX_STEM_LENGTH_TO_REJECT)
        self.short = short if distinctive else self.full
        self.full_pattern = self.pattern_of(self.full)
        self.short_pattern = self.pattern_of(self.short)
        self.short_is_one_word = len(self.short) == 1

    @staticmethod
    def pattern_of(words):
        return re.compile(r"\b%s\b" % r"\W+".join(map(re.escape, words)))

    @property
    def display(self):
        return " ".join(word.capitalize() for word in self.full)

    @property
    def search_text(self):
        """What to search a regulator's list for: the shortest way the company is named."""
        return " ".join(self.short)

    def named_in(self, text, exactly=False):
        """Whether the text names the company. A one-word name (Webster) counts only beside a word that says it is a company or a bank,
        so that "Webster Bank, N.A." is found and "John Webster" is not; `exactly` asks for the whole name (without Inc or Corp)."""
        spaced = " ".join(name_words(text))
        if self.full_pattern.search(spaced):
            return True
        if exactly or not self.short_pattern.search(spaced):
            return False
        return not self.short_is_one_word or any(word in COMPANY_WORDS for word in spaced.split())

    def in_headline_of_found_story(self, headline, ticker):
        """Whether the headline of a story that a search for the company's name found is about it. The story has the whole name
        somewhere, so less will do in its headline: the name, long or short; its first word, with a capital ("Ford recalls 700,000
        cars"), unless many companies' names have it ("First", "Bank"); or the ticker as headlines give it: (NASDAQ:WBS), (WBS), $WBS."""
        spaced = " ".join(name_words(headline))
        if self.full_pattern.search(spaced) or self.short_pattern.search(spaced):
            return True
        first_word = self.full[0]
        if len(first_word) > 1 and first_word not in COMMON_NAMES | COMPANY_WORDS:
            if re.search(r"\b(%s|%s)\b" % (first_word.capitalize(), first_word.upper()), headline):
                return True
        return bool(ticker) and re.search(r"[:($]\s*%s\b" % re.escape(str(ticker)), headline) is not None


# ---------------------------------------------------------------------------
# Reading the web
# ---------------------------------------------------------------------------

_last_request = [0.0]


def wait_a_moment():
    passed = time.time() - _last_request[0]
    if passed < SECONDS_BETWEEN_REQUESTS:
        time.sleep(SECONDS_BETWEEN_REQUESTS - passed)
    _last_request[0] = time.time()


class Reader:
    """Reads addresses, slowly, and keeps the notes of what couldn't be read."""

    def __init__(self, credentials_path, who):
        self.credentials_path, self.who, self.notes = credentials_path, who, []

    def web(self, url, cache_hours=LIST_CACHE_HOURS):
        return lisp_http.as_text(lisp_http.download(url, cache_hours, None, self.who, wait=wait_a_moment))

    def sec(self, url, cache_hours=LIST_CACHE_HOURS):
        agent = lisp_sec.user_agent(self.credentials_path, self.who)
        headers = list_to_pairs([Pair(LispString("User-Agent"), LispString(agent))])
        return lisp_http.as_text(lisp_http.download(url, cache_hours, headers, self.who, wait=wait_a_moment))

    def json(self, url):
        return json.loads(self.web(url))

    def attempt(self, label, read, *arguments):
        """What read(*arguments) finds, or [] and a note of why not."""
        try:
            return read(*arguments)
        except (LispError, ElementTree.ParseError, ValueError, KeyError, TypeError, AttributeError) as problem:
            self.notes.append("%s couldn't be read (%s)" % (label, str(problem)[:150]))
            return []


def feed_items(text):
    """The items of an RSS feed: (title, link, day, description, source's name)."""
    root = ElementTree.fromstring(text.lstrip("\ufeff").strip())
    items = []
    for item in root.iter("item"):
        source = item.find("source")
        items.append((clean(item.findtext("title")), (item.findtext("link") or "").strip(), rfc_day(item.findtext("pubDate")),
                      clean(item.findtext("description")), clean(source.text) if source is not None else None, item))
    return items


# ---------------------------------------------------------------------------
# Regulators
# ---------------------------------------------------------------------------

SEC_ROW = re.compile(r'<time datetime="(\d{4}-\d\d-\d\d)[^"]*"[^>]*>.*?release-view__respondents\'><a href=\'([^\']*)\'>([^<]*)</a>'
                     r'(?:.*?view-table_subfield_value">([^<]*)<)?', re.S)
SEC_LIST_KINDS = {"litigation-releases": "litigation release", "administrative-proceedings": "administrative proceeding",
                  "trading-suspensions": "trading suspension"}


def sec_list_events(reader, names, earliest):
    """The SEC's enforcement lists: the rows that name the company."""
    found = []
    for page_name, pages in SEC_LIST_PAGES.items():
        for page in range(pages):
            text = reader.sec(SEC_LIST_URL % (page_name, page))
            for rows in text.split("pr-list-page-row")[1:]:
                row = SEC_ROW.search(rows)
                if not row:
                    continue
                day, link, respondents, release = parse_day(row.group(1)), row.group(2), clean(row.group(3)), clean(row.group(4))
                if day and day >= earliest and names.named_in(respondents):
                    found.append(Event(day, "regulator", "SEC", "%s %s: %s" % (SEC_LIST_KINDS[page_name], release, respondents),
                                       urllib.parse.urljoin(SEC_SITE, link), serious=True))
    return found


def fed_events(reader, names, earliest):
    found = []
    for title, link, day, description, _, _ in feed_items(reader.web(FED_ENFORCEMENT_FEED)):
        if day and day >= earliest and names.named_in(title + " " + description):
            found.append(Event(day, "regulator", "Federal Reserve", title, link, serious=True))
    return found


def occ_document_url(document_number, name):
    """The PDF of an OCC action (named for its document number, such as 2021-035), or the OCC's search for the others."""
    if re.fullmatch(r"\d{4}-\d{3}", str(document_number)):
        return OCC_DOCUMENT_URL % document_number
    return OCC_PAGE_URL + urllib.parse.urlencode({"q": document_number or name})


def occ_events(reader, names, earliest):
    found = []
    answer = reader.json(OCC_SEARCH_URL + urllib.parse.urlencode({"q": names.search_text, "instOnly": "true"}))
    for action in answer:
        day = parse_day(action.get("CompleteDate"))
        institution = action.get("BankName") or action.get("CompanyName") or ""
        if not day or day < earliest or not names.named_in(institution):
            continue
        kind = str(action.get("EnforcementTypeDescription") or action.get("EnforcementTypeCode") or "action").split(" (")[0]
        amount = action.get("Amount")
        text = "%s against %s%s" % (kind, institution, "; penalty of $%s" % format(round(amount), ",") if amount else "")
        found.append(Event(day, "regulator", "OCC", text, occ_document_url(action.get("DocumentNumber"), institution), serious=True))
    return found


CFPB_ENTRY = re.compile(r'<article class="o-post-preview".*?datetime="(\d{4}-\d\d-\d\d)[^"]*".*?<a href="(/enforcement/actions/[^"]+)">'
                        r'([^<]+)</a>.*?o-post-preview__description">(.*?)</div>', re.S)


def cfpb_events(reader, names, earliest):
    found = []
    for day_text, link, title, description in CFPB_ENTRY.findall(reader.web(CFPB_LIST_URL)):
        day = parse_day(day_text)
        if day and day >= earliest and names.named_in(clean(title)):
            found.append(Event(day, "regulator", "CFPB", clean(description) or clean(title), CFPB_SITE + link, serious=True))
    return found


def doj_events(reader, names, earliest):
    found = []
    query = {"pagesize": DOJ_ITEMS_READ, "sort": "date", "direction": "DESC", "parameters[title]": names.search_text}
    for release in reader.json(DOJ_SEARCH_URL + urllib.parse.urlencode(query))["results"]:
        title = clean(release.get("title"))
        try:
            day = datetime.date.fromtimestamp(int(release.get("date")))
        except (TypeError, ValueError):
            continue
        if day >= earliest and names.named_in(title, exactly=True) and any(word in title.lower() for word in DOJ_CONDUCT_WORDS):
            found.append(Event(day, "regulator", "Department of Justice", title, release.get("url"), serious=True))
    return found


def google_news(reader, query):
    """Google News's list for a search: events of kind news, whose source is the publication."""
    address = GOOGLE_NEWS_URL + urllib.parse.urlencode({"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"})
    found = []
    for title, link, day, _, source, _ in feed_items(reader.web(address)):
        if source and title.endswith(" - " + source):
            title = title[:-len(" - " + source)]
        if day:
            found.append(Event(day, "news", source or "Google News", title, link))
    return found


def company_news_events(reader, names, ticker):
    """Google News's stories of the last NEWS_DAYS days whose headlines name the company. It finds every page with the name anywhere on
    it, and for a company in little news most of those are about something else: a list of stocks, or another bank."""
    found = google_news(reader, '"%s" when:%dd' % (names.display, NEWS_DAYS))
    return [event for event in found if names.in_headline_of_found_story(event.headline, ticker)]


def enforcement_news_events(reader, names, earliest):
    """Enforcement the regulators above don't list (the FDIC, FINRA, the states), as the press reports it."""
    days = (today() - earliest).days
    events = google_news(reader, '"%s" (%s) when:%dd' % (names.display, ENFORCEMENT_NEWS_WORDS, days))
    return [Event(e.date, "regulator", "news (%s)" % e.source, e.headline, e.url) for e in events
            if e.date >= earliest and names.named_in(e.headline) and ENFORCEMENT_HEADLINE.search(e.headline)]


# ---------------------------------------------------------------------------
# The SEC's list of the company's filings: 8-Ks, press releases, other forms
# ---------------------------------------------------------------------------

def items_of(filing):
    return [item for item in str(filing.get("items") or "").split(",") if item]


def eight_k_description(items):
    return "; ".join("%s %s" % (item, EIGHT_K_ITEMS.get(item, ("an item the SEC has added", ROUTINE))[0]) for item in items if item != "9.01")


def eight_k_level(items):
    return max([EIGHT_K_ITEMS.get(item, (None, ROUTINE))[1] for item in items] or [ROUTINE])


def item_text(document, item):
    """The words of a filing's item (from its heading to the next item's)."""
    text = ITEM_502_HEADING.sub(" ", lisp_sec_filings.plain_text(document))
    start = re.search(r"item\s+%s\b" % re.escape(item), text, re.I)
    if not start:
        return ""
    end = re.search(r"\bitem\s+\d\.\d\d\b", text[start.end():], re.I)
    return text[start.end():start.end() + end.start()] if end else text[start.end():]


def officer_leaving(text):
    """Whether the words of an item 5.02 have a chief executive or financial officer leaving."""
    for title in OFFICER_TITLES.finditer(text):
        around = text[max(0, title.start() - OFFICER_WINDOW):title.end() + OFFICER_WINDOW]
        if OFFICER_LEAVES.search(around):
            return True
    return False


def eight_k_events(reader, company_filings, earliest):
    """Each 8-K since earliest, by its items; an item 5.02 is read, to see whether the chief executive or financial officer is changing."""
    found, officers_read = [], 0
    for filing in sorted(company_filings, key=lambda f: f["filing-date"], reverse=True):
        day = parse_day(filing["filing-date"])
        if not filing["form"].startswith("8-K") or not day or day < earliest:
            continue
        items = items_of(filing)
        level = eight_k_level(items)
        text = eight_k_description(items) or "no items listed"
        if OFFICER_ITEM in items and officers_read < OFFICER_FILINGS_READ:
            officers_read += 1
            try:
                if officer_leaving(item_text(reader.sec(filing["url"], DOCUMENT_CACHE_HOURS), OFFICER_ITEM)):
                    text += " -- a chief executive or financial officer is changing"
                    level = HIGH
            except LispError as problem:
                reader.notes.append("an 8-K's item 5.02 (%s) couldn't be read (%s)" % (filing["filing-date"], str(problem)[:100]))
        found.append(Event(day, "8-K", "SEC filing", text, filing["url"], serious=level == HIGH, level=level))
    return found


def press_release_headline(document):
    """The headline of a press release: the first line of its text that is as long as a headline and isn't a date, a contact, or "for immediate release"."""
    for line in lisp_sec_filings.plain_text(document).split("\n"):
        line = " ".join(line.split())
        if HEADLINE_SHORTEST <= len(line) <= HEADLINE_LONGEST and not PRESS_RELEASE_SKIP.search(line):
            return line if len(line) <= HEADLINE_SHOWN else line[:HEADLINE_SHOWN].rsplit(" ", 1)[0] + " ..."
    return None


def press_release_events(reader, company_filings, cik, earliest):
    """The headline of the press release (exhibit 99.1) of each recent 8-K for results or an announcement."""
    found, read = [], 0
    for filing in sorted(company_filings, key=lambda f: f["filing-date"], reverse=True):
        day = parse_day(filing["filing-date"])
        if day is None or day < earliest:
            break
        if not filing["form"].startswith("8-K") or not PRESS_RELEASE_ITEMS & set(items_of(filing)) or read >= EIGHT_K_PRESS_RELEASES_READ:
            continue
        read += 1
        accession = filing["accession"]
        folder = lisp_sec_filings.ARCHIVES_URL % (int(cik), accession.replace("-", ""), "")
        try:
            exhibit = EXHIBIT_PATTERN.search(reader.sec(folder + accession + "-index.htm", DOCUMENT_CACHE_HOURS))
            if not exhibit:
                continue
            link = urllib.parse.urljoin(SEC_SITE, re.sub(r"^/ix\?doc=", "", exhibit.group(1)))
            headline = press_release_headline(reader.sec(link, DOCUMENT_CACHE_HOURS))
        except LispError as problem:
            reader.notes.append("the press release of the 8-K of %s couldn't be read (%s)" % (filing["filing-date"], str(problem)[:100]))
            continue
        if headline:
            found.append(Event(day, "press release", "company (8-K exhibit 99.1)", headline, link))
    return found


def other_form_events(company_filings, today_):
    """Late-filing notices, notices of leaving an exchange or of deregistration, and the staff's comment letters."""
    found, letters = [], 0
    for filing in sorted(company_filings, key=lambda f: f["filing-date"], reverse=True):
        day, form = parse_day(filing["filing-date"]), filing["form"]
        if day is None:
            continue
        age = (today_ - day).days / DAYS_IN_A_YEAR
        if form == COMMENT_LETTER_FORM:
            if age <= COMMENT_LETTER_YEARS and letters < COMMENT_LETTERS_SHOWN:
                letters += 1
                found.append(Event(day, "SEC staff", "SEC filing", "a comment letter from the SEC's staff on its filings", filing["url"]))
        elif age <= OTHER_FORM_YEARS and form.startswith(LATE_FORMS):
            found.append(Event(day, "other filing", "SEC filing", "%s: notice that a report will be late" % form, filing["url"], serious=True))
        elif age <= OTHER_FORM_YEARS and form.startswith(LEAVING_FORMS):
            meaning = LEAVING_MEANINGS[form[:len("15")] if form.startswith("15") else form[:len("25")]]
            found.append(Event(day, "other filing", "SEC filing", "%s: %s" % (form, meaning), filing["url"]))
    return found


# ---------------------------------------------------------------------------
# News
# ---------------------------------------------------------------------------

def fmp_news_events(reader, ticker, earliest):
    articles = lisp_fmp.fmp_list(reader.credentials_path, "/stable/news/stock",
                                 {"symbols": lisp_fmp.fmp_symbol(ticker), "limit": NEWS_READ}, reader.who, cache_hours=1)
    found = []
    for article in articles:
        day = parse_day(article.get("publishedDate"))
        if day and day >= earliest and article.get("title"):
            found.append(Event(day, "news", article.get("publisher") or article.get("site") or "FMP", article["title"], article.get("url")))
    return found


def fool_feed_events(reader, names, ticker, earliest):
    """The Motley Fool's public feed (the newest articles of all): those that tag the ticker or name the company in the headline."""
    tagged = re.compile(r"[A-Z]+:%s\)" % re.escape(str(ticker).upper()))
    found = []
    for title, link, day, description, _, item in feed_items(reader.web(FOOL_FEED)):
        body = item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or ""
        if day and day >= earliest and (tagged.search(html.unescape(body)) or names.named_in(title)):
            found.append(Event(day, "news", "The Motley Fool", title, link.split("?")[0]))
    return found


def fool_search_events(reader, names, earliest):
    """The Motley Fool's articles about the company, as Google News lists them (headline and link only)."""
    events = google_news(reader, '"%s" site:%s when:%dd' % (names.display, FOOL_SITE, (today() - earliest).days))
    return [Event(e.date, "news", "The Motley Fool", e.headline, e.url) for e in events if e.date >= earliest and names.named_in(e.headline)]


def same_story(headline):
    return " ".join(name_words(headline)[:WORDS_FOR_SAME_HEADLINE])


def without_repeats(events):
    seen, kept = set(), []
    for event in events:
        key = same_story(event.headline)
        if key not in seen:
            seen.add(key)
            kept.append(event)
    return kept


# ---------------------------------------------------------------------------
# All of it
# ---------------------------------------------------------------------------

class CompanyEvents:
    """Everything found about one company, by kind (see Event), and the notes of what couldn't be read."""

    def __init__(self, reader, name, ticker, cik, filings, today_):
        names = CompanyNames(name)
        regulator_start = today_ - datetime.timedelta(days=round(REGULATOR_YEARS * DAYS_IN_A_YEAR))
        news_start = today_ - datetime.timedelta(days=NEWS_DAYS)
        eight_k_start = today_ - datetime.timedelta(days=round(EIGHT_K_MONTHS * DAYS_IN_A_MONTH))
        release_start = today_ - datetime.timedelta(days=round(PRESS_RELEASE_MONTHS * DAYS_IN_A_MONTH))
        self.names = names
        attempt = reader.attempt

        regulators = []
        for label, read in (("the SEC's enforcement lists", sec_list_events), ("the Federal Reserve's enforcement feed", fed_events),
                            ("the OCC's enforcement actions", occ_events), ("the CFPB's enforcement actions", cfpb_events),
                            ("the Department of Justice's press releases", doj_events), ("the news search for enforcement", enforcement_news_events)):
            regulators += attempt(label, read, reader, names, regulator_start)
        self.regulators = sorted(without_repeats(regulators), key=lambda e: e.date, reverse=True)

        filings = filings or []
        self.eight_ks = attempt("the 8-Ks", eight_k_events, reader, filings, eight_k_start)
        self.press_releases = attempt("the press releases", press_release_events, reader, filings, cik, release_start) if cik else []
        self.other_forms = other_form_events(filings, today_)

        news = attempt("FMP's news", fmp_news_events, reader, ticker, news_start)
        news += attempt("Google News", company_news_events, reader, names, ticker)
        news += attempt("the Motley Fool's feed", fool_feed_events, reader, names, ticker, news_start)
        news += attempt("Google News's list of the Motley Fool's articles", fool_search_events, reader, names, news_start)
        self.news = sorted(without_repeats(sorted([e for e in news if e.date >= news_start], key=lambda e: e.date, reverse=True)),
                           key=lambda e: e.date, reverse=True)
        self.notes = reader.notes

    def all(self):
        return self.regulators + self.press_releases + self.eight_ks + self.other_forms + self.news


def read_events(credentials_path, who, name, ticker, cik, filings, today_):
    return CompanyEvents(Reader(credentials_path, who), name, ticker, cik, filings, today_)


# ---------------------------------------------------------------------------
# The lines of the brief, and the table
# ---------------------------------------------------------------------------

LINK_INDENT = "      "


def event_lines(events, limit):
    lines = []
    for event in events[:limit]:
        lines.append("  %s %s %s: %s" % (event.date.isoformat(), "!" if event.serious else " ", event.source, event.headline))
        lines.append(LINK_INDENT + str(event.url))
    if len(events) > limit:
        lines.append("  (and %d more)" % (len(events) - limit))
    return lines


def section(title, events, limit, nothing):
    return [title] + (event_lines(events, limit) if events else ["  " + nothing]) + [""]


def eight_ks_shown(eight_ks):
    """Every serious 8-K and every one that tells of a change (item 1.01 and the like), and the newest others, up to EIGHT_K_SHOWN in all."""
    chosen = [e for e in eight_ks if e.serious]
    for event in eight_ks:
        if len(chosen) >= EIGHT_K_SHOWN:
            break
        if not event.serious and event.level >= MEDIUM:
            chosen.append(event)
    return [e for e in eight_ks if e in chosen]


def brief_lines(found, name):
    """The sections of the brief that come from the events."""
    lines = section("Actions by regulators, the last %d years (! marks one found in a regulator's own list)" % REGULATOR_YEARS, found.regulators,
                    REGULATOR_ITEMS, "None found for %s (see the note below on what is looked at)." % found.names.display)
    lines += section("Press releases, the last %d months (headline of the 8-K's exhibit 99.1)" % PRESS_RELEASE_MONTHS, found.press_releases,
                     EIGHT_K_PRESS_RELEASES_READ, "None found in its 8-Ks.")
    shown = eight_ks_shown(found.eight_ks)
    lines += section("8-Ks, the last %d months, by item (! marks a serious one)" % EIGHT_K_MONTHS, shown, len(shown), "None filed.")
    if len(shown) < len(found.eight_ks):
        lines.insert(-1, "  (%d more, of the usual kinds, are in company-events)" % (len(found.eight_ks) - len(shown)))
    if found.other_forms:
        lines += section("Other filings: late-filing notices, leaving an exchange, the SEC staff's comments", found.other_forms,
                         len(found.other_forms), "")
    lines += section("In the news, the last %d days (FMP, Google News, The Motley Fool)" % NEWS_DAYS, found.news, NEWS_SHOWN, "None found.")
    return lines


def table_of(found):
    events = sorted(found.all(), key=lambda e: e.date, reverse=True)
    columns = [("date", lambda e: e.date.isoformat()), ("kind", lambda e: e.kind), ("source", lambda e: e.source),
               ("headline", lambda e: e.headline), ("link", lambda e: str(e.url)), ("serious", lambda e: "!" if e.serious else "")]
    return make_table_value([(name, column_vector([get(e) for e in events])) for name, get in columns])
