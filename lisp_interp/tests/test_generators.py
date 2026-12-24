"""Generators: define-generator, generator, yield and yield-from (macros_init.lsp), generator-next and the other functions
(lisp_generators.py), the loops that go through a generator, and how the evaluator pauses one in the middle of its body
(lisp_core.py, "Generators"). The interrupt in a real Jupyter kernel is in test_debugging.py."""

import gc
import itertools
import math
import threading
import weakref

import lisp_builtins
import lisp_core
import lisp_help
from support import *  # noqa: F401,F403


class GeneratorTestCase(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp("""
            (define-generator (count-from n)
              "The whole numbers from n on, without end."
              (while #t
                (yield n)
                (incf n)))
            (define events '())
            (define (note event) (set! events (append events (list event))) event)
            (define-generator (noted-numbers count)
              (note 'start)
              (dotimes (i count) (note (list 'before i)) (yield i))
              (note 'end))""")


class TestMakingGenerators(GeneratorTestCase):

    def test_nothing_runs_until_a_value_is_asked_for(self):
        self.run_lisp("(define g (noted-numbers 2))")
        self.assertShows("events", "()")
        self.assertShows("(list (generator-next g) events)", "(0 (start (before 0)))")
        self.assertShows("(list (generator-next g) events)", "(1 (start (before 0) (before 1)))")
        self.assertShows("(list (generator-done? g) (last events))", "(#t (end))")

    def test_each_call_gives_a_new_generator(self):
        self.run_lisp("(define a (count-from 1)) (define b (count-from 1))")
        self.assertShows("(list (generator-next a) (generator-next a) (generator-next b) (generator-next a))", "(1 2 1 3)")

    def test_an_unnamed_generator_uses_the_variables_around_it(self):
        self.run_lisp("(define (multiples n) (generator (let loop ((i n)) (yield i) (loop (+ i n)))))")
        self.assertShows("(generator->list (multiples 7) 4)", "(7 14 21 28)")
        self.assertShows("(generator->list (generator (yield 'a) (yield 'b)))", "(a b)")

    def test_every_kind_of_parameter(self):
        self.run_lisp("""
            (define-generator (steps start &optional (step 1)) (while #t (yield start) (incf start step)))
            (define-generator (between low high &key (by 1)) (loop for x from low to high by by do (yield x)))
            (define-generator (each-of . things) (yield-from things))""")
        self.assertAll([
            ("(generator->list (steps 5) 3)", "(5 6 7)"),
            ("(generator->list (steps 5 10) 3)", "(5 15 25)"),
            ("(generator->list (between 1 7 :by 3))", "(1 4 7)"),
            ("(generator->list (each-of 'a 'b 'c))", "(a b c)"),
            ("(generator->list (each-of))", "()"),
        ])

    def test_a_body_without_a_yield_or_without_anything_gives_no_values(self):
        self.run_lisp("(define-generator (nothing)) (define-generator (just-a-note) (note 'ran))")
        self.assertShows("(list (generator->list (nothing)) (generator->list (just-a-note)) events)", "(() () (ran))")
        self.assertShows("(generator->list (generator))", "()")

    def test_the_type_of_a_generator(self):
        self.run_lisp("(define g (count-from 1))")
        self.assertShows("(list (generator? g) (typep g 'generator) (typecase g (generator 'yes) (t 'no)))", "(#t #t yes)")
        self.assertShows("(list (generator? count-from) (generator? '(1)) (procedure? g) (equal? g g) (equal? g (count-from 1)))",
                         "(#f #f #f #t #f)")

    def test_help_shows_the_docstring(self):
        self.assertShows("(documentation 'count-from)", '"(count-from n)\n  The whole numbers from n on, without end."')
        for name in ("define-generator", "generator", "yield-from", "generator-next", "generator-done?", "generator->list",
                     "generator-close!", "generator?"):
            with self.subTest(name=name):
                self.assertIn("(" + name, self.run_lisp("(documentation '%s)" % name))
        self.assertIn("(yield value) gives a value", self.run_lisp("(documentation 'yield)"))

    def test_a_string_alone_is_the_body_and_not_a_docstring(self):
        self.run_lisp('(define-generator (odd) "not documentation")')
        self.assertShows("(generator->list (odd))", "()")

    def test_badly_written_definitions_are_errors(self):
        self.assertLispError("(define-generator f (n) (yield n))",
                             "define-generator: expected (define-generator (name parameter...) body...), not f")
        for parameters in ("price yield", "&optional (yield 5)", "&key yield"):
            self.assertLispError("(define-generator (f %s) (yield 1))" % parameters, "a parameter of f can't be called yield")

    def test_return_from_ends_the_generator(self):
        self.run_lisp("""
            (define-generator (until-negative numbers)
              "The numbers before the first negative one."
              (dolist (x numbers)
                (when (< x 0) (return-from until-negative))
                (yield x))
              (yield 'all-of-them))""")
        self.assertShows("(generator->list (until-negative '(3 1 -4 1)))", "(3 1)")
        self.assertShows("(generator->list (until-negative '(3 1)))", "(3 1 all-of-them)")


class TestPrinting(GeneratorTestCase):

    def test_it_says_what_the_generator_is_doing(self):
        self.run_lisp("(define g (noted-numbers 2))")
        self.assertShows("g", "#<generator noted-numbers, not started>")
        self.assertShows("(begin (generator-next g) g)", "#<generator noted-numbers, paused after 1 value>")
        self.assertShows("(begin (generator->list g) g)", "#<generator noted-numbers, finished after 2 values>")
        self.assertShows("(generator (yield 1))", "#<generator, not started>")

    def test_a_running_closed_or_failed_one(self):
        self.run_lisp("(define g '()) (set! g (generator (yield (to-string g)) (car 5)))")
        self.assertShows("(generator-next g)", '"#<generator, running>"')
        self.assertShows("(begin (ignore-errors (generator-next g)) g)", "#<generator, stopped by an error after 1 value>")
        self.assertShows("(let ((g (count-from 1))) (generator-close! g) g)", "#<generator count-from, closed after 0 values>")

    def test_it_can_be_displayed_but_not_written_to_be_read_back(self):
        self.run_lisp("(display (list (count-from 1)))")
        self.assertEqual(self.printed(), "(#<generator count-from, not started>)")
        self.assertLispError("(write-to-string (count-from 1) :readably #t)", "is not data")


class TestAskingForValues(GeneratorTestCase):

    def test_false_and_the_empty_list_are_values_like_any_other(self):
        self.run_lisp("(define g (generator (yield #f) (yield '()) (yield 0)))")
        self.assertShows("(list (generator-done? g) (generator-next g 'end))", "(#f #f)")
        self.assertShows("(list (generator-done? g) (generator-next g 'end))", "(#f ())")
        self.assertShows("(list (generator-done? g) (generator-next g 'end))", "(#f 0)")
        self.assertShows("(list (generator-done? g) (generator-next g 'end))", "(#t end)")
        self.assertShows("(generator->list (generator (yield #f) (yield '())))", "(#f ())")

    def test_asking_after_the_end_is_an_error_unless_there_is_a_default(self):
        self.run_lisp("(define g (generator (yield 1))) (generator-next g)")
        self.assertShows("(list (generator-next g 'end) (generator-next g #f) (generator-next g '()))", "(end #f ())")
        for _ in range(2):
            self.assertLispError("(generator-next g)", "generator-next: the generator has no more values -- (generator-done? g)")
        self.assertLispError("(generator-next (noted-numbers 0))", "the generator noted-numbers has no more values")

    def test_done_runs_the_body_once_and_keeps_the_value(self):
        self.run_lisp("(define g (noted-numbers 1))")
        self.assertShows("(list (generator-done? g) (generator-done? g) events)", "(#f #f (start (before 0)))")
        self.assertShows("g", "#<generator noted-numbers, paused after 0 values>")     # (nobody has taken the value yet)
        self.assertShows("(list (generator-next g) (generator-done? g) (generator-done? g) events)", "(0 #t #t (start (before 0) end))")

    def test_a_while_loop_with_done_and_next(self):
        self.assertShows("(let ((g (noted-numbers 4)) (total 0)) (while (not (generator-done? g)) (incf total (generator-next g))) total)",
                         "6")

    def test_what_is_not_a_generator_is_an_error(self):
        for call in ("generator-next", "generator-done?", "generator->list", "generator-close!"):
            self.assertLispError("(%s '(1 2))" % call, "%s: expected a generator, not (1 2)" % call)
            self.assertLispError("(%s count-from)" % call, "calling the function gives you one")
        self.assertLispError("(generator-next (count-from 1) 2 3)", "expected (generator-next g [default])")

    def test_the_value_of_a_yield_is_the_empty_list(self):
        self.assertShows("(generator->list (generator (yield (list 'got (yield 1)))))", "(1 (got ()))")


class TestYieldInEveryForm(GeneratorTestCase):
    """The generator's variables, and where it is in its body, are kept from one value to the next, whatever the yield is in."""

    def assertGives(self, body, expected):
        """What a generator with this body gives, when it is asked for its values one at a time."""
        with self.subTest(body=body):
            self.assertShows("(let ((g (generator %s)) (all '())) (while (not (generator-done? g)) (push (generator-next g) all)) "
                             "(reverse all))" % body, expected)

    def test_choosing(self):
        self.assertGives("(if (null? (yield 1)) (yield 2) (yield 3)) (yield 4)", "(1 2 4)")
        self.assertGives("(cond ((not (yield 1)) 'no) ((pair? (yield 2)) 'no) (else (yield 3) (yield 4)))", "(1 2 3 4)")
        self.assertGives("(when #t (yield 1) (yield 2)) (unless #f (yield 3)) (unless #t (yield 4))", "(1 2 3)")
        self.assertGives("(case (begin (yield 1) 'b) ((a) (yield 2)) ((b) (yield 3) (yield 4)))", "(1 3 4)")
        self.assertGives("(typecase 5 (string (yield 1)) (number (yield 2) (yield 3)))", "(2 3)")
        self.assertGives("(and (yield 1) #f (yield 2)) (or #f (yield 3) (yield 4))", "(1 3)")

    def test_variables(self):
        self.assertGives("(let ((x 1) (y (begin (yield 'y) 2))) (yield x) (set! x 10) (yield (+ x y)))", "(y 1 12)")
        self.assertGives("(let* ((x 1) (y (+ x 1))) (yield y) (let ((x 5)) (yield x)) (yield x))", "(2 5 1)")
        self.assertGives("(define x 1) (yield x) (define y (begin (yield 'defining) 7)) (yield (+ x y))", "(1 defining 8)")
        self.assertGives("(define x 1) (set! x (begin (yield x) 2)) (yield x) (incf x 5) (yield x)", "(1 2 7)")
        self.assertGives("(define stack '()) (push (begin (yield 1) 'a) stack) (yield stack)", "(1 (a))")
        self.assertGives("(destructuring-bind (a (b c)) '(1 (2 3)) (yield a) (yield b) (yield c))", "(1 2 3)")
        self.assertGives("(multiple-value-bind (a b) (values 1 2) (yield a) (yield b))", "(1 2)")
        self.assertGives("(yield (prog1 5 (yield 4)))", "(4 5)")

    def test_loops(self):
        self.assertGives("(let loop ((i 0)) (when (< i 3) (yield i) (loop (+ i 1))))", "(0 1 2)")
        self.assertGives("(let down ((i 2)) (when (> i 0) (down (- i 1)) (yield i)))", "(1 2)")         # not a tail call
        self.assertGives("(dolist (x '(a b)) (dotimes (i 2) (yield (list x i))))", "((a 0) (a 1) (b 0) (b 1))")
        self.assertGives("(do ((i 0 (+ i 1))) ((= i 2) (yield 'end)) (yield i))", "(0 1 end)")
        self.assertGives("(define i 0) (while (< i 5) (incf i) (if (= i 3) (return)) (yield i)) (yield 'after)", "(1 2 after)")
        self.assertGives("(yield (loop for x in '(1 2 3) do (yield x) when (odd? x) collect x))", "(1 2 3 (1 3))")
        self.assertGives("(loop for i from 1 to 3 collect (yield i) finally (yield 'finally))", "(1 2 3 finally)")

    def test_calls(self):
        self.assertGives("(yield (+ (begin (yield 1) 10) (begin (yield 2) 20)))", "(1 2 30)")
        self.assertGives("((lambda (x) (yield x) (yield (* x 2))) 4)", "(4 8)")
        self.assertGives("(define (twice x) (yield x) (yield x) 'done) (yield (twice 1))", "(1 1 done)")
        self.assertGives("(labels ((f (n) (when (> n 0) (yield n) (g (- n 1)))) (g (n) (yield 'g) (f n))) (f 2))", "(2 g 1 g)")
        self.assertGives("(flet ((f (n) (yield n))) (f 1) (f 2))", "(1 2)")
        self.assertGives("(define (f a &optional (b 5) &key (c 6)) (yield (list a b c))) (f 1) (f 1 2 :c 3)", "((1 5 6) (1 2 3))")

    def test_a_macro_of_your_own(self):
        self.run_lisp("(defmacro yield-twice (x) (let ((value (gensym))) `(let ((,value ,x)) (yield ,value) (yield ,value))))")
        self.assertGives("(yield-twice (+ 1 2))", "(3 3)")

    def test_structs(self):
        self.run_lisp("(defstruct point (x 1) (y 2))")
        self.assertGives("(with-struct (make-point) (yield x) (yield y))", "(1 2)")

    def test_blocks(self):
        self.assertGives("(yield (block search (yield 1) (return-from search 'found) (yield 2)))", "(1 found)")
        self.assertGives("(yield (block b (dolist (x '(1 2 3)) (yield x) (when (= x 2) (return-from b 'out)))))", "(1 2 out)")

    def test_errors_that_the_body_catches(self):
        self.assertGives("(yield (catch-error (begin (yield 1) (car 5)) (e) e)) (yield 2)", '(1 "car: not a pair: 5" 2)')
        self.assertGives("(yield (catch-error (begin (yield 1) 'fine) (e) e))", "(1 fine)")
        self.assertGives("(catch-error (car 5) (e) (yield 1) (yield e))", '(1 "car: not a pair: 5")')
        self.assertGives("(yield (handler-case (begin (yield 1) (error :kind 'network \"down\")) "
                         "(network (m) (yield 2) m) (error () 'other)))", '(1 2 "down")')
        self.assertGives("(yield (ignore-errors (yield 1) (car 5)))", "(1 #f)")
        # the paused catch-error is the second one's own: an error after it isn't caught by it
        self.assertGives("(catch-error (yield 1) (e) (yield 'no)) (yield (catch-error (car 5) (e) 'second))", "(1 second)")

    def test_catch_and_throw(self):
        self.assertGives("(yield (catch 'done (yield 1) (throw 'done 'thrown) (yield 2))) (yield 3)", "(1 thrown 3)")
        self.assertGives("(yield (catch 'done (yield 1) 'finished))", "(1 finished)")

    def test_cleanups(self):
        self.assertGives("(yield (unwind-protect (begin (yield 1) 'value) (yield 'cleaning) (note 'cleaned)))", "(1 cleaning value)")
        self.assertShows("events", "(cleaned)")
        self.assertGives("(yield (catch-error (unwind-protect (begin (yield 1) (car 5)) (note 'again)) (e) 'caught))", "(1 caught)")
        self.assertShows("events", "(cleaned again)")

    def test_a_special_variable_is_put_back(self):
        self.run_lisp("(defvar *rate* 1) (define (rate) *rate*)")
        self.assertGives("(let ((*rate* 2)) (yield (rate))) (yield (rate))", "(2 1)")
        self.assertShows("*rate*", "1")


class TestLoopsOverAGenerator(GeneratorTestCase):

    def test_dolist(self):
        self.assertShows("(let ((total 0)) (dolist (x (noted-numbers 4) total) (incf total x)))", "6")
        self.assertShows("(dolist (x (generator)) (note 'never))", "()")
        self.assertShows("(dolist (x (count-from 1)) (when (> (* x x) 50) (return x)))", "8")

    def test_dolist_asks_for_each_value_when_it_is_ready_for_it(self):
        self.run_lisp("(dolist (x (noted-numbers 2)) (note (list 'using x)))")
        self.assertShows("events", "(start (before 0) (using 0) (before 1) (using 1) end)")

    def test_dolist_can_change_nothing_about_a_list_or_a_vector(self):
        self.assertShows("(let ((all '())) (dolist (x '(1 2)) (push x all)) (dolist (x #(3 4)) (push x all)) all)", "(4 3 2 1)")
        self.assertLispError("(dolist (x 5) x)", "dolist: expected a list, a vector, or a generator, not 5")

    def test_a_loop_that_stops_early_leaves_the_rest_for_the_next(self):
        self.run_lisp("(define g (count-from 1))")
        self.assertShows("(dolist (x g) (when (= x 3) (return 'stopped)))", "stopped")
        self.assertShows("(list (generator-next g) (loop for x in g repeat 2 collect x))", "(4 (5 6))")

    def test_loop(self):
        self.assertAll([
            ("(loop for x in (noted-numbers 4) collect (* x x))", "(0 1 4 9)"),
            ("(loop for x in (noted-numbers 4) when (odd? x) sum x)", "4"),
            ("(loop for x in (count-from 1) for name in '(a b c) collect (list x name))", "((1 a) (2 b) (3 c))"),
            ("(loop for name in '(a b c) for x in (count-from 1) collect (list name x))", "((a 1) (b 2) (c 3))"),
            ("(loop for x in (count-from 1) while (< x 4) collect x)", "(1 2 3)"),
            ("(loop for x in (count-from 1) thereis (and (= 0 (mod x 7)) x))", "7"),
            ("(loop for (name . age) in (generator (yield '(ann . 30)) (yield '(bob . 40))) collect age)", "(30 40)"),
            ("(loop for x in (generator) collect x)", "()"),
        ])

    def test_loop_asks_for_no_more_than_it_uses(self):
        self.assertShows("(loop for i from 1 to 2 for x in (noted-numbers 5) collect x)", "(0 1)")
        self.assertShows("events", "(start (before 0) (before 1))")
        self.run_lisp("(set! events '()) (loop for x in (noted-numbers 5) do (note (list 'using x)) (if (= x 1) (return)))")
        self.assertShows("events", "(start (before 0) (using 0) (before 1) (using 1))")

    def test_loop_in_is_as_it_was_for_a_list(self):
        self.assertShows("(list (loop for x in '(1 2 3) collect x) (loop for x in '() collect x) "
                         "(loop for x in '(1 2 3) for y in '(4 5) collect (+ x y)))", "((1 2 3) () (5 7))")

    def test_for_each(self):
        self.run_lisp("(for-each (lambda (x) (note (list 'using x))) (noted-numbers 2))")
        self.assertShows("events", "(start (before 0) (using 0) (before 1) (using 1) end)")
        self.run_lisp("(set! events '()) (for-each (lambda (x y) (note (list x y))) '(a b) (count-from 1))")
        self.assertShows("events", "((a 1) (b 2))")
        self.assertShows("(block b (for-each (lambda (x) (if (> x 100) (return-from b x))) (count-from 1)))", "101")
        self.assertLispError("(for-each note)", "for-each: expected at least 1 list, vector, or generator")

    def test_other_list_functions_say_how_to_make_a_list(self):
        for call in ("(map car g)", "(length g)", "(reduce + g)", "(filter odd? g)"):
            self.assertLispError("(let ((g (count-from 1))) %s)" % call, "generator->list makes a list of a generator's values")


class TestGeneratorToList(GeneratorTestCase):

    def test_all_of_the_values_or_the_first_few(self):
        self.assertAll([
            ("(generator->list (noted-numbers 3))", "(0 1 2)"),
            ("(generator->list (noted-numbers 3) 2)", "(0 1)"),
            ("(generator->list (noted-numbers 3) 10)", "(0 1 2)"),
            ("(generator->list (count-from 1) 0)", "()"),
            ("(length (generator->list (count-from 1) 10000))", "10000"),
        ])

    def test_it_runs_the_body_no_further_than_the_last_value(self):
        self.run_lisp("(define g (noted-numbers 3)) (generator->list g 2)")
        self.assertShows("events", "(start (before 0) (before 1))")
        self.assertShows("(generator->list g)", "(2)")
        self.assertShows("(generator->list g)", "()")

    def test_the_count_must_be_a_whole_number(self):
        for count in ("-1", "2.5", "'a", "#t", "'()"):
            if count == "'()":          # (the empty list is Python's None, which is no count at all: all of the values)
                self.assertShows("(generator->list (noted-numbers 2) '())", "(0 1)")
            else:
                self.assertLispError("(generator->list (count-from 1) %s)" % count, "the number of values must be a whole number")


class TestYieldFrom(GeneratorTestCase):

    def test_a_list_a_vector_or_a_generator(self):
        self.assertShows("(generator->list (generator (yield 'first) (yield-from '(1 2)) (yield-from #(3 4)) "
                         "(yield-from (noted-numbers 2)) (yield-from '()) (yield 'last)))", "(first 1 2 3 4 0 1 last)")

    def test_an_endless_generator(self):
        self.assertShows("(generator->list (generator (yield 0) (yield-from (count-from 10))) 4)", "(0 10 11 12)")

    def test_recursion_with_a_generator_for_each_branch(self):
        self.run_lisp("""
            (define-generator (leaves tree)
              (cond ((null? tree) '())
                    ((pair? tree) (yield-from (leaves (car tree))) (yield-from (leaves (cdr tree))))
                    (else (yield tree))))""")
        self.assertShows("(generator->list (leaves '(1 (2 (3 4)) () ((5)))))", "(1 2 3 4 5)")

    def test_recursion_inside_one_generator(self):
        self.run_lisp("""
            (define-generator (leaves tree)
              (define (visit part)
                (cond ((pair? part) (visit (car part)) (visit (cdr part)))
                      ((not (null? part)) (yield part))))
              (visit tree))""")
        self.assertShows("(generator->list (leaves '(1 (2 (3 4)) () ((5)))))", "(1 2 3 4 5)")

    def test_something_that_cannot_be_gone_through(self):
        self.assertLispError("(generator->list (generator (yield-from 5)))", "expected a list, a vector, or a generator, not 5")


class TestSeveralAtOnce(GeneratorTestCase):

    def test_taking_turns(self):
        self.assertShows("""(let ((a (count-from 1)) (b (count-from 100)) (c (generator (yield 'x) (yield 'y))))
                              (list (generator-next a) (generator-next b) (generator-next c) (generator-next a)
                                    (generator-next c) (generator-next b) (generator-done? c) (generator-next a)))""",
                         "(1 100 x 2 y 101 #t 3)")

    def test_a_pipeline_of_generators(self):
        self.run_lisp("""
            (define-generator (only test source) (dolist (x source) (when (test x) (yield x))))
            (define-generator (changed f source) (dolist (x source) (yield (f x))))""")
        self.assertShows("(generator->list (changed (lambda (x) (* x x)) (only odd? (count-from 1))) 4)", "(1 9 25 49)")

    def test_a_sieve_makes_a_generator_for_each_prime(self):
        self.run_lisp("""
            (define-generator (not-divisible-by n source)
              (dolist (x source) (unless (= 0 (mod x n)) (yield x))))
            (define-generator (primes)
              (let ((candidates (count-from 2)))
                (while #t
                  (let ((prime (generator-next candidates)))
                    (yield prime)
                    (set! candidates (not-divisible-by prime candidates))))))""")
        self.assertShows("(generator->list (primes) 12)", "(2 3 5 7 11 13 17 19 23 29 31 37)")

    def test_a_long_chain_of_generators_and_one_that_is_too_long(self):
        self.run_lisp("""(define-generator (one-more source) (dolist (x source) (yield (+ x 1))))
                         (define (chain length) (let ((g (count-from 0))) (dotimes (i length g) (set! g (one-more g)))))""")
        self.assertShows("(generator->list (chain 500) 2)", "(500 501)")
        self.assertLispError("(generator-next (chain 20000))", "nested too deeply")
        self.assertShows("(generator->list (chain 3) 2)", "(3 4)")

    def test_generators_in_the_functions_that_map_calls(self):
        self.assertShows("(map (lambda (n) (generator->list (count-from n) 2)) '(1 5))", "((1 2) (5 6))")

    def test_a_long_run_uses_no_more_memory_for_its_stacks(self):
        self.run_lisp("(define g (count-from 0)) (generator->list g 10)")
        g = self.env[lisp_core.Symbol("g")]
        sizes = len(g.control_stack), len(g.value_stack)
        self.run_lisp("(generator->list g 5000)")
        self.assertEqual((len(g.control_stack), len(g.value_stack)), sizes)


class TestErrors(GeneratorTestCase):

    def test_an_error_in_the_body_reaches_the_caller_with_the_calls_that_led_to_it(self):
        self.run_lisp("""
            (define (reciprocal x) (list (/ 1 x)))
            (define-generator (reciprocals numbers) (dolist (x numbers) (yield (reciprocal x))))
            (define (total g) (+ 0 (dolist (x g) x)))""")
        with self.assertRaises(lisp_core.LispError) as raised:
            self.run_lisp("(total (reciprocals '(1 0)))")
        report = lisp_core.format_error_report(raised.exception)
        self.assertIn("Error: /: division by zero", report)
        names = [lisp_core._proc_name(call[0]) for call in raised.exception.lisp_trace]
        self.assertEqual([name for name in names if not name.startswith("%dolist-loop")],
                         ["reciprocal", "generator reciprocals", "total"])

    def test_a_generator_that_was_stopped_by_an_error_says_so_and_is_not_taken_for_a_finished_one(self):
        self.run_lisp("(define g (generator (yield 1) (car 5) (yield 2)))")
        self.assertShows("(generator-next g)", "1")
        self.assertLispError("(generator-next g)", "car: not a pair: 5")
        for ask in ("(generator-next g 'default)", "(generator-done? g)", "(generator->list g)", "(dolist (x g) x)",
                    "(loop for x in g collect x)"):
            self.assertLispError(ask, "was stopped by an error, so it can't give any more values. The error was: car: not a pair: 5")

    def test_the_caller_can_catch_the_error(self):
        self.assertShows("(let ((g (generator (yield 1) (car 5)))) (list (generator-next g) (catch-error (generator-next g) (e) e)))",
                         '(1 "car: not a pair: 5")')

    def test_an_error_in_the_caller_is_not_caught_by_a_paused_catch_error(self):
        self.run_lisp("(define g (generator (catch-error (begin (yield 1) (yield 2)) (e) (yield 'caught))))")
        self.assertLispError("(begin (generator-next g) (car 5))", "car: not a pair: 5")
        self.assertShows("(generator-next g)", "2")

    def test_yield_outside_a_generator(self):
        self.assertLispError("(yield 5)", "it must be written inside its (define-generator ...) or (generator ...)")
        self.run_lisp("(define (helper x) (yield x))")
        self.assertLispError("(generator->list (generator (helper 1)))", "and not in another function that it calls")

    def test_yield_takes_one_value_and_the_yield_of_a_bond_is_bond_yield(self):
        self.run_lisp("(define flows (bond-cashflows 0.06 5 2))")
        self.assertShows("(generator->list (generator (yield (format \"{:.4f}\" (bond-yield 104.376 2 flows)))))", '("0.0500")')
        self.assertLispError("(yield 104.376 2 flows)", "(bond-yield price periods-per-year cashflows)")
        self.assertLispError("(generator->list (generator (yield 104.376 2 flows)))",
                             "expected 1 argument, the value to give, got 3 (the yield of a bond is bond-yield)")
        self.assertLispError("(generator->list (generator (yield)))", "expected 1 argument, the value to give, got 0")

    def test_yield_can_be_a_variable_outside_a_generator(self):
        self.assertShows("(let ((yield 0.05)) (* yield 2))", "0.1")
        self.run_lisp("(define yield 0.05)")                            # (even at the top level: the body has its own)
        self.assertShows("(list yield (generator->list (generator (yield 1))))", "(0.05 (1))")

    def test_yield_in_a_function_that_a_builtin_calls(self):
        for body in ("(map (lambda (x) (yield x)) '(1 2))", "(for-each (lambda (x) (yield x)) '(1 2))",
                     "(for-each yield '(1 2))", "(apply yield '(1))", "(sort '(2 1) (lambda (x) (yield x)))",
                     "(eval (list (lambda () (yield 1))))", "`(a ,(yield 1))"):
            with self.subTest(body=body):
                self.assertLispError("(generator->list (generator %s))" % body, "can't pause here, where something else is waiting for a value")

    def test_the_yield_of_another_generator(self):
        self.assertLispError("(generator->list (generator (let ((outer yield)) (yield-from (generator (outer 1))))))",
                             "can't pause here, where something else is waiting for a value")
        self.assertShows("(generator->list (generator (define g (generator (yield 'inner))) (yield 'outer) (yield-from g)))", "(outer inner)")

    def test_a_yield_that_was_kept(self):
        self.run_lisp("(define keep '()) (define g (generator (set! keep (lambda () (yield 1))) (yield 2)))")
        self.assertShows("(generator-next g)", "2")
        self.assertLispError("(keep)", "yield: the generator isn't running now, so it can't give a value")

    def test_a_generator_that_asks_itself(self):
        self.run_lisp("(define g '()) (set! g (generator (yield (generator-next g))))")
        self.assertLispError("(generator-next g)", "the generator is asking itself for its next value")

    def test_leaving_the_body_for_something_outside(self):
        self.run_lisp("(define g (generator (unwind-protect (begin (yield 1) (throw 'stop 'thrown)) (note 'cleaned))))")
        self.assertShows("(list (generator-next g) (catch 'stop (generator-next g)) events)", "(1 thrown (cleaned))")
        self.assertShows("(list (generator-done? g) g)", "(#t #<generator, closed after 1 value>)")
        self.run_lisp("(define (first-big) (dolist (x (generator (yield 1) (return-from first-big 'left))) x))")
        self.assertShows("(first-big)", "left")

    def test_an_interrupt_stops_the_generator_and_runs_its_cleanups(self):
        def interrupt():
            raise KeyboardInterrupt()
        self.env[lisp_core.Symbol("interrupt")] = interrupt
        self.run_lisp("(define g (generator (unwind-protect (begin (yield 1) (interrupt)) (note 'cleaned))))")
        self.run_lisp("(generator-next g)")
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.run_lisp("(define (ask) (+ 1 (generator-next g))) (ask)")
        self.assertEqual([lisp_core._proc_name(call[0]) for call in raised.exception.lisp_trace], ["generator", "ask"])
        self.assertShows("events", "(cleaned)")
        self.assertLispError("(generator-next g)", "The error was: it was interrupted")
        self.assertEqual(lisp_core._active_stacks, [])


class TestLeavingAGenerator(GeneratorTestCase):

    def test_nothing_is_left_running(self):
        before = threading.active_count()
        self.run_lisp("(dotimes (i 50) (generator-next (count-from i)))")
        self.assertEqual(threading.active_count(), before)
        self.assertEqual(lisp_core._active_stacks, [])

    def test_python_throws_it_away(self):
        self.run_lisp("(define g (count-from 1)) (generator-next g)")
        generator = weakref.ref(self.env[lisp_core.Symbol("g")])
        self.run_lisp("(set! g '())")
        gc.collect()
        self.assertIsNone(generator())

    def test_a_program_that_leaves_one_part_way_exits(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "leaves.lsp")
            with open(path, "w") as f:
                f.write("(define g (generator (unwind-protect (while #t (yield 1)) (display 'cleaned))))\n(display (generator-next g))\n")
            done = subprocess.run([sys.executable, INTERPRETER, path], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "1", ""))

    def test_close_runs_the_cleanups_innermost_first(self):
        self.run_lisp("""(define g (generator (unwind-protect
                                                (unwind-protect (while #t (yield 1)) (note 'inner))
                                                (note 'outer))
                                              (yield 2)))""")
        self.assertShows("(begin (generator-next g) (generator-close! g))", "()")
        self.assertShows("events", "(inner outer)")
        self.assertShows("(list (generator-done? g) (generator->list g) (generator-next g 'none))", "(#t () none)")
        self.assertShows("(begin (generator-close! g) events)", "(inner outer)")        # (closing it again does nothing)

    def test_closing_one_that_has_not_started_or_has_finished(self):
        self.assertShows("(let ((g (noted-numbers 3))) (generator-close! g) (list (generator->list g) events))", "(() ())")
        self.assertShows("(let ((g (generator (yield 1)))) (generator->list g) (generator-close! g) g)",
                         "#<generator, finished after 1 value>")

    def test_closing_forgets_a_value_that_was_found_but_not_taken(self):
        self.assertShows("(let ((g (count-from 1))) (generator-done? g) (generator-close! g) (generator-done? g))", "#t")

    def test_an_error_in_a_cleanup_reaches_whoever_closes(self):
        self.run_lisp("(define g (generator (unwind-protect (yield 1) (car 5)))) (generator-next g)")
        self.assertLispError("(generator-close! g)", "car: not a pair: 5")
        self.assertShows("(generator-done? g)", "#t")

    def test_a_running_generator_cannot_be_closed(self):
        self.run_lisp("(define g '()) (set! g (generator (generator-close! g)))")
        self.assertLispError("(generator-next g)", "generator-close!: the generator is running")

    def test_a_database_is_closed_at_the_end_or_by_close(self):
        self.run_lisp("""
            (define database '())
            (define-generator (rows path)
              (with-sqlite (db path) (set! database db) (dolist (n '(1 2 3)) (yield n))))
            (define (open?) (if (ignore-errors (sqlite-query database "SELECT 1 AS x")) #t #f))
            (define g (rows ":memory:"))""")
        self.assertShows("(list (generator-next g) (open?))", "(1 #t)")
        self.assertShows("(begin (generator-close! g) (open?))", "#f")
        self.assertShows("(list (generator->list (rows \":memory:\")) (open?))", "((1 2 3) #f)")


class TestTracingAndDebugging(GeneratorTestCase):

    def test_verbose_shows_the_body_when_it_starts_and_keeps_its_indentation(self):
        self.run_lisp("""
            (define-generator (doubles n) (define (double x) (yield x) (* x 2)) (yield (double n)))
            (define (ask g) (list (generator-next g)))
            (define g (doubles 4))
            (verbose 2)
            (ask g)
            (ask g)
            (generator-done? g)
            (verbose 0)""")
        self.assertEqual(self.printed().splitlines(), [
            "> (ask #<generator doubles, not started>)",
            "  > (generator doubles)",
            "    > (double 4)",
            "< (ask #<generator doubles, paused after 1 value>) => (4)",
            "> (ask #<generator doubles, paused after 1 value>)",
            "    < (double 4) => 8",
            "< (ask #<generator doubles, paused after 2 values>) => (8)",
            "< (generator doubles) => ()"])

    def test_profiling_a_function_that_a_generator_is_paused_inside(self):
        self.run_lisp("""
            (define-generator (visits) (define (visit x) (yield x) (yield x) x) (visit 1) (visit 2))
            (define (use g) (generator-next g) (generator-next g) 'used)
            (profile 'visit 'use)
            (define g (visits))
            (use g)
            (use g)
            (generator->list g)
            (unprofile)""")
        self.assertEqual(lisp_core.profile_state.active, [])
        self.run_lisp("(profile 'visit 'use) (use (visits)) (define results (profile-results :sort 'name))")
        self.assertShows("(table-column results \"calls\")", "#(1 1)")

    def test_a_breakpoint_in_the_body(self):
        console = self.run_with_input("(define g (let ((x 5)) (generator (yield x) (breakpoint \"here\") (yield (+ x 1))))) "
                                      "(list (generator-next g) (generator-next g))", ["x", "(set! x 10)", "(yield 3)", "(continue)"])
        self.assertIn("here", console)
        self.assertIn("5\n", console)
        self.assertIn("can't pause here", console)          # (what is typed at a stop is evaluated by itself)
        self.assertEqual(lisp_core.to_string(self.result), "(5 11)")

    def test_break_on_error_stops_in_the_body(self):
        self.run_lisp("(break-on-error #t) (define g (generator (let ((x 7)) (yield x) (car x))))")
        self.run_lisp("(generator-next g)")
        with self.assertRaises(lisp_core.LispError):
            self.run_with_input("(generator-next g)", ["(continue)"])
        self.assertIn("--- error: car: not a pair: 7 ---", self.console.getvalue())


class TestPermutations(GeneratorTestCase):
    """lib/permutations.lsp."""

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "permutations.lsp")')

    def test_the_same_as_pythons_in_the_same_order(self):
        for n_items in range(7):
            items = list(range(n_items))
            expected = ["(%s)" % " ".join(str(item) for item in order) for order in itertools.permutations(items)]
            self.assertEqual(len(expected), math.factorial(n_items))
            self.assertShows("(generator->list (permutations '(%s)))" % " ".join(str(item) for item in items),
                             "(%s)" % " ".join(expected))

    def test_elements_of_any_kind(self):
        self.assertAll([
            ("(generator->list (permutations '(#f ())))", "((#f ()) (() #f))"),
            ("(generator->list (permutations '((1 2) (3))))", "(((1 2) (3)) ((3) (1 2)))"),
            ("(generator->list (permutations '(a a)))", "((a a) (a a))"),           # (equal elements count as different ones)
        ])

    def test_only_those_that_are_asked_for_are_made(self):
        # (all of the permutations of 100 elements would never be done)
        self.run_lisp("(define orders (permutations (loop for i from 1 to 100 collect i)))")
        self.assertShows("(list-tail (generator-next orders) 97)", "(98 99 100)")
        self.assertShows("(list-tail (generator-next orders) 97)", "(98 100 99)")
        self.assertShows("(list-tail (generator-next orders) 97)", "(99 98 100)")

    def test_each_is_a_new_list_and_the_list_given_is_left_alone(self):
        self.run_lisp("""
            (define items (list 1 2 3))
            (define orders (permutations items))
            (define first-order (generator-next orders))
            (set-car! first-order 'changed)""")
        self.assertShows("(generator->list orders)", "((1 3 2) (2 1 3) (2 3 1) (3 1 2) (3 2 1))")
        self.assertShows("items", "(1 2 3)")

    def test_not_a_list(self):
        self.assertLispError("(generator-next (permutations 5))", "permutations: expected a list, not 5")

    def test_help_reads_a_library_s_generator_without_loading_the_library(self):
        env = lisp_builtins.make_global_env(output=lambda text: None)
        lisp_core.run_file(os.path.join(LIB, "autoloads.lsp"), env)
        text = lisp_help.documentation(env, "permutations")
        self.assertTrue(text.startswith("(permutations items)\n  Every permutation of the list items"), text)
        self.assertTrue(text.endswith("It is in permutations.lsp, which is loaded the first time it is called."), text)
        self.assertEqual(lisp_core.to_string(lisp_help.function_parameters(env.get("permutations"))), "(items)")


if __name__ == "__main__":
    unittest.main()
