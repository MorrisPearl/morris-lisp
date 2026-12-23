"""The core-language additions of 2026-12-23, which someone who knows Common Lisp reaches for: t, the error that explains nil,
block and return-from (and return, which is made of them), case with a t clause, #| ... |# comments, #'f, progn and setq; and
the functions for files (file-exists?, list-files) and for matrices."""

import os
import tempfile

import lisp_core
import lisp_help
import lisp_notebook_files
from support import *  # noqa: F401,F403


class TestTAndNil(LispTestCase):

    def test_t_is_true(self):
        self.assertAll([
            ("t", "#t"),
            ("(cond ((= 1 2) 'a) (t 'b))", "b"),
            ("(if t 'yes 'no)", "yes"),
            ("(eq? t #t)", "#t"),
            ("(list 't (eq? 't t))", "(t #f)"),              # quoted, it's just a symbol
        ])

    def test_t_can_still_be_a_name_of_your_own(self):
        self.assertAll([
            ("(let ((t 5)) (* t 2))", "10"),
            ("(begin (define (double t) (* t 2)) (double 21))", "42"),
            ("(reduce (lambda (t x) (+ t x)) '(1 2 3) 0)", "6"),
            ("(begin (define (choose t) (cond (t 'yes) (else 'no))) (list (choose 1) (choose #f)))", "(yes no)"),
        ])

    def test_t_is_still_the_type_of_everything(self):
        self.run_lisp("""
            (defstruct shape)
            (defgeneric area (thing))
            (defmethod area ((s shape)) 'a-shape)
            (defmethod area ((x t)) 'anything)""")
        self.assertShows("(list (area (make-shape)) (area 5))", "(a-shape anything)")
        self.assertShows("(list (typep 5 't) (typecase 5 (string 1) (t 2)) (etypecase 5 (string 1) (t 2)))", "(#t 2 2)")

    def test_nil_is_an_error_that_says_what_to_write(self):
        for expression in ("nil", "(if nil 1 2)", "(cons 1 nil)"):
            self.assertLispError(expression, "unbound symbol: nil -- write #f for false, or '() for the empty list")

    def test_nil_can_be_defined(self):
        self.run_lisp("(define nil '())")
        self.assertShows("(cons 1 nil)", "(1)")

    def test_the_empty_list_is_still_true(self):
        self.assertShows("(list (if '() 1 2) (not '()) (null? #f))", "(1 #f #f)")


class TestCaseWithT(LispTestCase):

    def test_a_last_clause_of_t_is_else(self):
        self.assertAll([
            ("(case 5 ((1 2) 'low) (t 'other))", "other"),
            ("(case 1 ((1 2) 'low) (t 'other))", "low"),
            ("(case 'x (t 'only))", "only"),
        ])

    def test_the_symbol_t_is_matched_in_a_list(self):
        self.assertShows("(list (case 't ((t) 1) (else 2)) (case 5 ((t) 1) (else 2)))", "(1 2)")

    def test_a_t_clause_that_is_not_last_is_an_error(self):
        self.assertLispError("(case 5 (t 'b) (1 2))", "case: the t clause must be the last one")
        self.assertLispError("(ecase 5 (1 2) (t 3))", "ecase: an ecase has no else clause")

    def test_handler_case_with_t(self):
        self.assertShows('(handler-case (error "bad") (t (message) (list \'caught message)))', '(caught "bad")')
        self.assertShows("(handler-case (car 5) (network () 'offline) (t () 'other))", "other")


class TestReturnFrom(LispTestCase):

    def test_it_leaves_a_function(self):
        self.run_lisp("""
            (defun check (x) "Which it is." (if (< x 0) (return-from check 'negative)) 'fine)
            (define (check-too x) (if (< x 0) (return-from check-too)) 'fine)""")
        self.assertShows("(list (check -1) (check 1) (check-too -1) (check-too 1))", "(negative fine () fine)")

    def test_from_inside_loops_and_lambdas(self):
        self.run_lisp("""
            (define (find-pair total numbers)
              (dolist (a numbers)
                (for-each (lambda (b) (if (= (+ a b) total) (return-from find-pair (list a b)))) numbers))
              'none)""")
        self.assertShows("(list (find-pair 7 '(1 3 4)) (find-pair 100 '(1 3 4)))", "((3 4) none)")

    def test_the_work_that_was_waiting_is_dropped(self):
        self.assertShows("(+ 1 (block b (* 100 (return-from b 5))))", "6")
        self.assertShows("(list 1 2 (block b (list 3 4 (return-from b 'five))) 6)", "(1 2 five 6)")

    def test_a_block_without_a_return_gives_its_last_value(self):
        self.assertShows("(list (block b 1 2 3) (block b))", "(3 ())")

    def test_each_call_leaves_only_itself(self):
        self.run_lisp("(define (down n) (if (= n 0) (return-from down 'bottom)) (list n (down (- n 1))))")
        self.assertShows("(down 3)", "(3 (2 (1 bottom)))")

    def test_a_lambda_leaves_the_call_that_it_was_made_in(self):
        # The lambda is made in the call with n = 2, and called two calls further in; those two are left as well.
        self.run_lisp("""
            (define (nest f n)
              (if (= n 0)
                  (f)
                  (list n (nest (if (= n 2) (lambda () (return-from nest 'left)) f) (- n 1)))))""")
        self.assertShows("(nest (lambda () 'never) 4)", "(4 (3 left))")

    def test_blocks_with_the_same_name_inside_each_other(self):
        self.assertShows("(block b (list 'outer (block b (return-from b 'inner))))", "(outer inner)")
        self.assertShows("(block a (list (block b (return-from a 'all))))", "all")

    def test_labels_flet_defmethod_and_defmacro(self):
        self.assertShows("(labels ((f (x) (if (> x 3) (return-from f 'big)) 'small)) (list (f 1) (f 9)))", "(small big)")
        self.assertShows("(flet ((f (x) (if (> x 3) (return-from f 'big)) 'small)) (list (f 1) (f 9)))", "(small big)")
        self.run_lisp("""
            (defstruct shape)
            (defmethod sides ((s shape)) (return-from sides 'many) 'never)
            (defmacro number-or-name (x) (if (number? x) (return-from number-or-name ''number)) `(quote ,x))""")
        self.assertShows("(list (sides (make-shape)) (number-or-name 5) (number-or-name y))", "(many number y)")

    def test_it_can_go_as_deep_as_an_ordinary_call(self):
        self.run_lisp("(define (deep n) (if (= n 0) (return-from deep 0)) (+ 1 (deep (- n 1))))")
        self.assertShows("(deep 20000)", "20000")

    def test_unwind_protect_cleans_up_and_catch_error_does_not_catch_it(self):
        self.assertShows("(let ((log '())) (list (block b (unwind-protect (return-from b 'value) (push 'cleaned log))) log))",
                         "(value (cleaned))")
        self.assertShows("(block b (catch-error (return-from b 'left) (message) 'caught))", "left")
        self.assertShows("(block b (catch 'tag (return-from b 'left)) 'after)", "left")

    def test_the_errors(self):
        self.assertLispError("(return-from nowhere 5)", "return-from: not inside anything called nowhere")
        self.assertLispError("(begin (define (f) (g)) (define (g) (return-from f 1)) (f))", "not inside anything called f")
        self.assertLispError("((block b (lambda () (return-from b 1))))", "the block b has already finished")
        self.assertLispError("(block 5 1)", "the name must be a symbol, not 5")
        self.assertLispError("(block b (return-from b 1 2))", "with one value, not 2")

    def test_the_documentation_and_the_code_of_such_a_function(self):
        self.run_lisp('(define (f x) "Gives x." (return-from f x))')
        self.assertEqual(lisp_help.documentation(self.env, "f"), "(f x)\n  Gives x.")
        self.assertShows("f", '#.(lambda (x) "Gives x." (block f (return-from f x)))')
        self.assertShows("((read-from-string (write-to-string f)) 5)", "5")

    def test_a_function_that_does_not_use_it_has_no_block_so_its_last_call_is_a_tail_call(self):
        self.run_lisp("(define (f x) (g x))")
        self.assertShows("f", "#.(lambda (x) (g x))")

    def test_profiled_and_traced_calls_that_are_left(self):
        self.run_lisp("""
            (define (inner x) (x))
            (define (outer) (list (inner (lambda () (return-from outer 'left)))))
            (profile 'inner 'outer)""")
        self.assertShows("(list (outer) (outer))", "(left left)")
        self.run_lisp("(unprofile)")
        self.run_lisp("(verbose 1)")
        self.assertShows("(outer)", "left")
        self.assertEqual(lisp_core._call_depth, 0)
        self.run_lisp("(verbose 0)")


class TestReturnLeavesTheLoopItIsWrittenIn(LispTestCase):

    def test_not_a_loop_that_happens_to_be_running(self):
        # each has a loop of its own, with a return, and calls the lambda from inside it.
        self.run_lisp("""
            (define (each f items)
              (dolist (item items 'each-finished)
                (if (eq? item 'stop) (return 'each-stopped))
                (f item)))""")
        self.assertShows("(dolist (x '(1 2 3) 'finished) (each (lambda (item) (return (list 'left x item))) '(a b)))", "(left 1 a)")

    def test_in_every_kind_of_loop_from_a_macro_too(self):
        self.run_lisp("(defmacro leave-if-big (x) `(if (> ,x 2) (return (* 10 ,x))))")
        self.assertAll([
            ("(dolist (x '(1 2 3 4)) (leave-if-big x))", "30"),
            ("(dotimes (x 9) (leave-if-big x))", "30"),
            ("(do ((x 0 (+ x 1))) ((= x 9)) (leave-if-big x))", "30"),
            ("(let ((x 0)) (while #t (incf x) (leave-if-big x)))", "30"),
            ("(loop for x from 1 do (leave-if-big x))", "30"),
            ("(let ((x 0)) (loop (incf x) (leave-if-big x)))", "30"),
        ])

    def test_return_in_an_append_clause_leaves_the_whole_loop(self):
        self.assertShows("(loop for x in '(1 2) append (if (= x 2) (return 'left) (list x)))", "left")

    def test_a_block_called_nil(self):
        self.assertShows("(block nil (return 5) 6)", "5")
        self.assertShows("(dolist (x '(1 2)) (return-from nil x))", "1")

    def test_return_in_a_function_the_loop_calls_is_an_error(self):
        self.run_lisp("(define (leave) (return 1))")
        self.assertLispError("(dolist (x '(1 2)) (leave) (if (= x 9) (return x)))", "return: not inside a loop")


class TestCommentsAndFunctionQuote(LispTestCase):

    def test_block_comments(self):
        self.assertAll([
            ("(+ 1 #| two |# 2)", "3"),
            ("(+ 1 #| over\n several ) lines |# 2)", "3"),
            ("(+ 1 #| one #| inside |# another |# 2)", "3"),
            ('(string-append "#| not" " a comment |#")', '"#| not a comment |#"'),
            ("(+ 1 2) ; a #| in an ordinary comment", "3"),
        ])

    def test_the_line_numbers_after_one_are_right(self):
        self.assertLispError("#| 1\n 2\n |#\n(car", "the ( on line 4 is never closed")

    def test_one_that_is_never_closed(self):
        with self.assertRaises(lisp_core.LispError) as raised:
            self.run_lisp("(+ 1 2)\n#| no end\n")
        self.assertIn("the comment that starts on line 2 is never closed", str(raised.exception))
        self.assertEqual(raised.exception.kind, lisp_core.UNFINISHED)       # (the console reads another line)

    def test_a_file_made_into_a_notebook_keeps_them_with_their_forms(self):
        source = "#| about ; x |#\n(define x 1) #| more\n still |#\n; next #| not one\n(define y 2)\n#| last |#"
        self.assertEqual(lisp_notebook_files.top_level_form_texts(source),
                         ["#| about ; x |#\n(define x 1) #| more\n still |#", "; next #| not one\n(define y 2)"])

    def test_function_quote(self):
        self.assertAll([
            ("(mapcar #'car '((1 2) (3 4)))", "(1 3)"),
            ("(funcall #'(lambda (x) (* x 2)) 21)", "42"),
            ("'(#'car)", "(car)"),
        ])
        self.assertLispError("#'", "nothing follows the #'")


class TestPrognAndSetq(LispTestCase):

    def test_progn(self):
        self.assertAll([("(progn 1 2 3)", "3"), ("(progn)", "()")])
        self.run_lisp("(progn (define inside 5))")
        self.assertShows("inside", "5")

    def test_setq(self):
        self.run_lisp("(define a 1) (define b 2)")
        self.assertShows("(setq a 10 b (+ a 1))", "11")
        self.assertShows("(list a b)", "(10 11)")
        self.assertShows("(setq)", "()")

    def test_setq_errors(self):
        self.assertLispError("(setq a)", "setq: expected (setq variable value ...), not (setq a)")
        self.assertLispError("(setq (car x) 5)", "setq: expected (setq variable value ...)")
        self.assertLispError("(setq brand-new 5)", "unbound symbol: brand-new -- set!, setf, and setq change a variable that exists")

    def test_setting_a_variable_that_holds_the_empty_list(self):
        self.assertShows("(let ((x '())) (set! x 5) x)", "5")


class TestFiles(LispTestCase):

    def setUp(self):
        super().setUp()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        for name in ("b.csv", "a.csv", "notes.txt", ".hidden"):
            open(os.path.join(self.folder.name, name), "w").close()
        os.mkdir(os.path.join(self.folder.name, "older"))
        self.env[lisp_core.Symbol("folder")] = lisp_core.LispString(self.folder.name)

    def names(self, expression):
        """The paths that the expression gives, without the folder's own."""
        return [str(path)[len(self.folder.name) + 1:] for path in lisp_core.pairs_to_list(self.run_lisp(expression))]

    def test_file_exists(self):
        self.assertShows("""(list (file-exists? (string-append folder "/a.csv")) (file-exists? (string-append folder "/c.csv"))
                                  (file-exists? folder))""", "(#t #f #t)")

    def test_list_files(self):
        self.assertEqual(self.names("(list-files folder)"), ["a.csv", "b.csv", "notes.txt", "older/"])
        self.assertEqual(self.names('(list-files (string-append folder "/*.csv"))'), ["a.csv", "b.csv"])
        self.assertShows('(list-files (string-append folder "/*.xls"))', "()")
        self.assertLispError('(list-files (string-append folder "/nowhere"))', "list-files: there is no folder at")

    def test_each_path_can_be_read(self):
        self.assertShows('(map read-text-file (list-files (string-append folder "/*.csv")))', '("" "")')


class TestMatrices(LispTestCase):

    def test_multiply(self):
        self.assertAll([
            ("(matrix-multiply '((1 2) (3 4)) '((5 6) (7 8)))", "(#(19.0 22.0) #(43.0 50.0))"),
            ("(matrix-multiply (list #(1 2) #(3 4) #(5 6)) #(1 1))", "#(3.0 7.0 11.0)"),
            ("(matrix-multiply #(1 1 1) '((1 2) (3 4) (5 6)))", "#(9.0 12.0)"),
        ])

    def test_transpose_and_identity(self):
        self.assertAll([
            ("(matrix-transpose '((1 2 3) (4 5 6)))", "(#(1.0 4.0) #(2.0 5.0) #(3.0 6.0))"),
            ("(identity-matrix 2)", "(#(1.0 0.0) #(0.0 1.0))"),
        ])

    def test_solve_and_inverse(self):
        self.assertShows("(matrix-solve '((2 1) (1 3)) #(5 10))", "#(1.0 3.0)")
        # Checked by multiplying back, for a matrix with no simple inverse.
        self.run_lisp("""
            (define a '((4 -2 1) (3 6 -4) (2 1 8)))
            (define b #(12 -25 32))
            (define (close? x y) (< (vector-max (abs (- x y))) 1e-12))""")
        self.assertShows("(close? (matrix-multiply a (matrix-solve a b)) b)", "#t")
        self.assertShows("(every (lambda (rows) (close? (car rows) (cdr rows)))"
                         " (map cons (matrix-multiply a (matrix-inverse a)) (identity-matrix 3)))", "#t")
        self.assertShows("(every (lambda (rows) (close? (car rows) (cdr rows)))"
                         " (map cons (matrix-solve a (identity-matrix 3)) (matrix-inverse a)))", "#t")

    def test_the_errors(self):
        for expression, message in [
                ("(matrix-inverse '((1 2) (2 4)))", "matrix-inverse: the matrix is singular"),
                ("(matrix-solve '((1 2 3) (4 5 6) (7 8 9)) #(1 2 3))", "matrix-solve: the matrix is singular"),
                ("(matrix-inverse '((1 2)))", "must be square, with as many rows as columns, and this one is 1 by 2"),
                ("(matrix-inverse '((1 nan) (2 3)))", "has a missing value"),
                ("(matrix-solve '((1 2) (3 4)) #(1 2 3))", "2 equations (the rows of a), and 3 right-hand sides"),
                ("(matrix-multiply '((1 2)) '((1 2)))", "a is 1 by 2 and b is 1 by 2"),
                ("(matrix-multiply '((1 2) (3)) '((1)))", "must all have the same length"),
                ("(matrix-multiply '((1 a)) '((1)))", "a vector or a list of numbers, not (1 a)"),
                ("(matrix-multiply #(1 2) #(3 4))", "one of the two must be a matrix"),
                ("(matrix-transpose #(1 2))", "expected a matrix"),
                ("(identity-matrix 0)", "1 or more")]:
            self.assertLispError(expression, message)


if __name__ == "__main__":
    unittest.main()
