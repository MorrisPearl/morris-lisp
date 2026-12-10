"""FINRA's market data, for the Lisp interpreter: the prices that agency
mortgage-backed securities traded at each day, as reported to TRACE.

  (finra-tba-prices creds [:start-date d :end-date d :agency a])
        TBAs: UMBS, FHLMC and GNMA 15- and 30-year, by coupon and settlement month
  (finra-mbs-prices creds [:start-date d :end-date d :agency a])
        specified pools: fixed-rate pass-throughs, by agency and coupon
  (finra-arm-prices creds [:start-date d :end-date d :agency a])
        specified ARM and hybrid pools, by agency and fixed-rate period
  (finra-corporate-market creds [:start-date d :end-date d])
        the corporate bond market each day: bonds up and down, new highs and lows, trades, and volume
  (finra-get creds group dataset [:start-date d :end-date d :filters f :date-field name])
        any of the API's other datasets, as FINRA sends it
  (finra-datasets)
        the datasets a free (Public) credential can read, what each has, and the field its dates are in
  (finra-short-interest symbol [:months n])
        the shares of a stock sold short, twice a month (FINRA's public data: no account needed)

FINRA's API has no prices of single corporate bonds: TRACE's bond-by-bond prices are on finra.org's Market Data
Center, not in the API, and its corporate bond datasets here are of the whole market (finra-corporate-market).
Bonds listed on an exchange, such as the $25 "baby bonds", are priced as stocks are (see lib/baby_bonds.lsp).

Each pricing table has a row for each day, product, agency, (settlement
month,) and coupon, and a column for each of the statistics FINRA gives:
the average price, the weighted average, the quartiles, the averages of the
5 lowest and 5 highest trades, the standard deviation, the dollar volume
(in thousands), and the number of trades.

FINRA's API (https://developer.finra.org) needs a free account (an
Individual one, with a "Public" credential, costs $0). Its client ID and
secret go in the credentials file as "finra_client_id" and
"finra_client_secret". They are traded for a token, which is kept (in
memory) for 30 minutes. Answers are kept for CACHE_HOURS, as http-get-json
keeps them, so that running a notebook again doesn't ask FINRA again.
"""

import base64
import datetime
import json
import math
import re
import time

from lisp_core import LispDate, LispError, LispString, NIL, Pair, date_argument, keyword_options, list_to_pairs
from lisp_data_common import credential, name_value_pairs, records_table, text_list
from lisp_tables import column_vector, make_table_value
import lisp_http


API_URL = "https://api.finra.org"
TOKEN_URL = "https://ews.fip.finra.org/fip/rest/ews/oauth2/access_token?grant_type=client_credentials"
TOKEN_SECONDS = 30 * 60     # FINRA asks that a token be kept no longer than 30 minutes
PAGE_SIZE = 5000            # the most records FINRA sends in one answer
CACHE_HOURS = 12            # the prices change once a day
DEFAULT_DAYS = 7            # without :start-date, the last week

_tokens = {}                # the credentials file's path -> (token, when it runs out)


def headers(pairs):
    """A dict of headers as lisp_http.download takes them: a list of (name . value) pairs."""
    return list_to_pairs([Pair(LispString(name), LispString(value)) for name, value in pairs.items()])


def access_token(credentials_path, who):
    """A token for FINRA's API: the one got in the last 30 minutes, or a new one, for the app's client ID and
    secret. Neither the secret nor the token goes into an error message."""
    saved = _tokens.get(str(credentials_path))
    if saved and saved[1] > time.time():
        return saved[0]
    needed = ("FINRA's API needs one: make a free Individual account at https://developer.finra.org, "
              "and a Public credential")
    client_id = credential(credentials_path, "finra_client_id", who, needed)
    secret = credential(credentials_path, "finra_client_secret", who, needed)
    basic = base64.b64encode(("%s:%s" % (client_id, secret)).encode()).decode()
    data = lisp_http.download(TOKEN_URL, 0, headers({"Authorization": "Basic " + basic}), who, body=b"")
    try:
        token = json.loads(lisp_http.as_text(data))["access_token"]
    except (ValueError, KeyError, TypeError):
        raise LispError("%s: FINRA didn't send a token -- check finra_client_id and finra_client_secret" % who)
    _tokens[str(credentials_path)] = (token, time.time() + TOKEN_SECONDS)
    return token


def finra_records(credentials_path, group, dataset, request, who):
    """All the records of a dataset that the request (a dict: FINRA's filters) asks for, a page at a time."""
    token = access_token(credentials_path, who)
    url = "%s/data/group/%s/name/%s" % (API_URL, group, dataset)
    records = []
    while True:
        body = json.dumps(dict(request, limit=PAGE_SIZE, offset=len(records))).encode()
        data = lisp_http.download(url, CACHE_HOURS, headers({"Authorization": "Bearer " + token,
                                                              "Accept": "application/json",
                                                              "Content-Type": "application/json"}),
                                  who, body=body)
        text = lisp_http.as_text(data).strip()
        try:
            page = json.loads(text) if text else []
        except ValueError:
            raise LispError("%s: FINRA didn't answer with data; it says: %s" % (who, " ".join(text.split())[:300]))
        if not isinstance(page, list):
            raise LispError("%s: FINRA didn't answer with data; it says: %s" % (who, text[:300]))
        records.extend(page)
        if len(page) < PAGE_SIZE:
            return records


def date_filter(options, who, field="reportDate"):
    """FINRA's filter for the dates asked for, of the date field named: from :start-date (a week ago, unless it is
    given) to :end-date (today, unless it is given)."""
    end = date_argument(options["end-date"], who, ":end-date") if "end-date" in options else datetime.date.today()
    start = (date_argument(options["start-date"], who, ":start-date") if "start-date" in options
             else end - datetime.timedelta(days=DEFAULT_DAYS))
    if start > end:
        raise LispError("%s: :start-date %s is after :end-date %s" % (who, start, end))
    return {"fieldName": field, "startDate": start.isoformat(), "endDate": end.isoformat()}


def value_of(text):
    """A record's value: a number, or NaN for none."""
    try:
        return float(text) if text is not None else math.nan
    except (TypeError, ValueError):
        return math.nan


def coupon_order(text):
    """Where a coupon bucket goes, in order: "<= 3.5" before "4", and "> 6" after "6"."""
    found = re.search(r"[\d.]+", str(text))
    value = float(found.group()) if found else math.inf
    return value - 0.001 if "<" in str(text) else value + 0.001 if ">" in str(text) else value


MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]


def settlement_order(text, report_date):
    """Where a TBA's settlement month ("July Settlement") goes, in order: how many months after the report date's
    month it is, so that January comes after December."""
    words = str(text).lower().split()
    if not words or words[0] not in MONTHS:
        return 99
    return (MONTHS.index(words[0]) + 1 - int(report_date[5:7])) % 12


def product_of(table_name):
    """The product, from FINRA's name for the pricing table: "SINGLE FAMILY 30Y", from
    "AGENCY PASS-THRU (TBA, STIP, $ ROLLS) - SINGLE FAMILY 30Y"."""
    return str(table_name or "").rsplit(" - ", 1)[-1]


def pricing_table(records, keys, who):
    """FINRA's pricing records -- one for each statistic of each day, product, agency, and coupon -- as a table with a
    row for each of these and a column for each statistic. keys are the record's fields that tell the rows apart, after
    the date and product, with their column names: [("agencyCode", "agency"), ...]."""
    if not records:
        raise LispError("%s: FINRA has no prices for those dates (it has none for weekends and holidays, and a day's "
                        "come the next morning)" % who)
    statistics = []
    rows = {}
    for record in records:
        statistic = str(record.get("categoryCode", "")).lower()
        if statistic not in statistics:
            statistics.append(statistic)
        row = (str(record.get("reportDate", "")), product_of(record.get("pricingTableName"))) + \
            tuple(str(record.get(field, "")) for field, _ in keys)
        rows.setdefault(row, {})[statistic] = value_of(record.get("valueAmount"))
    def order(row):
        """Rows in order of date, product, and agency, then (for a TBA) settlement month, then coupon."""
        date, product, agency, *rest = row
        if len(rest) == 2:
            rest = [settlement_order(rest[0], date)] + rest[1:]
        return (date, product, agency) + tuple(rest[:-1]) + (coupon_order(rest[-1]), rest[-1])

    ordered = sorted(rows, key=order)
    columns = [("date", column_vector([LispDate(*map(int, row[0][:10].split("-"))) for row in ordered])),
               ("product", column_vector([LispString(row[1]) for row in ordered]))]
    for i, (_, name) in enumerate(keys):
        columns.append((name, column_vector([LispString(row[2 + i]) for row in ordered])))
    for statistic in statistics:
        columns.append((statistic, column_vector([rows[row].get(statistic, math.nan) for row in ordered])))
    return make_table_value(columns)


def pricing_request(options, who):
    """The filters for a pricing dataset: the dates, and the agencies if :agency names any."""
    request = {"dateRangeFilters": [date_filter(options, who)]}
    if "agency" in options:
        request["domainFilters"] = [{"fieldName": "agencyCode",
                                     "values": [a.upper() for a in text_list(options["agency"], who, ":agency")]}]
    return request


def finra_tba_prices(credentials_path, *options):
    """(finra-tba-prices creds [:start-date d :end-date d :agency a]) -- the prices TBAs traded at each day: UMBS,
    FHLMC and GNMA single-family 15- and 30-year, a row for each day, product, agency, settlement month, and coupon,
    with a column for each statistic FINRA gives (average price, weighted average price, quartiles, the lowest and
    highest trades, standard deviation, dollar volume in thousands, number of trades). The last week, unless
    :start-date or :end-date says; :agency is "UMBS", "FHLMC", or "GNMA", or a list of them."""
    who = "finra-tba-prices"
    options = keyword_options(options, ["start-date", "end-date", "agency"], who)
    records = finra_records(credentials_path, "fixedIncomeMarket", "agencyTbaPricing", pricing_request(options, who), who)
    return pricing_table(records, [("agencyCode", "agency"), ("settlementCode", "settlement"),
                                   ("couponRateCode", "coupon")], who)


def finra_mbs_prices(credentials_path, *options):
    """(finra-mbs-prices creds [:start-date d :end-date d :agency a]) -- the prices specified pools traded at each day:
    fixed-rate agency pass-throughs, a row for each day, product (SINGLE FAMILY 30Y, ...), agency, and coupon, with a
    column for each statistic FINRA gives, as finra-tba-prices has them."""
    who = "finra-mbs-prices"
    options = keyword_options(options, ["start-date", "end-date", "agency"], who)
    records = finra_records(credentials_path, "fixedIncomeMarket", "agencyMbsPricing", pricing_request(options, who), who)
    return pricing_table(records, [("agencyCode", "agency"), ("couponRateCode", "coupon")], who)


def finra_arm_prices(credentials_path, *options):
    """(finra-arm-prices creds [:start-date d :end-date d :agency a]) -- the prices specified ARM and hybrid pools
    traded at each day: a row for each day, agency, and fixed-rate period (5/1, 7/1, ...), with a column for each
    statistic FINRA gives, as finra-tba-prices has them."""
    who = "finra-arm-prices"
    options = keyword_options(options, ["start-date", "end-date", "agency"], who)
    records = finra_records(credentials_path, "fixedIncomeMarket", "agencyMbsArmHybridPricing",
                            pricing_request(options, who), who)
    return pricing_table(records, [("agencyCode", "agency"), ("fixedRatePeriodCode", "period")], who)


# The datasets of FINRA's API that a free (Public) credential can read, checked December 10, 2026: (group, name, the
# field its dates are in, what it has). Those not here (the TRACE report cards, firm and registration data) are refused
# to it. https://developer.finra.org/catalog describes each.
DATASETS = [
    ("fixedIncomeMarket", "agencyTbaPricing", "reportDate", "Agency TBA prices by coupon and settlement month (finra-tba-prices)"),
    ("fixedIncomeMarket", "agencyMbsPricing", "reportDate", "Agency specified-pool prices by coupon (finra-mbs-prices)"),
    ("fixedIncomeMarket", "agencyMbsArmHybridPricing", "reportDate", "Agency ARM and hybrid pool prices (finra-arm-prices)"),
    ("fixedIncomeMarket", "agencyCmoPricing", "reportDate", "Agency CMO prices, by deal vintage"),
    ("fixedIncomeMarket", "agencyMbsTradingActivity", "reportDate", "Agency MBS trades and volume, by product"),
    ("fixedIncomeMarket", "dailyCmbsPricing", "reportDate", "CMBS prices by deal vintage, each day"),
    ("fixedIncomeMarket", "weeklyCmbsPricing", "reportDate", "CMBS prices by deal vintage, each week"),
    ("fixedIncomeMarket", "nonAgencyCmoAbsPricing", "reportDate", "Non-agency CMO and ABS prices, by product and grade"),
    ("fixedIncomeMarket", "nonAgencyCmoVintagePricing", "reportDate", "Non-agency CMO prices, by deal vintage and grade"),
    ("fixedIncomeMarket", "collateralizedObligationPricing", "reportDate", "CBO, CDO, and CLO prices"),
    ("fixedIncomeMarket", "securitizedProductTradingActivity", "reportDate", "Securitized products' trades and volume"),
    ("fixedIncomeMarket", "securitizedProductErrata", "reportDate", "Corrections to the securitized products' data"),
    ("fixedIncomeMarket", "securitizedProductsCappedVolume", "tradeReportDate", "Securitized products' trades a month"),
    ("fixedIncomeMarket", "corporateMarketBreadth", "tradeReportDate",
     "Corporate bonds each day: advances, declines, new 52-week highs and lows (finra-corporate-market)"),
    ("fixedIncomeMarket", "corporateMarketSentiment", "tradeReportDate",
     "Corporate bonds each day: trades and volume, by kind of trade (finra-corporate-market)"),
    ("fixedIncomeMarket", "corporate144AMarketBreadth", "tradeReportDate", "The same, for 144A corporate bonds"),
    ("fixedIncomeMarket", "corporate144AMarketSentiment", "tradeReportDate", "The same, for 144A corporate bonds"),
    ("fixedIncomeMarket", "agencyMarketBreadth", "tradeReportDate", "The same, for agency debt"),
    ("fixedIncomeMarket", "agencyMarketSentiment", "tradeReportDate", "The same, for agency debt"),
    ("fixedIncomeMarket", "corporatesAndAgenciesCappedVolume", "tradeReportDate",
     "Corporate and agency trades and par a month, by size, maturity, and buyer"),
    ("fixedIncomeMarket", "treasuryDailyAggregates", "tradeDate", "Treasury trading volume each day, by maturity"),
    ("fixedIncomeMarket", "treasuryMonthlyAggregates", "beginningOfTheMonthDate", "Treasury trading volume each month"),
    ("otcMarket", "consolidatedShortInterest", "settlementDate", "Shares sold short, twice a month (finra-short-interest)"),
    ("otcMarket", "equityShortInterest", "settlementDate", "Shares sold short of OTC stocks, twice a month"),
    ("otcMarket", "regShoDaily", "tradeReportDate", "Short sale volume each day, by stock"),
    ("otcMarket", "thresholdList", "tradeDate", "Stocks with many failures to deliver (Reg SHO threshold list)"),
    ("otcMarket", "otcDailyList", "dailyListDatetime", "OTC corporate actions: new symbols, splits, dividends"),
    ("otcMarket", "weeklySummary", "weekStartDate", "Shares traded off exchanges each week, by firm and stock"),
    ("otcMarket", "monthlySummary", "monthStartDate", "Shares traded off exchanges each month, by firm and stock"),
    ("otcMarket", "blocksSummary", "monthStartDate", "Block trades in alternative trading systems, each month"),
    ("otcMarket", "otcBlocksSummary", "monthStartDate", "Block trades off exchanges, each month"),
]


def date_field_of(group, dataset):
    """The field a dataset's dates are in: from DATASETS, or reportDate (the pricing datasets') for one not there."""
    for known_group, name, field, _ in DATASETS:
        if known_group.lower() == str(group).lower() and name.lower() == str(dataset).lower():
            return field
    return "reportDate"


def finra_datasets():
    """(finra-datasets) -- the datasets of FINRA's API that a free (Public) credential can read: a table of group, name
    (for finra-get), date-field (the field :start-date and :end-date ask about), and what it has."""
    columns = list(zip(*DATASETS))
    return make_table_value([(heading, column_vector([LispString(value) for value in values]))
                             for heading, values in zip(("group", "name", "date-field", "what"), columns)])


def finra_get(credentials_path, group, dataset, *options):
    """(finra-get creds group dataset [:start-date d :end-date d :filters f :date-field name]) -- any of the datasets
    of FINRA's API, as a table with a column for each of FINRA's fields: group and dataset as FINRA names them
    ("fixedIncomeMarket" and "agencyCmoPricing"; (finra-datasets) lists them). :start-date and :end-date ask for those
    dates (the last week, if either is given), of the dataset's own date field (finra-datasets has each; :date-field
    names another); :filters is a list of (field . value) pairs, the records whose field has that value."""
    who = "finra-get"
    options = keyword_options(options, ["start-date", "end-date", "filters", "date-field"], who)
    request = {}
    if "start-date" in options or "end-date" in options:
        field = str(options["date-field"]) if "date-field" in options else date_field_of(group, dataset)
        request["dateRangeFilters"] = [date_filter(options, who, field)]
    if options.get("filters", NIL) is not NIL:
        request["compareFilters"] = [{"fieldName": str(field), "fieldValue": str(value), "compareType": "EQUAL"}
                                     for field, value in name_value_pairs(options["filters"], who)]
    return records_table(finra_records(credentials_path, str(group), str(dataset), request, who))


# finra-corporate-market's columns: (column, the dataset, FINRA's field). Volume is in millions of dollars of par.
CORPORATE_MARKET_COLUMNS = [
    ("advances", "corporateMarketBreadth", "advances"),
    ("declines", "corporateMarketBreadth", "declines"),
    ("unchanged", "corporateMarketBreadth", "unchanged"),
    ("new-highs", "corporateMarketBreadth", "fiftyTwoWeekHigh"),
    ("new-lows", "corporateMarketBreadth", "fiftyTwoWeekLow"),
    ("trades", "corporateMarketBreadth", "totalTrades"),
    ("volume-millions", "corporateMarketBreadth", "totalVolume"),
]
CATEGORY_ORDER = {"all securities": 0, "investment grade": 1, "high yield": 2, "convertibles": 3}


def finra_corporate_market(credentials_path, *options):
    """(finra-corporate-market creds [:start-date d :end-date d]) -- the corporate bond market each day, as TRACE saw
    it: a table with a row for each day and category ("all securities", "investment grade", "high yield",
    "convertibles"), of the bonds that traded higher than their last trade (advances), lower (declines), and the
    same; those at a new 52-week high and low; the trades; and the volume, in millions of dollars of par. Many more
    declines than advances, and many new lows among the high-yield bonds, are how credit stress shows. For the last
    week, unless the dates say."""
    who = "finra-corporate-market"
    options = keyword_options(options, ["start-date", "end-date"], who)
    request = {"dateRangeFilters": [date_filter(options, who, "tradeReportDate")]}
    records = finra_records(credentials_path, "fixedIncomeMarket", "corporateMarketBreadth", request, who)
    if not records:
        raise LispError("%s: FINRA has no corporate bond data for those dates (none for weekends and holidays)" % who)
    records.sort(key=lambda r: (str(r.get("tradeReportDate")), CATEGORY_ORDER.get(str(r.get("productCategory")), 9)))
    columns = [("date", column_vector([LispDate(*map(int, str(r["tradeReportDate"])[:10].split("-"))) for r in records])),
               ("category", column_vector([LispString(str(r.get("productCategory", ""))) for r in records]))]
    for name, _, field in CORPORATE_MARKET_COLUMNS:
        columns.append((name, column_vector([value_of(r.get(field)) for r in records])))
    return make_table_value(columns)


SHORT_INTEREST_URL = API_URL + "/data/group/otcMarket/name/consolidatedShortInterest"
SHORT_INTEREST_MONTHS = 12


def finra_short_interest(symbol, *options):
    """(finra-short-interest symbol [:months n]) -- how many of a stock's shares are sold short: a table with a row for
    each of the dates FINRA collects them (the middle and end of each month), oldest first, of date, short-shares,
    change (since the date before, as a fraction), average-daily-volume (shares traded a day), and days-to-cover (the
    days of ordinary trading it would take the short sellers to buy their shares back: above 5 or so, a rise in the
    price could squeeze them). For the last :months months (12, unless you say). The shares short as a share of all
    the shares are short-shares over the shares outstanding (sec-balance-sheet has them). FINRA's public data: no
    account is needed. Kept for 12 hours."""
    who = "finra-short-interest"
    options = keyword_options(options, ["months"], who)
    months = options.get("months", SHORT_INTEREST_MONTHS)
    if isinstance(months, bool) or not isinstance(months, int) or months < 1:
        raise LispError("%s: :months is a whole number of months" % who)
    end = datetime.date.today()
    start = end - datetime.timedelta(days=round(months * 365 / 12))
    request = {"limit": PAGE_SIZE,
               "compareFilters": [{"compareType": "EQUAL", "fieldName": "symbolCode", "fieldValue": str(symbol).upper()}],
               "dateRangeFilters": [{"fieldName": "settlementDate", "startDate": start.isoformat(), "endDate": end.isoformat()}]}
    data = lisp_http.download(SHORT_INTEREST_URL, CACHE_HOURS, headers({"Accept": "application/json",
                                                                        "Content-Type": "application/json"}),
                              who, body=json.dumps(request).encode())
    text = lisp_http.as_text(data).strip()
    try:
        records = json.loads(text) if text else []
    except ValueError:
        raise LispError("%s: FINRA didn't answer with data; it says: %s" % (who, " ".join(text.split())[:300]))
    if not isinstance(records, list):
        raise LispError("%s: FINRA didn't answer with data; it says: %s" % (who, text[:300]))
    if not records:
        raise LispError("%s: FINRA has no short interest for %s since %s" % (who, str(symbol).upper(), start.isoformat()))
    records.sort(key=lambda record: str(record.get("settlementDate")))

    def number(record, field, scale=1.0):
        value = record.get(field)
        return float(value) * scale if value is not None else None
    columns = [
        ("date", [LispDate(*(int(part) for part in str(record["settlementDate"]).split("-"))) for record in records]),
        ("short-shares", [number(record, "currentShortPositionQuantity") for record in records]),
        ("change", [number(record, "changePercent", 0.01) for record in records]),
        ("average-daily-volume", [number(record, "averageDailyVolumeQuantity") for record in records]),
        ("days-to-cover", [number(record, "daysToCoverQuantity") for record in records]),
    ]
    return make_table_value([(name, column_vector(values)) for name, values in columns])


BUILTINS = {
    "finra-short-interest": finra_short_interest,
    "finra-tba-prices": finra_tba_prices,
    "finra-mbs-prices": finra_mbs_prices,
    "finra-arm-prices": finra_arm_prices,
    "finra-get": finra_get,
    "finra-datasets": finra_datasets,
    "finra-corporate-market": finra_corporate_market,
}
