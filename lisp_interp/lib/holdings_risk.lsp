; holdings_risk.lsp
; =================
; The risk of what you own: for each holding -- shares and options -- how much it gains or loses when its stock moves,
; when the market moves, when volatility changes, and as a day passes; and what the whole account gains or loses if the
; market rises or falls by some amount.
;
;   (holdings-risk positions prices [:betas b :rate r :today d])     a row for each holding, with its Greeks
;   (holdings-risk-by-underlying risk)                                the same added up for each stock, and a total
;   (holdings-scenarios risk [:moves m :vol-changes v :days n :beta-weighted flag])
;                                                                     profit or loss if the market moves
;   (schwab-holdings-risk creds [:account a :benchmark s :years n :rate r])
;                                                                     all of it from your Schwab accounts
;
; The words:
;
; - share-delta: how many shares of the stock the holding is like. 100 shares is 100; a call on 100 shares whose
;   delta is 0.5 is 50; a short call, -50. The stock rises $1, and the holding gains share-delta dollars.
; - dollar-delta: share-delta times the stock's price: what the holding gains if the stock rises 1%, times 100.
; - beta: how much the stock moves, on average, when the market (SPY) moves: a beta of 1.5 means 1.5% for the
;   market's 1%. It is the slope of the stock's weekly returns on the market's (see holdings-beta).
; - beta-dollar-delta: dollar-delta times beta, which puts every holding in the market's terms, so they add up: an
;   account whose beta-dollar-delta is $50,000 gains about $500 if the market rises 1%.
; - gamma-1%: how much share-delta changes if the stock rises 1%.
; - vega: what the holding gains if volatility rises one point (from 20% to 21%), in dollars.
; - theta: what the holding gains (usually loses) in a day, nothing else changing, in dollars.
;
; Options are valued as European options by Black-Scholes, with no dividends, at the volatility that gives their
; price now (their implied volatility). An American call on a stock that pays no dividend is worth what a European
; one is; an American put, or a call before a dividend, is worth a little more, so its Greeks here are close, not
; exact. An option whose price is below what Black-Scholes gives at any volatility (a deep in-the-money option with
; a stale price) is valued at the lowest volatility, holdings-risk-lowest-vol, as if it were worth only what it
; pays now; its note says so.
;
; Holdings other than shares, ETFs, funds, and options on stocks (bonds, cash, options on futures) are listed, with
; their market value, but have no Greeks: they count as 0.

(define holdings-risk-default-rate 0.04)        ; the interest rate for valuing options, when none is given
(define holdings-risk-lowest-vol 0.001)         ; the volatility of an option whose price is below Black-Scholes' at every volatility
(define holdings-risk-days-per-year 365.0)      ; theta is per calendar day, and the time to expiration is in years of these days
(define holdings-risk-shortest-time (/ 0.5 holdings-risk-days-per-year))   ; an option that expires today still has half a day
(define holdings-risk-option-multiplier 100)    ; shares in a stock option contract
(define holdings-risk-vol-point 0.01)           ; one point of volatility, 1%
(define holdings-risk-one-percent 0.01)
(define holdings-risk-weeks-per-year 52)

; Schwab's asset types of holdings that are shares of something: one share each.
(define holdings-risk-share-types '("EQUITY" "COLLECTIVE_INVESTMENT" "MUTUAL_FUND" "ETF"))

; An option's symbol, as Schwab writes it (the OCC's form): the stock's symbol, padded with spaces to 6 letters, the
; expiration as YYMMDD, C or P, and the strike in thousandths of a dollar in 8 digits:
;   "AAPL  261218C00200000" is a call on AAPL, expiring 2026-12-18, at a strike of 200.
(define holdings-risk--option-symbol-length 21)
(define holdings-risk--root-length 6)
(define holdings-risk--date-end 12)
(define holdings-risk--type-end 13)
(define holdings-risk--strike-thousandths 1000.0)
(define holdings-risk--century 2000)

(define (option-symbol-parts symbol)
  "The parts of an option's symbol in the OCC's form, such as \"AAPL  261218C00200000\": a list of the stock's symbol,
\"call\" or \"put\", the strike, and the expiration date. #f if symbol isn't in that form."
  (if (and (string? symbol) (= (string-length symbol) holdings-risk--option-symbol-length))
      (let ((root (string-trim (substring symbol 0 holdings-risk--root-length)))
            (yymmdd (string->number (substring symbol holdings-risk--root-length holdings-risk--date-end)))
            (letter (substring symbol holdings-risk--date-end holdings-risk--type-end))
            (strike (string->number (substring symbol holdings-risk--type-end))))
        (if (and yymmdd strike (member letter '("C" "P")))
            (list root
                  (if (equal? letter "C") "call" "put")
                  (/ strike holdings-risk--strike-thousandths)
                  (date (+ holdings-risk--century (quotient yymmdd 10000))
                        (remainder (quotient yymmdd 100) 100)
                        (remainder yymmdd 100)))
            #f))
      #f))

(define (holdings-risk--price-table prices)
  "prices as a hash table from symbol to price: prices may be one already, a table with symbol and mark columns (as
schwab-quotes gives), or a list of (symbol . price)."
  (cond ((hash-table? prices) prices)
        ((table? prices)
         (let ((found (make-hash-table)))
           (for-each (lambda (symbol mark) (hash-table-set! found symbol mark))
                     (vector->list (table-column prices "symbol"))
                     (vector->list (table-column prices "mark")))
           found))
        ((list? prices)
         (let ((found (make-hash-table)))
           (for-each (lambda (entry) (hash-table-set! found (car entry) (cdr entry))) prices)
           found))
        (else (error "holdings-risk: prices must be a hash table, a table of symbol and mark, or a list of (symbol . price), not"
                     prices))))

(define (holdings-risk--known? x)
  "#t if x is a number and not NaN (NaN is the one number not equal to itself)."
  (and (number? x) (= x x)))

(define (holdings-risk--price prices symbol)
  (let ((price (hash-table-ref prices symbol #f)))
    (if (holdings-risk--known? price) price #f)))

(define (holdings-risk--beta betas symbol)
  "symbol's beta from betas (a list of (symbol . beta)), or 1, the market's own, if it isn't there."
  (let ((found (assoc symbol betas)))
    (if (and found (number? (cdr found))) (cdr found) 1)))

(define holdings-risk-columns
  '("symbol" "kind" "underlying" "quantity" "multiplier" "price" "underlying-price" "strike" "expiration" "years"
    "implied-vol" "market-value" "share-delta" "dollar-delta" "beta" "beta-dollar-delta" "gamma-1%" "vega" "theta"
    "note"))

(define (holdings-risk--shares-row symbol quantity price beta)
  (let ((dollar-delta (* quantity price)))
    (list symbol "shares" symbol quantity 1 price price nan '() nan nan (* quantity price) quantity dollar-delta beta
          (* beta dollar-delta) 0 0 0 "")))

(define (holdings-risk--option-row symbol quantity price parts underlying-price beta rate today)
  (let* ((underlying (first parts))
         (type (second parts))
         (strike (third parts))
         (expiration (fourth parts))
         (years (max holdings-risk-shortest-time (/ (days-between today expiration) holdings-risk-days-per-year)))
         (found-vol (implied-vol price type underlying-price strike years rate))
         (no-vol? (not (holdings-risk--known? found-vol)))
         (vol (if no-vol? holdings-risk-lowest-vol found-vol))
         (contracts (* quantity holdings-risk-option-multiplier))
         (share-delta (* contracts (bsm-delta type underlying-price strike years rate vol)))
         (dollar-delta (* share-delta underlying-price)))
    (list symbol type underlying quantity holdings-risk-option-multiplier price underlying-price strike expiration years vol
          (* contracts price) share-delta dollar-delta beta (* beta dollar-delta)
          (* contracts (bsm-gamma type underlying-price strike years rate vol) underlying-price holdings-risk-one-percent)
          (* contracts (bsm-vega type underlying-price strike years rate vol))
          (* contracts (bsm-theta type underlying-price strike years rate vol))
          (if no-vol?
              "price below Black-Scholes' at every volatility: valued at the lowest"
              ""))))

(define (holdings-risk--row-option-parts row has-underlying?)
  "The parts of row's option symbol (see option-symbol-parts), with the stock's symbol taken from row's underlying
column when its table has one (has-underlying?) and it isn't empty -- an option whose symbol starts BRKB is on BRK.B,
as schwab-positions says -- or #f if row's symbol isn't an option's."
  (let ((parts (option-symbol-parts (row-ref row "symbol")))
        (underlying (if has-underlying? (row-ref row "underlying") "")))
    (if (and parts (string? underlying) (not (equal? underlying "")))
        (cons underlying (cdr parts))
        parts)))

(define (holdings-risk--other-row symbol quantity market-value note)
  (list symbol "other" symbol quantity 1 nan nan nan '() nan nan market-value 0 0 nan 0 0 0 0 note))

(define (holdings-risk positions prices &key (betas '()) (rate holdings-risk-default-rate) (today (today)))
  "A table with a row for each holding in positions (a table with symbol, asset-type and quantity columns, and
market-value for holdings that are neither shares nor options, and underlying for options whose stock isn't the start
of their symbol, as schwab-positions gives): what it is (kind: shares,
call, put, or other), its price and its stock's, and its Greeks -- share-delta, dollar-delta, beta-dollar-delta,
gamma-1%, vega and theta (see the top of holdings_risk.lsp). prices gives the price of each holding and of each
option's stock: a hash table, a table of symbol and mark (as schwab-quotes gives), or a list of (symbol . price).
betas is a list of (symbol . beta), 1 for a stock that isn't in it. rate is the interest rate for valuing options."
  (let ((prices (holdings-risk--price-table prices))
        (has-market-value? (member "market-value" (table-column-names positions)))
        (has-underlying? (member "underlying" (table-column-names positions))))
    (table-from-rows
      (map (lambda (row)
             (let* ((symbol (row-ref row "symbol"))
                    (quantity (row-ref row "quantity"))
                    (asset-type (row-ref row "asset-type"))
                    (market-value (if has-market-value? (row-ref row "market-value") nan))
                    (parts (holdings-risk--row-option-parts row has-underlying?))
                    (price (holdings-risk--price prices symbol)))
               (cond ((and (member asset-type holdings-risk-share-types) price)
                      (holdings-risk--shares-row symbol quantity price (holdings-risk--beta betas symbol)))
                     ((and (equal? asset-type "OPTION") parts price (holdings-risk--price prices (first parts)))
                      (holdings-risk--option-row symbol quantity price parts (holdings-risk--price prices (first parts))
                                                 (holdings-risk--beta betas (first parts)) rate today))
                     ((or (member asset-type holdings-risk-share-types) (equal? asset-type "OPTION"))
                      (holdings-risk--other-row symbol quantity market-value "no price for it or its stock"))
                     (else (holdings-risk--other-row symbol quantity market-value
                                                     (string-append "a holding of type " (to-string asset-type)))))))
           (table-rows positions))
      holdings-risk-columns)))

(define holdings-risk-summed-columns '("market-value" "dollar-delta" "beta-dollar-delta" "vega" "theta"))

(define (holdings-risk-by-underlying risk)
  "risk (from holdings-risk) added up for each stock: its share-delta and gamma-1% (which are in its shares, so add up
only within one stock), market-value, dollar-delta, beta-dollar-delta, vega and theta; and then a row named total,
which adds up the dollar columns for everything."
  (let* ((by-stock (table-group-by risk "underlying"
                                   (append '(("share-delta" sum "share-delta") ("gamma-1%" sum "gamma-1%"))
                                           (map (lambda (column) (list column 'sum column)) holdings-risk-summed-columns))))
         (total (table-from-rows
                  (list (append (list "total" nan nan)
                                (map (lambda (column) (vector-sum (table-column risk column))) holdings-risk-summed-columns)))
                  (table-column-names by-stock))))
    (table-append by-stock total)))

; holdings-scenarios
; ------------------
; Each holding valued again after the market moves by each of the moves (0.1 is up 10%), with volatility changed by
; each of the vol-changes (0.05 is up 5 points), and days later. With beta-weighted #t (the default), each stock moves
; by its beta times the market's move; with #f, every stock moves by the move itself. Shares gain their price times the
; stock's move; an option gains what Black-Scholes gives for it then less what it gives now (at the same implied
; volatility), so with no move, no change in volatility and no days, nothing is gained. Holdings of kind other gain
; nothing.

(define holdings-scenarios-default-moves '(-0.2 -0.1 -0.05 -0.02 0 0.02 0.05 0.1 0.2))

(define (holdings-scenarios--gain row market-move vol-change days beta-weighted rate)
  (let* ((kind (row-ref row "kind"))
         (stock-move (* market-move (if beta-weighted (row-ref row "beta") 1))))
    (cond ((equal? kind "shares") (* (row-ref row "quantity") (row-ref row "price") stock-move))
          ((member kind '("call" "put"))
           (let* ((spot (row-ref row "underlying-price"))
                  (strike (row-ref row "strike"))
                  (years (row-ref row "years"))
                  (vol (row-ref row "implied-vol"))
                  (later (max holdings-risk-shortest-time (- years (/ days holdings-risk-days-per-year))))
                  (now (bsm-price kind spot strike years rate vol))
                  (then (bsm-price kind (* spot (+ 1 stock-move)) strike later rate
                                   (max holdings-risk-lowest-vol (+ vol vol-change)))))
             (* (row-ref row "quantity") (row-ref row "multiplier") (- then now))))
          (else 0))))

(define (holdings-scenarios--column-name vol-change)
  (cond ((= vol-change 0) "gain")
        (else (format "gain, vol {:+.0f}" (/ vol-change holdings-risk-vol-point)))))

(define (holdings-scenarios risk &key (moves holdings-scenarios-default-moves) (vol-changes '(0)) (days 0)
                                      (beta-weighted #t) (rate holdings-risk-default-rate))
  "What the holdings in risk (from holdings-risk) gain, in all, if the market moves by each of moves (0.1 is up 10%),
volatility changes by each of vol-changes (0.05 is up 5 points), and days pass: a table with a market-move column and a
column of gains for each change in volatility. beta-weighted #t moves each stock by its beta times the market's move;
#f moves every stock by the market's move. rate should be the one holdings-risk used."
  (let ((rows (table-rows risk)))
    (table-from-rows
      (map (lambda (move)
             (cons move
                   (map (lambda (vol-change)
                          (reduce + (map (lambda (row)
                                           (holdings-scenarios--gain row move vol-change days beta-weighted rate))
                                         rows)
                                  0))
                        vol-changes)))
           moves)
      (cons "market-move" (map holdings-scenarios--column-name vol-changes)))))

; ---------------------------------------------------------------------------
; Betas, and all of it from Schwab
; ---------------------------------------------------------------------------

(define (holdings-beta returns market-returns)
  "The slope of returns on market-returns (two vectors of returns over the same weeks, or days): how much the stock
moves, on average, for each 1 the market moves. NaNs in either are left out."
  (let* ((both (vector-not (vector-or (vector-nan? returns) (vector-nan? market-returns))))
         (stock (vector-select returns both))
         (market (vector-select market-returns both)))
    (/ (vector-covariance stock market) (vector-variance market))))

(define (holdings-betas creds symbols &key (benchmark "SPY") (years 2) (end-date (today)))
  "A list of (symbol . beta) for each of symbols: the slope of its weekly returns over the last years on benchmark's,
from Schwab's price history. A symbol with too little history has no beta (holdings-risk then takes it as 1)."
  (let* ((start-date (date-add-years end-date (- years)))
         (weekly (lambda (symbol)
                   (catch-error (schwab-price-history creds symbol :start-date start-date :end-date end-date
                                                      :frequency "weekly")
                                (message) #f)))
         (market (weekly benchmark))
         (market-dates (table-column market "date"))
         (market-returns (vector-pct-change (table-column market "close") 1)))
    (filter (lambda (entry) (number? (cdr entry)))
            (map (lambda (symbol)
                   (let ((history (weekly symbol)))
                     (cons symbol
                           (if (and history (> (table-row-count history) holdings-risk-weeks-per-year))
                               (let* ((joined (table-join (make-table "date" market-dates "market" market-returns)
                                                         (make-table "date" (table-column history "date")
                                                                     "stock" (vector-pct-change (table-column history "close") 1))
                                                         "date")))
                                 (holdings-beta (table-column joined "stock") (table-column joined "market")))
                               #f))))
                 symbols))))

(define (holdings-risk--underlyings positions)
  "The stocks of positions' holdings: each share's symbol, and each option's stock."
  (let ((has-underlying? (member "underlying" (table-column-names positions))))
    (remove-duplicates
      (filter (lambda (x) x)
              (map (lambda (row)
                     (let ((parts (holdings-risk--row-option-parts row has-underlying?)))
                       (cond ((equal? (row-ref row "asset-type") "OPTION") (and parts (first parts)))
                             ((member (row-ref row "asset-type") holdings-risk-share-types) (row-ref row "symbol"))
                             (else #f))))
                   (table-rows positions))))))

(define (schwab-holdings-risk creds &key (account '()) (benchmark "SPY") (years 2) (rate holdings-risk-default-rate))
  "holdings-risk for what's in your Schwab accounts (or one, given by :account): the positions from schwab-positions,
prices (marks) from schwab-quotes, and betas of each stock on benchmark, from holdings-betas over the last years."
  (let* ((positions (if (null? account) (schwab-positions creds) (schwab-positions creds :account account)))
         (stocks (holdings-risk--underlyings positions))
         (symbols (remove-duplicates (append (vector->list (table-column positions "symbol")) stocks)))
         (quotes (schwab-quotes creds symbols)))
    (holdings-risk positions quotes :betas (holdings-betas creds stocks :benchmark benchmark :years years) :rate rate)))
