"""Models: regression, linear programming, the solver, day counts and cash flows, and the
template and column-engine libraries.
support.py says how to run them."""

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_regression


class TestDayCounts(LispTestCase):
    """day-count and year-fraction under each basis (lisp_finance.py)."""

    def test_30_360(self):
        self.assertShows('(day-count (date 2024 1 31) (date 2024 3 1) "30/360")', "31")
        self.assertShows('(day-count (date 2024 1 31) (date 2024 3 31) "30/360")', "60")
        self.assertShows('(day-count (date 2024 1 29) (date 2024 3 31) "30/360")', "62")     # the 31st stays
        self.assertShows('(day-count (date 2024 1 29) (date 2024 3 31) "30E/360")', "61")    # ...but not in 30E
        self.assertShows('(year-fraction (date 2024 1 15) (date 2024 7 15) "30/360")', "0.5")

    def test_actual_bases(self):
        self.assertShows('(day-count (date 2024 1 1) (date 2024 7 1) "ACT/360")', "182")
        self.assertShows("(year-fraction (date 2024 1 1) (date 2024 7 1) 'act/360)", "0.5055555555555555")
        self.assertShows('(year-fraction (date 2024 1 1) (date 2025 1 1) "ACT/365")', "1.0027397260273974")
        self.assertShows('(year-fraction (date 2024 1 1) (date 2025 1 1) "ACT/ACT")', "1.0")
        self.assertAlmostEqual(self.run_lisp('(year-fraction (date 2023 7 1) (date 2024 7 1) "ACT/ACT")'),
                               184 / 365 + 182 / 366)

    def test_vectors_of_dates(self):
        self.assertShows('(day-count (date 2024 1 1) (vector (date 2024 2 1) (date 2024 3 1)) "30/360")', "#(30 60)")

    def test_an_unknown_basis(self):
        self.assertLispError('(year-fraction (date 2024 1 1) (date 2024 7 1) "bus/252")',
                             "year-fraction: unknown day count basis \"bus/252\" -- use one of 30/360, 30E/360, "
                             "ACT/360, ACT/365, ACT/ACT")


class TestCashFlowMath(LispTestCase):
    """npv, irr, xnpv, xirr, payment, present-value, yield, duration,
    modified-duration, convexity, and bond-cashflows (lisp_finance.py)."""

    def value(self, src):
        return self.run_lisp(src)

    def test_npv_counts_the_first_cash_flow_as_now(self):
        self.assertAlmostEqual(self.value("(npv 0.1 (list -100 60 60))"), -100 + 60 / 1.1 + 60 / 1.21)
        self.assertAlmostEqual(self.value("(npv 0.1 #(-100 60 60))"), -100 + 60 / 1.1 + 60 / 1.21)

    def test_irr(self):
        rate = self.value("(irr (list -100 60 60))")
        self.assertAlmostEqual(rate, 0.1306623862918975, places=10)
        self.assertAlmostEqual(self.value("(npv %r (list -100 60 60))" % rate), 0, places=8)

    def test_irr_of_a_long_monthly_series(self):
        # a 30-year loan of 300,000 at 6.5%: the monthly irr of its cash flows is 6.5% / 12
        rate = self.value("(irr (cons -300000 (loop repeat 360 collect (payment (/ 0.065 12) 360 300000))))")
        self.assertAlmostEqual(rate, 0.065 / 12, places=10)

    def test_irr_with_no_answer(self):
        self.assertLispError("(irr (list 100 60))", "irr: no rate from -99% to 1000% a period gives a value of 0")

    def test_irr_between_given_rates(self):
        # -100, 230, -132 has two irrs, 10% and 20%; without low and high, the one nearer 0
        self.assertAlmostEqual(self.value("(irr (list -100 230 -132))"), 0.1, places=10)
        self.assertAlmostEqual(self.value("(irr (list -100 230 -132) 0.15 0.5)"), 0.2, places=10)

    def test_xnpv_and_xirr_match_excel(self):
        self.run_lisp("""(define dates (list (date 2008 1 1) (date 2008 3 1) (date 2008 10 30)
                                                (date 2009 2 15) (date 2009 4 1)))
                         (define flows (list -10000 2750 4250 3250 2750))""")
        self.assertAlmostEqual(self.value("(xnpv 0.09 dates flows)"), 2086.6476020315, places=6)
        self.assertAlmostEqual(self.value("(xirr dates flows)"), 0.373362535, places=8)
        self.assertLispError("(xirr (list (date 2008 1 1)) flows)", "xirr: there are 1 dates but 5 cash flows")

    def test_payment(self):
        self.assertAlmostEqual(self.value("(payment (/ 0.065 12) 360 300000)"), 1896.2040704789, places=8)
        self.assertShows("(payment 0 12 1200)", "100.0")
        self.assertLispError("(payment 0.01 0 1000)", "the number of periods must be more than 0")

    def test_a_bond(self):
        self.run_lisp("(define flows (bond-cashflows 0.06 5 2))")
        self.assertShows("flows", "#(3.0 3.0 3.0 3.0 3.0 3.0 3.0 3.0 3.0 103.0)")
        price = self.value("(present-value 0.05 2 flows)")
        self.assertAlmostEqual(price, 104.3760319655, places=8)
        self.assertAlmostEqual(self.value("(bond-yield %r 2 flows)" % price), 0.05, places=10)
        self.assertAlmostEqual(self.value("(present-value 0.06 2 flows)"), 100, places=10)   # par, at the coupon

    def test_duration_and_convexity(self):
        self.run_lisp("(define flows (bond-cashflows 0.06 5 2))")
        # the same measures, straight from their definitions
        v = [1.025 ** -t for t in range(1, 11)]
        c = [3.0] * 9 + [103.0]
        price = sum(ci * vi for ci, vi in zip(c, v))
        macaulay = sum(t / 2 * ci * vi for t, ci, vi in zip(range(1, 11), c, v)) / price
        convexity = sum(t * (t + 1) * ci * vi for t, ci, vi in zip(range(1, 11), c, v)) / (price * 1.025 ** 2 * 4)
        self.assertAlmostEqual(self.value("(duration 0.05 2 flows)"), macaulay, places=10)
        self.assertAlmostEqual(self.value("(modified-duration 0.05 2 flows)"), macaulay / 1.025, places=10)
        self.assertAlmostEqual(self.value("(convexity 0.05 2 flows)"), convexity, places=10)

    def test_duration_predicts_a_small_price_change(self):
        self.run_lisp("(define flows (bond-cashflows 0.06 5 2))")
        p0 = self.value("(present-value 0.05 2 flows)")
        p1 = self.value("(present-value 0.0501 2 flows)")
        d = self.value("(modified-duration 0.05 2 flows)")
        cx = self.value("(convexity 0.05 2 flows)")
        self.assertAlmostEqual((p1 - p0) / p0, -d * 0.0001 + cx * 0.0001 ** 2 / 2, places=9)

    def test_bad_cash_flows(self):
        self.assertLispError("(npv 0.1 '())", "npv: there are no cash flows")
        self.assertLispError("(npv 0.1 (list 1 \"a\"))", 'npv: every cash flow must be a number, not "a"')
        self.assertLispError("(npv 0.1 (vector 1 nan))", "every cash flow must be a number, not nan")
        self.assertLispError("(bond-cashflows 0.05 1.3 2)", "whole number of periods")


class TestSolverLibrary(LispTestCase):
    """lib/solver.lsp: Ridders' method and Nelder-Mead."""

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "%s")' % os.path.join(LIB, "solver.lsp"))

    def test_ridders_finds_a_root(self):
        self.assertAlmostEqual(self.run_lisp("(ridders (lambda (x) (- (* x x) 2)) 0 2)"), 2 ** 0.5, places=10)
        self.assertLispError("(ridders (lambda (x) (+ (* x x) 1)) 0 2)", "no root is bracketed")

    def test_nelder_mead_finds_the_minimum_of_the_rosenbrock_function(self):
        self.run_lisp("""(define (rosenbrock p)
                           (let ((x (car p)) (y (car (cdr p))))
                             (+ (expt (- 1 x) 2) (* 100 (expt (- y (* x x)) 2)))))""")
        point, value = lisp_core.pairs_to_list(self.run_lisp("(nelder-mead rosenbrock (list -1.2 1.0))"))
        x, y = lisp_core.pairs_to_list(point)
        self.assertAlmostEqual(x, 1.0, places=6)
        self.assertAlmostEqual(y, 1.0, places=6)
        self.assertLess(value, 1e-12)

    def test_shrink_moves_every_vertex_halfway_to_the_best(self):
        # vertices are (value . point); the best one, first, stays
        self.assertShows("(nm--shrink (lambda (p) (+ (car p) (cadr p))) "
                         "(list (cons 0 (list 0 0)) (cons 2 (list 2 0)) (cons 4 (list 0 4))))",
                         "((0 0 0) (1.0 1.0 0.0) (2.0 0.0 2.0))")

    def test_nelder_mead_shrinks_when_contracting_does_not_help(self):
        # A staircase: flat steps make the contracted point no better than the worst one, so
        # Nelder-Mead has to shrink the simplex toward its best point to keep going down.
        self.run_lisp("""(define shrinks 0)
                         (define shrink-the-simplex nm--shrink)
                         (define (nm--shrink f simplex)
                           (set! shrinks (+ shrinks 1))
                           (shrink-the-simplex f simplex))""")
        point, value = lisp_core.pairs_to_list(
            self.run_lisp("(nelder-mead (lambda (p) (floor (* 10 (abs (car p))))) (list 3.0))"))
        self.assertEqual(value, 0)
        self.assertLess(abs(lisp_core.pairs_to_list(point)[0]), 0.1)
        self.assertGreater(self.run_lisp("shrinks"), 0)

    def test_implied_volatility_round_trip(self):
        self.run_lisp('(define price (bsm-price "call" 100 105 0.5 0.04 0.25))')
        self.assertAlmostEqual(self.run_lisp('(implied-vol price "call" 100 105 0.5 0.04)'), 0.25, places=8)


class TestRegression(LispTestCase):

    def test_linear_fit_recovers_an_exact_line(self):
        self.run_lisp("(define m (linear-regression #(1 2 3 4 5) #(3 5 7 9 11)))")   # y = 2x + 1
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 2.0)
        self.assertAlmostEqual(self.run_lisp("(model-intercept m)"), 1.0)
        self.assertAlmostEqual(self.run_lisp("(model-predict m 10)"), 21.0)
        self.assertShows("(model-kind m)", '"linear"')
        self.assertShows("(model? m)", "#t")

    def test_multiple_predictors(self):
        # y = 1 + 2*a + 3*b
        self.run_lisp("""
          (define a (vector 1 2 3 4 5 6))
          (define b (vector 2 1 4 3 6 5))
          (define y (vector-map (lambda (i) i) (vector 0 0 0 0 0 0)))
          (define ys (vectors-map (lambda (x1 x2 i) (+ 1 (* 2 x1) (* 3 x2))) (list a b)))
          (define m (linear-regression (list a b) ys))""")
        self.assertAlmostEqual(self.run_lisp("(model-intercept m)"), 1.0, places=3)
        c = self.run_lisp("(model-coefficients m)")
        self.assertAlmostEqual(float(c.items[0]), 2.0, places=3)
        self.assertAlmostEqual(float(c.items[1]), 3.0, places=3)
        self.assertAlmostEqual(self.run_lisp("(model-predict m (list 10 10))"), 51.0, places=2)

    def test_predicting_many_rows_at_once(self):
        # y = 1 + 2*a + 3*b
        self.run_lisp("""
          (define line (linear-regression #(1 2 3 4 5) #(3 5 7 9 11)))
          (define a #(1 2 3 4 5 6))
          (define b #(2 1 4 3 6 5))
          (define m (linear-regression (list a b) (+ 1 (* 2 a) (* 3 b))))""")
        self.assertEqual([round(v, 9) for v in self.run_lisp("(model-predict line #(10 20 30))").items], [21, 41, 61])
        for x in ("(list #(10 20) #(10 0))",                         # a vector for each predictor
                  '(list (cons "a" #(10 20)) (cons "b" #(10 0)))'):  # or (name . vector) pairs, as sqlite-query gives
            self.assertEqual([round(v, 9) for v in self.run_lisp("(model-predict m %s)" % x).items], [51, 41], x)
        # a number among the vectors is that predictor's value in every row
        self.assertEqual([round(v, 9) for v in self.run_lisp("(model-predict m (list #(10 20) 0))").items], [21, 41])
        self.assertEqual([round(v, 9) for v in self.run_lisp('(model-predict line (cons "x" #(1 2)))').items], [3, 5])
        self.assertShows("(model-predict line #())", "#()")

    def test_predicting_many_rows_gives_what_one_row_at_a_time_does(self):
        self.run_lisp("""
          (define x #(20 30 40 50 60 70 80 90))
          (define kind #("own" "rent" "own" "rent" "own" "rent" "own" "rent"))
          (define y #(9 15 33 38 52 58 74 77))
          (define spline (spline-lad (list (cons "income" x) (cons "kind" kind)) y (list 2 'categorical)))
          (define smooth (spline-regression (list x kind) y (list 3 'categorical) '() :smooth #t))
          (define logistic (logistic-regression x #(0 0 1 0 1 0 1 1) :ceiling 0.9))
          (define upper (quantile-regression x y 0.75))
          (define on-dates (linear-regression (vector (date 2024 1 1) (date 2024 2 1) (date 2024 3 1)) #(1 2 3)))""")
        for model, many, one_at_a_time in (
                ("spline", '(list #(25 45 85) #("rent" "own" "rent"))', ['(list 25 "rent")', '(list 45 "own")', '(list 85 "rent")']),
                ("smooth", '(list #(25 45 85) "own")', ['(list 25 "own")', '(list 45 "own")', '(list 85 "own")']),
                ("logistic", "#(25 45 85)", ["25", "45", "85"]),
                ("upper", "#(25 45 85)", ["25", "45", "85"]),
                ("on-dates", "(vector (date 2024 4 1) (date 2024 5 1))", ["(date 2024 4 1)", "(date 2024 5 1)"])):
            predictions = self.run_lisp("(model-predict %s %s)" % (model, many)).items.tolist()
            self.assertEqual(len(predictions), len(one_at_a_time))
            for prediction, x in zip(predictions, one_at_a_time):
                self.assertAlmostEqual(prediction, self.run_lisp("(model-predict %s %s)" % (model, x)), places=12)

    def test_predicting_many_rows_errors(self):
        self.run_lisp("""
          (define line (linear-regression #(1 2 3 4 5) #(3 5 7 9 11)))
          (define m (linear-regression (list #(1 2 3 4) #(1 3 2 5)) #(1 2 4 4)))
          (define spline (spline-regression (list (cons "income" #(20 30 40 50 60 70)) (cons "kind" #("own" "rent" "own" "rent" "own" "rent")))
                                            #(9 15 33 38 52 58) (list 1 'categorical)))""")
        self.assertLispError("(model-predict line (list #(1 2) #(3 4)))", "model-predict: model has 1 predictor(s), but 2 given")
        self.assertLispError("(model-predict m #(1 2))", "model-predict: model has 2 predictor(s), but 1 given")
        self.assertLispError("(model-predict m (list #(1 2) #(3 4 5)))",
                             "model-predict: the vectors must all be the same length, a value for each row, not of lengths 2, 3")
        self.assertLispError('(model-predict spline (list #(45 50) #("rent" "lease")))',
                             "kind value 'lease' was not one of the categories")

    def test_weights_of_zero_exclude_an_observation(self):
        # the outlier at x=5 is weighted out, so the line through the rest is exact
        self.run_lisp("""
          (define m (linear-regression #(1 2 3 4 5) #(3 5 7 9 500) #(1 1 1 1 0)))""")
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 2.0)
        self.assertAlmostEqual(self.run_lisp("(model-intercept m)"), 1.0)

    def test_mismatched_lengths_are_an_error(self):
        with self.assertRaises(lisp_core.LispError):
            self.run_lisp("(linear-regression #(1 2 3) #(1 2))")

    def test_constant_predictor_is_an_error(self):
        with self.assertRaises(lisp_core.LispError):
            self.run_lisp("(linear-regression #(2 2 2 2) #(1 2 3 4))")

    def test_logistic_fit_is_monotonic_and_bounded(self):
        self.run_lisp("(define m (logistic-regression #(1 2 3 4 5 6 7 8) #(0 0 0 1 0 1 1 1)))")
        self.assertShows("(model-kind m)", '"logistic"')
        lo = self.run_lisp("(model-predict m 1)")
        hi = self.run_lisp("(model-predict m 8)")
        self.assertTrue(0.0 < lo < hi < 1.0)

    def test_a_logistic_fit_whose_best_coefficient_is_infinite_stops_and_says_so(self):
        # x separates the 0s from the 1s perfectly: the steeper the curve, the likelier the data, without end
        self.run_lisp("(define m (logistic-regression #(1 2 3 4 5 6 7 8) #(0 0 0 0 1 1 1 1)))")
        self.assertIn("did NOT converge: a coefficient is growing without end", self.show("(model-report m)"))
        self.assertLess(self.run_lisp("(model-predict m 1)"), 0.01)
        self.assertGreater(self.run_lisp("(model-predict m 8)"), 0.99)

    def test_logistic_rejects_y_outside_zero_one(self):
        with self.assertRaises(lisp_core.LispError):
            self.run_lisp("(logistic-regression #(1 2 3 4) #(0 1 2 1))")

    def test_spline_fit_bends_where_a_line_cannot(self):
        # y = |x - 5| : a straight line fits this badly, a spline should not
        self.run_lisp("""
          (define xs (vector-iterate 0 11 (lambda (x) (+ x 1))))
          (define ys (vector-map (lambda (x) (abs (- x 5))) xs))
          (define line (linear-regression xs ys))
          (define spl (spline-regression xs ys (list 5)))""")
        line_err = abs(self.run_lisp("(model-predict line 0)") - 5)
        spline_err = abs(self.run_lisp("(model-predict spl 0)") - 5)
        self.assertLess(spline_err, line_err)
        self.assertLess(spline_err, 1e-3)
        self.assertShows("(model-kind spl)", '"spline"')

    def test_spline_models_refuse_flat_coefficient_accessors(self):
        self.run_lisp("(define spl (spline-regression (vector-iterate 0 11 (lambda (x) (+ x 1))) "
                      "(vector-map (lambda (x) (abs (- x 5))) (vector-iterate 0 11 (lambda (x) (+ x 1)))) (list 5)))")
        with self.assertRaises(lisp_core.LispError):
            self.run_lisp("(model-slope spl)")

    def test_model_report_and_evaluate_run(self):
        self.run_lisp("(define m (linear-regression #(1 2 3 4 5) #(3 5 7 9 11)))")
        self.assertIn("linear", self.show("(model-report m)").lower())
        self.run_lisp("(model-evaluate m #(6 7) #(13 15))")

    def test_standard_errors_and_p_values(self):
        # Checked against statsmodels: OLS of (10 20 29 41 51) on (1 2 3 4 5).
        self.run_lisp("(define m (linear-regression (vector 1 2 3 4 5) (vector 10 20 29 41 51)))")
        self.run_lisp("(define ct (model-coefficient-table m))")
        self.assertShows('(table-column ct "term")', '#("intercept" "x1")')
        std_errors = self.run_lisp('(table-column ct "std_error")').items.tolist()
        p_values = self.run_lisp('(table-column ct "p_value")').items.tolist()
        self.assertAlmostEqual(std_errors[0], 0.834666, places=5)
        self.assertAlmostEqual(std_errors[1], 0.251661, places=5)
        self.assertAlmostEqual(p_values[1] / 3.209778e-05, 1.0, places=5)     # statsmodels' value
        report = self.show("(model-report m)")
        self.assertIn("std error", report)
        self.assertIn("t value", report)

    def test_logistic_report_has_z_values_and_auc(self):
        self.run_lisp("(define m (logistic-regression #(1 2 3 4 5 6 7 8) #(0 0 1 0 0 1 1 1)))")
        self.assertIn("z value", self.show("(model-report m)"))
        self.assertIn("AUC", self.show("(model-report m)"))
        self.assertShows('(table-column-names (model-coefficient-table m))',
                         '("term" "coefficient" "std_error" "z_value" "p_value")')
        self.assertIn("AUC              = 0.875", self.show("(model-evaluate m #(1 2 3 4 5 6 7 8) #(0 0 1 0 0 1 1 1))"))

    def test_lift_table(self):
        self.run_lisp("(define m (logistic-regression #(1 2 3 4 5 6 7 8 9 10) #(0 0 1 0 0 1 0 1 1 1)))")
        self.run_lisp("(define lt (model-lift-table m #(1 2 3 4 5 6 7 8 9 10) #(0 0 1 0 0 1 0 1 1 1) 5))")
        self.assertShows('(table-column lt "rows")', "#(2 2 2 2 2)")
        self.assertShows('(table-column lt "mean_actual")', "#(1.0 0.5 0.5 0.5 0.0)")
        self.assertShows('(table-column lt "cumulative_share")', "#(0.4 0.6 0.8 1.0 1.0)")
        self.assertLispError("(model-lift-table m #(1 2) #(0 1) 5)", "bins must be")

    def test_spline_report_has_the_coefficient_table(self):
        self.run_lisp("(define spl (spline-regression (list (cons \"x\" (vector-range 11))) "
                      "(vector-map (lambda (x) (abs (- x 5))) (vector-range 11)) (list 5)))")
        self.assertIn("x (knot 5)", self.show("(model-report spl)"))
        self.assertShows('(table-column (model-coefficient-table spl) "term")', '#("intercept" "x" "x (knot 5)")')

    def test_suggest_knots_finds_where_the_curve_bends(self):
        # y = |x - 3| + |x - 7| bends at 3 and at 7, and is straight everywhere else
        self.run_lisp("""(define x (vector-iterate 0 21 (lambda (x) (+ x 0.5))))
                         (define y (vector-map (lambda (x) (+ (abs (- x 3)) (abs (- x 7)))) x))""")
        self.assertShows("(suggest-knots x y 1 2)", "(3.0 7.0)")
        self.assertShows("(suggest-knots x y 1 1)", "(3.0)")            # both bends are as sharp: the first wins
        self.assertShows("(suggest-knots x y 1 5)", "(3.0 7.0)")        # only two places bend at all
        self.assertShows("(suggest-knots x y 1 0)", "()")
        # A window 3 points wide spreads each bend over the points beside it, so the knots can land a
        # step early -- but they are still at least 3 points apart, one for each bend.
        self.assertShows("(suggest-knots x y 3 2)", "(2.5 6.5)")
        # the knots go straight to spline-regression, which then fits the curve exactly
        self.run_lisp("(define spl (spline-regression x y (suggest-knots x y 1 2)))")
        self.assertAlmostEqual(self.run_lisp("(model-predict spl 5)"), 4.0, places=4)

    def test_suggest_knots_averages_the_rows_at_each_x_and_needs_no_order(self):
        # each x twice, out of order, with y above and below the curve |x - 4| by the same amount
        self.run_lisp("""(define x #(8 0 1 2 3 4 5 6 7 8 7 6 5 4 3 2 1 0))
                         (define y (vector-map (lambda (x) (abs (- x 4))) x))
                         (define noise #(1 1 1 1 1 1 1 1 1 -1 -1 -1 -1 -1 -1 -1 -1 -1))""")
        self.assertShows("(suggest-knots x (+ y noise) 1 1)", "(4)")

    def test_suggest_knots_errors(self):
        self.assertLispError("(suggest-knots #(1 2 3) #(1 2) 1 1)", "the same length")
        self.assertLispError("(suggest-knots #(1 2 3) #(1 2 3) 0 1)", "window must be a positive integer")
        self.assertLispError("(suggest-knots #(1 2 3) #(1 2 3) 1 -1)", "n must not be negative")
        self.assertLispError("(suggest-knots #(1 1 2) #(1 2 3) 1 1)", "need at least 3 distinct x values")
        self.assertLispError("(suggest-knots (list 1 2 3) #(1 2 3) 1 1)", "x and y must be vectors")

    def test_train_test_split_helpers(self):
        self.assertShows("(vector-take #(1 2 3 4 5) 3)", "#(1 2 3)")
        self.assertShows("(vector-drop #(1 2 3 4 5) 3)", "#(4 5)")


class TestLadRegression(LispTestCase):
    """lad-regression: least absolute deviation, which a few outliers
    barely move."""

    def test_an_outlier_pulls_least_squares_but_not_lad(self):
        # y = 2x + 1, except at x = 10
        self.run_lisp("(define x #(1 2 3 4 5 6 7 8 9 10))"
                      "(define y #(3 5 7 9 11 13 15 17 19 100))"
                      "(define m (lad-regression x y))")
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 2.0)
        self.assertAlmostEqual(self.run_lisp("(model-intercept m)"), 1.0)
        self.assertGreater(self.run_lisp("(model-slope (linear-regression x y))"), 5)
        self.assertShows("(model-kind m)", '"lad"')
        self.assertShows("(model-residuals m x y)", "#(0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 79.0)")

    def test_the_fit_is_the_least_absolute_deviation_one(self):
        """Some best fit goes through p of the points, so the best of all the
        fits through p points is the answer: compare with that, for many
        small data sets, with ties, repeated x values, and weights."""
        import itertools
        import numpy as np
        import lisp_regression
        rng = np.random.default_rng(1)
        for trial in range(150):
            n, k = int(rng.integers(4, 15)), int(rng.integers(1, 3))
            columns = rng.normal(size=(k, n)) * 10
            if trial % 4 == 0:
                columns = np.round(columns / 5)                 # repeated x values
            X = np.column_stack([np.ones(n), columns.T])
            if np.linalg.matrix_rank(X) < k + 1 or np.any(columns.std(axis=1) == 0):
                continue
            y = X @ rng.normal(size=k + 1) + rng.standard_t(2, size=n)
            if trial % 3 == 0:
                y = np.round(y)                                 # ties
            w = rng.uniform(0.5, 3, n) if trial % 2 else np.ones(n)
            model = lisp_regression.fit_lad(columns.tolist(), y.tolist(), w.tolist())
            best = min(float((w * abs(y - X @ np.linalg.solve(X[list(rows)], y[list(rows)]))).sum())
                       for rows in itertools.combinations(range(n), k + 1)
                       if abs(np.linalg.det(X[list(rows)])) > 1e-9)
            with self.subTest(trial=trial):
                self.assertTrue(model.stats["converged"])
                self.assertAlmostEqual(model.stats["sum_abs_deviations"] / best, 1.0, places=9)

    def test_weights_count_rows_as_copies(self):
        self.run_lisp("(define x #(1 2 3 4 5 6))"
                      "(define y #(2 3 7 8 13 12))"
                      "(define weighted (lad-regression x y #(1 3 1 1 2 1)))"
                      "(define copied (lad-regression #(1 2 2 2 3 4 5 5 6) #(2 3 3 3 7 8 13 13 12)))")
        self.assertAlmostEqual(self.run_lisp("(model-slope weighted)"), self.run_lisp("(model-slope copied)"))
        self.assertAlmostEqual(self.run_lisp("(model-intercept weighted)"),
                               self.run_lisp("(model-intercept copied)"))
        # a weight of 0 leaves a row out
        self.run_lisp("(define m (lad-regression #(1 2 3 4 5) #(3 5 7 9 500) #(1 1 1 1 0)))")
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 2.0)

    def test_several_predictors(self):
        # y = 1 + 2a - 3b, but for one outlier
        self.run_lisp("(define a #(1 2 3 4 5 6 7 8))"
                      "(define b #(2 1 4 3 6 5 8 9))"
                      "(define y (+ 1 (* 2 a) (* -3 b)))"
                      "(vector-set! y 3 50)"
                      "(define m (lad-regression (list a b) y))")
        self.assertAlmostEqual(self.run_lisp("(model-intercept m)"), 1.0)
        c = self.run_lisp("(model-coefficients m)").items.tolist()
        self.assertAlmostEqual(c[0], 2.0)
        self.assertAlmostEqual(c[1], -3.0)
        self.assertAlmostEqual(self.run_lisp("(model-predict m (list 10 10))"), -9.0)

    def test_the_report_and_standard_errors_ignore_how_far_out_the_outlier_is(self):
        def report(outlier):
            return self.show('(model-report (lad-regression (list (cons "month" #(1 2 3 4 5 6 7 8 9 10))) '
                             '(cons "cpr" #(3 5.5 6.5 9 11 13.5 14.5 17 19 %s))))' % outlier)
        near, far = report(60), report(600)
        self.assertIn("Least absolute deviation model:  cpr = ", near)
        self.assertIn("month", near)
        self.assertIn("MAE              = ", near)
        self.assertIn("iterations       = ", near)
        std_error_lines = [line for line in near.splitlines() if line.startswith(("  intercept", "  month"))]
        self.assertEqual(std_error_lines,
                         [line for line in far.splitlines() if line.startswith(("  intercept", "  month"))])

    def test_standard_errors_are_undefined_for_an_exact_fit(self):
        self.run_lisp("(define m (lad-regression #(1 2 3) #(3 5 7)))")
        self.assertShows('(table-column (model-coefficient-table m) "std_error")', "#(nan nan)")
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 2.0)

    def test_errors(self):
        self.assertLispError("(lad-regression #(1) #(1))", "too few to fit 2 coefficients")
        self.assertLispError("(lad-regression #(1 2 3) #(1 2))", "must be the same length")
        self.assertLispError("(lad-regression #(2 2 2) #(1 2 3))", "no variation")
        self.assertLispError("(lad-regression #(1 2 3) #(1 2 3) #(1 -1 1))", "must not be negative")

    def test_model_residuals_works_for_every_kind_of_model(self):
        self.run_lisp("(define m (linear-regression #(1 2 3) #(1 3 2)))")
        self.assertShows("(model-residuals m #(1 2 3) #(1 3 2))", "#(-0.5 1.0 -0.5)")
        self.assertLispError("(model-residuals m (list #(1 2) #(3 4)) #(1 2))", "model has 1 predictor(s), but 2 given")


class TestQuantileRegression(LispTestCase):
    """quantile-regression and spline-quantile: the fit with a given share of the points below it, by
    lad-regression's algorithm, generalized."""

    def test_the_fit_is_the_best_of_all_the_fits_through_p_points(self):
        """As for LAD: some best fit goes through p of the points, so the best of all of those is the answer."""
        import lisp_regression
        rng = np.random.default_rng(2)
        for trial in range(120):
            quantile = (0.1, 0.25, 0.75, 0.9)[trial % 4]
            n, k = int(rng.integers(4, 13)), int(rng.integers(1, 3))
            columns = rng.normal(size=(k, n)) * 10
            X = np.column_stack([np.ones(n), columns.T])
            if np.linalg.matrix_rank(X) < k + 1:
                continue
            y = X @ rng.normal(size=k + 1) + rng.standard_t(2, size=n)
            w = rng.uniform(0.5, 3, n) if trial % 2 else np.ones(n)
            model = lisp_regression.fit_quantile(columns.tolist(), y.tolist(), quantile, w.tolist())

            def loss(residuals):
                return float((w * np.where(residuals >= 0, quantile * residuals, (quantile - 1) * residuals)).sum())

            best = min(loss(y - X @ np.linalg.solve(X[list(rows)], y[list(rows)]))
                       for rows in itertools.combinations(range(n), k + 1)
                       if abs(np.linalg.det(X[list(rows)])) > 1e-9)
            with self.subTest(trial=trial, quantile=quantile):
                self.assertTrue(model.stats["converged"])
                self.assertAlmostEqual(model.stats["loss"] / best, 1.0, places=9)

    def test_about_the_quantile_s_share_of_the_points_is_below_the_fit(self):
        # with n points, those below the fit are at most quantile * n, and those below or on it at least that
        rng = np.random.default_rng(4)
        x = rng.uniform(0, 10, 300)
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
        self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(1 + 2 * x + rng.standard_t(3, size=300))
        for quantile in (0.1, 0.5, 0.9):
            self.run_lisp("(define m (quantile-regression x y %s))" % quantile)
            below, on, above = self.run_lisp("m").stats["below_on_above"]
            self.assertLessEqual(below, quantile * 300)
            self.assertGreaterEqual(below + on, quantile * 300)
            self.assertIn("%d below the fit, %d on it, %d above it" % (below, on, above), self.show("(model-report m)"))

    def test_the_lines_above_and_below_and_the_median_is_lad(self):
        # y = x/2, plus noise spread evenly from -10 to 10: the 90th percentile is 8 above the line, the 10th 8 below
        rng = np.random.default_rng(3)
        x = np.arange(400.0)
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
        self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(x / 2 + rng.uniform(-10, 10, 400))
        self.assertAlmostEqual(self.run_lisp("(model-intercept (quantile-regression x y 0.9))"), 8, delta=1.5)
        self.assertAlmostEqual(self.run_lisp("(model-intercept (quantile-regression x y 0.1))"), -8, delta=1.5)
        self.assertAlmostEqual(self.run_lisp("(model-slope (quantile-regression x y 0.9))"), 0.5, delta=0.01)
        self.assertEqual(self.show("(model-coefficients (quantile-regression x y 0.5))"),
                         self.show("(model-coefficients (lad-regression x y))"))
        self.assertShows("(model-kind (quantile-regression x y 0.9))", '"quantile"')
        self.assertIn("Quantile regression model, for the 0.9 quantile:  y = ",
                      self.show("(model-report (quantile-regression x y 0.9))"))

    def test_standard_errors_ignore_how_far_out_an_outlier_is(self):
        rng = np.random.default_rng(6)
        x = np.arange(40.0)
        y = 1 + 2 * x + rng.normal(size=40)
        for far in (200.0, 6000.0):                     # far above the line (where it's 75), and farther
            y[37] = far
            self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
            self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(y)
            errors = list(self.run_lisp(
                '(table-column (model-coefficient-table (quantile-regression x y 0.75)) "std_error")').items)
            if far == 200.0:
                near = errors
        np.testing.assert_allclose(errors, near, rtol=1e-12)

    def test_spline_quantile_is_quantile_regression_on_the_hinges(self):
        self.run_lisp("""
          (random-seed 5)
          (define x (vector-range 60))
          (define y (+ (vector-map (lambda (v) (abs (- v 30))) x)
                       (list->vector (map (lambda (i) (* 6 (- (random-float) 0.5))) (iota 60)))))
          (define hinge (vector-map (lambda (v) (max 0 (- v 30))) x))
          (define spline (spline-quantile x y 0.8 (list 30)))
          (define by-hand (quantile-regression (list x hinge) y 0.8))""")
        for v in (0, 15, 30, 45, 59):
            self.assertAlmostEqual(self.run_lisp("(model-predict spline %d)" % v),
                                   self.run_lisp("(model-predict by-hand (list %d %d))" % (v, max(0, v - 30))),
                                   places=9)
        self.assertShows("(model-kind spline)", '"spline-quantile"')
        self.assertIn("Piecewise-linear spline model, fit to the 0.8 quantile, predicting y:",
                      self.show("(model-report spline)"))

    def test_what_it_won_t_take(self):
        for quantile in ("0", "1", "1.5", '"0.9"', "'median"):
            self.assertLispError("(quantile-regression #(1 2 3 4) #(1 3 2 4) %s)" % quantile,
                                 "the quantile must be a number between 0 and 1")
        self.assertLispError("(spline-quantile #(1 2 3 4) #(1 3 2 4) 2)", "spline-quantile: the quantile must be")


class TestSmoothSplines(LispTestCase):
    """:smooth #t on the spline functions: a restricted cubic spline, smooth through its knots and
    straight beyond the first and last."""

    SETUP = """(define x (- (/ (vector-range 41) 8.0) 2))
               (define y (vector-map (lambda (v) (+ 0.03 (/ 0.45 (+ 1 (exp (* -3 (- v 1))))))) x))
               (define smooth (spline-regression x y (list -1 0 1 2) :smooth #t))
               (define straight (spline-regression x y (list -1 0 1 2)))
            """

    def predict(self, model, v):
        return self.run_lisp("(model-predict %s %r)" % (model, v))

    def slopes_at(self, model, v, h=1e-4):
        """The model's slope just left of v and just right of it."""
        return ((self.predict(model, v) - self.predict(model, v - h)) / h,
                (self.predict(model, v + h) - self.predict(model, v)) / h)

    def test_the_terms_are_the_restricted_cubic_spline_s(self):
        import lisp_regression
        knots = [-1.0, 0.0, 1.0, 2.0]

        def plus(u):
            return max(u, 0.0) ** 3

        for v in (-3, -0.5, 0.25, 1.5, 2.5, 7):
            expected = [(plus(v - t) - plus(v - 1) * (2 - t) / (2 - 1) + plus(v - 2) * (1 - t) / (2 - 1)) / 3 ** 2
                        for t in (-1.0, 0.0)]
            self.assertTrue(np.allclose(lisp_regression.restricted_cubic_terms(v, knots), expected), msg=v)

    def test_it_is_smooth_at_the_knots_where_the_straight_pieces_have_corners(self):
        self.run_lisp(self.SETUP)
        for knot in (-1, 0, 1, 2):
            left, right = self.slopes_at("smooth", knot)
            self.assertAlmostEqual(left, right, delta=1e-3, msg=knot)
        corners = [abs(left - right) for left, right in (self.slopes_at("straight", knot) for knot in (-1, 0, 1, 2))]
        self.assertGreater(max(corners), 0.05)

    def test_it_is_a_straight_line_beyond_the_first_and_last_knots(self):
        self.run_lisp(self.SETUP)
        for a, b, c in ((-6, -4, -2), (3, 5, 7)):
            ya, yb, yc = (self.predict("smooth", v) for v in (a, b, c))
            self.assertAlmostEqual(yb - ya, yc - yb, places=9)                 # equal steps: a straight line
        left, right = self.slopes_at("smooth", 1.5)
        self.assertAlmostEqual(left, right, delta=1e-3)
        self.assertNotAlmostEqual(self.predict("smooth", 1) - self.predict("smooth", 0),
                                  self.predict("smooth", 2) - self.predict("smooth", 1), places=3)   # (curved between)

    def test_it_is_the_fit_on_the_curved_terms_for_every_kind(self):
        import lisp_regression
        self.run_lisp(self.SETUP)
        x = np.array(self.run_lisp("x").items, dtype=np.float64)
        terms = np.array([lisp_regression.restricted_cubic_terms(v, [-1.0, 0.0, 1.0, 2.0]) for v in x])
        self.env[lisp_core.Symbol("curve1")] = lisp_vector_math.to_vector(terms[:, 0])
        self.env[lisp_core.Symbol("curve2")] = lisp_vector_math.to_vector(terms[:, 1])
        for spline, by_hand in (("(spline-regression x y (list -1 0 1 2) :smooth #t)", "(linear-regression (list x curve1 curve2) y)"),
                                ("(spline-lad x y (list -1 0 1 2) '() :smooth #t)", "(lad-regression (list x curve1 curve2) y)"),
                                ("(spline-quantile x y 0.8 (list -1 0 1 2) :smooth #t)",
                                 "(quantile-regression (list x curve1 curve2) y 0.8)"),
                                ("(spline-logistic x y (list -1 0 1 2) :floor 0.03 :ceiling 0.48 :smooth #t)",
                                 "(logistic-regression (list x curve1 curve2) y :floor 0.03 :ceiling 0.48)")):
            self.run_lisp("(define spline %s) (define by-hand %s)" % (spline, by_hand))
            for i in (0, 13, 26, 40):
                v, t1, t2 = float(x[i]), float(terms[i, 0]), float(terms[i, 1])
                self.assertAlmostEqual(self.run_lisp("(model-predict spline %r)" % v),       # (the hand-made columns
                                       self.run_lisp("(model-predict by-hand (list %r %r %r))" % (v, t1, t2)),
                                       places=5, msg=spline)                                # are stored as float32)

    def test_the_report_and_what_it_won_t_take(self):
        self.run_lisp(self.SETUP)
        report = self.show("(model-report smooth)")
        self.assertIn("Smooth (restricted cubic) spline model, predicting y:", report)
        self.assertIn("x1: knots -1, 0, 1, 2, smooth", report)
        self.assertShows('(table-column (model-coefficient-table smooth) "term")',
                         '#("intercept" "x1" "x1 (curve at knot -1)" "x1 (curve at knot 0)")')
        self.assertLispError("(spline-regression x y (list 0 1) :smooth #t)",
                             "a smooth spline needs at least 3 knots, and x1 has 2")
        self.assertShows("(model-kind (spline-regression x y 0 :smooth #t))", '"spline"')    # no knots: a straight line
        self.assertLispError("(spline-regression x y 3 '() :curvy #t)", ":curvy")


class TestFittingTheFloorAndCeiling(LispTestCase):
    """:floor 'fit and :ceiling 'fit: the floor and ceiling of a logistic model of a probability, fit to
    the data."""

    def loans(self, n=5000, floor=0.03, ceiling=0.48):
        """n made-up loans, each prepaid (1) or not (0), with a chance from floor to ceiling."""
        rng = np.random.default_rng(1)
        x = rng.uniform(-2, 3, n)
        chance = floor + (ceiling - floor) / (1 + np.exp(-3 * (x - 1)))
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
        self.env[lisp_core.Symbol("prepaid")] = lisp_vector_math.to_vector((rng.uniform(size=n) < chance) * 1.0)

    def test_both_fitted_find_the_chance_s_floor_and_ceiling(self):
        self.loans()
        model = self.run_lisp("(define m (logistic-regression x prepaid :floor 'fit :ceiling 'fit)) m")
        self.assertAlmostEqual(model.floor, 0.03, delta=0.015)
        self.assertAlmostEqual(model.ceiling, 0.48, delta=0.04)
        low, high = model.stats["fitted"]["floor"]
        self.assertTrue(low <= 0.03 <= high)
        low, high = model.stats["fitted"]["ceiling"]
        self.assertTrue(low <= 0.48 <= high)
        report = self.show("(model-report m)")
        self.assertRegex(report, r"floor            = 0\.0\d+  \(fitted; its 95% range is 0\.0\d* to 0\.0\d*\)")
        self.assertRegex(report, r"ceiling          = 0\.4\d*  \(fitted; its 95% range is ")
        # it's the most likely of the floors and ceilings near it
        best = model.stats["log_likelihood"]
        for floor, ceiling in ((model.floor + 0.004, model.ceiling), (model.floor, model.ceiling - 0.004),
                               (model.floor - 0.004, model.ceiling + 0.004)):
            other = self.run_lisp("(logistic-regression x prepaid :floor %r :ceiling %r)" % (floor, ceiling))
            self.assertLessEqual(other.stats["log_likelihood"], best + 1e-9)

    def test_shares_on_the_curve_give_its_floor_and_ceiling(self):
        self.run_lisp("""(define x (- (/ (vector-range 41) 8.0) 2))
                         (define y (vector-map (lambda (v) (+ 0.03 (/ 0.45 (+ 1 (exp (* -3 (- v 1))))))) x))
                         (define m (logistic-regression x y :floor 'fit :ceiling 'fit))""")
        self.assertAlmostEqual(self.run_lisp("(model-floor m)"), 0.03, delta=0.003)
        self.assertAlmostEqual(self.run_lisp("(model-ceiling m)"), 0.48, delta=0.003)
        self.assertEqual(self.run_lisp("(model-ceiling (spline-logistic x y 3 :ceiling 0.5))"), 0.5)
        self.assertEqual(self.run_lisp("(model-floor (logistic-regression x y))"), 0.0)
        self.assertLispError("(model-floor (linear-regression x y))", "only a logistic or spline-logistic model has a floor")

    def test_with_no_ceiling_in_the_data_it_goes_to_1(self):
        self.loans(floor=0.0, ceiling=1.0)
        model = self.run_lisp("(logistic-regression x prepaid :floor 'fit :ceiling 'fit)")
        self.assertGreaterEqual(model.ceiling, 0.95)
        self.assertEqual(model.stats["fitted"]["ceiling"][1], 1.0)             # it could be 1
        self.assertLessEqual(model.floor, 0.02)

    def test_one_fitted_and_the_other_given(self):
        self.loans()
        model = self.run_lisp("(define m (logistic-regression x prepaid :floor 0.03 :ceiling 'fit)) m")
        self.assertEqual(model.floor, 0.03)
        self.assertAlmostEqual(model.ceiling, 0.48, delta=0.04)
        self.assertEqual(list(model.stats["fitted"]), ["ceiling"])
        self.assertIn("  floor            = 0.03\n", self.show("(model-report m)"))
        # a spline can level off by itself, at its knots, so its ceiling is only loosely set by the data
        spline = self.run_lisp("(spline-logistic x prepaid 3 :floor 0.03 :ceiling 'fit)")
        low, high = spline.inner_model.stats["fitted"]["ceiling"]
        self.assertTrue(low <= spline.inner_model.ceiling <= high)
        self.assertGreater(high - low, model.stats["fitted"]["ceiling"][1] - model.stats["fitted"]["ceiling"][0])

    def test_what_it_won_t_take(self):
        self.loans(n=200)
        self.assertLispError("(logistic-regression x prepaid :ceiling 'guess)", ":ceiling must be a number, or 'fit")
        self.assertLispError("(logistic-regression x (* 2 prepaid) :ceiling 'fit)",
                             "fitting a floor or ceiling is for a probability: every y must be between 0 and 1")
        self.assertLispError("(logistic-regression x prepaid :floor 'fit :ceiling 5)",
                             "to fit the floor or ceiling, the other must be between 0 and 1")


class TestCrossValidate(LispTestCase):
    """cross-validate: each fold's rows predicted by a model fit to the other rows."""

    def noisy_line(self, n=60):
        rng = np.random.default_rng(7)
        x = np.arange(float(n))
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
        self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(x / 2 + rng.uniform(-10, 10, n))

    def test_each_row_is_predicted_by_a_model_fit_without_it(self):
        import random
        import lisp_regression
        self.noisy_line()
        table = dict(lisp_tables.table_columns(self.run_lisp(
            "(cross-validate (lambda (x y) (linear-regression x y)) x y :folds 4 :seed 3)"), "t"))
        self.assertEqual([str(f) for f in table["fold"].items], ["1", "2", "3", "4", "all"])
        self.assertEqual([int(r) for r in table["rows"].items], [15, 15, 15, 15, 60])
        # the same, by hand: the rows shuffled by the seed and dealt into 4 folds
        x = np.array(self.run_lisp("x").items, dtype=np.float64)
        y = np.array(self.run_lisp("y").items, dtype=np.float64)
        order = list(range(60))
        random.Random(3).shuffle(order)
        fold_of = np.empty(60, dtype=int)
        for position, row in enumerate(order):
            fold_of[row] = position % 4
        predictions = np.empty(60)
        for fold in range(4):
            kept, held = fold_of != fold, fold_of == fold
            model = lisp_regression.fit_linear([x[kept].tolist()], y[kept].tolist())
            predictions[held] = model.intercept + model.coefficients[0] * x[held]
        for fold in range(4):
            held = fold_of == fold
            self.assertAlmostEqual(float(table["rmse"].items[fold]),
                                   math.sqrt(np.mean((y[held] - predictions[held]) ** 2)), places=4)
        self.assertAlmostEqual(float(table["mae"].items[4]), np.mean(np.abs(y - predictions)), places=4)

    def test_a_model_that_bends_to_every_point_predicts_new_ones_worse(self):
        self.noisy_line()
        self.run_lisp("""(define (all-of table name) (vector-ref (table-column table name) (- (table-row-count table) 1)))
                         (define line (cross-validate (lambda (x y) (linear-regression x y)) x y))
                         (define wiggly (cross-validate (lambda (x y) (spline-regression x y 15)) x y))""")
        in_sample = [float(np.sqrt(np.mean(np.array(self.run_lisp("(model-residuals %s x y)" % m).items) ** 2)))
                     for m in ("(linear-regression x y)", "(spline-regression x y 15)")]
        self.assertLess(in_sample[1], in_sample[0])                      # it fits its own data better
        self.assertGreater(self.run_lisp('(all-of wiggly "rmse")'), self.run_lisp('(all-of line "rmse")'))   # but not new data

    def test_the_measures_for_probabilities_and_quantiles(self):
        self.noisy_line()
        self.run_lisp("(define share (/ x 60.0))")
        names = lambda src: [str(n) for n in lisp_core.pairs_to_list(self.run_lisp("(table-column-names %s)" % src))]
        self.assertEqual(names("(cross-validate (lambda (x y) (logistic-regression x y)) x share)"),
                         ["fold", "rows", "rmse", "mae", "log-loss"])
        self.assertEqual(names("(cross-validate (lambda (x y) (spline-quantile x y 0.9 2)) x y)"),
                         ["fold", "rows", "rmse", "mae", "quantile-loss"])
        self.assertEqual(names("(cross-validate (lambda (x y) (logistic-regression x y :floor 0 :ceiling 60)) x y)"),
                         ["fold", "rows", "rmse", "mae"])                 # (a number, not a probability)

    def test_names_and_categories_go_through_and_mistakes(self):
        self.run_lisp("""(define x (list (cons "income" (vector-range 40))))
                         (define y (cons "spend" (+ 3 (* 0.5 (vector-range 40)))))
                         (define names '())
                         (define (fit x y) (let ((m (linear-regression x y)))
                                             (set! names (cons (car (car x)) names)) m))""")
        self.run_lisp("(cross-validate fit x y :folds 2)")
        self.assertShows("names", '("income" "income")')           # each fold's x keeps its names
        self.run_lisp("""(define both (list (cons "income" (vector-range 40))
                                            (cons "kind" (list->vector (map (lambda (i) (if (even? i) "own" "rent"))
                                                                            (iota 40))))))""")
        self.run_lisp("(cross-validate (lambda (x y) (spline-regression x y (list 0 'categorical))) both y :folds 4)")
        self.assertLispError("(cross-validate fit x y :folds 1)",
                             ":folds must be a whole number from 2 to the number of rows (40)")
        self.assertLispError("(cross-validate (lambda (x y) 5) x y)", "the fitting procedure must return a model, not 5")
        self.run_lisp("""(define rare (list (cons "kind" (list->vector (map (lambda (i) (if (= i 0) "lease" "own"))
                                                                           (iota 10))))))
                         (define y10 (vector-range 10))""")
        # a category one fold has and the others don't: the model fit without it can't predict it
        self.assertLispError("(cross-validate (lambda (x y) (spline-regression x y 'categorical)) rare y10 :folds 10)",
                             "cross-validate: fold")


class TestCrossValidateGroupsAndTimes(LispTestCase):
    """cross-validate's :groups -- a group's rows all in one fold -- and :times -- a fit to the earlier
    rows, predicting the latest times'."""

    def test_each_group_is_held_out_whole_and_the_folds_are_about_the_same_size(self):
        # 23 loans with from 1 to 30 months each; x is the row number, so the fit can record which rows it got
        rng = np.random.default_rng(8)
        sizes = rng.integers(1, 31, 23)
        loan = np.repeat(np.arange(23), sizes)
        n = len(loan)
        self.env[lisp_core.Symbol("loan")] = lisp_core.LispVector(["loan %d" % i for i in loan])
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(np.arange(float(n)))
        self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(rng.normal(size=n))
        self.run_lisp("""(define fit-to '())
                         (define (fit x y) (set! fit-to (cons x fit-to)) (linear-regression x y))
                         (define t (cross-validate fit x y :groups loan :folds 4))""")
        table = dict(lisp_tables.table_columns(self.run_lisp("t"), "t"))
        self.assertEqual(list(table), ["fold", "rows", "groups", "rmse", "mae"])
        rows = [int(r) for r in table["rows"].items]
        self.assertEqual(rows[-1], n)
        self.assertEqual(sum(rows[:-1]), n)
        self.assertLessEqual(max(rows[:-1]) - min(rows[:-1]), sizes.max())
        self.assertEqual(int(table["groups"].items[-1]), 23)
        held_out_groups = []
        for kept in lisp_core.pairs_to_list(self.run_lisp("fit-to")):
            held_out = sorted(set(range(n)) - set(int(v) for v in kept.items))
            groups = set(loan[held_out])
            held_out_groups.append(groups)
            self.assertEqual(sorted(held_out), sorted(np.flatnonzero(np.isin(loan, list(groups)))))   # whole groups
        self.assertEqual(sorted(len(g) for g in held_out_groups), sorted(int(g) for g in table["groups"].items[:-1]))
        self.assertEqual(set().union(*held_out_groups), set(range(23)))

    def test_with_every_row_its_own_group_it_is_as_without_groups(self):
        rng = np.random.default_rng(9)
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(rng.normal(size=50))
        self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(rng.normal(size=50))
        plain = dict(lisp_tables.table_columns(self.run_lisp(
            "(cross-validate (lambda (x y) (linear-regression x y)) x y :seed 4)"), "t"))
        grouped = dict(lisp_tables.table_columns(self.run_lisp(
            "(cross-validate (lambda (x y) (linear-regression x y)) x y :seed 4 :groups (vector-range 50))"), "t"))
        for name in ("rows", "rmse", "mae"):
            self.assertEqual(list(plain[name].items), list(grouped[name].items))

    def test_grouped_cross_validation_shows_what_row_by_row_hides(self):
        """40 loans of 24 months: a loan's speed is twice its coupon, plus the loan's own habit, plus noise. A
        spline with 20 knots in the coupon can learn each loan's habit from its other months -- row by row,
        that looks like a better model than the line; with each loan's months kept together, it isn't."""
        rng = np.random.default_rng(4)
        loan = np.repeat(np.arange(40), 24)
        coupon = rng.uniform(3, 7, 40)[loan]
        speed = 2 * coupon + rng.uniform(-3, 3, 40)[loan] + rng.uniform(-2, 2, len(loan))
        self.env[lisp_core.Symbol("loan")] = lisp_vector_math.to_vector(loan)
        self.env[lisp_core.Symbol("coupon")] = lisp_vector_math.to_vector(coupon)
        self.env[lisp_core.Symbol("speed")] = lisp_vector_math.to_vector(speed)
        self.run_lisp("""(define (overall table) (vector-ref (table-column table "rmse") (- (table-row-count table) 1)))
                         (define (line x y) (linear-regression x y))
                         (define (wiggly x y) (spline-regression x y 20))""")
        self.assertLess(self.run_lisp("(overall (cross-validate wiggly coupon speed))"),
                        self.run_lisp("(overall (cross-validate line coupon speed))"))
        self.assertGreater(self.run_lisp("(overall (cross-validate wiggly coupon speed :groups loan))"),
                           self.run_lisp("(overall (cross-validate line coupon speed :groups loan))"))

    def test_the_latest_times_are_predicted_by_a_fit_to_the_earlier_ones(self):
        import lisp_regression
        rng = np.random.default_rng(10)
        month = np.tile([202410, 202411, 202412, 202501, 202502, 202503], 15)
        x = rng.normal(size=90)
        y = 1 + x + (month > 202500) + rng.normal(size=90)          # the model changes in 2025
        self.env[lisp_core.Symbol("month")] = lisp_vector_math.to_vector(month)
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
        self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(y)
        table = dict(lisp_tables.table_columns(self.run_lisp(
            "(cross-validate (lambda (x y) (linear-regression x y)) x y :times month :last 2)"), "t"))
        self.assertEqual(list(table), ["time", "rows", "rmse", "mae"])
        self.assertEqual([str(t) for t in table["time"].items], ["202502", "202503", "all"])
        self.assertEqual([int(r) for r in table["rows"].items], [15, 15, 30])
        x32, y32 = np.array(self.run_lisp("x").items, dtype=np.float64), np.array(self.run_lisp("y").items, dtype=np.float64)
        earlier = month < 202502
        model = lisp_regression.fit_linear([x32[earlier].tolist()], y32[earlier].tolist())
        for i, m in enumerate((202502, 202503)):
            error = y32[month == m] - (model.intercept + model.coefficients[0] * x32[month == m])
            self.assertAlmostEqual(float(table["rmse"].items[i]), math.sqrt(np.mean(error ** 2)), places=4)
        # with :last 1 (the default), only March; strings and dates work as months do
        self.assertShows("""(table-column (cross-validate (lambda (x y) (linear-regression x y)) x y
                                            :times (map (lambda (m) (format "{}" m)) (vector->list month))) "time")""",
                         '#("202503" "all")')
        self.assertShows("""(table-column (cross-validate (lambda (x y) (linear-regression x y)) x y
                                            :times (vector-map (lambda (m) (date (floor (/ m 100)) (mod m 100) 1)) month)
                                            :last 3) "rows")""", "#(15 15 15 45)")

    def test_mistakes(self):
        self.run_lisp("""(define x (vector-range 12)) (define y (* 2 x))
                         (define (fit x y) (linear-regression x y))
                         (define loan #(1 1 1 2 2 2 3 3 3 4 4 4))""")
        self.assertLispError("(cross-validate fit x y :groups loan)",
                             ":folds must be a whole number from 2 to the number of groups (4), not 5")
        self.assertLispError("(cross-validate fit x y :groups #(1 2 3))", ":groups must have a value for each row (12), not 3")
        self.assertLispError("(cross-validate fit x y :groups 7)", ":groups must be a vector or a list")
        self.assertLispError("(cross-validate fit x y :groups (list 1 2 3 4 5 6 7 8 9 10 11 '()))",
                             "each of the :groups must be a number, a string, or a date, not ()")
        self.assertLispError("(cross-validate fit x y :times loan :folds 3)", ":folds is for dealing rows into folds")
        self.assertLispError("(cross-validate fit x y :times loan :groups loan)", ":groups is for dealing rows into folds")
        self.assertLispError("(cross-validate fit x y :last 2)", ":last goes with :times")
        self.assertLispError("(cross-validate fit x y :times loan :last 4)",
                             ":last must be a whole number from 1 to one less than the number of times (4), not 4")
        self.assertLispError('(cross-validate fit x y :times (list 1 1 1 2 2 2 3 3 3 "4" "4" "4"))',
                             "the :times must be all numbers, all strings, or all dates, not a mix")
        self.assertLispError("(cross-validate (lambda (x y) (spline-regression x y 'categorical)) x y :times loan)",
                             "cross-validate: the fit to the rows before 4: ")


class TestClusteredStandardErrors(LispTestCase):
    """:groups on the fitting functions: standard errors that allow for rows in the same group being alike,
    checked against the sandwich formula worked out here, on the original scale."""

    def grouped_data(self):
        """18 groups of from 2 to 9 rows, with weights; x and the noise each have a part shared by a group."""
        rng = np.random.default_rng(11)
        groups = np.repeat(np.arange(18), rng.integers(2, 10, 18))
        n = len(groups)
        x = rng.normal(size=18)[groups] + rng.normal(size=n)
        z = rng.normal(size=n)
        noise = rng.normal(size=18)[groups] + rng.normal(size=n)
        w = rng.uniform(0.5, 2, n)
        return groups, n, x, z, noise, w

    def sandwich(self, X, scores, groups, bread):
        G = groups.max() + 1
        sums = np.zeros((G, X.shape[1]))
        np.add.at(sums, groups, scores)
        return G / (G - 1) * bread @ (sums.T @ sums) @ bread

    def test_least_squares(self):
        import lisp_regression
        groups, n, x, z, noise, w = self.grouped_data()
        y = 1 + 2 * x - z + noise
        model = lisp_regression.fit_linear([x.tolist(), z.tolist()], y.tolist(), w.tolist(), lisp_regression.AlikeRows(groups))
        plain = lisp_regression.fit_linear([x.tolist(), z.tolist()], y.tolist(), w.tolist())
        self.assertEqual(model.coefficients, plain.coefficients)          # it doesn't change the fit
        X = np.column_stack([np.ones(n), x, z])
        residuals = y - X @ np.array([model.intercept] + model.coefficients)
        covariance = self.sandwich(X, X * (w * residuals)[:, None], groups, np.linalg.inv((X.T * w) @ X))
        np.testing.assert_allclose(model.stats["std_errors"], np.sqrt(np.diag(covariance) * (n - 1) / (n - 3)),
                                   rtol=1e-6)
        self.assertEqual((model.stats["groups"], model.stats["degrees_of_freedom"]), (18, 17))

    def test_logistic_with_and_without_a_floor_and_ceiling(self):
        import lisp_regression
        groups, n, x, z, noise, w = self.grouped_data()
        y = (noise + x > 0.3).astype(float)
        X = np.column_stack([np.ones(n), x, z])
        for floor, ceiling in ((0.0, 1.0), (0.05, 0.9)):
            model = lisp_regression.fit_logistic([x.tolist(), z.tolist()], y.tolist(), w.tolist(), floor, ceiling,
                                                 lisp_regression.AlikeRows(groups))
            s = 1 / (1 + np.exp(-(X @ np.array([model.intercept] + model.coefficients))))
            p = floor + (ceiling - floor) * s
            dp_dz = (ceiling - floor) * s * (1 - s)
            relative_w = w * n / w.sum()
            information = (X.T * (relative_w * dp_dz ** 2 / (p * (1 - p)))) @ X
            scores = X * (relative_w * (y - p) * dp_dz / (p * (1 - p)))[:, None]
            covariance = self.sandwich(X, scores, groups, np.linalg.inv(information))
            with self.subTest(floor=floor, ceiling=ceiling):
                np.testing.assert_allclose(model.stats["std_errors"], np.sqrt(np.diag(covariance)), rtol=1e-5)
                self.assertEqual(model.stats["groups"], 18)

    def test_a_quantile(self):
        """The plain covariance is quantile (1 - quantile) sparsity^2 A^-1 B A^-1, so the sparsity can be had
        from it; the clustered one is sparsity^2 A^-1 meat A^-1."""
        import lisp_regression
        groups, n, x, z, noise, w = self.grouped_data()
        y = 1 + 2 * x - z + noise
        X = np.column_stack([np.ones(n), x, z])
        A_inverse = np.linalg.inv((X.T * w) @ X)
        for quantile in (0.5, 0.8):
            plain = lisp_regression.fit_quantile([x.tolist(), z.tolist()], y.tolist(), quantile, w.tolist())
            model = lisp_regression.fit_quantile([x.tolist(), z.tolist()], y.tolist(), quantile, w.tolist(),
                                                 lisp_regression.AlikeRows(groups))
            self.assertEqual(model.coefficients, plain.coefficients)
            sparsity_squared = plain.stats["std_errors"][1] ** 2 / (
                quantile * (1 - quantile) * (A_inverse @ ((X.T * w ** 2) @ X) @ A_inverse)[1, 1])
            residuals = y - X @ np.array([model.intercept] + model.coefficients)
            on_fit = np.abs(residuals) <= 1e-9 * np.abs(y).max()
            pull = np.where(on_fit, 0.0, np.where(residuals > 0, quantile, quantile - 1))
            self.assertEqual(int(on_fit.sum()), 3)                          # the fit goes through 3 points
            covariance = sparsity_squared * self.sandwich(X, X * (w * pull)[:, None], groups, A_inverse)
            with self.subTest(quantile=quantile):
                np.testing.assert_allclose(model.stats["std_errors"], np.sqrt(np.diag(covariance)), rtol=1e-5)
                self.assertEqual(model.stats["degrees_of_freedom"], 17)

    def test_copies_of_a_row_are_not_new_information(self):
        """Each of 30 rows copied 8 times: the plain standard errors shrink by about the square root of 8, as
        if there were 240 rows; the clustered ones, each row's copies a group, are those of the 30 rows,
        each its own group -- the 'robust' standard errors -- but for (n - 1) / (n - p)."""
        rng = np.random.default_rng(12)
        x = rng.normal(size=30)
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
        self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(1 + x + rng.normal(size=30) * (1 + np.abs(x)))
        self.run_lisp("""(define (copies v) (list->vector (apply append (map (lambda (e) (list e e e e e e e e))
                                                                              (vector->list v)))))
                         (define row (copies (vector-range 30)))
                         (define (slope-error m) (vector-ref (table-column (model-coefficient-table m) "std_error") 1))""")
        once = self.run_lisp("(slope-error (linear-regression x y))")
        copied = self.run_lisp("(slope-error (linear-regression (copies x) (copies y)))")
        self.assertAlmostEqual(once / copied, math.sqrt(8), delta=0.1)
        robust = self.run_lisp("(slope-error (linear-regression x y '() :groups (vector-range 30)))")
        clustered = self.run_lisp("(slope-error (linear-regression (copies x) (copies y) :groups row))")
        self.assertAlmostEqual(clustered / robust, math.sqrt((239 / 238) / (29 / 28)), places=9)

    def test_every_kind_takes_groups(self):
        groups, n, x, z, noise, w = self.grouped_data()
        self.env[lisp_core.Symbol("loan")] = lisp_vector_math.to_vector(groups)
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(np.sort(x))
        self.env[lisp_core.Symbol("y")] = lisp_vector_math.to_vector(1 + np.sort(x) + noise)
        self.env[lisp_core.Symbol("w")] = lisp_vector_math.to_vector(w)
        self.run_lisp("(define share (/ (- y (vector-min y)) (- (vector-max y) (vector-min y))))")
        for call in ("(linear-regression x y :groups loan)", "(linear-regression x y w :groups loan)",
                     "(lad-regression x y :groups loan)", "(quantile-regression x y 0.75 w :groups loan)",
                     "(logistic-regression x share :groups loan)",
                     "(logistic-regression x share w :floor 'fit :groups loan)",
                     "(spline-regression x y 2 w :groups loan)", "(spline-lad x y :groups loan :smooth #t)",
                     "(spline-quantile x y 0.25 :groups loan)", "(spline-logistic x share 2 :groups loan)"):
            with self.subTest(call=call):
                self.run_lisp("(define m %s)" % call)
                inner = getattr(self.run_lisp("m"), "inner_model", self.run_lisp("m"))
                self.assertEqual(inner.stats["groups"], 18)
                self.assertIn("groups           = 18  (the standard errors allow for rows in the same group being "
                              "alike)", self.show("(model-report m)"))
        self.assertNotIn("groups", self.show("(model-report (linear-regression x y))"))

    def test_mistakes(self):
        self.run_lisp("(define x (vector-range 6)) (define y #(1 3 2 5 4 6))")
        self.assertLispError("(linear-regression x y :groups #(1 1 2))", ":groups must have a value for each row (6), not 3")
        self.assertLispError("(lad-regression x y :groups #(1 1 1 1 1 1))", "lad-regression: :groups must have at least 2 groups")
        self.assertLispError("(spline-regression x y 1 :groups (vector 1 1 2 2 3 nan))",
                             "spline-regression: each of the :groups must be a number, a string, or a date, not nan")
        self.assertLispError("(linear-regression x y '() '())", "linear-regression: expected at most 1 argument(s)")
        self.assertLispError("(quantile-regression x y 0.5 :group #(1 1 2 2 3 3))", ":group isn't an option")


class TestMeasuresOfFit(LispTestCase):
    """measures_of_fit: each measure beside a perfect model's and that of a model predicting the same for every
    row; and, for shares, standard errors from the scatter of y."""

    def test_least_squares_lad_and_quantile_measures_by_hand(self):
        import lisp_regression
        rng = np.random.default_rng(13)
        y, predicted, w = rng.normal(size=30), rng.normal(size=30), rng.uniform(0.5, 2, 30)
        share = w / w.sum()
        rows = {row[0]: row[1:] for row in lisp_regression.measures_of_fit(predicted, y, w, "least squares")}
        mean = (share * y).sum()
        median = lisp_regression.weighted_median(y, share)
        self.assertAlmostEqual(rows["RMSE"][0], math.sqrt((share * (y - predicted) ** 2).sum()), places=12)
        self.assertEqual(rows["RMSE"][1:3], [0.0, math.sqrt((share * (y - mean) ** 2).sum())])
        self.assertAlmostEqual(rows["R-squared"][0], 1 - rows["RMSE"][0] ** 2 / rows["RMSE"][2] ** 2, places=12)
        self.assertEqual(rows["R-squared"][1:3], [1.0, 0.0])
        self.assertAlmostEqual(rows["MAE"][2], (share * np.abs(y - median)).sum(), places=12)
        # the median is the best one prediction for MAE: nudging it either way does worse
        for nudge in (-0.01, 0.01):
            self.assertGreater((share * np.abs(y - median - nudge)).sum(), rows["MAE"][2])
        rows = {row[0]: row[1:] for row in lisp_regression.measures_of_fit(predicted, y, w, "quantile", 0.8)}
        q = lisp_regression.weighted_quantile(y, share, 0.8)
        self.assertAlmostEqual(rows["average loss"][2],
                               (share * lisp_regression.check_loss(y - q, 0.8)).sum(), places=12)
        self.assertEqual(rows["average loss"][3], "the 0.8 quantile of y")

    def test_for_0s_and_1s_perfect_is_0_and_1_and_for_shares_it_is_less(self):
        import lisp_regression
        rng = np.random.default_rng(14)
        chance = rng.uniform(0.05, 0.4, 200)
        ones = (rng.uniform(size=200) < chance).astype(float)
        rows = {row[0]: row[1:] for row in lisp_regression.measures_of_fit(chance, ones, np.ones(200), "probability")}
        self.assertEqual(list(rows), ["log-likelihood", "pseudo R-squared", "AUC"])
        self.assertEqual([rows[name][1] for name in rows], [0.0, 1.0, 1.0])
        mean = ones.mean()
        self.assertAlmostEqual(rows["log-likelihood"][2], (ones * math.log(mean) + (1 - ones) * math.log(1 - mean)).sum())
        shares = np.clip(chance + rng.normal(scale=0.02, size=200), 0, 1)
        rows = {row[0]: row[1:] for row in lisp_regression.measures_of_fit(chance, shares, np.ones(200), "probability")}
        self.assertEqual(list(rows), ["R-squared", "RMSE", "MAE", "log-likelihood", "pseudo R-squared", "AUC"])
        perfect = lisp_regression.log_likelihood_of_shares(shares, shares, np.ones(200))
        self.assertAlmostEqual(rows["log-likelihood"][1], perfect, places=6)     # predicting each share exactly
        self.assertLess(perfect, 0)
        self.assertLess(rows["pseudo R-squared"][1], 1)
        self.assertLess(rows["AUC"][1], 1)
        self.assertAlmostEqual(rows["AUC"][1], lisp_regression.weighted_auc(shares, shares, np.ones(200)))
        self.assertLess(rows["log-likelihood"][0], perfect)            # no prediction does better than perfect

    def test_shares_get_standard_errors_from_their_scatter(self):
        import lisp_regression
        rng = np.random.default_rng(15)
        x = rng.normal(size=300)
        chance = 1 / (1 + np.exp(-(-1.5 + 0.8 * x)))
        shares = np.clip(chance + rng.normal(scale=0.01, size=300), 0, 1)       # shares scatter far less than 0s and 1s
        model = lisp_regression.fit_logistic([x.tolist()], shares.tolist())
        robust = lisp_regression.fit_logistic([x.tolist()], shares.tolist(), alike=lisp_regression.AlikeRows(np.arange(300)))
        self.assertEqual(model.stats["std_errors"], robust.stats["std_errors"])
        self.assertFalse(model.stats["y_is_0_or_1"])
        X = np.column_stack([np.ones(300), x])
        p = 1 / (1 + np.exp(-(X @ np.array([model.intercept] + model.coefficients))))
        as_if_0_or_1 = np.sqrt(np.diag(np.linalg.inv((X.T * (p * (1 - p))) @ X)))
        self.assertLess(model.stats["std_errors"][1], as_if_0_or_1[1] / 5)
        # 0s and 1s keep the usual ones
        ones = (rng.uniform(size=300) < chance).astype(float)
        model = lisp_regression.fit_logistic([x.tolist()], ones.tolist())
        p = 1 / (1 + np.exp(-(X @ np.array([model.intercept] + model.coefficients))))
        np.testing.assert_allclose(model.stats["std_errors"], np.sqrt(np.diag(np.linalg.inv((X.T * (p * (1 - p))) @ X))),
                                   rtol=1e-5)
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
        self.env[lisp_core.Symbol("shares")] = lisp_vector_math.to_vector(shares)
        self.assertIn("standard errors  = from the scatter of y about the fit, since y isn't all 0s and 1s",
                      self.show("(model-report (logistic-regression x shares))"))
        self.assertNotIn("standard errors  =", self.show("(model-report (logistic-regression x shares :groups "
                                                          "(vector-map (lambda (v) (floor (/ v 3))) (vector-range 300))))"))

    def test_a_fitted_floor_s_range_for_shares_allows_for_their_scatter(self):
        """The range's ends are within 1.92 times the dispersion of the best log-likelihood, and a step past
        them isn't (unless it's at 0 or 1, or the other bound)."""
        import lisp_regression
        rng = np.random.default_rng(16)
        x = rng.normal(size=400)
        shares = np.clip(0.05 + 0.4 / (1 + np.exp(-2 * x)) + rng.normal(scale=0.03, size=400), 0, 1)
        model = lisp_regression.fit_logistic_bounds([x.tolist()], shares.tolist(), None, "fit", 0.45, "test")
        enough = model.stats["log_likelihood"] - 1.92 * model.stats["dispersion"]
        self.assertLess(model.stats["dispersion"], 0.1)
        low, high = model.stats["fitted"]["floor"]
        self.assertTrue(low <= 0.05 <= high and high - low < 0.03)

        def at(floor):
            return lisp_regression.fit_logistic([x.tolist()], shares.tolist(), None, floor, 0.45).stats["log_likelihood"]

        for end, beyond in ((low, low - 0.002), (high, high + 0.002)):
            self.assertGreaterEqual(at(end), enough)
            self.assertLess(at(round(beyond, 6)), enough)

    def test_model_evaluate_and_the_reports(self):
        self.run_lisp("""(define x #(1 2 3 4 5 6 7 8 9 10))
                         (define paid #(0 0 0 0 1 0 1 1 1 1))
                         (define share #(0.1 0.12 0.2 0.25 0.3 0.4 0.42 0.5 0.55 0.6))""")
        evaluation = self.show("(model-evaluate (logistic-regression x paid) x paid)")
        self.assertIn("accuracy         = 0.8        (perfect: 1; predicting the commoner outcome for every row: 0.5;",
                      evaluation)
        self.assertIn("AUC              = 0.96       (perfect: 1; predicting the same for every row: 0.5)", evaluation)
        # something rare: predicting "no" for every row is right 90% of the time
        self.assertIn("predicting the commoner outcome for every row: 0.9;",
                      self.show("(model-evaluate (logistic-regression x paid) x #(0 0 0 0 0 0 0 0 0 1))"))
        evaluation = self.show("(model-evaluate (logistic-regression x share) x share)")
        self.assertNotIn("accuracy", evaluation)
        self.assertIn("R-squared        = ", evaluation)
        self.assertIn("RMSE             = ", self.show("(model-report (linear-regression x share))"))
        # a model saved before there were these measures still reports
        import lisp_regression
        data = lisp_regression.model_data(self.run_lisp("(linear-regression x share)"))
        del data["stats"]["measures"]
        self.env[lisp_core.Symbol("old")] = lisp_regression.model_from_data(data)
        self.assertIn("saved by an older version", self.show("(model-report old)"))


class TestSplineLad(LispTestCase):
    """spline-lad: a piecewise-linear spline fit by least absolute deviation, as
    spline-regression fits one by least squares."""

    V = """(define xs (vector-range 21))
           (define ys (vector-map (lambda (x) (abs (- x 10))) xs))      ; a V, bending at 10
           (vector-set! ys 18 40)                                       ; and one outlier
        """

    def test_an_outlier_pulls_a_least_squares_spline_but_not_a_lad_one(self):
        self.run_lisp(self.V + "(define squares (spline-regression xs ys (list 10)))"
                               "(define lad (spline-lad xs ys (list 10)))")
        for x in (0, 5, 10, 15, 20):
            self.assertAlmostEqual(self.run_lisp("(model-predict lad %d)" % x), abs(x - 10), places=9)
        self.assertGreater(self.run_lisp("(model-predict squares 20)"), 15)
        self.assertShows("(model-kind lad)", '"spline-lad"')
        self.assertShows("(model-kind squares)", '"spline"')
        residuals = [float(r) for r in self.run_lisp("(model-residuals lad xs ys)").items]
        self.assertEqual([i for i, r in enumerate(residuals) if abs(r) > 1e-9], [18])

    def test_it_is_lad_regression_on_the_spline_s_hinges(self):
        # the model is lad-regression of y on x and max(0, x - knot), for each knot
        self.run_lisp(self.V + """
          (define hinge-7 (vector-map (lambda (x) (max 0 (- x 7))) xs))
          (define hinge-13 (vector-map (lambda (x) (max 0 (- x 13))) xs))
          (define weights (vector-map (lambda (x) (+ 1 (mod x 3))) xs))
          (define spline (spline-lad xs ys (list 7 13) weights))
          (define by-hand (lad-regression (list xs hinge-7 hinge-13) ys weights))""")
        for x in (0, 3.5, 7, 9, 13, 16, 20):
            self.assertAlmostEqual(self.run_lisp("(model-predict spline %s)" % x),
                                   self.run_lisp("(model-predict by-hand (list %s %s %s))"
                                                 % (x, max(0, x - 7), max(0, x - 13))), places=9)

    def test_knot_counts_categories_and_the_report(self):
        self.run_lisp("""
          (define x (cons "income" #(10 20 30 40 50 60 70 80 90 100)))
          (define kind (cons "kind" (vector "own" "rent" "own" "rent" "own" "rent" "own" "rent" "own" "rent")))
          (define y (cons "spend" #(9 15 33 38 52 58 74 77 300 95)))
          (define m (spline-lad (list x kind) y (list 2 'categorical)))""")
        report = self.show("(model-report m)")
        self.assertIn("Piecewise-linear spline model, fit by least absolute deviation, predicting spend:", report)
        self.assertIn("kind: categorical -- categories own, rent (baseline own)", report)
        self.assertIn("MAE              = 21.1       (perfect: 0; predicting the median of y for every row: 45.7)", report)
        terms = [str(t) for t in self.run_lisp('(table-column (model-coefficient-table m) "term")').items]
        self.assertEqual(terms[:2], ["intercept", "income"])
        self.assertEqual(terms[-1], "kind = rent")
        self.assertEqual(len(terms), 5)                          # and two knots for income
        self.run_lisp('(model-evaluate m (list x kind) y)')
        self.assertLispError('(model-predict m (list 45 "lease"))', "kind value 'lease' was not one of the categories")

    def test_errors_name_spline_lad(self):
        self.assertLispError("(spline-lad #(1 2 3) #(1 2))", "all vectors must be the same length")
        self.assertLispError("(spline-lad #(1 2 1 2 1) #(1 2 3 4 5) 1)", "spline-lad: x1 has only 2 distinct value(s)")
        self.assertLispError("(spline-lad #(1 2 3 4 5) #(1 2 3 4 5) -1)", "spline-lad: knot counts must not be negative")
        self.assertLispError("(spline-lad (list #(1 2 3 4 5) #(5 1 4 2 3)) #(1 2 3 4 5) (list 1))",
                             "spline-lad: the knot-spec list must have one entry per predictor (2), got 1")


class TestLogisticFloorAndCeiling(LispTestCase):
    """logistic-regression and spline-logistic with :floor and :ceiling: a curve from the floor to the
    ceiling, in place of from 0 to 1. Between 0 and 1, it's a probability, fit as one; outside them, a
    number, fit by rescaling it."""

    CURVE = """(define x (- (/ (vector-range 41) 8.0) 2))
               (define y (vector-map (lambda (v) (+ 0.03 (/ 0.45 (+ 1 (exp (* -3 (- v 1))))))) x))
            """          # 0.03 + 0.45 * sigmoid(-3 + 3x): from 3% to 48%

    def test_a_floor_and_ceiling_find_the_curve_the_data_was_made_from(self):
        self.run_lisp(self.CURVE + "(define m (logistic-regression x y :floor 0.03 :ceiling 0.48))")
        self.assertAlmostEqual(self.run_lisp("(model-intercept m)"), -3.0, places=5)
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 3.0, places=5)
        self.assertAlmostEqual(self.run_lisp("(model-predict m 10)"), 0.48, places=6)
        self.assertAlmostEqual(self.run_lisp("(model-predict m -10)"), 0.03, places=6)
        self.assertShows("m", "#<logistic-model slope=3 intercept=-3 floor=0.03 ceiling=0.48>")
        report = self.show("(model-report m)")
        self.assertIn("Logistic model, between 0.03 and 0.48:  p(y) = 0.03 + 0.45 * sigmoid(-3 + 3*x1)", report)
        self.assertIn("floor, ceiling   = 0.03, 0.48  (the probability is between them)", report)
        self.assertIn("AUC", self.show("(model-evaluate m x y)"))   # a probability, between 0.03 and 0.48
        self.assertShows("(model-kind (logistic-regression x y))", '"logistic"')

    def test_a_floor_and_ceiling_of_0_and_1_are_the_usual_fit(self):
        self.run_lisp(self.CURVE + "(define usual (logistic-regression x y))"
                                   "(define given (logistic-regression x y :floor 0 :ceiling 1))")
        self.assertEqual(self.show("(model-coefficients given)"), self.show("(model-coefficients usual)"))
        self.assertEqual(self.show("(model-report given)"), self.show("(model-report usual)"))

    def test_the_probability_of_a_0_or_1_outcome_between_a_floor_and_ceiling(self):
        # 20,000 loans, each prepaid or not, with a chance from 3% to 48%: the fit finds that curve, where
        # rescaling 0 and 1 between the floor and ceiling (and clipping them back) would just fit 0s and 1s
        rng = np.random.default_rng(1)
        x = rng.uniform(-2, 3, 20000)
        chance = 0.03 + 0.45 / (1 + np.exp(-3 * (x - 1)))
        self.env[lisp_core.Symbol("x")] = lisp_vector_math.to_vector(x)
        self.env[lisp_core.Symbol("prepaid")] = lisp_vector_math.to_vector((rng.uniform(size=len(x)) < chance) * 1.0)
        self.run_lisp("(define m (logistic-regression x prepaid :floor 0.03 :ceiling 0.48))")
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 3.0, delta=0.3)
        for v in (-2, 0, 1, 2, 3):
            self.assertAlmostEqual(self.run_lisp("(model-predict m %s)" % v),
                                   0.03 + 0.45 / (1 + math.exp(-3 * (v - 1))), delta=0.01, msg=v)
        self.assertGreater(self.run_lisp("(model-predict (logistic-regression x prepaid) 3)"), 0.55)  # (it overshoots)
        # and it's the most likely curve: moving the intercept or slope either way makes the outcomes less likely
        outcomes = np.array(self.run_lisp("prepaid").items, dtype=np.float64)
        model = self.run_lisp("m")

        def log_likelihood(intercept, slope):
            p = 0.03 + 0.45 / (1 + np.exp(-(intercept + slope * x)))
            return float((outcomes * np.log(p) + (1 - outcomes) * np.log(1 - p)).sum())

        best = log_likelihood(model.intercept, model.coefficients[0])
        for d_intercept, d_slope in ((0.02, 0), (-0.02, 0), (0, 0.02), (0, -0.02)):
            self.assertLess(log_likelihood(model.intercept + d_intercept, model.coefficients[0] + d_slope), best)

    def test_a_number_that_isn_t_a_probability_is_rescaled(self):
        # in percent: from 3 to 48, rescaled to (y - 3) / 45
        self.run_lisp(self.CURVE + """
          (define percent (* 100 y))
          (define m (logistic-regression x percent :floor 3 :ceiling 48))""")
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 3.0, places=5)
        self.assertAlmostEqual(self.run_lisp("(model-predict m 1)"), 25.5, places=5)
        report = self.show("(model-report m)")
        self.assertIn("Logistic model, between 3 and 48:  y = 3 + 45 * sigmoid(-3 + 3*x1)", report)
        self.assertIn("(the measures below are of y rescaled to (y - floor) / (ceiling - floor))", report)
        evaluation = self.show("(model-evaluate m x percent)")      # a number between them, not a probability
        self.assertIn("R-squared        = 1          (perfect: 1;", evaluation)
        self.assertNotIn("AUC", evaluation)

    def test_a_number_beyond_the_floor_or_ceiling_is_taken_as_at_it(self):
        self.run_lisp(self.CURVE + """
          (define percent (* 100 y))
          (vector-set! percent 0 1) (vector-set! percent 1 0)            ; below the floor
          (vector-set! percent 39 50) (vector-set! percent 40 60)        ; above the ceiling
          (define m (logistic-regression x percent :floor 3 :ceiling 48))
          (define clipped (vector-map (lambda (v) (min 48 (max 3 v))) percent))
          (define by-hand (logistic-regression x clipped :floor 3 :ceiling 48))""")
        self.assertIn("(2 y below the floor, and 2 above the ceiling, taken as at them)", self.show("(model-report m)"))
        for v in (-2, 0, 1, 2.5):            # (to the fit's own tolerance)
            self.assertAlmostEqual(self.run_lisp("(model-predict m %s)" % v),
                                   self.run_lisp("(model-predict by-hand %s)" % v), places=5)

    def test_one_of_them_can_be_left_out_and_weights_still_come_first(self):
        self.run_lisp(self.CURVE + """
          (define m (logistic-regression x y :ceiling 0.5))
          (define weights (vector-map (lambda (v) (if (> v 2.9) 0 1)) x))   ; the last point left out
          (define weighted (logistic-regression x y weights :floor 0.03 :ceiling 0.48))
          (define without (logistic-regression (vector-take x 40) (vector-take y 40) :floor 0.03 :ceiling 0.48))""")
        self.assertIn("Logistic model, between 0 and 0.5:", self.show("(model-report m)"))
        self.assertAlmostEqual(self.run_lisp("(model-predict weighted 0.5)"),
                               self.run_lisp("(model-predict without 0.5)"), places=9)

    def test_what_the_options_won_t_take(self):
        self.run_lisp(self.CURVE)
        self.assertLispError("(logistic-regression x (* 3 y))", "every y must be between 0 and 1, as a probability is")
        self.assertLispError("(logistic-regression x (* 3 y) :ceiling 0.9)",
                             "or give the curve a :floor or :ceiling outside 0 and 1, for a number that isn't one")
        self.assertLispError("(logistic-regression x y :floor 0.5 :ceiling 0.4)",
                             "the :floor (0.5) must be below the :ceiling (0.4)")
        self.assertLispError('(logistic-regression x y :floor "low")', ":floor must be a number")
        self.assertLispError("(logistic-regression x y :cap 0.5)", ":cap")
        self.assertLispError("(logistic-regression x y '() '() :floor 0.1)",
                             "expected at most 1 argument(s) after x and y, before the keyword options, not 2")

    def test_spline_logistic_is_logistic_regression_on_the_hinges(self):
        self.run_lisp(self.CURVE + """
          (define hinge (vector-map (lambda (v) (max 0 (- v 1.5))) x))
          (define spline (spline-logistic x y (list 1.5) :floor 0.03 :ceiling 0.48))
          (define by-hand (logistic-regression (list x hinge) y :floor 0.03 :ceiling 0.48))
          (define plain (spline-logistic x (* 2 y) (list 1.5)))""")       # (2y is between 0 and 0.96)
        for v in (-2, 0, 1.5, 2, 3):
            self.assertAlmostEqual(self.run_lisp("(model-predict spline %s)" % v),
                                   self.run_lisp("(model-predict by-hand (list %s %s))" % (v, max(0, v - 1.5))),
                                   places=9)
        self.assertShows("(model-kind spline)", '"spline-logistic"')
        self.assertShows("(model-kind plain)", '"spline-logistic"')
        self.assertIn("Piecewise-linear spline model, with a logistic link between 0.03 and 0.48, predicting y:",
                      self.show("(model-report spline)"))
        self.assertIn("Piecewise-linear spline model, with a logistic link, predicting y:",
                      self.show("(model-report plain)"))
        self.assertLispError("(spline-logistic x (* 3 y) (list 1.5))", "spline-logistic: every y must be between 0 and 1")
        self.assertLispError("(spline-regression x y 3 #t)", "spline-logistic fits a spline with a logistic link")


def coefficient_column(test, src, column):
    """A column of the model-coefficient-table of the model src makes, as a numpy array."""
    table = test.run_lisp("(model-coefficient-table %s)" % src)
    return np.asarray({str(pair.car): pair.cdr for pair in lisp_core.pairs_to_list(table)}[column].items, dtype=float)


def define_vectors(test, **vectors):
    """Gives each name the vector of numbers, in the test's environment."""
    for name, values in vectors.items():
        test.env[lisp_core.Symbol(name)] = lisp_vector_math.to_vector(np.asarray(values, dtype=float))


class TestNeweyWestStandardErrors(LispTestCase):
    """:lags -- standard errors for rows in time order whose neighbors are
    alike (newey_west_covariance). The expected values are statsmodels':
    OLS with HAC and its small-sample correction, as Stata's newey has; and
    a logit with HAC, without a correction."""

    def setUp(self):
        super().setUp()
        rng = np.random.default_rng(7)
        n = 120
        x = np.cumsum(rng.normal(size=n))           # a slowly wandering predictor
        z = rng.normal(size=n)
        e = np.zeros(n)
        for t in range(1, n):
            e[t] = 0.8 * e[t - 1] + rng.normal()    # misses that run in streaks
        y = 1 + 0.5 * x - 0.3 * z + e
        b = (y + rng.normal(size=n) > np.median(y)).astype(float)
        define_vectors(self, x=x, z=z, y=y, b=b)

    def test_least_squares_with_lags_is_newey_west(self):
        np.testing.assert_allclose(coefficient_column(self, "(linear-regression (list x z) y :lags 5)", "std_error"),
                                   [0.857716351136, 0.057797708841, 0.110891113876], rtol=1e-9)
        # The usual ones, which take every row to be new, are much smaller for x, which wanders slowly as the misses
        # do; for z, which jumps about from row to row, they're not.
        np.testing.assert_allclose(coefficient_column(self, "(linear-regression (list x z) y)", "std_error"),
                                   [0.320924575405, 0.02325311958, 0.13164879017], rtol=1e-9)
        # a t test with n - p degrees of freedom
        table_p = coefficient_column(self, "(linear-regression (list x z) y :lags 5)", "p_value")
        t = coefficient_column(self, "(linear-regression (list x z) y :lags 5)", "t_value")
        self.assertAlmostEqual(table_p[1], lisp_regression.two_sided_p_value(t[1], "t", 117), places=12)
        self.assertIn("lags             = 5  (the standard errors allow for rows up to 5 apart, in time order, being "
                      "alike: Newey-West's)", self.show("(model-report (linear-regression (list x z) y :lags 5))"))

    def test_logistic_with_lags(self):
        np.testing.assert_allclose(coefficient_column(self, "(logistic-regression (list x z) b :lags 3)", "std_error"),
                                   [2.717503373591, 0.180809672672, 0.210372079686], rtol=1e-6)

    def test_every_kind_with_standard_errors_takes_lags(self):
        for src in ("(lad-regression (list x z) y :lags 3)", "(quantile-regression (list x z) y 0.8 :lags 3)",
                    "(spline-regression (list x z) y 2 '() :lags 3)", "(spline-logistic x b 2 '() :lags 3)",
                    "(spline-lad x y 2 '() :lags 3)", "(spline-quantile x y 0.25 2 '() :lags 3)",
                    "(poisson-regression x (+ 20 y) :lags 3)", "(spline-poisson x (+ 20 y) 2 '() :lags 3)",
                    "(nonlinear-regression x y (lambda (x a b) (+ a (* b x))) (list 0 1) :lags 3)"):
            self.assertIn("lags             = 3", self.show("(model-report %s)" % src), src)
        # a straight line's formula, fit by nonlinear-regression, has least squares' standard errors
        np.testing.assert_allclose(
            coefficient_column(self, "(nonlinear-regression x y (lambda (x a b) (+ a (* b x))) (list 0 1) :lags 4)",
                               "std_error"),
            coefficient_column(self, "(linear-regression x y :lags 4)", "std_error"), rtol=1e-5)

    def test_lags_errors(self):
        self.assertLispError("(linear-regression x y :lags 0)", ":lags must be a whole number from 1 to one less than "
                                                                 "the number of rows (120), not 0")
        self.assertLispError("(linear-regression x y :lags 120)", "not 120")
        self.assertLispError("(linear-regression x y :lags 2.5)", "not 2.5")
        self.assertLispError("(linear-regression x y :lags 2 :groups (vector-map (lambda (i) (quotient i 10)) "
                             "(vector-range 120)))", "linear-regression: give :groups or :lags, not both")


class TestPoissonRegression(LispTestCase):
    """poisson-regression and spline-poisson: models of counts. The expected
    values are statsmodels' GLM with a Poisson family and its dispersion
    estimated from Pearson's chi-squared (R's quasipoisson)."""

    def setUp(self):
        super().setUp()
        rng = np.random.default_rng(11)
        n = 150
        z = rng.normal(size=n)
        s = np.sin(np.arange(n) / 7.0)
        average = np.exp(0.2 + 0.3 * z + 0.4 * s)
        count = rng.negative_binomial(2, 2 / (2 + average)).astype(float)     # counts that vary more than Poisson's
        exposure = rng.integers(10, 200, size=n).astype(float)                # loans in each pool
        defaults = rng.poisson(exposure * np.exp(-3 + 0.4 * z)).astype(float)
        define_vectors(self, z=z, s=s, count=count, exposure=exposure, rate=defaults / exposure)

    def test_coefficients_and_standard_errors(self):
        np.testing.assert_allclose(coefficient_column(self, "(poisson-regression (list z s) count)", "coefficient"),
                                   [0.206523978546, 0.26112161601, 0.515836074314], rtol=1e-9)
        np.testing.assert_allclose(coefficient_column(self, "(poisson-regression (list z s) count)", "std_error"),
                                   [0.114753096282, 0.112544635827, 0.153148774859], rtol=1e-8)
        report = self.show("(model-report (poisson-regression (list z s) count))")
        self.assertIn("dispersion       = 2.12204", report)
        self.assertIn("term        coefficient     std error    z value    p value", report)
        self.assertShows("(model-kind (poisson-regression z count))", '"poisson"')

    def test_lags(self):
        np.testing.assert_allclose(coefficient_column(self, "(poisson-regression (list z s) count :lags 4)", "std_error"),
                                   [0.109047038011, 0.11758153855, 0.164134900178], rtol=1e-8)

    def test_rates_weighted_by_exposure_are_the_counts_fit(self):
        # as statsmodels' fit to the counts, with log(exposure) as an offset
        np.testing.assert_allclose(coefficient_column(self, "(poisson-regression z rate exposure)", "coefficient"),
                                   [-3.010672263084, 0.413120860858], rtol=1e-9)
        np.testing.assert_allclose(coefficient_column(self, "(poisson-regression z rate exposure)", "std_error"),
                                   [0.037982301139, 0.040049020027], rtol=1e-8)
        self.assertIn("dispersion       = 1.07344", self.show("(model-report (poisson-regression z rate exposure))"))

    def test_predictions_and_an_exact_fit(self):
        self.run_lisp("(define x (vector-range 10)) (define m (poisson-regression x (exp (+ 0.5 (* 0.2 x)))))")
        self.assertAlmostEqual(self.run_lisp("(model-intercept m)"), 0.5, places=8)
        self.assertAlmostEqual(self.run_lisp("(model-slope m)"), 0.2, places=8)
        self.assertAlmostEqual(self.run_lisp("(model-predict m 20)"), math.exp(4.5), places=5)
        np.testing.assert_allclose(self.run_lisp("(model-predict m #(0 1))").items, np.exp([0.5, 0.7]), rtol=1e-8)
        self.assertIn("pseudo R-squared = 1 ", self.show("(model-report m)"))

    def test_a_spline_of_a_count(self):
        self.run_lisp("(define spline (spline-poisson (list (cons \"z\" z) (cons \"s\" s)) count 2))")
        self.assertShows("(model-kind spline)", '"spline-poisson"')
        self.assertIn("spline model of a count, y = exp(the spline), predicting y:", self.show("(model-report spline)"))
        self.assertGreater(min(self.run_lisp("(model-predict spline (list z s))").items), 0)

    def test_a_group_of_zeros_does_not_converge_and_says_so(self):
        # every count of the second group is 0: its coefficient heads for minus infinity
        report = self.show("(model-report (poisson-regression #(0 0 0 0 0 1 1 1 1 1) #(1 2 0 3 1 0 0 0 0 0)))")
        self.assertIn("did NOT converge: a coefficient is heading for minus infinity", report)

    def test_errors(self):
        self.assertLispError("(poisson-regression #(1 2 3) #(0 1 -1))", "every y must be 0 or more, a count or a rate "
                                                                         "(got -1")
        self.assertLispError("(poisson-regression #(1 2 3) #(0 0 0))", "every y is 0, so there is nothing to fit")


class TestRidgeAndLasso(LispTestCase):
    """ridge-regression and lasso-regression: least squares with a cost for
    the coefficients' sizes, on the standardized scale."""

    # Two predictors that are exactly standardized (mean 0, standard deviation 1) and uncorrelated, so that each
    # least-squares coefficient is the average of x * y, and ridge divides it by 1 + penalty, lasso moves it toward 0.
    ORTHOGONAL = """(define a #(1 -1 1 -1 1 -1 1 -1))
                    (define b #(1 1 -1 -1 1 1 -1 -1))
                    (define y #(5.0 1.2 3.1 -0.4 4.6 1.9 2.2 0.1))"""

    def least_squares_coefficients(self):
        y = np.array([5.0, 1.2, 3.1, -0.4, 4.6, 1.9, 2.2, 0.1])
        return [np.mean(np.array([1, -1, 1, -1, 1, -1, 1, -1]) * y), np.mean(np.array([1, 1, -1, -1, 1, 1, -1, -1]) * y)]

    def test_uncorrelated_predictors(self):
        self.run_lisp(self.ORTHOGONAL)
        ols = self.least_squares_coefficients()
        for penalty in (0, 0.5, 3):
            np.testing.assert_allclose(self.run_lisp("(model-coefficients (ridge-regression (list a b) y %s))" % penalty)
                                       .items, np.array(ols) / (1 + penalty), rtol=1e-12)
        for penalty in (0, 0.5, 1.0):
            expected = [math.copysign(max(abs(c) - penalty, 0), c) for c in ols]
            np.testing.assert_allclose(self.run_lisp("(model-coefficients (lasso-regression (list a b) y %s))" % penalty)
                                       .items, expected, rtol=1e-9, atol=1e-12)
        # (lasso at 1.0 leaves b out: its least-squares coefficient, 0.6375, is nearer 0 than that)
        self.assertIn("(left out)", self.show("(model-report (lasso-regression (list a b) y 1.0))"))
        self.assertAlmostEqual(self.run_lisp("(model-intercept (lasso-regression (list a b) y 1.0))"), np.mean(
            [5.0, 1.2, 3.1, -0.4, 4.6, 1.9, 2.2, 0.1]), places=12)

    def correlated(self):
        rng = np.random.default_rng(3)
        n = 80
        P = rng.normal(size=(n, 5))
        P[:, 1] = P[:, 0] + 0.2 * rng.normal(size=n)          # two that go together
        y = P @ np.array([1.0, 0.5, 0.0, 0.3, 0.0]) + rng.normal(size=n)
        weight = rng.integers(1, 4, size=n).astype(float)
        define_vectors(self, y=y, weight=weight, **{"p%d" % j: P[:, j] for j in range(5)})
        Z = (P - P.mean(0)) / P.std(0)
        return Z, y, weight

    def test_lasso_and_ridge_are_at_their_best(self):
        # At the best fit, for each predictor: lasso's pull (share * z * residual summed) is the penalty, with the
        # coefficient's sign, for one that is in, and no stronger than the penalty for one left out; ridge's is the
        # penalty times the coefficient.
        Z, y, weight = self.correlated()
        share = weight / weight.sum()
        for kind, penalty in (("lasso", 0.05), ("lasso", 0.3), ("ridge", 0.2)):
            src = "(%s-regression (list p0 p1 p2 p3 p4) y %s weight)" % (kind, penalty)
            standardized = coefficient_column(self, src, "standardized")[1:]
            predictions = self.run_lisp("(model-predict %s (list p0 p1 p2 p3 p4))" % src).items
            pull = (Z - share @ Z).T @ (share * (y - predictions))
            if kind == "ridge":
                np.testing.assert_allclose(pull, penalty * standardized, atol=1e-10)
            else:
                kept = standardized != 0
                np.testing.assert_allclose(pull[kept], penalty * np.sign(standardized[kept]), atol=1e-8)
                self.assertTrue(np.all(np.abs(pull[~kept]) <= penalty + 1e-10))
            self.assertAlmostEqual(float(share @ (y - predictions)), 0.0, places=10)    # the intercept costs nothing

    def test_a_penalty_of_0_is_least_squares_and_weights_count_as_copies(self):
        self.correlated()
        np.testing.assert_allclose(self.run_lisp("(model-coefficients (ridge-regression (list p0 p1) y 0 weight))").items,
                                   self.run_lisp("(model-coefficients (linear-regression (list p0 p1) y weight))").items,
                                   rtol=1e-9)
        np.testing.assert_allclose(self.run_lisp("(model-coefficients (lasso-regression (list p0 p1) y 0 weight))").items,
                                   self.run_lisp("(model-coefficients (linear-regression (list p0 p1) y weight))").items,
                                   rtol=1e-7)

    def test_at_the_penalty_that_leaves_every_predictor_out(self):
        self.correlated()
        report = self.show("(model-report (lasso-regression (list p0 p1 p2 p3 p4) y 0.1))")
        leaving_all_out = float(report.split("at ")[1].split(" or more")[0])
        self.assertShows("(model-coefficients (lasso-regression (list p0 p1 p2 p3 p4) y %r))" % (leaving_all_out * 1.001),
                         "#(0.0 0.0 0.0 0.0 0.0)")
        self.assertIn("predictors kept  = 0 of 5", self.show("(model-report (lasso-regression (list p0 p1 p2 p3 p4) y %r))"
                                                             % (leaving_all_out * 1.001)))

    def test_choosing_the_penalty_by_cross_validation(self):
        self.correlated()
        self.run_lisp("(define m (lasso-regression (list p0 p1 p2 p3 p4) y (list 0.01 0.1 0.3 1.0) :folds 4 :seed 2))")
        report = self.show("(model-report m)")
        self.assertIn("penalties tried, by 4-fold cross-validation:", report)
        tried = [line.split() for line in report.splitlines() if "cross-validated RMSE" in line]
        self.assertEqual([float(line[0]) for line in tried], [0.01, 0.1, 0.3, 1.0])
        errors = [float(line[3]) for line in tried]
        chosen = [float(line[0]) for line in tried if "chosen" in " ".join(line)]
        self.assertEqual(chosen, [[0.01, 0.1, 0.3, 1.0][errors.index(min(errors))]])
        # the error of each is cross-validate's, with the same folds
        rmse = self.run_lisp("(table-column (cross-validate (lambda (x y) (lasso-regression x y 0.3)) "
                             "(list p0 p1 p2 p3 p4) y :folds 4 :seed 2) \"rmse\")").items[-1]
        self.assertAlmostEqual(errors[2], rmse, places=4)
        self.assertShows("(model-kind (ridge-regression (list p0 p1) y #(0.1 1)))", '"ridge"')

    def test_errors(self):
        self.correlated()
        self.assertLispError("(ridge-regression p0 y -1)", "the penalty must be a number, 0 or more, or a list of them")
        self.assertLispError("(lasso-regression p0 y '())", "the list of penalties to choose among is empty")
        self.assertLispError("(ridge-regression p0 y 1 :folds 3)", ":folds and :seed are for choosing among several")
        self.assertLispError("(ridge-regression p0 y 1 :lags 3)", ":lags isn't an option")


class TestNonlinearRegression(LispTestCase):
    """nonlinear-regression: the parameters of a formula of your own, by least squares."""

    def test_a_decay_with_no_noise_is_found_exactly(self):
        self.run_lisp("""(define x (vector-range 30))
                         (define y (+ 0.5 (* 3 (exp (* -0.2 x)))))
                         (define m (nonlinear-regression x y (lambda (x level size rate) (+ level (* size (exp (* rate x)))))
                                                         (list 0 1 -0.05)))""")
        np.testing.assert_allclose(self.run_lisp("(model-coefficients m)").items, [0.5, 3.0, -0.2], rtol=1e-7)
        report = self.show("(model-report m)")
        self.assertIn("Nonlinear model:  y = (+ level (* size (exp (* rate x))))", report)
        self.assertIn("parameter      estimate     std error    t value    p value", report)
        self.assertIn("(converged)", report)
        self.assertAlmostEqual(self.run_lisp("(model-predict m 40)"), 0.5 + 3 * math.exp(-8), places=7)
        np.testing.assert_allclose(self.run_lisp("(model-predict m #(0 40))").items, [3.5, 0.5 + 3 * math.exp(-8)],
                                   rtol=1e-7)
        self.assertShows("(model-kind m)", '"nonlinear"')

    def test_a_straight_line_is_least_squares(self):
        self.run_lisp("""(define x #(1 2 3 4 5 6 7 8 9 10))
                         (define y #(2.1 3.9 6.2 8.1 9.8 12.2 13.9 16.1 18.0 20.2))
                         (define w #(1 2 1 2 1 2 1 2 1 2))
                         (define (line x a b) (+ a (* b x)))""")
        for weights in ("", " w"):
            linear = "(linear-regression x y%s)" % weights
            nonlinear = "(nonlinear-regression x y line (list 0 1)%s)" % weights
            np.testing.assert_allclose(coefficient_column(self, nonlinear, "coefficient"),
                                       coefficient_column(self, linear, "coefficient"), rtol=1e-6)
            np.testing.assert_allclose(coefficient_column(self, nonlinear, "std_error"),
                                       coefficient_column(self, linear, "std_error"), rtol=1e-6)
            np.testing.assert_allclose(coefficient_column(self, nonlinear, "p_value"),
                                       coefficient_column(self, linear, "p_value"), rtol=1e-4)

    def test_several_predictors_names_and_cross_validation(self):
        self.run_lisp("""(define month (vector-range 1 25))
                         (define incentive (vector-map (lambda (m) (- (mod (* 7 m) 11) 4)) month))
                         (define cpr (+ (* 30 (sigmoid (* 1.5 incentive))) (* 0.2 month)))
                         (define (s-curve m i height steepness growth) (+ (* height (sigmoid (* steepness i))) (* growth m)))
                         (define m (nonlinear-regression (list (cons "month" month) (cons "incentive" incentive))
                                                         (cons "cpr" cpr) s-curve (list 20 1 0)))""")
        np.testing.assert_allclose(self.run_lisp("(model-coefficients m)").items, [30, 1.5, 0.2], rtol=1e-6)
        self.assertIn("Nonlinear model:  cpr = (+ (* height (sigmoid (* steepness i))) (* growth m))\n"
                      "  (where m is month, i is incentive)", self.show("(model-report m)"))
        self.assertShows('(table-column (model-coefficient-table m) "term")', '#("height" "steepness" "growth")')
        rmse = self.run_lisp("(table-column (cross-validate (lambda (x y) (nonlinear-regression x y s-curve "
                             "(list 20 1 0))) (list month incentive) cpr :folds 3) \"rmse\")").items
        self.assertLess(max(rmse), 1e-5)

    def test_what_a_nonlinear_model_does_not_have(self):
        self.run_lisp("(define m (nonlinear-regression #(1 2 3 4) #(2 4 6 8.1) (lambda (x a) (* a x)) (list 1)))")
        self.assertLispError("(model-intercept m)", "a nonlinear model has parameters, not an intercept")
        self.assertLispError("(model-slope m)", "a nonlinear model has parameters, not a slope")
        path = os.path.join(tempfile.mkdtemp(), "saved.json")
        self.assertLispError("(save-variables %s m)" % lisp_core.to_string(lisp_core.LispString(path)),
                             "a nonlinear model can't be saved: its formula is a procedure")

    def test_errors(self):
        self.run_lisp("(define x #(1 2 3 4 5 6)) (define y #(2 4 6 8 10 12.5))")
        self.assertLispError("(nonlinear-regression x y (lambda (x a) (* a x)) (list 1 2))",
                             "the formula takes 2 argument(s), but there are 1 predictor(s) and 2 start value(s)")
        self.assertLispError("(nonlinear-regression x y car (list 1))", "the formula must be a lambda of the predictors")
        self.assertLispError("(nonlinear-regression x y (lambda (x a) (* a x)) 1)", "start must be a list of numbers")
        self.assertLispError("(nonlinear-regression x y (lambda (x a) (* a (log (- x 3)))) (list 1))",
                             "the formula doesn't give a number for every row at the start values")
        self.assertLispError("(nonlinear-regression x y (lambda (x a) (vector 1 2)) (list 1))",
                             "the formula gave 2 values, for 6 rows")
        self.assertLispError("(nonlinear-regression x y (lambda (x a) (* a x)) (list 1) :lags 9)", ":lags must be")


class TestSavingTheNewKinds(LispTestCase):
    """A Poisson, ridge, or lasso model saved and loaded again is the same model."""

    def test_saved_and_loaded(self):
        import lisp_regression
        self.run_lisp("""(define x #(1 2 3 4 5 6 7 8))
                         (define z #(2 1 4 3 6 5 8 9))
                         (define count #(0 1 1 2 4 5 9 12))""")
        for src in ("(poisson-regression (list x z) count)", "(spline-poisson x count 1)",
                    "(ridge-regression (list x z) count 0.3)", "(lasso-regression (list x z) count (list 0.1 1) :folds 2)"):
            model = self.run_lisp(src)
            again = lisp_regression.model_from_data(lisp_regression.model_data(model))
            self.env[lisp_core.Symbol("again")] = again
            self.env[lisp_core.Symbol("model")] = model
            self.assertEqual(self.show("(model-report again)"), self.show("(model-report model)"), src)
            self.assertEqual(self.show("(model-predict again (list x z))" if "spline" not in src else
                                       "(model-predict again x)"),
                             self.show("(model-predict model (list x z))" if "spline" not in src else
                                       "(model-predict model x)"), src)

    def test_sigmoid_of_a_vector(self):
        np.testing.assert_allclose(self.run_lisp("(sigmoid #(0 2))").items, [0.5, 1 / (1 + math.exp(-2))], rtol=1e-12)


class TestLinearProgramming(LispTestCase):
    """lp-read-file and lp-solve (lisp_simplex.py, using simplex/simplex_solver.py)."""

    EXAMPLE_FILE = os.path.join(HERE, "..", "simplex", "example_problem.txt")

    def write_problem_file(self, text):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        path = os.path.join(d, "problem.txt")
        with open(path, "w") as f:
            f.write(text)
        return path.replace("\\", "/")

    def test_read_the_example_file(self):
        self.run_lisp('(define problem (lp-read-file "%s"))' % self.EXAMPLE_FILE.replace("\\", "/"))
        self.assertShows("problem",
                         '(("objective" -3.0 -5.0) ("constraints" (1.0 0.0) (0.0 2.0) (3.0 2.0)) '
                         '("relations" "<=" "<=" "<=") ("rhs" 4.0 12.0 18.0) '
                         '("variables" "x1" "x2") ("goal" "minimize"))')

    def test_solve_the_example_file(self):
        self.run_lisp('(define result (lp-solve (lp-read-file "%s")))' % self.EXAMPLE_FILE.replace("\\", "/"))
        self.assertShows('(cdr (assoc "solution" result))', "(2.0 6.0)")
        self.assertShows('(cdr (assoc "optimal-value" result))', "-36.0")

    def test_read_skips_comments_and_blank_lines_and_handles_every_relation(self):
        path = self.write_problem_file("# a comment\n\nminimize\n2 3\n\nsubject to\n1 1 = 10\n"
                                       "1 0 <= 6\n0 1 >= 1\n")
        self.assertShows('(cdr (assoc "relations" (lp-read-file "%s")))' % path, '("=" "<=" ">=")')
        self.assertShows('(lp-solve (lp-read-file "%s"))' % path,
                         '(("solution" 6.0 4.0) ("optimal-value" . 24.0))')

    def test_read_errors_say_what_is_wrong(self):
        self.assertLispError('(lp-read-file "/definitely/not/here.txt")', "No such file")
        path = self.write_problem_file("optimize\n1 2\nsubject to\n1 1 <= 4\n")
        self.assertLispError('(lp-read-file "%s")' % path, "must start with a 'minimize' or 'maximize' line")
        path = self.write_problem_file("minimize\n1 2\nsubject to\n1 <= 4\n")
        self.assertLispError('(lp-read-file "%s")' % path, "expected 2")
        path = self.write_problem_file("minimize\n1 2\nsubject to\n1 1 < 4\n")
        self.assertLispError('(lp-read-file "%s")' % path, "Unrecognized relation")

    NAMED_FILE = """
        # Maximize 3x1 + 5x2
        maximize
        3 x1 + 5 x2
        subject to
        x1 <= 4
        2 x2 <= 12
        3 x1 + 2 x2 <= 18
    """

    def test_read_a_file_with_variable_names(self):
        path = self.write_problem_file(self.NAMED_FILE)
        self.assertShows('(lp-read-file "%s")' % path,
                         '(("objective" 3.0 5.0) ("constraints" (1.0 0.0) (0.0 2.0) (3.0 2.0)) '
                         '("relations" "<=" "<=" "<=") ("rhs" 4.0 12.0 18.0) '
                         '("variables" "x1" "x2") ("goal" "maximize"))')

    def test_a_maximize_problem_gives_the_maximum(self):
        path = self.write_problem_file(self.NAMED_FILE)
        self.assertShows('(lp-solve (lp-read-file "%s"))' % path,
                         '(("solution" 2.0 6.0) ("optimal-value" . 36.0))')

    def test_maximize_and_negated_minimize_agree(self):
        # Maximizing 3x1 + 5x2, and minimizing -3x1 - 5x2 in the coefficients-only form.
        self.assertShows('(cdr (assoc "solution" (lp-solve (lp-read-file "%s"))))'
                         % self.write_problem_file(self.NAMED_FILE), "(2.0 6.0)")
        self.assertShows('(cdr (assoc "solution" (lp-solve (lp-read-file "%s"))))'
                         % self.EXAMPLE_FILE.replace("\\", "/"), "(2.0 6.0)")

    def test_variables_are_numbered_in_order_of_first_appearance(self):
        # z appears in a constraint but not the objective; it costs nothing (coefficient 0).
        path = self.write_problem_file("minimize\nb + a\nsubject to\na + z >= 3\nz <= 2\nb >= 1\n")
        self.assertShows('(cdr (assoc "variables" (lp-read-file "%s")))' % path, '("b" "a" "z")')
        self.assertShows('(cdr (assoc "objective" (lp-read-file "%s")))' % path, "(1.0 1.0 0.0)")
        self.assertShows('(cdr (assoc "constraints" (lp-read-file "%s")))' % path,
                         "((0.0 1.0 1.0) (0.0 0.0 1.0) (1.0 0.0 0.0))")

    def test_a_name_used_twice_in_a_formula_has_its_coefficients_added(self):
        path = self.write_problem_file("minimize\nx + x + y\nsubject to\nx + y >= 3\ny <= 5\n")
        self.assertShows('(cdr (assoc "objective" (lp-read-file "%s")))' % path, "(2.0 1.0)")

    def test_a_formula_can_start_with_a_sign_and_use_minus(self):
        path = self.write_problem_file("minimize\n- x + 2 y\nsubject to\nx <= 3\ny >= 1\n")
        self.assertShows('(lp-solve (lp-read-file "%s"))' % path,
                         '(("solution" 3.0 1.0) ("optimal-value" . -1.0))')

    def test_names_can_have_underscores_and_digits_and_are_case_sensitive(self):
        path = self.write_problem_file("minimize\ngnma_30 + GNMA_30 + _x2\nsubject to\n"
                                       "gnma_30 + GNMA_30 + _x2 >= 1\n")
        self.assertShows('(cdr (assoc "variables" (lp-read-file "%s")))' % path, '("gnma_30" "GNMA_30" "_x2")')

    def test_the_header_words_are_not_case_sensitive(self):
        path = self.write_problem_file("MAXIMIZE\n2 x\nSubject To\nx <= 4\n")
        self.assertShows('(cdr (assoc "optimal-value" (lp-solve (lp-read-file "%s"))))' % path, "8.0")

    def test_named_file_errors_say_what_is_wrong(self):
        head = "maximize\n3 x + 5 y\nsubject to\n"
        cases = [
            (head + "3x + 2 y <= 4\n", "'3x' is not a number or a variable name"),
            (head + "x+y <= 4\n", "'x+y' is not a number or a variable name"),
            (head + "x y <= 4\n", "Expected + or - after 'x', but found 'y'"),
            (head + "3 + 2 y <= 4\n", "Expected a variable name"),
            (head + "3 x + <= 4\n", "Expected a variable name"),
            (head + "x + y < 4\n", "Unrecognized relation '<'"),
            (head + "x + y <= many\n", "'many' is not a number"),
            (head + "x <=\n", "A constraint needs a left-hand side"),
            ("maximize\n3 x\nsubject to\n", "No constraints were found"),
            ("maximize\nsubject to\nx <= 4\n", "Expected the objective"),
            ("maximize\n3 x\nx <= 4\n", "Expected a 'subject to' line"),
            ("minimize\n1 2\nsubject to\nx + y <= 4\n", "the objective has no variable names"),
        ]
        for text, message in cases:
            with self.subTest(text=text):
                self.assertLispError('(lp-read-file "%s")' % self.write_problem_file(text), message)

    def test_a_problem_built_in_lisp_can_say_maximize_by_string_or_symbol(self):
        for goal in ['"maximize"', "maximize"]:
            with self.subTest(goal=goal):
                self.assertShows("""(lp-solve '(("objective" 3 5) ("constraints" (1 0) (0 2) (3 2))
                                                ("relations" <= <= <=) ("rhs" 4 12 18) ("goal" %s)))""" % goal,
                                 '(("solution" 2.0 6.0) ("optimal-value" . 36.0))')

    def test_a_problem_with_no_goal_is_minimized(self):
        self.assertShows("""(lp-solve '(("objective" 1 1) ("constraints" (1 2) (3 1))
                                        ("relations" >= >=) ("rhs" 4 6)))""",
                         '(("solution" 1.6 1.2) ("optimal-value" . 2.8))')

    def test_a_bad_goal_or_variables_list_is_an_error(self):
        base = '("objective" 1 1) ("constraints" (1 1)) ("relations" <=) ("rhs" 4)'
        self.assertLispError("(lp-solve '(%s (\"goal\" \"largest\")))" % base, '"goal" must be "minimize" or "maximize"')
        self.assertLispError("(lp-solve '(%s (\"goal\")))" % base, '"goal" must be "minimize" or "maximize"')
        self.assertLispError("(lp-solve '(%s (\"variables\" \"x\")))" % base,
                             '"variables" has 1 names, but the objective has 2 coefficients')

    def test_the_default_iteration_limit_is_three_times_the_number_of_variables(self):
        # Beale's example makes this solver cycle forever. It has 4 variables and 3 constraints,
        # each of which adds a slack variable: 7 in all, so the default limit is 21.
        beale = """'(("objective" -0.75 20 -0.5 6)
                      ("constraints" (0.25 -8 -1 9) (0.5 -12 -0.5 3) (0 0 1 0))
                      ("relations" <= <= <=) ("rhs" 0 0 1))"""
        self.assertLispError("(lp-solve %s)" % beale, "did not converge within 21 iterations")
        self.assertLispError("(lp-solve %s 50)" % beale, "did not converge within 50 iterations")

    def test_slack_surplus_and_artificial_variables_count_toward_the_default_limit(self):
        # The same cycling problem, plus all-zero rows, which don't change the pivoting but do
        # add columns. ">=" adds a surplus and an artificial variable, and "=" an artificial one.
        def beale_with(extra_relations):
            rows = "".join(" (0 0 0 0)" for _ in extra_relations)
            return """'(("objective" -0.75 20 -0.5 6)
                        ("constraints" (0.25 -8 -1 9) (0.5 -12 -0.5 3) (0 0 1 0)%s)
                        ("relations" <= <= <= %s) ("rhs" 0 0 1%s))""" % (
                rows, " ".join(extra_relations), " 0" * len(extra_relations))
        # 4 variables + 3 slack = 7, so 21
        self.assertLispError("(lp-solve %s)" % beale_with([]), "within 21 iterations")
        # + 1 surplus + 1 artificial = 9, so 27
        self.assertLispError("(lp-solve %s)" % beale_with([">="]), "within 27 iterations")
        # + 1 artificial = 8, so 24
        self.assertLispError("(lp-solve %s)" % beale_with(["="]), "within 24 iterations")
        # 4 + 3 + 1 surplus + 2 artificial = 10, so 30
        self.assertLispError("(lp-solve %s)" % beale_with([">=", "="]), "within 30 iterations")

    def test_max_iterations_can_be_given_and_must_be_a_positive_whole_number(self):
        self.assertLispError("""(lp-solve '(("objective" -3 -5) ("constraints" (1 0) (0 2) (3 2))
                                            ("relations" <= <= <=) ("rhs" 4 12 18)) 1)""",
                             "did not converge within 1 iterations")
        self.assertShows("""(lp-solve '(("objective" -3 -5) ("constraints" (1 0) (0 2) (3 2))
                                        ("relations" <= <= <=) ("rhs" 4 12 18)) 10)""",
                         '(("solution" 2.0 6.0) ("optimal-value" . -36.0))')
        self.assertShows("""(lp-solve '(("objective" -3 -5) ("constraints" (1 0) (0 2) (3 2))
                                        ("relations" <= <= <=) ("rhs" 4 12 18)) '())""",
                         '(("solution" 2.0 6.0) ("optimal-value" . -36.0))')
        for bad in ["0", "-3", "2.5", '"many"', "#t"]:
            with self.subTest(max_iterations=bad):
                self.assertLispError("""(lp-solve '(("objective" -3 -5) ("constraints" (1 0) (0 2) (3 2))
                                                    ("relations" <= <= <=) ("rhs" 4 12 18)) %s)""" % bad,
                                     "max-iterations must be a whole number of at least 1")

    def test_solve_a_problem_built_in_lisp(self):
        self.assertShows("""(lp-solve (list (cons "objective" (list 1 1))
                                            (cons "constraints" (list (list 1 2) (list 3 1)))
                                            (cons "relations" (list ">=" ">="))
                                            (cons "rhs" (list 4 6))))""",
                         '(("solution" 1.6 1.2) ("optimal-value" . 2.8))')

    def test_relations_can_be_symbols_in_a_quoted_problem(self):
        self.assertShows("""(lp-solve '(("objective" 2 3) ("constraints" (1 1) (1 0))
                                        ("relations" = <=) ("rhs" 10 6)))""",
                         '(("solution" 6.0 4.0) ("optimal-value" . 24.0))')

    def test_infeasible_and_unbounded_problems_are_errors(self):
        self.assertLispError("""(lp-solve '(("objective" 1) ("constraints" (1) (1))
                                            ("relations" <= >=) ("rhs" 1 2)))""", "infeasible")
        self.assertLispError("""(lp-solve '(("objective" -1) ("constraints" (1))
                                            ("relations" >=) ("rhs" 1)))""", "unbounded")

    def test_malformed_problems_are_errors(self):
        cases = [
            ("""'(("objective" 1 1) ("constraints" (1 2)) ("relations" <=))""", 'no "rhs" list'),
            ("""'(("objective" 1 1) ("constraints" (1)) ("relations" <=) ("rhs" 4))""",
             "a constraint has 1 coefficients, but the objective has 2"),
            ("""'(("objective" 1 1) ("constraints" (1 1) (1 0)) ("relations" <=) ("rhs" 4))""",
             "2 constraints, 1 relations, and 1 rhs values"),
            ("""'(("objective" 1 1) ("constraints" (1 1)) ("relations" <) ("rhs" 4))""",
             'a relation must be "<=", ">=", or "="'),
            ("""'(("objective" 1 "a") ("constraints" (1 1)) ("relations" <=) ("rhs" 4))""",
             '"objective" must hold only numbers, but it has "a"'),
            ("""'(("objective" 1 1) ("constraints" 5) ("relations" <=) ("rhs" 4))""",
             '"constraints" must be a list, not 5'),
            ("""'(("objective") ("constraints" (1)) ("relations" <=) ("rhs" 4))""", '"objective" is empty'),
        ]
        for problem, message in cases:
            with self.subTest(problem=problem):
                self.assertLispError("(lp-solve %s)" % problem, message)

    def test_costs_and_balances_in_the_millions(self):
        # Costs above a million once looked infeasible (the Big-M method with M = 1e6).
        self.assertShows("""(lp-solve '(("objective" 5000000) ("constraints" (1)) ("relations" >=) ("rhs" 1)))""",
                         '(("solution" 1.0) ("optimal-value" . 5000000.0))')
        # Rates on balances in the hundreds of millions.
        self.assertShows("""(lp-solve '(("objective" 0.065 0.07) ("constraints" (1 1) (1 0))
                                        ("relations" >= <=) ("rhs" 250000000 100000000)))""",
                         '(("solution" 100000000.0 150000000.0) ("optimal-value" . 17000000.0))')
        # Costs in the hundreds of millions, where rounding once made a solvable problem look unbounded.
        self.assertShows("""(round (cdr (assoc "optimal-value"
                                (lp-solve '(("objective" 300000000 -100000000 700000000 -400000000)
                                            ("constraints" (-3 3 -1 2) (0 -2 4 2) (-2 6 6 2) (-2 0 6 2))
                                            ("relations" <= <= >= <=)
                                            ("rhs" 1 18 20 4))))))""",
                         "-1900000000")

    def test_small_fractional_costs(self):
        self.assertShows("""(lp-solve '(("objective" 0.001 0.002) ("constraints" (1 1) (1 0))
                                        ("relations" >= >=) ("rhs" 3 0.5)))""",
                         '(("solution" 3.0 0.0) ("optimal-value" . 0.003))')

    def test_an_infeasible_problem_is_not_called_unbounded(self):
        # 0 * x1 = 20 can't hold; the old solver reported "unbounded".
        self.assertLispError("""(lp-solve '(("objective" -1) ("constraints" (2) (0))
                                            ("relations" >= =) ("rhs" 1 20)))""", "infeasible")

    def test_solving_does_not_change_the_problem(self):
        self.run_lisp("""(define problem (list (cons "objective" (list 1 1))
                                                (cons "constraints" (list (list 1 1)))
                                                (cons "relations" (list ">="))
                                                (cons "rhs" (list -4))))""")
        self.run_lisp("(lp-solve problem)")      # a negative rhs makes the solver flip the row
        self.assertShows("problem", '(("objective" 1 1) ("constraints" (1 1)) ("relations" ">=") ("rhs" -4))')


class TestTemplateLibrary(LispTestCase):
    """template.lsp: text templating plus a SQL mode that can only ever
    produce bound parameters, never spliced-in text."""

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "%s")' % os.path.join(LIB, "template.lsp"))

    def test_variable_substitution(self):
        self.assertShows('(template-render "Hello, {{name}}! {{count}} new{{s}}." '
                         '(template-bindings (name "Ada") (count 3) (s "!")))',
                         '"Hello, Ada! 3 new!."')

    def test_each_loop_with_separator(self):
        self.assertShows('(template-render "[{{#each x in xs sep comma}}{{x}}{{/each}}]" '
                         '(template-bindings (xs (list 1 2 3)) (comma ", ")))',
                         '"[1, 2, 3]"')

    def test_if_else(self):
        tpl = '"{{#if flag}}yes{{else}}no{{/if}}"'
        self.assertShows("(template-render %s (template-bindings (flag #t)))" % tpl, '"yes"')
        self.assertShows("(template-render %s (template-bindings (flag #f)))" % tpl, '"no"')

    def test_if_on_a_missing_binding_is_false(self):
        self.assertShows('(template-render "{{#if maybe}}yes{{else}}no{{/if}}" (template-bindings))', '"no"')

    def test_nested_loops(self):
        self.assertShows('(template-render "{{#each r in rows}}<{{#each c in r}}{{c}}{{/each}}>{{/each}}" '
                         '(template-bindings (rows (list (list 1 2) (list 3 4)))))',
                         '"<12><34>"')

    def test_sql_mode_turns_every_placeholder_into_a_question_mark(self):
        self.assertShows('(template-render-sql "SELECT * FROM loans WHERE state = {{state}} AND balance > {{min}}" '
                         '(template-bindings (state "CA") (min 100000)))',
                         '("SELECT * FROM loans WHERE state = ? AND balance > ?" "CA" 100000)')

    def test_sql_mode_in_list(self):
        self.assertShows('(template-render-sql "id IN ({{#each x in ids sep comma}}{{x}}{{/each}})" '
                         '(template-bindings (ids (list 1 2 3)) (comma ", ")))',
                         '("id IN (?, ?, ?)" 1 2 3)')

    def test_hostile_value_can_never_reach_the_sql_text(self):
        hostile = "x'; DROP TABLE t; --"
        rendered = self.run_lisp('(template-render-sql "SELECT * FROM t WHERE name = {{n}}" '
                                 '(template-bindings (n "%s")))' % hostile)
        sql, params = lisp_core.to_display_string(rendered.car), lisp_core.to_string(rendered.cdr)
        self.assertEqual(sql, "SELECT * FROM t WHERE name = ?")
        self.assertNotIn("DROP", sql)
        self.assertIn("DROP", params)

    def test_sqlite_query_template_end_to_end_with_a_hostile_value(self):
        self.run_lisp("""
          (define conn (sqlite-open ":memory:"))
          (sqlite-execute conn "CREATE TABLE t (name TEXT)")
          (sqlite-execute conn "INSERT INTO t VALUES ('safe')")
          (define r (sqlite-query-template conn "SELECT name FROM t WHERE name = {{n}}"
                      (template-bindings (n "safe' OR '1'='1"))))""")
        # the injection attempt matches nothing (a real injection would return 'safe')
        self.assertShows("(vector-length (cdr (car r)))", "0")

    def test_sqlite_execute_template_inserts_and_reads_row_by_row(self):
        self.run_lisp("""
          (define conn (sqlite-open ":memory:"))
          (sqlite-execute conn "CREATE TABLE loans (state TEXT, balance REAL)")
          (sqlite-execute-template conn "INSERT INTO loans VALUES ({{state}}, {{balance}})"
                                   (template-bindings (state "CA") (balance 250000)))
          (sqlite-execute-template conn "INSERT INTO loans VALUES ({{state}}, {{balance}})"
                                   (template-bindings (state "NY") (balance 400000)))
          (sqlite-execute-template conn "INSERT INTO loans VALUES ({{state}}, {{balance}})"
                                   (template-bindings (state "x'); DROP TABLE loans; --") (balance 1)))
          (define cursor (sqlite-execute-template conn
                           "SELECT state, balance FROM loans WHERE balance > {{min}} ORDER BY balance"
                           (template-bindings (min 100))))""")
        self.assertShows("(sqlite-fetch-row cursor)", '("CA" 250000.0)')
        self.assertShows("(sqlite-fetch-row cursor)", '("NY" 400000.0)')
        self.assertShows("(sqlite-fetch-row cursor)", "()")
        # the hostile value went in as a value, not as SQL: the table is still there, with three rows
        self.assertShows('(sqlite-fetch-row (sqlite-execute conn "SELECT COUNT(*) FROM loans"))', "(3)")

    def test_format_spec_in_a_tag(self):
        self.assertShows('(template-render "{{state:<6}}{{upb:>15,.2f}}{{wac:>8.3f}}" '
                         '(template-bindings (state "CA") (upb 1234567.5) (wac 6.25)))',
                         '"CA       1,234,567.50   6.250"')

    def test_format_spec_inside_an_each_loop(self):
        self.assertShows('(template-render "{{#each x in xs}}[{{x:^7,}}]{{/each}}" '
                         '(template-bindings (xs (list 1000 25))))',
                         '"[ 1,000 ][  25   ]"')

    def test_spaces_around_the_name_are_ignored(self):
        self.assertShows('(template-render "{{ n :>4}}|" (template-bindings (n 5)))', '"   5|"')

    def test_a_bad_format_spec_in_a_tag_is_an_error(self):
        self.assertLispError('(template-render "{{x:.2f}}" (template-bindings (x "CA")))', "isn't a number")

    def test_sql_mode_rejects_a_format_spec(self):
        self.assertLispError('(template-render-sql "WHERE a = {{a:.2f}}" (template-bindings (a 5)))',
                             "{{a:.2f}}")

    def test_parse_once_render_many_times(self):
        self.run_lisp('(define parsed (template--parse "n={{n}}"))')
        self.assertShows("(template-render parsed (template-bindings (n 1)))", '"n=1"')
        self.assertShows("(template-render parsed (template-bindings (n 2)))", '"n=2"')


class TestColumnEngineLibrary(LispTestCase):
    """column_engine.lsp: a small defstruct/&key-based row-by-row calculator.

    Each column's declared :name (e.g. "period") becomes a real global
    variable while calculate-all runs -- so it must differ from the Lisp
    variable holding the column struct itself (period-col), or the struct
    would be overwritten by the row value. (column_engine.lsp's header
    documents this caveat.)"""

    def setUp(self):
        lisp_core.set_verbose_level(0)
        self.tables = []
        self.out = []
        self.env = lisp_builtins.make_global_env(output=self.out.append, table=self.tables.append)
        self.run_lisp('(load "%s")' % os.path.join(LIB, "column_engine.lsp"))

    def test_columns_chain_and_lag_across_rows(self):
        self.run_lisp("""
          (defcolumn period-col :name "period" :initial_value 0 :value_calculation (+ period 1))
          (defcolumn double-col :name "double" :initial_value 0 :value_calculation (* 2 period))
          (defcolumn running-col :name "running" :initial_value 0
                     :value_calculation (+ (lag running 1) double))
          (calculate-all *columns* 5)""")
        self.assertShows("(column-series period-col)", "#(0 1 2 3 4)")
        self.assertShows("(column-series double-col)", "#(0 2 4 6 8)")
        self.assertShows("(column-series running-col)", "#(0 2 6 12 20)")

    def test_display_table_receives_only_the_visible_columns(self):
        self.run_lisp("""
          (defcolumn a-col :name "a" :initial_value 1 :value_calculation (+ a 1))
          (defcolumn hidden-col :name "hidden" :initial_value 0 :visible #f
                     :value_calculation (+ hidden 1))
          (calculate-all *columns* 3)""")
        self.assertEqual(len(self.tables), 1)
        self.assertEqual(self.tables[0], [("a", ["1", "2", "3"], "right")])     # decimals 0, with commas

    def test_lag_default_before_the_first_row(self):
        self.run_lisp("""
          (defcolumn n-col :name "n" :initial_value 1 :value_calculation (+ (lag n 1) 1))
          (defcolumn back-col :name "back" :initial_value 0 :after n-col
                     :value_calculation (lag n 2 -1))
          (calculate-all *columns* 4)""")
        self.assertShows("(column-series back-col)", "#(0 -1 1 2)")

    def test_lag_without_a_default_before_the_first_row_is_an_error(self):
        self.run_lisp("""
          (defcolumn n-col :name "n" :initial_value 1 :value_calculation (+ (lag n 1) 1))
          (defcolumn bad-col :name "bad" :initial_value 0 :after n-col :value_calculation (lag n 2))""")
        self.assertLispError("(calculate-all *columns* 3)", "give lag a default")

    def test_after_orders_columns_by_dependency_not_declaration(self):
        self.run_lisp("""
          (defcolumn base-col :name "base" :initial_value 1 :value_calculation (+ base 1))
          (defcolumn derived-col :name "derived" :after base-col :initial_value 0
                     :value_calculation (* base 10))
          (calculate-all (reverse *columns*) 4)""")
        self.assertShows("(column-series derived-col)", "#(0 20 30 40)")

    def test_a_circular_dependency_is_reported(self):
        self.run_lisp("""
          (define c1 (make-column :name "c1" :initial_value 0 :value_calculation '(+ 1 1) :after '()))
          (define c2 (make-column :name "c2" :initial_value 0 :value_calculation '(+ 1 1) :after c1))
          (column-after-set! c1 c2)""")
        self.assertLispError("(calculate-all (list c1 c2) 3)", "circular or missing")

    def test_write_csv_writes_the_visible_columns(self):
        self.run_lisp("""
          (defcolumn n-col :name "n" :initial_value 0 :value_calculation (+ n 1))
          (calculate-all *columns* 3)""")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out.csv")
            self.run_lisp('(write-csv "%s" *columns*)' % path)
            with open(path) as f:
                lines = f.read().split()
        self.assertEqual(lines[0], "n")
        self.assertEqual(lines[1:], ["0", "1", "2"])


if __name__ == "__main__":
    unittest.main()
