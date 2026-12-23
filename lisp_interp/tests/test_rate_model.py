"""The two-factor rate model of term_structure_model.py: options on the 10-year note future (ZN), their Monte Carlo pricer and
calibration, options on SOFR futures, and the paths that start on the market's curve, with what they are made of; the note-option-rows
library function; and the builtins (simulate-rate-paths, calibrate-rate-model, ...) that bring them to Lisp.

The numbers that can be worked out by hand are (Bachelier's formula, discount factors, a note's price and duration, the
variances of the simulated factors); the rest are checked as the model's own promises: no volatility gives the
discounted intrinsic value, prices rise with volatility, a price made by the model is fitted back to the volatility
that made it."""

import os

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

sys.path.insert(0, os.path.join(HERE, "..", "term_structure"))
import lisp_rates  # noqa: E402
import term_structure_model as model  # noqa: E402

# A curve of monthly forward rates, 4% for the first month and rising to 5.5%.
FORWARDS = 0.04 + 0.015 * (1 - np.exp(-np.arange(1, 361) / 60.0))

DAYS_PER_YEAR = 365.0
FUTURES_PRICE = 105.5
STRIKES = [103.5, 104.5, 105.5, 106.5, 107.5]
EXPIRY_DAYS = [36, 70]


def synthetic_options(sigma1, sigma2, days=EXPIRY_DAYS, strikes=STRIKES, n_paths=4000, seed=42, **choices):
    """Calls and puts at each strike and expiry, whose market prices are the model's own at these volatilities."""
    options = []
    for expiry in days:
        for strike in strikes:
            for kind in ("call", "put"):
                options.append({"type": kind, "strike": strike, "expiry_years": expiry / DAYS_PER_YEAR,
                                "futures_price": FUTURES_PRICE, "market_price": 0.0})
    prices = model.price_note_future_options_mc(FORWARDS, options, sigma1, sigma2, n_paths=n_paths, seed=seed, **choices)
    for option, price in zip(options, prices):
        option["market_price"] = float(price)
    return options


class TestBachelier(unittest.TestCase):
    """The formula that puts the options of different futures on one footing (volatility in price points a year)."""

    def test_an_option_at_the_money_is_worth_a_fraction_of_the_spread(self):
        discount, vol, years = 0.99, 7.0, 0.1
        expected = discount * vol * math.sqrt(years) / math.sqrt(2 * math.pi)
        self.assertAlmostEqual(model._bachelier_price("call", 105.0, 105.0, vol, years, discount), expected, places=12)
        self.assertAlmostEqual(model._bachelier_price("put", 105.0, 105.0, vol, years, discount), expected, places=12)

    def test_a_call_less_a_put_is_the_discounted_forward_less_strike(self):
        for strike in (100.0, 105.0, 111.0):
            call = model._bachelier_price("call", 105.0, strike, 6.0, 0.25, 0.98)
            put = model._bachelier_price("put", 105.0, strike, 6.0, 0.25, 0.98)
            self.assertAlmostEqual(call - put, 0.98 * (105.0 - strike), places=10)

    def test_a_far_option_is_worth_its_intrinsic_value_or_nothing(self):
        self.assertAlmostEqual(model._bachelier_price("call", 120.0, 100.0, 1.0, 0.1, 0.9), 0.9 * 20.0, places=9)
        self.assertAlmostEqual(model._bachelier_price("call", 100.0, 120.0, 1.0, 0.1, 0.9), 0.0, places=9)

    def test_vega_is_the_change_in_price_for_a_point_of_volatility(self):
        for strike in (103.0, 105.0, 107.0):
            up = model._bachelier_price("call", 105.0, strike, 6.001, 0.2, 0.97)
            down = model._bachelier_price("call", 105.0, strike, 5.999, 0.2, 0.97)
            self.assertAlmostEqual(model._bachelier_vega(105.0, strike, 6.0, 0.2, 0.97), (up - down) / 0.002, places=6)

    def test_the_implied_volatility_gives_the_price_back(self):
        for kind in ("call", "put"):
            for strike in (102.0, 105.0, 108.0):
                price = model._bachelier_price(kind, 105.0, strike, 6.5, 0.15, 0.98)
                vol = model._implied_normal_vol(kind, price, 105.0, strike, 0.15, 0.98)
                self.assertAlmostEqual(vol, 6.5, places=6)

    def test_a_price_at_or_below_the_intrinsic_value_has_no_volatility(self):
        self.assertTrue(math.isnan(model._implied_normal_vol("call", 0.98 * 5.0, 105.0, 100.0, 0.1, 0.98)))
        self.assertTrue(math.isnan(model._implied_normal_vol("call", 0.5 * 0.98 * 5.0, 105.0, 100.0, 0.1, 0.98)))
        self.assertTrue(math.isnan(model._implied_normal_vol("put", 0.0, 105.0, 100.0, 0.1, 0.98)))


class TestMarketDiscountFactors(unittest.TestCase):

    def test_a_flat_curve_discounts_a_month_at_a_time(self):
        flat = np.full(360, 0.12)                                  # 1% a month
        np.testing.assert_allclose(model._market_discount_factors(flat, [0.0, 1.0, 2.5]),
                                   [1.0, 1.01 ** -12, 1.01 ** -30], rtol=1e-12)

    def test_between_month_ends_the_log_of_the_factor_is_on_a_straight_line(self):
        flat = np.full(360, 0.12)
        np.testing.assert_allclose(model._market_discount_factors(flat, [1 / 24, 5.5 / 12]),
                                   [1.01 ** -0.5, 1.01 ** -5.5], rtol=1e-12)

    def test_each_months_forward_rate_discounts_its_own_month(self):
        forwards = np.array([0.12, 0.24, 0.0] + [0.0] * 357)
        np.testing.assert_allclose(model._market_discount_factors(forwards, [1 / 12, 2 / 12, 3 / 12]),
                                   [1 / 1.01, 1 / (1.01 * 1.02), 1 / (1.01 * 1.02)], rtol=1e-12)

    def test_the_curve_must_reach_as_far_as_the_dates(self):
        with self.assertRaises(ValueError) as caught:
            model._market_discount_factors(np.full(120, 0.05), [9.0, 10.5])
        self.assertIn("ends at 10.0 years", str(caught.exception))
        model._market_discount_factors(np.full(120, 0.05), [10.0])            # exactly as far is enough


class TestTheNote(unittest.TestCase):
    """The note the future is taken to be: its cash flows, its par coupon on the forward curve, its price and duration."""

    def test_a_note_pays_every_six_months_back_from_its_maturity(self):
        np.testing.assert_allclose(model._note_cash_flow_times(6.75), 0.25 + 0.5 * np.arange(14))
        np.testing.assert_allclose(model._note_cash_flow_times(1.0), [0.5, 1.0])
        np.testing.assert_allclose(model._note_cash_flow_times(0.3), [0.3])
        np.testing.assert_allclose(model._note_cash_flow_times(7.0), 0.5 * np.arange(1, 15))
        self.assertEqual(len(model._note_cash_flow_times(float(np.nextafter(3.5, 4.0)))), 7)   # a hair over 3.5 years: 7 coupons

    def test_the_cash_flows_are_the_coupons_and_the_face_value(self):
        np.testing.assert_allclose(model._note_cash_flows(1.0, 0.05), [2.5, 102.5])
        np.testing.assert_allclose(model._note_cash_flows(0.3, 0.05), [102.5])

    def test_the_par_coupon_on_a_flat_curve_is_what_the_geometric_series_says(self):
        monthly = 0.06
        times = model._note_cash_flow_times(6.75)
        discount = [(1 + monthly / 12) ** (-12 * t) for t in times]
        expected = 2 * (1 - discount[-1]) / sum(discount)
        for expiry in (0.1, 0.5):
            self.assertAlmostEqual(model.curve_par_yield(np.full(360, monthly), expiry, 6.75), expected, places=10)

    def test_the_note_with_its_par_coupon_is_worth_par_where_the_curve_is_the_markets(self):
        for expiry in (0.1, 0.4):
            coupon = model.curve_par_yield(FORWARDS, expiry, 6.75)
            price = model._note_prices_at_expiry(FORWARDS, expiry, np.zeros(1), np.zeros(1), 1.0, 6.75, coupon)
            self.assertAlmostEqual(float(price[0]), 100.0, places=9)

    def test_the_price_falls_with_the_deviations_by_the_closed_form(self):
        # A 1-year note, 5% coupon, on a flat 6% (monthly) curve, 3 months from now.
        monthly, expiry = 0.06, 0.25
        delta_r, delta_theta = np.array([0.0, 0.01, -0.02]), np.array([0.0, 0.005, 0.01])
        for a in (1.0, 2.5):
            got = model._note_prices_at_expiry(np.full(360, monthly), expiry, delta_r, delta_theta, a, 1.0, 0.05)
            for path in range(3):
                expected = 0.0
                for t, flow in ((0.5, 2.5), (1.0, 102.5)):
                    b_of_t = (1 - math.exp(-a * t)) / a
                    a_of_t = t - b_of_t
                    expected += flow * (1 + monthly / 12) ** (-12 * t) * math.exp(-delta_theta[path] * a_of_t - delta_r[path] * b_of_t)
                self.assertAlmostEqual(float(got[path]), expected, places=9)

    def test_the_long_end_follows_theta_and_the_short_end_follows_r(self):
        # A rise in r alone moves the price less than the same rise in theta, as theta lasts.
        base = model._note_prices_at_expiry(FORWARDS, 0.1, np.zeros(1), np.zeros(1), 1.0, 6.75, 0.05)
        r_up = model._note_prices_at_expiry(FORWARDS, 0.1, np.array([0.01]), np.zeros(1), 1.0, 6.75, 0.05)
        theta_up = model._note_prices_at_expiry(FORWARDS, 0.1, np.zeros(1), np.array([0.01]), 1.0, 6.75, 0.05)
        self.assertLess(theta_up[0], r_up[0])
        self.assertLess(r_up[0], base[0])

    def test_the_duration_is_the_percent_fall_for_a_parallel_rise_in_rates(self):
        expiry = 0.1
        coupon = model.curve_par_yield(FORWARDS, expiry, 6.75)
        duration = model._note_duration(FORWARDS, expiry, 6.75, coupon)
        shift = 1e-5                                  # r and theta both up by this: every forward rate is
        up = model._note_prices_at_expiry(FORWARDS, expiry, np.array([shift]), np.array([shift]), 1.0, 6.75, coupon)[0]
        down = model._note_prices_at_expiry(FORWARDS, expiry, np.array([-shift]), np.array([-shift]), 1.0, 6.75, coupon)[0]
        self.assertAlmostEqual(duration, -(up - down) / (2 * shift) / 100.0, places=6)
        self.assertGreater(duration, 5.0)
        self.assertLess(duration, 6.75)


class TestTheSimulation(unittest.TestCase):

    def test_with_no_volatility_the_factors_stay_where_the_curve_has_them(self):
        found = model._simulate_deviations([10, 40], 0.0, 0.0, 1.0, 0.15, 100, 7)
        for day in (10, 40):
            delta_r, delta_theta, adjustment = found[day]
            np.testing.assert_array_equal(delta_r, 0.0)
            np.testing.assert_array_equal(delta_theta, 0.0)
            np.testing.assert_array_equal(adjustment, 1.0)

    def test_every_path_has_a_mirror_image_so_the_averages_are_zero(self):
        delta_r, delta_theta, _ = model._simulate_deviations([60], 0.01, 0.012, 1.0, 0.15, 1000, 3)[60]
        self.assertEqual(len(delta_r), 1000)
        self.assertAlmostEqual(float(delta_r.mean()), 0.0, places=14)
        self.assertAlmostEqual(float(delta_theta.mean()), 0.0, places=14)
        np.testing.assert_allclose(delta_r[:500], -delta_r[500:], atol=1e-15)

    def test_an_odd_number_of_paths_is_rounded_up_to_an_even_number(self):
        self.assertEqual(len(model._simulate_deviations([5], 0.01, 0.01, 1.0, 0.15, 11, 3)[5][0]), 12)

    def test_the_variances_are_those_of_the_discrete_steps(self):
        a, b, sigma1, sigma2, days = 1.3, 0.2, 0.015, 0.011, 90
        dt = 1 / DAYS_PER_YEAR
        # x(k+1) = F x(k) + noise: the covariance of x = (delta_r, delta_theta) grows by F S F' + Q a day at a time.
        step = np.array([[1 - a * dt, a * dt], [0.0, 1 - b * dt]])
        noise = np.diag([sigma1 ** 2 * dt, sigma2 ** 2 * dt])
        covariance = np.zeros((2, 2))
        for _ in range(days):
            covariance = step @ covariance @ step.T + noise
        delta_r, delta_theta, _ = model._simulate_deviations([days], sigma1, sigma2, a, b, 400000, 11)[days]
        # (enough paths, 200000 and their mirror images, that a year of 360 days instead of 365 would show)
        # The shocks are independent: r and theta are correlated only because r is drawn towards theta.
        self.assertAlmostEqual(float(np.var(delta_r)) / covariance[0, 0], 1.0, delta=0.008)
        self.assertAlmostEqual(float(np.var(delta_theta)) / covariance[1, 1], 1.0, delta=0.008)
        correlation = covariance[0, 1] / math.sqrt(covariance[0, 0] * covariance[1, 1])
        self.assertAlmostEqual(float(np.corrcoef(delta_r, delta_theta)[0, 1]), correlation, delta=0.008)

    def test_the_discount_adjustment_is_the_exponential_of_minus_the_rate_over_the_days(self):
        found = model._simulate_deviations([1, 2, 3], 0.01, 0.01, 1.0, 0.15, 200, 5)
        dt = 1 / DAYS_PER_YEAR
        np.testing.assert_array_equal(found[1][2], 1.0)                       # r has not yet moved on the first day
        np.testing.assert_allclose(found[2][2], np.exp(-found[1][0] * dt), rtol=1e-14)
        np.testing.assert_allclose(found[3][2], np.exp(-(found[1][0] + found[2][0]) * dt), rtol=1e-14)

    def test_a_day_has_the_same_values_whatever_later_days_are_wanted(self):
        short = model._simulate_deviations([30], 0.01, 0.012, 1.0, 0.15, 300, 9)[30]
        long = model._simulate_deviations([30, 80], 0.01, 0.012, 1.0, 0.15, 300, 9)[30]
        for one, other in zip(short, long):
            np.testing.assert_array_equal(one, other)

    def test_the_same_seed_gives_the_same_paths_and_another_does_not(self):
        first = model._simulate_deviations([20], 0.01, 0.01, 1.0, 0.15, 200, 1)[20][0]
        again = model._simulate_deviations([20], 0.01, 0.01, 1.0, 0.15, 200, 1)[20][0]
        other = model._simulate_deviations([20], 0.01, 0.01, 1.0, 0.15, 200, 2)[20][0]
        np.testing.assert_array_equal(first, again)
        self.assertFalse(np.array_equal(first, other))

    def test_the_volatilities_scale_the_same_random_numbers(self):
        small = model._simulate_deviations([40], 0.0, 0.01, 1.0, 0.15, 200, 4)[40][1]
        large = model._simulate_deviations([40], 0.0, 0.02, 1.0, 0.15, 200, 4)[40][1]
        np.testing.assert_allclose(large, 2 * small, rtol=1e-12)

    def test_the_expiry_is_a_day_count_of_at_least_one(self):
        self.assertEqual(model._expiry_day({"expiry_years": 36 / 365.0}), 36)
        self.assertEqual(model._expiry_day({"expiry_years": 0.0}), 1)
        self.assertEqual(model._expiry_day({"expiry_years": 0.5 / 365.0}), 1)
        self.assertEqual(model._expiry_day({"expiry_years": 36.4 / 365.0}), 36)
        self.assertEqual(model._expiry_day({"expiry_years": 36.6 / 365.0}), 37)


class TestThePricer(unittest.TestCase):

    def option(self, kind, strike, days, price=FUTURES_PRICE):
        return {"type": kind, "strike": strike, "expiry_years": days / DAYS_PER_YEAR, "futures_price": price}

    def test_with_no_volatility_an_option_is_worth_its_discounted_intrinsic_value(self):
        options = [self.option("call", 104.0, 36), self.option("put", 104.0, 36), self.option("call", 107.0, 70),
                   self.option("put", 107.0, 70)]
        prices = model.price_note_future_options_mc(FORWARDS, options, 0.0, 0.0, n_paths=100)
        for option, price in zip(options, prices):
            discount = model._market_discount_factors(FORWARDS, [option["expiry_years"]])[0]
            intrinsic = max(FUTURES_PRICE - option["strike"], 0) if option["type"] == "call" else max(option["strike"] - FUTURES_PRICE, 0)
            self.assertAlmostEqual(float(price), discount * intrinsic, places=12)

    def test_the_prices_are_the_average_discounted_payoff_of_the_scaled_note_price(self):
        # The pricer again, from the pieces: deviations, the note at expiry, scaled to average 1, the payoff, the discount.
        days, strike = 50, 105.0
        expiry = days / DAYS_PER_YEAR
        sigma1, sigma2, a, b = 0.012, 0.011, 1.2, 0.2
        delta_r, delta_theta, adjustment = model._simulate_deviations([days], sigma1, sigma2, a, b, 2000, 5)[days]
        coupon = model.curve_par_yield(FORWARDS, expiry, 6.75)
        note = model._note_prices_at_expiry(FORWARDS, expiry, delta_r, delta_theta, a, 6.75, coupon)
        futures = FUTURES_PRICE * note / note.mean()
        discount = model._market_discount_factors(FORWARDS, [expiry])[0] * adjustment
        for kind, payoff in (("call", np.maximum(futures - strike, 0)), ("put", np.maximum(strike - futures, 0))):
            price = model.price_note_future_options_mc(FORWARDS, [self.option(kind, strike, days)], sigma1, sigma2,
                                                       a=a, b=b, n_paths=2000, seed=5)[0]
            self.assertAlmostEqual(float(price), float(np.mean(discount * payoff)), places=12)

    def test_the_price_of_a_future_that_cannot_fall_below_zero_is_its_discounted_expected_value(self):
        # A call struck at 0 is the future itself, paid for now: worth its price today, discounted from the expiry.
        price = model.price_note_future_options_mc(FORWARDS, [self.option("call", 0.0, 60)], 0.01, 0.012, n_paths=20000)[0]
        discount = model._market_discount_factors(FORWARDS, [60 / DAYS_PER_YEAR])[0]
        self.assertAlmostEqual(float(price) / (discount * FUTURES_PRICE), 1.0, delta=0.002)

    def test_a_call_less_a_put_is_the_discounted_future_less_the_strike(self):
        days = 60
        discount = model._market_discount_factors(FORWARDS, [days / DAYS_PER_YEAR])[0]
        for strike in (103.0, 105.5, 108.0):
            call, put = model.price_note_future_options_mc(
                FORWARDS, [self.option("call", strike, days), self.option("put", strike, days)], 0.01, 0.012, n_paths=20000)
            self.assertAlmostEqual(float(call - put), discount * (FUTURES_PRICE - strike), delta=0.01)

    def test_prices_rise_with_either_volatility(self):
        options = [self.option("call", 105.5, 36), self.option("put", 105.5, 36), self.option("call", 107.0, 70)]
        base = model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.01, n_paths=2000)
        more_theta = model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.012, n_paths=2000)
        more_r = model.price_note_future_options_mc(FORWARDS, options, 0.015, 0.01, n_paths=2000)
        self.assertTrue(np.all(more_theta > base))
        self.assertTrue(np.all(more_r > base))

    def test_the_level_volatility_matters_more_than_the_short_rates(self):
        options = [self.option("call", 105.5, 36)]
        base = model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.01, n_paths=4000)[0]
        short = model.price_note_future_options_mc(FORWARDS, options, 0.012, 0.01, n_paths=4000)[0]
        level = model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.012, n_paths=4000)[0]
        self.assertGreater(level - base, 2 * (short - base))

    def test_a_longer_option_is_worth_more_at_the_money(self):
        prices = model.price_note_future_options_mc(
            FORWARDS, [self.option("call", FUTURES_PRICE, d) for d in (10, 36, 70, 120)], 0.01, 0.012, n_paths=4000)
        self.assertTrue(np.all(np.diff(prices) > 0))

    def test_the_price_of_an_option_does_not_depend_on_the_others_asked_for(self):
        one = model.price_note_future_options_mc(FORWARDS, [self.option("call", 105.0, 36)], 0.01, 0.012, n_paths=500)[0]
        several = model.price_note_future_options_mc(
            FORWARDS, [self.option("call", 105.0, 36), self.option("put", 104.0, 70), self.option("call", 108.0, 36)],
            0.01, 0.012, n_paths=500)
        self.assertEqual(float(several[0]), float(one))

    def test_an_option_is_priced_on_the_future_it_is_on(self):
        low = model.price_note_future_options_mc(FORWARDS, [self.option("call", 105.0, 36, price=104.0)], 0.01, 0.012, n_paths=500)[0]
        high = model.price_note_future_options_mc(FORWARDS, [self.option("call", 105.0, 36, price=106.0)], 0.01, 0.012, n_paths=500)[0]
        self.assertLess(low, high)

    def test_the_note_can_be_any_maturity_and_coupon(self):
        # A shorter note moves less with the rates, and so its future's options are worth less.
        options = [self.option("call", FUTURES_PRICE, 36)]
        prices = [model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.012, n_paths=2000, ctd_maturity_years=m)[0]
                  for m in (2.0, 4.0, 6.75, 9.0)]
        self.assertTrue(np.all(np.diff(prices) > 0))
        # By default the coupon makes the note a par bond on the forward curve; giving that coupon changes nothing.
        coupon = model.curve_par_yield(FORWARDS, 36 / DAYS_PER_YEAR, 6.75)
        default = model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.012, n_paths=2000)[0]
        given = model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.012, n_paths=2000, ctd_coupon=coupon)[0]
        self.assertAlmostEqual(float(default), float(given), places=12)
        # A note of a smaller coupon lasts longer (a higher duration), and its future's options are worth more.
        low = model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.012, n_paths=2000, ctd_coupon=0.02)[0]
        self.assertGreater(float(low), float(default) + 1e-4)

    def test_the_volatility_of_a_price_is_about_the_notes_duration_times_its_yield_volatility(self):
        # With the short rate following the level (a large), all the yields move together by about sigma2 a year;
        # the future's price then moves by duration * price * sigma2 a year, in points.
        options = [self.option("call", FUTURES_PRICE, 36)]
        price = model.price_note_future_options_mc(FORWARDS, options, 0.0, 0.01, a=20.0, n_paths=40000)[0]
        discount = model._market_discount_factors(FORWARDS, [36 / DAYS_PER_YEAR])[0]
        vol = model._implied_normal_vol("call", float(price), FUTURES_PRICE, FUTURES_PRICE, 36 / DAYS_PER_YEAR, discount)
        coupon = model.curve_par_yield(FORWARDS, 36 / DAYS_PER_YEAR, 6.75)
        duration = model._note_duration(FORWARDS, 36 / DAYS_PER_YEAR, 6.75, coupon)
        # theta's own moves are over the weighted average of forwards (a factor a bit below the duration), so a range.
        ceiling = duration * FUTURES_PRICE * 0.01
        self.assertLess(vol, ceiling * 1.02)
        self.assertGreater(vol, ceiling * 0.7)


def par_yield_by_hand(monthly_rate, years):
    """The par yield of a note of this many years, on a flat curve of this monthly-compounded rate: its coupon, paid every
    six months, for which it is worth par."""
    discount = [(1 + monthly_rate / 12) ** (-6 * k) for k in range(1, int(round(2 * years)) + 1)]
    return 2 * (1 - discount[-1]) / sum(discount)


class TestPathsFromTheCurve(unittest.TestCase):
    """simulate_rate_paths: the model's paths around the market's curve, month by month."""

    def test_with_no_volatility_every_month_is_the_curve_as_it_is(self):
        flat = np.full(360, 0.06)
        years, short, yields = model.simulate_rate_paths(flat, 0.0, 0.0, 3, 4, seed=1)
        np.testing.assert_allclose(years, np.arange(37) / 12)
        np.testing.assert_allclose(short, 0.06, rtol=1e-12)
        np.testing.assert_allclose(yields, par_yield_by_hand(0.06, 10), rtol=1e-12)
        _, _, five = model.simulate_rate_paths(flat, 0.0, 0.0, 3, 4, seed=1, tenor_years=5)
        np.testing.assert_allclose(five, par_yield_by_hand(0.06, 5), rtol=1e-12)

    def test_the_paths_start_on_the_curve_and_average_to_it(self):
        years, short, yields = model.simulate_rate_paths(FORWARDS, 0.012, 0.012, 2, 100, seed=3)
        self.assertEqual(short.shape, (100, 25))
        self.assertEqual(yields.shape, (100, 25))
        np.testing.assert_allclose(short[:, 0], FORWARDS[0], rtol=1e-12)
        np.testing.assert_allclose(yields[:, 0], model.curve_par_yield(FORWARDS, 0.0, 10.0), rtol=1e-12)
        # the paths come in mirror images, so the short rate averages to the curve's forward rate (to a tenth of a basis point)
        np.testing.assert_allclose(short.mean(axis=0), FORWARDS[:25], atol=1e-5)
        self.assertGreater(short[:, 24].std(), 0.003)                  # and spreads out

    def test_the_rate_of_a_month_is_the_first_month_of_the_curve_the_factors_of_that_day_bend(self):
        years, short, yields = model.simulate_rate_paths(FORWARDS, 0.012, 0.014, 2, 50, seed=5, a=1.3, b=0.2)
        found = model._simulate_deviations([365, 730], 0.012, 0.014, 1.3, 0.2, 50, 5)
        delta_r, delta_theta, _ = found[730]
        h = 1 / 12
        b_of_h = (1 - math.exp(-1.3 * h)) / 1.3
        a_of_h = h - b_of_h
        expected = 12 * ((1 + FORWARDS[24] / 12) * np.exp(delta_theta * a_of_h + delta_r * b_of_h) - 1)       # a month's money, bent
        np.testing.assert_allclose(short[:, 24], expected, rtol=1e-12)
        np.testing.assert_allclose(short[:, 24], FORWARDS[24] + delta_r, atol=2e-3)                          # about forward + delta_r
        # one path's 10-year par yield, by hand: the market's discount factors from then, bent by the deviations
        path = 7
        times = 0.5 * np.arange(1, 21)
        discount = []
        for tau in times:
            b_of_tau = (1 - math.exp(-1.3 * tau)) / 1.3
            market = model._market_discount_factors(FORWARDS, [2.0 + tau])[0] / model._market_discount_factors(FORWARDS, [2.0])[0]
            discount.append(market * math.exp(-delta_theta[path] * (tau - b_of_tau) - delta_r[path] * b_of_tau))
        self.assertAlmostEqual(yields[path, 24], 2 * (1 - discount[-1]) / sum(discount), places=12)

    def test_the_yield_follows_the_level_factor(self):
        # With the short rate tied to the level (a large) and no noise of its own, every forward rate past the first weeks
        # moves with the level, and so does the 10-year yield: about one for one.
        years, short, yields = model.simulate_rate_paths(FORWARDS, 0.0, 0.01, 1, 4000, seed=2, a=20.0)
        _, delta_theta, _ = model._simulate_deviations([365], 0.0, 0.01, 20.0, 0.15, 4000, 2)[365]
        self.assertGreater(np.corrcoef(yields[:, 12], delta_theta)[0, 1], 0.99)
        slope = np.polyfit(delta_theta, yields[:, 12], 1)[0]
        self.assertGreater(slope, 0.95)
        self.assertLess(slope, 1.05)

    def test_the_seed_makes_the_same_paths_and_no_seed_new_ones(self):
        first = model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 1, 10, seed=8)
        again = model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 1, 10, seed=8)
        other = model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 1, 10)
        another = model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 1, 10)
        np.testing.assert_array_equal(first[1], again[1])
        self.assertFalse(np.array_equal(other[1], another[1]))

    def test_the_shortest_horizon_is_a_month(self):
        years, short, yields = model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 1 / 12, 4, seed=1)
        np.testing.assert_allclose(years, [0, 1 / 12])
        self.assertEqual(short.shape, (4, 2))

    def test_an_odd_number_of_paths_is_rounded_up(self):
        self.assertEqual(model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 1, 7, seed=1)[1].shape, (8, 13))

    def test_the_shortest_horizon_is_a_month_and_less_is_an_error(self):
        with self.assertRaises(ValueError) as caught:
            model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 0.0, 10)
        self.assertIn("at least a month", str(caught.exception))
        with self.assertRaises(ValueError):
            model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 0.03, 10)

    def test_a_curve_too_short_for_the_horizon_and_the_tenor_continues_at_its_last_rate(self):
        # 10 years of curve, a horizon of 10 years, and a tenor of 10: the yield in the last month needs a curve to year 20
        short = FORWARDS[:120]
        continued = np.concatenate([short, np.full(130, short[-1])])
        years, rates, yields = model.simulate_rate_paths(short, 0.0, 0.0, 10, 2, seed=1)
        np.testing.assert_allclose(rates[0], continued[:121], rtol=1e-12)                 # including month 120: the last rate again
        for month in (0, 60, 120):
            self.assertAlmostEqual(yields[0, month], model.curve_par_yield(continued, month / 12, 10.0), places=12)
        # a curve already long enough is used as it is
        long_enough = model.simulate_rate_paths(FORWARDS, 0.01, 0.01, 5, 6, seed=2)
        longer = model.simulate_rate_paths(np.concatenate([FORWARDS, np.full(50, 0.09)]), 0.01, 0.01, 5, 6, seed=2)
        np.testing.assert_array_equal(long_enough[1], longer[1])
        np.testing.assert_array_equal(long_enough[2], longer[2])

    def test_a_tenor_that_is_not_a_whole_number_of_months_needs_the_next_month_of_curve(self):
        years, rates, yields = model.simulate_rate_paths(FORWARDS[:100], 0.0, 0.0, 8, 2, seed=1, tenor_years=7.3)
        continued = np.concatenate([FORWARDS[:100], np.full(100, FORWARDS[99])])
        self.assertAlmostEqual(yields[0, 96], model.curve_par_yield(continued, 8.0, 7.3), places=12)

    def test_the_curve_is_continued_for_a_fractional_tenor_too(self):
        years, rates, yields = model.simulate_rate_paths(FORWARDS[:100], 0.0, 0.0, 8, 2, seed=1, tenor_years=7.5)
        continued = np.concatenate([FORWARDS[:100], np.full(100, FORWARDS[99])])
        self.assertAlmostEqual(yields[0, 96], model.curve_par_yield(continued, 8.0, 7.5), places=12)


class TestFactorPaths(unittest.TestCase):
    """simulate_rate_factors: the two random factors, month by month; the paths are these added to the market's curve."""

    def test_the_factors_start_at_zero_and_are_the_simulators_values_on_each_months_day(self):
        years, delta_r, delta_theta = model.simulate_rate_factors(0.012, 0.014, 2, 10, seed=5, a=1.3, b=0.2)
        np.testing.assert_allclose(years, np.arange(25) / 12)
        self.assertEqual(delta_r.shape, (10, 25))
        np.testing.assert_array_equal(delta_r[:, 0], 0.0)
        np.testing.assert_array_equal(delta_theta[:, 0], 0.0)
        days = [round(month * 365 / 12) for month in range(1, 25)]
        found = model._simulate_deviations(days, 0.012, 0.014, 1.3, 0.2, 10, 5)
        for month in (1, 2, 12, 24):
            np.testing.assert_array_equal(delta_r[:, month], found[days[month - 1]][0])
            np.testing.assert_array_equal(delta_theta[:, month], found[days[month - 1]][1])

    def test_with_no_volatility_they_stay_at_zero(self):
        _, delta_r, delta_theta = model.simulate_rate_factors(0.0, 0.0, 1, 4, seed=1)
        np.testing.assert_array_equal(delta_r, 0.0)
        np.testing.assert_array_equal(delta_theta, 0.0)

    def test_the_seed_the_rounding_and_the_horizon(self):
        first = model.simulate_rate_factors(0.01, 0.01, 1, 6, seed=3)
        again = model.simulate_rate_factors(0.01, 0.01, 1, 6, seed=3)
        other = model.simulate_rate_factors(0.01, 0.01, 1, 6)
        np.testing.assert_array_equal(first[1], again[1])
        self.assertFalse(np.array_equal(first[1], other[1]))
        self.assertEqual(model.simulate_rate_factors(0.01, 0.01, 1, 7, seed=1)[1].shape, (8, 13))
        with self.assertRaises(ValueError) as caught:
            model.simulate_rate_factors(0.01, 0.01, 0.0, 4)
        self.assertIn("at least a month", str(caught.exception))

    def test_the_paths_of_the_curve_are_these_factors_added_to_it(self):
        years, delta_r, delta_theta = model.simulate_rate_factors(0.012, 0.014, 3, 10, seed=5, a=1.3, b=0.2)
        _, short, yields = model.simulate_rate_paths(FORWARDS, 0.012, 0.014, 3, 10, seed=5, a=1.3, b=0.2)
        for path, month in ((0, 0), (4, 12), (9, 36)):
            on_date = model.rate_curve_on_date(FORWARDS, month, delta_r[path, month], delta_theta[path, month], a=1.3)[2]
            self.assertAlmostEqual(short[path, month], on_date[0], places=14)
        np.testing.assert_allclose(short, FORWARDS[:37] + delta_r, atol=2e-3)                      # (the rate plus delta_r, about)
        for month in (0, 12, 36):
            np.testing.assert_allclose(yields[:, month], model._par_yields_at_expiry(
                FORWARDS, month / 12, delta_r[:, month], delta_theta[:, month], 1.3, 10), rtol=1e-14)


class TestTheCurveOnADate(unittest.TestCase):
    """rate_curve_on_date: today's curve for the dates from then on, bent by a path's factors on that date."""

    def test_with_no_factors_it_is_todays_curve_from_that_date(self):
        months, today, on_date = model.rate_curve_on_date(FORWARDS, 24, 0.0, 0.0)
        np.testing.assert_array_equal(months, np.arange(1, 337))
        np.testing.assert_array_equal(today, FORWARDS[24:])
        np.testing.assert_allclose(on_date, today, rtol=1e-10)

    def test_the_short_end_follows_delta_r_and_the_long_end_delta_theta(self):
        a, delta_r, delta_theta = 1.3, 0.004, -0.007
        months, today, on_date = model.rate_curve_on_date(FORWARDS, 12, delta_r, delta_theta, a=a)
        factor = lambda tau: (-delta_theta * (tau - (1 - math.exp(-a * tau)) / a)) - delta_r * (1 - math.exp(-a * tau)) / a   # minus the bend's integral

        for month in (1, 2, 7, 25, 120, 300):
            # a month's money grows by 1 + rate / 12: today's rate, and the bend's integral over the month (continuous form)
            tau0, tau1 = (month - 1) / 12, month / 12
            grown = (1 + FORWARDS[12 + month - 1] / 12) * math.exp(factor(tau0) - factor(tau1))
            self.assertAlmostEqual(on_date[month - 1], 12 * (grown - 1), places=13)
        # near the date the curve is bent about delta_r, and far out about delta_theta
        self.assertAlmostEqual(on_date[0] - today[0], delta_r, delta=1e-3)
        self.assertAlmostEqual(on_date[-1] - today[-1], delta_theta, delta=1e-4)

    def test_the_first_month_is_the_short_rate_of_the_path(self):
        years, delta_r, delta_theta = model.simulate_rate_factors(0.012, 0.014, 3, 6, seed=2)
        _, short, _ = model.simulate_rate_paths(FORWARDS, 0.012, 0.014, 3, 6, seed=2)
        for path, month in ((0, 5), (3, 30), (5, 36)):
            _, _, on_date = model.rate_curve_on_date(FORWARDS, month, delta_r[path, month], delta_theta[path, month])
            self.assertAlmostEqual(on_date[0], short[path, month], places=14)

    def test_its_par_yield_is_the_paths(self):
        years, delta_r, delta_theta = model.simulate_rate_factors(0.019, 0.012, 5, 4, seed=3, a=2.75)
        _, _, yields = model.simulate_rate_paths(FORWARDS, 0.019, 0.012, 5, 4, seed=3, a=2.75)
        for path, month in ((1, 24), (2, 36), (3, 60)):
            _, _, on_date = model.rate_curve_on_date(FORWARDS, month, delta_r[path, month], delta_theta[path, month], a=2.75, months=200)
            discount = np.cumprod(1 / (1 + on_date / 12))
            at_coupons = discount[5::6][:20]                                      # months 6, 12, ... 120
            par = 2 * (1 - at_coupons[-1]) / at_coupons.sum()
            self.assertAlmostEqual(par, yields[path, month], places=12)

    def test_months_gives_a_longer_or_shorter_curve_and_a_short_one_continues(self):
        self.assertEqual(len(model.rate_curve_on_date(FORWARDS, 60, 0.0, 0.0, months=24)[0]), 24)
        months, today, _ = model.rate_curve_on_date(FORWARDS[:100], 90, 0.0, 0.0, months=30)
        np.testing.assert_array_equal(today[:10], FORWARDS[90:100])
        np.testing.assert_array_equal(today[10:], FORWARDS[99])
        with self.assertRaises(ValueError) as caught:
            model.rate_curve_on_date(FORWARDS, 360, 0.0, 0.0)
        self.assertIn("nothing after month 360", str(caught.exception))
        months, today, on_date = model.rate_curve_on_date(FORWARDS, 359, 0.0, 0.0)      # one month is a curve
        self.assertEqual((list(months), list(today)), ([1], [FORWARDS[359]]))


class TestMortgageRatePaths(unittest.TestCase):

    def test_a_mortgage_rate_is_the_yield_of_the_same_paths_and_a_spread(self):
        years, short, underlying, mortgage = model.simulate_mortgage_rate_paths(FORWARDS, 0.012, 0.014, 3, 10, 0.0175, seed=4, a=1.3, b=0.2)
        expected = model.simulate_rate_paths(FORWARDS, 0.012, 0.014, 3, 10, seed=4, a=1.3, b=0.2)
        np.testing.assert_array_equal(years, expected[0])
        np.testing.assert_array_equal(short, expected[1])
        np.testing.assert_array_equal(underlying, expected[2])
        np.testing.assert_allclose(mortgage, expected[2] + 0.0175, rtol=1e-14)

    def test_the_tenor_is_chosen_and_the_first_month_is_the_curves_yield_and_the_spread(self):
        _, _, underlying, mortgage = model.simulate_mortgage_rate_paths(FORWARDS, 0.012, 0.014, 2, 4, 0.02, seed=1, tenor_years=7)
        np.testing.assert_allclose(underlying[:, 0], model.curve_par_yield(FORWARDS, 0.0, 7.0), rtol=1e-12)
        np.testing.assert_allclose(mortgage[:, 0], model.curve_par_yield(FORWARDS, 0.0, 7.0) + 0.02, rtol=1e-12)


class TestTheComparison(unittest.TestCase):

    def test_the_rows_are_the_options_with_what_the_market_and_the_model_say(self):
        options = synthetic_options(0.01, 0.012, days=[36], strikes=[104.5, 106.5], n_paths=2000)
        rows = model.note_option_comparison(FORWARDS, options, 0.01, 0.012, n_paths=2000)
        self.assertEqual(len(rows), 4)
        for row, option in zip(rows, options):
            for key in ("type", "strike", "expiry_years", "futures_price", "market_price"):
                self.assertEqual(row[key], option[key])
            self.assertAlmostEqual(row["model_price"], option["market_price"], places=12)
            self.assertAlmostEqual(row["error"], 0.0, places=7)
            self.assertAlmostEqual(row["model_vol"], row["market_vol"], places=6)

    def test_the_volatilities_are_in_price_points_and_in_basis_points_of_yield(self):
        options = synthetic_options(0.01, 0.012, days=[36], strikes=[105.5], n_paths=2000)[:1]
        row = model.note_option_comparison(FORWARDS, options, 0.01, 0.012, n_paths=2000)[0]
        discount = model._market_discount_factors(FORWARDS, [36 / DAYS_PER_YEAR])[0]
        self.assertAlmostEqual(row["market_vol"], model._implied_normal_vol(
            "call", options[0]["market_price"], FUTURES_PRICE, 105.5, 36 / DAYS_PER_YEAR, discount), places=9)
        self.assertAlmostEqual(row["market_yield_vol"], 1e4 * row["market_vol"] / (FUTURES_PRICE * row["duration"]), places=9)
        self.assertAlmostEqual(row["model_yield_vol"], 1e4 * row["model_vol"] / (FUTURES_PRICE * row["duration"]), places=9)
        low = model.note_option_comparison(FORWARDS, options, 0.01, 0.012, n_paths=2000, ctd_coupon=0.02)[0]
        self.assertAlmostEqual(low["duration"], model._note_duration(FORWARDS, 36 / 365.0, 6.75, 0.02), places=12)
        self.assertGreater(low["duration"], row["duration"])
        self.assertGreater(row["market_yield_vol"], 50)               # basis points a year: the order of the market's
        self.assertLess(row["market_yield_vol"], 200)

    def test_the_error_is_the_relative_error_of_the_volatility(self):
        options = synthetic_options(0.01, 0.012, days=[36], strikes=[105.5], n_paths=2000)[:1]
        row = model.note_option_comparison(FORWARDS, options, 0.01, 0.0144, n_paths=2000)[0]     # 20% too much sigma2
        self.assertAlmostEqual(row["error"], (row["model_vol"] - row["market_vol"]) / row["market_vol"], places=12)
        self.assertGreater(row["error"], 0.1)


class TestCalibration(unittest.TestCase):

    def test_a_volatility_that_made_the_prices_is_found_again(self):
        options = synthetic_options(0.01, 0.0113)
        fit = model.calibrate_to_note_options(FORWARDS, options, sigma2=0.02, n_paths=4000)
        self.assertAlmostEqual(fit["sigma2"], 0.0113, delta=2e-5)
        self.assertLess(fit["error"], 1e-3)
        self.assertEqual(fit["options_used"], len(options))
        self.assertGreater(fit["evaluations"], 5)

    def test_the_parameters_not_fitted_keep_their_values(self):
        options = synthetic_options(0.014, 0.0113)
        fit = model.calibrate_to_note_options(FORWARDS, options, sigma1=0.014, a=1.0, b=0.15, n_paths=4000)
        self.assertEqual((fit["a"], fit["b"], fit["sigma1"]), (1.0, 0.15, 0.014))

    def test_two_parameters_can_be_fitted_together(self):
        options = synthetic_options(0.014, 0.0113)
        fit = model.calibrate_to_note_options(FORWARDS, options, fit=("sigma1", "sigma2"), sigma1=0.02, sigma2=0.02, n_paths=4000)
        self.assertLess(fit["error"], 2e-3)
        prices = model.price_note_future_options_mc(FORWARDS, options, fit["sigma1"], fit["sigma2"], n_paths=4000)
        np.testing.assert_allclose(prices, [o["market_price"] for o in options], rtol=0.02)

    def test_the_mean_reversion_speed_of_the_level_can_be_fitted_too(self):
        options = synthetic_options(0.01, 0.0113, b=0.8, days=[70, 120], n_paths=4000)
        fit = model.calibrate_to_note_options(FORWARDS, options, fit=("b",), b=0.15, sigma2=0.0113, n_paths=4000)
        self.assertGreater(fit["b"], 0.4)                              # from 0.15 towards the 0.8 that made the prices
        self.assertEqual(fit["sigma2"], 0.0113)

    def test_the_fit_is_not_thrown_by_prices_that_are_a_little_off(self):
        options = synthetic_options(0.01, 0.0113)
        rng = np.random.default_rng(1)
        for option in options:
            option["market_price"] *= 1 + 0.02 * rng.standard_normal()
        fit = model.calibrate_to_note_options(FORWARDS, options, sigma2=0.02, n_paths=4000)
        self.assertAlmostEqual(fit["sigma2"], 0.0113, delta=6e-4)

    def search_only_at_the_start(self):
        """Makes the search of calibrate_to_note_options a look at its starting point, returning where that is and how it fares."""
        starts = []

        def look(objective, start, **keywords):
            starts.append(np.array(start))
            return np.array(start), objective(np.array(start))

        patcher = mock.patch.object(model, "_nelder_mead", look)
        patcher.start()
        self.addCleanup(patcher.stop)
        return starts

    def test_the_search_starts_from_the_values_given_for_the_parameters_to_fit(self):
        starts = self.search_only_at_the_start()
        options = synthetic_options(0.01, 0.0113)
        fit = model.calibrate_to_note_options(FORWARDS, options, fit=("sigma1", "sigma2"), sigma1=0.02, sigma2=0.03,
                                           a=1.7, n_paths=1000)
        np.testing.assert_allclose(np.exp(starts[0]), [0.02, 0.03])
        self.assertAlmostEqual(fit["sigma1"], 0.02, places=12)
        self.assertAlmostEqual(fit["sigma2"], 0.03, places=12)
        self.assertEqual(fit["a"], 1.7)

    def test_the_error_is_the_root_mean_square_of_the_prices_off_in_units_of_volatility(self):
        # At a place of the search's choosing, by hand: each option's price error over its vega times its volatility.
        self.search_only_at_the_start()
        options = synthetic_options(0.01, 0.0113, days=[36, 70], strikes=[104.5, 105.5, 106.5])
        for option in options:
            option["market_price"] *= 1.03
        fit = model.calibrate_to_note_options(FORWARDS, options, sigma1=0.01, sigma2=0.0125, n_paths=4000)
        prices = model.price_note_future_options_mc(FORWARDS, options, 0.01, 0.0125, n_paths=4000)
        errors = []
        for option, price in zip(options, prices):
            years = option["expiry_years"]
            discount = model._market_discount_factors(FORWARDS, [years])[0]
            vol = model._implied_normal_vol(option["type"], option["market_price"], FUTURES_PRICE, option["strike"], years, discount)
            vega = model._bachelier_vega(FUTURES_PRICE, option["strike"], vol, years, discount)
            errors.append((price - option["market_price"]) / (vega * vol))
        self.assertAlmostEqual(fit["error"], math.sqrt(np.mean(np.square(errors))), places=12)

    def test_the_fitted_error_is_the_root_mean_square_of_the_volatility_errors(self):
        options = synthetic_options(0.01, 0.0113)
        for option in options:
            option["market_price"] *= 1.03
        fit = model.calibrate_to_note_options(FORWARDS, options, n_paths=4000)
        rows = model.note_option_comparison(FORWARDS, options, fit["sigma1"], fit["sigma2"], n_paths=4000)
        errors = np.array([r["error"] for r in rows])
        self.assertAlmostEqual(fit["error"], float(np.sqrt(np.mean(errors ** 2))), delta=0.15 * fit["error"])

    def test_options_with_no_volatility_or_far_from_the_money_or_too_soon_are_left_out(self):
        options = synthetic_options(0.01, 0.0113, days=[36], strikes=[105.5, 112.0])
        self.assertEqual(len(model._usable_note_options(FORWARDS, options, 10 / 365.0, 2.0)[0]), 2)       # 112 is 6 st.dev. out
        self.assertEqual(len(model._usable_note_options(FORWARDS, options, 10 / 365.0, 10.0)[0]), 4)
        self.assertEqual(len(model._usable_note_options(FORWARDS, options, 40 / 365.0, 10.0)[0]), 0)      # 36 days is too soon
        broke = dict(options[0], market_price=0.0)                                                          # nothing to speak of
        self.assertEqual(len(model._usable_note_options(FORWARDS, [broke], 10 / 365.0, float("inf"))[0]), 0)
        self.assertEqual(len(model._usable_note_options(FORWARDS, [broke], 10 / 365.0, 2.0)[0]), 0)
        below = dict(options[0], strike=100.0, type="call", market_price=3.0)                               # below intrinsic
        self.assertEqual(len(model._usable_note_options(FORWARDS, [below], 10 / 365.0, 20.0)[0]), 0)

    def test_the_weights_turn_a_price_error_into_a_volatility_error(self):
        option = synthetic_options(0.01, 0.0113, days=[36], strikes=[105.5])[0]
        usable, weights = model._usable_note_options(FORWARDS, [option], 10 / 365.0, 2.0)
        discount, vol, weight, moneyness = model._market_view(FORWARDS, option)
        self.assertAlmostEqual(weights[0], weight)
        bumped = model._bachelier_price("call", FUTURES_PRICE, 105.5, vol * 1.01, 36 / 365.0, discount) - option["market_price"]
        self.assertAlmostEqual(bumped * weight, 0.01, places=3)          # a 1% higher volatility is a 1% error
        self.assertAlmostEqual(moneyness, 0.0, places=9)

    def test_a_calibration_with_nothing_to_fit_to_says_so(self):
        too_soon = synthetic_options(0.01, 0.0113, days=[5], strikes=[105.5])
        too_far = synthetic_options(0.01, 0.0113, days=[36], strikes=[111.5])         # 3 standard deviations out
        for options in (too_soon, too_far):
            with self.assertRaises(ValueError) as caught:
                model.calibrate_to_note_options(FORWARDS, options)
            self.assertIn("no option can be used", str(caught.exception))
        model.calibrate_to_note_options(FORWARDS, too_far, moneyness_window=20.0)

    def test_the_parameters_to_fit_are_checked(self):
        options = synthetic_options(0.01, 0.0113, days=[36], strikes=[105.5])
        with self.assertRaises(ValueError) as caught:
            model.calibrate_to_note_options(FORWARDS, options, fit=("sigma3",))
        self.assertIn("'sigma3'", str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            model.calibrate_to_note_options(FORWARDS, options, fit=())
        self.assertIn("names no parameter", str(caught.exception))


def sofr_options_from(sigma1, sigma2, a, n_paths):
    """SOFR futures options whose market prices are the model's own at these parameters."""
    options = []
    for expiry_months, start in ((3, 4), (6, 7), (9, 10), (12, 13)):
        price = 100 - 100 * float(np.mean(FORWARDS[start - 1:start + 2]))
        for strike in (price - 0.25, price, price + 0.25):
            for kind in ("call", "put"):
                options.append({"type": kind, "strike": strike, "expiry_months": expiry_months, "quarter_start_months": start,
                                "quarter_end_months": start + 3, "underlying_price": price, "market_price": 0.0})
    prices = model.price_sofr_future_options_mc(FORWARDS, options, sigma1, sigma2, a=a, n_paths=n_paths)
    for option, price in zip(options, prices):
        option["market_price"] = float(price)
    return options


class TestTheSofrPricer(unittest.TestCase):
    """Options on SOFR futures, priced on the same paths as the note options: today's futures price, moved at the
    option's expiry by the factors' average bend over the future's quarter."""

    def option(self, kind, strike, expiry_months=6, start=7, price=96.0):
        return {"type": kind, "strike": strike, "expiry_months": expiry_months, "quarter_start_months": start,
                "quarter_end_months": start + 3, "underlying_price": price}

    def test_with_no_volatility_an_option_is_worth_its_discounted_intrinsic_value(self):
        options = [self.option("call", 95.5), self.option("put", 95.5), self.option("put", 96.5, 12, 13)]
        prices = model.price_sofr_future_options_mc(FORWARDS, options, 0.0, 0.0, n_paths=100)
        for option, price in zip(options, prices):
            years = model._sofr_expiry_day(option) / DAYS_PER_YEAR
            discount = model._market_discount_factors(FORWARDS, [years])[0]
            intrinsic = max(96.0 - option["strike"], 0) if option["type"] == "call" else max(option["strike"] - 96.0, 0)
            self.assertAlmostEqual(float(price), discount * intrinsic, places=12)

    def test_the_prices_are_the_average_discounted_payoff_of_the_moved_future(self):
        # The pricer again, from the pieces: the factors on the expiry's day, their average bend over the quarter,
        # the future centered on today's price, the payoff, the discount.
        option = self.option("call", 96.1, expiry_months=6, start=7)
        sigma1, sigma2, a, b = 0.012, 0.011, 1.2, 0.2
        day = model._sofr_expiry_day(option)
        delta_r, delta_theta, adjustment = model._simulate_deviations([day], sigma1, sigma2, a, b, 2000, 5)[day]
        years = day / DAYS_PER_YEAR
        tau1, tau2 = 7 / 12 - years, 10 / 12 - years
        weight = (math.exp(-a * tau1) - math.exp(-a * tau2)) / (a * (tau2 - tau1))
        move = delta_theta + (delta_r - delta_theta) * weight
        futures = 96.0 - 100 * (move - move.mean())
        discount = model._market_discount_factors(FORWARDS, [years])[0] * adjustment
        price = model.price_sofr_future_options_mc(FORWARDS, [option], sigma1, sigma2, a=a, b=b, n_paths=2000, seed=5)[0]
        self.assertAlmostEqual(float(price), float(np.mean(discount * np.maximum(futures - 96.1, 0))), places=12)

    def test_a_call_less_a_put_is_the_discounted_future_less_the_strike(self):
        for strike in (95.5, 96.0, 96.5):
            call, put = model.price_sofr_future_options_mc(
                FORWARDS, [self.option("call", strike), self.option("put", strike)], 0.012, 0.01, n_paths=20000)
            discount = model._market_discount_factors(FORWARDS, [model._sofr_expiry_day(self.option("call", strike)) / DAYS_PER_YEAR])[0]
            self.assertAlmostEqual(float(call - put), discount * (96.0 - strike), delta=0.002)

    def test_the_short_rates_volatility_matters_more_than_the_levels_for_a_near_quarter(self):
        option = [self.option("call", 96.0, expiry_months=3, start=3)]
        base = model.price_sofr_future_options_mc(FORWARDS, option, 0.01, 0.01, n_paths=4000)[0]
        short = model.price_sofr_future_options_mc(FORWARDS, option, 0.012, 0.01, n_paths=4000)[0]
        level = model.price_sofr_future_options_mc(FORWARDS, option, 0.01, 0.012, n_paths=4000)[0]
        self.assertGreater(short - base, level - base)
        self.assertGreater(level, base)

    def test_a_quarter_already_begun_is_averaged_from_the_expiry_on(self):
        # an option that expires inside its future's quarter: only what is left of the quarter can still move
        inside = model.price_sofr_future_options_mc(FORWARDS, [self.option("call", 96.0, expiry_months=8, start=7)],
                                                    0.012, 0.01, n_paths=2000)[0]
        before = model.price_sofr_future_options_mc(FORWARDS, [self.option("call", 96.0, expiry_months=6, start=7)],
                                                    0.012, 0.01, n_paths=2000)[0]
        self.assertGreater(inside, 0.0)
        self.assertGreater(inside, before)       # (two more months for the rate to move)


class TestFittingSofrOptions(unittest.TestCase):

    def test_the_parameters_that_made_the_prices_are_found_again(self):
        options = sofr_options_from(0.012, 0.01, 1.5, n_paths=1000)
        fit = model.calibrate_to_sofr_options(FORWARDS, options, fit=("sigma1",), a=1.5, sigma1=0.02, sigma2=0.01,
                                              n_paths=1000)
        self.assertAlmostEqual(fit["sigma1"], 0.012, delta=5e-5)
        self.assertLess(fit["error"], 1e-3)
        self.assertEqual(fit["options_used"], len(options))
        self.assertEqual(set(fit), {"a", "b", "sigma1", "sigma2", "error", "options_used", "evaluations"})

    def test_options_too_near_their_expiry_are_left_out(self):
        options = sofr_options_from(0.012, 0.01, 1.5, n_paths=300)
        fit = model.calibrate_to_sofr_options(FORWARDS, options, fit=("sigma1",), a=1.5, n_paths=300, min_expiry_months=7)
        self.assertEqual(fit["options_used"], len(options) // 2)
        with self.assertRaises(ValueError) as caught:
            model.calibrate_to_sofr_options(FORWARDS, options, min_expiry_months=13)
        self.assertIn("no SOFR option can be used", str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            model.calibrate_to_sofr_options(FORWARDS, options, fit=("theta",))
        self.assertIn("'theta'", str(caught.exception))


class TestFittingBothKindsOfOption(unittest.TestCase):

    def setUp(self):
        self.sofr = sofr_options_from(0.012, 0.01, 1.5, n_paths=300)
        self.notes = synthetic_options(0.012, 0.01, a=1.5, n_paths=1500)

    def test_the_parameters_that_made_both_sets_of_prices_fit_with_no_error(self):
        fit = model.calibrate_rate_model(FORWARDS, self.sofr, self.notes, fit=("sigma2",),
                                         a=1.5, sigma1=0.012, sigma2=0.02, sofr_paths=300, note_paths=1500)
        self.assertAlmostEqual(fit["sigma2"], 0.01, delta=5e-5)
        self.assertLess(fit["error"], 1e-3)
        self.assertEqual(fit["a"], 1.5)

    def test_all_three_can_be_fitted_and_the_error_puts_the_two_kinds_together(self):
        fit = model.calibrate_rate_model(FORWARDS, self.sofr, self.notes, a=1.0, sigma1=0.02,
                                         sigma2=0.02, sofr_paths=300, note_paths=1500)
        self.assertLess(fit["error"], 0.02)
        self.assertAlmostEqual(fit["error"], math.sqrt(fit["sofr_error"] ** 2 + fit["note_error"] ** 2), places=12)
        self.assertEqual(fit["sofr_options_used"], len(self.sofr))
        self.assertEqual(fit["note_options_used"], len(self.notes))
        self.assertNotIn("theta_bar", fit)

    def test_the_sofr_options_of_the_first_months_are_left_out_by_default(self):
        fit = model.calibrate_rate_model(FORWARDS, self.sofr, self.notes, fit=("sigma2",),
                                         a=1.5, sigma1=0.012, sofr_paths=300, note_paths=1500)
        self.assertEqual(fit["sofr_options_used"], len(self.sofr))                 # the earliest here are at 3 months
        fit = model.calibrate_rate_model(FORWARDS, self.sofr, self.notes, fit=("sigma2",),
                                         a=1.5, sigma1=0.012, sofr_paths=300, note_paths=1500,
                                         sofr_min_expiry_months=7)
        self.assertEqual(fit["sofr_options_used"], len(self.sofr) // 2)

    def test_when_the_two_kinds_of_option_disagree_the_fit_is_between_them(self):
        sofr = sofr_options_from(0.006, 0.006, 1.5, n_paths=300)                     # the short rate's options say less
        notes = synthetic_options(0.012, 0.014, a=1.5, n_paths=1500)                  # the note's, more
        fit = model.calibrate_rate_model(FORWARDS, sofr, notes, fit=("sigma2",), a=1.5,
                                         sigma1=0.012, sofr_paths=300, note_paths=1500)
        self.assertGreater(fit["sofr_error"], 0.01)
        self.assertGreater(fit["note_error"], 0.01)
        self.assertLess(fit["sigma2"], 0.014)

    def test_each_kinds_error_is_worked_out_in_units_of_volatility(self):
        patcher = mock.patch.object(model, "_nelder_mead", lambda objective, start, **keywords: (np.array(start), objective(np.array(start))))
        patcher.start()
        self.addCleanup(patcher.stop)
        a, sigma1, sigma2 = 1.5, 0.011, 0.013
        fit = model.calibrate_rate_model(FORWARDS, self.sofr, self.notes, fit=("sigma2",), a=a,
                                         sigma1=sigma1, sigma2=sigma2, sofr_paths=300, note_paths=1500)
        sofr_prices = model.price_sofr_future_options_mc(FORWARDS, self.sofr, sigma1, sigma2, a=a, n_paths=300)
        sofr_errors = []
        for option, price in zip(self.sofr, sofr_prices):
            years = option["expiry_months"] / 12.0
            discount = model._market_discount_factors(FORWARDS, [years])[0]
            vol = model._implied_normal_vol(option["type"], option["market_price"], option["underlying_price"],
                                            option["strike"], years, discount)
            vega = model._bachelier_vega(option["underlying_price"], option["strike"], vol, years, discount)
            sofr_errors.append((price - option["market_price"]) / (vega * vol))
        note_prices = model.price_note_future_options_mc(FORWARDS, self.notes, sigma1, sigma2, a=a, n_paths=1500)
        note_errors = []
        for option, price in zip(self.notes, note_prices):
            years = option["expiry_years"]
            discount = model._market_discount_factors(FORWARDS, [years])[0]
            vol = model._implied_normal_vol(option["type"], option["market_price"], FUTURES_PRICE, option["strike"], years, discount)
            vega = model._bachelier_vega(FUTURES_PRICE, option["strike"], vol, years, discount)
            note_errors.append((price - option["market_price"]) / (vega * vol))
        self.assertAlmostEqual(fit["sofr_error"], math.sqrt(np.mean(np.square(sofr_errors))), places=12)
        self.assertAlmostEqual(fit["note_error"], math.sqrt(np.mean(np.square(note_errors))), places=12)
        self.assertGreater(fit["sofr_error"], 0.02)                          # (sigma1 is not the one that made them)

    def test_each_kind_of_option_needs_some_and_the_sofr_ones_the_price_of_their_future(self):
        with self.assertRaises(ValueError) as caught:
            model.calibrate_rate_model(FORWARDS, self.sofr, [])
        self.assertIn("0 note options", str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            model.calibrate_rate_model(FORWARDS, [], self.notes)
        self.assertIn("0 SOFR options", str(caught.exception))
        without = [{k: v for k, v in o.items() if k != "underlying_price"} for o in self.sofr]
        with self.assertRaises(ValueError) as caught:
            model.calibrate_rate_model(FORWARDS, without, self.notes)
        self.assertIn("underlying_price", str(caught.exception))
        with self.assertRaises(ValueError):
            model.calibrate_rate_model(FORWARDS, self.sofr, self.notes, fit=("b",))


class NoteOptionsLispTestCase(OptionChainTestCase):
    """The Lisp side: ZN rows from a chain, and the builtins."""

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "note_options.lsp")')
        self.env[lisp_core.Symbol("forwards")] = lisp_core.LispVector([float(f) for f in FORWARDS])

    def lisp_rows(self, options):
        """Source for the rows (type strike days futures-price market-price) of Python's options."""
        return "'(%s)" % " ".join('("%s" %r %d %r %r)' % (o["type"], float(o["strike"]), round(o["expiry_years"] * DAYS_PER_YEAR),
                                                          float(o["futures_price"]), float(o["market_price"])) for o in options)

    def alist(self, name):
        """A value of the last result, an association list."""
        return self.run_lisp("(cdr (assoc '%s result))" % name)


class TestNoteOptionRows(NoteOptionsLispTestCase):

    def setUp(self):
        super().setUp()
        self.make_chain([
            {"strike": 104.0, "bid": 1.5, "ask": 1.6, "type": "Call", "underlying_price": 105.5},
            {"strike": 104.0, "bid": 0.25, "ask": 0.3, "type": "Put", "underlying_price": 105.5},
            {"strike": 106.0, "bid": 0.0, "ask": 0.1, "type": "Call", "underlying_price": 105.5},          # no bid
            {"strike": 107.0, "bid": 0.3, "ask": 0.0, "type": "Call", "underlying_price": 105.5},          # no ask
            {"strike": 104.0, "bid": 1.0, "ask": 1.2, "type": "Call", "underlying_price": 105.9,
             "expiration": datetime.date(2026, 12, 24)},
            {"strike": 104.0, "bid": 0.9, "ask": 1.0, "type": "Call", "expiration": datetime.date(2026, 10, 20)},   # 5 days
            {"strike": 104.0, "bid": 0.9, "ask": 1.0, "type": "Call", "expiration": datetime.date(2028, 3, 24)},    # far
        ])

    def test_the_rows_are_the_options_with_a_bid_and_an_ask_in_a_range_of_days(self):
        self.assertShows('(note-option-rows chain :day (date 2026 10 15))',
                         '(("call" 104.0 36 105.5 1.55) ("put" 104.0 36 105.5 0.275) ("call" 104.0 70 105.9 1.1))')

    def test_the_range_of_days_can_be_changed(self):
        self.assertShows('(length (note-option-rows chain :day (date 2026 10 15) :min-days 1))', "4")
        self.assertShows('(length (note-option-rows chain :day (date 2026 10 15) :max-days 40))', "2")
        self.assertShows('(length (note-option-rows chain :day (date 2026 10 15) :min-days 6 :max-days 36))', "2")
        self.assertShows('(length (note-option-rows chain :day (date 2026 10 15) :min-days 36))', "3")        # 36 days is enough
        self.assertShows('(length (note-option-rows chain :day (date 2026 10 15) :min-days 37))', "1")
        self.assertShows('(length (note-option-rows chain :day (date 2026 10 15) :min-days 0 :max-days 700))', "5")      # with the 5 days one, and one 526 days out

    def test_the_days_are_counted_from_today_if_no_day_is_given(self):
        with mock.patch.object(lisp_clock, "now", lambda: datetime.datetime(2026, 10, 15, 11, 0)):
            self.assertShows('(note-option-rows chain)',
                             '(("call" 104.0 36 105.5 1.55) ("put" 104.0 36 105.5 0.275) ("call" 104.0 70 105.9 1.1))')

    def test_the_type_is_in_lower_case_whatever_the_chain_calls_it(self):
        self.make_chain([{"strike": 104.0, "bid": 1.5, "ask": 1.6, "type": "CALL"}], name="shouting")
        self.assertShows('(car (car (note-option-rows shouting :day (date 2026 10 15))))', '"call"')


class TestOneVolatilityOfRates(NoteOptionsLispTestCase):
    """note-option-volatilities and note-option-rate-volatility, on options priced at a known volatility."""

    DAY = datetime.date(2026, 10, 15)
    PRICE_VOLATILITY = 6.5                  # points a year
    FUTURES_PRICE = 105.4

    def option(self, kind, strike, days, volatility):
        years = days / model.DAYS_PER_YEAR
        discount = model._market_discount_factors(FORWARDS, [years])[0]
        price = model._bachelier_price(kind.lower(), self.FUTURES_PRICE, strike, volatility, years, discount)
        return {"strike": strike, "bid": price - 0.01, "ask": price + 0.01, "type": kind,
                "underlying_price": self.FUTURES_PRICE, "expiration": self.DAY + datetime.timedelta(days=days)}

    def setUp(self):
        super().setUp()
        self.make_chain([self.option(kind, strike, days, volatility)
                         for days, volatility in ((36, 9.0), (85, self.PRICE_VOLATILITY), (160, 5.0))
                         for strike in (104.5, 105.5, 106.5) for kind in ("Call", "Put")])
        self.run_lisp("(define found (note-option-volatilities chain :day (date 2026 10 15) :curve forwards))")

    def test_the_options_used_are_nearest_the_money_and_three_months(self):
        self.assertShows('(table-column found "type")', '#("call" "put")')
        self.assertShows('(table-column found "strike")', "#(105.5 105.5)")
        self.assertShows('(table-column found "days")', "#(85 85)")

    def test_each_step_from_the_price_to_the_rate(self):
        row = {name: self.run_lisp('(vector-ref (table-column found "%s") 0)' % name)
               for name in ("price-volatility", "duration", "yield-volatility", "rate-volatility")}
        self.assertAlmostEqual(row["price-volatility"], self.PRICE_VOLATILITY, places=3)
        self.assertAlmostEqual(row["yield-volatility"], self.PRICE_VOLATILITY / self.FUTURES_PRICE / row["duration"], places=5)
        price_move = (1 - math.exp(-0.03 * row["duration"])) / 0.03
        self.assertAlmostEqual(row["rate-volatility"], self.PRICE_VOLATILITY / self.FUTURES_PRICE / price_move, places=5)

    def test_the_volatility_is_the_average_and_the_days_and_reversion_can_be_chosen(self):
        ask = "(note-option-rate-volatility chain :day (date 2026 10 15) :curve forwards %s)"
        self.assertAlmostEqual(self.run_lisp(ask % ""), self.run_lisp('(vector-mean (table-column found "rate-volatility"))'))
        self.assertGreater(self.run_lisp(ask % ":days 30"), self.run_lisp(ask % ""))         # (made with a higher one)
        self.assertAlmostEqual(self.run_lisp(ask % ":reversion 0"),
                               self.run_lisp('(vector-mean (table-column found "yield-volatility"))'))

    def test_the_tree_moves_the_note_as_much_as_the_options_say(self):
        # The rate volatility, put back in the tree of callable_bond.py: a year ahead, the price of a note moves
        # as much as the options' yield volatility says, to within a few percent
        from callable_bond import RateTree, _deviation
        volatility = self.run_lisp("(note-option-rate-volatility chain :day (date 2026 10 15) :curve forwards)")
        maturity = 6.75
        years = np.concatenate(([0.25], 0.25 + np.arange(1, 14) * 0.5, [0.25 + maturity]))
        amounts = np.array([0.0] + [2.5] * 13 + [101.25])
        tree = RateTree(FORWARDS, years, volatility, 0.03)
        values = np.zeros((len(tree.levels), 1))
        for date in range(len(amounts) - 1, 0, -1):
            values = tree._one_period_earlier(values + amounts[date], date, np.zeros(1))
        middle = tree.start
        slope = (values[middle + 1, 0] - values[middle - 1, 0]) / (tree.levels[middle + 1] - tree.levels[middle - 1])
        price_volatility = -slope / values[middle, 0] * _deviation(volatility, 0.03, 0.25) / math.sqrt(0.25)
        self.assertLess(abs(price_volatility / (self.PRICE_VOLATILITY / self.FUTURES_PRICE) - 1), 0.05)

    def test_a_chain_with_no_quotes_is_an_error(self):
        self.make_chain([{"strike": 105.5, "bid": 0.0, "ask": 0.0, "type": "Call"}], name="quiet")
        self.assertLispError("(note-option-rate-volatility quiet :day (date 2026 10 15) :curve forwards)", "no option with a bid")


class TestTheBuiltins(NoteOptionsLispTestCase):

    def setUp(self):
        super().setUp()
        self.options = synthetic_options(0.01, 0.0113, days=[36, 70], strikes=[104.5, 105.5, 106.5], n_paths=3000)
        self.run_lisp("(define rows %s)" % self.lisp_rows(self.options))

    def test_the_comparison_is_a_table_of_the_options_and_their_two_prices(self):
        self.run_lisp("(define result (note-option-comparison forwards rows 0.01 0.0113 :n-paths 3000))")
        names = [str(n) for n in lisp_core.pairs_to_list(self.run_lisp("(table-column-names result)"))]
        self.assertEqual(names, ["type", "strike", "days", "futures-price", "market-price", "model-price", "market-vol",
                                 "model-vol", "market-yield-vol", "model-yield-vol", "duration", "error"])
        self.assertEqual(self.run_lisp("(table-row-count result)"), len(self.options))
        column = lambda name: [x for x in self.run_lisp('(table-column result "%s")' % name).items]
        self.assertEqual([str(x) for x in column("type")], [o["type"] for o in self.options])
        self.assertEqual(column("days"), [36] * 6 + [70] * 6)
        # (a table's numbers are single precision)
        np.testing.assert_allclose(column("strike"), [o["strike"] for o in self.options], rtol=1e-6)
        np.testing.assert_allclose(column("market-price"), [o["market_price"] for o in self.options], rtol=1e-6)
        np.testing.assert_allclose(column("model-price"), [o["market_price"] for o in self.options], rtol=1e-5)
        np.testing.assert_allclose(column("error"), 0.0, atol=1e-5)

    def test_the_comparison_is_the_models_numbers(self):
        self.run_lisp("(define result (note-option-comparison forwards rows 0.01 0.0144 :n-paths 3000 :seed 7 :a 1.5 :b 0.3"
                      " :ctd-maturity 6.0 :ctd-coupon 0.05))")
        expected = model.note_option_comparison(FORWARDS, self.options, 0.01, 0.0144, a=1.5, b=0.3, n_paths=3000, seed=7,
                                                ctd_maturity_years=6.0, ctd_coupon=0.05)
        for lisp_name, python_name in (("model-price", "model_price"), ("model-vol", "model_vol"), ("market-yield-vol", "market_yield_vol"),
                                       ("duration", "duration"), ("error", "error")):
            np.testing.assert_allclose([x for x in self.run_lisp('(table-column result "%s")' % lisp_name).items],
                                       [r[python_name] for r in expected], rtol=1e-6)

    def test_the_calibration_finds_the_volatility_that_made_the_prices(self):
        self.run_lisp("(define result (calibrate-to-note-options forwards rows :sigma2 0.02 :n-paths 3000))")
        self.assertAlmostEqual(self.alist("sigma2"), 0.0113, delta=3e-5)
        self.assertEqual(self.alist("a"), 1.0)
        self.assertEqual(self.alist("b"), 0.15)
        self.assertEqual(self.alist("sigma1"), 0.01)
        self.assertLess(self.alist("error"), 1e-3)
        self.assertEqual(self.alist("options-used"), 12)
        self.assertGreater(self.alist("evaluations"), 5)
        self.assertShows("(map car result)", "(a b sigma1 sigma2 error options-used evaluations)")

    def test_the_calibration_takes_the_parameters_to_fit_and_the_options_to_use(self):
        self.run_lisp("(define result (calibrate-to-note-options forwards rows :fit '(sigma1 sigma2) :sigma1 0.02 :sigma2 0.02"
                      " :n-paths 3000 :min-days 40 :moneyness-window 3))")
        self.assertEqual(self.alist("options-used"), 6)                            # only the 70-day options
        self.assertLess(self.alist("error"), 1e-2)                                 # (two parameters, one expiry: loosely tied)

    def test_the_window_leaves_out_the_options_far_from_the_money(self):
        self.run_lisp("(define result (calibrate-to-note-options forwards rows :n-paths 1000 :moneyness-window 0.3))")
        self.assertEqual(self.alist("options-used"), 4)                  # the call and put at 105.5, for both expiries

    def test_the_curve_the_rows_and_the_choices_are_checked(self):
        self.assertLispError('(calibrate-to-note-options 5 rows)', "forward-rates must be a curve of monthly forward rates")
        self.assertLispError("(calibrate-to-note-options forwards '())", "there are no option rows")
        self.assertLispError("(calibrate-to-note-options forwards '((\"call\" 105.0 36 105.5)))", "(type strike days futures-price market-price)")
        self.assertLispError("(calibrate-to-note-options forwards '((\"swap\" 105.0 36 105.5 1.0)))", 'is "call" or "put"')
        self.assertLispError("(calibrate-to-note-options forwards rows :sigma3 1)", ":sigma3 isn't an option")
        self.assertLispError("(calibrate-to-note-options forwards rows :sigma2)", ":name value pairs")
        self.assertLispError("(calibrate-to-note-options forwards rows :fit '(sigma3))", "'sigma3'")
        self.assertLispError("(calibrate-to-note-options forwards rows :min-days 400)", "no option can be used")
        self.assertLispError("(note-option-comparison (vector 0.05 0.05) rows 0.01 0.01)", "forward curve ends at")

    def test_a_rate_in_the_rows_may_be_given_as_a_whole_number(self):
        self.assertShows("(table-row-count (note-option-comparison forwards '((\"Call\" 105 36 106 1)) 0.01 0.01))", "1")


class TestThePathBuiltin(NoteOptionsLispTestCase):

    def paths(self, keywords=""):
        return self.run_lisp("(simulate-rate-paths forwards 0.012 0.014 2 6 %s)" % keywords)

    def test_the_result_is_the_years_and_a_vector_for_each_path_of_the_rate_and_of_the_yield(self):
        result = lisp_core.pairs_to_list(self.paths(":seed 4"))
        self.assertEqual(len(result), 3)
        years, short, yields = result
        np.testing.assert_allclose(years.items, np.arange(25) / 12)
        self.assertEqual(len(lisp_core.pairs_to_list(short)), 6)
        self.assertEqual(len(lisp_core.pairs_to_list(yields)), 6)
        first = lisp_core.pairs_to_list(short)[0]
        self.assertEqual(len(first.items), 25)

    def test_the_paths_are_the_models(self):
        years, short, yields = lisp_core.pairs_to_list(self.paths(":seed 4 :a 1.3 :b 0.2 :tenor-years 7.5"))
        expected = model.simulate_rate_paths(FORWARDS, 0.012, 0.014, 2, 6, seed=4, a=1.3, b=0.2, tenor_years=7.5)
        np.testing.assert_allclose([p.items for p in lisp_core.pairs_to_list(short)], expected[1], rtol=1e-6)
        np.testing.assert_allclose([p.items for p in lisp_core.pairs_to_list(yields)], expected[2], rtol=1e-6)

    def test_a_seed_gives_the_same_paths_and_none_new_ones(self):
        self.assertEqual(self.show("(cadr (simulate-rate-paths forwards 0.01 0.01 1 4 :seed 2))"),
                         self.show("(cadr (simulate-rate-paths forwards 0.01 0.01 1 4 :seed 2))"))
        self.assertNotEqual(self.show("(cadr (simulate-rate-paths forwards 0.01 0.01 1 4))"),
                            self.show("(cadr (simulate-rate-paths forwards 0.01 0.01 1 4))"))

    def test_the_choices_and_the_curve_are_checked(self):
        self.assertLispError("(simulate-rate-paths forwards 0.01 0.01 1 4 :speed 2)", ":speed isn't an option")
        self.assertLispError("(simulate-rate-paths 5 0.01 0.01 1 4)", "forward-rates must be a curve of monthly forward rates")
        self.assertLispError("(simulate-rate-paths forwards 0.01 0.01 0 4)", "at least a month")

    def test_a_horizon_longer_than_the_curve_less_the_tenor_is_fine(self):
        # (the curve is 30 years, and a 25-year horizon needs 35: the curve continues at its last rate)
        years, short, yields = lisp_core.pairs_to_list(self.run_lisp("(simulate-rate-paths forwards 0.01 0.01 25 4 :seed 1)"))
        self.assertEqual(len(years.items), 301)
        self.assertEqual(len(lisp_core.pairs_to_list(yields)[0].items), 301)


class TestTheFactorAndCurveBuiltins(NoteOptionsLispTestCase):

    def test_the_factors_are_the_years_and_a_vector_of_each_factor_for_each_path(self):
        years, delta_r, delta_theta = lisp_core.pairs_to_list(self.run_lisp("(simulate-rate-factors 0.012 0.014 2 6 :seed 4 :a 1.3 :b 0.2)"))
        expected = model.simulate_rate_factors(0.012, 0.014, 2, 6, seed=4, a=1.3, b=0.2)
        np.testing.assert_allclose(years.items, expected[0])
        for got, want in ((delta_r, expected[1]), (delta_theta, expected[2])):
            np.testing.assert_allclose([p.items for p in lisp_core.pairs_to_list(got)], want, rtol=1e-6)

    def test_the_factor_choices_are_checked(self):
        self.assertLispError("(simulate-rate-factors 0.01 0.01 1 4 :tenor-years 5)", ":tenor-years isn't an option")
        self.assertLispError("(simulate-rate-factors 0.01 0.01 0 4)", "at least a month")

    def test_the_curve_on_a_date_is_a_table_of_todays_curve_and_the_models(self):
        self.run_lisp("(define result (rate-curve-on-date forwards 12 0.004 -0.007 :a 1.3 :months 48))")
        self.assertEqual([str(n) for n in lisp_core.pairs_to_list(self.run_lisp("(table-column-names result)"))], ["months", "today", "model"])
        expected = model.rate_curve_on_date(FORWARDS, 12, 0.004, -0.007, a=1.3, months=48)
        self.assertEqual(list(self.run_lisp('(table-column result "months")').items), list(range(1, 49)))
        np.testing.assert_allclose(self.run_lisp('(table-column result "today")').items, expected[1], rtol=1e-6)
        np.testing.assert_allclose(self.run_lisp('(table-column result "model")').items, expected[2], rtol=1e-6)

    def test_the_curve_on_a_date_by_default_has_all_the_months_the_curve_has_after_it(self):
        self.assertShows("(table-row-count (rate-curve-on-date forwards 60 0.0 0.0))", "300")
        self.assertLispError("(rate-curve-on-date forwards 360 0.0 0.0)", "nothing after month 360")
        self.assertLispError("(rate-curve-on-date forwards 12 0.0 0.0 :speed 1)", ":speed isn't an option")

    def test_the_par_yield_is_the_models_for_a_tenor_from_today_or_from_a_later_month(self):
        self.assertAlmostEqual(self.run_lisp("(curve-par-yield forwards 10)"), model.curve_par_yield(FORWARDS, 0.0, 10.0), places=6)
        self.assertAlmostEqual(self.run_lisp("(curve-par-yield forwards 5 :start-months 24)"), model.curve_par_yield(FORWARDS, 2.0, 5.0), places=6)
        self.assertAlmostEqual(self.run_lisp("(curve-par-yield forwards 7.5 :start-months 6)"), model.curve_par_yield(FORWARDS, 0.5, 7.5), places=6)

    def test_the_par_yield_of_a_curve_with_no_volatility_is_the_paths_yield_each_month(self):
        years, short, yields = lisp_core.pairs_to_list(self.run_lisp("(simulate-rate-paths forwards 0 0 3 2)"))
        for month in (0, 6, 36):
            self.assertAlmostEqual(self.run_lisp("(curve-par-yield forwards 10 :start-months %d)" % month),
                                   lisp_core.pairs_to_list(yields)[0].items[month], places=6)
            self.assertAlmostEqual(lisp_core.pairs_to_list(short)[1].items[month], FORWARDS[month], places=6)

    def test_the_par_yields_choices_and_curve_are_checked(self):
        self.assertLispError("(curve-par-yield 5 10)", "forward-rates must be a curve of monthly forward rates")
        self.assertLispError("(curve-par-yield forwards 10 :start-years 1)", ":start-years isn't an option")
        self.assertLispError("(curve-par-yield forwards 10 :start-months 340)", "ends at")


class TestForwardCurvesAndTheNewPathBuiltins(NoteOptionsLispTestCase):
    """A forward curve can be a vector of rates or the table curve-forward-rates makes; and the mortgage rates and
    callable bonds on the paths."""

    def test_a_table_with_a_forward_column_is_the_same_curve_as_its_vector(self):
        self.run_lisp('(define table (make-table "months" (vector-range 1 361) "forward" forwards))')
        for call in ("(curve-par-yield %s 10)", "(cadr (simulate-rate-paths %s 0.01 0.01 1 4 :seed 2))",
                     "(table-column (rate-curve-on-date %s 12 0.01 0.0) \"model\")"):
            self.assertEqual(self.show(call % "table"), self.show(call % "forwards"))
        self.assertLispError('(curve-par-yield (make-table "rate" forwards) 10)', 'has no "forward" column')

    def test_mortgage_rates_are_the_yields_of_the_same_paths_and_a_spread(self):
        years, short, yields, mortgage = lisp_core.pairs_to_list(
            self.run_lisp("(simulate-mortgage-rate-paths forwards 0.01 0.012 2 4 0.0175 :seed 3)"))
        same = lisp_core.pairs_to_list(self.run_lisp("(simulate-rate-paths forwards 0.01 0.012 2 4 :seed 3)"))
        np.testing.assert_array_equal(years.items, same[0].items)
        for got, want in ((short, same[1]), (yields, same[2])):
            for a, b in zip(lisp_core.pairs_to_list(got), lisp_core.pairs_to_list(want)):
                np.testing.assert_array_equal(a.items, b.items)
        for y, m in zip(lisp_core.pairs_to_list(yields), lisp_core.pairs_to_list(mortgage)):
            np.testing.assert_allclose(m.items, y.items + 0.0175, rtol=1e-12)

    def test_a_callable_bond_is_the_models_price(self):
        price = self.run_lisp("(price-callable-bond forwards 0.01 0.012 10 0.05 3 100 0.0075 :n-paths 500 :seed 7)")
        expected = model.price_callable_bond_mc(FORWARDS, 0.01, 0.012, 10, 0.05, 3, 100.0, 0.0075, n_paths=500, seed=7)
        self.assertAlmostEqual(price, expected, places=10)
        # with no volatility, and a call price no one would pay, it is the bond itself, on the curve
        straight = self.run_lisp("(price-callable-bond forwards 0 0 5 0.05 2 1000 0.0 :n-paths 2)")
        discount = np.cumprod(1 / (1 + FORWARDS / 12))
        self.assertAlmostEqual(straight, sum(2.5 * discount[m - 1] for m in range(6, 61, 6)) + 100 * discount[59], places=8)
        self.assertLispError("(price-callable-bond forwards 0.01 0.01 5 0.05 5 100 0.0)", "call_years must be strictly before")


class TestTheBuiltinForBothKinds(NoteOptionsLispTestCase):

    def setUp(self):
        super().setUp()
        self.sofr = sofr_options_from(0.012, 0.01, 1.5, n_paths=300)
        self.notes = synthetic_options(0.012, 0.01, a=1.5, n_paths=1500)
        self.run_lisp("(define notes %s)" % self.lisp_rows(self.notes))
        self.run_lisp("(define sofr '(%s))" % " ".join('("%s" %r %d %d %d %r %r)' % (
            o["type"], o["strike"], o["expiry_months"], o["quarter_start_months"], o["quarter_end_months"],
            o["market_price"], o["underlying_price"]) for o in self.sofr))

    def test_the_fit_agrees_with_both_kinds_of_option(self):
        self.run_lisp("(define result (calibrate-rate-model forwards sofr notes :fit '(sigma2) :a 1.5 :sigma1 0.012"
                      " :sigma2 0.02 :sofr-paths 300 :note-paths 1500))")
        self.assertAlmostEqual(self.alist("sigma2"), 0.01, delta=1e-4)
        self.assertLess(self.alist("error"), 2e-3)
        self.assertEqual(self.alist("a"), 1.5)
        self.assertEqual(self.alist("sofr-options-used"), len(self.sofr))
        self.assertEqual(self.alist("note-options-used"), len(self.notes))
        self.assertShows("(map car result)", "(a sigma1 sigma2 sofr-error note-error error sofr-options-used "
                                              "note-options-used evaluations)")

    def test_it_is_the_models_fit(self):
        self.run_lisp("(define result (calibrate-rate-model forwards sofr notes :fit '(sigma2) :a 1.5 :sigma1 0.012"
                      " :sofr-paths 300 :note-paths 1500))")
        expected = model.calibrate_rate_model(FORWARDS, self.sofr, self.notes, fit=("sigma2",), a=1.5,
                                              sigma1=0.012, sofr_paths=300, note_paths=1500)
        self.assertAlmostEqual(self.alist("sigma2"), expected["sigma2"], delta=2e-5)
        self.assertAlmostEqual(self.alist("sofr-error"), expected["sofr_error"], delta=1e-4)
        self.assertAlmostEqual(self.alist("note-error"), expected["note_error"], delta=1e-4)

    def test_the_first_months_of_the_sofr_options_can_be_kept(self):
        self.run_lisp("(define result (calibrate-rate-model forwards sofr notes :fit '(sigma2) :a 1.5 :sigma1 0.012"
                      " :sofr-paths 300 :note-paths 1500 :sofr-min-months 7))")
        self.assertEqual(self.alist("sofr-options-used"), len(self.sofr) // 2)

    def test_the_sofr_rows_need_the_price_of_the_future(self):
        self.assertLispError("(calibrate-rate-model forwards (list (list \"call\" 95.0 3 4 7 0.2)) notes)",
                             "has 6 items")
        self.assertLispError("(calibrate-rate-model forwards '() notes)", "there are no SOFR option rows")
        self.assertLispError("(calibrate-rate-model forwards sofr '())", "there are no option rows")
        self.assertLispError("(calibrate-rate-model forwards sofr notes :fit '(b))", "'b'")
        self.assertLispError("(calibrate-rate-model forwards sofr notes :b 0.2)", ":b isn't an option")
        self.assertLispError("(calibrate-rate-model forwards sofr notes :min-days 400)",
                             "0 note options that can be used")

    def test_sofr_calibration_data_has_the_price_of_each_future_in_its_rows(self):
        curve = [{"symbol": "/SR3Z6", "start_months": 2, "end_months": 5, "rate": 0.04}]
        options = [{"type": "call", "strike": 95.75, "expiry_months": 1, "quarter_start_months": 2, "quarter_end_months": 5,
                    "market_price": 0.015, "underlying_price": 95.7375}]
        with mock.patch.object(lisp_rates, "_fetch_sofr_calibration_data", lambda *a: (curve, options)):
            self.assertShows('(cdr (sofr-calibration-data "/nowhere"))', '(("call" 95.75 1 2 5 0.015 95.7375))')
