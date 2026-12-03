"""The Fama-French factors, from Kenneth French's data library at Dartmouth
(https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html):

  (fama-french-factors [:frequency f :five #t :momentum #t :cache-hours h])

A factor is the return of a portfolio that is long one kind of stock and
short another, so it measures how that kind did against the other:

  market-excess   all US stocks, less the one-month Treasury bill (Mkt-RF)
  size            small companies less big ones (SMB, "small minus big")
  value           cheap stocks (high book value to price) less expensive ones
                  (HML, "high minus low")
  profitability   very profitable companies less barely profitable ones
                  (RMW, "robust minus weak"; the five-factor model)
  investment      companies that invest little less those that invest a lot
                  (CMA, "conservative minus aggressive"; the five-factor model)
  momentum        stocks that rose most over the past year less those that
                  rose least (Mom, "winners minus losers")
  risk-free       the one-month Treasury bill's return

The library gives them in percent; the table has them as fractions (0.0123
for 1.23%), as returns are everywhere else here. lib/factor_model.lsp
regresses a stock's or a portfolio's returns on them.

Each file is a zip of one CSV file: a few lines saying what it is, then a
heading line (",Mkt-RF,SMB,HML,RF"), then a line for each month (YYYYMM)
or day or week (YYYYMMDD), then, in the monthly files, a second table of
annual factors, which is left out.
"""

import calendar
import datetime
import io
import math
import zipfile

from lisp_core import LispError, keyword_options
from lisp_data_common import dated_table
import lisp_http

FRENCH_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
CACHE_HOURS = 24        # the library changes once a month, so a day's copy is fresh enough
PERCENT = 100.0
MISSING_VALUES = (-99.99, -999.0)      # how the library marks a value it doesn't have
FRACTION_DIGITS = 8                    # dividing by 100 leaves 0.0061 as 0.0060999999999999995; rounding puts it back
MONTH_DIGITS = 6                       # YYYYMM
DAY_DIGITS = 8                         # YYYYMMDD

# The library's files, by frequency.
THREE_FACTOR_FILES = {"monthly": "F-F_Research_Data_Factors_CSV.zip",
                      "weekly": "F-F_Research_Data_Factors_weekly_CSV.zip",
                      "daily": "F-F_Research_Data_Factors_daily_CSV.zip"}
FIVE_FACTOR_FILES = {"monthly": "F-F_Research_Data_5_Factors_2x3_CSV.zip",
                     "daily": "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip"}
MOMENTUM_FILES = {"monthly": "F-F_Momentum_Factor_CSV.zip",
                  "daily": "F-F_Momentum_Factor_daily_CSV.zip"}

# The library's headings, and the names the table gives them.
COLUMN_NAMES = {"Mkt-RF": "market-excess", "SMB": "size", "HML": "value", "RMW": "profitability",
                "CMA": "investment", "Mom": "momentum", "RF": "risk-free"}


def factor_file_rows(data, who):
    """The rows of one of the library's zipped CSV files, as (headings, {date: [values]}): the headings of the first
    table in it, and its rows, each as fractions, by date. A month's date is its last day."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            text = archive.read(archive.namelist()[0]).decode("latin-1")
    except (zipfile.BadZipFile, IndexError) as e:
        raise LispError("%s: the factor library's file isn't the zip it should be (%s)" % (who, e))
    headings = None
    rows = {}
    for line in text.splitlines():
        fields = [field.strip() for field in line.split(",")]
        if headings is None:
            if len(fields) > 1 and fields[0] == "" and all(fields[1:]):
                headings = fields[1:]
            continue
        if not fields[0].isdigit():
            if rows:            # the end of the first table (the annual factors come after)
                break
            continue
        rows[factor_date(fields[0], who)] = [factor_value(field) for field in fields[1:len(headings) + 1]]
    if headings is None:
        raise LispError("%s: couldn't find the headings in the factor library's file" % who)
    return headings, rows


def factor_date(text, who):
    """A date from the library's YYYYMM (a month: its last day) or YYYYMMDD."""
    year = int(text[:4])
    month = int(text[4:6])
    if len(text) == MONTH_DIGITS:
        return datetime.date(year, month, calendar.monthrange(year, month)[1])
    if len(text) == DAY_DIGITS:
        return datetime.date(year, month, int(text[6:8]))
    raise LispError("%s: %s isn't a date the factor library uses" % (who, text))


def factor_value(text):
    """A percent from the library as a fraction, or NaN for a value it doesn't have."""
    value = float(text)
    return math.nan if value in MISSING_VALUES else round(value / PERCENT, FRACTION_DIGITS)


def fama_french_factors(*options):
    """(fama-french-factors [:frequency f :five #t :momentum #t :cache-hours h])
    -- the Fama-French factors, as a table of date, market-excess, size, value,
    (profitability and investment, with :five #t), (momentum, with :momentum #t),
    and risk-free, oldest first, as fractions. :frequency is "monthly" (the
    default; a month's date is its last day), "weekly" (each week's last trading
    day), or "daily". The five-factor model and momentum aren't made weekly.
    The download is kept for :cache-hours (24 unless given)."""
    who = "fama-french-factors"
    options = keyword_options(options, ["frequency", "five", "momentum", "cache-hours"], who)
    frequency = str(options.get("frequency", "monthly"))
    five = options.get("five", False) is not False
    momentum = options.get("momentum", False) is not False
    cache_hours = options.get("cache-hours", CACHE_HOURS)
    if frequency not in THREE_FACTOR_FILES:
        raise LispError("%s: :frequency is \"monthly\", \"weekly\", or \"daily\", not %s" % (who, frequency))
    if five and frequency not in FIVE_FACTOR_FILES:
        raise LispError("%s: the library has the five factors monthly and daily, not %s" % (who, frequency))
    if momentum and frequency not in MOMENTUM_FILES:
        raise LispError("%s: the library has momentum monthly and daily, not %s" % (who, frequency))

    def download(file_name):
        return factor_file_rows(lisp_http.download(FRENCH_URL + file_name, cache_hours, None, who), who)

    headings, rows = download((FIVE_FACTOR_FILES if five else THREE_FACTOR_FILES)[frequency])
    columns = [(heading, {day: values[place] for day, values in rows.items()})
               for place, heading in enumerate(headings) if heading != "RF"]
    if momentum:
        momentum_headings, momentum_rows = download(MOMENTUM_FILES[frequency])
        dates = set(rows)
        columns.append(("Mom", {day: values[0] for day, values in momentum_rows.items() if day in dates}))
    columns.append(("RF", {day: values[headings.index("RF")] for day, values in rows.items()}))
    return dated_table([(COLUMN_NAMES.get(heading.strip(), heading.strip().lower()), by_date)
                        for heading, by_date in columns])


BUILTINS = {
    "fama-french-factors": fama_french_factors,
}
