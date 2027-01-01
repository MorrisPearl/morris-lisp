"""The deal tree in a notebook (lib/deal_tree_page.lsp): a deal drawn as a tree on the page, whose tranches are clicked. It is used here
as a person uses it: tranches are clicked (by typing in the picture's hidden box, as the script in the page does), fields are filled in and
buttons are pressed. What the functions it shares with the window do is tested in test_deal_tree.py."""

import contextlib
import io
import os
import shutil
import tempfile
import unittest
import xml.dom.minidom

from deal_support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, mock, LispTestCase, and the deals the tests make

try:
    import ipywidgets
except ImportError:
    ipywidgets = None


def shown(widget):
    return widget.layout.display != "none"


@unittest.skipIf(ipywidgets is None, "ipywidgets is needed")
class DealTreePageTest(LispTestCase):

    def setUp(self):
        super().setUp()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.folder)                                   # (where the page saves and opens files)
        self.run_lisp('(load "deal_tree_page.lsp") (define deal %s)' % psa_deal("demo", 100000000.0, 6.5, psa=150))
        self.clicks = 0
        self.open_page()

    def open_page(self, source="(deal-tree-page deal)"):
        self.page = self.run_lisp(source)
        self.title, self.picture, self.prompt, actions, self.form, self.file_row, self.show_code = self.page.children[:7]
        self.kinds, self.for_divided = actions.children

    # -- doing what the user does ---------------------------------------------

    def click(self, name):
        self.clicks += 1                                        # (in the place of the time)
        self.picture.children[1].value = "%s %d" % (name, self.clicks)

    def press(self, button):
        """Press a button; return what is displayed."""
        self.out.clear()
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            button.click()
        return self.printed() + printed.getvalue()

    def button(self, label, within=None):
        """The button with this label: of the form, unless it is said in which widget."""
        def buttons(widget):
            if isinstance(widget, ipywidgets.Button):
                yield widget
            for child in getattr(widget, "children", ()):
                yield from buttons(child)
        return next(button for button in buttons(within or self.form) if button.description == label)

    def field(self, label):
        return next(child for child in self.form.children if getattr(child, "description", None) == label)

    def divide(self, name, kind, **fields):
        """Divide a tranche, with these values in the fields, by their labels; return what is displayed."""
        self.click(name)
        self.press(self.button(kind, self.kinds))
        for label, value in fields.items():
            self.field(label).value = value
        self.press(self.button("Calculate the sizes"))
        return self.press(self.button("Add the tranches to the deal"))

    def boxes(self):
        """The boxes of the picture, as name -> (x, y, color, border width, the two lines of text)."""
        svg = xml.dom.minidom.parseString(self.picture.children[0].value).documentElement
        boxes = {}
        for group in svg.getElementsByTagName("g"):
            box = group.getElementsByTagName("rect")[0]
            boxes[group.getAttribute("data-click")] = (
                float(box.getAttribute("x")), float(box.getAttribute("y")), box.getAttribute("fill"), float(box.getAttribute("stroke-width")),
                [text.firstChild.data for text in group.getElementsByTagName("text")])
        return boxes

    # -- the picture ------------------------------------------------------------

    def test_each_tranche_is_a_box_and_a_parent_is_between_its_first_and_last_child(self):
        self.run_lisp("""(deal-sequential! deal "POOL" (list (list "A" 60000000) (list "B" 30000000) (list "Z" 10000000 'z)))
                         (deal-io-po! deal "A" "A-IO" "A-PO")""")
        boxes = self.boxes()
        self.assertEqual(set(boxes), {"POOL", "A", "A-IO", "A-PO", "B", "Z"})
        x = {name: box[0] for name, box in boxes.items()}
        y = {name: box[1] for name, box in boxes.items()}
        self.assertTrue(x["POOL"] < x["A"] == x["B"] == x["Z"] < x["A-IO"] == x["A-PO"])
        self.assertEqual(y["A"], (y["A-IO"] + y["A-PO"]) / 2)
        self.assertEqual(y["POOL"], (y["A"] + y["Z"]) / 2)
        self.assertTrue(y["A-IO"] < y["A-PO"] < y["B"] < y["Z"])
        self.assertEqual(boxes["Z"][4], ["Z  (Z)", "10,000,000.00"])
        self.assertEqual(boxes["A-IO"][4][0], "A-IO  (notional)")
        self.assertEqual(len({boxes["POOL"][2], boxes["A"][2], boxes["B"][2]}), 3)             # the collateral, a divided one, a bond
        for label in ("sequential", "IO and PO"):
            self.assertIn(">%s</text>" % label, self.picture.children[0].value)

    def test_the_boxes_are_as_wide_as_the_longest_name_needs(self):
        def width():
            return float(xml.dom.minidom.parseString(self.picture.children[0].value).getElementsByTagName("rect")[0].getAttribute("width"))
        before = width()
        self.run_lisp('(deal-sequential! deal "POOL" (list (list "A-TRANCHE-WITH-A-VERY-LONG-NAME" 60000000) (list "B" 40000000)))')
        self.assertGreater(width(), before)

    def test_the_chosen_tranche_has_a_thick_border(self):
        self.assertEqual(self.boxes()["POOL"][3], 1)
        self.click("POOL")
        self.assertEqual(self.boxes()["POOL"][3], 3)

    # -- dividing ---------------------------------------------------------------

    def test_what_can_be_done_follows_the_tranche_that_is_clicked(self):
        self.assertIn("Click a tranche", self.prompt.value)
        self.assertEqual((shown(self.kinds), shown(self.for_divided)), (False, False))
        self.click("POOL")
        self.assertEqual(self.prompt.value, "Divide <b>POOL</b> by:")
        self.assertEqual((shown(self.kinds), shown(self.for_divided)), (True, False))
        self.assertEqual([button.description for button in self.kinds.children],
                         ["Sequential", "Average life", "Pro rata", "PAC", "Floater/inverse", "Premium/discount", "IO/PO"])
        self.run_lisp('(deal-sequential! deal "POOL" (list (list "A" 60000000) (list "B" 40000000)))')
        self.click("POOL")
        self.assertEqual(self.prompt.value, "<b>POOL</b> is divided by a sequential split.")
        self.assertEqual((shown(self.kinds), shown(self.for_divided)), (False, True))

    def test_the_tranches_can_be_added_only_after_their_sizes_are_calculated(self):
        self.click("POOL")
        self.press(self.button("Sequential", self.kinds))
        add = self.button("Add the tranches to the deal")
        self.assertTrue(add.disabled)
        self.field("Tranches").value = "A 60000000\nB"
        sizes = self.press(self.button("Calculate the sizes"))
        self.assertIn("POOL (100,000,000.00) divided by a sequential split into:", sizes)
        self.assertIn("60,000,000.00", sizes)
        self.assertEqual(list(self.boxes()), ["POOL"])                                          # (the deal has not changed)
        self.assertFalse(add.disabled)
        self.field("Tranches").value = "A 50000000\nB"
        self.assertTrue(add.disabled)
        self.press(self.button("Calculate the sizes"))
        self.assertIn("Added A, B under POOL, by a sequential split.", self.press(add))
        self.assertEqual(set(self.boxes()), {"POOL", "A", "B"})
        self.assertEqual(self.boxes()["A"][4][1], "50,000,000.00")
        self.assertEqual(len(self.form.children), 0)                                            # the form is put away
        self.assertIn("Click a tranche", self.prompt.value)

    def test_what_is_wrong_is_said_and_nothing_can_be_added(self):
        self.click("POOL")
        self.press(self.button("Sequential", self.kinds))
        self.field("Tranches").value = "A\nB"
        self.assertIn("only the last tranche can leave out its balance", self.press(self.button("Calculate the sizes")))
        self.assertTrue(self.button("Add the tranches to the deal").disabled)

    def test_cancel_and_clicking_another_tranche_put_the_form_away(self):
        self.run_lisp('(deal-sequential! deal "POOL" (list (list "A" 60000000) (list "B" 40000000)))')
        self.click("A")
        self.press(self.button("PAC", self.kinds))
        self.press(self.button("Cancel"))
        self.assertEqual(len(self.form.children), 0)
        self.assertEqual(self.prompt.value, "Divide <b>A</b> by:")
        self.press(self.button("PAC", self.kinds))
        self.click("B")
        self.assertEqual(len(self.form.children), 0)

    def test_a_tranche_of_a_tranche_is_divided_with_the_defaults_for_it(self):
        self.divide("POOL", "Sequential", Tranches="A 60000000\nB")
        self.divide("A", "PAC")
        self.assertEqual(set(self.boxes()), {"POOL", "A", "B", "A-PAC", "A-COMP"})

    def test_a_tranche_without_a_balance_cannot_be_divided(self):
        self.run_lisp('(define empty (new-deal "Empty" :first-payment (date 2026 12 25)))')
        self.open_page("(deal-tree-page empty)")
        self.click("POOL")
        self.assertIn("has no balance, so it can't be divided", self.prompt.value)
        self.assertEqual((shown(self.kinds), shown(self.for_divided)), (False, False))

    # -- changing and taking away --------------------------------------------------

    def test_a_split_is_changed_in_a_form_filled_in_as_it_is(self):
        self.divide("POOL", "Sequential", Tranches="A 60000000\nB")
        self.click("POOL")
        self.press(self.button("Change the split", self.for_divided))
        self.assertEqual(self.field("Tranches").value, "A 60000000.0\nB 40000000.0")
        self.field("Tranches").value = "A 70000000\nB"
        self.press(self.button("Calculate the sizes"))
        self.assertIn("Changed the split of POOL", self.press(self.button("Change the split")))
        self.assertEqual(self.boxes()["A"][4][1], "70,000,000.00")

    def test_a_split_that_no_form_is_for_can_only_be_taken_away(self):
        self.divide("POOL", "Sequential", Tranches="A 60000000\nB")
        self.open_page('(deal-tree-page deal :forms (filter (lambda (form) (equal? (split-form-title form) "PAC")) (standard-split-forms)))')
        self.click("POOL")
        self.assertIn("can be taken away here, but not changed", self.prompt.value)
        change, take_away = self.for_divided.children
        self.assertEqual((shown(change), shown(take_away)), (False, True))

    def test_a_split_is_taken_away_when_the_answer_is_yes(self):
        self.divide("POOL", "Sequential", Tranches="A 60000000\nB")
        self.click("POOL")
        self.press(self.button("Take away the split", self.for_divided))
        question = self.for_divided.children[1].children[1]
        self.assertEqual(question.children[0].value, "Take away the split of POOL, and the 2 tranches under it, A, B? That cannot be undone.")
        self.press(self.button("No, keep it", question))
        self.assertEqual(len(self.boxes()), 3)
        self.press(self.button("Take away the split", self.for_divided))
        self.click("A")                                                                         # (which forgets the question)
        self.assertFalse(shown(question))
        self.click("POOL")
        self.press(self.button("Take away the split", self.for_divided))
        self.assertIn("Took away the split of POOL, and A, B.", self.press(self.button("Yes, take it away", question)))
        self.assertEqual(list(self.boxes()), ["POOL"])

    def test_a_change_made_to_the_deal_elsewhere_is_drawn(self):
        self.click("POOL")
        self.press(self.button("PAC", self.kinds))
        self.run_lisp('(deal-sequential! deal "POOL" (list (list "A" 60000000) (list "B" 40000000)))')
        self.assertEqual(set(self.boxes()), {"POOL", "A", "B"})
        self.assertEqual(len(self.form.children), 0)                                            # (it was for the deal as it was)

    # -- files ------------------------------------------------------------------------

    def test_the_deal_is_saved_and_opened(self):
        box, save, open_file = self.file_row.children
        self.assertEqual(box.value, "demo.deal")
        self.divide("POOL", "Sequential", Tranches="A 60000000\nB")
        box.value = "two tranches"
        self.assertIn("Saved demo in two tranches.deal.", self.press(self.button("Save", save)))
        self.assertEqual((os.listdir("."), list(box.options)), (["two tranches.deal"], ["two tranches.deal"]))
        self.run_lisp('(deal-delete-split! deal "POOL")')
        self.press(self.button("Open", open_file))
        self.assertEqual(list(self.boxes()), ["POOL"])                                          # (it asks first)
        self.assertIn("It takes the place of the deal as it is now.", open_file.children[1].children[0].value)
        self.assertIn("Opened demo, from two tranches.deal.", self.press(self.button("Yes, open it", open_file)))
        self.assertEqual(set(self.boxes()), {"POOL", "A", "B"})

    def test_a_file_that_is_there_is_written_over_only_when_the_answer_is_yes(self):
        box, save, open_file = self.file_row.children
        with open("demo.deal", "w") as file:
            file.write("something else")
        self.press(self.button("Save", save))
        self.assertEqual(save.children[1].children[0].value, "There is a file demo.deal already. Write over it?")
        self.press(self.button("No", save))
        with open("demo.deal") as file:
            self.assertEqual(file.read(), "something else")
        self.press(self.button("Save", save))
        self.assertIn("Saved demo in demo.deal.", self.press(self.button("Yes, write over it", save)))

    def test_what_cannot_be_opened_or_saved_is_said(self):
        box, save, open_file = self.file_row.children
        box.value = "nothing"
        self.assertIn("There is no file nothing.deal", self.press(self.button("Open", open_file)))
        box.value = " "
        self.assertIn("Type the name of a file first.", self.press(self.button("Save", save)))

    # -- having the deal again when the notebook's cells are run another day ---------------

    def new_deal(self):
        """Makes the deal as the first cell of the notebook does: the collateral alone."""
        self.run_lisp("(define deal %s)" % psa_deal("demo", 100000000.0, 6.5, psa=150))

    def test_a_deal_kept_in_a_file_is_there_again_when_the_cells_are_run_again(self):
        self.open_page('(deal-tree-page deal :file "kept.deal")')
        self.assertTrue(os.path.exists("kept.deal"))
        self.assertIn("The deal is kept in <b>kept.deal</b>", self.file_row.value)
        self.divide("POOL", "Sequential", Tranches="A 60000000\nB")
        self.divide("A", "IO/PO")
        self.new_deal()
        self.open_page('(deal-tree-page deal :file "kept.deal")')
        self.assertEqual(set(self.boxes()), {"POOL", "A", "B", "A-IO", "A-PO"})
        self.click("A")                                                                         # and it goes on being saved
        self.press(self.button("Take away the split", self.for_divided))
        self.press(self.button("Yes, take it away", self.for_divided))
        self.assertEqual(self.show('(deal-names (load-deal "kept.deal"))'), '("POOL" "A" "B")')

    def test_changes_made_elsewhere_are_saved_too(self):
        self.open_page('(deal-tree-page deal :file "kept.deal")')
        self.run_lisp("""(deal-sequential! deal "POOL" (list (list "A" 60000000) (list "B" 40000000)))
                         (deal-set-first-payment! deal (date 2026 12 25))
                         (deal-set-closing-date! deal (date 2026 11 20))
                         (deal-set-price! deal "A" 101.5)
                         (define kept (load-deal "kept.deal"))""")
        self.assertEqual(self.run_lisp('(node-price (get-node kept "A"))'), 101.5)
        self.assertEqual(self.show("(deal-closing-date kept)"), self.show("(date 2026 11 20)"))

    def test_a_file_that_is_not_a_deal_is_an_error_and_is_not_written_over(self):
        with open("kept.deal", "w") as file:
            file.write("something else")
        with self.assertRaisesRegex(lisp_core.LispError, "kept.deal"):
            self.run_lisp('(deal-tree-page deal :file "kept.deal")')
        with open("kept.deal") as file:
            self.assertEqual(file.read(), "something else")

    def test_a_change_that_cannot_be_saved_is_said_and_is_in_the_deal(self):
        os.mkdir("folder")
        self.open_page('(deal-tree-page deal :file "folder/kept.deal")')
        shutil.rmtree("folder")
        printed = self.divide("POOL", "Sequential", Tranches="A 60000000\nB")
        self.assertIn("This change is not saved in folder/kept.deal: ", printed)
        self.assertEqual(set(self.boxes()), {"POOL", "A", "B"})

    def test_the_code_that_is_shown_makes_the_deal(self):
        self.divide("POOL", "Sequential", Tranches="A 60000000\nB")
        code = self.press(self.show_code).split("\x1b")[0]          # (without what IPython prints to clear a line, outside a notebook)
        self.assertTrue(code.startswith("; Put this in the cell that makes the deal"))
        self.assertIn("""(deal-sequential! deal "POOL" '(("A" 60000000) ("B" 40000000)))""", code)
        self.new_deal()
        self.run_lisp(code)
        self.assertEqual(self.show("(deal-names deal)"), '("POOL" "A" "B")')

    def test_the_name_suggested_for_a_file_is_one_a_file_can_have(self):
        self.run_lisp('(define other (new-deal "Demo: 2026/1" :first-payment (date 2026 12 25)))')
        self.assertEqual(self.run_lisp("(deal-tree-page--suggested-file other)"), "Demo_ 2026_1.deal")


if __name__ == "__main__":
    unittest.main()
