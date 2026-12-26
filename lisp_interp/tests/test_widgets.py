"""Widgets for the notebook (lisp_widgets.py, lib/widgets.lsp): making them, reading and changing them, the functions called
when they change, and the grid for editing a table. The grid is tested the way the browser works it: by sending the message
a cell edit makes. A widget works without a notebook, so most of this needs none; the last tests run cells in a real kernel."""

import contextlib
import shutil
import tempfile
import unittest

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase
from test_debugging import start_test_kernel

import lisp_jupyter
import lisp_widgets

try:
    import IPython.display
except ImportError:
    IPython = None

try:
    import ipywidgets
except ImportError:
    ipywidgets = None

try:
    import ipydatagrid
except ImportError:
    ipydatagrid = None


@unittest.skipIf(ipywidgets is None or IPython is None, "ipywidgets and IPython are needed")
class TestColumnSlider(LispTestCase):

    TABLE = '(define t (make-table "year" #(2021 2019 2021 2020) "v" #(1 2 3 4)))'

    def setUp(self):
        super().setUp()
        # (display prints, as it does in a notebook, so that the slider catches it)
        self.env = lisp_builtins.make_global_env(output=lambda text: print(text, end=""))

    def parts(self, box):
        """A column slider's (current value, lowest value's label, slider, highest value's label)."""
        current, row = box.children[0].children
        lowest, slider, highest = row.children
        return current, lowest, slider, highest

    def shown(self, box):
        return "".join(output.get("text", "") for output in box.children[1].outputs)

    def test_the_slider_has_the_values_in_order_and_shows_the_rows_of_the_one_it_is_at(self):
        self.run_lisp(self.TABLE + '(define (draw rows year) (display (list year (table-column rows "v"))))')
        box = self.run_lisp('(column-slider t "year" draw)')
        current, lowest, slider, highest = self.parts(box)
        self.assertEqual((lowest.value, highest.value, current.value), ("2019", "2021", "year: <b>2019</b>"))
        self.assertFalse(slider.readout)
        self.assertEqual([label for label, _ in slider.options], ["2019", "2020", "2021"])
        self.assertEqual(slider.value, 0)                                        # starts at the first
        self.assertEqual(self.shown(box), "(2019 #(2))")
        slider.value = 2
        self.assertEqual(self.shown(box), "(2021 #(1 3))")
        self.assertEqual(current.value, "year: <b>2021</b>")

    def test_each_value_is_drawn_once_ahead_of_time_or_when_first_wanted(self):
        self.run_lisp(self.TABLE + '(define drawn 0) (define (draw rows year) (set! drawn (+ drawn 1)))')
        box = self.run_lisp('(column-slider t "year" draw)')
        self.parts(box)[2].value = 2
        self.assertShows("drawn", "3")
        self.run_lisp('(set! drawn 0)')
        box = self.run_lisp('(column-slider t "year" draw :preload #f :value 2020)')
        self.assertShows("drawn", "1")
        self.parts(box)[2].value = 0
        self.parts(box)[2].value = 1
        self.assertShows("drawn", "2")

    def test_an_error_in_draw_is_shown_and_mistakes_are_reported(self):
        self.run_lisp(self.TABLE)
        box = self.run_lisp('(column-slider t "year" (lambda (rows year) (error "no good")))')
        self.assertIn("no good", self.shown(box))
        self.assertLispError('(column-slider t "month" car)', "no column month")
        self.assertLispError('(column-slider t "year" 5)', "draw is a function")
        self.assertLispError('(column-slider t "year" list :value 1999)', "isn't one of")


@unittest.skipIf(ipywidgets is None, "ipywidgets is needed")
class TestWidgets(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "widgets.lsp")')

    def printing(self, src):
        """What the Lisp in src displays."""
        return self.capture(lambda: self.run_lisp(src))

    def test_make_widget_makes_the_ipywidgets_class_with_the_attributes_given(self):
        w = self.run_lisp('(make-widget "IntSlider" :min 0 :max 10 :value 5 :description "n")')
        self.assertIsInstance(w, ipywidgets.IntSlider)
        self.assertEqual((w.min, w.max, w.value, w.description), (0, 10, 5, "n"))

    def test_an_attribute_written_with_hyphens_is_the_one_with_underscores(self):
        w = self.run_lisp('(make-widget "Button" :button-style "danger")')
        self.assertEqual(w.button_style, "danger")

    def test_a_list_is_a_list_a_hash_table_a_dict_and_the_empty_list_an_empty_one_where_none_is_not_allowed(self):
        self.run_lisp('(define a (make-widget "Label")) (define b (make-widget "Label"))')
        box = self.run_lisp('(make-widget "VBox" :children (list a b))')
        self.assertEqual(len(box.children), 2)
        self.assertEqual(self.run_lisp('(make-widget "VBox" :children (list))').children, ())
        self.run_lisp('(define h (make-hash-table)) (hash-table-set! h "description_width" "initial")')
        self.assertEqual(self.run_lisp('(make-widget "IntSlider" :style h)').style.description_width, "initial")

    def test_a_class_or_an_attribute_that_is_not_there_is_an_error_that_suggests_the_nearest(self):
        self.assertLispError('(make-widget "IntSlidr")', "did you mean IntSlider")
        self.assertLispError('(make-widget "IntSlider" :mn 2)', "did you mean min")
        self.assertLispError('(make-widget "IntSlider" :min "x")', "expected an int")
        self.assertLispError('(make-widget "IntSlider" :min)', ":name value pairs")
        self.assertLispError('(make-widget "IntSlider" "min" 2)', "expected a keyword")
        self.assertLispError('(make-widget "Layout" :_dom_classes 2)', "no attribute")

    def test_widget_get_and_widget_set_read_and_change_an_attribute(self):
        self.run_lisp('(define s (make-widget "IntSlider" :value 3))')
        self.assertShows('(widget-get s "value")', "3")
        self.run_lisp('(widget-set! s "value" 8)')
        self.assertShows('(widget-get s "value")', "8")
        self.assertShows('(widget-get (make-widget "Dropdown" :options (list "a" "b")) "options")', '("a" "b")')
        self.assertShows('(widget-get (make-widget "Text") "value")', '""')
        self.assertLispError('(widget-set! s "value" "a")', "expected an int")
        self.assertLispError('(widget-get s "nonsense")', "no attribute")
        self.assertLispError('(widget-get 5 "value")', "expected a widget")

    def test_a_function_is_called_with_the_new_value_when_the_value_changes_by_the_user_or_by_widget_set(self):
        self.run_lisp('(define s (make-widget "IntSlider")) '
                      '(widget-on-change s "value" (lambda (v) (display (format "value {}\\n" v))))')
        self.assertEqual(self.printing('(widget-set! s "value" 4)'), "value 4\n")
        slider = self.env[lisp_core.Symbol("s")]
        self.assertEqual(self.capture(lambda: setattr(slider, "value", 6)), "value 6\n")

    def capture(self, python_function):
        """What the function makes the Lisp display (outside a notebook, an Output widget captures nothing), then what it
        prints as Python: the report of an error in a callback."""
        self.out.clear()
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            python_function()
        return self.printed() + printed.getvalue()

    def test_the_context_is_passed_as_the_last_argument_if_one_is_given(self):
        self.run_lisp('(define b (make-widget "Button")) (define s (make-widget "IntSlider"))'
                      '(widget-on-click b (lambda (where) (display (list "clicked" where))) :context "the button")'
                      '(widget-on-change s "value" (lambda (v where) (display (list v where))) :context (list 1 2))')
        self.assertEqual(self.capture(self.env[lisp_core.Symbol("b")].click), '("clicked" "the button")')
        self.assertEqual(self.printing('(widget-set! s "value" 4)'), '(4 (1 2))')

    def test_a_click_calls_the_function(self):
        self.run_lisp('(define b (make-widget "Button")) (widget-on-click b (lambda () (display "clicked")))')
        self.assertEqual(self.capture(self.env[lisp_core.Symbol("b")].click), "clicked")
        self.assertLispError('(widget-on-click (make-widget "IntSlider") (lambda () 1))', "no click")

    def test_an_error_in_the_function_is_reported_and_does_not_stop_the_widget(self):
        self.run_lisp('(define b (make-widget "Button")) (widget-on-click b (lambda () (error "boom")))')
        shown = self.capture(self.env[lisp_core.Symbol("b")].click)
        self.assertIn("Error: boom", shown)

    def test_what_a_function_displays_goes_to_the_output_widget_it_is_given(self):
        entered = []

        class FakeOutput(ipywidgets.Output):
            def __enter__(self):
                entered.append("in")

            def __exit__(self, *details):
                entered.append("out")

        self.env[lisp_core.Symbol("out")] = FakeOutput()
        self.run_lisp('(define b (make-widget "Button")) (widget-on-click b (lambda () (error "boom")) :output out)')
        shown = self.capture(self.env[lisp_core.Symbol("b")].click)
        self.assertEqual(entered, ["in", "out"])
        self.assertIn("Error: boom", shown)
        self.assertLispError('(widget-on-click b (lambda () 1) :output 5)', "Output widget")
        self.assertLispError('(widget-on-click b (lambda () 1) :out out)', "isn't an option")
        self.assertLispError('(widget-on-click b (lambda () 1) :output)', ":name value pairs")

    def test_widget_capture_runs_a_function_inside_the_output_widget_and_widget_clear_empties_it(self):
        self.run_lisp('(define out (make-widget "Output"))')
        self.assertShows('(widget-capture out (lambda () 42))', "42")
        out = self.env[lisp_core.Symbol("out")]
        with mock.patch.object(out, "clear_output") as cleared:
            self.run_lisp("(widget-clear out)")
        cleared.assert_called_once()
        self.assertLispError('(widget-capture 5 (lambda () 1))', "Output widget")

    def test_widget_link_links_the_two_in_the_browser(self):
        self.run_lisp('(define a (make-widget "IntSlider")) (define b (make-widget "IntSlider"))')
        link = self.run_lisp('(widget-link a "value" b "value")')
        self.assertIsInstance(link, ipywidgets.widgets.widget_link.Link)

    def test_widget_close_closes_it(self):
        self.run_lisp('(define s (make-widget "IntSlider")) (widget-close s)')
        self.assertFalse(self.env[lisp_core.Symbol("s")].comm)

    def test_display_widget_hands_the_widget_to_the_environment_and_a_console_cannot_show_one(self):
        self.assertLispError('(display-widget (make-widget "IntSlider"))', "only a Jupyter notebook")
        shown = []
        env = lisp_builtins.make_global_env(widget=shown.append)
        for expr in lisp_core.parse('(display-widget (make-widget "IntSlider"))'):
            lisp_core.seval(expr, env)
        self.assertIsInstance(shown[0], ipywidgets.IntSlider)
        self.assertLispError("(display-widget 5)", "expected a widget")

    # --- lib/widgets.lsp ---

    def test_a_slider_is_of_whole_numbers_if_its_ends_and_step_are(self):
        self.assertIsInstance(self.run_lisp("(widget-slider 1 30 :value 15)"), ipywidgets.IntSlider)
        self.assertIsInstance(self.run_lisp("(widget-slider 0 1.0 :step 0.1)"), ipywidgets.FloatSlider)
        w = self.run_lisp('(widget-slider 1 30 :value 15 :description "years")')
        self.assertEqual((w.min, w.max, w.value, w.description, w.continuous_update), (1, 30, 15, "years", False))
        self.assertEqual(self.run_lisp("(widget-slider 3 9)").value, 3)

    def test_the_widgets_of_the_library_call_their_function_when_they_change(self):
        self.run_lisp('(define s (widget-slider 1 30 :on-change (lambda (v) (display (list "slider" v)))))'
                      '(define d (widget-dropdown (list "a" "b") :on-change (lambda (v) (display (list "drop" v)))))'
                      '(define c (widget-checkbox :on-change (lambda (v) (display (list "check" v)))))'
                      '(define t (widget-text :on-change (lambda (v) (display (list "text" v)))))')
        self.assertEqual(self.printing('(widget-set! s "value" 5)'), '("slider" 5)')
        self.assertEqual(self.printing('(widget-set! d "value" "b")'), '("drop" "b")')
        self.assertEqual(self.printing('(widget-set! c "value" #t)'), '("check" #t)')
        self.assertEqual(self.printing('(widget-set! t "value" "hi")'), '("text" "hi")')

    def test_the_other_widgets_of_the_library(self):
        self.assertEqual(self.run_lisp('(widget-dropdown (list "a" "b") :value "b")').value, "b")
        self.assertEqual(self.run_lisp('(widget-dropdown (list "a" "b"))').value, "a")
        button = self.run_lisp('(widget-button "go" (lambda () (display "went")) :button-style "success")')
        self.assertEqual((button.description, button.button_style), ("go", "success"))
        self.assertEqual(self.capture(button.click), "went")
        self.assertIsInstance(self.run_lisp("(widget-output)"), ipywidgets.Output)
        self.run_lisp("(define s (widget-slider 1 2)) (define d (widget-checkbox))")
        self.assertIsInstance(self.run_lisp("(widget-column s d)"), ipywidgets.VBox)
        self.assertEqual(len(self.run_lisp("(widget-row s d)").children), 2)
        self.assertEqual(self.run_lisp('(widget-text :value "x" :placeholder "p")').placeholder, "p")


@unittest.skipIf(ipywidgets is None, "ipywidgets is needed")
class TestActionPanel(LispTestCase):
    """widget-actions: tabs (or an accordion) of fields, each with a button that calls the function with the page and its answers."""

    PANEL = '''
      (define heard (list))
      (define panel
        (widget-actions
          (list (list "Floater cap" "The most the coupon can reach."
                      (list "cap" 'number "Cap %" 8.5)
                      (list "index" 'dropdown "Index" "SOFR" (list "SOFR" "Term SOFR")))
                (list "PAC bands" (list "low" 'integer "Low PSA" 100) (list "high" 'integer "High PSA" 300)
                      (list "lock" 'checkbox "Lock" #f) (list "note" 'text "Note" "")))
          :on-go (lambda (action answers) (display (list action answers)))
          :heading "<b>Tranche A</b>"))'''

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "widgets.lsp")')
        self.run_lisp(self.PANEL)
        self.panel = self.env[lisp_core.Symbol("panel")]

    def tabs(self):
        return self.panel.children[1]

    def fields(self, page):
        """The widgets of a page, above its button."""
        return self.tabs().children[page].children[0].children

    def buttons(self, page):
        """The buttons of a page, in a row below its fields."""
        return self.tabs().children[page].children[1].children

    def go(self, page, button=0):
        """Press a button of a page; return what the function displayed."""
        self.out.clear()
        self.buttons(page)[button].click()
        return self.printed()

    def test_the_panel_is_a_heading_the_tabs_and_a_place_for_output(self):
        heading, tabs, output = self.panel.children
        self.assertEqual(heading.value, "<b>Tranche A</b>")
        self.assertIsInstance(tabs, ipywidgets.Tab)
        self.assertEqual(tabs.titles, ("Floater cap", "PAC bands"))
        self.assertIsInstance(output, ipywidgets.Output)
        self.assertEqual([page.children[1].children[0].description for page in tabs.children], ["Go", "Go"])

    def test_an_accordion_and_another_button_label_can_be_asked_for(self):
        self.run_lisp('''(define a (widget-actions (list (list "One") (list "Two")) :style "accordion" :button "Do it" :on-go (lambda (a b) 1)))''')
        accordion = self.env[lisp_core.Symbol("a")].children[1]
        self.assertIsInstance(accordion, ipywidgets.Accordion)
        self.assertEqual(accordion.titles, ("One", "Two"))
        self.assertEqual(accordion.children[0].children[1].children[0].description, "Do it")

    def test_the_button_calls_the_function_with_the_page_and_its_answers(self):
        self.assertEqual(self.go(0), '("Floater cap" (("cap" . 8.5) ("index" . "SOFR")))')
        self.assertEqual(self.go(1), '("PAC bands" (("low" . 100) ("high" . 300) ("lock" . #f) ("note" . "")))')

    def test_the_answers_are_what_the_user_has_put_in_the_fields(self):
        fields = self.fields(0)                                    # (the text, the cap, the index)
        self.assertEqual(len(fields), 3)
        fields[1].value = 9.25
        fields[2].value = "Term SOFR"
        self.assertEqual(self.go(0), '("Floater cap" (("cap" . 9.25) ("index" . "Term SOFR")))')

    def test_a_string_in_a_page_is_a_line_of_text_not_a_field(self):
        text = self.fields(0)[0]
        self.assertIsInstance(text, ipywidgets.HTML)
        self.assertEqual(text.value, "The most the coupon can reach.")
        self.assertShows('(widget-actions-answers panel "Floater cap")', '(("cap" . 8.5) ("index" . "SOFR"))')

    def test_the_fields_have_the_kind_of_widget_that_was_asked_for(self):
        self.assertEqual([type(f).__name__ for f in self.fields(1)], ["IntText", "IntText", "Checkbox", "Text"])
        self.assertEqual([type(f).__name__ for f in self.fields(0)], ["HTML", "FloatText", "Dropdown"])
        self.assertEqual(self.fields(0)[1].description, "Cap %")

    def test_a_field_can_be_set_the_heading_changed_a_page_brought_to_the_front_and_the_panel_hidden(self):
        self.run_lisp('(widget-actions-set! panel "PAC bands" "low" 150)')
        self.assertShows('(widget-actions-answers panel "PAC bands")', '(("low" . 150) ("high" . 300) ("lock" . #f) ("note" . ""))')
        self.run_lisp('(widget-actions-heading panel "<b>Tranche B</b>")')
        self.assertEqual(self.panel.children[0].value, "<b>Tranche B</b>")
        self.run_lisp('(widget-actions-select panel "PAC bands")')
        self.assertEqual(self.tabs().selected_index, 1)
        self.run_lisp("(widget-visible panel #f)")
        self.assertEqual(self.panel.layout.display, "none")
        self.run_lisp("(widget-visible panel #t)")
        self.assertIsNone(self.panel.layout.display)

    def test_what_the_function_displays_goes_to_the_panels_own_output_and_an_error_in_it_is_reported_there_too(self):
        self.run_lisp('(define bad (widget-actions (list (list "Go on" (list "n" \'number "n" 1))) :on-go (lambda (action answers) (error "boom"))))')
        bad = self.env[lisp_core.Symbol("bad")]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bad.children[1].children[0].children[1].children[0].click()          # (the Go button of the first page)
        self.assertIn("Error: boom", out.getvalue())

    def test_the_arguments_are_checked(self):
        self.assertLispError('(widget-actions (list (list "a")))', ":on-go is the function")
        self.assertLispError('(widget-actions (list (list "a")) :buttons (list))', ":on-go is the function")
        self.assertLispError('(widget-actions (list (list "a" (list "x" (quote colour) "X" 1))) :on-go (lambda (a b) 1))', "kind colour")
        self.assertLispError('(widget-actions-answers panel "Nope")', "no page Nope")
        self.assertLispError('(widget-actions-set! panel "PAC bands" "zzz" 1)', "no field zzz")
        self.assertLispError('(widget-actions-select panel "Nope")', "no page Nope")
        self.assertLispError('(widget-actions-heading (make-widget "VBox") "x")', "made by widget-actions")

    def test_a_page_can_have_several_buttons_each_with_its_own_function(self):
        self.run_lisp('''(define several
                         (widget-actions
                           (list (list "One" (list "n" 'integer "n" 5)) (list "Two" (list "s" 'text "s" "x")))
                           :buttons (list (cons "Look" (lambda (action answers) (display (list "look" action answers))))
                                          (cons "Do" (lambda (action answers) (display (list "do" action answers)))))))''')
        self.panel = self.env[lisp_core.Symbol("several")]
        self.assertEqual([[b.description for b in self.buttons(page)] for page in (0, 1)], [["Look", "Do"], ["Look", "Do"]])
        self.assertEqual([b.button_style for b in self.buttons(0)], ["", "primary"])         # (the last is the main one)
        self.assertEqual(self.go(0, 0), '("look" "One" (("n" . 5)))')
        self.assertEqual(self.go(1, 1), '("do" "Two" (("s" . "x")))')

    def test_the_output_is_cleared_before_each_button_and_by_widget_actions_clear(self):
        self.run_lisp('''(define says (widget-actions (list (list "One"))
                                         :buttons (list (cons "A" (lambda (t a) (display "a"))) (cons "B" (lambda (t a) (display "b"))))))''')
        panel = self.env[lisp_core.Symbol("says")]
        output = panel.children[2]
        with mock.patch.object(type(output), "clear_output") as clear:
            panel.children[1].children[0].children[1].children[0].click()
            panel.children[1].children[0].children[1].children[1].click()
            self.assertEqual(clear.call_count, 2)
            self.run_lisp("(widget-actions-clear says)")
            self.assertEqual(clear.call_count, 3)
        self.assertLispError('(widget-actions-clear (make-widget "VBox"))', "made by widget-actions")

    def test_the_label_of_a_button_can_be_changed_on_every_page(self):
        self.run_lisp('''(define labels (widget-actions (list (list "One") (list "Two"))
                                         :buttons (list (cons "A" (lambda (t a) 1)) (cons "B" (lambda (t a) 2)))))
                         (widget-actions-button-label! labels 1 "Change")''')
        tabs = self.env[lisp_core.Symbol("labels")].children[1]
        self.assertEqual([[b.description for b in page.children[1].children] for page in tabs.children], [["A", "Change"], ["A", "Change"]])
        self.assertLispError('(widget-actions-button-label! labels 2 "Nope")', "no button number 2")
        self.assertLispError('(widget-actions-button-label! (make-widget "VBox") 0 "x")', "made by widget-actions")

    def test_a_textarea_field_is_several_lines_of_text(self):
        self.run_lisp('''(define lines (widget-actions (list (list "Names" (list "names" 'textarea "Names" "A1\\nA2")))
                                                      :on-go (lambda (action answers) (display answers))))''')
        panel = self.env[lisp_core.Symbol("lines")]
        area = panel.children[1].children[0].children[0].children[0]
        self.assertIsInstance(area, ipywidgets.Textarea)
        self.assertEqual(area.value, "A1\nA2")
        area.value = "B1\nB2\nB3"
        self.assertShows('(widget-actions-answers lines "Names")', '(("names" . "B1\nB2\nB3"))')

    def test_a_widget_can_be_given_a_value_to_carry(self):
        self.run_lisp('(define w (make-widget "IntSlider"))')
        self.assertShows("(widget-tag w)", "()")
        self.run_lisp('(widget-set-tag! w (list 1 "two"))')
        self.assertShows("(widget-tag w)", '(1 "two")')
        self.assertLispError("(widget-tag 5)", "expected a widget")


@unittest.skipIf(ipydatagrid is None, "ipydatagrid is needed")
class TestGridCharts(LispTestCase):
    """Bars in a column of a grid (bar-renderer), HTML in one (html-renderer), and the little charts of sparklines that go in it: all of a column on one scale."""

    def setUp(self):
        super().setUp()
        self.run_lisp('''(define t (make-table "id" (vector "a" "b" "c") "bal" #(6000000.0 4000000.0 1500000.0) "n" #(1 2 3)))''')

    def points(self, svg, element="polyline"):
        """The (x, y) points of the first element of this kind in an svg's text."""
        text = re.search(r"<%s points='([^']*)'" % element, svg).group(1)
        return [tuple(float(v) for v in pair.split(",")) for pair in text.split()]

    def test_a_bar_renderer_draws_a_column_of_numbers_as_bars_on_one_scale(self):
        grid = self.run_lisp('(table-grid t :renderers (list (list "bal" (bar-renderer))))')
        bar = grid.renderers["bal"]
        self.assertIsInstance(bar, ipydatagrid.BarRenderer)
        self.assertEqual(bar.bar_value.value, "(cell.value / 6000000.0)")             # (the biggest number is the whole cell)
        self.assertEqual(grid.column_widths["bal"], 140)
        self.assertEqual(grid.column_widths["id"], 40)                                  # (the other columns are as wide as their text)
        self.assertEqual(list(grid.data["bal"]), [6000000.0, 4000000.0, 1500000.0])      # (the cells are still the numbers)

    def test_a_bar_renderer_can_be_given_its_scale_color_and_width_and_no_text(self):
        grid = self.run_lisp('(table-grid t :renderers (list (list "n" (bar-renderer :max 10 :color "#d62728" :show-text #f :width 90))))')
        bar = grid.renderers["n"]
        self.assertEqual(bar.bar_value.value, "(cell.value / 10.0)")
        self.assertEqual((bar.bar_color, bar.show_text, grid.column_widths["n"]), ("#d62728", False, 90))

    def test_a_new_table_in_the_grid_has_the_scale_of_its_own_biggest_number(self):
        grid = self.run_lisp('(table-grid t :renderers (list (list "bal" (bar-renderer))))')
        self.env[lisp_core.Symbol("g")] = grid
        self.run_lisp('''(grid-set-table! g (make-table "id" (vector "a" "b") "bal" #(50.0 200.0) "n" #(1 2)))''')
        self.assertEqual(grid.renderers["bal"].bar_value.value, "(cell.value / 200.0)")

    def test_an_html_renderer_draws_a_column_whose_cells_are_html_and_the_column_is_not_as_wide_as_the_text(self):
        self.run_lisp('''(define u (table-add-column t "chart" (sparklines (list (vector 3.0 2.0 1.0) (vector 2.0 1.0) (vector 1.0)))))''')
        grid = self.run_lisp('(table-grid u :renderers (list (list "chart" (html-renderer :width 110))))')
        self.assertIsInstance(grid.renderers["chart"], ipydatagrid.HtmlRenderer)
        self.assertEqual(grid.column_widths["chart"], 110)
        self.assertTrue(grid.data["chart"][0].startswith("<svg"))

    def test_what_is_wrong_with_the_renderers_is_said(self):
        self.assertLispError('(table-grid t :renderers (list (list "nowhere" (bar-renderer))))', "the table has no column nowhere")
        self.assertLispError('(table-grid t :renderers (list (list "id" (bar-renderer))))', "the column id is not a column of numbers")
        self.assertLispError('(table-grid t :renderers (list (list "bal" 5)))', "a list of (column renderer)")
        self.assertLispError('(table-grid t :renderers (list "bal"))', "a list of (column renderer)")
        self.assertLispError("(bar-renderer :max 0)", ":max is a number above 0")
        self.assertLispError("(bar-renderer :colour 1)", "isn't an option")
        self.assertLispError("(html-renderer :max 5)", "isn't an option")

    def test_a_sparkline_is_an_svg_of_the_numbers_from_the_top_to_0(self):
        svgs = self.run_lisp("(sparklines (list (vector 100.0 50.0 0.0)) :width 21 :height 12)")
        svg = svgs.items[0]
        self.assertTrue(svg.startswith("<svg xmlns='http://www.w3.org/2000/svg' width='21' height='12'"))
        self.assertEqual(self.points(svg), [(1.0, 1.0), (10.5, 6.0), (20.0, 11.0)])           # (the biggest at the top, 0 at the bottom, a pixel in from the edges)
        self.assertEqual(len(self.points(svg, "polygon")), 5)                                  # (and the area under it, down to the bottom corners)

    def test_all_the_sparklines_have_one_scale_the_biggest_number_and_the_longest_vector(self):
        svgs = self.run_lisp("(sparklines (list (vector 100.0 50.0 0.0) (vector 50.0 25.0) (vector) (vector 0.0)) :width 21 :height 12 :fill #f)").items
        big, small, none, zero = svgs
        self.assertEqual(self.points(small), [(1.0, 6.0), (10.5, 8.5)])                         # (half the height, and it ends at the middle: it is 2 of 3 months)
        self.assertEqual(none, "")
        self.assertEqual(self.points(zero), [(1.0, 11.0)])
        self.assertNotIn("<polygon", big)
        scaled = self.run_lisp("(sparklines (list (vector 50.0)) :max 100 :width 21 :height 12)").items[0]
        self.assertEqual(self.points(scaled), [(1.0, 6.0)])

    def test_a_long_vector_is_cut_to_a_point_for_each_pixel_and_keeps_its_ends(self):
        svg = self.run_lisp("(sparklines (list (vector-range 0 360)) :width 40)").items[0]
        points = self.points(svg)
        self.assertLessEqual(len(points), 40)
        self.assertEqual((points[0][0], points[-1][0]), (1.0, 39.0))
        self.assertEqual(self.run_lisp("(vector-length (sparklines (list (vector 1.0) (vector 2.0) (vector 3.0))))"), 3)

    def test_what_is_wrong_with_the_arguments_of_sparklines_is_said(self):
        self.assertLispError("(sparklines (list 5))", "a list of vectors of numbers")
        self.assertLispError("(sparklines (list (vector 1.0)) :width 2)", "at least 4")
        self.assertLispError("(sparklines (list (vector 1.0)) :size 5)", "isn't an option")
        self.assertShows("(vector-length (sparklines '()))", "0")


class TestTableGrid(LispTestCase):

    TABLE = '''(define t (make-table "id" (vector "a" "b" "c")
                                     "bal" (vector 100.5 200.0 300.25)
                                     "n" #(1 2 3)
                                     "d" (vector (date 2026 1 5) (date 2026 2 6) (date 2026 3 7))))'''

    def setUp(self):
        super().setUp()
        self.run_lisp(self.TABLE)
        self.grid = self.run_lisp("(table-grid t)")
        self.env[lisp_core.Symbol("g")] = self.grid

    def edit(self, row, column_index, value):
        """The message the browser sends when the user types a value into a cell."""
        self.grid._DataGrid__handle_custom_msg(
            None, {"event_type": "cell-changed", "row": row, "column_index": column_index, "value": value}, [])

    def test_the_grid_shows_the_table_and_can_be_edited(self):
        self.assertIsInstance(self.grid, ipydatagrid.DataGrid)
        self.assertTrue(self.grid.editable)
        self.assertEqual(list(self.grid.data.columns), ["id", "bal", "n", "d"])
        self.assertEqual(list(self.grid.data["bal"]), [100.5, 200.0, 300.25])
        self.assertEqual(list(self.grid.data["d"]), ["2026-01-05", "2026-02-06", "2026-03-07"])
        self.assertFalse(self.run_lisp("(table-grid t :editable #f)").editable)

    def test_a_float32_column_shows_the_numbers_as_they_were_written(self):
        self.run_lisp("(define f (make-table \"x\" (vector 0.1 0.2)))")
        self.assertEqual(list(self.run_lisp("(table-grid f)").data["x"]), [0.1, 0.2])

    def test_grid_table_without_edits_is_the_table(self):
        self.assertShows("(equal? (grid-table g) t)", "#t")

    def test_the_edits_are_in_the_table_that_grid_table_gives_and_the_other_cells_are_as_they_were(self):
        self.edit(1, 1, 250.5)
        self.edit(0, 0, "zz")
        self.edit(2, 3, "2026-12-25")
        self.edit(0, 2, 7)
        self.assertShows("(grid-table g)", '(("id" . #("zz" "b" "c")) ("bal" . #(100.5 250.5 300.25)) '
                                           '("n" . #(7 2 3)) ("d" . #(2026-01-05 2026-02-06 2026-12-25)))')
        self.assertShows('(table-column t "bal")', "#(100.5 200.0 300.25)")     # (the table the grid was made from is not changed)

    def test_each_column_keeps_its_type(self):
        self.edit(0, 1, 5.5)
        self.edit(0, 2, 9)
        table = self.run_lisp("(grid-table g)")
        types = {str(p.car): p.cdr.items.dtype for p in lisp_core.pairs_to_list(table)}
        self.assertEqual(str(types["bal"]), "float64")
        self.assertEqual(str(types["n"]), "int64")
        self.assertEqual(str(types["id"]), "object")

    def test_a_column_keeps_its_single_precision_type_too(self):
        self.use_single_precision()
        self.run_lisp(self.TABLE)
        self.run_lisp("(define g1 (table-grid t))")
        grid = self.env[lisp_core.Symbol("g1")]
        grid._DataGrid__handle_custom_msg(None, {"event_type": "cell-changed", "row": 0, "column_index": 1, "value": 5.5}, [])
        table = self.run_lisp("(grid-table g1)")
        types = {str(p.car): p.cdr.items.dtype for p in lisp_core.pairs_to_list(table)}
        self.assertEqual((str(types["bal"]), str(types["n"])), ("float32", "int32"))

    def test_a_missing_value_is_an_empty_cell_and_stays_missing_unless_it_is_edited(self):
        self.run_lisp('(define m (make-table "x" #(1.5 2.5) "s" (vector "a" "b")))')
        grid = self.run_lisp("(table-grid m)")
        self.assertEqual(list(grid.data["x"]), [1.5, 2.5])
        self.env[lisp_core.Symbol("h")] = grid
        grid._DataGrid__handle_custom_msg(None, {"event_type": "cell-changed", "row": 0, "column_index": 0, "value": None}, [])
        self.assertShows('(vector-nan? (table-column (grid-table h) "x"))', "#(1 0)")

    def test_a_column_of_zeros_and_ones_takes_any_whole_number_typed_in_it(self):
        """A vector of 0s and 1s is stored in the smallest integers (it is a mask as well): a grid of one must not refuse 360."""
        self.run_lisp('(define zeros (table-grid (make-table "wam" (make-vector 3 0) "flag" (vector 1 0 1))))')
        grid = self.env[lisp_core.Symbol("zeros")]
        grid._DataGrid__handle_custom_msg(None, {"event_type": "cell-changed", "row": 1, "column_index": 0, "value": 360}, [])
        grid._DataGrid__handle_custom_msg(None, {"event_type": "cell-changed", "row": 2, "column_index": 1, "value": 1000}, [])
        self.assertShows("(grid-table zeros)", '(("wam" . #(0 360 0)) ("flag" . #(1 0 1000)))')

    def test_a_value_that_does_not_fit_its_column_is_an_error_that_says_where(self):
        self.edit(0, 1, "lots")
        self.assertLispError("(grid-table g)", "column bal, row 0")
        self.edit(0, 1, 5.5)
        self.edit(1, 2, 2.5)
        self.assertLispError("(grid-table g)", "column n, row 1: 2.5 is not a whole number")
        self.edit(1, 2, 2)
        self.edit(2, 3, "next week")
        self.assertLispError("(grid-table g)", "not a date written YYYY-MM-DD")

    def test_grid_on_edit_is_called_with_the_column_the_row_and_the_value(self):
        self.run_lisp('(grid-on-edit g (lambda (column row value) (display (list column row value))))')
        self.out.clear()
        self.edit(1, 1, 250.5)
        self.edit(2, 3, "2026-12-25")
        self.edit(0, 0, "zz")
        self.assertEqual(self.printed(), '("bal" 1 250.5)("d" 2 2026-12-25)("id" 0 "zz")')

    def test_the_context_of_grid_on_edit_is_the_last_argument_so_one_function_can_tell_the_grids_apart(self):
        self.run_lisp('(define other (table-grid (make-table "k" #(1 2))))')
        other = self.env[lisp_core.Symbol("other")]
        self.run_lisp('(define (heard column row value where) (display (list where column row value)))'
                      '(grid-on-edit g heard :context "loans")(grid-on-edit other heard :context "others")')
        self.out.clear()
        self.edit(1, 1, 250.5)
        other._DataGrid__handle_custom_msg(None, {"event_type": "cell-changed", "row": 0, "column_index": 0, "value": 9}, [])
        self.assertEqual(self.printed(), '("loans" "bal" 1 250.5)("others" "k" 0 9)')

    def click(self, row, column_index, value, primary_key_row=None, region="body"):
        """The message the browser sends when the user clicks a cell."""
        columns = list(self.grid.data.columns)
        self.grid._DataGrid__handle_custom_msg(None, {
            "event_type": "cell-click", "region": region, "column": columns[column_index] if column_index >= 0 else None,
            "column_index": column_index, "row": row, "primary_key_row": row if primary_key_row is None else primary_key_row,
            "cell_value": value}, [])

    def test_grid_on_click_is_called_with_the_column_the_row_and_the_value_of_the_cell_clicked(self):
        self.run_lisp('(grid-on-click g (lambda (column row value) (display (list column row value))))')
        self.out.clear()
        self.click(1, 1, 200.0)
        self.click(2, 0, "c")
        self.click(0, 3, "2026-01-05")
        self.assertEqual(self.printed(), '("bal" 1 200.0)("id" 2 "c")("d" 0 2026-01-05)')

    def test_grid_on_click_says_the_place_in_the_table_when_the_grid_is_sorted_and_ignores_the_headings(self):
        self.run_lisp('(grid-on-click g (lambda (column row value) (display (list column row value))))')
        self.out.clear()
        self.click(0, 1, 300.25, primary_key_row=2)           # (the top row of a grid sorted the other way round)
        self.click(0, 1, None, region="column-header")
        self.click(1, -1, None, region="row-header")
        self.click(0, -1, None, region="corner-header")
        self.assertEqual(self.printed(), '("bal" 2 300.25)')

    def test_grid_on_click_takes_a_context_and_an_output_widget(self):
        self.run_lisp('(grid-on-click g (lambda (column row value where) (display (list where row))) :context "loans")')
        self.out.clear()
        self.click(1, 1, 200.0)
        self.assertEqual(self.printed(), '("loans" 1)')
        self.assertLispError("(grid-on-click g (lambda () 1) :output 5)", "Output widget")
        self.assertLispError("(grid-on-click g (lambda () 1) :where 5)", "isn't an option")
        self.assertLispError("(grid-on-click 5 (lambda () 1))", "made by table-grid")
        self.assertLispError("(grid-on-click g 5)", "expected a function")

    def test_grid_set_table_shows_another_table_and_forgets_the_edits(self):
        self.edit(0, 0, "zz")
        self.run_lisp('(grid-set-table! g (make-table "k" #(1 2) "v" (vector "p" "q")))')
        self.assertEqual(list(self.grid.data.columns), ["k", "v"])
        self.assertShows("(grid-table g)", '(("k" . #(1 2)) ("v" . #("p" "q")))')
        self.edit(1, 1, "z")
        self.assertShows("(grid-table g)", '(("k" . #(1 2)) ("v" . #("p" "z")))')

    def test_other_attributes_of_the_grid_are_given_by_keyword(self):
        grid = self.run_lisp("(table-grid t :base-row-size 40 :auto-fit-columns #t)")
        self.assertEqual(grid.base_row_size, 40)
        self.assertTrue(grid.auto_fit_columns)
        self.assertLispError("(table-grid t :nonsense 1)", "no attribute")

    def test_a_grid_is_as_tall_as_its_rows_up_to_fifteen_unless_it_is_given_a_layout(self):
        self.assertEqual(self.grid.layout.height, "116px")             # three rows: a heading, three rows and some room
        self.assertEqual(self.run_lisp("(table-grid t :base-row-size 30)").layout.height, "146px")
        self.run_lisp('(define long (make-table "x" (vector-range 100)))')
        self.assertEqual(self.run_lisp("(table-grid long)").layout.height, "356px")
        self.assertEqual(self.run_lisp('(table-grid t :layout (make-widget "Layout" :height "50px"))').layout.height, "50px")

    def test_a_grid_that_is_as_tall_as_its_rows_becomes_as_tall_as_the_rows_of_a_new_table(self):
        self.run_lisp('(grid-set-table! g (make-table "x" (vector-range 100)))')
        self.assertEqual(self.grid.layout.height, "356px")
        self.run_lisp('(grid-set-table! g (make-table "x" (vector-range 2)))')
        self.assertEqual(self.grid.layout.height, "96px")
        self.run_lisp('(define fixed (table-grid t :layout (make-widget "Layout" :height "50px")))')
        self.run_lisp('(grid-set-table! fixed (make-table "x" (vector-range 100)))')
        self.assertEqual(self.env[lisp_core.Symbol("fixed")].layout.height, "50px")         # (a height that was asked for stays)

    def test_the_arguments_are_checked(self):
        self.assertLispError("(table-grid 5)", "not a table")
        self.assertLispError("(table-grid '())", "no columns")
        self.assertLispError("(grid-table 5)", "made by table-grid")
        self.assertLispError("(grid-on-edit 5 (lambda () 1))", "made by table-grid")
        self.assertLispError('(grid-set-table! g 5)', "not a table")
        with mock.patch.object(lisp_widgets, "EDIT_ROWS_LIMIT", 2):
            self.assertLispError("(table-grid t)", "more than a grid can carry")


@unittest.skipIf(ipywidgets is None or ipydatagrid is None or IPython is None, "ipywidgets, ipydatagrid and IPython are needed")
class TestTheKeyboardOfAGrid(LispTestCase):
    """In a notebook, JupyterLab's own keyboard shortcuts (a digit makes the cell a heading, m a Markdown cell) must not run for what is typed
    in a grid, or at a button beside it: a widget that has a grid is shown with a script that says so (GRID_KEYBOARD_SCRIPT, which a browser runs)."""

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "widgets.lsp") (define t (make-table "bal" (vector 100.5 200.0)))')
        self.shown = []
        patcher = mock.patch.object(lisp_jupyter, "_ipy_display", side_effect=self.shown.append)
        patcher.start()
        self.addCleanup(patcher.stop)

    def show(self, source):
        lisp_jupyter._notebook_widget(self.run_lisp(source))

    def test_a_grid_is_shown_with_the_script_before_it(self):
        self.show("(table-grid t)")
        script, grid = self.shown
        self.assertIsInstance(script, IPython.display.Javascript)
        self.assertIn("data-lm-suppress-shortcuts", script.data)
        self.assertIsInstance(grid, ipydatagrid.DataGrid)

    def test_so_is_a_widget_with_a_grid_somewhere_in_it(self):
        self.show('(widget-column (widget-button "go" (lambda () 1)) (widget-column (table-grid t)))')
        self.assertEqual(len(self.shown), 2)
        self.assertIsInstance(self.shown[0], IPython.display.Javascript)

    def test_a_widget_with_no_grid_is_shown_as_it_is(self):
        self.show('(widget-column (widget-button "go" (lambda () 1)) (widget-text))')
        self.assertEqual(len(self.shown), 1)
        self.assertIsInstance(self.shown[0], ipywidgets.VBox)

    def test_the_script_names_the_elements_it_is_about(self):
        script = lisp_jupyter.GRID_KEYBOARD_SCRIPT
        for name in ("focusin", "mouseup", ".lm-DataGrid", ".lm-DataGrid-viewport", ".jupyter-widgets", "data-lm-suppress-shortcuts"):
            self.assertIn(name, script)


class TestWidgetsInAKernel(unittest.TestCase):
    """Widgets in a real Jupyter kernel, worked as the browser works them: by the messages a click and a change make."""

    @classmethod
    def setUpClass(cls):
        if ipywidgets is None:
            raise unittest.SkipTest("ipywidgets is needed")
        cls.tmp = tempfile.mkdtemp()
        cls.frontend = start_test_kernel(cls.tmp, "lisp-widget-test")

    @classmethod
    def tearDownClass(cls):
        cls.frontend.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.fe = self.frontend
        self.fe.widgets.clear()
        self.fe.outputs.clear()

    def send(self, comm_id, data):
        """Send what the browser sends to a widget, wait for the kernel to be done with it, and return the text it wrote.
        (The browser puts that text in the Output widget that the widget names: what is written is a stream message
        that has the browser's message as its parent.)"""
        message = self.fe.kc.session.msg("comm_msg", {"comm_id": comm_id, "data": data})
        cell = self.fe.Cell(message["header"]["msg_id"])
        self.fe.cells[cell.msg_id] = cell
        self.fe.kc.shell_channel.send(message)
        self.fe.wait_for(lambda: cell.done)
        return "".join(cell.streams)

    def change(self, comm_id, state):
        return self.send(comm_id, {"method": "update", "state": state, "buffer_paths": []})

    def click(self, comm_id):
        return self.send(comm_id, {"method": "custom", "content": {"event": "click"}})

    def test_a_column_slider_keeps_what_a_kernel_would_display(self):
        self.frontend.run('(define t (make-table "n" #(1 2) "v" #(1 2)))'
                          '(define s (column-slider t "n" (lambda (rows n) (display-html (format "<b>{}</b>" n)))))')
        for place, expected in ((1, "<b>2</b>"), (0, "<b>1</b>")):      # (it starts at place 0)
            self.frontend.run('(widget-set! (cadr (widget-get (cadr (widget-get (car (widget-get s "children")) "children")) "children")) "value" %d)' % place)
            found = self.frontend.run('(widget-get (cadr (widget-get s "children")) "outputs")')
            self.assertIn(expected, "".join(found.results))

    def test_a_cell_whose_value_is_a_widget_shows_it(self):
        cell = self.fe.run('(make-widget "IntSlider" :description "years")')
        self.assertEqual(cell.errors, [])
        self.assertEqual(cell.results, [])                      # (not the text of an object)
        self.assertIn(("IntSliderModel", "years"), [(w[1], w[2]) for w in self.fe.widgets])

    def test_display_widget_shows_a_widget(self):
        self.fe.run('(display-widget (make-widget "Button" :description "go-now"))')
        self.assertTrue(self.fe.buttons("go-now"))

    def test_a_click_and_a_change_in_the_browser_call_the_lisp_functions_and_their_output_goes_to_the_output_widget(self):
        cell = self.fe.run('''
          (load "widgets.lsp")
          (define out (widget-output))
          (define slider (widget-slider 1 10 :value 2 :description "sl" :continuous-update #t
                          :on-change (lambda (v) (display (format "slider {}\\n" v)))
                          :output out))
          (define bad (widget-button "oops" (lambda () (error "boom")) :output out))
          (define good (widget-button "yes" (lambda () (display "clicked\\n")) :output out))
          (display-widget (widget-column slider good bad out))''')
        self.assertEqual(cell.errors, [])
        fe = self.fe
        fe.process(0.3)
        slider = [w[0] for w in fe.widgets if w[1] == "IntSliderModel"][0]
        self.assertEqual(self.change(slider, {"value": 7}), "slider 7\n")
        self.assertEqual(self.click(fe.buttons("yes")[0]), "clicked\n")
        self.assertIn("Error: boom", self.click(fe.buttons("oops")[0]))
        again = fe.run("(widget-get slider \"value\")")             # (and the kernel is still working)
        self.assertEqual(again.results, ["7"])

    def test_a_form_shows_what_its_function_prints_and_then_what_it_returns(self):
        cell = self.fe.run('''
          (define (noisy n) (display "working on ") (display n) (* 2 n))
          (define-form noisy-form noisy (n integer "n" 21))
          (noisy-form)''')
        self.assertEqual(cell.errors, [])
        self.fe.process(0.3)
        printed, result = [w[0] for w in self.fe.widgets if w[1] == "OutputModel"][-2:]      # (the form's two)
        self.fe.captured.clear()
        self.click(self.fe.buttons("Calculate")[0])
        self.assertEqual(self.fe.captured.get(printed), "working on 21")    # what it printed, in the first place
        self.assertEqual(self.fe.captured.get(result), "42\n")             # and the result in its own, below


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(ipywidgets is None, "ipywidgets is needed")
class TestFunctionForm(LispTestCase):
    """define-form and function-form: a box for each parameter of a function, a button, and the function's result."""

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "widgets.lsp") (lazy-load "income_tax.lsp" nyc-income-taxes)')   # (as autoloads.lsp has it)
        self.run_lisp('''
            (define (loan amount fixed? &optional (years 30) &key (rate 0.05) (lender "bank") (dates (list 1 2)) . more)
              "Records its arguments."
              (list amount fixed? years rate lender))
            (define-form loan-form loan)''')

    def form(self, src="(loan-form)"):
        form = self.run_lisp(src)
        heading, boxes, button, printed, result = form.children
        return heading, list(boxes.children), button

    def press(self, button):
        self.out.clear()
        button.click()
        return self.printed()

    def test_the_parameters_function_parameters_gives(self):
        self.assertShows("(function-parameters loan)",
                         '(amount fixed? &optional (years 30) &key (rate 0.05) (lender "bank") (dates (list 1 2)))')
        self.assertShows("(function-parameters nyc-income-taxes)", "(regular-income capital-gains married?)")  # not loaded
        self.assertShows("(function-parameters (lambda (a . more) a))", "(a . more)")
        self.assertLispError("(function-parameters car)", "a builtin's parameters are not known")

    def test_a_box_for_each_parameter_of_the_kind_its_name_or_default_says(self):
        heading, boxes, button = self.form()
        self.assertEqual(heading.value, "<b>loan</b>")
        self.assertEqual([box.description for box in boxes], ["amount", "fixed?", "years", "rate", "lender"])
        self.assertEqual([type(box).__name__ for box in boxes], ["FloatText", "Checkbox", "IntText", "FloatText", "Text"])
        self.assertEqual([box.value for box in boxes], [0, False, 30, 0.05, "bank"])
        self.assertEqual(button.description, "Calculate")

    def test_the_button_calls_the_function_with_what_is_in_the_boxes(self):
        heading, boxes, button = self.form()
        boxes[0].value = 200000
        boxes[1].value = True
        boxes[3].value = 0.06
        self.assertEqual(self.press(button), '(200000.0 #t 30 0.06 "bank")\n')

    def test_a_field_given_takes_the_place_of_the_one_made(self):
        self.run_lisp('(define-form loan-form-2 loan (lender dropdown "Lender" "credit union" ("bank" "credit union")))')
        heading, boxes, button = self.form("(loan-form-2)")
        self.assertEqual((type(boxes[4]).__name__, boxes[4].value), ("Dropdown", "credit union"))
        self.assertIn('"credit union"', self.press(button))
        self.run_lisp("(define-form wrong loan (lendr text \"x\" \"y\"))")
        self.assertLispError("(wrong)", "loan has no parameter lendr")

    def test_an_association_list_or_a_table_is_shown_as_a_table(self):
        self.run_lisp("(define-form tax-form nyc-income-taxes)")
        heading, boxes, button = self.form("(tax-form)")
        self.assertEqual([box.description for box in boxes], ["regular income", "capital gains", "married?"])
        boxes[0].value = 250000
        boxes[1].value = 40000
        shown = self.press(button)
        for name in ("federal", "state", "city", "19317"):
            self.assertIn(name, shown)

    def test_what_the_function_prints_comes_first_and_the_result_has_a_place_of_its_own(self):
        self.run_lisp('''
            (define (noisy n)
              (display "working on ") (display n)                ; no newline at the end
              (display-table (make-table "n" (vector n)))
              (* 2 n))
            (define (quiet n) (display "only printed") (newline))
            (define-form noisy-form noisy)
            (define-form quiet-form quiet)''')
        form = self.run_lisp("(noisy-form)")
        heading, boxes, button, printed, result = form.children
        self.assertIsInstance(printed, ipywidgets.Output)
        self.assertIsInstance(result, ipywidgets.Output)
        boxes.children[0].value = 21
        shown = self.press(button)
        self.assertTrue(shown.startswith("working on 21.0"), shown)
        self.assertTrue(shown.endswith("42.0\n"), shown)                   # the result, after what was printed
        heading, boxes, button, printed, result = self.run_lisp("(quiet-form)").children
        self.assertEqual(self.press(button), "only printed\n")            # it returned '(): nothing more is shown

    def test_an_error_in_the_function_is_reported_under_the_button(self):
        self.run_lisp('(define (broken n) (display "started") (error "boom")) (define-form broken-form broken)')
        heading, boxes, button, printed, result = self.run_lisp("(broken-form)").children
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.press(button)
        self.assertIn("Error: boom", out.getvalue())

    def test_define_form_wants_two_names(self):
        self.assertLispError('(define-form "f" loan)', "with two names")
