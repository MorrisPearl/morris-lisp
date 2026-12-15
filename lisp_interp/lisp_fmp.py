"""Financial Modeling Prep (FMP) for the Lisp interpreter: a stock's dividends, daily prices, earnings reports, analysts' price
targets, its profile (sector and industry), and its latest balance sheet's debt (https://site.financialmodelingprep.com).

  (fmp-dividends creds symbol)         the dividends it has paid: a table, a row for each, oldest first (the columns of
                                       alpha-vantage-dividends)
  (dividend-history creds symbol)      the same, from FMP if the credentials file has an FMP key, or else from Alpha Vantage
  (fmp-prices creds symbol [:from date :to date])
                                       its prices each day: date, open, high, low, close, volume (the last year, unless asked)
  (fmp-earnings creds symbol)          its earnings reports, past and to come: date, eps-actual, eps-estimated, revenue-actual,
                                       revenue-estimated (the actuals are '() for a report to come)
  (fmp-price-target creds symbol)      the analysts' price targets: a hash table of "recent" (the average of those set lately),
                                       "recent count", "recent from", and "consensus", "median", "high", "low" (of all of them)
  (fmp-profile creds symbol)           a hash table of "name", "sector", "industry", "exchange", "country", "ipo date", "employees",
                                       "website", "description"

Needs a key from a paid FMP plan (the free one has only a few large companies) as the "fmp_api_key" entry of the credentials file.
The plan allows 300 requests a minute and 20 GB a month; each answer is kept for a day (prices for an hour) in lisp_http's cache,
which (http-clear-cache) empties. The updater on Cloudflare asks FMP about every stock in the database once every 28 days
(cloudflare/schwab-updater/src/fmp.js); company-screen reads what it got from the database, and these ask FMP directly about one stock.
"""

import datetime
import json
import re
import time
import urllib.parse

import lisp_http
from lisp_core import LispError, LispHashTable, LispString, NIL, keyword_options
from lisp_data_common import credential
from lisp_tables import column_vector, make_table_value

FMP_API = "https://financialmodelingprep.com"
CACHE_HOURS = 24
PRICE_CACHE_HOURS = 1
SECONDS_BETWEEN_REQUESTS = 0.25         # 240 a minute, under the plan's 300
DAYS_OF_PRICES = 365                    # fmp-prices without :from: the last year
HTTP_PAYMENT_REQUIRED = 402             # FMP's answer for something the plan doesn't cover

# alpha-vantage-dividends' columns, and the field of FMP's answer each is from
DIVIDEND_COLUMNS = [("date", "ex-date"), ("declarationDate", "declaration-date"), ("recordDate", "record-date"),
                    ("paymentDate", "payment-date"), ("dividend", "amount")]
PRICE_COLUMNS = [("date", "date"), ("open", "open"), ("high", "high"), ("low", "low"), ("close", "close"), ("volume", "volume")]
EARNINGS_COLUMNS = [("date", "date"), ("epsActual", "eps-actual"), ("epsEstimated", "eps-estimated"),
                    ("revenueActual", "revenue-actual"), ("revenueEstimated", "revenue-estimated")]
PROFILE_FIELDS = [("companyName", "name"), ("sector", "sector"), ("industry", "industry"), ("exchange", "exchange"),
                  ("country", "country"), ("ipoDate", "ipo date"), ("fullTimeEmployees", "employees"), ("website", "website"),
                  ("description", "description")]


def fmp_symbol(symbol):
    """FMP's name for a stock: a class of shares is BRK-B (Schwab writes BRK/B, and our tables BRK.B)."""
    symbol = str(symbol).strip().upper()
    return re.sub(r"^([A-Z]+)[./]([A-Z])$", r"\1-\2", symbol)


_last_request = [0.0]


def wait_a_moment():
    """Keeps the requests under the plan's limit a minute."""
    passed = time.time() - _last_request[0]
    if passed < SECONDS_BETWEEN_REQUESTS:
        time.sleep(SECONDS_BETWEEN_REQUESTS - passed)
    _last_request[0] = time.time()


def fmp_list(credentials_path, path, parameters, who, cache_hours=CACHE_HOURS):
    """FMP's answer to a request, a list of records (empty if FMP has nothing), or an error that says why not. The key never shows."""
    key = credential(credentials_path, "fmp_api_key", who, "a key from a paid plan of https://site.financialmodelingprep.com")
    url = FMP_API + path + "?" + urllib.parse.urlencode(dict(parameters, apikey=key))
    shown_url = url.replace(key, "...")
    try:
        data = lisp_http.download(url, cache_hours, None, who, shown_url, check=lambda found: read_list(found, key, who),
                                  wait=wait_a_moment)
    except LispError as problem:
        if "HTTP %d" % HTTP_PAYMENT_REQUIRED in str(problem):
            raise LispError("%s: FMP's plan doesn't cover %s (%s)" % (who, parameters.get("symbol", "this"), path))
        raise
    return read_list(data, key, who)


def read_list(data, key, who):
    """FMP's answer as a list; FMP says what is wrong in an answer that isn't one ("Error Message")."""
    try:
        answer = json.loads(lisp_http.as_text(data))
    except json.JSONDecodeError:
        raise LispError("%s: FMP didn't return valid JSON; it starts: %s" % (who, lisp_http.as_text(data)[:200].replace(key, "...")))
    if not isinstance(answer, list):
        said = answer.get("Error Message") or answer.get("error") if isinstance(answer, dict) else None
        raise LispError("%s: FMP says: %s" % (who, str(said or "its answer is not a list").replace(key, "...")))
    return answer


def lisp_value(value):
    """A field of FMP's answer as a Lisp value: a number, text (column_vector reads YYYY-MM-DD as a date), or None for one it hasn't."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return int(value)
    return value if isinstance(value, (int, float)) else str(value)


def records_table(records, columns):
    """A table of the records, oldest first, with the columns (FMP's field, the column's name)."""
    records = sorted(records, key=lambda record: str(record.get("date")))
    return make_table_value([(name, column_vector([lisp_value(record.get(field)) for record in records])) for field, name in columns])


def hash_table(pairs):
    table = LispHashTable()
    for key, value in pairs:
        table.table[LispString(key)] = NIL if value is None else (LispString(value) if isinstance(value, str) else value)
    return table


def date_option(value, who, name):
    """A :from or :to option: a date, or YYYY-MM-DD text."""
    text = str(value)[:len("YYYY-MM-DD")]
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise LispError("%s: %s should be a date or YYYY-MM-DD text, not %s" % (who, name, value))


# ---------------------------------------------------------------------------
# The builtins
# ---------------------------------------------------------------------------

def fmp_dividends(credentials_path, symbol):
    """(fmp-dividends creds symbol) -- the dividends a stock has paid, from FMP: a table with a row for each, oldest first, of its
    ex-date, declaration-date, record-date, payment-date, and amount per share, as alpha-vantage-dividends makes it. No rows for a
    stock that has paid none."""
    who = "fmp-dividends"
    return records_table(fmp_list(credentials_path, "/stable/dividends", {"symbol": fmp_symbol(symbol)}, who), DIVIDEND_COLUMNS)


def dividend_history(credentials_path, symbol):
    """(dividend-history creds symbol) -- the dividends a stock has paid, as fmp-dividends makes them if the credentials file has an
    "fmp_api_key" (no daily limit), or else as alpha-vantage-dividends does (25 requests a day)."""
    if credential(credentials_path, "fmp_api_key", "dividend-history"):
        return fmp_dividends(credentials_path, symbol)
    import lisp_alpha_vantage
    return lisp_alpha_vantage.alpha_vantage_dividends(credentials_path, symbol)


def fmp_prices(credentials_path, symbol, *options):
    """(fmp-prices creds symbol [:from date :to date]) -- the stock's prices each trading day, from FMP: a table of date, open, high, low,
    close, and volume, oldest first; the last year unless :from (and :to) say otherwise. The prices are as they traded, not adjusted for
    dividends (splits are). It has the small stocks traded over the counter."""
    who = "fmp-prices"
    given = keyword_options(options, ("from", "to"), who)
    to = date_option(given["to"], who, ":to") if "to" in given else datetime.date.today()
    since = date_option(given["from"], who, ":from") if "from" in given else to - datetime.timedelta(days=DAYS_OF_PRICES)
    prices = fmp_list(credentials_path, "/stable/historical-price-eod/full",
                      {"symbol": fmp_symbol(symbol), "from": since.isoformat(), "to": to.isoformat()}, who, PRICE_CACHE_HOURS)
    return records_table(prices, PRICE_COLUMNS)


def fmp_earnings(credentials_path, symbol):
    """(fmp-earnings creds symbol) -- the stock's earnings reports, from FMP, oldest first: the date, the earnings per share reported
    (eps-actual) and what analysts had estimated (eps-estimated), and the same of revenue. A report to come has its estimates and '() for
    what is reported."""
    who = "fmp-earnings"
    return records_table(fmp_list(credentials_path, "/stable/earnings", {"symbol": fmp_symbol(symbol)}, who), EARNINGS_COLUMNS)


class RecentTarget:
    """The average of the price targets analysts set most recently (average), how many they are (count), and when they were set (period:
    "last quarter" or "last year")."""

    def __init__(self, average, count, period):
        self.average, self.count, self.period = average, count, period


def recent_target(quarter_count, quarter_average, year_count, year_average):
    """The price targets analysts set most recently, as a RecentTarget: those of the last quarter if any were set, or else those of the
    last year; None if none was set in the last year. FMP's consensus is of targets of all ages: a stock whose price has fallen can have
    a consensus made of targets set before the fall, far above anything set since."""
    if quarter_count and quarter_average is not None:
        return RecentTarget(float(quarter_average), int(quarter_count), "last quarter")
    if year_count and year_average is not None:
        return RecentTarget(float(year_average), int(year_count), "last year")
    return None


def recent_target_of_summary(summary):
    """recent_target of FMP's /stable/price-target-summary answer (a record; FMP says 0 for the average of a period without targets)."""
    return recent_target(summary.get("lastQuarterCount"), summary.get("lastQuarterAvgPriceTarget"),
                         summary.get("lastYearCount"), summary.get("lastYearAvgPriceTarget"))


def fmp_price_target(credentials_path, symbol):
    """(fmp-price-target creds symbol) -- the price analysts expect the stock to reach (in a year, mostly), from FMP: a hash table of
    "recent" (the average of the targets set in the last quarter, or if none were, in the last year), "recent count" (how many),
    "recent from" ("last quarter" or "last year"), and "consensus" (FMP's average of all of them, old ones too), "median", "high", and
    "low"; each '() if no analyst has given one."""
    who = "fmp-price-target"
    found = fmp_list(credentials_path, "/stable/price-target-consensus", {"symbol": fmp_symbol(symbol)}, who)
    target = found[0] if found else {}
    summaries = fmp_list(credentials_path, "/stable/price-target-summary", {"symbol": fmp_symbol(symbol)}, who)
    recent = recent_target_of_summary(summaries[0]) if summaries else None
    recent_fields = [("recent", None), ("recent count", None), ("recent from", None)] if recent is None else \
        [("recent", recent.average), ("recent count", recent.count), ("recent from", recent.period)]
    return hash_table(recent_fields + [(name, lisp_value(target.get(field))) for field, name in
                         (("targetConsensus", "consensus"), ("targetMedian", "median"), ("targetHigh", "high"), ("targetLow", "low"))])


def fmp_profile(credentials_path, symbol):
    """(fmp-profile creds symbol) -- what FMP knows of the company: a hash table of "name", "sector", "industry", "exchange", "country",
    "ipo date", "employees", "website", and "description". An error if FMP doesn't know the stock."""
    who = "fmp-profile"
    found = fmp_list(credentials_path, "/stable/profile", {"symbol": fmp_symbol(symbol)}, who)
    if not found:
        raise LispError("%s: FMP has no company %s" % (who, symbol))
    return hash_table([(name, lisp_value(found[0].get(field))) for field, name in PROFILE_FIELDS])


# ---------------------------------------------------------------------------
# Ratings (as the updater counts them: cloudflare/schwab-updater/src/fmp.js)
# ---------------------------------------------------------------------------

RATINGS_DAYS = 365                      # the firms that rated a stock in this many days before are counted

# What each rating's name means. The names are the firms' own, which FMP passes on.
RATING_KINDS = {
    "buy": ["buy", "strong buy", "outperform", "overweight", "market outperform", "sector outperform", "positive", "accumulate", "add",
            "long term buy", "conviction buy", "top pick", "speculative buy"],
    "hold": ["hold", "neutral", "equal weight", "equal-weight", "market perform", "perform", "sector perform", "in line", "in-line",
             "sector weight", "peer perform", "mixed"],
    "sell": ["sell", "strong sell", "underweight", "underperform", "market underperform", "sector underperform", "reduce", "negative"],
}
KIND_OF_RATING = {name: kind for kind, names in RATING_KINDS.items() for name in names}


def rating_counts(grades, today):
    """The firms that rated the stock in the RATINGS_DAYS before today (FMP's /stable/grades), each counted by its latest rating:
    {"firms", "buy", "hold", "sell", "other"}."""
    since = (today - datetime.timedelta(days=RATINGS_DAYS)).isoformat()
    latest = {}                         # firm -> (day, rating)
    for grade in grades:
        when, firm = str(grade.get("date") or ""), grade.get("gradingCompany")
        if not firm or not when or when < since or when > today.isoformat():
            continue
        if firm not in latest or when >= latest[firm][0]:
            latest[firm] = (when, str(grade.get("newGrade") or ""))
    counts = {"firms": len(latest), "buy": 0, "hold": 0, "sell": 0, "other": 0}
    for _, rating in latest.values():
        counts[KIND_OF_RATING.get(rating.strip().lower(), "other")] += 1
    return counts


# ---------------------------------------------------------------------------
# For compare-companies
# ---------------------------------------------------------------------------

def total_debt_at(credentials_path, symbol, day, slack_days, who):
    """The company's total debt (in dollars) on its balance sheet of the quarter that ends within slack_days of day, from FMP, less the
    leases FMP counts in it (stores', offices'), as the SEC's debt lines leave them out; None if there is none, it isn't in dollars, or
    there is no FMP key (or credentials file)."""
    try:
        if not credential(credentials_path, "fmp_api_key", who):
            return None
    except LispError:
        return None
    try:
        sheets = fmp_list(credentials_path, "/stable/balance-sheet-statement",
                          {"symbol": fmp_symbol(symbol), "period": "quarter", "limit": 8}, who)
    except LispError:
        return None                         # (FMP's plan doesn't cover it, or it was down: the other estimate is used)
    for sheet in sheets:
        try:
            ends = datetime.date.fromisoformat(str(sheet.get("date")))
        except ValueError:
            continue
        if abs((ends - day).days) <= slack_days and sheet.get("reportedCurrency") == "USD" and isinstance(sheet.get("totalDebt"), (int, float)):
            leases = sheet.get("capitalLeaseObligations")
            return float(sheet["totalDebt"]) - (float(leases) if isinstance(leases, (int, float)) else 0.0)
    return None


BUILTINS = {
    "fmp-dividends": fmp_dividends,
    "dividend-history": dividend_history,
    "fmp-prices": fmp_prices,
    "fmp-earnings": fmp_earnings,
    "fmp-price-target": fmp_price_target,
    "fmp-profile": fmp_profile,
}
