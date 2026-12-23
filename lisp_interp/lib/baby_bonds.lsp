; baby_bonds.lsp
;
; "Baby bonds": notes and debentures that a company sells in $25 pieces and lists on the New York Stock Exchange or
; Nasdaq, so that they trade like stocks, mostly among individuals. Ford's 6.20% Notes due 2059 are one (F/PRB, at
; Schwab). Institutions seldom bother with them -- an issue is a few hundred million dollars, and trades a few
; hundred thousand a day -- so their prices are set by people who look mostly at the coupon, and can be out of line
; with what the same company's other bonds pay. See "Baby bonds" in lisp_library_reference.md.
;
; THE LIST is Nasdaq's directory of every security listed on a United States exchange
; (nasdaqtrader.com, nasdaqtraded.txt, no key needed): a baby bond's name there says what it is -- "Ford Motor
; Company 6.20% Notes due June 1, 2059" -- so its issuer, coupon, maturity, and rank are read from it.
;
; THE PRICES are Schwab's (schwab-quote-details): the last price, the bid and ask while the market is open, the
; average volume, and the dates of the interest payments -- the last declared, and its ex-date -- from which the
; payments still to come are laid out. Schwab's description has the exact maturity.
;
; THE YIELDS. A baby bond trades "flat": its price includes the interest earned since the last payment, and falls
; by the payment on the ex-date. So the yields here are of the price as it is, against the payments that a buyer
; today would get:
;   current yield        the coupon over the price
;   yield to maturity    the yield (compounded as often as it pays) that makes the payments to maturity worth the price
;   yield if called      nearly all baby bonds may be called at $25 (or a little more, for a few years) -- most five
;                        years after they are sold -- and a company calls a bond when it can borrow for less, which is
;                        when the bond is worth more than its call price. When it can first be called, and at what
;                        price, is read from the prospectus the bond was sold with (baby-bond-terms, in
;                        lisp_baby_bond_terms.py): this is the yield if it is called then (or at its next payment, if
;                        it can be called now), for one priced above its call price. For a bond whose prospectus
;                        isn't found, or says no call, it is the yield if called at its next payment: the worst case.
;   yield to worst       the lower of the two
;   spread to worst      how much more than Treasuries it pays, in basis points: the z-spread (as bond-z-spread has it,
;                        in yield_curves.lsp) of the payments to the worst date over the Treasury's curve of today
;
; THE CALL'S COST. The company's right to call the bond is an option the holder has sold it, and part of the bond's
; spread only pays for that. baby-bond-oas values the bond on a tree of rates (callable-bond-oas, in lisp_rates.py):
;   OAS                  the option-adjusted spread: what it pays over Treasuries for the company's credit, and for
;                        being hard to sell, once the option is paid for. Compare bonds by this
;   option cost          the spread to maturity less the OAS: what the option costs the holder, in basis points a year
;
; RANK. "Senior" notes are paid before "subordinated" ones if the company fails, and those before "junior
; subordinated" ones, whose interest the company can usually put off for up to five or ten years. "Reset" and
; "fixed-to-floating" issues pay their coupon only until a date and then a rate set from Treasury or SOFR rates;
; their yields here are as if the coupon stayed as it is, and they have no OAS: the option on a coupon that follows
; rates is worth much less, and isn't modeled.
;
; Usage:
;   (baby-bond-list)                                  ; every baby bond listed, from Nasdaq's directory
;   (baby-bond-screen creds)                          ; with prices and yields, the highest spread to worst first
;   (baby-bond-screen creds :calls '(("F/PRB" . 2024-06-01)))       ; calls you know, not the prospectuses'
;   (baby-bond-terms creds "Ford Motor Company 6.20% Notes due June 1, 2059" "F/PRB")   ; what the prospectus says

(define baby-bond-directory-url "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt")
(define baby-bond-par 25)                   ; what a baby bond pays back at maturity, or when it is called
(define baby-bond--settlement-days 1)       ; a trade settles the next business day (one day, here)
(define baby-bond--days-per-year 365.25)
(define baby-bond--lowest-yield -0.5)       ; the yields and spreads are looked for between these
(define baby-bond--highest-yield 2.0)
(define baby-bond--tolerance 1e-9)
(define baby-bond--basis-points-per-unit 10000)
(define baby-bond--curve-months 840)        ; the Treasury curve is laid out for 70 years (and flat after 30)
(define baby-bond--treasury-days 14)        ; the Treasury's latest curve, of the last two weeks
(define baby-bond--directory-cache-hours 12)
(define baby-bond-rate-volatility 0.012)    ; for the OAS: how much the short rate moves in a year (one standard deviation).
                                            ; The 10-year yield then moves about 1 point a year, near what options on the
                                            ; 10-year note future said in October 2026. For today's, use
                                            ; note-option-rate-volatility (note_options.lsp)
(define baby-bond--volume-days 30)          ; the dollars traded a day are averaged over the last 30 days

; ---------------------------------------------------------------------------
; 1. The list, from Nasdaq's directory
; ---------------------------------------------------------------------------

(define baby-bond--debt-words "(?i)\\b(notes|debentures|bonds)\\b.*\\bdue\\b")
(define baby-bond--coupon-pattern "(\\d+(?:\\.\\d+)?)\\s*%")
(define baby-bond--due-pattern "(?i)\\bdue\\s+(?:([A-Za-z]+)\\s+(?:(\\d{1,2}),?\\s+)?)?(\\d{4})")

(define (baby-bond-debt-name? name)
  "Whether a security's name is a baby bond's: notes, debentures, or bonds, with a date they are due, and not a
preferred stock (some funds list \"Term Preferred Shares due 2028\", which are stock)."
  (and (regex-search baby-bond--debt-words name)
       (not (regex-search "(?i)preferred" name))))

(define (baby-bond-rank name)
  "Where a baby bond stands if the company fails, from its name: \"senior secured\" (mortgage bonds, secured by a
utility's plant), \"junior subordinated\", \"subordinated\", or \"senior\" (notes and debentures that say none of
these are a company's senior unsecured debt)."
  (cond ((regex-search "(?i)mortgage\\s+bonds|\\bsecured\\b" name) "senior secured")
        ((regex-search "(?i)junior\\s+subordinated" name) "junior subordinated")
        ((regex-search "(?i)subordinated" name) "subordinated")
        (else "senior")))

(define (baby-bond-kind name)
  "Whether a baby bond's coupon stays as it is (\"fixed\") or is reset from a date (\"reset\", \"fixed-to-floating\"),
from its name."
  (cond ((regex-search "(?i)float" name) "fixed-to-floating")
        ((regex-search "(?i)reset" name) "reset")
        (else "fixed")))

(define (baby-bond-issuer name)
  "The company, from a baby bond's name: what comes before its coupon (\"Ford Motor Company\"), or before \"Notes\",
\"Debentures\", or the series."
  (let* ((found (regex-search "^(.*?)(?:\\s*-\\s*|\\s+)(?:\\d+(?:\\.\\d+)?\\s*%|\\d{4} Series|Series|Junior|Subordinated|Senior|Notes|Debentures)" name))
         (issuer (if found (second found) name)))
    (string-trim (regex-replace "(?i)[\\s,-]+((first|collateral trust)\\s+mortgage\\s+bonds[\\s,]*)?$" issuer ""))))

(define (baby-bond-coupon name)
  "The coupon in a baby bond's name, as a decimal (0.062 for 6.20%), or NaN if the name has none."
  (let ((found (regex-search baby-bond--coupon-pattern name)))
    (if found (/ (string->number (second found)) 100) nan)))

(define baby-bond--month-names '("january" "february" "march" "april" "may" "june" "july" "august" "september"
                                 "october" "november" "december"))

(define (baby-bond-due name)
  "When a baby bond is due, from its name: (year . date), the date if the name gives the day (\"due June 1, 2059\"),
or else '() (\"due 2059\", \"due June 2070\")."
  (let ((found (regex-search baby-bond--due-pattern name)))
    (if (not found)
        '()
        (let* ((year (string->number (fourth found)))
               (month-name (second found))            ; ('() when the name gives only the year)
               (day (third found))                    ; ('() when it gives no day)
               (month (and (not (null? month-name)) (not (null? day))
                           (member (string-downcase month-name) baby-bond--month-names))))
          (cons year (if (and month (not (null? month)))
                         (date year (- 13 (length month)) (string->number day))
                         '()))))))

(define (baby-bond-schwab-symbol symbol)
  "A symbol of Nasdaq's directory as Schwab's market data has it: F$B, Ford's notes listed as a preferred class, is
F/PRB."
  (string-replace symbol "$" "/PR"))

(define (baby-bond-list &key (cache-hours baby-bond--directory-cache-hours))
  "Every baby bond listed on a United States exchange, from Nasdaq's directory: a table of ticker (Schwab's form),
issuer, name, coupon (a decimal), due-year, rank, kind, and exchange (Nasdaq's letter: N the New York Stock
Exchange, Q Nasdaq, P NYSE Arca, ...)."
  (let* ((directory (http-get-csv baby-bond-directory-url #t cache-hours :separator "|"
                                  :text '("Symbol" "Security Name" "Test Issue" "Listing Exchange")))
         (rows (filter (lambda (row)
                         (and (equal? (row-ref row "Test Issue") "N")
                              (baby-bond-debt-name? (row-ref row "Security Name"))))
                       (table-rows directory))))
    (table-from-rows
     (map (lambda (row)
            (let ((name (row-ref row "Security Name")))
              (list (baby-bond-schwab-symbol (row-ref row "Symbol")) (baby-bond-issuer name) name
                    (baby-bond-coupon name)
                    (let ((due (baby-bond-due name))) (if (null? due) nan (car due)))
                    (baby-bond-rank name) (baby-bond-kind name) (row-ref row "Listing Exchange"))))
          rows)
     (list "ticker" "issuer" "name" "coupon" "due-year" "rank" "kind" "exchange"))))

; ---------------------------------------------------------------------------
; 2. The payments still to come, and the yields
; ---------------------------------------------------------------------------

(define (baby-bond--day value)
  "A date from a table cell, or '() for a missing one."
  (if (date? value) value '()))

(define (baby-bond-maturity description due-year due-date pay-date payments-a-year)
  "A baby bond's maturity: the date in Schwab's description (\"... 06/01/2059 PFD\"), or the day its name gives, or
else the last payment date of the year it is due, stepping from a payment date (pay-date) by the months between
payments."
  (let ((in-description (regex-search "(\\d{2})/(\\d{2})/(\\d{4})" description)))
    (cond (in-description (date (string->number (fourth in-description)) (string->number (second in-description))
                                (string->number (third in-description))))
          ((not (null? due-date)) due-date)
          ((and (not (null? pay-date)) (> payments-a-year 0))
           (let ((months-apart (/ 12 payments-a-year)))
             (let loop ((day pay-date))
               (if (> (date-year (date-add-months day months-apart)) due-year) day
                   (loop (date-add-months day months-apart))))))
          (else (date due-year 12 31)))))

(defstruct baby-bond-payment
  day       ; the day it is paid
  amount)   ; dollars a share: the interest, and at the end the $25 too

(define (baby-bond-payments end coupon payments-a-year pay-date ex-date trade-date &key (pays-back baby-bond-par))
  "The payments that one who buys on trade-date gets, to end (the maturity, or a call), a list of baby-bond-payment:
the interest on each payment date, stepping by the months between payments from pay-date (the latest declared),
and pays-back with the last. The declared payment is left out if trade-date is on or after its ex-date: the
seller gets it."
  (let* ((months-apart (/ 12 payments-a-year))
         (interest (/ (* baby-bond-par coupon) payments-a-year))
         (first-day (if (or (null? ex-date) (< trade-date ex-date)) pay-date (date-add-months pay-date months-apart)))
         ; (the payment dates before the end; the interest of the last period is paid with the principal, all of
         ; it if the end is a payment date, the part up to it if a call falls between payment dates)
         (days (let loop ((day first-day) (days '()))
                 (if (>= day end) (reverse days) (loop (date-add-months day months-apart) (cons day days)))))
         (last-paid (if (null? days) (date-add-months first-day (- months-apart)) (car (last days))))
         (stub (* interest (/ (days-between last-paid end)
                              (days-between last-paid (date-add-months last-paid months-apart))))))
    (append (map (lambda (day) (make-baby-bond-payment :day day :amount interest)) days)
            (list (make-baby-bond-payment :day end :amount (+ pays-back stub))))))

(define (baby-bond--years payments settlement)
  "How many years from settlement each payment is paid, as a vector."
  (list->vector (map (lambda (p) (/ (days-between settlement (baby-bond-payment-day p)) baby-bond--days-per-year))
                     payments)))

(define (baby-bond--solve worth price)
  "The rate at which (worth rate) is price, where worth falls as the rate rises: found by halving the range from
baby-bond--lowest-yield to baby-bond--highest-yield. NaN if no rate there gives the price."
  (if (or (< (worth baby-bond--lowest-yield) price) (> (worth baby-bond--highest-yield) price))
      nan
      (let loop ((low baby-bond--lowest-yield) (high baby-bond--highest-yield))
        (let ((middle (/ (+ low high) 2)))
          (cond ((< (- high low) baby-bond--tolerance) middle)
                ((> (worth middle) price) (loop middle high))
                (else (loop low middle)))))))

(define (baby-bond-yield payments price settlement payments-a-year)
  "The yield, compounded payments-a-year times a year, that makes the payments worth price on settlement."
  (let ((years (baby-bond--years payments settlement))
        (amounts (list->vector (map baby-bond-payment-amount payments))))
    (baby-bond--solve (lambda (y) (vector-sum (* amounts (expt (+ 1 (/ y payments-a-year)) (- (* payments-a-year years))))))
                      price)))

(define (baby-bond--flows payments settlement)
  "The payments as a table of years (from settlement) and amount, as the functions of bonds on a curve take them."
  (make-table "years" (baby-bond--years payments settlement)
              "amount" (list->vector (map baby-bond-payment-amount payments))))

(define (baby-bond-z-spread curve payments price settlement)
  "The spread over the zero rates of curve (a curve of forward rates, as curve-forward-rates makes; continuously
compounded, as in bond-z-spread) that makes the payments worth price on settlement."
  (let ((flows (baby-bond--flows payments settlement)))
    (baby-bond--solve (lambda (spread) (bond-curve-value curve flows :spread spread)) price)))

(defstruct baby-bond-yields
  current          ; the coupon over the price
  to-maturity      ; the yield to maturity
  if-called        ; the yield if called (see the top of the file), or NaN if a call isn't the worse case
  to-worst         ; the lower of the two
  worst-date       ; the date of the worst case: the maturity, or the call
  spread-to-worst  ; the z-spread over Treasuries of the payments to the worst date
  spread-to-maturity)

(define (baby-bond-measures price coupon maturity payments-a-year pay-date ex-date trade-date curve
                            &key (call-date '()) (call-price baby-bond-par))
  "A baby bond's yields (a baby-bond-yields) at price, bought on trade-date, on the Treasury curve (a curve of forward
rates): see the top of the file. call-date is its first call date, if known, and call-price (dollars) what it is called
at; without a date, a bond priced above the call price is taken to be called at its next payment."
  (let* ((settlement (date-add-days trade-date baby-bond--settlement-days))
         (to-maturity (baby-bond-payments maturity coupon payments-a-year pay-date ex-date trade-date))
         (next-paid (baby-bond-payment-day (car to-maturity)))
         (call-day (cond ((null? call-date) next-paid)
                         ((< call-date next-paid) next-paid)
                         (else call-date)))
         (callable? (and (> price call-price) (< call-day maturity)))
         (to-call (if callable? (baby-bond-payments call-day coupon payments-a-year pay-date ex-date trade-date
                                                    :pays-back call-price)
                      '()))
         (maturity-yield (baby-bond-yield to-maturity price settlement payments-a-year))
         (call-yield (if callable? (baby-bond-yield to-call price settlement payments-a-year) nan))
         (call-worse? (and callable? (< call-yield maturity-yield)))
         (worst (if call-worse? to-call to-maturity)))
    (make-baby-bond-yields
     :current (/ (* coupon baby-bond-par) price)
     :to-maturity maturity-yield
     :if-called call-yield
     :to-worst (if call-worse? call-yield maturity-yield)
     :worst-date (if call-worse? call-day maturity)
     :spread-to-worst (baby-bond-z-spread curve worst price settlement)
     :spread-to-maturity (baby-bond-z-spread curve to-maturity price settlement))))

(define (baby-bond-oas price coupon maturity payments-a-year pay-date ex-date trade-date curve call-date
                       &key (call-price baby-bond-par) (volatility baby-bond-rate-volatility))
  "A baby bond's option-adjusted spread over Treasuries, a decimal (see the top of the file): the arguments are
baby-bond-measures', with call-date the first date the company may call it, at call-price (dollars), then or on any
payment date after. volatility is how much rates move in a year. NaN if no spread gives the price."
  (let ((settlement (date-add-days trade-date baby-bond--settlement-days)))
    (callable-bond-oas curve
                       (baby-bond--flows (baby-bond-payments maturity coupon payments-a-year pay-date ex-date trade-date)
                                         settlement)
                       (max 0 (/ (days-between settlement call-date) baby-bond--days-per-year))
                       call-price price :volatility volatility)))

; ---------------------------------------------------------------------------
; 3. The screen
; ---------------------------------------------------------------------------

(define (baby-bond-treasury-curve)
  "The Treasury's curve of today (its latest in the last two weeks), as a curve of forward rates for 70 years:
flat beyond the 30-year bond, as the curve's discount factors are."
  (let ((today-date (today)))
    (curve-forward-rates (treasury-zero-curve (treasury-par-curve :start-date (date-add-days today-date (- baby-bond--treasury-days))
                                                                  :end-date today-date))
                         :months baby-bond--curve-months)))

(define (baby-bond--percent x)
  "A fraction as a percent, to a hundredth: NaN stays NaN."
  (if (= x x) (/ (round (* 10000 x)) 100) nan))

(define (baby-bond--basis-points x)
  "A fraction in basis points, whole: NaN stays NaN."
  (if (= x x) (round (* baby-bond--basis-points-per-unit x)) nan))

(define baby-bond-screen-columns
  (list "ticker" "issuer" "coupon %" "maturity" "rank" "kind" "price" "current yield %" "yield to maturity %"
        "yield if called %" "yield to worst %" "worst date" "spread to worst" "spread to maturity" "option cost" "OAS"
        "dollar volume a day" "bid" "ask" "spread %" "ex-date" "name" "first call" "call price" "calls from"))

(define (baby-bond--screen-value row column)
  "A row of the screen's value in the column named."
  (list-ref row (position column baby-bond-screen-columns)))

(define (baby-bond-dollar-volume creds ticker)
  "The dollars of a baby bond traded a day, on average over the last baby-bond--volume-days days, from Schwab's daily
prices (its quotes' average volume is 0 for most notes): NaN if Schwab has none."
  (catch-error
   (let ((history (schwab-price-history creds ticker :start-date (date-add-days (today) (- baby-bond--volume-days)))))
     (if (= (table-row-count history) 0)
         nan
         (vector-mean (* (table-column history "close") (table-column history "volume")))))
   (message)
   nan))

(define (baby-bond-screen-row bond details curve trade-date calls dollar-volume &key (calls-from 'given)
                                                                                  (volatility baby-bond-rate-volatility))
  "A row of the screen: bond is a row of baby-bond-list, details a row of schwab-quote-details for it, calls an
association list of ticker -> first call date, or ticker -> (first call date, call price in percent of $25), and
dollar-volume the dollars it trades a day; calls-from says where the calls came from ('prospectus or 'given),
and volatility is the OAS's. The OAS is NaN if the first call isn't known, or the coupon isn't fixed. '()
if it can't be priced (no price, or no payment dates)."
  (let* ((ticker (row-ref bond "ticker"))
         (price (row-ref details "last"))
         (payments-a-year (row-ref details "payments-a-year"))
         (pay-date (baby-bond--day (row-ref details "pay-date")))
         (coupon (let ((named (row-ref bond "coupon")))
                   (if (= named named) named (/ (row-ref details "paid-a-year") baby-bond-par)))))
    (if (or (not (= price price)) (null? pay-date) (not (> payments-a-year 0)) (not (= coupon coupon)))
        '()
        (let* ((due (baby-bond-due (row-ref bond "name")))
               (maturity (baby-bond-maturity (row-ref details "description") (row-ref bond "due-year")
                                             (if (null? due) '() (cdr due)) pay-date payments-a-year))
               (call (assoc ticker calls))
               (call-date (cond ((not call) '()) ((pair? (cdr call)) (cadr call)) (else (cdr call))))
               (call-price (if (and call (pair? (cdr call)))
                               (* baby-bond-par (/ (caddr call) 100))
                               baby-bond-par))
               (ex-date (baby-bond--day (row-ref details "ex-date")))
               (yields (baby-bond-measures price coupon maturity payments-a-year pay-date ex-date trade-date curve
                                           :call-date call-date :call-price call-price))
               (oas (if (or (null? call-date) (not (equal? (row-ref bond "kind") "fixed")))
                        nan
                        (baby-bond-oas price coupon maturity payments-a-year pay-date ex-date trade-date curve call-date
                                       :call-price call-price :volatility volatility)))
               (bid (row-ref details "bid"))
               (ask (row-ref details "ask")))
          (list ticker (row-ref bond "issuer") (baby-bond--percent coupon) maturity (row-ref bond "rank")
                (row-ref bond "kind") price
                (baby-bond--percent (baby-bond-yields-current yields))
                (baby-bond--percent (baby-bond-yields-to-maturity yields))
                (baby-bond--percent (baby-bond-yields-if-called yields))
                (baby-bond--percent (baby-bond-yields-to-worst yields))
                (baby-bond-yields-worst-date yields)
                (baby-bond--basis-points (baby-bond-yields-spread-to-worst yields))
                (baby-bond--basis-points (baby-bond-yields-spread-to-maturity yields))
                (baby-bond--basis-points (- (baby-bond-yields-spread-to-maturity yields) oas))
                (baby-bond--basis-points oas)
                (if (= dollar-volume dollar-volume) (round dollar-volume) nan)
                bid ask
                (if (and (= bid bid) (= ask ask) (> bid 0)) (baby-bond--percent (/ (- ask bid) (/ (+ ask bid) 2))) nan)
                (or ex-date nan)
                (row-ref bond "name")
                (if (null? call-date) nan call-date)
                call-price
                (cond ((not call) "none") ((eq? calls-from 'prospectus) "prospectus") (else "given")))))))

(define (baby-bond-prospectus-calls creds bonds)
  "The first call of each of the bonds (rows of baby-bond-list), read from its prospectus (baby-bond-terms): an
association list of ticker -> (date, call price in percent of $25), for those whose prospectus says one. Reading a
prospectus the first time takes a second or two; they are kept for a week."
  (let ((calls '()))
    (dolist (bond bonds)
      (let ((first-call (catch-error
                         (hash-table-ref (baby-bond-terms creds (row-ref bond "name") (row-ref bond "ticker")) "first call")
                         (message)
                         '())))
        (unless (null? first-call)
          (push (cons (row-ref bond "ticker") first-call) calls))))
    (reverse calls)))

(define (baby-bond-screen creds &key (calls 'prospectus) (least-volume 0) (ranks '()) (fixed-only #f)
                                (volatility baby-bond-rate-volatility))
  "Every baby bond listed (baby-bond-list), priced from Schwab (schwab-quote-details), with its yields and its spread
over Treasuries (see the top of the file), the highest spread to worst first: a table of ticker, issuer, coupon %,
maturity, rank, kind, price, current yield %, yield to maturity %, yield if called %, yield to worst %, worst date,
spread to worst and spread to maturity (basis points), option cost and OAS (basis points; NaN for a bond whose first
call isn't known, or whose coupon isn't fixed), dollar volume a day, bid, ask and spread % (while the market
is open), ex-date (of the latest payment declared), name, first call and call price (the date and dollars of the
call the yield if called is to), and calls from (\"prospectus\", \"given\", or \"none\"). calls is 'prospectus (the
default) to read each bond's first call from its prospectus (baby-bond-prospectus-calls), or an association list of
ticker -> first call date (or -> (date, price in percent of $25)), for those you know; least-volume leaves out those that trade fewer dollars a day; ranks keeps only those of
the ranks listed (\"senior\", \"subordinated\", \"junior subordinated\"); fixed-only leaves out the reset and
fixed-to-floating ones; volatility, for the OAS, is how much rates move in a year (0.012 is 1.2 points)."
  (let* ((bonds (filter (lambda (bond)
                          (and (or (null? ranks) (member (row-ref bond "rank") ranks))
                               (or (not fixed-only) (equal? (row-ref bond "kind") "fixed"))))
                        (table-rows (baby-bond-list))))
         (quotes (schwab-quote-details creds (map (lambda (bond) (row-ref bond "ticker")) bonds)))
         (call-list (if (eq? calls 'prospectus) (baby-bond-prospectus-calls creds bonds) calls))
         (details-of (make-hash-table))
         (curve (baby-bond-treasury-curve))
         (trade-date (today)))
    (dolist (details (table-rows quotes))
      (hash-table-set! details-of (row-ref details "symbol") details))
    (let* ((rows (filter (lambda (row) (not (null? row)))
                         (map (lambda (bond)
                                (let ((details (hash-table-ref details-of (row-ref bond "ticker") '())))
                                  (if (null? details)
                                      '()
                                      (baby-bond-screen-row bond details curve trade-date call-list
                                                            (let ((average (row-ref details "average-volume")))
                                                              (if (> average 0)
                                                                  (* average (row-ref details "last"))
                                                                  (baby-bond-dollar-volume creds (row-ref bond "ticker"))))
                                                            :calls-from (if (eq? calls 'prospectus) 'prospectus 'given)
                                                            :volatility volatility))))
                              bonds)))
           (traded (filter (lambda (row) (or (= least-volume 0) (>= (baby-bond--screen-value row "dollar volume a day") least-volume))) rows))
           (spread-of (lambda (row) (let ((spread (baby-bond--screen-value row "spread to worst"))) (if (= spread spread) spread -1e9)))))
      (table-from-rows (sort traded spread-of :descending #t) baby-bond-screen-columns))))
