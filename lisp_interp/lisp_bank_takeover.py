"""Which banks are likely to be bought, for the Lisp interpreter: a model of bank takeovers learned from the FDIC's records of every bank merger and
every bank's Call Reports since 2000, a backtest of it, and a screen of the banks whose stock trades by their chance of being bought.

  (bank-takeover-panel creds [:first-year 2000 :last-year #f :least-assets 5e7 :most-assets 1e10])
        a row for each banking company each year: what its Call Reports said at the end of the year, and whether it was bought in the two years after
  (bank-takeover-model creds [the same options])
        the model fit to every year whose outcome is known: each measure's coefficient, z, and how much one standard deviation more changes the odds
  (bank-takeover-backtest creds [the same options])
        for each year, the model fit only to what was known then, and how well it picked the banks bought in the next two years
  (bank-takeover-screen creds [:least-assets 5e7 :most-assets 2e9 :states '("PA") :all #f :quotes #t :database path])
        the holding companies of small banks whose stock trades, most likely to be bought first, with price to tangible book

A banking company is a holding company's banks together (a bank without one is a company of its own), as in small-bank-screen; its main bank is its
largest. It is bought ("taken over") if either
  - its main bank is merged into a bank outside the company (the FDIC's history, event 223, "merger without assistance"), dated when the merger takes
    effect; or
  - its main bank's top holding company changes to one that already owned another bank (a company bought, its bank kept as it was), dated June 30 of
    the year in which the year-end Call Report first shows the new holder (the middle of the year it happened in).
Mergers inside a company (event 224), failures and banks that just close are not takeovers.

Timing. A year's Call Reports for December 31 are published by about March of the next year, and a bank merger takes effect about six months after it
is announced. So the model, using December t, looks for takeovers that take effect from October 1 of t+1 (announced from about April t+1) to September 30
of t+3: two years of announcements. A company whose takeover took effect between January 1 of t+1 and September 30 of t+1 was probably already
announced, so it is left out of year t. A year's outcome is known once the December Call Report three years later is out.

The measures, each of December of year t (ratios are the FDIC's, averaged over a company's banks weighted by their assets):
  log assets and its square (the middle sizes are bought most), equity/assets, return on assets, efficiency ratio, loans/deposits, noncurrent loans,
  asset growth over the year, uninsured deposits, log of the number of offices, the main bank's age, whether it is a mutual, a Subchapter S company, has
  a holding company, a holding company with several banks, and whether the main bank turned from a mutual into a stock bank in the last three years
  (when the regulators usually don't let it be bought) or earlier (since 2000, the start of the data), and the share of the companies of its state bought
  in the two years to December t (a wave of mergers in a state). Each continuous measure is pulled in to its 1st and 99th percentiles of the year.

The backtest is walk-forward: for each year t, the model is fit to the years whose outcomes were known by March of t+1 (t-3 and before) and ranks the
companies of year t. It reports the share bought of all companies and of the top tenth, how many more that is (lift), and the area under the ROC curve
(the chance a bought company was ranked above one not bought; 0.5 is no better than chance).

What it doesn't know: deals already announced (a company being bought still shows, at a price near the deal's), the managers' ages and plans, and the
prices paid. A higher chance of being bought is worth something only if the price doesn't already reflect it.
"""

import datetime
import math

import numpy

import lisp_bank_screen
import lisp_fdic
import lisp_regression
from lisp_core import LispError, NIL, keyword_options
from lisp_tables import table_from_tuples

FIRST_YEAR = 2000                   # the first year of the FDIC's history used
LEAST_ASSETS = 5e7                  # dollars: smaller companies are left out of the model
MOST_ASSETS = 1e10                  # and larger ones
SCREEN_MOST_ASSETS = 2e9            # the screen's default, as small-bank-screen's
THOUSAND = 1000                     # the FDIC gives dollars in thousands
MILLION = 1e6
PERCENT = 100
TAKEOVER_EVENT = 223                # the FDIC's history: "Merger - Without Assistance"
HISTORY_FIELDS = "OUT_CERT,ACQ_CERT,EFFDATE"
REPORT_FIELDS = ("CERT,NAME,STALP,ASSET,EQ,DEP,DEPUNINS,ROA,EEFFR,LNLSDEPR,NCLNLSR,OFFDOM,MUTUAL,SUBCHAPS,ESTYMD,HCTMULT,RSSDHCR,NAMEHCR")
FIRST_MONTH, FIRST_DAY = 10, 1      # the takeovers looked for take effect from October 1 of t+1 ...
YEARS_AHEAD = 3                     # ... to September 30 of t+3
LAST_MONTH, LAST_DAY = 9, 30
HOLDER_CHANGE_MONTH, HOLDER_CHANGE_DAY = 6, 30      # the date given a takeover seen as a change of holding company
PROTECTED_YEARS = 3                 # after turning from a mutual into a stock bank, regulators usually bar a takeover this long
STATE_YEARS = 2                     # the state's takeovers over this many years
TRAINING_GAP = 3                    # the backtest fits year t's model to years t-3 and before
LEAST_TRAINING_YEARS = 3            # and starts once there are this many of them
WINSOR = 1.0                        # percent: measures beyond the 1st and 99th percentiles of a year are pulled in to them
TOP_SHARE = 0.1                     # the backtest's top tenth
SCREEN_ROWS_PER_COMPANY = 1

# (name, how it is worked out from a Company, whether it is pulled in to its percentiles)
MEASURES = (
    ("log assets", lambda c: math.log(c.assets), False),
    ("log assets squared", lambda c: math.log(c.assets) ** 2, False),
    ("equity/assets %", lambda c: PERCENT * c.equity / c.assets, True),
    ("return on assets %", lambda c: c.weighted("ROA"), True),
    ("efficiency ratio %", lambda c: c.weighted("EEFFR"), True),
    ("loans/deposits %", lambda c: c.weighted("LNLSDEPR"), True),
    ("noncurrent loans %", lambda c: c.weighted("NCLNLSR"), True),
    ("asset growth 1yr %", lambda c: None if not c.assets_before else PERCENT * (c.assets / c.assets_before - 1), True),
    ("uninsured deposits %", lambda c: PERCENT * c.uninsured / c.deposits if c.deposits else None, True),
    ("log offices", lambda c: math.log(max(c.offices, 1)), False),
    ("age (years)", lambda c: c.age, True),
    ("mutual", lambda c: c.flag("MUTUAL"), False),
    ("Subchapter S", lambda c: c.flag("SUBCHAPS"), False),
    ("holding company", lambda c: 1 if c.holder else 0, False),
    ("several banks", lambda c: 1 if str(c.lead.get("HCTMULT") or "").strip() == "1" else 0, False),
    ("converted < 3 years", lambda c: 1 if c.converted is not None and c.year - c.converted < PROTECTED_YEARS else 0, False),
    ("converted 3+ years", lambda c: 1 if c.converted is not None and c.year - c.converted >= PROTECTED_YEARS else 0, False),
    ("state bought 2yr %", lambda c: c.state_rate, True),
)
MEASURE_NAMES = [name for name, _, _ in MEASURES]


# ---------------------------------------------------------------------------
# The data
# ---------------------------------------------------------------------------

def fdic_date(text):
    """The FDIC's "2024-01-31T00:00:00" or 20240131 as a date."""
    text = str(text)
    return datetime.date(int(text[:4]), int(text[-4:-2] if text.isdigit() else text[5:7]), int(text[-2:] if text.isdigit() else text[8:10]))


def year_end_reports(credentials_path, year, who):
    """{cert: report} of every bank's Call Report for December 31 of a year."""
    return report_of_date(credentials_path, "%d1231" % year, who)


def report_of_date(credentials_path, date, who):
    """{cert: report} of every bank's Call Report for a date (text YYYYMMDD)."""
    records = lisp_fdic.fdic_records(credentials_path, "financials", {"filters": "REPDTE:%s" % date, "fields": REPORT_FIELDS}, who)
    return {int(record["CERT"]): record for record in records}


def bank_mergers(credentials_path, who):
    """Every merger of a bank into an unaffiliated one since FIRST_YEAR: [(the bank merged away, the bank it was merged into, the date)]."""
    records = lisp_fdic.fdic_records(credentials_path, "history", {
        "filters": "CHANGECODE:%d AND EFFDATE:[%d-01-01 TO *]" % (TAKEOVER_EVENT, FIRST_YEAR), "fields": HISTORY_FIELDS}, who)
    return [(int(r["OUT_CERT"]), int(r["ACQ_CERT"]) if r.get("ACQ_CERT") else None, fdic_date(r["EFFDATE"]))
            for r in records if r.get("OUT_CERT") and r.get("EFFDATE")]


def holder_of(report):
    """The top holding company's RSSD number of a bank's report, or None if it has none."""
    holder = str(report.get("RSSDHCR") or "").strip()
    return holder if holder and holder != "0" and str(report.get("NAMEHCR") or "").strip() else None


class Company:
    """A banking company at the end of a year: its banks' reports (the main bank, lead, first), amounts in dollars, and what the measures need."""

    def __init__(self, reports, year, reports_before):
        self.reports = sorted(reports, key=lambda r: -(r.get("ASSET") or 0))
        self.lead = self.reports[0]
        self.lead_cert = int(self.lead["CERT"])
        self.certs = {int(r["CERT"]) for r in self.reports}
        self.year = year
        self.holder = holder_of(self.lead)
        self.name = str(self.lead.get("NAMEHCR") or "").strip() if self.holder else str(self.lead.get("NAME") or "")
        self.state = str(self.lead.get("STALP") or "")

        def total(field, reports):
            return THOUSAND * sum(r.get(field) or 0 for r in reports)
        self.assets, self.equity = total("ASSET", self.reports), total("EQ", self.reports)
        self.deposits, self.uninsured = total("DEP", self.reports), total("DEPUNINS", self.reports)
        self.offices = sum(r.get("OFFDOM") or 0 for r in self.reports)
        self.assets_before = total("ASSET", [reports_before[c] for c in self.certs if c in reports_before])
        established = str(self.lead.get("ESTYMD") or "")
        self.age = year - int(established[:4]) if established[:4].isdigit() else None
        self.converted = None           # the year its main bank turned from a mutual into a stock bank, if that is known
        self.state_rate = None          # the share (percent) of its state's companies bought in the STATE_YEARS to this year's end
        self.taken_over = None          # the date it was bought, if it was (as far as the data goes)

    def weighted(self, field):
        """The average of a ratio over the banks, weighted by their assets; None if no bank has it."""
        known = [(r.get("ASSET") or 0, r.get(field)) for r in self.reports if r.get(field) is not None]
        total = sum(assets for assets, _ in known)
        return sum(assets * value for assets, value in known) / total if total else None

    def flag(self, field):
        return 1 if str(self.lead.get(field) or "0").strip() == "1" else 0

    def measures(self):
        """The values of MEASURES, in order (None where one can't be worked out)."""
        return [compute(self) for _, compute, _ in MEASURES]


def companies_of(reports, year, reports_before):
    """The Companies of one year's reports {cert: report}."""
    by_holder = {}
    for cert, report in reports.items():
        by_holder.setdefault(holder_of(report) or ("bank", cert), []).append(report)
    return [Company(group, year, reports_before) for group in by_holder.values()]


class History:
    """Everything the model needs: the year-end reports {year: {cert: report}}, the Companies of each year, and the mergers."""

    def __init__(self, credentials_path, first_year, who):
        self.who = who
        latest = latest_year_end(credentials_path, who)
        self.reports = {year: year_end_reports(credentials_path, year, who) for year in range(first_year - 1, latest + 1)}
        self.first_year, self.latest = first_year, latest
        self.merged_away = {}           # {cert: (the bank it was merged into, the date)}
        for out_cert, into_cert, date in bank_mergers(credentials_path, who):
            if out_cert not in self.merged_away or date < self.merged_away[out_cert][1]:
                self.merged_away[out_cert] = (into_cert, date)
        self.holders = {year: {holder_of(r) for r in reports.values()} - {None} for year, reports in self.reports.items()}
        self.companies = {year: companies_of(self.reports[year], year, self.reports[year - 1]) for year in range(first_year, latest + 1)}
        self.conversions = self.conversion_years()
        for year, companies in self.companies.items():
            for company in companies:
                company.taken_over = self.takeover_date(company)
                converted = self.conversions.get(company.lead_cert)
                company.converted = converted if converted is not None and converted <= year else None     # (only what was known by then)
        self.give_state_rates()

    def takeover_date(self, company):
        """The first date after the company's year that it was bought, as far as the data goes (see the module's docstring), or None."""
        found = []
        merger = self.merged_away.get(company.lead_cert)
        if merger and merger[0] not in company.certs and merger[1] > datetime.date(company.year, 12, 31):
            found.append(merger[1])
        for later in range(company.year + 1, min(company.year + YEARS_AHEAD, self.latest) + 1):
            report = self.reports[later].get(company.lead_cert)
            new_holder = holder_of(report) if report else None
            if new_holder and new_holder != company.holder and new_holder in self.holders[company.year]:
                found.append(datetime.date(later, HOLDER_CHANGE_MONTH, HOLDER_CHANGE_DAY))
                break
        return min(found) if found else None

    def conversion_years(self):
        """{cert: the year its year-end report first showed it a stock bank after being a mutual}."""
        converted = {}
        for year in range(self.first_year, self.latest + 1):
            for cert, report in self.reports[year].items():
                before = self.reports[year - 1].get(cert)
                if before is not None and str(before.get("MUTUAL")) == "1" and str(report.get("MUTUAL")) != "1":
                    converted[cert] = year
        return converted

    def give_state_rates(self):
        """Each company's state_rate: of the companies of its state STATE_YEARS before, the percent bought by the end of its year."""
        for year, companies in self.companies.items():
            if year - STATE_YEARS not in self.companies:
                continue
            counts = {}
            start, end = datetime.date(year - STATE_YEARS, 12, 31), datetime.date(year, 12, 31)
            for earlier in self.companies[year - STATE_YEARS]:
                bought = earlier.taken_over is not None and start < earlier.taken_over <= end
                total, count = counts.get(earlier.state, (0, 0))
                counts[earlier.state] = (total + 1, count + (1 if bought else 0))
            for company in companies:
                total, count = counts.get(company.state, (0, 0))
                company.state_rate = PERCENT * count / total if total else None

    def outcome(self, company):
        """1 if the company was bought in the window after its year, 0 if not, None if it was probably bought already (or the window isn't over)."""
        if company.year + YEARS_AHEAD > self.latest:
            return None
        first = datetime.date(company.year + 1, FIRST_MONTH, FIRST_DAY)
        last = datetime.date(company.year + YEARS_AHEAD, LAST_MONTH, LAST_DAY)
        if company.taken_over is None or company.taken_over > last:
            return 0
        return 1 if company.taken_over >= first else None


def latest_year_end(credentials_path, who):
    """The latest year whose December 31 Call Reports the FDIC has."""
    newest = lisp_fdic.fdic_records(credentials_path, "financials", {"fields": "REPDTE", "sort_by": "REPDTE", "sort_order": "DESC", "limit": 1}, who)
    if not newest:
        raise LispError("%s: the FDIC sent no Call Reports" % who)
    date = str(newest[0]["REPDTE"])
    return int(date[:4]) if date[4:] == "1231" else int(date[:4]) - 1


_histories = {}


def history(credentials_path, first_year, who):
    """The History, made once per session for each first year (its downloads are kept for lisp_fdic's CACHE_HOURS)."""
    key = (str(credentials_path), first_year)
    if key not in _histories:
        _histories[key] = History(credentials_path, first_year, who)
    return _histories[key]


# ---------------------------------------------------------------------------
# The panel, and pulling in extremes
# ---------------------------------------------------------------------------

class Row:
    """One company in one year: the Company, its measures (pulled in), and its outcome (1, 0, or None while not known)."""

    def __init__(self, company, measures, outcome):
        self.company, self.measures, self.outcome = company, measures, outcome


def pull_in(rows):
    """Pull each continuous measure in to its WINSOR and 100 - WINSOR percentiles among these rows (one year's)."""
    for index, (_, _, pulled) in enumerate(MEASURES):
        if not pulled:
            continue
        values = [row.measures[index] for row in rows]
        low, high = numpy.percentile(values, [WINSOR, PERCENT - WINSOR])
        for row in rows:
            row.measures[index] = min(max(row.measures[index], low), high)


def panel_rows(data, first_year, last_year, least, most):
    """The Rows of every company of the chosen size each year, with all its measures; outcomes None where not yet known (or bought already)."""
    rows = []
    for year in range(first_year + STATE_YEARS, last_year + 1):
        year_rows = []
        for company in data.companies.get(year, []):
            if not least <= company.assets <= most:
                continue
            measures = company.measures()
            if any(value is None for value in measures):
                continue
            year_rows.append(Row(company, measures, data.outcome(company)))
        if year_rows:
            pull_in(year_rows)
        rows.extend(year_rows)
    return rows


def panel_options(credentials_path, options, who):
    """(the History, the panel's Rows) for the options of bank-takeover-panel, -model and -backtest."""
    given = keyword_options(options, ("first-year", "last-year", "least-assets", "most-assets"), who)
    first_year = int(given.get("first-year", FIRST_YEAR))
    data = history(credentials_path, first_year, who)
    last = given.get("last-year")
    last_year = data.latest if last in (None, NIL, False) else int(last)
    rows = panel_rows(data, first_year, last_year, float(given.get("least-assets", LEAST_ASSETS)), float(given.get("most-assets", MOST_ASSETS)))
    if not rows:
        raise LispError("%s: no companies with all their measures in those years and sizes" % who)
    return data, rows


# ---------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------

class TakeoverModel:
    """The logistic model (lisp_regression's) and which measures it uses (their indexes in MEASURES): those that vary in the rows it was fit to."""

    def __init__(self, model, used):
        self.model, self.used = model, used

    def chance(self, measures):
        return self.model.predict([measures[i] for i in self.used])


def fit(rows, who, by_company=False):
    """The TakeoverModel of the outcome on the measures, fit to the rows whose outcome is known. With by_company, its standard errors allow for
    one company's years being alike (clustered by its main bank)."""
    known = [row for row in rows if row.outcome is not None]
    if not known or not any(row.outcome for row in known):
        raise LispError("%s: no takeovers to learn from in those years" % who)
    used = [i for i in range(len(MEASURES)) if len({row.measures[i] for row in known}) > 1]
    columns = [[row.measures[i] for row in known] for i in used]
    alike = None
    if by_company:
        numbers = {}
        alike = lisp_regression.AlikeRows(groups=numpy.array([numbers.setdefault(row.company.lead_cert, len(numbers)) for row in known]))
    return TakeoverModel(lisp_regression.fit_logistic(columns, [row.outcome for row in known], alike=alike), used)


def chances(model, rows):
    """Each row's chance of being bought, by the TakeoverModel."""
    return [model.chance(row.measures) for row in rows]


def area_under_curve(scores, outcomes):
    """The chance that a row bought has a higher score than one not bought (ties count half): the area under the ROC curve."""
    order = numpy.argsort(scores, kind="mergesort")
    ranks = numpy.empty(len(scores))
    sorted_scores = numpy.asarray(scores)[order]
    position = 0
    while position < len(scores):                   # (tied scores share their average rank)
        end = position
        while end + 1 < len(scores) and sorted_scores[end + 1] == sorted_scores[position]:
            end += 1
        ranks[order[position:end + 1]] = (position + end) / 2 + 1
        position = end + 1
    bought = sum(outcomes)
    not_bought = len(outcomes) - bought
    if not bought or not not_bought:
        return None
    rank_sum = sum(rank for rank, outcome in zip(ranks, outcomes) if outcome)
    return (rank_sum - bought * (bought + 1) / 2) / (bought * not_bought)


def top_share_bought(scores, outcomes):
    """(how many are in the top TOP_SHARE by score, how many of those were bought)."""
    count = max(1, int(round(len(scores) * TOP_SHARE)))
    chosen = sorted(range(len(scores)), key=lambda i: -scores[i])[:count]
    return count, sum(outcomes[i] for i in chosen)


def rounded(value, digits=2):
    return None if value is None else round(value, digits)


# ---------------------------------------------------------------------------
# Builtins
# ---------------------------------------------------------------------------

PANEL_COLUMNS = ["year", "name", "state", "cert", "assets ($M)"] + MEASURE_NAMES + ["bought", "bought on"]


def bank_takeover_panel(credentials_path, *options):
    """(bank-takeover-panel creds [:first-year 2000 :last-year #f :least-assets 5e7 :most-assets 1e10]) -- a row for each banking company (a holding
    company's banks together) each year: its name, state, main bank's certificate number, assets ($ millions), the model's measures as of December 31,
    and "bought": 1 if it was bought with the takeover taking effect from October 1 of the next year to September 30 three years on, 0 if not, empty
    if that isn't known yet or it was probably being bought already; and the date it was bought, if it was."""
    who = "bank-takeover-panel"
    _, rows = panel_options(credentials_path, options, who)
    table = [(row.company.year, row.company.name, row.company.state, row.company.lead_cert, round(row.company.assets / MILLION, 1),
              *(rounded(value, 4) for value in row.measures), row.outcome,
              row.company.taken_over.isoformat() if row.company.taken_over else None) for row in rows]
    return table_from_tuples(table, PANEL_COLUMNS)


def bank_takeover_model(credentials_path, *options):
    """(bank-takeover-model creds [the options of bank-takeover-panel]) -- the model fit to every year whose outcome is known: for each measure, its
    coefficient, z (the coefficient over its standard error, allowing for one company's years being alike), and "odds x per sd", how many times the odds of being bought are for one standard
    deviation more of it (for 0/1 measures, for having it). The first row is the share bought (percent) and the number of companies and years; a
    measure that is the same for every company is left out."""
    who = "bank-takeover-model"
    _, rows = panel_options(credentials_path, options, who)
    known = [row for row in rows if row.outcome is not None]
    model = fit(known, who, by_company=True)
    position = {index: place for place, index in enumerate(model.used)}
    errors = model.model.stats["std_errors"][1:]
    table = [("(share bought %)", rounded(PERCENT * sum(r.outcome for r in known) / len(known)), None,
              None, "%d companies, %d-%d" % (len(known), min(r.company.year for r in known), max(r.company.year for r in known)))]
    for index, (name, _, _) in enumerate(MEASURES):
        if index not in position:
            table.append((name, None, None, None, "the same for every company: left out"))
            continue
        values = numpy.array([row.measures[index] for row in known])
        is_flag = set(numpy.unique(values)) <= {0, 1}
        step = 1.0 if is_flag else float(values.std())
        coefficient, error = model.model.coefficients[position[index]], errors[position[index]]
        table.append((name, rounded(coefficient, 4), rounded(coefficient / error if error else None), rounded(math.exp(coefficient * step), 3), ""))
    return table_from_tuples(table, ["measure", "coefficient", "z", "odds x per sd", "note"])


BACKTEST_COLUMNS = ["year", "companies", "bought", "share bought %", "top tenth", "top tenth bought", "top tenth share bought %", "lift", "AUC"]


def bank_takeover_backtest(credentials_path, *options):
    """(bank-takeover-backtest creds [the options of bank-takeover-panel]) -- walk forward: each year t's companies ranked by the model fit only to the
    years t-3 and before (the outcomes known by March of t+1), and how it did: the companies, how many were bought, the share bought, the top tenth by
    the model and how many of them were bought, their share, the lift (that share over the share of all), and the area under the ROC curve. The
    last row is all the years together."""
    who = "bank-takeover-backtest"
    _, rows = panel_options(credentials_path, options, who)
    by_year = {}
    for row in rows:
        by_year.setdefault(row.company.year, []).append(row)
    years = sorted(by_year)
    table, all_scores, all_outcomes, tops, tops_bought = [], [], [], 0, 0
    for year in years:
        training = [row for row in rows if row.company.year <= year - TRAINING_GAP and row.outcome is not None]
        tested = [row for row in by_year[year] if row.outcome is not None]
        if len({row.company.year for row in training}) < LEAST_TRAINING_YEARS or not tested:
            continue
        scores = chances(fit(training, who), tested)
        outcomes = [row.outcome for row in tested]
        top, top_bought = top_share_bought(scores, outcomes)
        table.append(backtest_row(year, outcomes, top, top_bought, area_under_curve(scores, outcomes)))
        all_scores.extend(scores)
        all_outcomes.extend(outcomes)
        tops, tops_bought = tops + top, tops_bought + top_bought
    if not table:
        raise LispError("%s: too few years whose outcomes are known to test the model" % who)
    table.append(backtest_row("all", all_outcomes, tops, tops_bought, area_under_curve(all_scores, all_outcomes)))
    return table_from_tuples(table, BACKTEST_COLUMNS)


def backtest_row(year, outcomes, top, top_bought, auc):
    share = PERCENT * sum(outcomes) / len(outcomes)
    top_rate = PERCENT * top_bought / top
    return (year, len(outcomes), sum(outcomes), rounded(share), top, top_bought, rounded(top_rate), rounded(top_rate / share if share else None),
            rounded(auc, 3))


SCREEN_COLUMNS = ["ticker", "name", "state", "assets ($M)", "chance bought 2yr %", "rank", "price", "price/tangible book", "market cap ($M)",
                  "return on assets %", "efficiency ratio %", "equity/assets %", "age (years)", "converted", "report date", "certs"]


def bank_takeover_screen(credentials_path, *options):
    """(bank-takeover-screen creds [:least-assets 5e7 :most-assets 2e9 :states '("PA") :all #f :quotes #t :database path]) -- the holding companies
    of small banks whose stock trades (as small-bank-screen finds them), most likely to be bought first: the model fit to every year whose outcome
    is known, applied to the latest Call Reports. The chance is of a takeover announced in about the next two years; rank is among all the companies
    of that size, ticker or not. :all #t keeps those with no ticker too; :states, :quotes and :database are as in small-bank-screen."""
    who = "bank-takeover-screen"
    given = keyword_options(options, ("least-assets", "most-assets", "states", "all", "quotes", "database"), who)
    least, most = float(given.get("least-assets", LEAST_ASSETS)), float(given.get("most-assets", SCREEN_MOST_ASSETS))
    data = history(credentials_path, FIRST_YEAR, who)
    model = fit(panel_rows(data, FIRST_YEAR, data.latest, LEAST_ASSETS, MOST_ASSETS), who)
    latest_rows = latest_company_rows(credentials_path, data, least, most, who)
    scores = chances(model, latest_rows)
    order = sorted(range(len(latest_rows)), key=lambda i: -scores[i])
    rank_of = {i: rank + 1 for rank, i in enumerate(order)}
    groups, quotes = lisp_bank_screen.banks_with_tickers(credentials_path, given.get("database"), given.get("quotes", True) not in (False, NIL), who)
    group_of = {cert: group for group in groups for cert in group.certs}
    states = lisp_bank_screen.chosen_states(given.get("states"))
    keep_all = given.get("all") not in (None, False, NIL)
    table = []
    for i in order:
        company = latest_rows[i].company
        group = group_of.get(company.lead_cert)
        ticker = group.ticker if group else None
        if (states and company.state not in states) or (not ticker and not keep_all):
            continue
        price, price_to_book, market_cap = screen_prices(group, quotes.get(ticker) if ticker else None)
        measures = dict(zip(MEASURE_NAMES, latest_rows[i].measures))
        table.append((ticker or "", company.name, company.state, round(company.assets / MILLION, 1), rounded(PERCENT * scores[i]), rank_of[i],
                      price, price_to_book, market_cap, rounded(measures["return on assets %"]), rounded(measures["efficiency ratio %"]),
                      rounded(measures["equity/assets %"]), company.age, str(company.converted or ""), company.report_date.isoformat(),
                      " ".join(str(c) for c in sorted(company.certs))))
    return table_from_tuples(table, SCREEN_COLUMNS)


def latest_company_rows(credentials_path, data, least, most, who):
    """Rows (without outcomes) of the companies of the chosen size in the latest Call Reports, measured as the panel's are: growth over the year to
    the same quarter, and the state's takeovers and conversions as of the latest year end."""
    newest = lisp_fdic.fdic_records(credentials_path, "financials", {"fields": "REPDTE", "sort_by": "REPDTE", "sort_order": "DESC", "limit": 1}, who)
    date = str(newest[0]["REPDTE"])
    reports = report_of_date(credentials_path, date, who)
    year_before = report_of_date(credentials_path, "%d%s" % (int(date[:4]) - 1, date[4:]), who)
    state_rates = {company.state: company.state_rate for company in data.companies[data.latest]}
    rows = []
    for company in companies_of(reports, int(date[:4]), year_before):
        company.report_date = fdic_date(date)
        company.converted = data.conversions.get(company.lead_cert)
        company.state_rate = state_rates.get(company.state)
        if not least <= company.assets <= most:
            continue
        measures = company.measures()
        if all(value is not None for value in measures):
            rows.append(Row(company, measures, None))
    pull_in(rows)
    return rows


def screen_prices(group, quote):
    """(price, price to tangible book, market cap in $ millions) of a company from small-bank-screen's row for it; all None without a quote."""
    if group is None or quote is None:
        return None, None, None
    row = dict(zip(lisp_bank_screen.SCREEN_COLUMNS, lisp_bank_screen.screen_row(group, quote)))
    return row["price"], row["price/tangible book"], row["market cap ($M)"]


BUILTINS = {
    "bank-takeover-panel": bank_takeover_panel,
    "bank-takeover-model": bank_takeover_model,
    "bank-takeover-backtest": bank_takeover_backtest,
    "bank-takeover-screen": bank_takeover_screen,
}
