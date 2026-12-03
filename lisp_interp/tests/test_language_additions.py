"""The core-language additions of 2026-12-03: special variables (defvar, defparameter, and let of them), hash tables
that keep "a" and 'a apart, sort's :descending, ignore-errors and handler-case, JSON (parse-json, json-text,
read-json-file, write-json-file), and Common Lisp's names (defun, funcall, mapcar, flet, labels, values,
multiple-value-bind, prog1, ecase, typecase, typep)."""

from support import *  # noqa: F401,F403


class TestSpecialVariables(LispTestCase):

    def test_a_let_of_a_special_variable_is_seen_by_the_functions_it_calls(self):
        self.run_lisp("""
            (defvar *rate* 0.05)
            (define (discount amount) (/ amount (+ 1 *rate*)))""")
        self.assertShows("(let ((*rate* 0.25)) (discount 125))", "100.0")
        self.assertShows("*rate*", "0.05")

    def test_an_ordinary_variable_is_not(self):
        self.run_lisp("""
            (define rate 0.05)
            (define (discount amount) (/ amount (+ 1 rate)))""")
        self.assertShows("(let ((rate 0.25)) (discount 105))", "100.0")

    def test_the_old_value_comes_back_after_an_error_or_a_throw(self):
        self.run_lisp("(defvar *level* 1) (define (fail) (error \"boom\"))")
        self.run_lisp("(catch-error (let ((*level* 2)) (fail)) (message) 'caught)")
        self.assertShows("*level*", "1")
        self.run_lisp("(catch 'out (let ((*level* 3)) (throw 'out 'thrown)))")
        self.assertShows("*level*", "1")

    def test_the_values_are_all_worked_out_before_any_is_bound(self):
        self.run_lisp("(defvar *a* 1) (defvar *b* 10)")
        self.assertShows("(let ((*a* *b*) (*b* *a*)) (list *a* *b*))", "(10 1)")
        self.assertShows("(list *a* *b*)", "(1 10)")

    def test_special_and_ordinary_names_in_one_let(self):
        self.run_lisp("(defvar *x* 1) (define (read-x) *x*)")
        self.assertShows("(let ((a 5) (*x* 7) (b 9)) (list a (read-x) b))", "(5 7 9)")

    def test_let_star_binds_them_one_after_another(self):
        self.run_lisp("(defvar *x* 1) (define (read-x) *x*)")
        self.assertShows("(let* ((*x* 2) (seen (read-x))) seen)", "2")

    def test_lets_inside_lets_and_recursion(self):
        self.run_lisp("""
            (defvar *depth* 0)
            (define (down n) (if (= n 0) *depth* (let ((*depth* (+ *depth* 1))) (down (- n 1)))))""")
        self.assertShows("(down 30)", "30")
        self.assertShows("*depth*", "0")

    def test_defvar_keeps_a_value_and_defparameter_replaces_it(self):
        self.assertShows("(defvar *v* 1)", "*v*")
        self.run_lisp("(defvar *v* 2)")
        self.assertShows("*v*", "1")
        self.run_lisp("(defparameter *v* 3)")
        self.assertShows("*v*", "3")

    def test_defvar_with_no_value(self):
        self.run_lisp("(defvar *later*)")
        self.assertShows("(special-variable? '*later*)", "#t")
        self.assertLispError("*later*", "unbound symbol")

    def test_special_variable_p(self):
        self.run_lisp("(defvar *s* 1) (define plain 1)")
        self.assertShows("(list (special-variable? '*s*) (special-variable? 'plain))", "(#t #f)")


class TestHashTableKeys(LispTestCase):

    def test_a_string_and_a_symbol_are_different_keys(self):
        self.run_lisp("""
            (define h (make-hash-table))
            (hash-table-set! h "a" 1)
            (hash-table-set! h 'a 2)""")
        self.assertShows("(hash-table-count h)", "2")
        self.assertShows("(list (hash-table-ref h \"a\") (hash-table-ref h 'a))", "(1 2)")
        self.assertShows("(hash-table-keys h)", "(\"a\" a)")
        self.run_lisp("(hash-table-remove! h 'a)")
        self.assertShows("(list (hash-table-has? h \"a\") (hash-table-has? h 'a))", "(#t #f)")

    def test_written_and_read_back(self):
        self.assertShows("(hash-table-count (read-from-string \"#H((\\\"a\\\" . 1) (a . 2))\"))", "2")
        self.assertShows("""
            (let ((h (make-hash-table)))
              (hash-table-set! h "a" 1) (hash-table-set! h 'a 2)
              (equal? h (read-from-string (write-to-string h))))""", "#t")

    def test_copy_and_update_keep_them_apart(self):
        self.run_lisp("""
            (define h (make-hash-table))
            (hash-table-set! h "k" 1)
            (hash-table-update! h 'k (lambda (n) (+ n 1)) 10)
            (define c (hash-table-copy h))""")
        self.assertShows("(list (hash-table-ref c \"k\") (hash-table-ref c 'k))", "(1 11)")

    def test_a_list_is_still_not_a_key(self):
        self.assertLispError("(hash-table-set! (make-hash-table) '(1 2) 3)", "not a hashable key")


class TestSortDescending(LispTestCase):

    def test_numbers_strings_dates_and_vectors(self):
        self.assertShows("(sort '(3 1 2) :descending #t)", "(3 2 1)")
        self.assertShows("(sort '(\"b\" \"c\" \"a\") :descending #t)", "(\"c\" \"b\" \"a\")")
        self.assertShows("(sort (vector 3 1 2) :descending #t)", "#(3 2 1)")
        self.assertShows("(sort (list (date 2026 1 1) (date 2027 1 1)) :descending #t)", "(2027-01-01 2026-01-01)")
        self.assertShows("(sort '(3 1 2) :descending #f)", "(1 2 3)")

    def test_equal_elements_keep_their_order(self):
        self.assertShows("(sort '((1 . a) (2 . b) (1 . c)) car :descending #t)", "((2 . b) (1 . a) (1 . c))")

    def test_nan_stays_at_the_end(self):
        self.assertShows("(sort (vector 1 nan 3) :descending #t)", "#(3.0 1.0 nan)")

    def test_a_wrong_option_is_an_error(self):
        self.assertLispError("(sort '(1 2) :reverse #t)", "expected (sort seq [key] [:descending #t])")


class TestErrorMacros(LispTestCase):

    def test_ignore_errors(self):
        self.assertShows("(ignore-errors (+ 1 2))", "3")
        self.assertShows("(ignore-errors (car 5))", "#f")
        self.assertShows("(ignore-errors)", "()")

    def test_handler_case_takes_the_first_clause_for_the_kind(self):
        src = """(handler-case %s
                   (network (message) (list 'offline message))
                   (error (message) (list 'broken message)))"""
        self.assertShows(src % "(error :kind 'network \"down\")", "(offline \"down\")")
        self.assertShows(src % "(car 5)", "(broken \"car: not a pair: 5\")")
        self.assertShows(src % "(+ 1 2)", "3")

    def test_an_error_no_clause_names_goes_on(self):
        self.assertLispError("(handler-case (car 5) (network () 'offline))", "car: not a pair")

    def test_an_error_in_a_clause_body_is_not_caught_by_a_later_clause(self):
        self.assertLispError("(handler-case (car 5) (error (m) (car 6)) (network (m) 'never))", "car: not a pair: 6")

    def test_a_clause_with_no_variable_and_no_body(self):
        self.assertShows("(handler-case (car 5) (error ()))", "()")

    def test_a_badly_formed_clause(self):
        self.assertLispError("(handler-case 1 (error message 2))", "each clause must be")


class TestJson(LispTestCase):

    def test_parse(self):
        self.run_lisp('(define j (parse-json "{\\"a\\": [1, 2.5, null, true], \\"b\\": \\"x\\"}"))')
        self.assertShows('(hash-table-ref j "a")', "(1 2.5 () #t)")
        self.assertShows('(hash-table-ref j "b")', '"x"')
        self.assertLispError('(parse-json "{bad")', "parse-json: not JSON")

    def test_write(self):
        self.assertShows("(json-text (list 1 \"two\" 'three :four (date 2026 1 2) #t #f nan))",
                         '"[1, \\"two\\", \\"three\\", \\"four\\", \\"2026-01-02\\", true, false, null]"')
        self.assertShows('(json-text (make-table "x" (vector 1 2) "y" (vector "a" "b")))',
                         '"{\\"x\\": [1, 2], \\"y\\": [\\"a\\", \\"b\\"]}"')
        self.run_lisp("(defstruct point x y)")
        self.assertShows("(json-text (make-point :x 1 :y 2))", '"{\\"x\\": 1, \\"y\\": 2}"')
        self.assertEqual(str(self.run_lisp("(json-text (list 1) :indent 2)")), "[\n  1\n]")

    def test_a_dotted_pair_is_an_error(self):
        self.assertLispError("(json-text '((a . 1)))", "use a hash table")

    def test_a_file_written_and_read_back(self):
        with in_a_temporary_folder():
            self.run_lisp('(write-json-file "out.json" (parse-json "{\\"rate\\": 0.05, \\"names\\": [\\"a\\"]}") :indent 2)')
            self.assertShows('(hash-table-ref (read-json-file "out.json") "names")', '("a")')
            with open("out.json") as f:
                self.assertEqual(json.load(f), {"rate": 0.05, "names": ["a"]})


class TestCommonLispNames(LispTestCase):

    def test_defun_funcall_mapcar(self):
        self.run_lisp('(defun cube (n) "n cubed" (* n n n))')
        self.assertShows("(cube 3)", "27")
        self.assertShows("(funcall cube 2)", "8")
        self.assertShows("(funcall + 1 2 3)", "6")
        self.assertShows("(mapcar + '(1 2) '(10 20))", "(11 22)")
        self.assertLispError("(defun (f) 1)", "defun")

    def test_labels_functions_call_each_other(self):
        self.assertShows("""
            (labels ((even-depth? (n) (if (= n 0) #t (odd-depth? (- n 1))))
                     (odd-depth? (n) (if (= n 0) #f (even-depth? (- n 1)))))
              (list (even-depth? 10) (odd-depth? 10)))""", "(#t #f)")

    def test_flet_functions_see_the_names_outside(self):
        self.run_lisp("(define (twice x) (* 2 x))")
        self.assertShows("(flet ((twice (x) (+ 1 (twice x)))) (twice 5))", "11")
        self.assertShows("(twice 5)", "10")

    def test_values_and_multiple_value_bind(self):
        self.run_lisp("(define (two) (values 1 2))")
        self.assertShows("(multiple-value-bind (a b c) (two) (list a b c))", "(1 2 ())")
        self.assertShows("(multiple-value-bind (a) (two) a)", "1")
        self.assertShows("(multiple-value-bind (a b) 7 (list a b))", "(7 ())")
        self.assertShows("(multiple-value-list (two))", "(1 2)")

    def test_prog1(self):
        self.run_lisp("(define stack '(1 2 3))")
        self.assertShows("(prog1 (car stack) (set! stack (cdr stack)))", "1")
        self.assertShows("stack", "(2 3)")

    def test_ecase(self):
        self.assertShows("(ecase 2 ((1) 'one) ((2 3) 'two-or-three))", "two-or-three")
        self.assertLispError("(ecase 9 ((1) 'one) (2 'two))", "ecase: 9 is none of (1 2)")
        self.assertLispError("(ecase 1 (else 'x))", "no else clause")

    def test_typep_and_typecase(self):
        self.run_lisp("(defstruct shape name) (defstruct (circle (:include shape)) radius)")
        self.assertShows("(map (lambda (type) (typep (make-circle) type)) '(circle shape struct point t number))",
                         "(#t #t #t #f #t #f)")
        self.assertShows("(list (typep 3 'integer) (typep 3.0 'integer) (typep '() 'list) (typep :k 'symbol))",
                         "(#t #f #t #f)")
        self.run_lisp("""
            (define (describe x)
              (typecase x (integer 'whole) (number 'number) ((string symbol) 'name) (shape 'shape) (otherwise 'other)))""")
        self.assertShows("(map describe (list 3 2.5 \"s\" 'q (make-circle) '(1)))", "(whole number name name shape other)")
        self.assertShows("(typecase 'q (number 1))", "()")
        self.assertLispError("(etypecase 'q (number 1) (string 2))", "etypecase: q is none of the types (number string)")
