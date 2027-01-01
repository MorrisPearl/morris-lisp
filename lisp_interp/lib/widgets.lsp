; widgets.lsp
; ===========
; The common widgets of a Jupyter notebook, one call each: a slider, a button, a drop-down list, a check box, a text box,
; a place for output, and rows and columns to lay them out in. Each is make-widget (any widget of ipywidgets can be made
; with it) with the usual choices made, and with a function to call when the user changes it, if you give one:
;
;   (define out (widget-output))
;   (display-widget
;     (widget-column
;       (widget-slider 1 30 :value 15 :description "years"
;                      :on-change (lambda (years) (widget-capture out (lambda () (display (payment years)))))
;       out))
;
; Outside a notebook they make the same widgets, but only a notebook can show one. See "Widgets" in the language manual.
; A table is edited in a grid with table-grid and grid-table, which are builtins.

(define (widget--on-change widget on-change output)
  "Calls (on-change new-value) when the widget's value changes, if there is an on-change function."
  (unless (null? on-change)
    (widget-on-change widget "value" on-change :output output))
  widget)

(define (widget-slider low high &key (value low) (step 1) (description "") on-change output (continuous-update #f))
  "A slider from low to high: whole numbers if low, high and step are, and otherwise decimals. (on-change value) is called when
it moves: when it is let go, unless :continuous-update is #t (when it is called all the while it moves)."
  (widget--on-change
    (make-widget (if (and (integer? low) (integer? high) (integer? step)) "IntSlider" "FloatSlider")
                 :min low :max high :value value :step step :description description
                 :continuous-update continuous-update)
    on-change output))

(define (widget-button description function &key output (button-style ""))
  "A button that calls (function) when it is clicked. :button-style is \"primary\", \"success\", \"info\", \"warning\", \"danger\" or \"\"."
  (let ((button (make-widget "Button" :description description :button-style button-style)))
    (widget-on-click button function :output output)
    button))

(define (widget-dropdown options &key value (description "") on-change output width)
  "A drop-down list of the options (a list of strings or numbers); :value is the one chosen to begin with (the first, if none).
:width is a width such as \"220px\"."
  (widget--on-change
    (widget--with-width
      (if (null? value)
          (make-widget "Dropdown" :options options :description description)
          (make-widget "Dropdown" :options options :value value :description description))
      width)
    on-change output))

(define (widget-checkbox &key (value #f) (description "") on-change output)
  "A check box: its value is #t when it is checked."
  (widget--on-change (make-widget "Checkbox" :value value :description description) on-change output))

(define (widget-text &key (value "") (description "") (placeholder "") on-change output width)
  "A box to type text in: (on-change text) is called when the user presses Enter, or leaves the box. :width is a width such as
\"220px\"."
  (widget--on-change
    (widget--with-width
      (make-widget "Text" :value value :description description :placeholder placeholder :continuous-update #f)
      width)
    on-change output))

(define (widget-number &key (value 0.0) (description "") on-change output width)
  "A box to type a number in: only whole numbers, if :value is one (0), and otherwise decimals (0.0, which it is if left out).
:width is a width such as \"120px\"."
  (widget--on-change
    (widget--with-width (make-widget (if (integer? value) "IntText" "FloatText") :value value :description description) width)
    on-change output))

(define (widget-html text)
  "Text to read, which can have HTML in it (<b>bold</b>). A long one goes on to another line. To change it, set its \"value\"."
  (make-widget "HTML" :value text))

(define (widget--with-width widget width)
  "Gives the widget the width, a string, unless it is the empty list. Returns the widget."
  (unless (null? width)
    (widget-set! (widget-get widget "layout") "width" width))
  widget)

(define (widget-natural-size widget)
  "Makes a widget, such as a button, as wide as what is in it: not stretched across a column, nor squeezed by the others in a row.
Returns the widget."
  ; The widget's own layout is changed, not replaced: a widget that Python lets go of is closed, and the browser, which may not
  ; have drawn this one yet, would find its layout gone, and could draw nothing that holds it ("widget model not found").
  (let ((layout (widget-get widget "layout")))
    (widget-set! layout "width" "auto")
    (widget-set! layout "flex" "0 0 auto")
    (widget-set! layout "align_self" "flex-start"))
  widget)

(define (widget-output)
  "A place on the page for what a function displays: widget-capture sends it there, and widget-clear empties it."
  (make-widget "Output"))

(define (widget-column &rest widgets)
  "The widgets one above the other."
  (make-widget "VBox" :children widgets))

(define (widget-row &rest widgets)
  "The widgets side by side."
  (make-widget "HBox" :children widgets))

(define (widget-wrapping-row &rest widgets)
  "The widgets side by side, going on to another line if the window is too narrow for them."
  (let ((row (apply widget-row widgets)))
    (widget-set! (widget-get row "layout") "flex_flow" "row wrap")
    row))

(define (widget-menu heading &rest choices)
  "A little menu: the heading, and a button for each choice, a list of its label and a function. Pressing one calls (function), and
shows under the buttons what it displays, and what it returns if that is a widget, in place of what the last one did. A function that
clickable-map calls, or a button's, can return one."
  (let* ((output (widget-output))
         (answer (widget-column))
         (button-for (lambda (choice)
                       (widget-natural-size
                         (widget-button (first choice)
                                        (lambda ()
                                          (widget-clear output)
                                          (widget-set! answer "children" '())
                                          (let ((result ((second choice))))
                                            (when (widget? result)
                                              (widget-set! answer "children" (list result)))))
                                        :output output)))))
    (widget-column (widget-html (format "<b>{}</b>" heading))
                   (apply widget-wrapping-row (map button-for choices))
                   answer
                   output)))

; ---------------------------------------------------------------------------
; Showing and hiding
; ---------------------------------------------------------------------------

(define (widget-visible widget shown)
  "Shows the widget if shown is #t, and hides it (it takes no room on the page) if #f."
  (widget-set! (widget-get widget "layout") "display" (if shown '() "none")))

; ---------------------------------------------------------------------------
; A panel of actions, to ask the user what to do and with what
; ---------------------------------------------------------------------------
;
; An action panel is a set of tabs (or an accordion), one for each thing the user might do. Each has some fields to fill in
; (a floater's cap, the bands of a PAC) and a button to press when ready. It is one widget, which goes in a column with others, and
; hides and shows like any other. What the button does is the function the panel was given: (on-go action answers), with the
; title of the tab and the answers on it, as a list of (field-name . value). What that function displays goes below the tabs.
;
; The pages are a list, each (title item ...); an item is a field, (name kind label default [options]), or a string, which is
; a line of text to explain the fields. The kinds of field:
;
;   number     a decimal number, such as 8.5
;   integer    a whole number
;   text       a line of text
;   textarea   several lines of text
;   checkbox   a box to check; its value is #t or #f
;   dropdown   a choice from the options, a list of strings or numbers
;
; A page has one button, :on-go, or several, :buttons: a list of (label . function), each function called with the title of the
; page and the answers, as :on-go is.
;
;   (define panel
;     (widget-actions
;       (list (list "Floater cap" "The most the coupon can reach."
;                   (list "cap" 'number "Cap %" 8.5)
;                   (list "index" 'dropdown "Index" "SOFR" (list "SOFR" "Term SOFR")))
;             (list "PAC bands" (list "low" 'number "Low PSA" 100) (list "high" 'number "High PSA" 300)))
;       :on-go (lambda (action answers) (display (list action answers)))))

(define (widget--style)
  "A style that lets a label be as long as it is."
  (let ((style (make-hash-table)))
    (hash-table-set! style "description_width" "initial")
    style))

(define (widget--field spec)
  "The widget for one field spec, (name kind label default [options]), as (name . widget)."
  (let* ((name (list-ref spec 0))
         (kind (list-ref spec 1))
         (label (list-ref spec 2))
         (default (list-ref spec 3))
         (options (if (> (length spec) 4) (list-ref spec 4) '())))
    (cons name
          (cond ((eq? kind 'number)   (make-widget "FloatText" :value default :description label :style (widget--style)))
                ((eq? kind 'integer)  (make-widget "IntText" :value default :description label :style (widget--style)))
                ((eq? kind 'text)     (make-widget "Text" :value default :description label :style (widget--style)))
                ((eq? kind 'textarea) (make-widget "Textarea" :value default :description label :style (widget--style) :rows 4
                                                   :layout (make-widget "Layout" :width "32em")))
                ((eq? kind 'checkbox) (make-widget "Checkbox" :value default :description label :style (widget--style)))
                ((eq? kind 'dropdown) (make-widget "Dropdown" :options options :value default :description label :style (widget--style)))
                (else (error (format "widget-actions: the field {} is of kind {}, which is not one of number, integer, text, textarea, checkbox, dropdown"
                                     name kind)))))))

(define (widget-actions--answers fields)
  "The answers on a page: a list of (field-name . value)."
  (map (lambda (field) (cons (car field) (widget-get (cdr field) "value"))) fields))

(define (widget-actions--page page buttons output)
  "One page of the panel: (title . fields), and the widget that holds it. The buttons are a list of (label . function); the last one
is the main one."
  (let* ((title (car page))
         (entries (map (lambda (item) (if (string? item)
                                          (cons #f (make-widget "HTML" :value item))
                                          (widget--field item)))
                       (cdr page)))
         (fields (filter (lambda (entry) (string? (car entry))) entries))
         (last-button (car (last buttons)))
         (made (map (lambda (button)
                      (let ((made-button (widget-button (car button)
                                                        (lambda ()
                                                          (widget-clear output)
                                                          ((cdr button) title (widget-actions--answers fields)))
                                                        :output output :button-style (if (eq? button last-button) "primary" ""))))
                        (widget-set! (widget-get made-button "layout") "width" "auto")      ; (as wide as its label)
                        made-button))
                    buttons)))
    (list (cons title fields)
          (widget-column (make-widget "VBox" :children (map cdr entries)) (make-widget "HBox" :children made))
          made)))

(define (widget-actions pages &key on-go buttons (style "tabs") (button "Go") (heading ""))
  "A panel with a page for each of the pages, as tabs (:style \"tabs\") or as an accordion (:style \"accordion\"), each with the
fields it says and a button, :button (\"Go\"). Pressing the button calls (on-go title answers). Instead of one button there can be
several, :buttons, a list of (label . function), each function called as on-go is. :heading is a line of HTML above the pages (see
widget-actions-heading)."
  (when (and (null? buttons) (not (procedure? on-go)))
    (error "widget-actions: :on-go is the function to call when a button is pressed, (lambda (action answers) ...); or :buttons, a list of (label . function)"))
  (let* ((output (widget-output))
         (heading-widget (make-widget "HTML" :value heading))
         (button-list (if (null? buttons) (list (cons button on-go)) buttons))
         (built (map (lambda (page) (widget-actions--page page button-list output)) pages))
         (container (make-widget (if (equal? style "accordion") "Accordion" "Tab")
                                 :children (map cadr built)
                                 :titles (map car pages)))
         (panel (widget-column heading-widget container output)))
    (widget-set-tag! panel (list (map car built) container heading-widget output (map caddr built)))
    panel))

(define (widget-actions--tag panel who)
  (let ((tag (widget-tag panel)))
    (when (null? tag)
      (error (format "{}: expected a panel made by widget-actions" who)))
    tag))

(define (widget-actions--fields panel title)
  "The (name . widget) fields of a page of the panel."
  (let ((page (assoc title (car (widget-actions--tag panel "widget-actions")))))
    (unless page
      (error (format "widget-actions: the panel has no page {}" title)))
    (cdr page)))

(define (widget-actions-heading panel text)
  "Changes the line of HTML above the pages: what the panel is for, such as the tranche chosen."
  (widget-set! (caddr (widget-actions--tag panel "widget-actions-heading")) "value" text))

(define (widget-actions-clear panel)
  "Empties what the buttons of the panel have displayed."
  (widget-clear (cadddr (widget-actions--tag panel "widget-actions-clear"))))

(define (widget-actions-button-label! panel number label)
  "Changes the label of a button, the first (number 0), the second, and so on, on every page: for a panel that is used for two things,
adding and changing, say."
  (dolist (buttons (list-ref (widget-actions--tag panel "widget-actions-button-label!") 4))
    (when (>= number (length buttons))
      (error (format "widget-actions-button-label!: the pages have {} buttons, so there is no button number {}" (length buttons) number)))
    (widget-set! (list-ref buttons number) "description" label)))

(define (widget-actions-set! panel title name value)
  "Puts a value in a field of a page, such as a default that depends on what was chosen."
  (let ((field (assoc name (widget-actions--fields panel title))))
    (unless field
      (error (format "widget-actions-set!: the page {} has no field {}" title name)))
    (widget-set! (cdr field) "value" value)))

(define (widget-actions-answers panel title)
  "What is in the fields of a page now, as a list of (field-name . value)."
  (widget-actions--answers (widget-actions--fields panel title)))

(define (widget-actions-select panel title)
  "Brings a page to the front."
  (let ((place (position title (map car (car (widget-actions--tag panel "widget-actions-select"))))))
    (unless place
      (error (format "widget-actions-select: the panel has no page {}" title)))
    (widget-set! (cadr (widget-actions--tag panel "widget-actions-select")) "selected_index" place)))

; ---------------------------------------------------------------------------
; A form for a function: a box for each of its parameters, a button, and its result
; ---------------------------------------------------------------------------
;
; (function-form f "name") is a form for calling the function f: a field for each of its parameters, a button, and below
; them what f returns when the button is pressed. The define-form macro (macros_init.lsp) makes a function that makes one:
;
;   (define-form tax-form nyc-income-taxes)
;   (tax-form)                                  ; in a cell: the form
;
; The fields come from f's parameters (function-parameters), each a field spec as widget-actions has them,
; (name kind label default):
;
;   a parameter whose name ends in ?            a check box, not checked
;   any other parameter with no default         a number, 0
;   an &optional or &key parameter's default    a check box (#t or #f), a whole number, a number, or a line of text, as the
;                                               default is; a default that is an expression is worked out, and if it is not
;                                               one of those (or can't be worked out), the parameter is left out, so f uses
;                                               its own default
;   an &rest parameter                          left out
;
; A field given to function-form (or define-form) takes the place of the one made for a parameter of the same name, to give
; it a label, a default, or another kind, such as a drop-down list: (married? dropdown "Filing" "single" ("single" "joint")).
;
; Below the button are two places for output. The first is for what the function prints or shows as it runs (display, print,
; display-table, a chart), and the report of an error in it. The second, under it, is for what the function returns: a table if
; it is a table, or an association list (a list of (name . value), such as nyc-income-taxes returns); otherwise as display shows
; it; and nothing if it returns '() (a function that only prints). So the result starts on a line of its own, even when what the
; function printed doesn't end with a newline.

(define (function-form--label name)
  "A parameter's name as a label: married-filing? is \"married filing?\"."
  (string-replace (symbol->string name) "-" " "))

(define (function-form--default-field name default-expression)
  "The field spec for a parameter with a default, (name kind label default); or #f if the default is not a boolean, number
or string (or is an expression that can't be worked out)."
  (let ((default (ignore-errors (eval default-expression)))
        (label (function-form--label name)))
    (cond ((boolean? default) (list name 'checkbox label default))
          ((integer? default) (list name 'integer label default))       ; a whole number stays one: a count, an index
          ((number? default) (list name 'number label default))
          ((string? default) (list name 'text label default))
          (else #f))))

(define (function-form--fields parameters)
  "The parameters of a function (as function-parameters gives them), as a list of (kind field-spec): kind is required (passed
in order), optional (passed in order, after the required ones), or key (passed as :name value)."
  (let ((kind 'required)
        (fields '()))
    (while (pair? parameters)
      (let ((parameter (car parameters)))
        (cond ((eq? parameter '&optional) (set! kind 'optional))
              ((eq? parameter '&key) (set! kind 'key))
              ((eq? parameter '&rest) (set! kind 'rest))
              ((eq? kind 'rest) #f)                                       ; an &rest parameter: left out
              ((pair? parameter)                                          ; (name default)
               (let ((field (function-form--default-field (car parameter) (cadr parameter))))
                 (when field (push (list kind field) fields))))
              ((string-ends-with? (symbol->string parameter) "?")
               (push (list kind (list parameter 'checkbox (function-form--label parameter) #f)) fields))
              (else
               (push (list kind (list parameter 'number (function-form--label parameter) 0)) fields))))
      (set! parameters (cdr parameters)))
    (reverse fields)))                                                    ; (a dotted (a . rest) leaves out rest)

(define (function-form--arguments fields widgets)
  "The arguments to call the function with, from what is in the widgets: the values of the required and optional fields in
order, and then :name value for each key field."
  (let ((in-order '())
        (keywords '()))
    (dolist (field fields)
      (let* ((name (car (cadr field)))
             (value (widget-get (cdr (assoc name widgets)) "value")))
        (if (eq? (car field) 'key)
            (set! keywords (append keywords (list (string->keyword (symbol->string name)) value)))
            (set! in-order (append in-order (list value))))))
    (append in-order keywords)))

(define (function-form--show result)
  "Shows a result: a table, or an association list as a table, or anything else as display shows it."
  (cond ((table? result) (display-table result))
        ((and (pair? result) (every (lambda (item) (and (pair? item) (or (string? (car item)) (symbol? (car item)))))
                                     result))
         (display-table (make-table "name" (list->vector (map (lambda (item) (to-string (car item))) result))
                                    "value" (list->vector (map cdr result)))))
        (else (display result) (newline))))

(define (function-form function name &optional given-fields &key (button "Calculate"))
  "A form for calling function: a field for each of its parameters (see \"A form for a function\" in widgets.lsp), a button,
:button, and below them what the function prints and then what it returns, when the button is pressed. name is the
function's name, shown above the fields; given-fields is a list of field specs, (name kind label default [options]), that
take the place of the ones made for those parameters. The form is a widget: a cell whose value it is shows it."
  (let* ((fields (map (lambda (field)
                        (let ((given (assoc (car (cadr field)) given-fields)))
                          (if given (list (car field) given) field)))
                      (function-form--fields (function-parameters function))))
         (widgets (map (lambda (field) (widget--field (cadr field))) fields))
         (printed (widget-output))          ; what the function prints as it runs, and an error's report
         (result (widget-output))           ; what it returns
         (go (widget-button button
                            (lambda ()
                              (widget-clear printed)
                              (widget-clear result)
                              (let ((value (apply function (function-form--arguments fields widgets))))
                                (unless (null? value)
                                  (widget-capture result (lambda () (function-form--show value))))))
                            :output printed :button-style "primary")))
    (dolist (given given-fields)
      (unless (assoc (car given) widgets)
        (error (format "function-form: {} has no parameter {} (its parameters are {})"
                       name (car given) (function-parameters function)))))
    (widget-column (make-widget "HTML" :value (string-append "<b>" name "</b>"))
                   (make-widget "VBox" :children (map cdr widgets))
                   go
                   printed
                   result)))
