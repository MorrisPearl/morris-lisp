"""The bank takeover model (lisp_bank_takeover.py), from a fake FDIC: a few banks whose stories test the rules, and a made-up world of banks whose
chance of being bought rises with their efficiency ratio, which the model should find."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, mock, and LispTestCase

import random

import lisp_bank_takeover
import lisp_fdic
from lisp_bank_takeover import Company, History

FIRST, LATEST = 2000, 2012


def report(cert, assets=200000, holder="", holder_name="", mutual=0, efficiency=70.0, state="PA", **changes):
    """A bank's year-end report, as the FDIC gives it (dollars in thousands)."""
    found = {"CERT": cert, "NAME": "Bank %d" % cert, "STALP": state, "ASSET": assets, "EQ": assets / 10, "DEP": assets * 0.8,
             "DEPUNINS": assets * 0.2, "ROA": 1.0, "EEFFR": efficiency, "LNLSDEPR": 80.0, "NCLNLSR": 1.0, "OFFDOM": 3, "MUTUAL": mutual,
             "SUBCHAPS": cert % 2, "ESTYMD": 19500101 + cert, "HCTMULT": None, "RSSDHCR": holder, "NAMEHCR": holder_name}
    found.update(changes)
    return found


class FakeFDIC:
    """fdic_records for a world: reports {year: [report]} and mergers [(out cert, into cert, "YYYY-MM-DD")]."""

    def __init__(self, reports, mergers):
        self.reports, self.mergers = reports, mergers

    def __call__(self, credentials_path, dataset, params, who):
        if dataset == "history":
            return [{"OUT_CERT": out, "ACQ_CERT": into, "EFFDATE": date + "T00:00:00"} for out, into, date in self.mergers]
        assert dataset == "financials", dataset
        if params.get("limit") == 1:
            return [{"REPDTE": "%d1231" % max(self.reports)}]
        date = params["filters"][len("REPDTE:"):]
        return [dict(r) for r in self.reports.get(int(date[:4]), [])] if date.endswith("1231") else []


def stories():
    """Banks 1-7, each year from 1999 to LATEST, except as their stories say:
      1  merged into bank 100 (outside) on 2003-05-01
      2  merged into bank 3, its own company's other bank, in 2003
      3  the other bank of 2's company (holder 900)
      4  its holding company becomes 901, which already owned bank 5, at the end of 2004
      5  owned by 901 throughout
      6  forms its own new holding company 902 at the end of 2004 (not a takeover)
      7  a mutual that becomes a stock bank at the end of 2005"""
    reports = {}
    for year in range(FIRST - 1, LATEST + 1):
        found = [report(3, holder="900", holder_name="Nine Hundred Corp"), report(5, holder="901", holder_name="Big Bancorp"),
                 report(7, mutual=1 if year < 2005 else 0)]
        if year < 2003:
            found += [report(1), report(2, assets=300000, holder="900", holder_name="Nine Hundred Corp")]
        found.append(report(4, holder="901", holder_name="Big Bancorp") if year >= 2004 else report(4))
        found.append(report(6, holder="902", holder_name="Six Holding") if year >= 2004 else report(6))
        reports[year] = found
    return FakeFDIC(reports, [(1, 100, "2003-05-01"), (2, 3, "2003-02-01")])


def world(seed=7, banks=600):
    """Banks whose efficiency ratio (50 to 110) sets their chance of being merged away each year; and 10 mutuals, two of them converting."""
    rng = random.Random(seed)
    reports, mergers = {}, []
    alive = {cert: (rng.uniform(50, 110), rng.uniform(1e5, 2e6), rng.choice(["PA", "OH", "NY"])) for cert in range(1, banks + 1)}
    for year in range(FIRST - 1, LATEST + 1):
        reports[year] = [report(cert, assets=assets * (1 + 0.01 * (year - FIRST)) + rng.uniform(0, 1000), efficiency=efficiency, state=state,
                                mutual=1 if cert <= 10 and not (cert <= 2 and year >= 2003) else 0, ROA=rng.gauss(1, 0.3), EQ=rng.uniform(0.08, 0.12) * assets,
                                NCLNLSR=rng.uniform(0, 3), LNLSDEPR=rng.uniform(50, 100), DEPUNINS=rng.uniform(0.1, 0.4) * assets,
                                HCTMULT="1" if cert % 7 == 0 else None, RSSDHCR=str(5000 + cert) if cert % 3 == 0 else "",
                                NAMEHCR="Holder %d" % cert if cert % 3 == 0 else "")
                         for cert, (efficiency, assets, state) in alive.items()]
        for cert, (efficiency, _, _) in list(alive.items()):
            if rng.random() < 0.002 * (efficiency - 45):
                mergers.append((cert, 10000, "%d-%02d-15" % (year + 1, rng.randint(1, 12))))
                del alive[cert]
    return FakeFDIC(reports, mergers)


class TestTheRules(unittest.TestCase):

    def setUp(self):
        lisp_bank_takeover._histories.clear()
        patcher = mock.patch.object(lisp_fdic, "fdic_records", stories())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.data = History("c", FIRST, "test")

    def company(self, year, cert):
        return next(c for c in self.data.companies[year] if cert in c.certs)

    def test_a_merger_into_an_outside_bank_is_a_takeover_and_into_its_own_company_is_not(self):
        self.assertEqual(self.company(2001, 1).taken_over, datetime.date(2003, 5, 1))
        both = self.company(2001, 2)
        self.assertEqual(both.certs, {2, 3})
        self.assertEqual(both.lead_cert, 2)                 # (the larger)
        self.assertIsNone(both.taken_over)

    def test_a_new_holder_that_already_owned_a_bank_is_a_takeover_and_a_new_one_is_not(self):
        self.assertEqual(self.company(2002, 4).taken_over, datetime.date(2004, 6, 30))
        self.assertIsNone(self.company(2002, 6).taken_over)
        self.assertIsNone(self.company(2004, 4).taken_over)         # (by then it is in 901's company)

    def test_the_outcome_window(self):
        outcome = self.data.outcome
        self.assertIsNone(outcome(self.company(2002, 1)))      # bought in May of the next year: probably announced already
        self.assertEqual(outcome(self.company(2001, 1)), 1)     # within October 2002 to September 2004
        self.assertEqual(outcome(self.company(2000, 1)), 1)     # within October 2001 to September 2003
        self.assertEqual(outcome(self.company(2000, 4)), 0)     # June 2004 is after September 2003 ...
        self.assertEqual(outcome(self.company(2002, 4)), 1)     # ... and within October 2003 to September 2005
        self.assertIsNone(outcome(self.company(2003, 4)))       # ... and before October 2004
        self.assertEqual(outcome(self.company(2005, 3)), 0)     # never bought
        self.assertIsNone(outcome(self.company(LATEST - 2, 7)))  # not over yet

    def test_conversions_and_their_measures(self):
        self.assertEqual(self.data.conversions, {7: 2005})
        names = lisp_bank_takeover.MEASURE_NAMES
        for year, recent, earlier in ((2004, 0, 0), (2006, 1, 0), (2008, 0, 1)):
            measures = dict(zip(names, self.company(year, 7).measures()))
            self.assertEqual((measures["converted < 3 years"], measures["converted 3+ years"]), (recent, earlier))

    def test_the_states_share_bought(self):
        # Of PA's six companies at the end of 2001 (1, 2 and 3, 4, 5, 6, 7), one (1) was bought by the end of 2003.
        self.assertEqual(len(self.data.companies[2001]), 6)
        self.assertAlmostEqual(self.company(2003, 7).state_rate, 100 / 6)


class TestMeasuresOfFit(unittest.TestCase):

    def test_area_under_curve(self):
        area = lisp_bank_takeover.area_under_curve
        self.assertEqual(area([0.1, 0.2, 0.3, 0.4], [0, 0, 1, 1]), 1.0)
        self.assertEqual(area([0.4, 0.3, 0.2, 0.1], [0, 0, 1, 1]), 0.0)
        self.assertEqual(area([0.5, 0.5, 0.5, 0.5], [0, 1, 0, 1]), 0.5)
        self.assertAlmostEqual(area([0.1, 0.4, 0.35, 0.8], [0, 0, 1, 1]), 0.75)
        self.assertIsNone(area([0.1, 0.2], [0, 0]))

    def test_top_share(self):
        self.assertEqual(lisp_bank_takeover.top_share_bought(list(range(20)), [0] * 17 + [1, 0, 1]), (2, 1))


def columns_of(table):
    return {str(p.car): list(p.cdr.items) for p in lisp_core.pairs_to_list(table)}


class TestTheModel(LispTestCase):

    def setUp(self):
        super().setUp()
        lisp_bank_takeover._histories.clear()
        self.addCleanup(lisp_bank_takeover._histories.clear)
        patcher = mock.patch.object(lisp_fdic, "fdic_records", world())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_model_finds_that_inefficient_banks_are_bought(self):
        columns = columns_of(self.run_lisp('(bank-takeover-model "c")'))
        row = {str(name): i for i, name in enumerate(columns["measure"])}
        efficiency = row["efficiency ratio %"]
        self.assertGreater(columns["coefficient"][efficiency], 0)
        self.assertGreater(columns["z"][efficiency], 3)
        self.assertGreater(columns["odds x per sd"][efficiency], 1.5)

    def test_the_panel_has_outcomes_where_known(self):
        columns = columns_of(self.run_lisp('(bank-takeover-panel "c")'))
        years = list(columns["year"])
        self.assertEqual(min(years), FIRST + lisp_bank_takeover.STATE_YEARS)
        bought = [b for y, b in zip(years, columns["bought"]) if y <= LATEST - lisp_bank_takeover.YEARS_AHEAD]
        self.assertTrue(all(b in (0, 1) or math.isnan(b) for b in bought))
        self.assertGreater(sum(b for b in bought if b == 1), 20)
        self.assertTrue(all(math.isnan(b) for y, b in zip(years, columns["bought"]) if y > LATEST - lisp_bank_takeover.YEARS_AHEAD))

    def test_the_backtest_beats_chance(self):
        columns = columns_of(self.run_lisp('(bank-takeover-backtest "c")'))
        self.assertEqual(str(columns["year"][-1]), "all")
        self.assertGreater(columns["AUC"][-1], 0.6)
        self.assertGreater(columns["lift"][-1], 1.3)
        first_tested = int(columns["year"][0])
        self.assertGreaterEqual(first_tested, FIRST + lisp_bank_takeover.STATE_YEARS + lisp_bank_takeover.TRAINING_GAP
                                + lisp_bank_takeover.LEAST_TRAINING_YEARS - 1)


if __name__ == "__main__":
    unittest.main()
