; application.lsp
; ===============
; What a program with a form of its own needs, besides the widgets (widgets.lsp): values that the parts of the form share,
; parts that follow those values when they change, lists of rows that the user adds to and takes from, buttons whose errors
; are one line, and a place for messages. filter_builder.lsp is an application made this way.
;
; An application holds named values. Some are what is in a widget (a field: app-field), and others are any Lisp value
; (app-set!). Anything that should follow a value watches it, so a button only has to change the value:
;
;   (define app (make-application))
;   (app-set! app 'payments '())
;
;   (app-page app
;     (widget-row (app-field app 'amount (widget-number :value 100 :description "amount"))
;                 (app-button app "Add" (lambda () (app-add! app 'payments (app-ref app 'amount)))))
;     (app-rows app 'payments
;       (lambda (payment)
;         (widget-row (app-remove-button app 'payments payment) (widget-html (format "{:,.2f}" payment)))))
;     (app-text app '(payments)
;       (lambda () (format "The total is {:,.2f}" (apply + (app-ref app 'payments))))))
;
; The value of a cell shows the page. Pressing Add adds a row, and the total follows. Nothing says "now show the rows
; again": that is what app-rows and app-text do when payments changes.
;
; An error in a button, or in something that follows a value, is shown under the page as its message alone, since the person
; who pressed the button has usually typed something that can't be used. While you write an application, make it with
; (make-application :tracebacks #t), which shows where in the program the error was.

(require "widgets.lsp")
(require "svg.lsp")

(defstruct application
  (values (make-hash-table))        ; name -> value, for the values that are not in a widget
  (fields (make-hash-table))        ; name -> widget, for those that are
  (watchers '())                    ; a list of (names . function), in the order they are called
  (messages (widget-output))        ; the place for what buttons display, and for errors
  (tracebacks #f))                  ; #t: an error says where in the program it was

; ---------------------------------------------------------------------------
; 1. Values, and what follows them
; ---------------------------------------------------------------------------

(define (app-ref app name)
  "The value called name: what is in the widget, if it is a field (app-field), or what app-set! gave it."
  (let ((fields (application-fields app))
        (values (application-values app)))
    (cond ((hash-table-has? fields name) (widget-get (hash-table-ref fields name) "value"))
          ((hash-table-has? values name) (hash-table-ref values name))
          (else (error (format "app-ref: the application has no value called {}; it has {}" name
                               (append (hash-table-keys fields) (hash-table-keys values))))))))

(define (app-set! app name value)
  "Gives the value called name a new value, and calls what watches it. For a field, this puts the value in its widget."
  (if (hash-table-has? (application-fields app) name)
      (widget-set! (app-widget app name) "value" value)         ; (the widget then says that it has changed)
      (begin
        (hash-table-set! (application-values app) name value)
        (app--changed app name))))

(define (app-add! app name item)
  "Adds the item at the end of the value called name, which is a list."
  (app-set! app name (append (app-ref app name) (list item))))

(define (app-remove! app name item)
  "Takes the item out of the value called name, which is a list: that very item (eq?), not another that looks the same. (Two equal
numbers or strings are the same item, and one of them goes.)"
  (app-set! app name (app--without item (app-ref app name) (lambda (other) other))))

(define (app--without item entries item-of)
  "The list of entries without the first one whose item, (item-of entry), is this one."
  (cond ((null? entries) '())
        ((eq? (item-of (car entries)) item) (cdr entries))
        (else (cons (car entries) (app--without item (cdr entries) item-of)))))

(define (app-watch! app names function)
  "Calls (function) now, and again each time one of the values in names, a list, changes."
  (application-watchers-set! app (append (application-watchers app) (list (cons names function))))
  (function))

(define (app--changed app name)
  "Calls the functions that watch the value called name. An error in one is shown, and the others are still called."
  (dolist (watcher (application-watchers app))
    (when (member name (car watcher))
      (app--run app (cdr watcher)))))

(define (app--run app action &optional (output (application-messages app)))
  "Calls (action). An error is shown in output as its message alone, or, if the application has :tracebacks, is left for the notebook
to show with the calls that led to it."
  (if (application-tracebacks app)
      (action)
      (catch-error (action) (message)
        (app-say app (format "{}\n" message) output))))

(define (app-say app text &optional (output (application-messages app)))
  "Shows the text in the application's place for messages (or in output, an Output widget), after what is there."
  (widget-capture output (lambda () (display text))))

; ---------------------------------------------------------------------------
; 2. Parts of the form that hold a value, or follow one
; ---------------------------------------------------------------------------

(define (app-field app name widget)
  "Makes what is in the widget the value called name, and returns the widget."
  (hash-table-set! (application-fields app) name widget)
  (widget-on-change widget "value" (lambda (value) (app--changed app name)) :output (application-messages app))
  widget)

(define (app-widget app name)
  "The widget of a field, to change something else about it, such as the options of a drop-down list."
  (or (hash-table-ref (application-fields app) name)
      (error (format "app-widget: the application has no field called {}; it has {}" name
                     (hash-table-keys (application-fields app))))))

(define (app-text app names function &key (html #f))
  "A line of text, the string that (function) returns, which is worked out again when one of the values in names changes. With
:html #t the string is HTML, and a long one goes on to another line."
  (let ((text (make-widget (if html "HTML" "Label") :value "")))
    (app-watch! app names (lambda () (widget-set! text "value" (function))))
    text))

(define (app-show-when app names shown? widget)
  "Shows the widget only while (shown?) is true, which is asked again when one of the values in names changes. Returns the widget."
  (app-watch! app names (lambda () (widget-visible widget (if (shown?) #t #f))))
  widget)

(define (app-box app names make)
  "A place on the page for widgets that are made again when one of the values in names changes: (make) returns them, a list, which is
empty for nothing. Use app-show-when instead for a widget that only comes and goes, since what is typed in it is kept."
  (let ((box (widget-column)))
    (app-watch! app names (lambda () (widget-set! box "children" (make))))
    box))

(define (app-picture app names draw on-click)
  "A picture, the SVG text that (draw) returns (see svg.lsp), which is drawn again when one of the values in names changes.
(on-click name) is called when the user clicks a part of it that has a name, its :click."
  (let ((picture (clickable-picture (svg-picture 1 1)           ; an empty one, until it is drawn below
                                    (lambda (name) (app--run app (lambda () (on-click name))))
                                    :output (application-messages app))))
    (app-watch! app names (lambda () (clickable-picture-set! picture (draw))))
    picture))

(define (app-rows app name row-of)
  "A column with a row for each item of the value called name, which is a list: (row-of item) makes the widget for an item. It is
called once for each item, when the item is added, so what the user has typed in a row stays there as others come and go."
  (let ((column (widget-column))
        (rows '()))                                             ; a list of (item . widget)
    (app-watch! app (list name)
                (lambda ()
                  (let ((old-rows rows))                        ; those not used yet: two equal numbers have a row each
                    (set! rows (map (lambda (item)
                                      (let ((old (find-if (lambda (row) (eq? (car row) item)) old-rows)))
                                        (when old (set! old-rows (app--without item old-rows car)))
                                        (or old (cons item (row-of item)))))
                                    (app-ref app name))))
                  (widget-set! column "children" (map cdr rows))))
    column))

; ---------------------------------------------------------------------------
; 3. Buttons
; ---------------------------------------------------------------------------

(define (app-button app label action &key (style "") (output (application-messages app)) (clear #t))
  "A button as wide as its label that calls (action). What the action displays, or an error's message, goes in the application's place
for messages (or in :output), in place of what was there, or after it with :clear #f. :style is as widget-button's :button-style."
  (let ((button (widget-button label
                               (lambda ()
                                 (when clear (widget-clear output))
                                 (app--run app action output))
                               :output output :button-style style)))
    (widget-natural-size button)))

(define (app-remove-button app name item &key (label "x") (tooltip "take this away"))
  "A small button for the row of an item (see app-rows), which takes the item out of the value called name."
  (let ((button (app-button app label (lambda () (app-remove! app name item)))))
    (widget-set! button "tooltip" tooltip)
    button))

(define (app-confirm-button app label question action &key (yes "Yes") (no "No") (style "danger") forget-when)
  "A button for something that can't be undone. Pressing it shows the question (a string, or a function that returns one, or #f if
there is nothing to ask this time, and (action) is then called) and two more buttons: :yes, which calls (action), and :no, which
doesn't. :forget-when is a list of names of values: when one of them changes, a question that was not answered is put away. Name what
the question is about, such as the thing chosen, so that Yes can't be pressed for another."
  (let* ((question-text (widget-html ""))
         (ask '())                                              ; the button, and the row that asks: made below
         (asking '())
         (show-asking (lambda (on)
                        (widget-visible ask (not on))
                        (widget-visible asking on))))
    (set! ask (app-button app label
                          (lambda ()
                            (let ((text (if (procedure? question) (question) question)))
                              (if text
                                  (begin (widget-set! question-text "value" text)
                                         (show-asking #t))
                                  (action))))
                          :style style))
    (set! asking (widget-row question-text
                             (app-button app yes (lambda () (show-asking #f) (action)) :style style)
                             (app-button app no (lambda () (show-asking #f)))))
    (app-watch! app forget-when (lambda () (show-asking #f)))
    (widget-row ask asking)))

; ---------------------------------------------------------------------------
; 4. The page
; ---------------------------------------------------------------------------

(define (app-page app &rest widgets)
  "The application's page, for a cell to show: the widgets, one above the other, and under them the place for messages."
  (let ((page (apply widget-column (append widgets (list (application-messages app))))))
    (widget-set-tag! page app)
    page))

(define (app-of page who)
  "The application whose page this is (see app-page). who is the name of the function that was given the page, for the error if it
isn't one."
  (let ((app (ignore-errors (widget-tag page))))
    (unless (application? app)
      (error (format "{}: expected the page of an application, not {}" who page)))
    app))
