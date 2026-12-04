"""The 2026 income taxes of a New York City resident (lib/income_tax.lsp), worked out by hand from the published rules: the
IRS's brackets, and New York's rate schedules and the recapture worksheets of Form IT-201, whose base amounts are rounded to
the dollar, so the answers are checked to within a dollar or two."""

from support import *  # noqa: F401,F403

DOLLARS = 2      # the published schedules round their base amounts to the dollar


class TestIncomeTax(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "income_tax.lsp")')

    def taxes(self, regular, gains, married):
        value = self.run_lisp("(nyc-income-taxes %s %s %s)" % (regular, gains, "#t" if married else "#f"))
        return {str(pair.car): pair.cdr for pair in lisp_core.pairs_to_list(value)}

    def step(self, regular, gains, married, name):
        table = "(nyc-income-tax-details %s %s %s)" % (regular, gains, "#t" if married else "#f")
        steps = self.run_lisp('(table-column %s "step")' % table).items.tolist()
        amounts = self.run_lisp('(table-column %s "amount")' % table).items.tolist()
        return amounts[steps.index(name)]

    def test_brackets(self):
        self.assertAlmostEqual(self.run_lisp("(bracket-tax 150 '((0 0.1) (100 0.2)))"), 20)
        self.assertAlmostEqual(self.run_lisp("(bracket-tax 50 '((0 0.1) (100 0.2)))"), 5)
        self.assertAlmostEqual(self.run_lisp("(slice-tax 50 150 '((0 0.1) (100 0.2)))"), 15)

    def test_a_single_person_with_wages_and_gains(self):
        taxes = self.taxes(250000, 40000, False)
        # State: taxable income 290,000 - 8,000 = 282,000. The income is past 215,400 + 50,000, so the recapture is all in,
        # and all of it is taxed at 6.85%.
        self.assertAlmostEqual(taxes["state"], 0.0685 * 282000, delta=DOLLARS)
        # City: $1,813 plus 3.876% over $50,000; less the school tax credit's rate reduction, $21 plus 0.228% over $12,000
        # (the income is over $250,000, so there is no fixed amount).
        self.assertAlmostEqual(taxes["city"], 1813 + 0.03876 * 232000 - (21 + 0.00228 * 270000), delta=DOLLARS)
        # Federal: the SALT deduction (the state and city taxes, under the $40,400 cap) beats the standard $16,100.
        salt = 0.0685 * 282000 + 1813 + 0.03876 * 232000 - (21 + 0.00228 * 270000)
        ordinary = 290000 - salt - 40000
        ordinary_tax = 1240 + 4560 + 0.22 * (105700 - 50400) + 0.24 * (201775 - 105700) + 0.32 * (ordinary - 201775)
        gains_tax = 0.15 * 40000
        investment_tax = 0.038 * 40000                   # the income, 290,000, is 90,000 over $200,000: all the gains
        self.assertAlmostEqual(taxes["federal"], ordinary_tax + gains_tax + investment_tax, delta=DOLLARS)

    def test_the_recapture_comes_in_over_50000_dollars(self):
        # Single, income 230,000, taxable 222,000: worksheet 8, $567 plus $2,047 times (230,000 - 215,400) / 50,000.
        schedule = 12141 + 0.0685 * (222000 - 215400)
        self.assertAlmostEqual(self.taxes(230000, 0, False)["state"], schedule + 567 + 2047 * 0.292, delta=DOLLARS)
        # Married, income 120,000, taxable 103,950: worksheet 1, 5.4% of all of it less the schedule's tax, times .247.
        schedule = 1174 + 0.054 * (103950 - 27900)
        self.assertAlmostEqual(self.taxes(120000, 0, True)["state"], schedule + (0.054 * 103950 - schedule) * 0.247,
                               delta=DOLLARS)
        # Under $107,650 there is none.
        self.assertEqual(self.step(100000, 0, False, "state: recapture of the lower brackets"), 0)

    def test_over_25_million_all_of_new_york_taxable_income_is_at_109_percent(self):
        self.assertAlmostEqual(self.taxes(30000000, 0, False)["state"], 0.109 * (30000000 - 8000), delta=1)

    def test_gains_in_the_zero_bracket_are_not_taxed(self):
        # Single: taxable income 50,000 - 16,100 = 33,900, of which 30,000 is gains, all under $49,450.
        self.assertAlmostEqual(self.taxes(20000, 30000, False)["federal"], 0.10 * 3900, delta=1)

    def test_the_net_investment_income_tax_is_on_gains_above_200000_of_income(self):
        self.assertAlmostEqual(self.step(150000, 100000, False, "federal: net investment income tax"), 0.038 * 50000, delta=1)
        self.assertEqual(self.step(150000, 30000, False, "federal: net investment income tax"), 0)

    def test_the_salt_cap_shrinks_above_505000_of_income(self):
        self.assertEqual(self.step(600000, 0, True, "federal: SALT cap"), 40400 - 0.3 * 95000)
        self.assertEqual(self.step(600000, 0, True, "federal: deduction (the larger)"), 32200)
        self.assertEqual(self.step(900000, 0, True, "federal: SALT cap"), 10000)

    def test_a_capital_loss_offsets_at_most_3000_of_regular_income(self):
        self.assertEqual(self.step(100000, -10000, False, "income (adjusted gross income)"), 97000)

    def test_the_alternative_minimum_tax(self):
        # Single, 250,000 of wages and 40,000 of gains: the exemption is all there; 159,900 at 26%, the gains at 15%.
        self.assertAlmostEqual(self.step(250000, 40000, False, "federal: tentative minimum tax"),
                               0.26 * (290000 - 90100 - 40000) + 0.15 * 40000, delta=1)
        self.assertEqual(self.step(250000, 40000, False, "federal: alternative minimum tax (above the regular tax)"), 0)

    def test_the_answers_are_whole_dollars_in_the_order_federal_state_city(self):
        self.assertShows("(map car (nyc-income-taxes 80000 1000 #t))", '("federal" "state" "city")')
        self.assertTrue(all(isinstance(v, int) for v in self.taxes(80000.5, 1000, True).values()))
