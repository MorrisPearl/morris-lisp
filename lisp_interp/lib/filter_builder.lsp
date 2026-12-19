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

(require "widgets.lsp")

(define filter-builder-ordered-tests '(">" "<" "="))     ; for numbers and dates
(define filter-builder-text-tests '("=" "/="))
(define filter-builder-most-values 200)     ; a column that isn't numbers is in the menu if it has fewer distinct values

(defstruct filter-builder--clause
  column test
  value             ; what the column is compared with, as code: 500, "Banks", or (date 2024 6 30)
  shown             ; the value as the form shows it
  row)              ; the widgets that show the clause

(defstruct filter-builder--state
  table
  (clauses '())                    ; a list of filter-builder--clause, in the order they were added
  kinds                            ; a list of (column-name . kind) for the columns in the menu
  column-menu test-switch number-box value-menu clause-rows hint count name-box output)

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

(define (filter-builder--kind state column)
  "What the column holds: \"integer\", \"float\", \"date\" or \"text\"."
  (cdr (assoc column (filter-builder--state-kinds state))))

(define (filter-builder--numbers? kind)
  (if (member kind '("integer" "float")) #t #f))

(define (filter-builder--values state column)
  "The distinct values of a column of text or dates, sorted, as text: what the menu of values offers."
  (let ((values (filter (lambda (value) (not (null? value)))
                        (vector->list (vector-unique (table-column (filter-builder--state-table state) column))))))
    (if (equal? (filter-builder--kind state column) "date")
        (map date->string values)
        values)))

(define (filter-builder--statistics state column)
  "What is in a column, in words: for numbers the lowest, the quartiles, the median and the highest, in order; otherwise how many distinct values,
and for dates the first and last."
  (let ((kind (filter-builder--kind state column)))
    (if (filter-builder--numbers? kind)
        (let ((values (table-column (filter-builder--state-table state) column)))
          (catch-error (format "lowest {}; 25th percentile {}; median {}; 75th percentile {}; highest {}"
                               (filter-builder--number-text (vector-min values))
                               (filter-builder--number-text (vector-quantile values 0.25))
                               (filter-builder--number-text (vector-median values))
                               (filter-builder--number-text (vector-quantile values 0.75))
                               (filter-builder--number-text (vector-max values)))
                       (message)
            "no numbers"))
        (let ((values (filter-builder--values state column)))
          (if (equal? kind "date")
              (format "{} distinct dates, {} to {}" (length values) (car values) (car (last values)))
              (format "{} distinct values" (length values)))))))

(define (filter-builder--show-column state)
  "Fits the form to the column in the menu: the tests it can have, a box for a number or a menu of its values, and what
the column has, to help choose."
  (let* ((column (widget-get (filter-builder--state-column-menu state) "value"))
         (kind (filter-builder--kind state column))
         (switch (filter-builder--state-test-switch state))
         (tests (if (equal? kind "text") filter-builder-text-tests filter-builder-ordered-tests)))
    (unless (equal? (widget-get switch "options") tests)
      (widget-set! switch "options" tests)
      (widget-set! switch "value" (car tests)))
    (widget-visible (filter-builder--state-number-box state) (filter-builder--numbers? kind))
    (widget-visible (filter-builder--state-value-menu state) (not (filter-builder--numbers? kind)))
    (unless (filter-builder--numbers? kind)
      (widget-set! (filter-builder--state-value-menu state) "options" (filter-builder--values state column))
      (widget-set! (filter-builder--state-value-menu state) "index" 0))
    (widget-set! (filter-builder--state-hint state) "value"
                 (format "{}: {}" column (filter-builder--statistics state column)))))

(define (filter-builder--rows-passing state clauses)
  "How many rows of the table pass every one of the clauses."
  (table-row-count ((filter-builder--function-of clauses) (filter-builder--state-table state))))

(define (filter-builder--show-count state)
  "Says how many rows pass the clauses there are now."
  (widget-set! (filter-builder--state-count state) "value"
               (format "{:,} of {:,} rows pass all the clauses"
                       (filter-builder--rows-passing state (filter-builder--state-clauses state))
                       (table-row-count (filter-builder--state-table state)))))

(define (filter-builder--show-clauses state)
  "Shows a row for each clause, and the count."
  (widget-set! (filter-builder--state-clause-rows state) "children"
               (map filter-builder--clause-row (filter-builder--state-clauses state)))
  (filter-builder--show-count state))

(define (filter-builder--wrapping-row &rest widgets)
  "The widgets side by side, going on to another line if the window is too narrow for them."
  (let ((row (apply widget-row widgets)))
    (widget-set! (widget-get row "layout") "flex_flow" "row wrap")
    row))

; ---------------------------------------------------------------------------
; 3. The buttons
; ---------------------------------------------------------------------------

(define (filter-builder--button label action output &key (style ""))
  "A button as wide as its label that calls (action), with what it displays in output, in place of what was there; an
error is shown there as its message alone."
  (let ((button (widget-button label
                               (lambda ()
                                 (widget-clear output)
                                 (catch-error (action) (message)
                                   (display (format "{}\n" message))))
                               :output output :button-style style)))
    (filter-builder--keep-size button)
    button))

(define (filter-builder--keep-size widget)
  "Makes a widget as wide as what is in it, and not squeezed by the others in its row."
  (widget-set! (widget-get widget "layout") "width" "auto")
  (widget-set! (widget-get widget "layout") "flex" "0 0 auto")
  widget)

(define (filter-builder--chosen-value state kind)
  "The value in the number box or the menu of values, as (code shown): what goes in the function, and what the form says."
  (if (filter-builder--numbers? kind)
      (let* ((typed (widget-get (filter-builder--state-number-box state) "value"))
             (number (if (= typed (round typed)) (round typed) typed)))     ; 500, not 500.0
        (list number (format "{}" number)))
      (let ((chosen (widget-get (filter-builder--state-value-menu state) "value")))
        (if (equal? kind "date")
            (let ((day (string->date chosen)))
              (list (list 'date (date-year day) (date-month day) (date-day day)) chosen))
            (list chosen chosen)))))

(define (filter-builder--describe-clause state clause)
  "The widgets for a clause: a button that takes it away, what it says, and, to the right, what its column has and how
many rows pass this clause by itself."
  (define clause-width "20em")          ; so that what follows starts at the same place on every line
  (let ((remove (filter-builder--button "remove"
                                        (lambda ()
                                          (filter-builder--state-clauses-set!
                                            state (filter (lambda (other) (not (eq? other clause)))
                                                          (filter-builder--state-clauses state)))
                                          (filter-builder--show-clauses state))
                                        (filter-builder--state-output state)))
        (text (format "{} {} {}" (filter-builder--clause-column clause) (filter-builder--clause-test clause)
                      (filter-builder--clause-shown clause)))
        (about (format "{}. {:,} rows pass this one alone."
                       (filter-builder--statistics state (filter-builder--clause-column clause))
                       (filter-builder--rows-passing state (list clause)))))
    (widget-row
      remove
      (make-widget "Label" :value text :layout (make-widget "Layout" :width clause-width :flex "0 0 auto"))
      ;; An HTML widget, whose text goes on to another line, in the room that is left to the right.
      (make-widget "HTML" :value about :layout (make-widget "Layout" :flex "1 1 0%" :min_width "0")))))

(define (filter-builder--add state)
  "Adds the clause that the menus, the switch and the number box say."
  (let* ((column (widget-get (filter-builder--state-column-menu state) "value"))
         (value (filter-builder--chosen-value state (filter-builder--kind state column)))
         (clause (make-filter-builder--clause
                   :column column
                   :test (widget-get (filter-builder--state-test-switch state) "value")
                   :value (first value)
                   :shown (second value))))
    (filter-builder--clause-row-set! clause (filter-builder--describe-clause state clause))
    (filter-builder--state-clauses-set! state (append (filter-builder--state-clauses state) (list clause)))
    (filter-builder--show-clauses state)))

(define (filter-builder--name state)
  "The name in the name box, checked to be one that a function can have."
  (let ((name (string-trim (widget-get (filter-builder--state-name-box state) "value"))))
    (unless (regex-match "^[A-Za-z][-A-Za-z0-9_?!*]*$" name)
      (error (format "\"{}\" can't be a function's name: use letters, digits and hyphens, starting with a letter" name)))
    name))

(define (filter-builder--make state)
  "Defines the function, with the name in the name box, and shows its code."
  (let ((name (filter-builder--name state))
        (clauses (filter-builder--state-clauses state)))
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

(define (filter-builder table &key (name "my-filter"))
  "A form for making a function that chooses rows of the table: a menu of its columns, a switch for the test, a box for a
number (for a column of text or dates, a menu of its values), and a button that adds that clause; and a button that defines
the function, with the name in the name box (:name to begin with), as (name table), which gives the rows that pass every
clause. It is a widget: the value of a cell shows it."
  (let ((kinds (filter-builder--menu-columns table)))
    (when (null? kinds)
      (error "filter-builder: the table has no column of numbers, and no other column with few enough distinct values"))
    (let* ((output (widget-output))
           (switch-style (let ((style (make-hash-table)))
                           (hash-table-set! style "button_width" "4em")
                           style))
           (state (make-filter-builder--state
                    :table table
                    :kinds kinds
                    :column-menu (widget-dropdown (map car kinds) :description "column")
                    :test-switch (filter-builder--keep-size
                                   (make-widget "ToggleButtons" :options filter-builder-ordered-tests :value ">"
                                                :style switch-style))
                    :number-box (make-widget "FloatText" :value 0 :description "number"
                                             :layout (make-widget "Layout" :width "220px"))
                    :value-menu (make-widget "Dropdown" :description "value")    ; its values come with the column
                    :clause-rows (widget-column)
                    :hint (make-widget "Label" :value "")
                    :count (make-widget "Label" :value "")
                    :name-box (widget-text :value name :description "name")
                    :output output))
           (form (widget-column
                   (make-widget "HTML" :value "<b>A row is chosen if it passes every one of these clauses</b>")
                   (filter-builder--wrapping-row
                     (filter-builder--state-column-menu state)
                     (filter-builder--state-test-switch state)
                     (filter-builder--state-number-box state)
                     (filter-builder--state-value-menu state)
                     (filter-builder--button "Add clause" (lambda () (filter-builder--add state)) output :style "primary"))
                   (filter-builder--state-hint state)
                   (filter-builder--state-clause-rows state)
                   (filter-builder--state-count state)
                   (widget-row (filter-builder--state-name-box state)
                               (filter-builder--button "Make the function" (lambda () (filter-builder--make state)) output
                                                       :style "success"))
                   output)))
      (widget-on-change (filter-builder--state-column-menu state) "value"
                        (lambda (column) (filter-builder--show-column state)))
      (filter-builder--show-column state)
      (filter-builder--show-count state)
      (widget-set-tag! form state)
      form)))

; ---------------------------------------------------------------------------
; 5. What the form has made
; ---------------------------------------------------------------------------

(define (filter-builder--state-of builder who)
  (let ((state (widget-tag builder)))
    (unless (filter-builder--state? state)
      (error (format "{}: that is not a form that filter-builder made" who)))
    state))

(define (filter-builder-function builder)
  "The function that the form's clauses come to now: (function table) gives the rows that pass every one."
  (filter-builder--function-of
    (filter-builder--state-clauses (filter-builder--state-of builder "filter-builder-function"))))

(define (filter-builder-code builder)
  "The code of the function, as text, with the name in the form's name box."
  (let ((state (filter-builder--state-of builder "filter-builder-code")))
    (filter-builder--code (filter-builder--name state) (filter-builder--state-clauses state))))
