"""The investment additions of 2026-12-03: the risk of your holdings (lib/holdings_risk.lsp), the Fama-French factors
and exposures to them (lisp_factors.py, lib/factor_model.lsp), a bond's z-spread and key-rate durations
(lib/yield_curves.lsp), and backtests (lib/backtest.lsp). Schwab and the factor library are played by stand-ins."""

import zipfile

from support import *  # noqa: F401,F403
import lisp_factors  # noqa: E402

DAY = "(date 2026 12 3)"

POSITIONS = """
(define positions (table-from-rows (list (list "AAPL" "EQUITY" 100 25000)
                                         (list "AAPL  270115C00250000" "OPTION" -1 -1200)
                                         (list "912828XX" "FIXED_INCOME" 10000 9900)
                                         (list "MSFT  270115P00400000" "OPTION" 2 500))
                                   '("symbol" "asset-type" "quantity" "market-value")))
(define prices '(("AAPL" . 250) ("AAPL  270115C00250000" . 12) ("MSFT" . 410) ("MSFT  270115P00400000" . 2.5)))
"""


class TestHoldingsRisk(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "holdings_risk.lsp")' + POSITIONS)
        self.run_lisp("(define risk (holdings-risk positions prices :betas '((\"AAPL\" . 1.2) (\"MSFT\" . 0.9)) :today %s))"
                      % DAY)

    def column(self, name):
        return self.run_lisp('(table-column risk "%s")' % name).items.tolist()

    def test_option_symbols(self):
        self.assertShows('(option-symbol-parts "AAPL  261218C00200000")', '("AAPL" "call" 200.0 2026-12-18)')
        self.assertShows('(option-symbol-parts "SPY   270319P00512500")', '("SPY" "put" 512.5 2027-03-19)')
        self.assertShows('(option-symbol-parts "AAPL")', "#f")
        self.assertShows('(option-symbol-parts "AAPL  261218X00200000")', "#f")

    def test_kinds_and_values(self):
        self.assertEqual(self.column("kind"), ["shares", "call", "other", "put"])
        self.assertEqual(self.column("market-value"), [25000.0, -1200.0, 9900.0, 500.0])
        self.assertIn("FIXED_INCOME", self.column("note")[2])

    def test_the_greeks_are_black_scholes_at_the_implied_volatility(self):
        years = 43 / 365.0
        greek = lambda name, *arguments: lisp_options.BUILTINS["bsm-" + name](*arguments)
        vol = lisp_options.implied_vol(12, "call", 250, 250, years, 0.04)
        delta = greek("delta", "call", 250, 250, years, 0.04, vol)
        share_delta = self.column("share-delta")
        self.assertAlmostEqual(share_delta[0], 100)
        self.assertAlmostEqual(share_delta[1], -100 * delta)
        self.assertAlmostEqual(self.column("dollar-delta")[1], -100 * delta * 250)
        self.assertAlmostEqual(self.column("beta-dollar-delta")[1], -100 * delta * 250 * 1.2)
        self.assertAlmostEqual(self.column("theta")[1], -100 * greek("theta", "call", 250, 250, years, 0.04, vol))
        self.assertAlmostEqual(self.column("vega")[3], 200 * greek(
            "vega", "put", 410, 400, years, 0.04, lisp_options.implied_vol(2.5, "put", 410, 400, years, 0.04)))
        self.assertEqual(share_delta[2], 0)

    def test_a_stock_with_no_beta_has_the_markets(self):
        self.run_lisp("(define plain (holdings-risk positions prices :today %s))" % DAY)
        self.assertShows('(vector->list (table-column plain "beta"))', "(1.0 1.0 nan 1.0)")

    def test_a_price_below_every_volatilitys_is_valued_at_the_lowest(self):
        self.run_lisp("""
            (define deep (holdings-risk (table-from-rows (list (list "AAPL  270115C00100000" "OPTION" 1))
                                                         '("symbol" "asset-type" "quantity"))
                                        '(("AAPL" . 250) ("AAPL  270115C00100000" . 140)) :today %s))""" % DAY)
        self.assertShows('(vector-ref (table-column deep "implied-vol") 0)', "0.001")
        self.assertShows('(vector-round (table-column deep "share-delta") 2)', "#(100.0)")

    def test_a_holding_with_no_price_is_other(self):
        self.run_lisp("(define missing (holdings-risk positions '((\"AAPL\" . 250)) :today %s))" % DAY)
        self.assertEqual(self.run_lisp('(table-column missing "kind")').items.tolist(), ["shares", "other", "other", "other"])

    def test_an_options_stock_from_the_underlying_column(self):
        # Schwab's options on BRK.B have symbols that start BRKB, and schwab-positions says their stock is BRK.B.
        self.run_lisp("""
            (define brk (holdings-risk (table-from-rows (list (list "BRK.B" "EQUITY" 100 "")
                                                              (list "BRKB  270115P00500000" "OPTION" 1 "BRK.B")
                                                              (list "AAPL  270115C00250000" "OPTION" 1 ""))
                                                        '("symbol" "asset-type" "quantity" "underlying"))
                                       '(("BRK.B" . 570) ("BRKB  270115P00500000" . 1.5) ("AAPL" . 250)
                                         ("AAPL  270115C00250000" . 12))
                                       :today %s))""" % DAY)
        self.assertShows('(table-column brk "kind")', '#("shares" "put" "call")')
        self.assertShows('(table-column brk "underlying")', '#("BRK.B" "BRK.B" "AAPL")')
        self.assertShows('(vector-ref (table-column brk "underlying-price") 1)', "570")

    def test_by_underlying_adds_up(self):
        self.run_lisp("(define by-stock (holdings-risk-by-underlying risk))")
        self.assertShows('(table-column by-stock "underlying")', '#("912828XX" "AAPL" "MSFT" "total")')
        totals = self.run_lisp('(table-column by-stock "dollar-delta")').items.tolist()
        self.assertAlmostEqual(totals[-1], sum(self.column("dollar-delta")))
        self.assertAlmostEqual(totals[1], self.column("dollar-delta")[0] + self.column("dollar-delta")[1])

    def test_scenarios(self):
        self.run_lisp("(define moved (holdings-scenarios risk :moves '(-0.1 0 0.1) :vol-changes '(0 0.05)))")
        self.assertShows("(table-column-names moved)", '("market-move" "gain" "gain, vol +5")')
        gains = self.run_lisp('(table-column moved "gain")').items.tolist()
        self.assertAlmostEqual(gains[1], 0)
        # Shares alone: 100 AAPL moving by 1.2 times the market's 10%.
        shares_only = self.run_lisp("""
            (table-column (holdings-scenarios (table-filter risk (vector= (table-column risk "kind") "shares")) :moves '(0.1))
                          "gain")""").items.tolist()
        self.assertAlmostEqual(shares_only[0], 100 * 250 * 0.12)
        unweighted = self.run_lisp("""
            (table-column (holdings-scenarios (table-filter risk (vector= (table-column risk "kind") "shares")) :moves '(0.1)
                                              :beta-weighted #f)
                          "gain")""").items.tolist()
        self.assertAlmostEqual(unweighted[0], 100 * 250 * 0.1)

    def test_a_week_passing_is_about_seven_days_of_theta(self):
        week = self.run_lisp("(vector-ref (table-column (holdings-scenarios risk :moves '(0) :days 7) \"gain\") 0)")
        self.assertAlmostEqual(week, 7 * sum(self.column("theta")), delta=abs(week) * 0.1)

    def test_beta(self):
        self.assertShows("(holdings-beta (vector 0.02 -0.01 0.03 0.0) (vector 0.01 -0.005 0.015 0.0))", "2.0")
        self.assertShows("(holdings-beta (vector 0.02 nan 0.03 0.0) (vector 0.01 0.4 0.015 0.0))", "2.0")

    def test_from_schwab(self):
        self.run_lisp("""
            (define (schwab-positions creds) positions)
            (define (schwab-quotes creds symbols)
              (make-table "symbol" (list->vector symbols)
                          "mark" (list->vector (map (lambda (s) (let ((p (assoc s prices))) (if p (cdr p) nan))) symbols))))
            (define (schwab-price-history creds symbol . options)
              (let* ((weeks 60)
                     (days (map (lambda (k) (date-add-days (date 2025 1 6) (* 7 k))) (iota weeks)))
                     (growth (if (equal? symbol "SPY") 0.01 0.02)))
                (make-table "date" (list->vector days)
                            "close" (list->vector (map (lambda (k) (* 100 (+ 1 (* growth (if (even? k) 1 -1))))) (iota weeks))))))""")
        self.run_lisp("(define from-schwab (schwab-holdings-risk \"creds.json\"))")
        self.assertShows('(vector-round (table-column from-schwab "beta") 2)', "#(2.0 2.0 nan 2.0)")
        self.assertShows('(table-column from-schwab "kind")', '#("shares" "call" "other" "put")')


def factor_zip(heading, rows, annual=True):
    """A zip like the factor library's: some text, the heading, the rows, and an annual table to be left out."""
    lines = ["This file was created using the CRSP database.", "", heading]
    lines += ["%s,%s" % (date, ",".join("%8.2f" % v for v in values)) for date, values in rows]
    if annual:
        lines += ["", " Annual Factors: January-December ", heading, "  2025,   13.30,  -10.79,    8.71,    4.25"]
    lines += ["", "Copyright 2026 Eugene F. Fama and Kenneth R. French"]
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("factors.csv", "\r\n".join(lines))
    return data.getvalue()


MONTHS = ["202601", "202602", "202603", "202604", "202605", "202606"]
MARKET = [2.0, -1.0, 3.0, -2.0, 1.0, 1.5]
SIZE = [0.5, 1.0, -0.4, 0.2, -0.6, 0.3]
VALUE = [0.1, -0.2, 0.3, 0.4, -0.5, 0.0]
RISK_FREE = [0.3] * 6
MOMENTUM = [1.0, -99.99, 2.0, 0.5, -1.0, 0.2]


class TestFactors(LispTestCase):

    def setUp(self):
        super().setUp()
        three = factor_zip(",Mkt-RF,SMB,HML,RF", list(zip(MONTHS, zip(MARKET, SIZE, VALUE, RISK_FREE))))
        momentum = factor_zip(",Mom", [(m, (v,)) for m, v in zip(MONTHS, MOMENTUM)], annual=False)
        self.downloads = []

        def fake_download(url, cache_hours, headers, who, shown_url=None):
            self.downloads.append(url)
            return momentum if "Momentum" in url else three
        patcher = mock.patch.object(lisp_http, "download", fake_download)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_table(self):
        self.run_lisp("(define factors (fama-french-factors :momentum #t))")
        self.assertShows("(table-column-names factors)",
                         '("date" "market-excess" "size" "value" "momentum" "risk-free")')
        self.assertShows('(table-column factors "date")',
                         "#(2026-01-31 2026-02-28 2026-03-31 2026-04-30 2026-05-31 2026-06-30)")
        self.assertShows('(table-column factors "market-excess")', "#(0.02 -0.01 0.03 -0.02 0.01 0.015)")
        self.assertShows('(table-column factors "momentum")', "#(0.01 nan 0.02 0.005 -0.01 0.002)")
        self.assertEqual(len(self.downloads), 2)
        self.assertTrue(self.downloads[0].endswith("F-F_Research_Data_Factors_CSV.zip"))

    def test_daily_dates_and_frequencies(self):
        self.assertEqual(lisp_factors.factor_date("20260930", "t"), datetime.date(2026, 9, 30))
        self.assertEqual(lisp_factors.factor_date("202602", "t"), datetime.date(2026, 2, 28))
        self.assertLispError('(fama-french-factors :frequency "weekly" :five #t)', "monthly and daily")
        self.assertLispError('(fama-french-factors :frequency "weekly" :momentum #t)', "monthly and daily")
        self.assertLispError('(fama-french-factors :frequency "yearly")', ":frequency is")

    def test_exposures_are_found_again(self):
        self.run_lisp('(load "factor_model.lsp") (define factors (fama-french-factors))')
        # Returns made from the factors: alpha 0.2% a month, 1.3 of the market, -0.5 of size, 0.8 of value; dated by
        # the month's first day, as Schwab dates them.
        self.run_lisp("""
            (define made (+ (table-column factors "risk-free") 0.002 (* 1.3 (table-column factors "market-excess"))
                            (* -0.5 (table-column factors "size")) (* 0.8 (table-column factors "value"))))
            (define returns (make-table "date" (month-number->date (date->month-number (table-column factors "date")))
                                        "return" made))
            (define fit (factor-exposures returns factors))""")
        coefficients = self.run_lisp('(table-column (factor-fit-exposures fit) "coefficient")').items.tolist()
        for found, made in zip(coefficients, [0.002, 1.3, -0.5, 0.8]):
            self.assertAlmostEqual(found, made, places=8)
        self.assertAlmostEqual(self.run_lisp("(factor-fit-r-squared fit)"), 1.0)
        self.assertAlmostEqual(self.run_lisp("(factor-fit-alpha-per-year fit)"), 0.024)
        self.assertShows("(factor-fit-periods fit)", "6")
        self.assertShows("(factor-fit-first-date fit)", "2026-01-01")
        self.run_lisp("(show-factor-exposures fit)")
        self.assertIn("alpha a year 2.40%", self.printed())

    def test_some_factors_and_a_missing_return(self):
        self.run_lisp("""
            (load "factor_model.lsp")
            (define factors (fama-french-factors))
            (define returns (make-table "date" (table-column factors "date")
                                        "gain" (+ (table-column factors "risk-free") (* 0.9 (table-column factors "market-excess"))
                                                  (vector 0 0 0 0 0 nan))))
            (define fit (factor-exposures returns factors :column "gain" :factor-names '("market-excess")))""")
        self.assertShows('(table-column (factor-fit-exposures fit) "term")', '#("intercept" "market-excess")')
        self.assertShows("(factor-fit-periods fit)", "5")
        self.assertAlmostEqual(self.run_lisp('(vector-ref (table-column (factor-fit-exposures fit) "coefficient") 1)'), 0.9)

    def test_weeks_are_matched_by_their_monday(self):
        self.run_lisp('(load "factor_model.lsp")')
        self.assertShows('(factor-model--period-key (date 2026 9 25) "weekly")', "2026-09-21")     # a Friday
        self.assertShows('(factor-model--period-key (date 2026 9 21) "weekly")', "2026-09-21")     # its Monday
        self.assertShows('(factor-model--period-key (date 2026 9 27) "weekly")', "2026-09-21")     # its Sunday

    def test_a_stock_from_schwab(self):
        self.run_lisp("""
            (load "factor_model.lsp")
            (define factors (fama-french-factors))
            (define closes (vector 100.0))
            (dolist (r (vector->list (+ (table-column factors "risk-free") (* 1.1 (table-column factors "market-excess")))))
              (set! closes (vector-append closes (vector (* (vector-ref closes (- (vector-length closes) 1)) (+ 1 r))))))
            (define (schwab-price-history creds symbol . options)
              (make-table "date" (list->vector (map (lambda (k) (date-add-months (date 2025 12 1) k)) (iota 7))) "close" closes))
            (define fit (stock-factor-exposures "creds.json" "XYZ"))""")
        self.assertAlmostEqual(self.run_lisp('(vector-ref (table-column (factor-fit-exposures fit) "coefficient") 1)'), 1.1)


class TestBondSpreads(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp("""
            (load "yield_curves.lsp")
            (define flat-curve (curve-forward-rates (make-table "years" (vector 1 30) "zero" (vector 0.04 0.04))))
            (define settlement (date 2026 12 3))
            (define maturity (date 2036 11 15))
            (define flows (bond-cash-flows maturity 0.05 :settlement settlement))
            (define accrued (bond-accrued-interest maturity 0.05 :settlement settlement))""")

    def test_the_spread_that_was_put_in_comes_out(self):
        for spread in (0.0, 0.015, -0.002):
            price = self.run_lisp("(- (bond-curve-value flat-curve flows :spread %r) accrued)" % spread)
            found = self.run_lisp("(bond-z-spread flat-curve maturity 0.05 %r :settlement settlement)" % price)
            self.assertAlmostEqual(found, spread, places=8)

    def test_on_a_flat_curve_it_is_the_continuous_yield_less_the_curves(self):
        # Every flow discounted at exp(-(0.04 + s) t) is the bond priced at the continuously compounded yield 0.04 + s.
        price = self.run_lisp("(- (bond-curve-value flat-curve flows :spread 0.01) accrued)")
        years = self.run_lisp('(table-column flows "years")').items
        amounts = self.run_lisp('(table-column flows "amount")').items
        self.assertAlmostEqual(price + self.run_lisp("accrued"), float(sum(amounts * np.exp(-0.05 * years))))

    def test_a_price_no_spread_gives_is_an_error(self):
        self.assertLispError("(bond-z-spread flat-curve maturity 0.05 1000 :settlement settlement)", "no spread")

    def test_key_rate_durations_add_up_to_the_parallel_one(self):
        self.run_lisp("(define durations (bond-key-rate-durations flat-curve maturity 0.05 98.5 :settlement settlement))")
        durations = self.run_lisp('(table-column durations "duration")').items.tolist()
        self.assertAlmostEqual(sum(durations[:-1]), durations[-1], places=6)
        self.assertEqual(durations[-2], 0)                     # the 30-year rate: the bond has nothing past 10 years
        self.assertGreater(durations[6], 0.8 * durations[-1])  # most of it at 10 years, where the face is paid
        # The parallel duration is the cash flows' average time, weighted by their discounted values.
        spread = self.run_lisp("(bond-z-spread flat-curve maturity 0.05 98.5 :settlement settlement)")
        years = self.run_lisp('(table-column flows "years")').items
        amounts = self.run_lisp('(table-column flows "amount")').items
        values = amounts * np.exp(-(0.04 + spread) * years)
        self.assertAlmostEqual(durations[-1], float(sum(values * years) / sum(values)), places=5)
        dv01 = self.run_lisp('(table-column durations "dv01")').items.tolist()
        self.assertAlmostEqual(dv01[-1], durations[-1] * float(sum(values)) * 0.0001, places=8)

    def test_other_key_years(self):
        self.run_lisp("""(define durations (bond-key-rate-durations flat-curve maturity 0.05 98.5 :settlement settlement
                                                                    :key-years '(2 5 10)))""")
        self.assertShows('(table-column durations "key-years")', '#(2 5 10 "all")')


PRICES = """
(define prices (make-table "date" (vector (date 2026 1 2) (date 2026 1 5) (date 2026 1 6) (date 2026 1 7))
                           "A" (vector 100.0 110.0 121.0 100.0)
                           "B" (vector 100.0 100.0 100.0 100.0)))
"""


class TestBacktest(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "backtest.lsp")' + PRICES)

    def values(self, src):
        return self.run_lisp('(table-column (backtest-result-days %s) "value")' % src).items.tolist()

    def test_it_agrees_with_portfolio_value(self):
        half = "'((\"A\" . 0.5) (\"B\" . 0.5))"
        held = self.values("(backtest prices (buy-and-hold-rule %s) :cost 0 :start-value 1)" % half)
        daily = self.values("(backtest prices (fixed-weights-rule %s) :cost 0 :start-value 1)" % half)
        held_too = self.run_lisp("(portfolio-value (table-drop-columns prices '(\"date\")) %s)" % half).items.tolist()
        daily_too = self.run_lisp("(portfolio-value (table-drop-columns prices '(\"date\")) %s :rebalance 1)" % half).items.tolist()
        for mine, theirs in zip(held + daily, held_too + daily_too):
            self.assertAlmostEqual(mine, theirs)

    def test_every_n_days(self):
        half = "'((\"A\" . 0.5) (\"B\" . 0.5))"
        every_two = self.values("(backtest prices (fixed-weights-rule %s) :cost 0 :start-value 1 :every 2)" % half)
        # Bought on day 0, put back on day 2 (at 1.105, half each), then A falls from 121 to 100.
        self.assertAlmostEqual(every_two[3], 1.105 * (0.5 * 100 / 121 + 0.5))

    def test_costs_come_out_first(self):
        self.run_lisp("(define costly (backtest prices (fixed-weights-rule '((\"A\" . 1))) :cost 0.01))")
        days = "(backtest-result-days costly)"
        self.assertAlmostEqual(self.run_lisp('(vector-ref (table-column %s "cost") 0)' % days), 99.0)
        self.assertAlmostEqual(self.run_lisp('(vector-ref (table-column %s "value") 0)' % days), 9901.0)
        self.assertAlmostEqual(self.run_lisp('(vector-ref (table-column %s "weight A") 0)' % days), 1.0, places=3)

    def test_cash_earns_the_rate(self):
        stay_in_cash = self.values("(backtest prices (lambda (p) '()) :cash-rate 0.252)")
        self.assertAlmostEqual(stay_in_cash[3], 10000 * 1.001 ** 3)

    def test_the_rule_sees_only_the_days_so_far(self):
        self.run_lisp("""
            (define seen '())
            (backtest prices (lambda (p) (set! seen (cons (table-row-count p) seen)) #f))""")
        self.assertShows("(reverse seen)", "(1 2 3 4)")

    def test_moving_average_rule(self):
        self.run_lisp("(define trend (backtest prices (moving-average-rule \"A\" 2)))")
        self.assertShows('(vector-round (table-column (backtest-result-days trend) "weight A") 2)', "#(0.0 1.0 1.0 0.0)")
        self.assertShows('(vector-round (table-column (backtest-result-days trend) "value") 2)',
                         "#(10000.0 9995.0 10994.5 9081.82)")

    def test_summary(self):
        self.run_lisp("(define trend (backtest prices (moving-average-rule \"A\" 2)))")
        self.assertAlmostEqual(self.run_lisp('(hash-table-ref (backtest-summary trend) "worst-fall")'), 1 - 9081.8181818 / 10994.5,
                               places=6)
        self.assertAlmostEqual(self.run_lisp('(hash-table-ref (backtest-summary trend) "costs")'),
                               self.run_lisp('(vector-sum (table-column (backtest-result-days trend) "cost"))'))
        self.run_lisp("(show-backtest trend)")
        self.assertIn("10,000 became 9,082", self.printed())

    def test_a_short_position_and_borrowing(self):
        self.run_lisp("(define hedged (backtest prices (fixed-weights-rule '((\"A\" . 1.5) (\"B\" . -0.5))) :cost 0))")
        self.assertAlmostEqual(self.run_lisp('(vector-ref (table-column (backtest-result-days hedged) "cash") 0)'), 0)
        self.run_lisp("(define levered (backtest prices (fixed-weights-rule '((\"A\" . 1.5))) :cost 0))")
        self.assertAlmostEqual(self.run_lisp('(vector-ref (table-column (backtest-result-days levered) "cash") 0)'), -5000)
        self.assertAlmostEqual(self.values("(backtest prices (fixed-weights-rule '((\"A\" . 1.5))) :cost 0)")[1], 10000 * 1.15)

    def test_a_bad_weight(self):
        self.assertLispError("(backtest prices (lambda (p) '((\"C\" . 1))))", "each name one of the prices' columns")
        self.run_lisp('(define gappy (make-table "date" (vector (date 2026 1 2) (date 2026 1 5)) "A" (vector nan 1.0)))')
        self.assertLispError("(backtest gappy (fixed-weights-rule '((\"A\" . 1))))", "when it has no price")

    def test_prices_from_schwab(self):
        self.run_lisp("""
            (define (schwab-price-history creds symbol . options)
              (if (equal? symbol "SPY")
                  (make-table "date" (vector (date 2026 1 2) (date 2026 1 5) (date 2026 1 6)) "close" (vector 1.0 2.0 3.0))
                  (make-table "date" (vector (date 2026 1 5) (date 2026 1 6)) "close" (vector 20.0 30.0))))
            (define both (backtest-prices "creds.json" '("SPY" "TLT")))""")
        self.assertShows("both", '(("date" . #(2026-01-05 2026-01-06)) ("SPY" . #(2.0 3.0)) ("TLT" . #(20.0 30.0)))')
        self.run_lisp("(plot-backtests (backtest both (buy-and-hold-rule '((\"SPY\" . 1)))) :names '(\"spy\"))")


COVERED_CALL_PRICES = """
(define stock (make-table "date" (vector (date 2026 1 5) (date 2026 1 6) (date 2026 1 7) (date 2026 1 8) (date 2026 1 9)
                                         (date 2026 1 12) (date 2026 1 13) (date 2026 1 14))
                          "S" (vector 100.0 102.0 99.0 101.0 104.0 103.0 110.0 115.0)))
"""
CLOSES = [100.0, 102.0, 99.0, 101.0, 104.0, 103.0, 110.0, 115.0]


class TestCoveredCallBacktest(LispTestCase):
    """covered-call-backtest, worked out by hand: two days for the first volatility, a call sold every three days."""

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "backtest.lsp")' + COVERED_CALL_PRICES)
        self.run_lisp("(define calls (covered-call-backtest stock \"S\" :vol-days 2 :every 3 :cost 0 :rate 0 :price-cut 0.1))")

    def column(self, name):
        return self.run_lisp('(table-column (backtest-result-days calls) "%s")' % name).items.tolist()

    @staticmethod
    def realized_vol(upto, days):
        returns = [math.log(CLOSES[k + 1] / CLOSES[k]) for k in range(upto - days, upto)]
        mean = sum(returns) / len(returns)
        return math.sqrt(252 * sum((r - mean) ** 2 for r in returns) / (len(returns) - 1))

    @staticmethod
    def call(spot, strike, calendar_days, vol):
        return float(lisp_options.bsm_price("call", spot, strike, calendar_days / 365.0, 0, vol))

    def test_it_starts_after_the_days_for_the_volatility(self):
        self.assertShows('(vector-ref (table-column (backtest-result-days calls) "date") 0)', "2026-01-07")
        self.assertEqual(len(self.column("value")), 6)

    def test_the_first_sale(self):
        shares = 10000 / 99.0
        vol = self.realized_vol(2, 2)
        self.assertAlmostEqual(self.column("vol")[0], vol)
        self.assertAlmostEqual(self.column("strike")[0], 99 * 1.05)
        premium = shares * 0.9 * self.call(99, 99 * 1.05, 5, vol)           # expiring 2026-01-12, 5 days on
        self.assertAlmostEqual(self.column("premium")[0], premium)
        # Each day the value is the shares and the cash, less what the call is worth then.
        self.assertAlmostEqual(self.column("value")[1], shares * 101 + premium - shares * self.call(101, 99 * 1.05, 4, vol))

    def test_a_call_that_ends_in_the_money_is_paid_and_the_cash_buys_shares(self):
        shares = 10000 / 99.0
        first = shares * 0.9 * self.call(99, 99 * 1.05, 5, self.realized_vol(2, 2))
        self.assertEqual(self.column("payout")[3], 0)                             # 103 is below the strike, 103.95
        value = shares * 103 + first
        second_shares = value / 103
        vol = self.realized_vol(5, 2)
        second = second_shares * 0.9 * self.call(103, 103 * 1.05, 2, vol)
        self.assertAlmostEqual(self.column("premium")[3], second)
        # On the last day the second call expires at 115, above its strike of 108.15: the value is less what it pays.
        self.assertAlmostEqual(self.column("value")[5], second_shares * 115 + second - second_shares * (115 - 103 * 1.05))

    def test_far_out_calls_are_buying_and_holding(self):
        self.run_lisp("""
            (define far (covered-call-backtest stock "S" :vol-days 2 :every 3 :rate 0 :out-of-the-money 10))
            (define held (backtest (table-slice stock 2 8) (buy-and-hold-rule '(("S" . 1)))))""")
        far = self.run_lisp('(table-column (backtest-result-days far) "value")').items.tolist()
        held = self.run_lisp('(table-column (backtest-result-days held) "value")').items.tolist()
        for mine, theirs in zip(far, held):
            self.assertAlmostEqual(mine, theirs, places=3)           # the calls, 1000% up, are worth next to nothing

    def test_show_and_too_few_prices(self):
        self.run_lisp("(show-backtest calls)")
        self.assertIn("2026-01-07 to 2026-01-14", self.printed())
        self.assertLispError("(covered-call-backtest stock \"S\" :vol-days 8)", "only for the first volatility")
