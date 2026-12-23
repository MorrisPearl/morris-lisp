; note_options.lsp
;
; Options on the 10-year note future (ZN), shaped for the interest-rate model.
;
; The model of interest rates (calibrate-rate-model) is fitted to SOFR futures
; options, which show how much the SHORT rate moves. A mortgage depends on
; the LONG end, and a 10-year note option says how much that moves. The
; builtins calibrate-to-note-options, calibrate-rate-model and
; note-option-comparison fit and check the model against those options:
; see "How implied volatility sets the numbers" in lisp_paths_manual.md.
; What this file does is the small step before them: the chain of options,
; as tastytrade-option-chain gives it, as the rows they read.
;
; Usage:
;   (define chain (tastytrade-option-chain creds "ZN" 12 12))
;   (define rows (note-option-rows chain))               ; (type strike days futures-price market-price)
;   (define forwards (table-column (curve-forward-rates (treasury-zero-curve (treasury-par-curve))) "forward"))
;   (define fit (calibrate-to-note-options forwards rows))
;   (cdr (assoc 'sigma2 fit))                            ; the volatility of the long end, as 0.0134
;   (note-option-comparison forwards rows 0.01 (cdr (assoc 'sigma2 fit)))   ; the model's prices and the market's
;   (note-option-rate-volatility chain)                  ; one sensible volatility of rates, for callable bonds: 0.0122

(require "yield_curves.lsp")

(define (note-option-rows chain &key (day (today)) (min-days 7) (max-days 400))
  "The options of a chain (a table, as tastytrade-option-chain gives it) as rows (type strike days futures-price
market-price) for the note-option builtins: the type \"call\" or \"put\", the strike, the days from :day (today) to the
option's expiry, the price of the future the option is on, and the price of the option, the middle of its bid and ask.
Options with no bid or no ask (no price to speak of), and those with fewer than :min-days (7) or more than :max-days
(400) days to expiry, are left out: an option of a few days is priced on the next few days' news more than on how
the rates move, and its quotes are the thinnest."
  (let ((types (table-column chain "type"))
        (strikes (table-column chain "strike"))
        (expirations (table-column chain "expiration-date"))
        (futures-prices (table-column chain "underlying-price"))
        (bids (table-column chain "bid"))
        (asks (table-column chain "ask")))
    (loop for i from 0 below (table-row-count chain)
          for days = (days-between day (vector-ref expirations i))
          when (and (> (vector-ref bids i) 0) (> (vector-ref asks i) 0) (>= days min-days) (<= days max-days))
            collect (list (string-downcase (vector-ref types i))
                          (vector-ref strikes i)
                          days
                          (vector-ref futures-prices i)
                          (/ (+ (vector-ref bids i) (vector-ref asks i)) 2.0)))))

; ---------------------------------------------------------------------------
; One volatility of rates, for callable bonds
; ---------------------------------------------------------------------------
;
; callable-bond-value, callable-bond-oas, and baby-bond-screen take a :volatility, how much the short rate moves in a
; year. The options nearest the money say what the market expects, roughly, in three steps:
;   price volatility   the volatility the option's price implies, in points of the future's price a year
;   yield volatility   that over the future's price and the note's duration: how much the note's yield moves
;   rate volatility    a little more than that, because the short rate is pulled back toward the curve, so a move of it
;                      moves longer yields by less. On the tree of rates, when the short rate moves by 1 the price of a
;                      bond of duration D moves by (1 - e^(-reversion D)) / reversion, where a yield's move of 1 moves
;                      it by D.
; It is a rough number: these options last months, and a bond may be called years from now.

(define note-option-usual-days 90)            ; the options used are those that expire nearest to three months from now
(define note-option-usual-reversion 0.03)     ; how fast the short rate is pulled back, as callable-bond-value has it
(define note-option--any-volatility 0.01)     ; (note-option-comparison needs the model's volatilities and some paths for
(define note-option--fewest-paths 2)          ; the model's prices, which aren't used here)
(define note-option--basis-points-per-unit 10000)

(define (note-option--nearest rows distance)
  "Those of rows for which (distance row) is smallest: one, or several that tie."
  (let ((smallest (apply min (map distance rows))))
    (filter (lambda (row) (= (distance row) smallest)) rows)))

(define (note-option--at-the-money rows days)
  "Of the rows note-option-rows makes, those that expire nearest to days from now, at the strike nearest the future's
price: a call and a put, usually."
  (note-option--nearest (note-option--nearest rows (lambda (row) (abs (- (third row) days))))
                        (lambda (row) (abs (- (second row) (fourth row))))))

(define (note-option-volatilities chain &key (day (today)) (days note-option-usual-days) (curve '())
                                              (reversion note-option-usual-reversion))
  "What the options of a chain (as tastytrade-option-chain gives it, for \"ZN\") nearest the money, and nearest to :days
(90) from expiry, say about how much rates move: a table with a row for each option, a call and a put usually, and the
steps from its price to a volatility of the short rate (see above): type, strike, days, futures-price, market-price,
price-volatility (points a year), duration, yield-volatility, and rate-volatility (decimals: 0.012 is 1.2 points a
year). :curve is the Treasury's curve of forward rates (curve-forward-rates), downloaded if it isn't given; :reversion
is how fast the short rate is pulled back to it."
  (let ((rows (note-option-rows chain :day day)))
    (when (null? rows)
      (error "note-option-volatilities: the chain has no option with a bid and an ask, a week to 400 days from expiry"))
    (let* ((forwards (if (null? curve) (curve-forward-rates (treasury-zero-curve (treasury-par-curve))) curve))
           (compared (note-option-comparison forwards (note-option--at-the-money rows days)
                                             note-option--any-volatility note-option--any-volatility
                                             :n-paths note-option--fewest-paths))
           (duration (table-column compared "duration"))
           (yield-volatility (/ (table-column compared "market-yield-vol") note-option--basis-points-per-unit))
           (price-move (if (= reversion 0)               ; for a move of 1 in the short rate
                           duration
                           (/ (- 1 (exp (- (* reversion duration)))) reversion))))
      (make-table "type" (table-column compared "type")
                  "strike" (table-column compared "strike")
                  "days" (table-column compared "days")
                  "futures-price" (table-column compared "futures-price")
                  "market-price" (table-column compared "market-price")
                  "price-volatility" (table-column compared "market-vol")
                  "duration" duration
                  "yield-volatility" yield-volatility
                  "rate-volatility" (/ (* yield-volatility duration) price-move)))))

(define (note-option-rate-volatility chain &key (day (today)) (days note-option-usual-days) (curve '())
                                                 (reversion note-option-usual-reversion))
  "How much the short rate moves in a year (a decimal: 0.012 is 1.2 points), as options on the 10-year note future have
it: the average rate-volatility of note-option-volatilities, which has the same arguments and shows the options used. It
is the :volatility for baby-bond-screen, callable-bond-value, and callable-bond-oas."
  (let* ((volatilities (table-column (note-option-volatilities chain :day day :days days :curve curve :reversion reversion)
                                     "rate-volatility"))
         (known (filter (lambda (volatility) (= volatility volatility)) (vector->list volatilities))))
    (when (null? known)
      (error "note-option-rate-volatility: the options' prices imply no volatility: they are below what exercising them now would pay"))
    (vector-mean (list->vector known))))
