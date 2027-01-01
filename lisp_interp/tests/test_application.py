"""lib/application.lsp: what a program with a form of its own needs besides the widgets -- shared values, the parts of a form that
follow them, rows that are added and taken away, buttons, and a place for messages. The widgets are worked here as the user works
them in the browser: by changing their values and clicking their buttons."""

import contextlib
import io
import unittest

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

try:
    import ipywidgets
except ImportError:
    ipywidgets = None


@unittest.skipIf(ipywidgets is None, "ipywidgets is needed")
class ApplicationTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "application.lsp")')
        self.run_lisp("(define app (make-application))")

    def shown_by(self, action):
        """What is displayed while the action runs. (Without a notebook, what goes to an Output widget is the test's output.)"""
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown):
            action()
        return shown.getvalue()


class TestValues(ApplicationTestCase):

    def test_a_value_is_kept(self):
        self.run_lisp("(app-set! app 'rate 5)")
        self.assertEqual(self.run_lisp("(app-ref app 'rate)"), 5)

    def test_a_value_that_is_not_there_is_an_error_that_lists_those_that_are(self):
        self.run_lisp("(app-set! app 'rate 5)")
        with self.assertRaisesRegex(Exception, "no value called rat.*rate"):
            self.run_lisp("(app-ref app 'rat)")

    def test_two_applications_do_not_share_values(self):
        self.run_lisp("(define other (make-application)) (app-set! other 'rate 1) (app-set! app 'rate 2)")
        self.assertEqual(self.run_lisp("(app-ref other 'rate)"), 1)

    def test_a_field_is_what_is_in_its_widget(self):
        box = self.run_lisp("(app-field app 'amount (widget-number :value 100))")
        box.value = 250
        self.assertEqual(self.run_lisp("(app-ref app 'amount)"), 250)
        self.run_lisp("(app-set! app 'amount 300)")
        self.assertEqual(box.value, 300)
        self.assertIs(self.run_lisp("(app-widget app 'amount)"), box)

    def test_what_watches_a_value_is_called_at_first_and_when_it_changes(self):
        self.run_lisp("""(define seen '())
                         (app-set! app 'rate 1)
                         (app-set! app 'other 1)
                         (app-watch! app '(rate) (lambda () (push (app-ref app 'rate) seen)))
                         (app-set! app 'rate 2)
                         (app-set! app 'other 2)""")
        self.assertEqual(self.show("seen"), "(2 1)")

    def test_a_field_changed_by_the_user_or_the_program_is_watched_once_for_each_change(self):
        box = self.run_lisp("(app-field app 'amount (widget-number :value 100))")
        self.run_lisp("(define seen '()) (app-watch! app '(amount) (lambda () (push (app-ref app 'amount) seen)))")
        box.value = 5
        self.run_lisp("(app-set! app 'amount 6)")
        self.assertEqual(self.show("seen"), "(6 5 100)")

    def test_an_error_in_one_watcher_is_said_and_the_next_is_still_called(self):
        self.run_lisp("""(app-set! app 'rate 1)
                         (define seen '())
                         (define said '())
                         (define (app-say app text &optional output) (push text said))
                         (app-watch! app '(rate) (lambda () (when (= (app-ref app 'rate) 2) (error "two is not a rate"))))
                         (app-watch! app '(rate) (lambda () (push (app-ref app 'rate) seen)))
                         (app-set! app 'rate 2)""")
        self.assertEqual(self.show("seen"), "(2 1)")
        self.assertEqual(self.show("said"), '("two is not a rate\n")')


class TestPartsOfAForm(ApplicationTestCase):

    def test_a_text_follows_its_values(self):
        self.run_lisp("(app-set! app 'rate 5)")
        text = self.run_lisp("(app-text app '(rate) (lambda () (format \"{}%\" (app-ref app 'rate))))")
        self.assertEqual(text.value, "5%")
        self.run_lisp("(app-set! app 'rate 6)")
        self.assertEqual(text.value, "6%")
        self.assertIsInstance(text, ipywidgets.Label)
        self.assertIsInstance(self.run_lisp('(app-text app \'(rate) (lambda () "") :html #t)'), ipywidgets.HTML)

    def test_a_widget_is_shown_only_when_it_should_be(self):
        kind = self.run_lisp("(app-field app 'kind (widget-dropdown '(\"number\" \"text\")))")
        box = self.run_lisp("(app-show-when app '(kind) (lambda () (equal? (app-ref app 'kind) \"number\")) (widget-number))")
        self.assertIsNone(box.layout.display)
        kind.value = "text"
        self.assertEqual(box.layout.display, "none")
        kind.value = "number"
        self.assertIsNone(box.layout.display)

    def test_a_box_is_filled_again_when_a_value_changes(self):
        self.run_lisp("(app-set! app 'kind '())")
        box = self.run_lisp("""(app-box app '(kind) (lambda () (if (null? (app-ref app 'kind)) '() (list (widget-html (app-ref app 'kind))))))""")
        self.assertEqual(len(box.children), 0)
        self.run_lisp("(app-set! app 'kind \"PAC\")")
        self.assertEqual([child.value for child in box.children], ["PAC"])

    def rows_of(self, items):
        self.run_lisp("(app-set! app 'names %s)" % items)
        return self.run_lisp("""(app-rows app 'names (lambda (name)
                                  (widget-row (app-remove-button app 'names name) (widget-text :value name))))""")

    def texts(self, rows):
        return [row.children[1].value for row in rows.children]

    def test_rows_follow_the_list_and_keep_what_was_typed(self):
        rows = self.rows_of("(list \"a\" \"b\")")
        self.assertEqual(self.texts(rows), ["a", "b"])
        rows.children[1].children[1].value = "typed"
        self.run_lisp("(app-add! app 'names \"c\")")
        self.assertEqual(self.texts(rows), ["a", "typed", "c"])
        rows.children[0].children[0].click()
        self.assertEqual(self.texts(rows), ["typed", "c"])
        self.assertEqual(self.show("(app-ref app 'names)"), '("b" "c")')

    def test_two_equal_items_have_a_row_each_and_go_one_at_a_time(self):
        rows = self.rows_of("(list \"a\" \"a\")")
        self.assertIsNot(rows.children[0], rows.children[1])
        rows.children[1].children[0].click()
        self.assertEqual(self.texts(rows), ["a"])

    def test_items_that_look_the_same_but_are_not_are_told_apart(self):
        self.run_lisp("(defstruct payment amount) (define first-one (make-payment :amount 5)) (define second-one (make-payment :amount 5))")
        self.run_lisp("(app-set! app 'payments (list first-one second-one)) (app-remove! app 'payments second-one)")
        self.assertEqual(self.show("(list (length (app-ref app 'payments)) (eq? (car (app-ref app 'payments)) first-one))"), "(1 #t)")


class TestCommonWidgets(ApplicationTestCase):
    """The widgets of lib/widgets.lsp that applications needed."""

    def test_a_number_box_is_for_whole_numbers_or_decimals(self):
        whole = self.run_lisp('(widget-number :value 5 :description "n" :width "120px")')
        self.assertEqual((type(whole).__name__, whole.value, whole.layout.width), ("IntText", 5, "120px"))
        self.assertEqual(type(self.run_lisp("(widget-number)")).__name__, "FloatText")

    def test_a_menu_can_be_empty_until_its_options_come(self):
        menu = self.run_lisp('(define menu (widget-dropdown (quote ()) :width "200px")) menu')
        self.assertEqual((list(menu.options), menu.layout.width), ([], "200px"))
        self.run_lisp('(widget-set! menu "options" (list "a" "b"))')
        self.run_lisp('(widget-set! menu "options" (quote ()))')
        self.assertEqual(list(menu.options), [])

    def test_a_wrapping_row(self):
        self.assertEqual(self.run_lisp('(widget-wrapping-row (widget-html "a"))').layout.flex_flow, "row wrap")


class TestButtons(ApplicationTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp("(define said '()) (define done 0) (define (app-say app text &optional output) (push text said))")

    def test_a_button_calls_its_action(self):
        button = self.run_lisp('(app-button app "Go" (lambda () (incf done)) :style "primary")')
        button.click()
        self.assertEqual(self.run_lisp("done"), 1)
        self.assertEqual((button.button_style, button.layout.width), ("primary", "auto"))

    def test_an_error_is_shown_as_its_message_alone(self):
        self.run_lisp('(app-button app "Go" (lambda () (error "type a number first")))').click()
        self.assertEqual(self.show("said"), '("type a number first\n")')

    def test_an_error_goes_where_the_buttons_output_goes(self):
        self.run_lisp("(define results (widget-output))")
        button = self.run_lisp('(app-button app "Go" (lambda () (error "type a number first")) :output results)')
        entered = []                                                    # the Output widgets that something was displayed in
        enter = ipywidgets.Output.__enter__
        with mock.patch.object(ipywidgets.Output, "__enter__", lambda output: (entered.append(output), enter(output))[1]):
            button.click()
        self.assertEqual({id(output) for output in entered}, {id(self.run_lisp("results"))})

    def test_with_tracebacks_an_error_is_left_to_the_notebook(self):
        self.run_lisp("(define app (make-application :tracebacks #t))")
        shown = self.shown_by(self.run_lisp('(app-button app "Go" (lambda () (error "type a number first")))').click)
        self.assertIn("type a number first", shown)
        self.assertIn("traceback", shown.lower())
        self.assertEqual(self.show("said"), "()")

    def test_a_button_that_asks_first(self):
        row = self.run_lisp("""(app-confirm-button app "Delete" (lambda () (format "Delete {}?" done)) (lambda () (incf done)) :yes "Yes, delete")""")
        ask, asking = row.children
        question, yes, no = asking.children
        self.assertEqual((ask.layout.display, asking.layout.display), (None, "none"))
        ask.click()
        self.assertEqual((ask.layout.display, asking.layout.display, question.value), ("none", None, "Delete 0?"))
        no.click()
        self.assertEqual((self.run_lisp("done"), asking.layout.display), (0, "none"))
        ask.click()
        yes.click()
        self.assertEqual((self.run_lisp("done"), ask.layout.display, asking.layout.display), (1, None, "none"))

    def test_a_question_that_need_not_be_asked(self):
        ask, asking = self.run_lisp("""(app-confirm-button app "Save" (lambda () #f) (lambda () (incf done)))""").children
        ask.click()
        self.assertEqual((self.run_lisp("done"), asking.layout.display), (1, "none"))

    def test_a_question_is_put_away_when_what_it_is_about_changes(self):
        self.run_lisp("(app-set! app 'chosen \"A\")")
        ask, asking = self.run_lisp("""(app-confirm-button app "Delete" "Delete it?" (lambda () (incf done)) :forget-when '(chosen))""").children
        ask.click()
        self.run_lisp("(app-set! app 'chosen \"B\")")
        self.assertEqual((ask.layout.display, asking.layout.display), (None, "none"))


class TestPage(ApplicationTestCase):

    def test_the_page_has_the_widgets_and_then_the_messages(self):
        page = self.run_lisp('(define page (app-page app (widget-html "one") (widget-html "two"))) page')
        self.assertEqual([type(child).__name__ for child in page.children], ["HTML", "HTML", "Output"])
        self.assertEqual(self.show("(eq? (app-of page \"test\") app)"), "#t")

    def test_what_is_not_a_page_is_refused(self):
        for wrong in ("5", '(widget-html "one")'):
            with self.assertRaisesRegex(Exception, "my-function: expected the page of an application"):
                self.run_lisp('(app-of %s "my-function")' % wrong)

    def test_the_example_at_the_top_of_the_library(self):
        """The example in the comment, as it is written there."""
        with open(os.path.join(os.path.dirname(lisp_core.__file__), "lib", "application.lsp")) as f:
            lines = f.read().split("\n")
        first = lines.index(";   (define app (make-application))")
        last = next(i for i in range(first, len(lines)) if "app-ref app 'payments))))))" in lines[i])
        page = self.run_lisp("\n".join(line[1:] for line in lines[first:last + 1]))
        add = page.children[0].children[1]
        add.click()
        add.click()
        self.assertEqual((len(page.children[1].children), page.children[2].value), (2, "The total is 200.00"))
        page.children[1].children[0].children[0].click()
        self.assertEqual((len(page.children[1].children), page.children[2].value), (1, "The total is 100.00"))


if __name__ == "__main__":
    unittest.main()
