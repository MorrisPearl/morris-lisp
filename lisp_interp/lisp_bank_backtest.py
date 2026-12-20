"""A backtest, for the Lisp interpreter: do the growth of jobs and of employment, unemployment, and changes in house prices where a bank does business
foretell its losses and profits?

  (bank-economy-panel creds [:first-year 2001 :last-year 2024 :min-assets 1e8 :max-assets #f])
        a row for each bank each year: what was known at the end of the year about where it does business, and what happened after
  (bank-economy-backtest creds [the same options])
        for each of those signals and each later result, how closely they go together

What is known at the end of year t (each was published by then): jobs (QCEW) to June of t, employment and unemployment (LAUS) to October of t, house
prices (Zillow) to October of t, and the branches' deposits at June 30 of t, which weight the counties. (Mortgages (HMDA) reach back only to 2018, so the
branches are used for every year.) What happens after: the Call Reports of t+1 and t+2, and failure in those years. The figures are those of the last
revision, not those first published, which flatters the signals a little.

For each signal and result, each year's banks are compared with each other (so the ups and downs of the whole country drop out), then the years are
averaged; "t" is that average over its standard error from year to year (Newey-West, for results of two years, which overlap). "effect" is the change in
the result, in its own units, for one standard deviation more of the signal, holding fixed what the bank's own results already were (losses, noncurrent
loans, return on assets, size): what the signal adds to what the bank's books say.
"""

import datetime

import numpy

import lisp_fdic
import lisp_house_prices
import lisp_local_economy
from lisp_core import LispError, LispString, NIL, keyword_options
from lisp_house_prices import CONNECTICUT_REGIONS, months_before, rows_of
from lisp_local_economy import AVERAGE_MONTHS, changes_of
from lisp_tables import table_from_tuples

FIRST_YEAR = 2001                   # the first year of signals (the house prices and jobs begin then)
MINIMUM_ASSETS = 1e8                # dollars
THOUSAND = 1000
JOBS_MONTH = "06"                   # of year t, the latest known at its end
LABOR_MONTH = "10"
HOUSE_MONTH = "10"
FINANCIAL_FIELDS = "CERT,ASSET,LNLSNET,NTLNLSR,NCLNLSR,ROA"
BRANCH_FIELDS = "CERT,STCNTYBR,DEPSUMBR"
MINIMUM_BANKS = 100                 # a year with fewer banks that have both a signal and a result is left out
FIFTH = 0.2                         # the banks compared are the top and bottom fifth
WINSOR = 1.0                        # percent: results beyond the 1st and 99th percentiles of a year are pulled in to them
OVERLAP_YEARS = 2                   # results of this many years overlap

SIGNALS = ("job growth 1yr", "job growth 3yr", "employment growth 1yr", "employment growth 3yr", "unemployment rate", "unemployment change 1yr",
           "house prices 1yr", "house prices 3yr")
CONTROLS = ("charge-offs now", "noncurrent now", "return on assets now", "log assets")
# (name, the years ahead it covers)
RESULTS = (("charge-offs next year", 1), ("charge-offs next 2 years", 2), ("noncurrent change next year", 1), ("noncurrent change 2 years", 2),
           ("return on assets next year", 1), ("return on assets next 2 years", 2), ("return on assets change", 1), ("failed within 2 years %", 2))


# ---------------------------------------------------------------------------
# The data
# ---------------------------------------------------------------------------

def financials(credentials_path, year, who):
    """{cert: (assets in dollars, net charge-off rate, noncurrent rate, return on assets)} of the Call Reports of December of a year."""
    records = lisp_fdic.fdic_records(credentials_path, "financials", {"filters": "REPDTE:%d1231" % year, "fields": FINANCIAL_FIELDS}, who)
    found = {}
    for record in records:
        values = [record.get(field) for field in ("ASSET", "NTLNLSR", "NCLNLSR", "ROA")]
        if values[0]:
            found[int(record["CERT"])] = (THOUSAND * values[0], values[1], values[2], values[3])
    return found


def deposits(credentials_path, year, who):
    """{cert: {county FIPS: deposits}} at June 30 of a year."""
    records = lisp_fdic.fdic_records(credentials_path, "sod", {"filters": "YEAR:%d" % year, "fields": BRANCH_FIELDS}, who)
    found = {}
    for record in records:
        if record.get("STCNTYBR") in (None, "") or not record.get("DEPSUMBR"):
            continue
        county = "%05d" % int(record["STCNTYBR"])
        county = CONNECTICUT_REGIONS.get(county, county)
        counties = found.setdefault(int(record["CERT"]), {})
        counties[county] = counties.get(county, 0.0) + record["DEPSUMBR"]
    return found


def failures(credentials_path, who):
    """{cert: the year it failed}."""
    records = lisp_fdic.fdic_records(credentials_path, "failures", {"fields": "CERT,FAILDATE"}, who)
    return {int(record["CERT"]): int(str(record["FAILDATE"])[-4:]) for record in records if record.get("CERT") not in (None, "")}


def by_area(rows):
    """{area: {month: value or (values)}} of rows (area, month, value...)."""
    found = {}
    for area, month, *values in rows:
        found.setdefault(area, {})[month] = values[0] if len(values) == 1 else tuple(values)
    return found


class Places:
    """The jobs, labor force and house prices of the months the signals of the years need, and county_signals(year)."""

    def __init__(self, economy, housing, years, who):
        jobs_months, labor_months, house_months = set(), set(), set()
        for year in years:
            for back in (0,) + lisp_local_economy.YEARS:
                jobs_months.add("%d-%s" % (year - back, JOBS_MONTH))
                house_months.add("%d-%s" % (year - back, HOUSE_MONTH))
                labor_months.update("%d-%02d" % (year - back, int(LABOR_MONTH) - i) for i in range(AVERAGE_MONTHS))
        self.jobs = by_area(self.months(economy, who, "SELECT area, month, jobs FROM jobs WHERE month IN (%s)", jobs_months))
        self.labor = by_area(self.months(economy, who, "SELECT area, month, employed, unemployed FROM labor WHERE month IN (%s)", labor_months))
        self.houses = by_area(self.months(housing, who, "SELECT p.fips, h.month, h.value FROM places p JOIN house_prices h ON h.place_id = p.place_id "
                                                        "WHERE p.level = 'county' AND h.month IN (%s)", house_months))

    @staticmethod
    def months(database, who, sql, months):
        months = sorted(months)
        return rows_of(database, who, sql % ", ".join("?" * len(months)), months)

    def county_signals(self, year):
        """{county: {signal: value}} as known at the end of a year."""
        labor_months = ["%d-%02d" % (year, int(LABOR_MONTH) - i) for i in range(AVERAGE_MONTHS)]
        economies, found = {}, {}
        for county in set(self.jobs) | set(self.houses):
            area = lisp_local_economy.CONNECTICUT + "000" if county.startswith(lisp_local_economy.CONNECTICUT) else county
            if area not in economies:
                economies[area] = changes_of(self.jobs.get(area, {}), self.labor.get(area, {}), "%d-%s" % (year, JOBS_MONTH), labor_months)
            changes = economies[area]
            values = {"job growth 1yr": changes.jobs.get(1), "job growth 3yr": changes.jobs.get(3),
                      "employment growth 1yr": changes.employment.get(1), "employment growth 3yr": changes.employment.get(3),
                      "unemployment rate": changes.rate, "unemployment change 1yr": changes.rate_change}
            house = self.houses.get(county, {})
            latest = "%d-%s" % (year, HOUSE_MONTH)
            for years in (1, 3):
                earlier = months_before(latest, years * lisp_house_prices.MONTHS_PER_YEAR)
                values["house prices %dyr" % years] = 100 * (house[latest] / house[earlier] - 1) if house.get(latest) and house.get(earlier) else None
            found[county] = values
        return found


def weighted_signals(counties, signals):
    """{signal: value} of a bank whose deposits are in counties {FIPS: dollars}: the average over the counties that have it, weighted by deposits."""
    found = {}
    for signal in SIGNALS:
        total, weighted_sum = 0.0, 0.0
        for county, amount in counties.items():
            value = signals.get(county, {}).get(signal)
            if value is not None:
                total += amount
                weighted_sum += amount * value
        found[signal] = weighted_sum / total if total else None
    return found


def results_after(cert, now, later, failed, year):
    """{result: value} of what happened to a bank after year t: now is its Call Report of t, later those of t+1 and t+2 ({} where the year is not
    over), and failed the year it failed (or None)."""
    first, second = later.get(1, {}).get(cert), later.get(2, {}).get(cert)
    found = dict.fromkeys(name for name, _ in RESULTS)

    def two(index):
        if first and second and first[index] is not None and second[index] is not None:
            return (first[index] + second[index]) / 2
        return None

    if first:
        _, charge_offs, noncurrent, return_on_assets = first
        found["charge-offs next year"] = charge_offs
        found["return on assets next year"] = return_on_assets
        if noncurrent is not None and now[2] is not None:
            found["noncurrent change next year"] = noncurrent - now[2]
        if return_on_assets is not None and now[3] is not None:
            found["return on assets change"] = return_on_assets - now[3]
    found["charge-offs next 2 years"] = two(1)
    found["return on assets next 2 years"] = two(3)
    if second and second[2] is not None and now[2] is not None:
        found["noncurrent change 2 years"] = second[2] - now[2]
    if later.get(2):                                            # (both years are over, so failing or not is known)
        found["failed within 2 years %"] = 100.0 if failed is not None and year < failed <= year + 2 else 0.0
    return found


class Panel:
    """A row for each bank and year: year, cert, assets, and {signal, control, result: value}."""

    def __init__(self, years, certs, assets, values):
        self.years, self.certs, self.assets = numpy.array(years), certs, numpy.array(assets)
        self.values = {name: numpy.array(column, dtype=float) for name, column in values.items()}      # (None -> nan)


def build_panel(credentials_path, economy, housing, first_year, last_year, least, most, who):
    years = list(range(first_year, last_year + 1))
    places = Places(economy, housing, years, who)
    failed = failures(credentials_path, who)
    print("%s: getting the FDIC's reports and branches for %d-%d (some minutes the first time)" % (who, first_year, last_year), flush=True)
    reports = {year: financials(credentials_path, year, who) for year in years + [last_year + 1, last_year + 2]
               if year <= datetime.date.today().year}
    names = SIGNALS + CONTROLS + tuple(name for name, _ in RESULTS)
    row_years, certs, assets, values = [], [], [], {name: [] for name in names}
    for year in years:
        branches = deposits(credentials_path, year, who)
        signals = places.county_signals(year)
        later = {ahead: reports.get(year + ahead, {}) for ahead in (1, 2)}
        for cert, now in reports[year].items():
            size, charge_offs, noncurrent, return_on_assets = now
            if size < least or (most is not None and size >= most) or cert not in branches:
                continue
            row = weighted_signals(branches[cert], signals)
            row.update({"charge-offs now": charge_offs, "noncurrent now": noncurrent, "return on assets now": return_on_assets,
                        "log assets": numpy.log(size)})
            row.update(results_after(cert, now, later, failed.get(cert), year))
            row_years.append(year)
            certs.append(cert)
            assets.append(size)
            for name in names:
                values[name].append(row[name])
    if not row_years:
        raise LispError("%s: found no banks of that size in %d-%d" % (who, first_year, last_year))
    return Panel(row_years, certs, assets, values)


# ---------------------------------------------------------------------------
# The statistics
# ---------------------------------------------------------------------------

def ranks(values):
    """Each value's rank, ties given their average."""
    order = numpy.argsort(values, kind="stable")
    ranked = numpy.empty(len(values))
    ranked[order] = numpy.arange(len(values))
    _, group = numpy.unique(values, return_inverse=True)
    return (numpy.bincount(group, weights=ranked) / numpy.bincount(group))[group]


def correlation(x, y):
    if numpy.std(x) == 0 or numpy.std(y) == 0:
        return numpy.nan
    return float(numpy.corrcoef(x, y)[0, 1])


def winsorized(values):
    low, high = numpy.percentile(values, [WINSOR, 100 - WINSOR])
    return numpy.clip(values, low, high)


def effect_of(x, controls, y):
    """The coefficient of x, in standard deviations of x, in the least squares fit of y on a constant, x and the controls."""
    z = (x - x.mean()) / x.std()
    matrix = numpy.column_stack([numpy.ones(len(z)), z] + controls)
    return float(numpy.linalg.lstsq(matrix, y, rcond=None)[0][1])


def mean_and_t(series, lags):
    """The average of yearly figures and its t (the average over its standard error, Newey-West with this many lags); t is nan with too few years."""
    series = numpy.array([value for value in series if not numpy.isnan(value)])
    if len(series) == 0:
        return numpy.nan, numpy.nan
    mean = float(series.mean())
    if len(series) < 3:
        return mean, numpy.nan
    deviations = series - mean
    variance = float(deviations @ deviations) / len(series)
    for lag in range(1, lags + 1):
        variance += 2 * (1 - lag / (lags + 1)) * float(deviations[lag:] @ deviations[:-lag]) / len(series)
    return mean, mean / numpy.sqrt(variance / (len(series) - 1)) if variance > 0 else numpy.nan


class Finding:
    """How one signal goes with one result."""

    def __init__(self, panel, signal, result, ahead, controls=CONTROLS, minimum=MINIMUM_BANKS):
        x_all, y_all = panel.values[signal], panel.values[result]
        controls_all = [panel.values[name] for name in controls]
        usable = ~numpy.isnan(x_all) & ~numpy.isnan(y_all)
        for control in controls_all:
            usable &= ~numpy.isnan(control)
        rank, effect, spread, banks, pooled_x, pooled_y = [], [], [], [], [], []
        for year in numpy.unique(panel.years):
            rows = numpy.where(usable & (panel.years == year))[0]
            if len(rows) < minimum:
                continue
            x, y = x_all[rows], winsorized(y_all[rows])
            if x.std() == 0:
                continue
            rank.append(correlation(ranks(x), ranks(y)))
            effect.append(effect_of(x, [control[rows] for control in controls_all], y))
            low, high = numpy.quantile(x, [FIFTH, 1 - FIFTH])
            spread.append(float(y[x >= high].mean() - y[x <= low].mean()))
            banks.append(len(rows))
            pooled_x.append(x)
            pooled_y.append(y)
        lags = ahead - 1 if ahead == OVERLAP_YEARS else 0
        self.signal, self.result, self.years = signal, result, len(rank)
        self.banks = int(round(numpy.mean(banks))) if banks else 0
        self.rank, self.rank_t = mean_and_t(rank, lags)
        self.effect, self.effect_t = mean_and_t(effect, lags)
        self.spread, self.spread_t = mean_and_t(spread, lags)
        self.pooled = correlation(numpy.concatenate(pooled_x), numpy.concatenate(pooled_y)) if banks else numpy.nan


# ---------------------------------------------------------------------------
# The builtins
# ---------------------------------------------------------------------------

def rounded(value, digits):
    return None if value is None or numpy.isnan(value) else round(float(value), digits)


def panel_for(credentials_path, options, who):
    given = keyword_options(options, ("first-year", "last-year", "min-assets", "max-assets", "database", "house-database"), who)
    economy = lisp_local_economy.economy_database(credentials_path, who, given.get("database"))
    housing = lisp_house_prices.housing_database(credentials_path, who, given.get("house-database"))
    first = int(given.get("first-year", FIRST_YEAR))
    latest_jobs = rows_of(economy, who, "SELECT MAX(month) FROM jobs WHERE area = 'US000'")[0][0]
    # The last year of signals that has a whole year after it
    default_last = int(latest_jobs[:4]) - 1
    last = int(given.get("last-year", default_last))
    if not FIRST_YEAR <= first <= last <= default_last:
        raise LispError("%s: the years are from %d to %d" % (who, FIRST_YEAR, default_last))
    least = given.get("min-assets", MINIMUM_ASSETS)
    most = given.get("max-assets")
    most = None if most in (None, False, NIL) else float(most)
    return build_panel(credentials_path, economy, housing, first, last, float(least), most, who)


def bank_economy_panel(credentials_path, *options):
    """(bank-economy-panel creds [:first-year 2001 :last-year y :min-assets 1e8 :max-assets #f :database d :house-database h]) -- a row for each bank
    (FDIC certificate number) and year: what was known at the end of the year about jobs, unemployment and house prices where its deposits are, how the
    bank stood then, and what happened after. For your own regressions."""
    panel = panel_for(credentials_path, options, "bank-economy-panel")
    names = list(panel.values)
    rows = [(int(year), cert, size, *(rounded(panel.values[name][i], 4) for name in names))
            for i, (year, cert, size) in enumerate(zip(panel.years, panel.certs, panel.assets))]
    return table_from_tuples(rows, ["year", "cert", "assets"] + names)


BACKTEST_COLUMNS = ["signal", "result", "years", "banks a year", "rank correlation", "t", "effect", "effect t", "top less bottom fifth",
                    "top less bottom t", "correlation, all years"]


def bank_economy_backtest(credentials_path, *options):
    """(bank-economy-backtest creds [the options of bank-economy-panel]) -- does each signal (jobs and employment growth, unemployment, house
    prices) foretell each result (charge-offs, noncurrent loans, return on assets, failure)? A table: signal, result, years, banks a year, rank
    correlation and its t, effect (with the bank's own figures held fixed) and its t, the top fifth of banks by the signal less the bottom fifth and
    its t, and the correlation of all bank-years together (which includes the ups and downs of the whole country)."""
    panel = panel_for(credentials_path, options, "bank-economy-backtest")
    rows = []
    for signal in SIGNALS:
        for result, ahead in RESULTS:
            f = Finding(panel, signal, result, ahead)
            rows.append((LispString(signal), LispString(result), f.years, f.banks, rounded(f.rank, 3), rounded(f.rank_t, 2), rounded(f.effect, 4),
                         rounded(f.effect_t, 2), rounded(f.spread, 4), rounded(f.spread_t, 2), rounded(f.pooled, 3)))
    return table_from_tuples(rows, BACKTEST_COLUMNS)


BUILTINS = {
    "bank-economy-panel": bank_economy_panel,
    "bank-economy-backtest": bank_economy_backtest,
}
