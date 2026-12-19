; filter_builder.lsp
; ==================
; A form, in a notebook, for making a function that chooses the rows of a table. You pick a column from a menu, > or <
; (or =), and type a number, and press "Add clause", as many times as you like; a row is chosen when it passes every
; clause. "Make the function" then defines a function of a table with the name you give it, and shows its code, which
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
; Only the columns of numbers are in the menu. A missing value passes no clause.

(require "widgets.lsp")

(define filter-builder-tests '(">" "<" "="))

(defstruct filter-builder--clause
  column test number row)          ; a column's name, one of filter-builder-tests, a number, and the widgets that show it

(defstruct filter-builder--state
  table
  (clauses '())                    ; a list of filter-builder--clause, in the order they were added
  column-menu test-switch number-box clause-rows hint count name-box output)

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
        (filter-builder--clause-number clause)))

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

(define (filter-builder--show-hint state)
  "Says what numbers the column in the menu has, to help choose the number."
  (let* ((column (widget-get (filter-builder--state-column-menu state) "value"))
         (values (table-column (filter-builder--state-table state) column))
         (text (catch-error (format "{} goes from {} to {}; half are below {}" column
                                    (filter-builder--number-text (vector-min values))
                                    (filter-builder--number-text (vector-max values))
                                    (filter-builder--number-text (vector-median values)))
                            (message)
                 (format "{} has no numbers" column))))
    (widget-set! (filter-builder--state-hint state) "value" text)))

(define (filter-builder--show-count state)
  "Says how many rows pass the clauses there are now."
  (let ((table (filter-builder--state-table state))
        (function (filter-builder--function-of (filter-builder--state-clauses state))))
    (widget-set! (filter-builder--state-count state) "value"
                 (format "{:,} of {:,} rows pass" (table-row-count (function table)) (table-row-count table)))))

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

(define (filter-builder--add state)
  "Adds the clause that the menu, the switch and the number box say."
  (let* ((column (widget-get (filter-builder--state-column-menu state) "value"))
         (test (widget-get (filter-builder--state-test-switch state) "value"))
         (typed (widget-get (filter-builder--state-number-box state) "value"))
         (number (if (= typed (round typed)) (round typed) typed))     ; 500, not 500.0
         (clause (make-filter-builder--clause :column column :test test :number number))
         (remove (filter-builder--button "remove"
                                         (lambda ()
                                           (filter-builder--state-clauses-set!
                                             state (filter (lambda (other) (not (eq? other clause)))
                                                           (filter-builder--state-clauses state)))
                                           (filter-builder--show-clauses state))
                                         (filter-builder--state-output state))))
    (filter-builder--clause-row-set!
      clause (widget-row remove (make-widget "Label" :value (format "{} {} {}" column test number))))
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

(define (filter-builder--number-columns table)
  "The names of the table's columns of numbers."
  (let* ((profile (table-profile table))
         (kinds (table-column profile "kind"))
         (names (table-column profile "column")))
    (loop for row from 0 below (vector-length names)
          when (member (vector-ref kinds row) '("integer" "float"))
          collect (vector-ref names row))))

(define (filter-builder table &key (name "my-filter"))
  "A form for making a function that chooses rows of the table: a menu of its columns of numbers, a switch for > < or =,
a box for a number, and a button that adds that clause; and a button that defines the function, with the name in the
name box (:name to begin with), as (name table), which gives the rows that pass every clause. It is a widget: the value
of a cell shows it."
  (let ((columns (filter-builder--number-columns table)))
    (when (null? columns)
      (error "filter-builder: the table has no columns of numbers"))
    (let* ((output (widget-output))
           (switch-style (let ((style (make-hash-table)))
                           (hash-table-set! style "button_width" "4em")
                           style))
           (state (make-filter-builder--state
                    :table table
                    :column-menu (widget-dropdown columns :description "column")
                    :test-switch (filter-builder--keep-size
                                   (make-widget "ToggleButtons" :options filter-builder-tests :value ">" :style switch-style))
                    :number-box (make-widget "FloatText" :value 0 :description "number" :layout (make-widget "Layout" :width "220px"))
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
                     (filter-builder--button "Add clause" (lambda () (filter-builder--add state)) output :style "primary"))
                   (filter-builder--state-hint state)
                   (filter-builder--state-clause-rows state)
                   (filter-builder--state-count state)
                   (widget-row (filter-builder--state-name-box state)
                               (filter-builder--button "Make the function" (lambda () (filter-builder--make state)) output
                                                       :style "success"))
                   output)))
      (widget-on-change (filter-builder--state-column-menu state) "value"
                        (lambda (column) (filter-builder--show-hint state)))
      (filter-builder--show-hint state)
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
