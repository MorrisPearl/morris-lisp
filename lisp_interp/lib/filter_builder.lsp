; filter_builder.lsp
; ==================
; A form, in a notebook, for making a function that chooses the rows of a table. You pick a column from a menu, > or <
; (or =), and type a number, and press "Add clause", as many times as you like; a row is chosen when it passes every
; clause. For a column of text, such as the industry, the switch is = or /= (not equal), and in place of the box for a
; number is a menu of the values the column has. "Make the function" then defines a function of a table with the name you give it, and shows its code, which
; is what you would have written by hand:
;
;   (define (good-and-cheap table)
;     (table-filter table
;       (vector-and
;         (vector> (table-column table "market cap ($M)") 500)
;         (vector> (table-column table "value rank") 80))))
;
; Usage, in a notebook:
;   (define builder (filter-builder stocks :name "good-and-cheap"))
;   builder                                       ; the form: the value of a cell shows it
;   (display-table (good-and-cheap stocks))       ; in a later cell, after "Make the function"
;   (filter-builder-function builder)             ; the function the clauses come to, without giving it a name
;   (filter-builder-code builder)                 ; its code, as text
;
; The menu has the columns of numbers, and the columns of text or dates with fewer than 200 distinct values. A missing
; value passes no clause, except /=.

(require "application.lsp")

(define filter-builder-ordered-tests '(">" "<" "="))     ; for numbers and dates
(define filter-builder-text-tests '("=" "/="))
(define filter-builder-most-values 200)     ; a column that isn't numbers is in the menu if it has fewer distinct values

(defstruct filter-builder--clause
  column test
  value             ; what the column is compared with, as code: 500, "Banks", or (date 2024 6 30)
  shown)            ; the value as the form shows it

; The form is an application (see application.lsp). Its values are the table, kinds (a list of (column-name . kind) for the columns
; in the menu), and clauses (a list of filter-builder--clause, in the order they were added); and its fields are column, test,
; number, value (the menu of a column's values) and name.

; ---------------------------------------------------------------------------
; 1. From the clauses to the function
; ---------------------------------------------------------------------------

(define (filter-builder--test-function test)
  "The name of the vector comparison for a test: \">\" is vector>."
  (string->symbol (string-append "vector" test)))

(define (filter-builder--comparison clause)
  "A clause as code: (vector> (table-column table \"value rank\") 80)."
  (list (filter-builder--test-function (filter-builder--clause-test clause))
        (list 'table-column 'table (filter-builder--clause-column clause))
        (filter-builder--clause-value clause)))

(define (filter-builder--body clauses)
  "The body of the function: the rows of table that pass every clause (all of them, if there are no clauses)."
  (if (null? clauses)
      'table
      (list 'table-filter 'table (cons 'vector-and (map filter-builder--comparison clauses)))))

(define (filter-builder--function-of clauses)
  (eval (list 'lambda (list 'table) (filter-builder--body clauses))))

(define (filter-builder--code name clauses)
  "The definition of the function, as text laid out to be read, and to be pasted into a cell."
  (if (null? clauses)
      (format "(define ({} table)\n  table)" name)
      (format "(define ({} table)\n  (table-filter table\n    (vector-and\n      {})))"
              name
              (string-join (map (lambda (clause) (write-to-string (filter-builder--comparison clause))) clauses)
                           "\n      "))))

; ---------------------------------------------------------------------------
; 2. What the form says about what is chosen
; ---------------------------------------------------------------------------

(define (filter-builder--number-text x)
  "A number for a person to read: large ones with commas and no decimals."
  (define large 1000)
  (if (>= (abs x) large)
      (format "{:,.0f}" x)
      (format "{:.4g}" x)))

(define (filter-builder--kind app column)
  "What the column holds: \"integer\", \"float\", \"date\" or \"text\"."
  (cdr (assoc column (app-ref app 'kinds))))

(define (filter-builder--numbers? kind)
  (if (member kind '("integer" "float")) #t #f))

(define (filter-builder--chosen-numbers? app)
  "Whether the column in the menu is one of numbers."
  (filter-builder--numbers? (filter-builder--kind app (app-ref app 'column))))

(define (filter-builder--values app column)
  "The distinct values of a column of text or dates, sorted, as text: what the menu of values offers."
  (let ((values (filter (lambda (value) (not (null? value)))
                        (vector->list (vector-unique (table-column (app-ref app 'table) column))))))
    (if (equal? (filter-builder--kind app column) "date")
        (map date->string values)
        values)))

(define (filter-builder--statistics app column)
  "What is in a column, in words: for numbers the lowest, the quartiles, the median and the highest, in order; otherwise how many distinct values,
and for dates the first and last."
  (let ((kind (filter-builder--kind app column)))
    (if (filter-builder--numbers? kind)
        (let ((values (table-column (app-ref app 'table) column)))
          (catch-error (format "lowest {}; 25th percentile {}; median {}; 75th percentile {}; highest {}"
                               (filter-builder--number-text (vector-min values))
                               (filter-builder--number-text (vector-quantile values 0.25))
                               (filter-builder--number-text (vector-median values))
                               (filter-builder--number-text (vector-quantile values 0.75))
                               (filter-builder--number-text (vector-max values)))
                       (message)
            "no numbers"))
        (let ((values (filter-builder--values app column)))
          (if (equal? kind "date")
              (format "{} distinct dates, {} to {}" (length values) (car values) (car (last values)))
              (format "{} distinct values" (length values)))))))

(define (filter-builder--offer-choices app)
  "Offers the tests that the column in the menu can have and, if it isn't one of numbers, its values."
  (let* ((column (app-ref app 'column))
         (tests (if (equal? (filter-builder--kind app column) "text") filter-builder-text-tests filter-builder-ordered-tests)))
    (unless (equal? (widget-get (app-widget app 'test) "options") tests)
      (widget-set! (app-widget app 'test) "options" tests)
      (app-set! app 'test (car tests)))
    (unless (filter-builder--chosen-numbers? app)
      (widget-set! (app-widget app 'value) "options" (filter-builder--values app column))
      (widget-set! (app-widget app 'value) "index" 0))))

(define (filter-builder--rows-passing app clauses)
  "How many rows of the table pass every one of the clauses."
  (table-row-count ((filter-builder--function-of clauses) (app-ref app 'table))))

(define (filter-builder--clause-row app clause)
  "The line for a clause: a button that takes it away, what it says, and, to the right, what its column has and how many rows
pass this clause by itself."
  (define clause-width "20em")          ; so that what follows starts at the same place on every line
  (let* ((column (filter-builder--clause-column clause))
         (text (format "{} {} {}" column (filter-builder--clause-test clause) (filter-builder--clause-shown clause)))
         (about (format "{}. {:,} rows pass this one alone." (filter-builder--statistics app column)
                        (filter-builder--rows-passing app (list clause)))))
    (widget-row
      (app-remove-button app 'clauses clause :label "remove")
      (make-widget "Label" :value text :layout (make-widget "Layout" :width clause-width :flex "0 0 auto"))
      ;; An HTML widget, whose text goes on to another line, in the room that is left to the right.
      (make-widget "HTML" :value about :layout (make-widget "Layout" :flex "1 1 0%" :min_width "0")))))

; ---------------------------------------------------------------------------
; 3. What the buttons do
; ---------------------------------------------------------------------------

(define (filter-builder--chosen-value app)
  "The value in the number box or the menu of values, as (code shown): what goes in the function, and what the form says."
  (if (filter-builder--chosen-numbers? app)
      (let* ((typed (app-ref app 'number))
             (number (if (= typed (round typed)) (round typed) typed)))     ; 500, not 500.0
        (list number (format "{}" number)))
      (let ((chosen (app-ref app 'value)))
        (if (equal? (filter-builder--kind app (app-ref app 'column)) "date")
            (let ((day (string->date chosen)))
              (list (list 'date (date-year day) (date-month day) (date-day day)) chosen))
            (list chosen chosen)))))

(define (filter-builder--add app)
  "Adds the clause that the menus, the switch and the number box say."
  (destructuring-bind (value shown) (filter-builder--chosen-value app)
    (app-add! app 'clauses (make-filter-builder--clause :column (app-ref app 'column) :test (app-ref app 'test)
                                                        :value value :shown shown))))

(define (filter-builder--name app)
  "The name in the name box, checked to be one that a function can have."
  (let ((name (string-trim (app-ref app 'name))))
    (unless (regex-match "^[A-Za-z][-A-Za-z0-9_?!*]*$" name)
      (error (format "\"{}\" can't be a function's name: use letters, digits and hyphens, starting with a letter" name)))
    name))

(define (filter-builder--make app)
  "Defines the function, with the name in the name box, and shows its code."
  (let ((name (filter-builder--name app))
        (clauses (app-ref app 'clauses)))
    (when (null? clauses)
      (error "Add a clause first"))
    (eval (list 'define (string->symbol name) (list 'lambda (list 'table) (filter-builder--body clauses))))
    (display (format "Made the function {}. Call it with a table, as ({} stocks). Its code:\n\n{}\n"
                     name name (filter-builder--code name clauses)))))

; ---------------------------------------------------------------------------
; 4. The form
; ---------------------------------------------------------------------------

(define (filter-builder--menu-columns table)
  "The columns the menu offers, as a list of (name . kind), in the table's order: the columns of numbers, and those of
text or dates with fewer than filter-builder-most-values distinct values."
  (let* ((profile (table-profile table))
         (names (table-column profile "column"))
         (kinds (table-column profile "kind"))
         (distinct (table-column profile "distinct")))
    (loop for row from 0 below (vector-length names)
          when (or (filter-builder--numbers? (vector-ref kinds row))
                   (and (member (vector-ref kinds row) '("text" "date"))
                        (< 0 (vector-ref distinct row) filter-builder-most-values)))
          collect (cons (vector-ref names row) (vector-ref kinds row)))))

(define (filter-builder--test-switch)
  "The switch for the test, with narrow buttons."
  (let ((narrow (make-hash-table)))
    (hash-table-set! narrow "button_width" "4em")
    (widget-natural-size (make-widget "ToggleButtons" :options filter-builder-ordered-tests :value ">" :style narrow))))

(define (filter-builder table &key (name "my-filter"))
  "A form for making a function that chooses rows of the table: a menu of its columns, a switch for the test, a box for a
number (for a column of text or dates, a menu of its values), and a button that adds that clause; and a button that defines
the function, with the name in the name box (:name to begin with), as (name table), which gives the rows that pass every
clause. It is a widget: the value of a cell shows it."
  (let ((kinds (filter-builder--menu-columns table))
        (app (make-application)))
    (when (null? kinds)
      (error "filter-builder: the table has no column of numbers, and no other column with few enough distinct values"))
    (app-set! app 'table table)
    (app-set! app 'kinds kinds)
    (app-set! app 'clauses '())
    (let ((column-menu (app-field app 'column (widget-dropdown (map car kinds) :description "column")))
          (test-switch (app-field app 'test (filter-builder--test-switch)))
          (number-box (app-field app 'number (widget-number :value 0.0 :description "number" :width "220px")))
          (value-menu (app-field app 'value (widget-dropdown '() :description "value"))))      ; its values come with the column
      (app-watch! app '(column) (lambda () (filter-builder--offer-choices app)))
      (app-page app
        (widget-html "<b>A row is chosen if it passes every one of these clauses</b>")
        (widget-wrapping-row
          column-menu
          test-switch
          (app-show-when app '(column) (lambda () (filter-builder--chosen-numbers? app)) number-box)
          (app-show-when app '(column) (lambda () (not (filter-builder--chosen-numbers? app))) value-menu)
          (app-button app "Add clause" (lambda () (filter-builder--add app)) :style "primary"))
        (app-text app '(column)
          (lambda () (format "{}: {}" (app-ref app 'column) (filter-builder--statistics app (app-ref app 'column)))))
        (app-rows app 'clauses (lambda (clause) (filter-builder--clause-row app clause)))
        (app-text app '(clauses)
          (lambda () (format "{:,} of {:,} rows pass all the clauses"
                             (filter-builder--rows-passing app (app-ref app 'clauses)) (table-row-count table))))
        (widget-row (app-field app 'name (widget-text :value name :description "name"))
                    (app-button app "Make the function" (lambda () (filter-builder--make app)) :style "success"))))))

; ---------------------------------------------------------------------------
; 5. What the form has made
; ---------------------------------------------------------------------------

(define (filter-builder-function builder)
  "The function that the form's clauses come to now: (function table) gives the rows that pass every one."
  (filter-builder--function-of (app-ref (app-of builder "filter-builder-function") 'clauses)))

(define (filter-builder-code builder)
  "The code of the function, as text, with the name in the form's name box."
  (let ((app (app-of builder "filter-builder-code")))
    (filter-builder--code (filter-builder--name app) (app-ref app 'clauses))))
