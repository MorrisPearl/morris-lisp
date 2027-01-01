"""Pictures whose parts can be clicked: lib/svg.lsp, which makes the SVG; clickable-picture (lisp_pictures.py) and app-picture, which
show one and call a function when a part is clicked; and examples/chess_board.lsp, a game played on one. A click is made here as the
script in the page makes it: by typing the part's name, and the time, in the widget's hidden text box."""

import unittest
import xml.dom.minidom

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, and LispTestCase

import lisp_pictures

try:
    import ipywidgets
    import IPython.display
    import lisp_jupyter
except ImportError:
    ipywidgets = None


class TestSvg(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "svg.lsp")')

    def picture(self, parts):
        """The <svg> element of a picture with these parts, which has to be well-formed."""
        return xml.dom.minidom.parseString(str(self.run_lisp("(svg-picture 200 100 %s)" % parts))).documentElement

    def test_an_empty_picture(self):
        picture = self.picture("")
        self.assertEqual([picture.getAttribute(name) for name in ("width", "height", "viewBox")], ["200", "100", "0 0 200 100"])

    def test_a_box_has_its_text_in_the_middle(self):
        picture = self.picture('(svg-box 10 20 100 40 :text "A" :fill "teal" :corner 5)')
        box, text = picture.childNodes
        self.assertEqual([box.getAttribute(name) for name in ("x", "y", "width", "height", "rx", "fill")], ["10", "20", "100", "40", "5", "teal"])
        self.assertEqual([float(text.getAttribute("x")), float(text.getAttribute("y")), text.getAttribute("text-anchor")], [60, 40, "middle"])

    def test_a_circle_and_a_line(self):
        circle, line = self.picture("(svg-circle 50 50 10) (svg-line 1 2 3 4 :width 2)").childNodes
        self.assertEqual((circle.tagName, circle.getAttribute("r")), ("circle", "10"))
        self.assertEqual([line.getAttribute(name) for name in ("x1", "y1", "x2", "y2", "stroke-width")], ["1", "2", "3", "4", "2"])

    def test_text_is_written_as_it_is(self):
        text = self.picture('(svg-text 0 0 "P&L <100> \\"net\\"" :align "right")').firstChild
        self.assertEqual((text.firstChild.data, text.getAttribute("text-anchor")), ('P&L <100> "net"', "end"))

    def test_an_alignment_there_is_none_of(self):
        self.assertLispError('(svg-text 0 0 "a" :align "center")', ':align is "left", "middle" or "right", not center')

    def test_a_part_with_a_name_and_a_tooltip(self):
        part = self.picture('(svg-box 0 0 10 10 :click "a \\"b\\" & c" :tooltip "what it is")').firstChild
        self.assertEqual(part.getAttribute("data-click"), 'a "b" & c')
        self.assertEqual((part.firstChild.tagName, part.firstChild.firstChild.data), ("title", "what it is"))

    def test_a_group_is_one_part(self):
        group = self.picture('(svg-group (list (svg-box 0 0 10 10) (svg-text 0 0 "a" :bold #t) (svg-text 0 0 "b" :italic #t)) :click "both")').firstChild
        self.assertEqual((group.getAttribute("data-click"), [part.tagName for part in group.childNodes]), ("both", ["rect", "text", "text"]))
        self.assertEqual((group.childNodes[1].getAttribute("font-weight"), group.childNodes[2].getAttribute("font-style")), ("bold", "italic"))

    def test_parts_may_come_in_lists(self):
        picture = self.picture("(svg-line 0 0 1 1) (list (svg-line 0 0 2 2) (list (svg-line 0 0 3 3))) '()")
        self.assertEqual([line.getAttribute("x2") for line in picture.childNodes], ["1", "2", "3"])


@unittest.skipIf(ipywidgets is None, "ipywidgets and IPython are needed")
class PictureTestCase(LispTestCase):

    clicks = 0

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "application.lsp")')

    def click(self, picture, name):
        PictureTestCase.clicks += 1                                     # (in the place of the time)
        picture.children[1].value = "%s %d" % (name, self.clicks)


class TestClickablePicture(PictureTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp("(define clicked '())")
        self.picture = self.run_lisp("""(define picture (clickable-picture (svg-picture 10 10 (svg-box 0 0 5 5 :click "a box"))
                                                                           (lambda (name) (push name clicked))))
                                        picture""")

    def test_a_click_calls_the_function_each_time(self):
        self.click(self.picture, "a box")
        self.click(self.picture, "a box")
        self.assertEqual(self.show("clicked"), '("a box" "a box")')

    def test_another_picture_can_be_shown(self):
        self.run_lisp('(clickable-picture-set! picture (svg-picture 10 10 (svg-text 0 0 "new" :click "new")))')
        self.assertIn(">new</text>", self.picture.children[0].value)
        self.click(self.picture, "new")
        self.assertEqual(self.show("clicked"), '("new")')

    def test_context(self):
        picture = self.run_lisp("(clickable-picture (svg-picture 1 1) (lambda (name x) (push (list name x) clicked)) :context 5)")
        self.click(picture, "a")
        self.assertEqual(self.show("clicked"), '(("a" 5))')

    def test_errors(self):
        self.assertLispError('(clickable-picture "<b/>" display)', "clickable-picture: expected an <svg> element, and the text is a <b>")
        self.assertLispError("(clickable-picture 5 display)", "clickable-picture: expected a string for svg, got 5")
        self.assertLispError("(clickable-picture (svg-picture 1 1) 5)", "expected a function to call, not 5")
        self.assertLispError('(clickable-picture-set! (widget-html "a") (svg-picture 1 1))', "expected a widget made by clickable-picture, not a HTML")

    def test_a_notebook_shows_it_with_the_script_that_tells_of_clicks(self):
        shown = []
        with mock.patch.object(lisp_jupyter, "_ipy_display", side_effect=shown.append):
            lisp_jupyter._notebook_widget(self.run_lisp("(widget-column picture)"))
            lisp_jupyter._notebook_widget(self.run_lisp('(widget-html "no picture")'))
        # (the first script is the one for grids, and the last the one that zooms maps, since a click may bring one up)
        self.assertEqual([type(thing).__name__ for thing in shown], ["Javascript", "Javascript", "Javascript", "VBox", "HTML"])
        for name in (lisp_pictures.PICTURE_CLASS, lisp_pictures.CLICKED_CLASS, lisp_pictures.HOVERED_CLASS, lisp_pictures.ANSWER_CLASS,
                     lisp_pictures.CHOSEN_CLASS, "data-click", "data-tooltip"):
            self.assertIn(name, shown[1].data)
        for left_over in ("PICTURE_CLASS", "_CLASS", "REST_MILLISECONDS"):
            self.assertNotIn(left_over, shown[1].data)

    def test_a_tooltip_is_made_when_the_mouse_rests_on_a_part(self):
        picture = self.run_lisp("""(clickable-picture (svg-picture 1 1) (lambda (name) '())
                                     :tooltip (lambda (name)
                                                (cond ((string=? name "none") '())
                                                      ((string=? name "bad") (car 5))
                                                      (else (format "<{}> & more" name)))))""")
        hovered, answer = picture.children[2:]
        hovered.value = "a box 17"
        self.assertEqual(answer.value, '<span data-for="a box 17">&lt;a box&gt; &amp; more</span>')
        hovered.value = "none 18"
        self.assertEqual(answer.value, '<span data-for="none 18"></span>')
        hovered.value = "bad 19"                                        # (an error is shown where the text would be)
        self.assertIn('data-for="bad 19">Error: car', answer.value)
        self.assertEqual(len(self.picture.children), 2)                 # no :tooltip: nothing for the script to ask
        self.assertLispError("(clickable-picture (svg-picture 1 1) display :tooltip 5)",
                             "clickable-picture: :tooltip expected a function to call, not 5")

    def test_a_picture_in_an_application_follows_its_values(self):
        self.run_lisp("""(define app (make-application))
                         (app-set! app 'count 0)""")
        picture = self.run_lisp("""(app-picture app '(count)
                                     (lambda () (svg-picture 50 20 (svg-text 0 10 (app-ref app 'count) :click "count")))
                                     (lambda (name) (app-set! app 'count (+ (app-ref app 'count) 1))))""")
        self.assertIn(">0</text>", picture.children[0].value)
        self.click(picture, "count")
        self.assertIn(">1</text>", picture.children[0].value)


class TestChessBoard(PictureTestCase):

    def start(self, options=""):
        self.run_lisp('(load "chess_board.lsp")')
        self.run_lisp("(define page (chess-board :depth 1 :book #f :variety 0 %s))" % options)
        self.page = self.run_lisp("page")
        self.status, self.picture, self.buttons, self.game = self.page.children[:4]

    def click_square(self, name):
        self.click(self.picture, 21 + "abcdefgh".index(name[0]) + 10 * (int(name[1]) - 1))

    def marks(self):
        return self.picture.children[0].value.count("<circle")

    def moves_made(self):
        return self.run_lisp("(length (rest (app-ref (app-of page \"test\") 'history)))")

    def test_a_piece_is_chosen_and_moved_and_the_computer_answers(self):
        self.start()
        self.assertEqual(self.status.value, "White to move (you)")
        self.click_square("e2")
        self.assertEqual(self.marks(), 2)
        self.click_square("d2")                                         # another piece instead
        self.click_square("d4")
        self.assertEqual((self.moves_made(), self.marks()), (2, 0))
        self.assertTrue(self.game.value.startswith("1.d4 "))
        self.assertEqual(self.status.value, "White to move (you)")

    def test_a_square_the_piece_cannot_go_to_forgets_the_choice(self):
        self.start()
        self.click_square("e2")
        self.click_square("e5")
        self.assertEqual((self.moves_made(), self.marks()), (0, 0))
        self.click_square("e7")                                         # (the computer's own piece)
        self.assertEqual(self.marks(), 0)

    def test_take_back_and_new_game(self):
        self.start()
        new_game, take_back = self.buttons.children[:2]
        take_back.click()                                               # nothing to take back
        self.assertEqual(self.moves_made(), 0)
        for squares in ("e2", "e4", "g1", "f3"):
            self.click_square(squares)
        self.assertEqual(self.moves_made(), 4)
        take_back.click()
        self.assertEqual(self.moves_made(), 2)
        new_game.click()
        self.assertEqual(self.moves_made(), 0)

    def test_the_computer_begins_when_the_human_is_black(self):
        self.start(":human black")
        self.assertEqual((self.moves_made(), self.status.value), (1, "Black to move (you)"))

    def test_a_pawn_becomes_what_the_menu_says(self):
        self.start(':position (fen->position "7k/P7/8/8/8/8/8/K7 w - - 0 1")')
        self.buttons.children[2].value = "knight"
        self.click_square("a7")
        self.click_square("a8")
        self.assertTrue(self.game.value.startswith("1.a8=N "), self.game.value)

    def test_the_end_of_the_game_is_said(self):
        self.start(':position (fen->position "7k/8/6K1/8/8/8/8/R7 w - - 0 1")')
        self.click_square("a1")
        self.click_square("a8")
        self.assertEqual((self.status.value, self.game.value), ("Checkmate: White wins.", "1.Ra8#"))


if __name__ == "__main__":
    unittest.main()
