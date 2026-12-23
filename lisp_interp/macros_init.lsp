; macros_init.lsp
; ==============
; The standard macros, written in Lisp. Every new environment loads this
; file first, before anything else (see make_global_env in lisp_builtins.py),
; so these are always available.
;
;   (let ((name value)...) body...)
;   (let* ((name value)...) body...)
;   (dolist (var list [result]) body...)
;   (while test body...)
;   (do ((var init [step])...) (end-test result...) body...)
;   (define-generator (name parameter...) body...), (generator body...), (yield-from source)
;   (assert test [message...])
;   (with-sqlite (var path) body...)
;   (with-columns (column...) table body...)
;   (dotimes (var count [result]) body...)
;   (when test body...)
;   (unless test body...)
;   (vector-update! v i op arg...), (vector-increment! v i [n])
;   (with-vector-precision mode body...)
;   (case key-expr ((key...) body...)... [(else body...)])
;   (setf place value), (incf place [n]), (decf place [n]), (push item place), (pop place)
;   (time expression)
;   (destructuring-bind pattern expression body...)
;   (lazy-load file name...)
;   (help name)
;   (save-variables path name... [:leave-out-procedures #t])
;   (pretty-print-function name), (pretty-print-macro name)
;   (defvar name [value]), (defparameter name value): special variables, which let binds for everything it calls
;   (ignore-errors form...), (handler-case expression (kind (var) body...)...)
;   Common Lisp's names, at the end: defun, funcall, mapcar, flet, labels, values, multiple-value-bind,
;   multiple-value-list, prog1, ecase, typecase, etypecase
;
; let, let*, and dolist come first, because the other macros use them.
;
; while and do turn into a small local function that calls itself to run
; the next time around the loop. The call is a tail call, and the
; evaluator runs tail calls without growing the stack, so a loop can run
; any number of times. The name of that function comes from gensym, so it
; can't clash with any name in the loop's own code.
;
; HOW THESE MACROS ARE WRITTEN: QUOTE, BACKQUOTE, COMMA, AND COMMA-AT
; ---------------------------------------------------------------------
; A macro is given the code it was called with, NOT evaluated -- as data:
; lists and symbols. It returns new code, which is then evaluated in place
; of the call. So a macro's job is to build a list that is a piece of
; program. Four pieces of syntax make that easy:
;
;   'x      QUOTE. The expression x itself, not evaluated.
;             '(+ 1 2)            ; => (+ 1 2)   a list of three things, not 3
;
;   `x      BACKQUOTE (also called quasiquote). Like quote, a template for
;           a list, except that you can mark places in it to fill in.
;           Anything not marked is copied as it is:
;             (define n 5)
;             `(+ n 1)            ; => (+ n 1)
;
;   ,expr   COMMA (unquote), inside a backquote. Evaluates expr and puts
;           its value in that place:
;             `(+ ,n 1)           ; => (+ 5 1)
;
;   ,@expr  COMMA-AT (unquote-splicing), inside a backquote. Evaluates
;           expr, which must give a list, and puts the list's ELEMENTS in
;           that place, rather than the list itself:
;             (define xs (list 1 2 3))
;             `(+ ,xs)            ; => (+ (1 2 3))
;             `(+ ,@xs)           ; => (+ 1 2 3)
;             `(list 0 ,@xs 4)    ; => (list 0 1 2 3 4)
;
; They're short for ordinary lists: 'x is (quote x), `x is (quasiquote x),
; ,x is (unquote x), and ,@x is (unquote-splicing x).
;
; A worked example: the while macro below, called as
;
;   (while (< i 3) (display i) (set! i (+ i 1)))
;
; Its parameter list is (test . body), so test is the list (< i 3), and
; body -- because of the dot -- is the list of all the remaining forms,
; ((display i) (set! i (+ i 1))). Then (gensym "while-loop") makes a new
; symbol, say %while-loop-1, for loop-name. The template
;
;   `(block nil
;      (define (,loop-name)
;        (if ,test
;            (begin ,@body (,loop-name))
;            '()))
;      (,loop-name))
;
; becomes
;
;   (block nil
;     (define (%while-loop-1)
;       (if (< i 3)
;           (begin (display i) (set! i (+ i 1)) (%while-loop-1))
;           '()))
;     (%while-loop-1))
;
;   - ,test puts the test in place.
;   - ,@body puts the body forms in one after another. With ,body instead,
;     begin would get ONE form, the list ((display i) (set! i (+ i 1))),
;     which would be evaluated as a call -- a mistake.
;   - (,loop-name) is a list holding the generated symbol: a call to the
;     loop function.
;   - '() has no comma, so it's copied as it is. In the expansion it's the
;     value the loop returns when it's done.
;
; A quote followed by a comma, ',x, puts x in place and QUOTES it, so the
; expansion uses x as data instead of evaluating it. assert, below, uses
; this so that its error message can show the test's code:
;
;   (define test '(>= balance 0))
;   `(error "assert:" ,test "is false")    ; => (error "assert:" (>= balance 0) "is false")
;   `(error "assert:" ',test "is false")   ; => (error "assert:" (quote (>= balance 0)) "is false")
;
; With ,test the expansion would evaluate (>= balance 0) and show #f; with
; ',test it shows (>= balance 0).
;
; A macro's code runs at two different times. The code OUTSIDE the
; backquote -- like (gensym "while-loop"), or do's checks of its variable
; list -- runs once, when the macro builds the expansion. The code IN the
; backquote is what runs afterwards, each time the expansion is evaluated.
;
; To see what a macro call becomes, without running it:
;   (macroexpand-1 '(while (< i 3) (display i)))
;   (print-macroexpansion '(assert (>= balance 0)))    ; spread over several lines
; For more, see "Macros" in lisp_interpreter_reference.md, including why
; a macro should name its own variables with gensym ("What goes wrong
; without gensym").

; (let ((name value)...) body...)
; Evaluates each value, then evaluates the body forms in a new scope, with
; each name bound to its value, and returns the last one's value. All the
; values are evaluated before any name is bound, so a value can't use a name
; from the same let (let* can).
;
;   (let ((x 2) (y 3))
;     (* x y))                   ; => 6
;
; expands to a call of a procedure whose parameters are the names:
;
;   ((%scope-lambda (x y) (* x y)) 2 3)
;
; %scope-lambda is lambda, except that the procedure it makes is marked as a
; scope rather than a function, so stack traces and (verbose) leave it out.
(define (let--check-binding binding who)
  "Signal an error unless binding has the form (name value). (Whether name
can be a name is checked by %scope-lambda, as for any procedure.)"
  (if (not (and (pair? binding)
                (pair? (cdr binding))
                (null? (cddr binding))))
      (error who "each binding must be (name value), not" binding)
      '()))

(define (let--check-bindings bindings who)
  "Signal an error unless bindings is a list of (name value)."
  (if (not (list? bindings))
      (error who "expected a list of bindings, ((name value)...), not" bindings)
      (for-each (lambda (binding) (let--check-binding binding who)) bindings)))

; (let name ((variable value)...) body...)
; A named let: a loop, or any recursion. It makes a procedure called `name`
; whose parameters are the variables, calls it with the values, and returns
; what it returns. Inside the body, calling (name new-value...) goes around
; again with the variables given new values, and a call in tail position
; (the last thing the body does) is a loop that doesn't grow the stack.
;
;   (let count ((i 0) (total 0))
;     (if (< i 5)
;         (count (+ i 1) (+ total i))     ; around again
;         total))                         ; => 10
;
; expands to a call of the procedure, which is made in a scope of its own, so
; that the values are evaluated outside it, where `name` isn't yet anything:
;
;   (((%scope-lambda ()
;       (define count (lambda (i total) ...))
;       count))
;    0 0)
(defmacro let (first . rest)
  (cond ((symbol? first)
         (let ((bindings (if (pair? rest) (car rest) '()))
               (body (if (pair? rest) (cdr rest) '())))
           (let--check-bindings bindings "let:")
           `(((%scope-lambda ()
                (define ,first (lambda ,(map car bindings) ,@body))
                ,first))
             ,@(map cadr bindings))))
        (else
         (let--check-bindings first "let:")
         (if (some (lambda (binding) (special-variable? (car binding))) first)
             (let--with-special-variables first rest)
             `((%scope-lambda ,(map car first) ,@rest)
               ,@(map cadr first))))))

; A let that binds a special variable (one made by defvar or defparameter)
; gives it the new value for as long as the body runs -- in every function the
; body calls, too -- and then puts the old value back, even if the body ends
; with an error or a throw:
;
;   (defvar *rate* 0.05)
;   (define (discount amount) (/ amount (+ 1 *rate*)))
;   (let ((*rate* 0.25)) (discount 125))      ; => 100.0
;   *rate*                                    ; => 0.05
;
; The values are worked out first, all of them, as in any let. Each special
; variable's value goes into a new name (from gensym) for the moment, so that
; the let can be:
;
;   ((%scope-lambda (new-rate)
;      ((%scope-lambda (old-rate)
;         (set! *rate* new-rate)
;         (unwind-protect (begin body...)
;           (set! *rate* old-rate)))
;       *rate*))
;    0.25)
;
; (Other names in the same let are bound in the ordinary way.)
(define (let--with-special-variables bindings body)
  (let ((parameters (map (lambda (binding)
                           (if (special-variable? (car binding)) (gensym) (car binding)))
                         bindings)))
    (let ((specials '())
          (new-values '()))
      (for-each (lambda (binding parameter)
                  (if (special-variable? (car binding))
                      (begin (set! specials (cons (car binding) specials))
                             (set! new-values (cons parameter new-values)))
                      '()))
                bindings parameters)
      (let ((old-values (map (lambda (name) (gensym)) specials)))
        `((%scope-lambda ,parameters
            ((%scope-lambda ,old-values
               ,@(map (lambda (name value) `(set! ,name ,value)) specials new-values)
               (unwind-protect (begin ,@body)
                 ,@(map (lambda (name value) `(set! ,name ,value)) specials old-values)))
             ,@specials))
          ,@(map cadr bindings))))))

; (defvar name [value [documentation]]), (defparameter name value [documentation])
; Make name a special variable: a setting that let can change for a while, for
; every function that runs inside the let (see let, above). By custom its name
; begins and ends with *. defvar sets the value only if name has none yet, so
; loading a file again keeps what you had set; defparameter always sets it.
; Both return the name.
;
; Only a let that is read after the defvar treats the name as special, so
; define a special variable before the functions that bind it with let. A
; function's parameter with the name of a special variable is an ordinary
; parameter, seen only inside that function.
(defmacro defvar (name . rest)
  `(begin
     (%declare-special! ',name)
     ,(if (pair? rest)
          `(if (%globally-bound? ',name) '() (define ,name ,(car rest)))
          ''())
     ',name))

(defmacro defparameter (name value . documentation)
  `(begin
     (%declare-special! ',name)
     (define ,name ,value)
     ',name))

; (let* ((name value)...) body...)
; Like let, but binds the names one at a time, so each value can use the
; names before it.
;
;   (let* ((x 2)
;          (y (* x 10)))
;     (+ x y))                   ; => 22
;
; expands to one let inside another:
;
;   (let ((x 2))
;     (let* ((y (* x 10)))
;       (+ x y)))
(defmacro let* (bindings . body)
  (let--check-bindings bindings "let*:")
  (if (or (null? bindings) (null? (cdr bindings)))
      `(let ,bindings ,@body)
      `(let (,(car bindings))
         (let* ,(cdr bindings) ,@body))))

; (return [value]) inside dolist, dotimes, do, while, or loop
; Leaves the loop at once, and makes it return value ('() if there's none).
; As in Common Lisp, each of these loops is a block called nil, and
; (return value) means (return-from nil value): see "block, return-from" in
; lisp_interpreter_reference.md. The return macro, and loop, are in loop.lsp.

; (dolist (var list [result]) body...)
; Evaluates the body forms once for each element of list (a list, a vector, or
; a generator), with var bound to that element, then returns the value of result
; ('() if there's none; var is '() while it's evaluated). (return value)
; leaves it early.
;
;   (define total 0)
;   (dolist (x '(1 2 3) total)
;     (set! total (+ total x)))  ; => 6
;
; expands to a local function that calls itself for the rest of the list:
;
;   (block nil
;     (define %dolist-items-3 '(1 2 3))
;     (define (%dolist-loop-1 %dolist-remaining-2)
;       (if (null? %dolist-remaining-2)
;           (let ((x '())) total)
;           (let ((x (car %dolist-remaining-2)))
;             (set! total (+ total x))
;             (%dolist-loop-1 (%rest-of-items %dolist-remaining-2)))))
;     (%dolist-loop-1 (cond ((list? %dolist-items-3) %dolist-items-3)
;                           ((vector? %dolist-items-3) (vector->list %dolist-items-3))
;                           ((generator? %dolist-items-3) (%rest-of-items (cons '() %dolist-items-3)))
;                           (else (error "dolist: expected a list, a vector, or a generator, not"
;                                        %dolist-items-3)))))
;
; (%rest-of-items pair) is (cdr pair), except when that is a generator: then it
; asks the generator for its next value, and gives a pair of the value and the
; generator, or '() if there are no more. So the loop goes through a generator
; as if it were a list, and asks for each value only when it is ready for it.
(defmacro dolist (spec . body)
  (if (not (and (pair? spec)
                (list? spec)
                (or (= (length spec) 2) (= (length spec) 3))))
      (error "dolist: expected (dolist (var list [result]) body...), not" spec)
      '())
  (let ((var (car spec))
        (list-expr (cadr spec))
        (result-expr (if (= (length spec) 3) (caddr spec) ''()))
        (loop-name (gensym "dolist-loop"))
        (remaining (gensym "dolist-remaining"))
        (items (gensym "dolist-items")))
    `(block nil
       (define ,items ,list-expr)
       (define (,loop-name ,remaining)
         (if (null? ,remaining)
             (let ((,var '())) ,result-expr)
             (let ((,var (car ,remaining)))
               ,@body
               (,loop-name (%rest-of-items ,remaining)))))
       (,loop-name (cond ((list? ,items) ,items)
                         ((vector? ,items) (vector->list ,items))
                         ((generator? ,items) (%rest-of-items (cons '() ,items)))
                         (else (error "dolist: expected a list, a vector, or a generator, not" ,items)))))))

; (dotimes (var count [result]) body...)
; Evaluates the body forms count times, with var bound to 0, 1, ..., count - 1,
; then returns the value of result ('() if there's none; var is count while
; it's evaluated). (return value) leaves it early.
;
;   (define total 0)
;   (dotimes (i 4 total)
;     (set! total (+ total i)))  ; => 6  (0 + 1 + 2 + 3)
;
; expands to a local function that calls itself with the next number:
;
;   (block nil
;     (define %dotimes-count-2 4)
;     (define (%dotimes-loop-1 i)
;       (if (< i %dotimes-count-2)
;           (begin (set! total (+ total i)) (%dotimes-loop-1 (+ i 1)))
;           total))
;     (%dotimes-loop-1 0))
(defmacro dotimes (spec . body)
  (if (not (and (list? spec)
                (or (= (length spec) 2) (= (length spec) 3))
                (symbol? (car spec))))
      (error "dotimes: expected (dotimes (var count [result]) body...), not" spec)
      '())
  (let ((var (car spec))
        (result-expr (if (= (length spec) 3) (caddr spec) ''()))
        (loop-name (gensym "dotimes-loop"))
        (count (gensym "dotimes-count")))
    `(block nil
       (define ,count ,(cadr spec))
       (define (,loop-name ,var)
         (if (< ,var ,count)
             (begin ,@body (,loop-name (+ ,var 1)))
             ,result-expr))
       (,loop-name 0))))

; (while test body...)
; Evaluates test; if it's true, evaluates the body forms and starts again.
; Stops the first time test is false, and returns '() -- or, if the body does
; (return value), stops there and returns value.
;
;   (define i 0)
;   (while (< i 3)
;     (display i)
;     (set! i (+ i 1)))          ; prints 012
;
; expands to
;
;   (block nil
;     (define (%while-loop-1)
;       (if (< i 3)
;           (begin (display i) (set! i (+ i 1)) (%while-loop-1))
;           '()))
;     (%while-loop-1))
(define (while--code opening test body)
  "The code of a while loop. opening is how it starts: (block nil), or (let ()) for one that return doesn't leave."
  (let ((loop-name (gensym "while-loop")))
    `(,@opening
       (define (,loop-name)
         (if ,test
             (begin ,@body (,loop-name))
             '()))
       (,loop-name))))

(defmacro while (test . body)
  (while--code '(block nil) test body))

; while--without-block is a while that return doesn't leave. loop (loop.lsp) is
; made of one, because a return in a loop's clauses must leave the whole loop,
; which is a block itself.
(defmacro while--without-block (test . body)
  (while--code '(let ()) test body))

; (do ((var init [step])...) (end-test result...) body...)
; Common Lisp's do loop. Binds each var to its init, then repeats:
;   1. if end-test is true, evaluate the result forms and return the last
;      one's value ('() if there are none);
;   2. otherwise evaluate the body forms, then give each var the value of
;      its step (a var with no step keeps its value), and go back to 1.
; All the steps are computed before any var changes, so each step sees the
; values from the time around the loop just finished. (return value) in the
; body leaves the loop at once.
;
;   (do ((i 0 (+ i 1))
;        (total 0 (+ total i)))
;       ((= i 5) total))         ; => 10  (0 + 1 + 2 + 3 + 4)
;
; expands to
;
;   (block nil
;     (define (%do-loop-2 i total)
;       (if (= i 5)
;           (begin total)
;           (begin (%do-loop-2 (+ i 1) (+ total i)))))
;     (%do-loop-2 0 0))
;
; Passing the new values as arguments to the loop function is what makes
; the steps all use the old values.
(define (do--check-var-spec spec)
  "Signal an error unless spec has the form (var init) or (var init step)."
  (if (not (and (pair? spec)
                (symbol? (car spec))
                (or (= (length spec) 2) (= (length spec) 3))))
      (error "do: each variable must be written (var init) or (var init step), not" spec)
      '()))

(defmacro do (var-specs end-clause . body)
  (dolist (spec var-specs) (do--check-var-spec spec))
  (if (not (pair? end-clause))
      (error "do: the second part must be (end-test result...), not" end-clause)
      '())
  (let* ((loop-name (gensym "do-loop"))
         (vars (map car var-specs))
         (inits (map (lambda (spec) (list-ref spec 1)) var-specs))
         (steps (map (lambda (spec) (if (= (length spec) 3) (list-ref spec 2) (car spec)))
                     var-specs))
         (end-test (car end-clause))
         (results (cdr end-clause))
         (result-form (if (null? results) ''() (cons 'begin results))))
    `(block nil
       (define (,loop-name ,@vars)
         (if ,end-test
             ,result-form
             (begin ,@body (,loop-name ,@steps))))
       (,loop-name ,@inits))))

; (define-generator (name parameter...) [documentation] body...)
; (generator body...)
; (yield-from source)
; A generator gives values one at a time, and works each one out only when it
; is asked for (Python has them too). In its body, (yield value) gives a value
; and pauses the body there, with its variables as they are, until the next
; value is asked for. define-generator makes a function that returns a new
; generator each time it is called; generator makes one on the spot.
;
;   (define-generator (count-from n)
;     (while #t
;       (yield n)
;       (incf n)))
;   (generator->list (count-from 5) 3)         ; => (5 6 7)
;
; expands to
;
;   (define (count-from n)
;     (%make-generator 'count-from
;                      (lambda (yield)
;                        (while #t
;                          (yield n)
;                          (incf n)))))
;
; So yield is the parameter of the function that the body becomes: it means
; something only in the body, and everywhere else a variable can be called
; yield, as the yield of a bond is in the libraries. What it is called with, and how that pauses
; the body, is in "Generators" in lisp_core.py: a macro can't do that part by
; itself, because the body can be in the middle of any number of loops and
; calls when it pauses.
;
; (return-from name) in the body of define-generator ends the generator:
; %function-body puts the body in a block with its name, as define does.
(define (define-generator--parameter-name parameter)
  "The name of one parameter, written x, or (x default) after &optional or &key."
  (if (pair? parameter) (car parameter) parameter))

(define (define-generator--check name-and-parameters)
  "Signal an error unless the first part of a define-generator is (name parameter...), with no parameter called yield."
  (if (not (and (pair? name-and-parameters) (symbol? (car name-and-parameters))))
      (error "define-generator: expected (define-generator (name parameter...) body...), not" name-and-parameters)
      '())
  (do ((parameters (cdr name-and-parameters) (cdr parameters)))
      ((not (pair? parameters)) '())
    (if (eq? (define-generator--parameter-name (car parameters)) 'yield)
        (error "define-generator: a parameter of" (car name-and-parameters)
               "can't be called yield, which is what gives a value in its body -- choose another name")
        '())))

(defmacro define-generator (name-and-parameters . body)
  (define-generator--check name-and-parameters)
  (let* ((name (car name-and-parameters))
         (documented? (and (pair? body) (string? (car body)) (pair? (cdr body))))
         (documentation (if documented? (list (car body)) '()))
         (forms (if documented? (cdr body) body)))
    `(define ,name-and-parameters
       ,@documentation
       (%make-generator ',name (lambda (yield) ,@(%function-body name forms))))))

(defmacro generator body
  `(%make-generator '() (lambda (yield) ,@body)))

; (yield-from source) yields each element of source: a list, a vector, or
; another generator.
(defmacro yield-from (source)
  (let ((item (gensym "item")))
    `(dolist (,item ,source) (yield ,item))))

; (assert test [message...])
; Does nothing if test is true. If it's false, stops with an error naming
; the test -- and, if given, the message, which is any number of values,
; displayed with spaces between them (as `error` does). Returns '().
;
;   (define balance -5)
;   (assert (>= balance 0))
;   ; error: assert: (>= balance 0) is false
;   (assert (>= balance 0) "balance went negative:" balance)
;   ; error: assert: (>= balance 0) is false: balance went negative: -5
;
; It's a macro, not a function, so that it can put the test's source code
; (not just its value, #f) into the message. The message is evaluated only
; if the test fails.
(defmacro assert (test . message)
  (if (null? message)
      `(if ,test '() (error "assert:" ',test "is false"))
      `(if ,test '() (error "assert:" ',test "is false:" ,@message))))

; (ignore-errors form...)
; The value of the last form, or #f if any of them has an error, which is
; then forgotten. (As Common Lisp's, except that it gives #f, not '().)
;
;   (ignore-errors (string->number "12"))      ; => 12
;   (ignore-errors (car 5))                    ; => #f
(defmacro ignore-errors forms
  `(catch-error (begin ,@forms) (message) #f))

; (handler-case expression (kind (var) body...)...)
; The value of expression; or, if it has an error, the value of the body of
; the first clause whose kind is the error's (see :only in catch-error), with
; var bound to the error's message. A clause whose kind is error (or t) takes
; an error of any kind, so it goes last. An error of a kind no clause names
; goes on, as if the handler-case weren't there; so does an error in a
; clause's body. var can be left out: (kind () body...).
;
;   (handler-case (http-get-text url)
;     (network (message) (display "offline: ") (display message) #f)
;     (error (message) (error "bad page:" message)))
;
; It is one catch-error inside another, a clause to each, the first clause
; innermost; each one's handler only says which clause caught the error, and
; with what message, so that the body of a clause runs outside them all:
;
;   (let ((caught (catch-error
;                   (catch-error (list 'value (http-get-text url))
;                                (message) :only (network) (list 0 message))
;                   (message) (list 1 message))))
;     (cond ((eq? (car caught) 'value) (cadr caught))
;           ((= (car caught) 0) (let ((message (cadr caught))) ...the first clause's body...))
;           ((= (car caught) 1) ...))
(define (handler-case--check-clause clause)
  (if (not (and (list? clause) (>= (length clause) 2) (symbol? (car clause)) (list? (cadr clause))
                (<= (length (cadr clause)) 1)))
      (error "handler-case: each clause must be (kind (var) body...) or (kind () body...), not" clause)
      '()))

(defmacro handler-case (expression . clauses)
  (for-each handler-case--check-clause clauses)
  (let ((caught (gensym))
        (message (gensym))
        (numbers (iota (length clauses))))
    (define (catch-for clause number inner)
      (if (or (eq? (car clause) 'error) (eq? (car clause) 't))
          `(catch-error ,inner (,message) (list ,number ,message))
          `(catch-error ,inner (,message) :only (,(car clause)) (list ,number ,message))))
    (define (body-for clause number)
      (let ((variables (cadr clause))
            (body (if (null? (cddr clause)) '('()) (cddr clause))))
        `((= (car ,caught) ,number)
          ,(if (null? variables)
               `(begin ,@body)
               `(let ((,(car variables) (cadr ,caught))) ,@body)))))
    `(let ((,caught ,(reduce (lambda (inner clause-and-number)
                               (catch-for (car clause-and-number) (cdr clause-and-number) inner))
                             (map cons clauses numbers)
                             `(list 'value ,expression))))
       (cond ((eq? (car ,caught) 'value) (cadr ,caught))
             ,@(map body-for clauses numbers)))))

; (with-sqlite (var path) body...)
; Opens the SQLite database at path (creating it if it doesn't exist),
; binds var to the connection, and evaluates the body forms, returning the
; last one's value. The connection is always closed afterwards -- even if
; the body stops with an error or a throw -- so it's never left open.
;
;   (with-sqlite (conn "loans.db")
;     (sqlite-write-table conn "pools" pools 'replace)
;     (sqlite-query conn "SELECT count(*) AS n FROM pools"))
;
; expands to
;
;   (let ((conn (sqlite-open "loans.db")))
;     (unwind-protect
;         (begin (sqlite-write-table conn "pools" pools 'replace)
;                (sqlite-query conn "SELECT count(*) AS n FROM pools"))
;       (sqlite-close conn)))
;
; Each statement is saved to the database as soon as it runs (connections
; are in SQLite's autocommit mode), so there's nothing to commit before the
; connection closes.
(defmacro with-sqlite (spec . body)
  (if (not (and (pair? spec) (symbol? (car spec)) (= (length spec) 2)))
      (error "with-sqlite: expected (with-sqlite (var path) body...), not" spec)
      '())
  (let ((var (car spec))
        (path (list-ref spec 1)))
    `(let ((,var (sqlite-open ,path)))
       (unwind-protect
           (begin ,@body)
         (sqlite-close ,var)))))

; (with-columns (column...) table body...)
; Evaluates table once, then evaluates the body forms with a variable for
; each column listed, bound to that column's vector (as table-column gives
; it), and returns the last one's value -- as Common Lisp's with-slots does
; for an object's slots. Each column is written as
;
;   name                 a variable called name, for the column of the same
;                        name (a name keeps its case: SP500 is the column
;                        "SP500")
;   (variable "column")  a variable called variable, for the column
;                        "column" -- for a column whose name would hide a
;                        function the body calls (such as date), or can't be
;                        a variable (such as "2024", or a name with spaces)
;
;   (with-columns ((day "date") close) prices
;     (vector-select close (>= day (date 2024 1 3))))
;
; expands to (with a gensym name for the table, so it's evaluated only once)
;
;   (let ((%with-columns-table-1 prices))
;     (let ((day (table-column %with-columns-table-1 "date"))
;           (close (table-column %with-columns-table-1 "close")))
;       (vector-select close (>= day (date 2024 1 3)))))
(define (with-columns--binding column table-var)
  "One entry of with-columns' column list -- name, or (variable \"column\")
-- as the let binding it becomes."
  (cond ((symbol? column)
         `(,column (table-column ,table-var ,(symbol->string column))))
        ((and (list? column)
              (= (length column) 2)
              (symbol? (car column))
              (string? (cadr column)))
         `(,(car column) (table-column ,table-var ,(cadr column))))
        (else
         (error "with-columns: each column must be a name, or (variable \"column\"), not" column))))

(defmacro with-columns (columns table . body)
  (if (not (list? columns))
      (error "with-columns: expected (with-columns (column...) table body...), not" columns)
      '())
  (let ((table-var (gensym "with-columns-table")))
    `(let ((,table-var ,table))
       (let ,(map (lambda (column) (with-columns--binding column table-var)) columns)
         ,@body))))

; (when test body...)
; If test is true, evaluates the body forms and returns the last one's
; value; otherwise returns '(). Like an if with no else, but with room for
; several forms.
;
;   (when (> balance 0)
;     (display "paying down ")
;     (set! balance (- balance payment)))
;
; expands to
;
;   (if (> balance 0)
;       (begin (display "paying down ") (set! balance (- balance payment)))
;       '())
(defmacro when (test . body)
  `(if ,test (begin ,@body) '()))

; (unless test body...)
; The opposite of when: if test is false, evaluates the body forms and
; returns the last one's value; otherwise returns '().
;
;   (unless (sqlite-connection? conn)
;     (error "not a connection:" conn))
(defmacro unless (test . body)
  `(if ,test '() (begin ,@body)))

;   (vector-update! v i op arg...)
; Replaces element i of the vector v with (op element arg...), and returns the new value of the element (as the vector holds
; it: a single-precision vector rounds it). v and i are evaluated once each,
; so (vector-update! (f) (g) + 1) calls f and g once, which writing out (vector-set! (f) (g) (+ (vector-ref (f) (g)) 1)) would
; not. op is anything that can be called, written where a function's name would be: +, max, or a (lambda ...).
;
;   (vector-update! counts bucket + 1)          ; add 1 to the element
;   (vector-update! best i max score)           ; keep the larger of the element and score
;   (vector-update! v i (lambda (x) (* x x)))   ; square it
;
; (vector-increment! v i [n]) is the commonest case: it adds n (1 unless given) to the element, as (incf (vector-ref v i) n) does.
(defmacro vector-update! (vector index op . args)
  (let ((v (gensym)) (i (gensym)) (new-value (gensym)))
    `(let ((,v ,vector) (,i ,index))
       (let ((,new-value (,op (vector-ref ,v ,i) ,@args)))
         (vector-set! ,v ,i ,new-value)
         (vector-ref ,v ,i)))))

(defmacro vector-increment! (vector index . n)
  `(vector-update! ,vector ,index + ,(if (null? n) 1 (car n))))

;   (with-vector-precision mode body...)
; Runs the body with the vectors that it makes in the precision mode, 'double or 'single (see set-vector-precision!), and puts the
; precision back afterwards, however the body ends:
;
;   (with-vector-precision 'single (load-csv "history.csv"))   ; a big table, at half the memory
(defmacro with-vector-precision (mode . body)
  (let ((before (gensym)))
    `(let ((,before (set-vector-precision! ,mode)))
       (unwind-protect (begin ,@body) (set-vector-precision! ,before)))))

; (case key-expr clause...)
; Evaluates key-expr once, finds the first clause whose keys include its
; value, and evaluates that clause's body forms, returning the last one's
; value. The keys are compared with the value as member compares them
; (with equal?), so they can be symbols, numbers, or strings. They are not
; evaluated: write them as they are, without a quote. Each clause is one of
;
;   ((key1 key2 ...) body...)   several keys
;   (key body...)               a single key
;   (else body...)              used if no other clause matches; it must be
;                               the last clause (otherwise and t work the
;                               same, as in Common Lisp; to match the symbol
;                               t itself, write ((t) body...))
;
; If nothing matches and there's no else clause, case returns '().
;
;   (define (region state)
;     (case state
;       (("CA" "OR" "WA") 'west)
;       (("NY" "NJ" "CT") 'northeast)
;       (else 'other)))
;   (region "OR")              ; => west
;
; expands to (with a gensym name for the key, so key-expr is evaluated
; only once)
;
;   (let ((%case-key-1 state))
;     (cond ((member %case-key-1 '("CA" "OR" "WA")) 'west)
;           ((member %case-key-1 '("NY" "NJ" "CT")) 'northeast)
;           (else 'other)))
(define (case--else-clause? clause)
  "Whether clause is an else clause, which can also be written otherwise or t."
  (if (member (car clause) '(else otherwise t)) #t #f))

(define (case--cond-clause key-var clause last?)
  "One case clause, as the cond clause it becomes. last? says whether it's
the last clause, the only place an else clause is allowed."
  (cond ((not (pair? clause))
         (error "case: each clause must be ((key...) body...), (key body...), or (else body...), not"
                clause))
        ((case--else-clause? clause)
         (if last?
             (cons 'else (cdr clause))
             (error "case: the" (car clause) "clause must be the last one, since it takes everything (to match the symbol"
                    (car clause) "itself, put it in a list:" (cons (list (car clause)) (cdr clause)) ")")))
        (else
         (let ((keys (if (list? (car clause)) (car clause) (list (car clause)))))
           (cons `(member ,key-var ',keys) (cdr clause))))))

(define (case--cond-clauses key-var clauses)
  "All the case clauses, as cond clauses."
  (if (null? clauses)
      '()
      (cons (case--cond-clause key-var (car clauses) (null? (cdr clauses)))
            (case--cond-clauses key-var (cdr clauses)))))

(defmacro case (key-expr . clauses)
  (let ((key-var (gensym "case-key")))
    `(let ((,key-var ,key-expr))
       (cond ,@(case--cond-clauses key-var clauses)))))

; (setf place value)
; Puts value in place, and returns it, as Common Lisp's setf does. A place
; is a variable, or what one of these reads:
;
;   (setf x 5)                         ; (set! x 5)
;   (setf (car pair) 1)                ; also cdr, first, and rest
;   (setf (nth 2 items) 'c)            ; also (list-ref items 2)
;   (setf (vector-ref v i) 0.5)
;   (setf (hash-table-ref h 'a) 1)
;   (setf (point-x p) 3)               ; a struct's slot, by its accessor
;   (setf (struct-ref p 'x) 3)
;
; A struct's slot works because defstruct makes a setter for each accessor:
; point-x-set! for point-x. So (setf (f arg...) value) is (f-set! arg...
; value) for any f that has such a setter. The parts of a place, such as the
; v and i of (vector-ref v i), are each evaluated once.
;
; (incf place [n]) and (decf place [n]) add n (1 unless given) to the number
; in a place, or take it away, and return the new value; (push item place)
; puts item on the front of the list in a place, and returns the new list;
; (pop place) takes the first item off, and returns it:
;
;   (incf count)                       ; (set! count (+ count 1))
;   (decf balance 100)
;   (incf (vector-ref counts bucket))  ; add 1 to an element
;   (define stack '())
;   (push 1 stack)                     ; stack is (1)
;   (push 2 stack)                     ; stack is (2 1)
;   (pop stack)                        ; => 2, and stack is (1)
;
; (incf (vector-ref v (next-bucket))) expands to
;
;   (let ((%place-1 v) (%place-2 (next-bucket)))
;     (begin (vector-set! %place-1 %place-2 (+ (vector-ref %place-1 %place-2) 1))
;            (vector-ref %place-1 %place-2)))
;
; so next-bucket is called once.
(define (setf--setting-form place expression written)
  "The code that puts expression's value in place, a call such as (vector-ref v i) whose arguments are
names (setf--expand has given each argument a name, so that it is evaluated once). written is the place as the
program wrote it, for an error."
  (let ((name (car place))
        (arguments (cdr place)))
    (case name
      ((car first) `(set-car! ,@arguments ,expression))
      ((cdr rest) `(set-cdr! ,@arguments ,expression))
      ((nth) `(set-car! (list-tail ,(cadr arguments) ,(car arguments)) ,expression))
      ((list-ref) `(set-car! (list-tail ,(car arguments) ,(cadr arguments)) ,expression))
      ((vector-ref) `(vector-set! ,@arguments ,expression))
      ((hash-table-ref) `(hash-table-set! ,(car arguments) ,(cadr arguments) ,expression))   ; (not the default, if given)
      ((struct-ref) `(struct-set! ,@arguments ,expression))
      (else
       (let ((setter (string->symbol (string-append (symbol->string name) "-set!"))))
         (if (procedure? (catch-error (eval setter) (message) #f))
             `(,setter ,@arguments ,expression)
             (error "setf: can't set" written "-- a place is a variable, or what car, cdr, first, rest, nth,"
                    "list-ref, vector-ref, hash-table-ref, struct-ref, or a struct's accessor reads")))))))

(define (setf--expand place who make-code)
  "The code that (make-code current set) gives, for place: current is the code that reads the place's value, and
(set expression) is the code that puts expression's value in it. Each argument of a place such as (vector-ref (f) i)
is evaluated once, first. who names the macro, for an error."
  (cond ((symbol? place)
         (make-code place (lambda (expression) `(set! ,place ,expression))))
        ((and (pair? place) (symbol? (car place)) (list? place))
         (let* ((names (map (lambda (argument) (gensym "place")) (cdr place)))
                (current (cons (car place) names)))
           `(let ,(map list names (cdr place))
              ,(make-code current (lambda (expression) (setf--setting-form current expression place))))))
        (else (error who "expected a variable, or a place such as (vector-ref v i), not" place))))

(defmacro setf (place value)
  (setf--expand place "setf:"
    (lambda (current set) `(begin ,(set value) ,current))))

; (setq variable value ...)
; Common Lisp's older way to give variables new values: (setq a 1 b 2) sets a,
; then b, and returns the last value. Each is a (setf variable value).
(defmacro setq variables-and-values
  (define (assignments remaining)
    (cond ((null? remaining) '())
          ((or (not (symbol? (car remaining))) (null? (cdr remaining)))
           (error "setq: expected (setq variable value ...), not" (cons 'setq variables-and-values)))
          (else (cons `(setf ,(car remaining) ,(cadr remaining))
                      (assignments (cddr remaining))))))
  `(begin ,@(assignments variables-and-values)))

(defmacro incf (place . n)
  (setf--expand place "incf:"
    (lambda (current set) `(begin ,(set `(+ ,current ,(if (null? n) 1 (car n)))) ,current))))

(defmacro decf (place . n)
  (setf--expand place "decf:"
    (lambda (current set) `(begin ,(set `(- ,current ,(if (null? n) 1 (car n)))) ,current))))

(defmacro push (item place)
  (let ((item-value (gensym "item")))
    `(let ((,item-value ,item))
       ,(setf--expand place "push:"
          (lambda (current set) `(begin ,(set `(cons ,item-value ,current)) ,current))))))

(defmacro pop (place)
  (let ((old-list (gensym "old-list")))
    (setf--expand place "pop:"
      (lambda (current set)
        `(let ((,old-list ,current))
           ,(set `(cdr ,old-list))
           (car ,old-list))))))

; (time expression)
; Evaluates expression, shows how long it took, and returns its value -- as
; %time does in a Python notebook.
;
;   (time (simulate-rate-paths curve model 1000))     ; shows  time: 2.481 seconds
(defmacro time (expression)
  (let ((start (gensym "time-start"))
        (value (gensym "time-value")))
    `(let* ((,start (%clock-seconds))
            (,value ,expression))
       (display (format "time: {:.3f} seconds\n" (- (%clock-seconds) ,start)))
       ,value)))

; (destructuring-bind pattern expression body...)
; Evaluates expression, which gives a list, binds the variables in pattern
; to its parts, and evaluates the body forms with them, as Common Lisp's
; destructuring-bind does. The pattern has the list's shape:
;
;   (destructuring-bind (name (low high) &optional (step 1) &key (label name))
;       '("range" (0 10) 2 :label "R")
;     (list name low high step label))           ; => ("range" 0 10 2 "R")
;
; A pattern can have, in this order:
;   variables      one for each element, or a pattern of its own, for an
;                  element that is a list: (a (b c) d)
;   &optional      then variables for elements that may be missing: x,
;                  (x default), or (x default supplied-p) -- supplied-p is
;                  bound to #t if the element is there and #f if not. The
;                  default is '() unless given, and can use the variables
;                  before it. x can be a pattern: ((low high) '(0 1)).
;   &rest x, or &body x, or a dot: (a b . x)
;                  x is bound to the rest of the list
;   &key           then keyword arguments, from :name value pairs in the
;                  rest of the list: x, (x default), or (x default
;                  supplied-p), for :x. Any other key is an error, unless
;                  &allow-other-keys comes after them.
;   &aux           then more variables, not from the list: x, or (x value)
; and it can start with &whole x, for x to be bound to the whole list.
;
; It is an error if the list has fewer elements than the variables before
; &optional, or more than the pattern has room for (and there's no &rest).
;
; It expands to a let*, with a variable for what's left of the list as it
; goes, and a check wherever the list might not fit. The example above
; becomes (with %list-1, %rest-2, ... from gensym):
;
;   (let* ((%list-1 '("range" (0 10) 2 :label "R"))
;          (%rest-2 %list-1)
;          (name (destructuring--next %rest-2 '(name (low high) ...) %list-1))
;          (%rest-2 (cdr %rest-2))
;          (%part-3 (destructuring--next %rest-2 '(name (low high) ...) %list-1))
;          (%rest-4 %part-3)
;          (low (destructuring--next %rest-4 '(low high) %part-3))
;          (%rest-4 (cdr %rest-4))
;          (high (destructuring--next %rest-4 '(low high) %part-3))
;          (%rest-4 (cdr %rest-4))
;          (%end-5 (destructuring--end %rest-4 '(low high) %part-3))
;          (%rest-2 (cdr %rest-2))
;          (%supplied-6 (pair? %rest-2))
;          (step (if %supplied-6 (car %rest-2) 1))
;          (%rest-2 (if %supplied-6 (cdr %rest-2) %rest-2))
;          (%keys-7 (destructuring--check-keys %rest-2 '(name (low high) ...) %list-1 '("label") #f))
;          (%supplied-8 (destructuring--has-key? %rest-2 "label"))
;          (label (if %supplied-8 (destructuring--key-value %rest-2 "label") name)))
;     (list name low high step label))
;
; (Let* binds a name again by making a new scope inside the last, so
; %rest-2 is a new variable each time, holding less of the list.)

(define destructuring--markers '(&optional &rest &body &key &allow-other-keys &aux &whole))

(define (destructuring--marker? x)
  "Whether x is one of the words that start a part of a pattern, such as &optional."
  (and (symbol? x) (member x destructuring--markers)))

(define (destructuring--error message shape whole)
  (error (string-append "destructuring-bind: " (to-string whole) " doesn't fit the pattern " (to-string shape)
                        ": " message)))

; What the expansion calls, as it takes the list apart:

(define (destructuring--next rest shape whole)
  "The next element of the list: the first of rest, what's left of it."
  (cond ((pair? rest) (car rest))
        ((null? rest) (destructuring--error "it has too few elements" shape whole))
        (else (destructuring--error "it isn't a list" shape whole))))

(define (destructuring--end rest shape whole)
  "Check that nothing is left of the list."
  (unless (null? rest)
    (destructuring--error (if (pair? rest) "it has too many elements" "it isn't a list") shape whole)))

(define (destructuring--key-names rest)
  "The names of the keys in rest, a list of :name value pairs: (\"x\" \"y\") for (:x 1 :y 2);
#f if rest isn't such a list."
  (cond ((null? rest) '())
        ((and (pair? rest) (keyword? (car rest)) (pair? (cdr rest)))
         (let ((more (destructuring--key-names (cddr rest))))
           (and more (cons (substring (symbol->string (car rest)) 1) more))))
        (else #f)))

(define (destructuring--check-keys rest shape whole names allow-other-keys)
  "Check that rest is a list of :name value pairs, with no name that isn't
one of names (unless allow-other-keys)."
  (let ((given (destructuring--key-names rest)))
    (unless given
      (destructuring--error "its keyword arguments must be :name value pairs" shape whole))
    (unless allow-other-keys
      (dolist (name given)
        (unless (member name names)
          (destructuring--error (string-append ":" name " isn't one of the pattern's keys") shape whole))))))

(define (destructuring--has-key? rest name)
  "Whether rest, a list of :name value pairs, has the key :name."
  (and (pair? rest)
       (or (equal? (symbol->string (car rest)) (string-append ":" name))
           (destructuring--has-key? (cddr rest) name))))

(define (destructuring--key-value rest name)
  "The value of the key :name in rest, a list of :name value pairs (the first, if it's there twice)."
  (if (equal? (symbol->string (car rest)) (string-append ":" name))
      (cadr rest)
      (destructuring--key-value (cddr rest) name)))

; What makes the expansion: each returns a list of let* bindings.

(define (destructuring--bindings pattern whole)
  "The bindings for pattern's variables, from the list in the variable whole."
  (let ((rest (gensym "rest")))
    (if (and (pair? pattern) (eq? (car pattern) '&whole))
        (begin
          (unless (pair? (cdr pattern))
            (error "destructuring-bind: expected a variable after &whole in" pattern))
          `(,@(destructuring--variable (cadr pattern) whole)
            (,rest ,whole)
            ,@(destructuring--required (cddr pattern) rest pattern whole)))
        `((,rest ,whole) ,@(destructuring--required pattern rest pattern whole)))))

(define (destructuring--variable target value)
  "The bindings for target -- a variable, or a pattern of its own -- to the value of the code value."
  (cond ((and (symbol? target) (not (keyword? target)) (not (destructuring--marker? target)))
         `((,target ,value)))
        ((pair? target)
         (let ((part (gensym "part")))
           `((,part ,value) ,@(destructuring--bindings target part))))
        (else (error "destructuring-bind: a pattern's variables must be names, not" target))))

(define (destructuring--end-check rest shape whole)
  `((,(gensym "end") (destructuring--end ,rest ',shape ,whole))))

(define (destructuring--required pattern rest shape whole)
  "The bindings for a pattern's variables before any &optional."
  (cond ((null? pattern) (destructuring--end-check rest shape whole))
        ((not (pair? pattern)) (destructuring--variable pattern rest))           ; (a b . more)
        ((eq? (car pattern) '&optional) (destructuring--optional (cdr pattern) rest shape whole))
        ((destructuring--marker? (car pattern)) (destructuring--after-optional pattern rest shape whole))
        (else `(,@(destructuring--variable (car pattern) `(destructuring--next ,rest ',shape ,whole))
                (,rest (cdr ,rest))
                ,@(destructuring--required (cdr pattern) rest shape whole)))))

(define (destructuring--optional pattern rest shape whole)
  "The bindings for the variables after &optional."
  (if (or (not (pair? pattern)) (destructuring--marker? (car pattern)))
      (destructuring--after-optional pattern rest shape whole)
      (let* ((spec (car pattern))                 ; x, or (x [default [supplied-p]]), where x can be a pattern
             (target (if (pair? spec) (car spec) spec))
             (default (if (and (pair? spec) (pair? (cdr spec))) (cadr spec) ''()))
             (supplied (if (and (pair? spec) (pair? (cdr spec)) (pair? (cddr spec))) (caddr spec) (gensym "supplied"))))
        `((,supplied (pair? ,rest))
          ,@(destructuring--variable target `(if ,supplied (car ,rest) ,default))
          (,rest (if ,supplied (cdr ,rest) ,rest))
          ,@(destructuring--optional (cdr pattern) rest shape whole)))))

(define (destructuring--after-optional pattern rest shape whole)
  "The bindings for the rest of a pattern, from &rest, &body, &key, &aux, a dot, or its end."
  (cond ((null? pattern) (destructuring--end-check rest shape whole))
        ((not (pair? pattern)) (destructuring--variable pattern rest))
        ((member (car pattern) '(&rest &body))
         (unless (pair? (cdr pattern))
           (error "destructuring-bind: expected a variable after" (car pattern) "in" shape))
         `(,@(destructuring--variable (cadr pattern) rest)
           ,@(destructuring--after-rest (cddr pattern) rest shape whole)))
        ((eq? (car pattern) '&key) (destructuring--keys (cdr pattern) rest shape whole))
        ((eq? (car pattern) '&aux)
         `(,@(destructuring--end-check rest shape whole) ,@(destructuring--aux (cdr pattern) shape)))
        (else (error "destructuring-bind:" (car pattern) "can't be there in the pattern" shape))))

(define (destructuring--after-rest pattern rest shape whole)
  "The bindings for what comes after &rest x: &key, &aux, or nothing."
  (cond ((null? pattern) '())
        ((eq? (car pattern) '&key) (destructuring--keys (cdr pattern) rest shape whole))
        ((eq? (car pattern) '&aux) (destructuring--aux (cdr pattern) shape))
        (else (error "destructuring-bind:" (car pattern) "can't be there in the pattern" shape))))

(define (destructuring--key-specs pattern)
  "The &key specs at the start of pattern: up to the next marker, or the end."
  (if (or (null? pattern) (destructuring--marker? (car pattern)))
      '()
      (cons (car pattern) (destructuring--key-specs (cdr pattern)))))

(define (destructuring--key spec rest)
  "The bindings for one &key spec: x, (x default), or (x default supplied-p)."
  (let* ((variable (if (pair? spec) (car spec) spec))
         (default (if (and (pair? spec) (pair? (cdr spec))) (cadr spec) ''()))
         (supplied (if (and (pair? spec) (pair? (cdr spec)) (pair? (cddr spec))) (caddr spec) (gensym "supplied")))
         (name (if (and (symbol? variable) (not (keyword? variable))) (symbol->string variable) #f)))
    (unless name
      (error "destructuring-bind: a key's variable must be a name, not" variable))
    `((,supplied (destructuring--has-key? ,rest ,name))
      (,variable (if ,supplied (destructuring--key-value ,rest ,name) ,default)))))

(define (destructuring--keys pattern rest shape whole)
  "The bindings for the variables after &key, then any &aux."
  (let* ((specs (destructuring--key-specs pattern))
         (after (list-tail pattern (length specs)))
         (allow-other-keys (and (pair? after) (eq? (car after) '&allow-other-keys)))
         (after (if allow-other-keys (cdr after) after))
         (names (map (lambda (spec) (symbol->string (if (pair? spec) (car spec) spec))) specs)))
    `((,(gensym "keys") (destructuring--check-keys ,rest ',shape ,whole ',names ,allow-other-keys))
      ,@(apply append (map (lambda (spec) (destructuring--key spec rest)) specs))
      ,@(cond ((null? after) '())
              ((eq? (car after) '&aux) (destructuring--aux (cdr after) shape))
              (else (error "destructuring-bind:" (car after) "can't be there in the pattern" shape))))))

(define (destructuring--aux pattern shape)
  "The bindings for the variables after &aux: x, or (x value)."
  (map (lambda (spec)
         (cond ((pair? spec) (list (car spec) (if (pair? (cdr spec)) (cadr spec) ''())))
               ((destructuring--marker? spec)
                (error "destructuring-bind:" spec "can't be there in the pattern" shape))
               (else (list spec ''()))))
       pattern))

(defmacro destructuring-bind (pattern expression . body)
  (let ((whole (gensym "list")))
    `(let* ((,whole ,expression)
            ,@(destructuring--bindings pattern whole))
       ,@body)))

; (lazy-load file name...)
; Makes each name a function that, the first time it's called, loads file,
; and then calls the function of that name that the file defined, with the
; same arguments, and returns what it does. So a library's functions can be
; called without loading it first, and it isn't loaded until one of them
; is. (Emacs Lisp calls this autoload.) It returns the names.
;
;   (lazy-load "solver.lsp" ridders nelder-mead)
;   (ridders (lambda (x) (- (* x x) 2)) 0 2)     ; loads solver.lsp, then calls ridders
;
; Each name is defined as a stand-in, a "stub", which the file's own
; definition replaces when it's loaded -- the stubs of all the names at
; once, since the file defines them all. A stub looks up its name when it
; is called. If the name is still the stub, it loads the file, and looks
; again, to find the file's function there. If the name is not the stub, the
; file has been loaded already -- by another of its stubs, called while the
; arguments of this one were worked out, as in (show-things (make-things))
; -- and loading it again would make its structs new types, so the stub
; just calls the function that is there:
;
;   (define ridders
;     (let ((%stub-1 #f))
;       (set! %stub-1 (%printed-by-name
;                       (lambda %arguments-2
;                         "Loads solver.lsp, which defines ridders, and calls it."
;                         (when (eq? ridders %stub-1)
;                           (load "solver.lsp")
;                           (when (eq? ridders %stub-1)
;                             (error "lazy-load:" "solver.lsp" "didn't define" 'ridders)))
;                         (apply ridders %arguments-2))))
;       %stub-1))
;
; A stub prints as its name, #.ridders (that is what %printed-by-name is
; for), not as its code, which uses %stub-1, a variable of its own: read
; back, #.ridders is whatever ridders is then, the stub or the file's
; function.
;
; It works for functions, and not for a file's macros or variables: a
; macro is needed before the code that uses it is evaluated, and a
; variable isn't called. lib/autoloads.lsp has the lazy-loads for the
; libraries that come with the interpreter.

(define (lazy-load--stub file name)
  "The definition of the stub for name, which loads file and calls the name's new function."
  (unless (and (symbol? name) (not (keyword? name)))
    (error "lazy-load: expected the names of functions, not" name))
  (let ((stub (gensym "stub"))
        (arguments (gensym "arguments")))
    `(define ,name
       (let ((,stub #f))
         (set! ,stub (%printed-by-name
                       (lambda ,arguments             ; every argument, as a list
                         ,(format "Loads {}, which defines {}, and calls it." file name)
                         (when (eq? ,name ,stub)      ; (if not, the file has been loaded since)
                           (load ,file)
                           (when (eq? ,name ,stub)
                             (error "lazy-load:" ,file "didn't define" ',name)))
                         (apply ,name ,arguments))))
         ,stub))))

(defmacro lazy-load (file . names)
  (when (null? names)
    (error "lazy-load: expected (lazy-load file name...), with at least one name"))
  `(begin
     ,@(map (lambda (name) (lazy-load--stub file name)) names)
     ',names))

; (define-form form-name function-name [field ...])
; Defines a function, form-name, of no arguments, that makes a form for
; calling the function function-name in a notebook: a box for each of its
; parameters, a button, and below them what it prints and then what it
; returns when the button is pressed (function-form in lib/widgets.lsp
; makes the form). A cell whose
; value is the form shows it:
;
;   (define-form tax-form nyc-income-taxes)
;   (tax-form)
;
; The kind of each box comes from the parameter: a name that ends in ? is
; a check box, and others are numbers (see "A form for a function" in
; widgets.lsp). A field, (name kind label default [options]) as
; widget-actions has them, takes the place of the box for the parameter
; of that name:
;
;   (define-form tax-form nyc-income-taxes
;     (regular-income number "Wages and interest" 200000)
;     (married? checkbox "Married, filing jointly" #t))
;
; It is a macro so that the form knows the function's name, to show above
; the boxes, and so that the function is looked up when the form is made,
; not when it is defined: it can be defined (or changed) afterward.
(defmacro define-form (form-name function-name . fields)
  (unless (and (symbol? form-name) (symbol? function-name))
    (error "define-form: expected (define-form form-name function-name [field ...]), with two names, not"
           form-name function-name))
  `(define (,form-name)
     ,(format "A form for calling {}: a box for each of its parameters, and its result when the button is pressed."
              function-name)
     (function-form ,function-name ,(symbol->string function-name) ',fields)))

; (help name)
; Shows the documentation of name: a function, a macro, a special form, or a
; variable -- how it is called, and what it does (see lisp_help.py for where
; that comes from). The name is not evaluated, so (help dolist) and
; (help 'dolist) both work, and so does (help if), whose name is not a
; variable at all. (documentation name) gives the same text as a string, and
; (apropos "text") lists the names that have text in them.

(defmacro help (name)
  (if (and (pair? name) (eq? (car name) 'quote))
      `(%show-help ',(cadr name))
      `(%show-help ',name)))

; (save-variables path name... [:leave-out-procedures #t])
; Saves each named variable's value -- numbers, strings, lists, vectors,
; tables, dates, hash tables, structs, regression models -- in the JSON
; file at path (replacing the file, if there is one), and returns their
; names. (load-variables path) defines them all again, in this session or
; a later one. With :leave-out-procedures #t, a struct's slots that hold
; procedures are left out of the file, and load-variables gives them their
; defaults. It's a macro so that it sees the variables' names, and not just
; their values:
;
;   (save-variables "work.json" loans rates :leave-out-procedures #t)
;
; expands to
;
;   (%save-variables "work.json" (list (cons 'loans loans) (cons 'rates rates))
;                    :leave-out-procedures #t)
;
; and %save-variables, in lisp_save.py, writes the file.
(define (save-variables--names arguments)
  "The names given to save-variables: its arguments up to the first keyword."
  (if (or (null? arguments) (keyword? (car arguments)))
      '()
      (cons (car arguments) (save-variables--names (cdr arguments)))))

(define (save-variables--options arguments)
  "The options given to save-variables: its arguments from the first keyword on."
  (if (or (null? arguments) (keyword? (car arguments)))
      arguments
      (save-variables--options (cdr arguments))))

(define (save-variables--pair name)
  "One of save-variables' names, as the (name . value) pair it saves."
  (unless (symbol? name)
    (error "save-variables: expected the names of variables, not" name))
  `(cons ',name ,name))

(defmacro save-variables (path . arguments)
  (let ((names (save-variables--names arguments))
        (options (save-variables--options arguments)))
    (when (null? names)
      (error "save-variables: expected (save-variables path name... [:leave-out-procedures #t]),"
             "with at least one name"))
    `(%save-variables ,path (list ,@(map save-variables--pair names)) ,@options)))

; (pretty-print-function name), (pretty-print-macro name)
; Print the definition of the procedure, or macro, called name, spread out
; one element per line (see pretty-print in lisp_interpreter_reference.md).
; They're macros so that you can write the name without a quote:
;
;   (pretty-print-function monthly-payment)
(defmacro pretty-print-function (name)
  `(pretty-print-function-named ',name ,name))

(defmacro pretty-print-macro (name)
  `(pretty-print-macro-named ',name ,name))

; ---------------------------------------------------------------------------
; Common Lisp's names
; ---------------------------------------------------------------------------
; Names that someone who knows Common Lisp reaches for first. Each is a thin
; layer over what this Lisp already has, so the two ways of writing a thing
; do the same.
;
;   (defun name (parameter...) body...)       same as (define (name parameter...) body...)
;   (progn form...)                           same as (begin form...)
;   (funcall f argument...)                   same as (f argument...)
;   (mapcar f list...)                        same as (map f list...)
;   (flet ((name (parameter...) body...)...) body...)     local functions
;   (labels ((name (parameter...) body...)...) body...)   local functions that can call each other
;   (values value...), (multiple-value-bind (name...) expression body...),
;   (multiple-value-list expression)
;   (prog1 first-form form...)
;   (ecase key-expr clause...)
;   (typecase key-expr (type body...)...), (etypecase key-expr (type body...)...)

; (defun name (parameter...) body...)
; Common Lisp's way to write (define (name parameter...) body...): the same
; parameters (&optional, &key, &rest), and a string first in the body is the
; documentation.
(defmacro defun (name parameters . body)
  (unless (symbol? name)
    (error "defun: expected (defun name (parameter...) body...), and the name must be a symbol, not" name))
  `(define (,name ,@parameters) ,@body))

; (progn form...)
; Evaluates the forms in order, and returns the last one's value.
(defmacro progn forms
  `(begin ,@forms))

(define (funcall f . arguments)
  "(funcall f argument...) -- call the function f with the arguments: Common
Lisp's way to write (f argument...), and (apply f (list argument...))."
  (apply f arguments))

(define (mapcar f . lists)
  "(mapcar f list...) -- Common Lisp's name for map: a list of f applied to the
first elements of the lists, then the second, and so on."
  (apply map f lists))

; (flet ((name (parameter...) body...)...) body...)
; (labels ((name (parameter...) body...)...) body...)
; Functions that only the body can call. labels' functions can call
; themselves and each other; flet's can't (a name in one of them means what
; it means outside the flet), which lets an flet function call the function
; outside of the same name that it stands in for.
;
;   (labels ((even-depth? (n) (if (= n 0) #t (odd-depth? (- n 1))))
;            (odd-depth? (n) (if (= n 0) #f (even-depth? (- n 1)))))
;     (even-depth? 10))                       ; => #t
;
; labels is a scope with a define for each function; flet is a let of lambdas.
; (%function-body gives a lambda what define gives a function by itself: a
; block with its name, if its body uses return-from.)
(define (flet--check-definitions definitions who)
  (unless (and (list? definitions)
               (every (lambda (definition)
                        (and (pair? definition) (symbol? (car definition))
                             (pair? (cdr definition)) (list? (cadr definition))))
                      definitions))
    (error who "expected a list of (name (parameter...) body...), not" definitions)))

(defmacro labels (definitions . body)
  (flet--check-definitions definitions "labels:")
  `((%scope-lambda ()
      ,@(map (lambda (definition)
               `(define (,(car definition) ,@(cadr definition)) ,@(cddr definition)))
             definitions)
      ,@body)))

(defmacro flet (definitions . body)
  (flet--check-definitions definitions "flet:")
  `(let ,(map (lambda (definition)
                `(,(car definition)
                  (lambda ,(cadr definition) ,@(%function-body (car definition) (cddr definition)))))
              definitions)
     ,@body))

; (values value...), (multiple-value-bind (name...) expression body...),
; (multiple-value-list expression)
; A function that gives back more than one thing, such as a bond's price and
; its duration, ends with (values price duration); the caller takes them
; apart with multiple-value-bind:
;
;   (define (price-and-duration yield) (values (* 100 (- 1 yield)) 4.5))
;   (multiple-value-bind (price duration) (price-and-duration 0.05)
;     (list price duration))                  ; => (95.0 4.5)
;
; In this Lisp the values are simply a list: (values 1 2) is (1 2), and
; (values x) is (x). (In Common Lisp, a function that receives them as one
; value gets only the first.) multiple-value-bind gives names past the end
; '() and ignores values past the last name, as Common Lisp's does; a value
; that isn't a list counts as one value. multiple-value-list gives the list.
(define (values . results)
  "(values value...) -- the values, given back together; multiple-value-bind takes them apart. (They are a list.)"
  results)

(define (multiple-value-bind--value-list results)
  (if (list? results) results (list results)))

(defmacro multiple-value-bind (names expression . body)
  (unless (and (list? names) (every symbol? names))
    (error "multiple-value-bind: expected (multiple-value-bind (name...) expression body...), not names" names))
  (let ((results (gensym "values")))
    `(let ((,results (multiple-value-bind--value-list ,expression)))
       (let ,(map (lambda (name place)
                    `(,name (if (< ,place (length ,results)) (list-ref ,results ,place) '())))
                  names (iota (length names)))
         ,@body))))

(defmacro multiple-value-list (expression)
  `(multiple-value-bind--value-list ,expression))

; (prog1 first-form form...)
; Evaluates all the forms, in order, and returns the first one's value:
;   (prog1 (car stack) (set! stack (cdr stack)))     ; the top, after popping it
(defmacro prog1 (first-form . forms)
  (let ((result (gensym "first")))
    `(let ((,result ,first-form))
       ,@forms
       ,result)))

; (ecase key-expr ((key...) body...)...)
; case, except that a key no clause has is an error (and there is no else).
(defmacro ecase (key-expr . clauses)
  (when (some case--else-clause? clauses)
    (error "ecase: an ecase has no else clause -- use case for that"))
  (let ((key-var (gensym "ecase-key")))
    `(let ((,key-var ,key-expr))
       (case ,key-var
         ,@clauses
         (else (error "ecase:" ,key-var "is none of" ',(append-map (lambda (clause)
                                                                    (if (list? (car clause)) (car clause) (list (car clause))))
                                                                  clauses)))))))

; (typecase key-expr (type body...)... [(otherwise body...)])
; (etypecase key-expr (type body...)...)
; The body of the first clause whose type key-expr's value is of (see typep:
; number, integer, string, symbol, list, vector, date, hash-table, a struct's
; type, ... or (type type...) for any of several), or '() if none is.
; etypecase makes none an error.
;
;   (typecase x
;     (number (* x 2))
;     ((string symbol) (string-append "name: " (to-string x)))
;     (otherwise 'something-else))
(define (typecase--otherwise-clause? clause)
  "Whether clause is an otherwise (or else) clause. (A t clause is an ordinary one: everything is of type t.)"
  (or (eq? (car clause) 'otherwise) (eq? (car clause) 'else)))

(define (typecase--clause key-var clause)
  (cond ((not (pair? clause))
         (error "typecase: each clause must be (type body...), not" clause))
        ((typecase--otherwise-clause? clause) (cons 'else (cdr clause)))
        (else
         (let ((types (if (list? (car clause)) (car clause) (list (car clause)))))
           (cons `(or ,@(map (lambda (type) `(typep ,key-var ',type)) types))
                 (if (null? (cdr clause)) '('()) (cdr clause)))))))

(defmacro typecase (key-expr . clauses)
  (let ((key-var (gensym "typecase-key")))
    `(let ((,key-var ,key-expr))
       (cond ,@(map (lambda (clause) (typecase--clause key-var clause)) clauses)))))

(defmacro etypecase (key-expr . clauses)
  (when (some typecase--otherwise-clause? clauses)
    (error "etypecase: an etypecase has no otherwise clause -- use typecase for that"))
  (let ((key-var (gensym "etypecase-key")))
    `(let ((,key-var ,key-expr))
       (typecase ,key-var
         ,@clauses
         (otherwise (error "etypecase:" ,key-var "is none of the types" ',(map car clauses)))))))
