; deal_tree_page.lsp
; ==================
; Builds a deal in a notebook by clicking on a drawing of its tree:
;
;   (define deal (new-deal "Demo 2026-1" :first-payment (date 2026 12 25)
;                            :collateral '((100000000 6.5 6.0 360))))
;   (deal-tree-page deal)                 ; the value of a cell shows it
;
; It is what (deal-tree deal) does in a window of its own (see deal_tree.lsp), on the notebook's page: each tranche is a box, and each
; split is the lines that join a tranche to its children, with the kind of split written on them. Click a tranche, and under the tree are
; the kinds of split that could divide it, or, if it is divided, buttons to change its split or to take it away. Choosing a kind shows
; what it asks for. "Calculate the sizes" shows what the tranches would be, and "Add the tranches to the deal" can be pressed once that
; has been done for the fields as they are: what is added is what was looked at.
;
; What is clicked is in the deal, not in the notebook, which is saved without it. There are two ways to have the deal again when the cells
; are run another day:
;
;   (deal-tree-page deal :file "demo.deal")       ; opens the deal in the file, if there is one, and saves each change there
;
; and the button "Show the code", which writes the Lisp code that makes the deal (see deal_code.lsp), to put in a cell.
;
; What the page does to the deal, it does with the functions of deal_tree.lsp and deal_builder.lsp, as the window does. The page is an
; application (see application.lsp), and the tree is a picture whose parts are clicked (see svg.lsp).

(require "deal_tree.lsp")
(require "deal_code.lsp")
(require "application.lsp")

; Sizes in the picture, in pixels
(define deal-tree-page--box-height 46)
(define deal-tree-page--least-box-width 120)        ; besides the padding
(define deal-tree-page--padding 10)              ; between the text in a box and its edge
(define deal-tree-page--row-gap 14)              ; between two boxes, one above the other
(define deal-tree-page--least-split-gap 90)      ; between a tranche and its children: the least, and more if the kind of split is long
(define deal-tree-page--child-line 22)           ; the line from the trunk of a split to the box of a child
(define deal-tree-page--margin 12)               ; around the tree
(define deal-tree-page--text-size 13)
(define deal-tree-page--letter-width 0.65)       ; how wide a letter is, for its size: a little more than most are, since it is a guess
(define deal-tree-page--most-height "640px")     ; a tree that is higher than this, or wider than the page, scrolls

(define deal-tree-page--collateral-color "#dcecd9")
(define deal-tree-page--divided-color "#dde7f5")
(define deal-tree-page--bond-color "#ffffff")
(define deal-tree-page--border-color "#5b6573")
(define deal-tree-page--line-color "#7a8694")
(define deal-tree-page--chosen-border-width 3)

(define deal-tree-page--file-ending ".deal")

; The application's values are
;   deal      the deal, which is changed in place: it is set again, to the same deal, to say that it has changed
;   chosen    the name of the tranche that was clicked, or '()
;   kind      the title of the kind of split whose form is shown, or '()
;   files     the files of deals in the notebook's folder
; and its field is file, the name of the file to save the deal in, or to open.

; ---------------------------------------------------------------------------
; 1. The picture
; ---------------------------------------------------------------------------

; A node of the deal as deal-tree--nodes gives it: (name parent-name balance split-label kind)
(define (deal-tree-page--name node) (list-ref node 0))
(define (deal-tree-page--parent node) (list-ref node 1))
(define (deal-tree-page--balance node) (list-ref node 2))
(define (deal-tree-page--split-label node) (list-ref node 3))
(define (deal-tree-page--kind node) (list-ref node 4))

(define (deal-tree-page--children nodes name)
  "The names of the children of the node called name, in order."
  (map deal-tree-page--name (filter (lambda (node) (equal? (deal-tree-page--parent node) name)) nodes)))

(define (deal-tree-page--depths nodes)
  "How far down the tree each node is, the collateral 0, as a hash table by name. (Each node comes after its parent in nodes.)"
  (let ((depths (make-hash-table)))
    (dolist (node nodes)
      (hash-table-set! depths (deal-tree-page--name node)
                       (if (equal? (deal-tree-page--parent node) "")
                           0
                           (+ 1 (hash-table-ref depths (deal-tree-page--parent node))))))
    depths))

(define (deal-tree-page--rows nodes)
  "Which row each node is in, as a hash table by name. The nodes that are not divided are in rows 0, 1, 2, ..., and one that is divided
is half way between its first child and its last."
  (let ((rows (make-hash-table))
        (next-row 0))
    (dolist (node nodes)
      (when (null? (deal-tree-page--children nodes (deal-tree-page--name node)))
        (hash-table-set! rows (deal-tree-page--name node) next-row)
        (incf next-row)))
    (dolist (node (reverse nodes))                       ; (so that the children have their rows before their parent)
      (let ((children (deal-tree-page--children nodes (deal-tree-page--name node))))
        (unless (null? children)
          (hash-table-set! rows (deal-tree-page--name node)
                           (/ (+ (hash-table-ref rows (first children)) (hash-table-ref rows (car (last children)))) 2)))))
    rows))

(define (deal-tree-page--name-line node)
  "The first line in the box of a node: its name, and Z or notional if it is one."
  (if (equal? (deal-tree-page--kind node) "")
      (deal-tree-page--name node)
      (format "{}  ({})" (deal-tree-page--name node) (deal-tree-page--kind node))))

(define (deal-tree-page--balance-line node)
  (format "{:,.2f}" (deal-tree-page--balance node)))

(define (deal-tree-page--text-width text)
  "About how wide the text is: Lisp can't measure the letters that the browser draws."
  (* (string-length text) deal-tree-page--text-size deal-tree-page--letter-width))

(define (deal-tree-page--draw-box node chosen? x y width)
  "The box of a tranche, whose top left corner is at x, y, with its name and its balance."
  (let* ((name (deal-tree-page--name node))
         (half (/ deal-tree-page--box-height 2))
         (text-x (+ x deal-tree-page--padding))
         (color (cond ((equal? (deal-tree-page--parent node) "") deal-tree-page--collateral-color)
                      ((equal? (deal-tree-page--split-label node) "") deal-tree-page--bond-color)
                      (else deal-tree-page--divided-color))))
    (svg-group (list (svg-box x y width deal-tree-page--box-height :fill color :border deal-tree-page--border-color
                              :border-width (if chosen? deal-tree-page--chosen-border-width 1))
                     (svg-text text-x (+ y (/ half 2) 2) (deal-tree-page--name-line node)
                               :bold #t :size deal-tree-page--text-size :color "black")
                     (svg-text text-x (+ y half (/ half 2)) (deal-tree-page--balance-line node)
                               :size deal-tree-page--text-size :color "black"))
               :click name
               :tooltip (format "Click to divide {}, or to change its split" name))))

(define (deal-tree-page--draw-split label x y trunk-x child-ys)
  "The lines of a split, from the right side of a tranche's box, at x, y: to the trunk, up and down it, and from it to each child, whose
middles are at child-ys; and the kind of split, written on the first."
  (let ((ys (cons y child-ys))
        (child-x (+ trunk-x deal-tree-page--child-line))
        (line (lambda (x1 y1 x2 y2) (svg-line x1 y1 x2 y2 :color deal-tree-page--line-color :width 1.5))))
    (list (line x y trunk-x y)
          (line trunk-x (apply min ys) trunk-x (apply max ys))
          (map (lambda (child-y) (line trunk-x child-y child-x child-y)) child-ys)
          (svg-text (+ x (/ deal-tree-page--padding 2)) (- y deal-tree-page--padding) label
                    :italic #t :size deal-tree-page--text-size))))

(define (deal-tree-page--draw nodes chosen)
  "The tree of the nodes: the collateral at the left, and the children of each split to the right of their parent. chosen is the name of
the one whose border is thick."
  (let* ((depths (deal-tree-page--depths nodes))
         (rows (deal-tree-page--rows nodes))
         (widest (lambda (least texts) (apply max (cons least (map deal-tree-page--text-width texts)))))
         (box-width (+ (* 2 deal-tree-page--padding)
                       (widest deal-tree-page--least-box-width
                               (append (map deal-tree-page--name-line nodes) (map deal-tree-page--balance-line nodes)))))
         (split-gap (+ deal-tree-page--child-line
                       (widest deal-tree-page--least-split-gap (map deal-tree-page--split-label nodes))))
         (column-width (+ box-width split-gap))
         (row-height (+ deal-tree-page--box-height deal-tree-page--row-gap))
         (left (lambda (name) (+ deal-tree-page--margin (* column-width (hash-table-ref depths name)))))
         (top (lambda (name) (+ deal-tree-page--margin (* row-height (hash-table-ref rows name)))))
         (middle (lambda (name) (+ (top name) (/ deal-tree-page--box-height 2))))
         (names (map deal-tree-page--name nodes)))
    (svg-picture (+ (apply max (map left names)) box-width deal-tree-page--margin)
                 (+ (apply max (map top names)) deal-tree-page--box-height deal-tree-page--margin)
      (loop for node in nodes
            unless (equal? (deal-tree-page--split-label node) "")
            collect (let* ((name (deal-tree-page--name node))
                           (right (+ (left name) box-width)))
                      (deal-tree-page--draw-split (deal-tree-page--split-label node) right (middle name)
                                                  (+ right (- split-gap deal-tree-page--child-line))
                                                  (map middle (deal-tree-page--children nodes name)))))
      (loop for node in nodes
            collect (let ((name (deal-tree-page--name node)))
                      (deal-tree-page--draw-box node (equal? name chosen) (left name) (top name) box-width))))))

; ---------------------------------------------------------------------------
; 2. What can be done to the tranche that was clicked
; ---------------------------------------------------------------------------

(define (deal-tree-page--chosen-state app)
  "What the chosen tranche is, which says what can be done to it: none (no tranche is chosen), divided, empty (it has no balance, so it
can't be divided) or bond (it can)."
  (let ((chosen (app-ref app 'chosen)))
    (if (null? chosen)
        'none
        (let ((node (get-node (app-ref app 'deal) chosen)))
          (cond ((not (null? (node-split node))) 'divided)
                ((= (vector-ref (node-balance node) 0) 0) 'empty)
                (else 'bond))))))

(define (deal-tree-page--title-of-split app forms)
  "The title of the form for the split of the chosen tranche, or \"\" if it isn't divided, or no form is for a split of that kind."
  (if (eq? (deal-tree-page--chosen-state app) 'divided)
      (deal-tree--title-of-split forms (app-ref app 'deal) (app-ref app 'chosen))
      ""))

(define (deal-tree-page--prompt app forms)
  "The line under the tree, in HTML: what can be done."
  (let ((state (deal-tree-page--chosen-state app))
        (chosen (app-ref app 'chosen)))
    (cond ((eq? state 'none) "Click a tranche to divide it, or to change or take away its split.")
          ((eq? state 'empty) (format "<b>{}</b> has no balance, so it can't be divided: the collateral is entered first." chosen))
          ((eq? state 'bond) (format "Divide <b>{}</b> by:" chosen))
          (else
           (let ((label (split-label (node-split (get-node (app-ref app 'deal) chosen)))))
             (if (equal? (deal-tree-page--title-of-split app forms) "")
                 (format "<b>{}</b> is divided by a {} split, which can be taken away here, but not changed." chosen label)
                 (format "<b>{}</b> is divided by a {} split." chosen label)))))))

(define (deal-tree-page--actions app forms)
  "The buttons under the tree, which are those for the chosen tranche."
  (let ((state-is (lambda (state) (lambda () (eq? (deal-tree-page--chosen-state app) state)))))
    (widget-column
      (app-show-when app '(deal chosen) (state-is 'bond)
        (apply widget-wrapping-row
               (map (lambda (form)
                      (let ((title (split-form-title form)))
                        (app-button app title (lambda () (app-set! app 'kind title)))))
                    forms)))
      (app-show-when app '(deal chosen) (state-is 'divided)
        (widget-wrapping-row
          (app-show-when app '(deal chosen) (lambda () (not (equal? (deal-tree-page--title-of-split app forms) "")))
            (app-button app "Change the split" (lambda () (app-set! app 'kind (deal-tree-page--title-of-split app forms)))))
          (app-confirm-button app "Take away the split"
                              (lambda () (deal-builder--delete-question (app-ref app 'deal) (app-ref app 'chosen)))
                              (lambda () (display (format "{}\n" (deal-tree--delete! (app-ref app 'deal) (app-ref app 'chosen)))))
                              :yes "Yes, take it away" :no "No, keep it" :forget-when '(deal chosen)))))))

; ---------------------------------------------------------------------------
; 3. The form for a split
; ---------------------------------------------------------------------------

(define (deal-tree-page--show-sizes deal form name answers)
  "Shows what the tranches below the node called name would be, if it were divided as the answers say. The deal is not changed."
  (let ((plan ((split-form-plan form) (get-node deal name) answers)))
    (deal-builder--show-plan-effect deal (deal-trial-of-plan deal name plan) name)))

(define (deal-tree-page--split-form app forms)
  "The widgets of the form for the kind of split that was chosen, as a list, which is empty if none was."
  (if (null? (app-ref app 'kind))
      '()
      (let* ((deal (app-ref app 'deal))
             (name (app-ref app 'chosen))
             (divided (not (null? (node-split (get-node deal name)))))
             (form (split-form-named forms (app-ref app 'kind)))
             (asking (deal-tree--asking forms deal (split-form-title form) name))           ; (heading help fields)
             (fields (map widget--field (third asking)))                                    ; a list of (name . widget)
             (sizes (widget-output))
             (add (app-button app (if divided "Change the split" "Add the tranches to the deal")
                              (lambda () (display (format "{}\n" (split-form-apply! form deal name (widget-actions--answers fields)))))
                              :style "success"))
             (allow-adding (lambda (allowed) (widget-set! add "disabled" (not allowed))))
             (calculate (app-button app "Calculate the sizes"
                                    (lambda ()
                                      (allow-adding #f)              ; (in case the answers are wrong, which is an error)
                                      (widget-clear sizes)
                                      (deal-tree-page--show-sizes deal form name (widget-actions--answers fields))
                                      (allow-adding #t))
                                    :style "primary" :output sizes))
             (cancel (app-button app "Cancel" (lambda () (app-set! app 'kind '())))))
        (allow-adding #f)
        (dolist (field fields)
          (widget-on-change (cdr field) "value"
                            (lambda (value)
                              (allow-adding #f)
                              (widget-clear sizes))))                ; (they are not the sizes for these answers any more)
        (append (list (widget-html (format "<b>{}</b>" (first asking)))
                      (widget-html (second asking)))
                (map cdr fields)
                (list (widget-row calculate add cancel) sizes)))))

; ---------------------------------------------------------------------------
; 4. The file
; ---------------------------------------------------------------------------

(define (deal-tree-page--files)
  "The names of the files of deals in the notebook's folder."
  (list-files (string-append "*" deal-tree-page--file-ending)))

(define (deal-tree-page--suggested-file deal)
  "A name for a file of the deal: the deal's, with _ for each character that a file's name should not have."
  (string-append (regex-replace "[^\\w .-]" (deal-name deal) "_") deal-tree-page--file-ending))

(define (deal-tree-page--file app)
  "The name in the box for the file, with .deal at its end if it has no ending."
  (let ((name (string-trim (app-ref app 'file))))
    (when (equal? name "")
      (error "Type the name of a file first."))
    (if (regex-search "\\.[^./]+$" name)
        name
        (string-append name deal-tree-page--file-ending))))

(define (deal-tree-page--file-row app)
  "The box for the name of a file, which offers the files of deals in the folder, and the buttons that save the deal in it and open it."
  (let ((deal (app-ref app 'deal))
        (box (app-field app 'file (make-widget "Combobox" :value (deal-tree-page--suggested-file (app-ref app 'deal))
                                               :options (app-ref app 'files) :description "file" :ensure-option #f))))
    (app-watch! app '(files) (lambda () (widget-set! box "options" (app-ref app 'files))))
    (widget-wrapping-row
      box
      (app-confirm-button app "Save"
                          (lambda ()
                            (let ((file (deal-tree-page--file app)))
                              (if (file-exists? file) (format "There is a file {} already. Write over it?" file) #f)))
                          (lambda ()
                            (display (format "{}\n" (deal-tree--save deal (deal-tree-page--file app))))
                            (app-set! app 'files (deal-tree-page--files)))
                          :yes "Yes, write over it" :style "" :forget-when '(file))
      (app-confirm-button app "Open"
                          (lambda ()
                            (let ((file (deal-tree-page--file app)))
                              (unless (file-exists? file)
                                (error (format "There is no file {}" file)))
                              (format "Open {}? It takes the place of the deal as it is now." file)))
                          (lambda () (display (format "{}\n" (deal-tree--open! deal (deal-tree-page--file app)))))
                          :yes "Yes, open it" :style "" :forget-when '(file)))))

(define (deal-tree-page--show-code deal)
  "Displays the code that makes the deal, and where it goes."
  (display "; Put this in the cell that makes the deal, in place of what is there:\n")
  (display (deal-code deal)))

; ---------------------------------------------------------------------------
; 5. Keeping the deal in a file (:file)
; ---------------------------------------------------------------------------

(define (deal-tree-page--save-change app file)
  "Saves the deal in the file that it is kept in. If it can't be, the page says so: the change is in the deal all the same."
  (catch-error (widget-capture (application-messages app) (lambda () (save-deal (app-ref app 'deal) file)))
    (message)
    (app-say app (format "This change is not saved in {}: {}\n" file message))))

(define (deal-tree-page--keep-in-file app file)
  "Saves the deal in the file now, and after each change to it, in this page or anywhere else."
  (let ((save (lambda () (deal-tree-page--save-change app file))))
    (save)
    (deal-add-view! (app-ref app 'deal) '(collateral tranches info index prices) save)))

; ---------------------------------------------------------------------------
; 6. The page
; ---------------------------------------------------------------------------

(define (deal-tree-page--scrolling picture)
  "Makes a picture that is too big for the page scroll. Returns it."
  (let ((layout (widget-get picture "layout")))
    (widget-set! layout "overflow" "auto")
    (widget-set! layout "max_height" deal-tree-page--most-height))
  picture)

(define (deal-tree-page deal &key (forms (standard-split-forms)) (file '()))
  "The deal drawn as a tree, in a notebook, to click a tranche and divide it, or change or take away its split: see the top of the file.
:forms are the kinds of split to choose from, split-forms (see deal_builder.lsp). It is a widget: the value of a cell shows it. It
shows the changes made to the deal elsewhere, in a cell or in another view of it.
:file is the name of a file to keep the deal in. If there is one, the deal becomes the one in it, and every change is saved there, so that
running the notebook's cells another day gives the deal as it was left."
  (let* ((opened (if (and (not (null? file)) (file-exists? file)) (deal-tree--open! deal file) #f))
         (app (make-application))
         (changed (lambda ()                                    ; the deal has changed, so what was being done to it is put away
                    (app-set! app 'kind '())
                    (app-set! app 'chosen '())
                    (app-set! app 'deal deal))))
    (app-set! app 'files (deal-tree-page--files))
    (changed)
    (let ((page (app-page app
                  (app-text app '(deal) (lambda () (format "<b>{}</b>" (deal-name deal))) :html #t)
                  (deal-tree-page--scrolling
                    (app-picture app '(deal chosen)
                                 (lambda () (deal-tree-page--draw (deal-tree--nodes deal) (app-ref app 'chosen)))
                                 (lambda (name)
                                   (widget-clear (application-messages app))
                                   (app-set! app 'kind '())
                                   (app-set! app 'chosen name))))
                  (app-text app '(deal chosen) (lambda () (deal-tree-page--prompt app forms)) :html #t)
                  (deal-tree-page--actions app forms)
                  (app-box app '(kind) (lambda () (deal-tree-page--split-form app forms)))
                  (if (null? file)
                      (deal-tree-page--file-row app)
                      (widget-html (format "The deal is kept in <b>{}</b>: each change is saved there." file)))
                  (app-button app "Show the code" (lambda () (deal-tree-page--show-code deal))))))
      (deal-add-view! deal '(tranches) changed)
      (unless (null? file)
        (when opened
          (app-say app (format "{}\n" opened)))
        (deal-tree-page--keep-in-file app file))
      page)))
