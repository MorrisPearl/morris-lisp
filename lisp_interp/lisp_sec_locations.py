"""Where a company's stores, restaurants, or other places are, for the Lisp interpreter: the tables (or lists) of a 10-K that count them by state.

A retailer's or restaurant chain's 10-K usually has, under "Item 2. Properties" or in the description of its business, a table such as
"State / Number of Stores". No two companies lay it out alike, and none of it is tagged, so this reads the filing's tables:

  1. A table with cells that are names of states (or their two letter abbreviations) is a candidate. Several states may be side by side in a row
     ("Alabama 12   Montana 3"): each state's numbers are the cells after it, up to the next state.
  2. Of the columns of numbers, the one of the count is chosen: the one headed "Total"; else the latest year's; else the last, if it is the sum of
     the others; else the sum of those headed owned, leased, company or franchised; else the first. Columns of square feet, dollars or percents are
     left out.
  3. If the table has a row "Total", the states (and the other places) must add up to it; a table that does is preferred, and said to be checked.

A list in words, "Alabama (12), Arizona (3), ...", is read the same way. What is found is as good as the filing's layout allows: the column "check"
says whether it added up to the company's own total.
"""

import datetime
import gzip
import html.parser
import http.client
import re
import time
import urllib.request

from lisp_core import LispError, NIL, keyword_options
from lisp_tables import table_from_tuples
import lisp_sec
import lisp_sec_filings
import lisp_sec_segments

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO", "connecticut": "CT", "delaware": "DE",
    "district of columbia": "DC", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA",
    "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
    "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR",
    "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT",
    "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}
ABBREVIATIONS = set(STATES.values())
OTHER_NAMES = {"washington, d.c.": "DC", "washington d.c.": "DC", "washington, dc": "DC", "washington dc": "DC", "d.c.": "DC"}
# Rows of a table that are places, though not states: they count toward its total.
OTHER_PLACES = re.compile(r"^(puerto rico|guam|virgin islands|u\.?s\.? virgin islands|canada|mexico|international|other|ontario|alberta|"
                          r"british columbia|united kingdom)\b", re.I)
FOOTNOTE = re.compile(r"(\s*\(\s*[a-z0-9*†]{1,2}\s*\)|[*†‡\s.:]+|\s+\d)$", re.I)
NUMBER = re.compile(r"^\(?(\d{1,3}(,\d{3})+|\d+)\)?$")
ZERO_MARKS = {"-", "—", "–", "―", "−"}
NOT_A_COUNT = re.compile(r"square|feet|sq\.|sq ft|acre|\$|%|percent|revenue|sales|room|slot|seat|gaming|capacity|megawatt|customer|employee|"
                         r"year (opened|acquired|entered)|entered|since|expir|growth|change|increase|decrease|net new|opened|closed", re.I)
TOTAL_HEADING = re.compile(r"\btotal\b", re.I)
PARTS = re.compile(r"\b(owned|leased|company|franchise|franchised|licensed)\b", re.I)
YEAR = re.compile(r"\b(19|20)\d\d\b")
PLACE_WORDS = ("restaurant", "store", "dealership", "hospital", "casino", "theatre", "theater", "club", "salon", "center", "centre", "shop",
               "school", "campus", "branch", "facility", "facilities", "community", "communities", "unit", "location", "properties", "property")
MINIMUM_STATES = 2
LIST_MINIMUM_STATES = 6             # a list in words must name this many, or it is just a sentence about states
LARGEST_COUNT = 30000               # a number bigger than this is not a count of places
CHECK_TOLERANCE = 0.02              # the states add up to the table's total if within this fraction of it
CONTEXT_CHARACTERS = 2000           # the words before a table that say what it counts
HEADER_ROWS = 6
FIRST_YEAR = 2005
DEFAULT_YEARS = 1


def state_of(text):
    """The abbreviation of the state a cell names, or None. Footnote marks are ignored."""
    words = text.strip()
    for _ in range(3):
        words = FOOTNOTE.sub("", words).strip()
    if words in ABBREVIATIONS:
        return words
    lower = words.lower()
    return STATES.get(lower) or OTHER_NAMES.get(text.strip().lower().rstrip("*"))


def number_of(text):
    """The count a cell holds (a dash is none), or None if it holds something else."""
    words = text.strip().replace(" ", "")
    if words in ZERO_MARKS:
        return 0
    found = NUMBER.match(words)
    return int(found.group(1).replace(",", "")) if found else None


class Spanned(str):
    """A copy of a cell that spans several columns: it heads them all, but its number is counted once."""


class TableReader(html.parser.HTMLParser):
    """The rows of one table as lists of cell texts, a cell spanning n columns given n times."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.cell, self.span = [], None, 1

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            self.cell = []
            try:
                self.span = max(1, int(dict(attrs).get("colspan") or 1))
            except ValueError:
                self.span = 1
        elif tag in ("p", "div", "br") and self.cell is not None:
            self.cell.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            text = " ".join("".join(self.cell).replace("\xa0", " ").split())
            if not self.rows:
                self.rows.append([])
            self.rows[-1] += [text] + [Spanned(text)] * (self.span - 1)
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)


def grid_of(table_html):
    reader = TableReader()
    reader.feed(table_html)
    reader.close()
    return [row for row in reader.rows if row]


def state_cells(row):
    """[(first column, state)] of a row; a spanned cell is one."""
    found, column = [], 0
    while column < len(row):
        state = state_of(row[column])
        end = column + 1
        while end < len(row) and row[end] == row[column]:
            end += 1
        if state:
            found.append((column, state, end))
        column = end
    return found


def segments_of(grid):
    """The rows of states and their numbers: [(state, {offset: number}, column of the state)], and the index of the first such row."""
    found, first = [], None
    for index, row in enumerate(grid):
        cells = state_cells(row)
        for position, (column, state, after) in enumerate(cells):
            stop = cells[position + 1][0] if position + 1 < len(cells) else len(row)
            numbers = {}
            for at in range(after, stop):
                value = number_of(row[at])
                if value is not None and not isinstance(row[at], Spanned):
                    numbers[at - after] = value
            found.append((state, numbers, after))
            first = index if first is None else first
    return found, first


def heading_of(grid, first, column):
    """The words over a column, above the first row of states."""
    words = []
    for row in grid[max(0, first - HEADER_ROWS):first]:
        if column < len(row) and row[column] and row[column] not in words and number_of(row[column]) is None:
            words.append(row[column])
        elif column < len(row) and YEAR.fullmatch(row[column].strip()):
            words.append(row[column])
    return " ".join(words)


def chosen_offsets(grid, segments, first):
    """The offsets (columns after the state) whose sum is the count."""
    usable = {}
    for offset in sorted({o for _, numbers, _ in segments for o in numbers}):
        values = [numbers[offset] for _, numbers, _ in segments if offset in numbers]
        heading = heading_of(grid, first, segments[0][2] + offset)
        if len(values) * 2 >= len(segments) and max(values) <= LARGEST_COUNT and not NOT_A_COUNT.search(heading) \
                and not all(1900 < v < 2100 for v in values):
            usable[offset] = heading
    if not usable:
        return []
    offsets = list(usable)
    totals = [o for o in offsets if TOTAL_HEADING.search(usable[o])]
    years = {o: max(int(m.group(0)) for m in YEAR.finditer(usable[o])) for o in offsets if YEAR.search(usable[o])}
    if totals:
        if years:
            latest = max(years.get(o, 0) for o in totals)
            totals = [o for o in totals if years.get(o, 0) == latest]
        return [totals[-1]]
    if len(set(years.values())) > 1:
        latest = max(years.values())
        return chosen_among(segments, [o for o in offsets if years.get(o) == latest], usable)
    return chosen_among(segments, offsets, usable)


def chosen_among(segments, offsets, headings):
    if len(offsets) >= 3:
        rows = [numbers for _, numbers, _ in segments if offsets[-1] in numbers]
        adds_up = sum(numbers[offsets[-1]] == sum(numbers.get(o, 0) for o in offsets[:-1]) for numbers in rows)
        if rows and adds_up >= 0.8 * len(rows):
            return [offsets[-1]]
    parts = [o for o in offsets if PARTS.search(headings[o])]
    return parts if len(parts) > 1 else offsets[:1]


def total_rows_sum(grid, offsets, after):
    """The number of a row headed "Total", or None."""
    for row in reversed(grid):
        label = next((cell for cell in row if cell), "")
        if re.match(r"^(grand\s+)?total", label, re.I):
            values = [number_of(row[after + o]) for o in offsets if after + o < len(row)]
            if values and all(v is not None for v in values):
                return sum(values)
            numbers = [number_of(c) for c in row if not isinstance(c, Spanned) and number_of(c) is not None]
            return numbers[-1] if numbers else None
    return None


def other_rows_sums(grid, offsets, after):
    """(the sum of the rows of places that are not states, the sum of every other row): both without rows headed "Total" and the headings."""
    places, others = 0, 0
    for row in grid:
        label = next((cell for cell in row if cell), "")
        if state_of(label) or re.match(r"^(grand\s+)?(sub)?total", label, re.I) or number_of(label) is not None or state_cells(row):
            continue
        value = sum(number_of(row[after + o]) or 0 for o in offsets if after + o < len(row))
        others += value
        if OTHER_PLACES.match(label):
            places += value
    return places, others


class Found:
    """What one table (or list) says: states {abbreviation: count}, checked (True if it added up to its own total, False if it did not, None if it
    had none), and what it counts (a word, or "")."""

    def __init__(self, states, checked, counts, kind):
        self.states, self.checked, self.counts, self.kind = states, checked, counts, kind

    def score(self):
        return (self.counts != "", self.checked is True, self.checked is not False, len(self.states), sum(self.states.values()))


def what_is_counted(grid, first, before):
    """The kind of place a table counts, from its headings and the words before it: the word met last ("" if none)."""
    heading = " ".join(" ".join(row) for row in grid[:first]).lower()
    for text in (heading, lisp_sec_filings.plain_text("<div>%s</div>" % before).lower()):
        places = [(text.rfind(word), word) for word in PLACE_WORDS if word in text]
        if places:
            return max(places)[1]
    return ""


def table_found(table_html, before):
    grid = grid_of(table_html)
    segments, first = segments_of(grid)
    if len({state for state, numbers, _ in segments if numbers}) < MINIMUM_STATES:
        return None
    offsets = chosen_offsets(grid, segments, first)
    if not offsets:
        return None
    states = {}
    for state, numbers, _ in segments:
        count = sum(numbers.get(o, 0) for o in offsets)
        if count > 0:
            states[state] = states.get(state, 0) + count
    if len(states) < MINIMUM_STATES:
        return None
    after = segments[0][2]
    total = total_rows_sum(grid, offsets, after)
    checked = None
    if total:
        counted = sum(states.values())
        places, others = other_rows_sums(grid, offsets, after)       # (countries, say, which the company's total includes)
        checked = any(abs(counted + extra - total) <= CHECK_TOLERANCE * total for extra in (0, places, others))
    return Found(states, checked, what_is_counted(grid, first, before), "table")


NAMES_PATTERN = "|".join(sorted((name.title() for name in STATES), key=len, reverse=True))
LISTED = re.compile(r"\b(%s|District of Columbia)\s*(?:\(\s*(\d{1,4})\s*\)|[–—:-]\s*(\d{1,4})\b)" % NAMES_PATTERN)


def list_found(text):
    """A list in words: "Alabama (12), Arizona (3)"."""
    states = {}
    for name, bracketed, dashed in LISTED.findall(text):
        states[STATES[name.lower()]] = int(bracketed or dashed)
    if len(states) < LIST_MINIMUM_STATES:
        return None
    first = LISTED.search(text)
    before = text[max(0, first.start() - CONTEXT_CHARACTERS):first.start()].lower()
    places = [(before.rfind(word), word) for word in PLACE_WORDS if word in before]
    return Found(states, None, max(places)[1] if places else "", "list")


TABLE = re.compile(r"<table\b.*?</table>", re.I | re.S)
SOME_STATE = re.compile(r">\s*(?:(?i:%s)|%s)\b" % (NAMES_PATTERN, "|".join(sorted(ABBREVIATIONS))))


def locations_in(document):
    """The best account of places by state in a filing's document (HTML): a Found, or None."""
    document = re.sub(r"<ix:header.*?</ix:header>", "", document, flags=re.S | re.I)
    best = None
    for match in TABLE.finditer(document):
        table_html = match.group(0)
        if len(SOME_STATE.findall(table_html)) < MINIMUM_STATES:
            continue
        found = table_found(table_html, document[max(0, match.start() - 8 * CONTEXT_CHARACTERS):match.start()][-CONTEXT_CHARACTERS * 4:])
        if found and (best is None or found.score() > best.score()):
            best = found
    listed = list_found(lisp_sec_filings.plain_text(document))
    if listed and (best is None or listed.score() > best.score()):
        best = listed
    return best


# ---------------------------------------------------------------------------
# A company's filings
# ---------------------------------------------------------------------------

SECONDS_BETWEEN_REQUESTS = 0.5      # the SEC allows 10 requests a second, and blocks for going over: stay well under
TOO_MANY_REQUESTS = 429
SECONDS_TO_WAIT_WHEN_TOLD = 300     # the SEC blocks for some minutes
TEN_K_FORMS = ("10-K", "10-K405", "10-KT", "10-KSB")


def fetch(url, agent, pause=SECONDS_BETWEEN_REQUESTS, tries=1):
    """A filing, straight from the SEC and not kept: there are too many of them to keep. If the SEC says requests are coming too fast, and tries is
    more than 1, waits and asks again."""
    time.sleep(pause)
    request = urllib.request.Request(url, headers={"User-Agent": agent, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                data = gzip.decompress(data)
    except (OSError, http.client.HTTPException) as problem:
        if tries > 1 and getattr(problem, "code", None) == TOO_MANY_REQUESTS:
            time.sleep(SECONDS_TO_WAIT_WHEN_TOLD)
            return fetch(url, agent, pause, tries - 1)
        raise LispError("company-locations: %s: %s" % (url, problem))
    return data.decode("utf-8", errors="replace")


def ten_ks(credentials_path, cik, first_year, who):
    """The company's annual reports filed since first_year: [(filing date, report date, url)], newest first."""
    time.sleep(SECONDS_BETWEEN_REQUESTS)
    answer = lisp_sec_filings.sec_json(lisp_sec_filings.SUBMISSIONS_URL % cik, credentials_path, who)
    rows = lisp_sec_filings.filing_rows(cik, answer["filings"]["recent"])
    for older in answer["filings"].get("files", []):
        if older.get("filingTo", "9999") >= str(first_year):
            time.sleep(SECONDS_BETWEEN_REQUESTS)
            rows += lisp_sec_filings.filing_rows(cik, lisp_sec_filings.sec_json(
                lisp_sec_filings.OLDER_SUBMISSIONS_URL % older["name"], credentials_path, who))
    found = [(row["filing-date"], row["report-date"], row["url"]) for row in rows
             if row["form"] in TEN_K_FORMS and row["filing-date"] >= str(first_year)]
    return sorted(found, reverse=True)


def company_locations(credentials_path, company, *options):
    """(company-locations creds company [:years 1]) -- where a company's stores, restaurants, hospitals or other places are, from its latest 10-K's
    table (or list) by state: a table of filed (the 10-K's date), state, count, counts (what is counted, a word met near the table), check ("adds
    up" if the states come to the table's own total, "no total" if it has none, "does not add up" otherwise) and from ("table" or "list").
    :years n reads the last n annual reports. A company without such a table has no rows."""
    who = "company-locations"
    given = keyword_options(options, ("years",), who)
    years = given.get("years", DEFAULT_YEARS)
    if isinstance(years, bool) or not isinstance(years, int) or years < 1:
        raise LispError("%s: :years is a whole number, 1 or more" % who)
    cik = lisp_sec.company_cik(credentials_path, company, who)
    agent = lisp_sec.user_agent(credentials_path, who)
    rows = []
    for filed, _, url in ten_ks(credentials_path, cik, FIRST_YEAR, who)[:years]:
        found = locations_in(fetch(url, agent))
        if found:
            rows += [(filed, state, count, found.counts, check_words(found.checked), found.kind)
                     for state, count in sorted(found.states.items(), key=lambda item: (-item[1], item[0]))]
    return table_from_tuples(rows, ["filed", "state", "count", "counts", "check", "from"])


def check_words(checked):
    return "no total" if checked is None else "adds up" if checked else "does not add up"


# ---------------------------------------------------------------------------
# Revenue by state or region (tagged numbers)
# ---------------------------------------------------------------------------
# Since about 2019 a 10-K's numbers are tagged (lisp_sec_segments.py), and some say what part of the country a revenue is from: along the
# "geography" axis, or because the company's business segments are parts of the country (homebuilders' "West", casinos' "Las Vegas").

YEAR_OF_DAYS = (350, 380)           # a period this long is a year
REGION = re.compile(r"(north|south|east|west|central|midwest|mid[ -]?atlantic|mountain|pacific|atlantic|gulf|southeast|northeast|southwest|"
                    r"northwest|new england|sunbelt|heartland|great lakes|rockies|coast|las vegas|carolinas)", re.I)
# Words that make a member a part of the world, not of the United States
ABROAD = re.compile(r"europe|asia|africa|latin|middle east|international|americas|emea|apac|foreign|outside|north america|south america|"
                    r"central america|west indies|china|japan|korea", re.I)


def place_kind(member):
    """What a member of an axis names: "state", "region", or None (a country, the world's parts, or not a place)."""
    name = lisp_sec_segments.member_name(member)
    if name in ABBREVIATIONS or state_of(name):
        return "state"
    if REGION.search(name) and not ABROAD.search(name):
        return "region"
    return None


def geography_in(document):
    """The latest year's revenue by state or region tagged in a filing: [(axis, name, kind, dollars)], largest first."""
    numbers = lisp_sec_segments.revenue_numbers(document)
    years = [(concept, dimensions, start, end, value) for concept, dimensions, start, end, value in numbers
             if start and YEAR_OF_DAYS[0] <= (datetime.date.fromisoformat(end) - datetime.date.fromisoformat(start)).days <= YEAR_OF_DAYS[1]]
    if not years:
        return []
    latest = max(end for _, _, _, end, _ in years)
    found = {}
    for concept, dimensions, start, end, value in years:
        axes = {axis: member for axis, member in dimensions}
        for wanted in ("geography", "business"):
            axis = lisp_sec_segments.AXES[wanted]
            if end != latest or axis not in axes or any(a != axis and a not in lisp_sec_segments.OTHER_ALLOWED_AXES for a in axes):
                continue
            kind = place_kind(axes[axis])
            if kind:
                key = (wanted, lisp_sec_segments.member_name(axes[axis]), kind)
                found[key] = max(value, found.get(key, 0.0))
    return sorted(((axis, name, kind, value) for (axis, name, kind), value in found.items()), key=lambda row: -row[3])


def geographic_segments(credentials_path, company):
    """(geographic-segments creds company) -- the revenue its latest 10-K tags by state or by region of the country: a table of filed, axis
    ("geography", or "business" for segments that are places), place, kind ("state" or "region") and revenue (dollars, the latest year). No rows
    if it tags none."""
    who = "geographic-segments"
    cik = lisp_sec.company_cik(credentials_path, company, who)
    filings = ten_ks(credentials_path, cik, FIRST_YEAR, who)
    rows = []
    if filings:
        filed, _, url = filings[0]
        rows = [(filed, *row) for row in geography_in(fetch(url, lisp_sec.user_agent(credentials_path, who)))]
    return table_from_tuples(rows, ["filed", "axis", "place", "kind", "revenue"])


BUILTINS = {
    "company-locations": company_locations,
    "geographic-segments": geographic_segments,
}
