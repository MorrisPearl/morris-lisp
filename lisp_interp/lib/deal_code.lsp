; deal_code.lsp
; =============
; Writes the Lisp code that makes a deal: the calls of new-deal, deal-sequential!, deal-pac! and the rest that a person would type to
; build it, however it was built (by clicking on its tree, say):
;
;   (display (deal-code deal))
;
;   (define deal
;     (new-deal "Demo 2026-1"
;               :first-payment (date 2026 12 25)
;               :collateral '((100000000 6.5 6 360))))
;   (deal-sequential! deal "POOL" '(("A" 60000000) ("B" 40000000)))
;
; In a notebook, the code goes in a cell in place of the one that made the deal, and the notebook then makes the whole deal when its
; cells are run. What is written is what save-deal saves (see deal_save.lsp): what the deal is made from, and not its cash flows. What
; can't be written as code is written as a comment that says so.
;
; Only what is not as new-deal and the builders have it to begin with is written. The tranches are made in the order of the tree, so
; the columns of a table of cash flows can come in another order than they did in the deal.

(require "deal_save.lsp")

; ---------------------------------------------------------------------------
; 1. Values
; ---------------------------------------------------------------------------

(define (deal-code--number x)
  "An amount as a person types it: 60000000 for 60000000.0."
  (write-to-string (if (= x (round x)) (round x) x)))

(define (deal-code--value value)
  "The code whose value is this value: a number, a string or a boolean as it is, a function as its code, and anything else quoted."
  (cond ((or (number? value) (string? value) (boolean? value)) (write-to-string value))
        ((procedure? value) (let ((written (write-to-string value)))               ; (#.(lambda ...): the code is after the #.)
                              (substring written (string-length "#.") (string-length written))))
        (else (string-append "'" (write-to-string value)))))

(define (deal-code--date date)
  (format "(date {} {} {})" (date-year date) (date-month date) (date-day date)))

(define (deal-code--options options)
  "The options of a call, \" :name code :name code\", of a list of (name value default): those whose value is the default are left out."
  (string-join (loop for (name value default) in options
                     unless (equal? value default)
                     collect (format " :{} {}" name (deal-code--value value)))
               ""))

(define (deal-code--struct struct)
  "The code that makes the struct, (make-rate-model :a 2.5): the slots that are as make- leaves them are left out."
  (let* ((constructor (format "make-{}" (struct-type-name struct)))
         (plain (eval (list (string->symbol constructor)))))
    (format "({}{})" constructor
            (deal-code--options (map (lambda (slot) (list slot (struct-ref struct slot) (struct-ref plain slot)))
                                     (struct-slot-names struct))))))

; ---------------------------------------------------------------------------
; 2. The collateral and the settings
; ---------------------------------------------------------------------------

(define (deal-code--piece-says-more? piece)
  "Whether the piece of collateral says what its loans are like (see collateral-characteristics), which a list of numbers can't."
  (some (lambda (characteristic) (not (null? ((cadr characteristic) piece)))) collateral-characteristics))

(define (deal-code--piece piece)
  "A piece of collateral as a list, (balance wac coupon wam), with the age after it if it is not 0."
  (let ((numbers (list (collateral-piece-balance piece) (collateral-piece-wac piece) (collateral-piece-coupon piece)
                       (collateral-piece-wam piece)))
        (age (collateral-piece-age piece)))
    (format "({})" (string-join (map deal-code--number (if (= age 0) numbers (append numbers (list age)))) " "))))

(define (deal-code--collateral pieces)
  "The code of the pieces of collateral, one to a line, as new-deal takes them."
  (let ((between-lines "\n                          "))                        ; (so that they line up after :collateral)
    (if (some deal-code--piece-says-more? pieces)
        (format "(list {})" (string-join (map deal-code--struct pieces) (string-append between-lines "    ")))
        (format "'({})" (string-join (map deal-code--piece pieces) between-lines)))))

(define (deal-code--speed speed)
  "The code of a speed: one number, or the list of its pieces, (from to months), the last of them without months."
  (let ((pieces (speed-curve-pieces speed)))
    (format "(prepayment-speed '{} {})" (speed-curve-type speed)
            (if (and (null? (cdr pieces)) (null? (third (first pieces))))
                (write-to-string (second (first pieces)))
                (deal-code--value (map (lambda (piece) (filter (lambda (x) (not (null? x))) piece)) pieces))))))

(define (deal-code--new-deal deal)
  "The call of new-deal: the name of the deal, its dates, its collateral and the rest of what new-deal is told, one to a line."
  (let* ((plain (new-deal ""))
         (option (lambda (name slot code-of)
                   (if (equal? (slot deal) (slot plain))
                       '()
                       (list (format ":{} {}" name (code-of (slot deal)))))))
         (pieces (deal-pieces deal))
         (arguments (append (list (write-to-string (deal-name deal)))
                            (option "first-payment" deal-first-payment deal-code--date)
                            (option "closing-date" deal-closing-date deal-code--date)
                            (option "collateral-name" deal-root deal-code--value)
                            (option "speed" deal-pricing-speed deal-code--speed)
                            (option "treasury-curve" deal-treasury-curve deal-code--value)
                            (option "shortfalls" deal-shortfalls deal-code--value)
                            (if (null? pieces) '() (list (format ":collateral {}" (deal-code--collateral pieces)))))))
    (format "(define deal\n  (new-deal {}))\n" (string-join arguments "\n            "))))

(define (deal-code--setting deal setter value default)
  "The line that gives the deal a setting, (deal-set-defaults! deal 100), or \"\" if it is what a deal has to begin with."
  (if (equal? value default)
      ""
      (format "({} deal {})\n" setter (if (struct? value) (deal-code--struct value) (deal-code--value value)))))

(define (deal-code--function deal setter function)
  "The line that gives the deal a function of its own, or a comment if its code is not all of it (see deal-save--why-not-written)."
  (if (and (not (null? function)) (deal-save--why-not-written function))
      (format "; The deal has a function that can't be written as code: give it again, with {}.\n" setter)
      (deal-code--setting deal setter function '())))

(define (deal-code--settings deal)
  "The lines for what the deal has been given since new-deal made it."
  (let ((plain (new-deal "")))
    (string-append
      (deal-code--setting deal "deal-set-home-price-growth!" (deal-home-price-growth deal) (deal-home-price-growth plain))
      (deal-code--setting deal "deal-set-mortgage-spread!" (deal-mortgage-spread deal) (deal-mortgage-spread plain))
      (deal-code--setting deal "deal-set-liquidation-lag!" (deal-liquidation-lag deal) (deal-liquidation-lag plain))
      (deal-code--setting deal "deal-set-defaults!" (deal-defaults deal) (deal-defaults plain))
      (deal-code--setting deal "deal-set-rate-model!" (deal-rate-model deal) (deal-rate-model plain))
      (deal-code--function deal "deal-set-prepayment-model!" (deal-prepayment-model deal))
      (deal-code--function deal "deal-set-index-function!" (deal-index-function deal)))))

; ---------------------------------------------------------------------------
; 3. The splits
; ---------------------------------------------------------------------------

(define (deal-code--children deal split)
  "The children of a split as deal-sequential! takes them, quoted: (name balance), or (name balance z) for a Z bond."
  (format "'({})"
          (string-join (map (lambda (name)
                              (let ((node (get-node deal name)))
                                (format "({} {}{})" (write-to-string name) (deal-code--number (vector-ref (node-balance node) 0))
                                        (if (node-z-flag node) " z" ""))))
                            (split-children split))
                       " ")))

(define (deal-code--names split)
  "The names of the two children of a split that makes two of its own."
  (string-join (map write-to-string (split-children split)) " "))

; For each kind of split that deal.lsp has a builder for: the kind, the builder, and a function of the deal and the split that gives the
; rest of the call, after the name of the tranche that is divided.
(define deal-code--builders
  (list
    (list 'sequential-split "deal-sequential!"
          (lambda (deal split)
            (string-append (deal-code--children deal split)
                           (deal-code--options (list (list "accretion-to" (sequential-split-accretion-to split) '())
                                                     (list "losses" (split-loss-rule split) 'reverse))))))
    (list 'pro-rata-split "deal-pro-rata!"
          (lambda (deal split)
            (string-append (deal-code--children deal split)
                           (deal-code--options (list (list "losses" (split-loss-rule split) 'pro-rata))))))
    (list 'average-life-split "deal-average-life!"
          (lambda (deal split)
            (string-append (deal-code--value (map (lambda (name life) (if (null? life) (list name) (list name life)))
                                                  (split-children split) (average-life-split-lives split)))
                           (deal-code--options (list (list "losses" (split-loss-rule split) 'reverse))))))
    (list 'pac-split "deal-pac!"
          (lambda (deal split)
            (string-append (format "{} {} {}" (deal-code--names split) (pac-split-low-psa split) (pac-split-high-psa split))
                           (deal-code--options (list (list "losses" (split-loss-rule split) 'reverse))))))
    (list 'floater-inverse-split "deal-floater-inverse!"
          (lambda (deal split)
            (string-append (deal-code--names split)
                           (deal-code--options (list (list "cap" (floater-inverse-split-cap split) '())
                                                     (list "margin" (floater-inverse-split-margin split) 0.0)
                                                     (list "index-name" (floater-inverse-split-index-name split) '()))))))
    (list 'premium-discount-split "deal-premium-discount!"
          (lambda (deal split)
            (string-append (deal-code--names split)
                           (deal-code--options (list (list "premium-coupon" (premium-discount-split-premium-coupon split) '())
                                                     (list "discount-coupon" (premium-discount-split-discount-coupon split) '()))))))
    (list 'io-po-split "deal-io-po!"
          (lambda (deal split)
            (string-append (deal-code--names split)
                           (deal-code--options (list (list "io-coupon" (io-po-split-io-coupon split) '()))))))))

(define (deal-code--split deal entry)
  "The call that divides a tranche. entry is (parent tranches split), as deal-save--splits gives it. A split of a kind of your own, which
has no builder here, is added as the plan that it is."
  (let* ((parent (write-to-string (first entry)))
         (split (third entry))
         (builder (assoc (struct-type-name split) deal-code--builders)))
    (if builder
        (format "({} deal {} {})\n" (second builder) parent ((third builder) deal split))
        (format "(deal-add-plan! deal {}\n  (make-split-plan :tranches {}\n                   :split {}))\n"
                parent (deal-code--value (second entry)) (deal-code--struct split)))))

(define (deal-code--loose-tranche deal name)
  "The call that adds a tranche that no split pays."
  (let ((node (get-node deal name)))
    (format "(deal-add-tranche! deal {} {}{})\n" (write-to-string name) (deal-code--number (vector-ref (node-balance node) 0))
            (deal-code--options (list (list "z" (node-z-flag node) #f)
                                      (list "notional" (node-notional-flag node) #f)
                                      (list "follows" (node-follows node) '()))))))

; ---------------------------------------------------------------------------
; 4. The prices
; ---------------------------------------------------------------------------

(define (deal-code--index deal)
  "The line that runs the deal with its index, which a floating tranche is priced with, or \"\" if the deal has none."
  (let ((index (deal-index deal)))
    (cond ((null? index) "")
          ((every (lambda (rate) (= rate (vector-ref index 0))) (vector->list index))
           (format "(deal-run! deal :index {})\n" (vector-ref index 0)))
          (else (format "(deal-run! deal :index {})\n" (deal-code--value index))))))

(define (deal-code--delay deal name)
  (let ((node (get-node deal name)))
    (if (= (node-delay node) (node-delay (make-tranche)))
        ""
        (format "(deal-set-delay! deal {} {})\n" (write-to-string name) (node-delay node)))))

(define (deal-code--price deal name)
  "The line that gives the tranche the price, yield or spread that it was given, or \"\" if it was given none. An OAS needs the paths of
rates, which take a while to run, so it is a comment."
  (let* ((node (get-node deal name))
         (kind (node-priced-by node)))
    (if (null? kind)
        ""
        (format "{}(deal-set-{}! deal {} {})\n" (if (eq? kind 'oas) "; After (deal-run-paths! deal): " "")
                kind (write-to-string name) (deal-pricing--priced-by-value node)))))

; ---------------------------------------------------------------------------
; 5. The deal
; ---------------------------------------------------------------------------

(define (deal-code deal)
  "The Lisp code that makes the deal, as a string: see the top of the file. It defines a variable called deal.

  (display (deal-code deal))"
  (deal-save--check-has-pieces deal)
  (let ((lines (lambda (line-of items) (string-join (map (lambda (item) (line-of deal item)) items) ""))))
    (string-append (deal-code--new-deal deal)
                   (deal-code--settings deal)
                   (lines deal-code--loose-tranche (cdr (deal-save--tops deal)))       ; (the first is the collateral)
                   (lines deal-code--split (deal-save--splits deal))
                   (deal-code--index deal)
                   (lines deal-code--delay (deal-names deal))
                   (lines deal-code--price (deal-names deal)))))
