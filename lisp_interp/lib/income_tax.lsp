; income_tax.lsp
; =============
; The income taxes of someone who lives in New York City, for 2026: federal, New York State, and New York City.
;
;   (nyc-income-taxes 250000 40000 #f)            ; regular income, long-term capital gains, married?
;     => (("federal" . 54540) ("state" . 19317) ("city" . 10169))
;   (nyc-income-tax-details 250000 40000 #f)      ; a table: every step of the arithmetic, from income to each tax
;
; Regular income is everything taxed at the ordinary rates: wages, interest, short-term gains. Married means filing a joint
; return; not married means filing as single. The amounts are whole dollars.
;
; HOW EACH TAX IS FIGURED
;
;   Federal. Income less a deduction is taxable income. The deduction is the larger of the standard deduction and the
;   state and city income taxes (the SALT deduction, which is capped). The regular income in taxable income is taxed at
;   the ordinary rates (10% to 37%), and the capital gains, which sit on top of it, at the capital gains rates (0%, 15%,
;   20%). Then two more: the net investment income tax, 3.8% of the gains above an income of $200,000 ($250,000
;   married), and the alternative minimum tax, if the tentative minimum tax is more than the regular tax.
;
;   New York State. Income less the state's standard deduction is taxed at the state's rates, where capital gains are
;   ordinary income. Above an income of $107,650 the state takes back the benefit of its lower brackets (see "Recapture"
;   below), so that a rich person's whole income is taxed at their top rate.
;
;   New York City. The same taxable income as the state's, at the city's rates, less the city's school tax credit.
;
; WHAT IS LEFT OUT. Credits (for children, the earned income credit, NYC's household credit), itemized deductions other
; than the state and city income taxes (mortgage interest, gifts to charity, property taxes), the 0.9% additional
; Medicare tax on wages, dividends, carried-over losses, and New York's tax table, which for incomes under $65,000 differs
; from the rate schedule by a few dollars. The alternative minimum tax is figured as Form 6251 does it, but more simply:
; it seldom applies to a person with only wages and capital gains, now that the SALT deduction is capped.
;
; SOURCES. Federal: IRS Rev. Proc. 2025-32 (2026's brackets, deductions and AMT) and the One Big Beautiful Bill Act (the
; SALT cap). New York: Tax Law section 601 (2026's rates and the recapture) and the instructions for Form IT-201 (the
; city's rates and school tax credit, as of 2025).

; ---------------------------------------------------------------------------
; Brackets
; ---------------------------------------------------------------------------
; A schedule of brackets is a list of (start rate): the rate applies to the part of income above start, up to the next
; bracket's start.

(define (bracket-tax income brackets)
  "The tax on income by the schedule of brackets: each bracket's rate times the part of income that falls in it."
  (let ((tax 0))
    (do ((rest brackets (cdr rest))) ((null? rest))
      (let* ((start (first (car rest)))
             (rate (second (car rest)))
             (end (if (null? (cdr rest)) income (first (cadr rest))))
             (in-bracket (- (min income end) start)))
        (when (> in-bracket 0)
          (set! tax (+ tax (* rate in-bracket))))))
    tax))

(define (slice-tax low high brackets)
  "The tax on the slice of income from low to high, which sits on top of the income below low: the tax on high less the
tax on low."
  (- (bracket-tax high brackets) (bracket-tax low brackets)))

(define (bracket-at income brackets)
  "The (start rate) bracket that income falls in."
  (let ((found (car brackets)))
    (dolist (bracket brackets)
      (when (>= income (first bracket))
        (set! found bracket)))
    found))

(define (bracket-before bracket brackets)
  "The bracket just below bracket in the schedule."
  (let ((found '()))
    (do ((rest brackets (cdr rest))) ((eq? (car rest) bracket) found)
      (set! found (car rest)))))

; ---------------------------------------------------------------------------
; The rules for 2026: one set for single people, one for married couples filing jointly
; ---------------------------------------------------------------------------

(defstruct tax-rules
  federal-brackets             ; ordinary income
  federal-standard-deduction
  capital-gains-brackets       ; by taxable income: the gains are the top slice of it
  investment-tax-threshold     ; the net investment income tax is on gains above this income
  amt-exemption                ; the alternative minimum tax's exemption
  amt-phase-out-start          ; above this income, the exemption shrinks
  state-brackets
  state-standard-deduction
  state-first-recapture-bracket ; the start of the bracket whose rate the first recapture brings the lower brackets up to
  city-brackets
  city-school-credit           ; the school tax credit's fixed amount, for incomes up to city-school-credit-income-limit
  city-school-rate-reduction)  ; the school tax credit's rate reduction, as brackets of city taxable income

(define income-tax-2026-single
  (make-tax-rules
    :federal-brackets '((0 0.10) (12400 0.12) (50400 0.22) (105700 0.24) (201775 0.32) (256225 0.35) (640600 0.37))
    :federal-standard-deduction 16100
    :capital-gains-brackets '((0 0.0) (49450 0.15) (545500 0.20))
    :investment-tax-threshold 200000
    :amt-exemption 90100
    :amt-phase-out-start 500000
    :state-brackets '((0 0.039) (8500 0.044) (11700 0.0515) (13900 0.054) (80650 0.059) (215400 0.0685)
                      (1077550 0.0965) (5000000 0.103) (25000000 0.109))
    :state-standard-deduction 8000
    :state-first-recapture-bracket 80650
    :city-brackets '((0 0.03078) (12000 0.03762) (25000 0.03819) (50000 0.03876))
    :city-school-credit 63
    :city-school-rate-reduction '((0 0.00171) (12000 0.00228))))

(define income-tax-2026-married
  (make-tax-rules
    :federal-brackets '((0 0.10) (24800 0.12) (100800 0.22) (211400 0.24) (403550 0.32) (512450 0.35) (768700 0.37))
    :federal-standard-deduction 32200
    :capital-gains-brackets '((0 0.0) (98900 0.15) (613700 0.20))
    :investment-tax-threshold 250000
    :amt-exemption 140200
    :amt-phase-out-start 1000000
    :state-brackets '((0 0.039) (17150 0.044) (23600 0.0515) (27900 0.054) (161550 0.059) (323200 0.0685)
                      (2155350 0.0965) (5000000 0.103) (25000000 0.109))
    :state-standard-deduction 16050
    :state-first-recapture-bracket 27900
    :city-brackets '((0 0.03078) (21600 0.03762) (45000 0.03819) (90000 0.03876))
    :city-school-credit 125
    :city-school-rate-reduction '((0 0.00171) (21600 0.00228))))

; The same for single people and married couples:
(define capital-loss-limit 3000)                  ; a net capital loss offsets at most this much regular income
(define investment-tax-rate 0.038)                ; the net investment income tax
(define amt-brackets '((0 0.26) (244500 0.28)))   ; the alternative minimum tax, on income above the exemption
(define amt-phase-out-rate 0.5)                   ; the exemption shrinks by 50 cents for each dollar above the start
(define salt-cap 40400)                           ; the most state and local taxes that can be deducted
(define salt-cap-phase-down-start 505000)         ; above this income the cap shrinks ...
(define salt-cap-phase-down-rate 0.3)             ; ... by 30 cents a dollar ...
(define salt-cap-floor 10000)                     ; ... but not below this
(define state-recapture-income 107650)            ; New York's recapture starts above this income
(define state-recapture-phase-in 50000)           ; and each step of it comes in over this much more income
(define state-flat-tax-income 25000000)           ; above this income, all of New York taxable income is at the top rate
(define city-school-credit-income-limit 250000)   ; the school tax credit's fixed amount is for incomes up to this
(define city-school-rate-reduction-limit 500000)  ; its rate reduction, for city taxable incomes up to this

(define (income-tax-rules married?)
  "The rules for 2026 for a married couple filing jointly, or for a single person."
  (if married? income-tax-2026-married income-tax-2026-single))

; ---------------------------------------------------------------------------
; New York State's recapture
; ---------------------------------------------------------------------------
; New York takes back the benefit of its lower brackets from people with high incomes, step by step (Tax Law 601(d-1)).
; Fully taken back, someone whose taxable income is in a bracket pays that bracket's rate on all of it. Each step comes
; in over $50,000 of income: for taxable income in the bracket that starts at S, the step comes in as income goes from S
; to S + $50,000 (for the first step, from $107,650 to $157,650), on top of the steps for the lower brackets, which are
; already all in. The first step brings the brackets up to state-first-recapture-bracket's rate (5.9% for a single
; person); a taxable income below that bracket is still brought up to its rate. Above an income of $25 million, all of
; taxable income is at the top rate, 10.9%.

(define (state-recapture-fraction income start)
  "How much of a step of the recapture is in, from 0 to 1, for an income: the part of the $50,000 above start that income
has reached, rounded to four places as Form IT-201's worksheets do."
  (/ (round (* 10000 (max 0 (min 1 (/ (- income start) state-recapture-phase-in))))) 10000))

(define (state-benefit-at start brackets)
  "What the brackets below start save someone whose taxable income is start, compared with paying start's rate on all of
it: the recapture of the steps up to start's bracket."
  (- (* (second (bracket-at start brackets)) start) (bracket-tax start brackets)))

(define (state-tax income taxable-income rules)
  "New York State's tax on taxable income, for someone whose income (federal adjusted gross income) is income."
  (let* ((brackets (tax-rules-state-brackets rules))
         (first-start (tax-rules-state-first-recapture-bracket rules))
         (schedule-tax (bracket-tax taxable-income brackets)))
    (cond ((> income state-flat-tax-income)
           (* (second (car (last brackets))) taxable-income))
          ((<= income state-recapture-income)
           schedule-tax)
          (else
           (let* ((bracket (bracket-at (max taxable-income first-start) brackets))
                  (start (first bracket))
                  (first-step? (= start first-start))
                  (steps-below (if first-step? 0 (state-benefit-at (first (bracket-before bracket brackets)) brackets)))
                  (all-steps (- (* (second bracket) taxable-income) schedule-tax))
                  (fraction (state-recapture-fraction income (if first-step? state-recapture-income start))))
             (+ schedule-tax steps-below (* fraction (- all-steps steps-below))))))))

; ---------------------------------------------------------------------------
; The taxes
; ---------------------------------------------------------------------------

(define (nyc-income-tax--lines regular-income capital-gains married?)
  "Every step of the arithmetic, as a list of (description . amount), in order. The federal tax needs the state and city
taxes (for the SALT deduction), so they come first."
  (let* ((rules (income-tax-rules married?))
         ; Income. A net capital loss offsets only some regular income; the rest is carried over (and left out here).
         (gains (max capital-gains 0))
         (income (+ regular-income (max capital-gains (- capital-loss-limit))))
         ; New York State
         (state-taxable (max 0 (- income (tax-rules-state-standard-deduction rules))))
         (state-schedule-tax (bracket-tax state-taxable (tax-rules-state-brackets rules)))
         (state (state-tax income state-taxable rules))
         ; New York City: the state's taxable income, at the city's rates, less the school tax credit
         (city-schedule-tax (bracket-tax state-taxable (tax-rules-city-brackets rules)))
         (school-fixed (if (<= income city-school-credit-income-limit) (tax-rules-city-school-credit rules) 0))
         (school-reduction (if (<= state-taxable city-school-rate-reduction-limit)
                               (min city-schedule-tax
                                    (bracket-tax state-taxable (tax-rules-city-school-rate-reduction rules)))
                               0))
         (city (- city-schedule-tax school-fixed school-reduction))
         ; Federal: the deduction
         (cap (max salt-cap-floor
                   (- salt-cap (* salt-cap-phase-down-rate (max 0 (- income salt-cap-phase-down-start))))))
         (salt-deduction (min cap (+ state (max city 0))))
         (standard (tax-rules-federal-standard-deduction rules))
         (deduction (max standard salt-deduction))
         (taxable (max 0 (- income deduction)))
         ; Federal: the regular tax. The gains are the top slice of taxable income.
         (taxable-gains (min gains taxable))
         (taxable-ordinary (- taxable taxable-gains))
         (ordinary-tax (bracket-tax taxable-ordinary (tax-rules-federal-brackets rules)))
         (gains-tax (slice-tax taxable-ordinary taxable (tax-rules-capital-gains-brackets rules)))
         (regular-tax (+ ordinary-tax gains-tax))
         ; Federal: the net investment income tax
         (investment-tax (* investment-tax-rate
                            (min gains (max 0 (- income (tax-rules-investment-tax-threshold rules))))))
         ; Federal: the alternative minimum tax. Its income is the same income with no deduction; the exemption shrinks
         ; above the phase-out start. The gains are still taxed at the capital gains rates, on top of the rest.
         (exemption (max 0 (- (tax-rules-amt-exemption rules)
                              (* amt-phase-out-rate (max 0 (- income (tax-rules-amt-phase-out-start rules)))))))
         (amt-income (max 0 (- income exemption)))
         (amt-gains (min gains amt-income))
         (amt-ordinary (- amt-income amt-gains))
         (tentative-minimum-tax (min (bracket-tax amt-income amt-brackets)
                                     (+ (bracket-tax amt-ordinary amt-brackets)
                                        (slice-tax amt-ordinary amt-income (tax-rules-capital-gains-brackets rules)))))
         (amt (max 0 (- tentative-minimum-tax regular-tax)))
         (federal (+ regular-tax investment-tax amt)))
    (list (cons "income (adjusted gross income)" income)
          (cons "state: standard deduction" (tax-rules-state-standard-deduction rules))
          (cons "state: taxable income" state-taxable)
          (cons "state: tax by the rate schedule" state-schedule-tax)
          (cons "state: recapture of the lower brackets" (- state state-schedule-tax))
          (cons "STATE TAX" state)
          (cons "city: tax by the rate schedule" city-schedule-tax)
          (cons "city: school tax credit" (- (+ school-fixed school-reduction)))
          (cons "CITY TAX" city)
          (cons "federal: SALT cap" cap)
          (cons "federal: SALT deduction (state and city tax, up to the cap)" salt-deduction)
          (cons "federal: standard deduction" standard)
          (cons "federal: deduction (the larger)" deduction)
          (cons "federal: taxable income" taxable)
          (cons "federal: ordinary part of taxable income" taxable-ordinary)
          (cons "federal: capital gains part of taxable income" taxable-gains)
          (cons "federal: tax on the ordinary part" ordinary-tax)
          (cons "federal: tax on the capital gains" gains-tax)
          (cons "federal: net investment income tax" investment-tax)
          (cons "federal: tentative minimum tax" tentative-minimum-tax)
          (cons "federal: alternative minimum tax (above the regular tax)" amt)
          (cons "FEDERAL TAX" federal))))

(define (nyc-income-taxes regular-income capital-gains married?)
  "The 2026 income taxes of a resident of New York City, in whole dollars: ((\"federal\" . f) (\"state\" . s) (\"city\" . c)).
regular-income is everything taxed at the ordinary rates (wages, interest, short-term gains); capital-gains is long-term
capital gains (less any losses); married? is #t for a married couple filing jointly and #f for a single person.
nyc-income-tax-details shows how each was figured; income_tax.lsp says what is left out."
  (let ((lines (nyc-income-tax--lines regular-income capital-gains married?)))
    (list (cons "federal" (round (cdr (assoc "FEDERAL TAX" lines))))
          (cons "state" (round (cdr (assoc "STATE TAX" lines))))
          (cons "city" (round (cdr (assoc "CITY TAX" lines)))))))

(define (nyc-income-tax-details regular-income capital-gains married?)
  "Every step of nyc-income-taxes' arithmetic, as a table of (step, amount), in whole dollars: the state and city taxes
first, since the federal SALT deduction needs them."
  (let ((lines (nyc-income-tax--lines regular-income capital-gains married?)))
    (make-table "step" (list->vector (map car lines))
                "amount" (list->vector (map (lambda (line) (round (cdr line))) lines)))))
