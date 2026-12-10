"""What a baby bond's prospectus says: when the company may call it, and at what price, read from the prospectus's words,
for the Lisp interpreter.

  (baby-bond-terms creds name [ticker])     a baby bond's terms, with the lines of the prospectus they were read from

A baby bond (see lib/baby_bonds.lsp) can nearly always be called -- redeemed by the company before it is due -- and a
bond priced above its call price that is called soon loses the difference. When it can be called isn't in any free
list of the bonds; it is in the prospectus the bond was sold with, at the SEC, in words like these:

  "On or after March 30, 2024, we may redeem the debentures, in whole at any time or in part from time to time, at
   their principal amount plus accrued and unpaid interest"                        (American Financial's AFGB)

or in a table of prices that step down ("On or after January 31, 2026, but prior to January 31, 2027 ... $25.50"). So
the prospectus is found and read:

  1. Found with EDGAR's full-text search for the bond's title ("5.875% Subordinated Debentures due 2059") in the
     prospectus filings (424B1 to 424B5) of its issuer, the earliest: the issuer's SEC number (CIK) is from the SEC's
     list of tickers, which has many baby bonds' own tickers (Ford's F/PRB is F-PB there), or else its name.
  2. Read sentence by sentence (and line by line, for the rows of a table of prices):
       a call when the company likes: "on or after <date>" (or "beginning with the interest payment date of <date>",
           or "on <date> ... and on any interest payment date thereafter"), at the price the sentence gives (a percent
           of the principal, dollars per $25, or "principal amount" or "par" for 100%), or the next sentence's, or
           par if neither gives one; or "at any time", from the start, at the price it gives;
       a make-whole call before a date: at a price that pays the holder the interest he loses (the present value of
           the payments, at a Treasury rate plus some basis points), so it does him no harm, and isn't counted;
       a call only on some event: a change in tax law, a rating agency's view of the notes, a bank's capital rules,
           a change of control, a delisting;
       the maturity: the date after "mature on" (or "maturity date"), of the year the title says;
       when interest is paid: the sentence that says "quarterly" (or monthly, semi-annually) and names the days;
       whether interest may be deferred ("we may defer interest payments ... for up to five consecutive years").
     A sentence that lists several calls -- "(i) on the Reset Date ..., (ii) on or after December 1, 2032, or (iii)
     upon a Regulatory Capital Treatment Event" -- is read part by part, and a date the prospectus names ("March 1,
     2028 (the "Reset Date")") is read as that date. Sentences about the company's other securities -- preferred
     stock, its notes of other years ("the 2028 Notes"), debt securities in general -- are passed over.

The lines each term was read from come back with it, to check by: words can be read wrongly. The SEC asks that every
request say who's making it: the credentials file's "sec_user_agent", as for lisp_sec. A prospectus is kept for a week.
"""

import datetime
import re
import urllib.parse

import lisp_bank_screen
import lisp_fdic
import lisp_sec
import lisp_sec_filings
from lisp_core import LispDate, LispError, LispHashTable, LispString, NIL, list_to_pairs

FULL_TEXT_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index?q=%s&forms=424B1,424B2,424B3,424B4,424B5"
ARCHIVES_URL = "https://www.sec.gov/Archives/edgar/data/%d/%s/%s"
FILING_CACHE_HOURS = 24 * 7

PAR = 25.0                              # a baby bond's principal amount, in dollars
PERCENT = 100.0
HIGHEST_CALL_PRICE = 110.0              # a call price above this (in percent of par) is some other number

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
MONTH_NAMES = "|".join(MONTHS)
DATE = re.compile(r"\b(%s)\s+(\d{1,2}),\s*(\d{4})" % MONTH_NAMES)
MONTH_DAY = re.compile(r"\b(%s)\s+(\d{1,2})\b(?!,\s*\d{4})(?!\d)" % MONTH_NAMES)
PERCENT_PRICE = re.compile(r"(\d{2,3}(?:\.\d+)?)\s*%")
DOLLAR_PRICE = re.compile(r"\$\s*(\d{1,4}(?:\.\d+)?)")

# Words that say a call can only happen on some event, not when the company likes.
EVENT_CALLS = [("tax event", ("tax event", "tax law", "changes in tax", "change in tax", "tax treatment")),
               ("rating agency event", ("rating agency event", "rating agency amend", "equity credit")),
               ("regulatory capital event", ("regulatory capital event", "capital treatment", "tier 2 capital",
                                             "tier 1 capital")),
               ("investment company event", ("investment company event",)),
               ("change of control", ("change of control", "change in control")),
               ("delisting event", ("delisting event",))]
# Words that say a call pays a premium for the interest the holder loses: a make-whole call.
MAKE_WHOLE_WORDS = ("make-whole", "make whole", "applicable premium", "present value", "treasury rate",
                    "discounted to", "basis points")
# Lines about other things, that mention a redemption in passing.
NOT_A_CALL_WORDS = ("preferred stock", "preferred shares", "liquidation preference", "depositary", "repurchase",
                    "selected", "trustee", "dtc", "transfer", "proceeds", "sinking fund", "may not be able to reinvest", "shares of our")
FREQUENCIES = [("monthly", 12), ("quarterly", 4), ("semi-annually", 2), ("semiannually", 2), ("semi-annual", 2),
               ("annually", 1)]


class Note:
    """A baby bond, as its prospectus is looked for: its ticker (Schwab's form, F/PRB), issuer ("Ford Motor Company"),
    title ("6.20% Notes due June 1, 2059"), and the year it is due."""

    def __init__(self, ticker, issuer, title, due_year):
        self.ticker, self.issuer, self.title, self.due_year = ticker, issuer, title, due_year


def note_from_name(name, ticker=""):
    """A Note from a baby bond's name in Nasdaq's directory ("Ford Motor Company 6.20% Notes due June 1, 2059"): the
    issuer is what comes before the coupon, the title the rest. An error if the name has no coupon or no year due."""
    coupon = re.search(r"(\d+(?:\.\d+)?)\s*%", name)
    due = re.search(r"(?i)\bdue\b[^0-9]*(?:\w+ \d{1,2}, )?(\d{4})", name)
    if not coupon or not due:
        raise LispError("baby-bond-terms: %s doesn't say a coupon and the year it is due, to find its prospectus by"
                        % name)
    return Note(str(ticker), name[:coupon.start()].strip(" -,"), name[coupon.start():].strip(), int(due.group(1)))


# ---------------------------------------------------------------------------
# The prospectus, and the terms read from it
# ---------------------------------------------------------------------------

class Terms:
    """What a note's prospectus says: when it matures; when interest is paid (a list of (month, day)) and how many
    times a year; its calls, a list of (first date, price in percent of par), the first date None if it can be called
    from the start; until when it has a make-whole call instead; the events on which it can be called; whether
    interest may be deferred; the prospectus's address; and the lines each was read from."""

    def __init__(self):
        self.maturity = None
        self.payment_days = []
        self.frequency = None
        self.calls = []
        self.make_whole_until = None
        self.events = []
        self.deferrable = False
        self.url = ""
        self.lines = []
        self.due_year = None            # (the year the note's title says it is due, to know its maturity by)


def sec_ticker(ticker):
    """A note's ticker as the SEC's list of tickers writes it: Ford's F/PRB (Schwab's form) is F-PB."""
    return ticker.replace("/PR", "-P").replace("$", "-P")


def issuer_cik(credentials_path, note, who):
    """The SEC's number (CIK) for a note's issuer: from the SEC's list of companies and their tickers, which has many
    notes' own tickers, or else by the issuer's name (compared as lisp_fdic.name_key compares names). None if neither
    finds it."""
    answer = lisp_sec.sec_download(lisp_bank_screen.TICKERS_EXCHANGE_URL, credentials_path, who)
    listed = [dict(zip(answer["fields"], row)) for row in answer["data"]]
    for company in listed:
        if str(company["ticker"]).upper() == sec_ticker(note.ticker).upper():
            return int(company["cik"])
    wanted = lisp_fdic.name_key(note.issuer)
    named = {int(c["cik"]) for c in listed if lisp_fdic.name_key(c["name"]) == wanted}
    return named.pop() if len(named) == 1 else None


def find_prospectus(credentials_path, note, who):
    """The address of the prospectus a note was sold with: the earliest prospectus filing (424B...) whose words have
    the note's title ("9.25% Senior Notes due 2029"), by EDGAR's full-text search -- of the issuer's filings, if its
    CIK is known (many companies have sold notes of the same title); or else of all filings, by a company whose name
    has the first word of the issuer's. None if there is none."""
    query = FULL_TEXT_SEARCH_URL % urllib.parse.quote('"%s"' % note.title)
    cik = issuer_cik(credentials_path, note, who)
    answer = lisp_sec.sec_download(query + ("&ciks=%010d" % cik if cik else ""), credentials_path, who)
    hits = [hit for hit in answer.get("hits", {}).get("hits", [])
            if str(hit["_source"].get("file_type", "")).upper().startswith("424B")]
    if cik is None:
        first_word = next((w for w in re.findall(r"[A-Za-z]+", note.issuer) if w.lower() != "the"), "").upper()
        hits = [hit for hit in hits if first_word in " ".join(hit["_source"].get("display_names", [])).upper()]
    if not hits:
        return None
    first = min(hits, key=lambda hit: hit["_source"].get("file_date", ""))
    accession, document = first["_id"].split(":", 1)
    cik = int(first["_source"]["ciks"][0])
    return ARCHIVES_URL % (cik, accession.replace("-", ""), document)


def a_date(match):
    """A date from a match of DATE."""
    return datetime.date(int(match.group(3)), MONTHS.index(match.group(1)) + 1, int(match.group(2)))


def price_in(text):
    """The price a line gives, in percent of par: a percent ("102%", "100.000%"), or dollars per $25 ("$25.50"); a
    redemption at "principal amount" or "par" with no number is 100. None if it gives none."""
    percents = [float(p) for p in PERCENT_PRICE.findall(text) if PERCENT <= float(p) <= HIGHEST_CALL_PRICE]
    if percents:
        return percents[0]
    dollars = [PERCENT * float(d) / PAR for d in DOLLAR_PRICE.findall(text)
               if PERCENT <= PERCENT * float(d) / PAR <= HIGHEST_CALL_PRICE]
    if dollars:
        return dollars[0]
    lower = text.lower()
    if "principal amount" in lower or re.search(r"\bpar\b", lower):
        return PERCENT
    return None


def is_about_a_call(lower):
    """Whether a sentence (in lower case) says how the notes may be redeemed: it speaks of redeeming the notes (or
    debentures), and not of other securities or of how a redemption is carried out."""
    return (("redeem" in lower or "redemption price" in lower) and ("note" in lower or "debenture" in lower)
            and not any(w in lower for w in NOT_A_CALL_WORDS))


# The words that say the company may put off paying interest (as junior subordinated notes allow, for up to 5 or 10 years).
DEFERRAL = re.compile(r"(?i)\bdefer(?:ral of)?\s+(?:the\s+)?(?:payment of\s+|payments of\s+)?interest(?: payments)?"
                      r"|\binterest deferral\b|\bdeferral periods?\b")


def read_lines(text):
    """The prospectus's text as lines (paragraphs and table cells), with spaces made single."""
    return [re.sub(r"\s+", " ", line).strip() for line in text.split("\n") if line.strip()]


SENTENCE_END = re.compile(r"(?<=[.;])\s+(?=[A-Z\u201c\u25cf(])")      # (not inside "9.25%" or "$25.50")


def sentences(line):
    """A line's sentences: split after a period or semicolon followed by a space and a capital (or an opening quote,
    a bullet, or a parenthesis)."""
    return [piece.strip() for piece in SENTENCE_END.split(line) if piece.strip()]


MATURITY = re.compile(r"(?i)\b(?:will mature on|mature on|maturity date(?: of the \w+)?(?: is| will be)?)\s+(?:the\s+)?")



def read_sentence(sentence, next_sentence, terms, calls):
    """Read what one sentence says of the notes' maturity, interest, and calls into terms, and its calls into calls
    ({first date or None: (price, sentence)}). next_sentence may give a call's price."""
    lower = sentence.lower()
    # When it matures: the date just after "mature on" (or "maturity date"), in the year the note's title says (a
    # prospectus may speak of the company's other notes too)
    if terms.maturity is None:
        said = MATURITY.search(sentence)
        found = DATE.match(sentence, said.end()) if said else None
        if found and (terms.due_year is None or a_date(found).year == terms.due_year):
            terms.maturity = a_date(found)
            terms.lines.append(("maturity", sentence))
    # When interest is paid
    if terms.frequency is None and "interest" in lower and ("payable" in lower or "in arrears" in lower
                                                            or "will pay" in lower or "paid" in lower):
        frequency = next((n for word, n in FREQUENCIES if word in lower), None)
        if frequency:
            terms.frequency = frequency
            days = sorted(set((MONTHS.index(m) + 1, int(d)) for m, d in MONTH_DAY.findall(sentence)))
            terms.payment_days = days if len(days) == frequency else []
            terms.lines.append(("interest", sentence))
    general = "debt securities" in lower or "if any" in lower      # (the base prospectus's words about any debt)
    if not terms.deferrable and DEFERRAL.search(sentence) and not general:
        terms.deferrable = True
        terms.lines.append(("deferral", sentence))
    if is_about_a_call(lower):
        read_calls(sentence, next_sentence, terms, calls)


# The parts of a sentence that lists several calls: "(i) on the Reset Date ..., (ii) on or after December 1, 2032, or
# (iii) upon the occurrence of a Regulatory Capital Treatment Event".
CLAUSE = re.compile(r"\(\s*(?:i{1,3}|iv|vi{0,3}|[a-f])\s*\)\s*")


def read_calls(sentence, next_sentence, terms, calls):
    """Read the calls a sentence says into terms (event and make-whole calls) and calls ({first date or None: (price,
    sentence)}): each of its parts (i), (ii), ... if it has them. A part that gives no price has the sentence's; and a
    call from a date that gives none has the next sentence's, if that one says what the redemption price is."""
    parts = CLAUSE.split(sentence)
    head, parts = (parts[0], parts[1:]) if len(parts) > 1 else ("", parts)
    following = next_sentence if "redemption price" in next_sentence.lower() else ""
    for part in parts:
        read_call(head + " " + part, price_in(part) or price_in(sentence), price_in(following), sentence, terms, calls)


OTHER_NOTES = re.compile(r"(?i)\b(\d{4})\s+notes\b|\bnotes\s+due\s+(?:\w+\s+\d{1,2},\s*)?(\d{4})\b")


def about_other_notes(text, due_year):
    """Whether text speaks of the company's notes of another year ("the 2028 Notes", "Notes due 2028"): a prospectus
    may describe the company's other notes as well as the ones it sells."""
    years = [int(a or b) for a, b in OTHER_NOTES.findall(text)]
    return due_year is not None and any(year != due_year for year in years)


def read_call(text, price, next_price, sentence, terms, calls):
    """Read one call (text, part of sentence) at price (percent, or None); a call from a date with no price of its own
    is at next_price (the next sentence's)."""
    lower = text.lower()
    if about_other_notes(text, terms.due_year):
        return
    # Calls only on some event
    event = next((name for name, words in EVENT_CALLS if any(w in lower for w in words)), None)
    if event:
        if event not in terms.events:
            terms.events.append(event)
            terms.lines.append(("event call", sentence))
        return
    # A make-whole call, until a date
    if any(word in lower for word in MAKE_WHOLE_WORDS):
        before = re.search(r"(?i)(prior to|before)\s+(?=(%s)\s+\d{1,2},\s*\d{4})" % MONTH_NAMES, text)
        if before:
            until = a_date(DATE.match(text, before.end()))
            if terms.make_whole_until is None or until > terms.make_whole_until:
                terms.make_whole_until = until
                terms.lines.append(("make-whole call", sentence))
        return
    # A call when the company likes: from a date ("on or after", or "on" a date "and ... thereafter"), or at any
    # time, at the price
    if "below" in lower or "following" in lower or "described" in lower:
        return                          # (the prices are in a table, read from its rows)
    after = re.search(r"(?i)(on or after|after|beginning(?: with| on)?(?: the interest payment date of)?)\s+"
                      r"(?=(%s)\s+\d{1,2},\s*\d{4})" % MONTH_NAMES, text)
    if after is None and "thereafter" in lower:
        after = re.search(r"(?i)\bon\s+(?=(%s)\s+\d{1,2},\s*\d{4})" % MONTH_NAMES, text)
    if after:
        # (a call from a date whose price isn't in the sentence or the next is at par, as baby bonds' calls are)
        said = price or next_price
        calls.setdefault(a_date(DATE.match(text, after.end())),
                         (said or PERCENT, sentence if said else sentence + " [par assumed: no price given]"))
    elif price is not None and not after and re.search(r"(?i)\bat any time\b", text) and "prior to" not in lower and "before" not in lower:
        calls.setdefault(None, (price, sentence))


DEFINED_DATE = re.compile(r"((?:%s)\s+\d{1,2},\s*\d{4})\s*\(\s*(?:the\s+)?[\u201c\"]([^\u201d\"]{3,40})[\u201d\"]\s*\)"
                          % MONTH_NAMES)


def defined_dates(text):
    """The dates the prospectus gives names: "March 1, 2028 (the “Reset Date”)" -- {name: the date as written}. Only
    names with "Date" in them: "6.20% Notes due June 1, 2059 (the “Notes”)" names the notes, not the date."""
    return {name: written for written, name in DEFINED_DATE.findall(text) if "date" in name.lower()}


def with_dates_written(sentence, defined):
    """The sentence with each named date (the Reset Date, the Par Call Date) written as the date."""
    for name, written in defined.items():
        sentence = re.sub(r"(?:the\s+)?%s" % re.escape(name), written, sentence)
    return sentence


TABLE_ROW = re.compile(r"(?i)^(on or after|after|from|beginning( on)?|during the (12|twelve)-month period beginning( on)?)"
                       r"\s+(?=(%s)\s+\d{1,2},\s*\d{4})" % MONTH_NAMES)


def has_price(line):
    return bool(DOLLAR_PRICE.search(line) or PERCENT_PRICE.search(line))


def read_table_row(lines, i, calls):
    """If lines[i] is a row of a table of call prices that step down -- "On or after January 31, 2026, but prior to
    January 31, 2027", with its price ("$ 25.50" or "101.000%") on the same line or the next -- put it in calls."""
    line = lines[i]
    row = TABLE_ROW.match(line)
    if not row or "redeem" in line.lower():
        return
    price_line = line if has_price(line) else (lines[i + 1] if i + 1 < len(lines) and has_price(lines[i + 1]) else None)
    price = price_in(price_line) if price_line else None
    if price is not None:
        calls[a_date(DATE.match(line, row.end()))] = (price, line if price_line is line else line + " " + price_line)


def read_terms(text, due_year=None):
    """The Terms that a prospectus's text says (see Terms): each sentence of it read by read_sentence, and each line
    that may be a row of a table of call prices by read_table_row. Words about other securities the prospectus may
    cover (preferred stock, depositary shares) are passed over (NOT_A_CALL_WORDS)."""
    terms = Terms()
    terms.due_year = due_year
    lines = read_lines(text)
    defined = defined_dates(text)
    every_sentence = [with_dates_written(sentence, defined) for line in lines for sentence in sentences(line)]
    calls = {}
    for i, sentence in enumerate(every_sentence):
        read_sentence(sentence, every_sentence[i + 1] if i + 1 < len(every_sentence) else "", terms, calls)
    for i in range(len(lines)):
        read_table_row(lines, i, calls)
    for first in sorted(calls, key=lambda d: d or datetime.date.min):
        price, line = calls[first]
        terms.calls.append((first, price))
        terms.lines.append(("call", line))
    return terms


def note_terms(credentials_path, note, who):
    """A note's Terms, from its prospectus (with no calls, and no address, if none is found)."""
    url = find_prospectus(credentials_path, note, who)
    if url is None:
        return Terms()
    raw = lisp_sec_filings.sec_download(url, credentials_path, FILING_CACHE_HOURS, who)
    text = lisp_sec_filings.plain_text(raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw)
    terms = read_terms(text, note.due_year)
    terms.url = url
    return terms


# ---------------------------------------------------------------------------
# The builtin
# ---------------------------------------------------------------------------

def first_call(terms, today):
    """The first date the company may call the bond at a price it states -- after any make-whole call, which does
    the holder no harm -- and the price: (date, price in percent of par), the date today if it may be called now.
    None if there is no such call."""
    for k, (first, price) in enumerate(terms.calls):
        day = first or today
        if terms.make_whole_until is not None and day < terms.make_whole_until:
            day = terms.make_whole_until
        later = terms.calls[k + 1][0] if k + 1 < len(terms.calls) else None
        if later is not None and later <= max(day, today):
            continue                        # (a price that no longer applies by the time it could be called)
        return (max(day, today), price)
    return None


def lisp_date(day):
    """A Python date as a Lisp date; None as '()."""
    return LispDate(day.year, day.month, day.day) if day else NIL


def baby_bond_terms(credentials_path, name, ticker=""):
    """(baby-bond-terms creds name [ticker]) -- what a baby bond's prospectus says, read from its words: name is the
    bond's name in Nasdaq's directory ("Ford Motor Company 6.20% Notes due June 1, 2059", as baby-bond-list has it),
    and ticker its ticker (Schwab's form, F/PRB; it helps find the issuer). A hash table of "title", "prospectus" (its
    address, or "" if none is found), "maturity", "interest paid" (times a year), "payment days" ((month day) ...),
    "calls" (a list of (date price%), the date "from the start" for a call from the start), "first call" ((date
    price%): the first date it may be called at a stated price, after any make-whole call -- today if it may be
    called now -- or '() if none), "make-whole until", "event calls", "interest deferrable" (1 or 0), and "lines" --
    each (what, the line it was read from), to check them by."""
    who = "baby-bond-terms"
    note = note_from_name(str(name), "" if ticker is NIL else ticker)
    terms = note_terms(credentials_path, note, who)
    called = first_call(terms, datetime.date.today())
    table = LispHashTable()

    def put(key, value):
        table.table[LispString(key)] = value

    put("title", LispString(note.title))
    put("prospectus", LispString(terms.url))
    put("maturity", lisp_date(terms.maturity))
    put("interest paid", terms.frequency or 0)
    put("payment days", list_to_pairs([list_to_pairs([m, d]) for m, d in terms.payment_days]))
    put("calls", list_to_pairs([list_to_pairs([lisp_date(first) if first else LispString("from the start"), price])
                                for first, price in terms.calls]))
    put("first call", list_to_pairs([lisp_date(called[0]), called[1]]) if called else NIL)
    put("make-whole until", lisp_date(terms.make_whole_until))
    put("event calls", list_to_pairs([LispString(e) for e in terms.events]))
    put("interest deferrable", 1 if terms.deferrable else 0)
    put("lines", list_to_pairs([list_to_pairs([LispString(what), LispString(line)]) for what, line in terms.lines]))
    return table


BUILTINS = {
    "baby-bond-terms": baby_bond_terms,
}
