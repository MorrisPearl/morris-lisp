; covered_calls.lsp
;
; Which stocks have calls worth selling against shares of them? See "Covered calls" in lisp_library_reference.md.
;
; A covered call is a call sold by someone who owns the shares. The buyer pays a premium now, and if the stock is above
; the strike when the call expires, takes the shares at the strike. So the seller keeps all of the loss if the stock falls,
; less the premium, and none of the gain above the strike. A fat premium is mostly the sign of a stock that moves a lot:
; ranking by premium finds the riskiest stocks, not the best-paid calls.
;
; What can make a call worth selling is that it is priced for more movement (its implied volatility) than the stock makes
; (its actual volatility). covered-call-screen ranks by the one over the other, and checks the rest:
;
;   no earnings report before it expires, since a call that spans one is dear for a good reason
;   no ex-dividend day before it expires, since the buyer may take the shares early, for the dividend
;   a bid and an ask close together, and open interest, so that it can be sold, and bought back, near its price
;   a call near the delta asked for (0.30 is about a 30% chance of being above the strike at the end)
;
; It asks Schwab for each stock's calls and its daily prices, two requests a stock, so choose the stocks first, with
; company-screen: stocks you would be content to own anyway, and to sell at the strike.
;
;   (define stocks (company-screen creds))
;   (define calls (covered-call-screen creds (company-screen-candidates stocks)))
;   (show-covered-calls calls)
;   (covered-call-screen creds stocks :tickers '("MSFT" "KO"))        ; the calls on stocks you own
;
; Nothing here sends an order. option-spreads and option-position-orders (option_spreads.lsp) go on from one stock.

; ---------------------------------------------------------------------------
; What the screen asks for
; ---------------------------------------------------------------------------

(define covered-calls-delta 0.30)                    ; the call sold is the one with its delta nearest this,
(define covered-calls-delta-slack 0.10)              ; and no further from it than this
(define covered-calls-least-days 21)                 ; the monthly expiration at least this many days from now
(define covered-calls-least-volatility-ratio 1.1)    ; implied over actual volatility
(define covered-calls-most-spread 15)                ; the ask less the bid, in percent of the middle
(define covered-calls-least-open-interest 100)
(define covered-calls-volatility-moves 60)           ; the actual volatility is of the latest 60 daily moves (under three months,
                                                     ; so that they span one earnings report at most)
(define covered-calls-least-moves 30)                ; and needs this many of them
(define covered-calls-history-days 100)              ; the calendar days of prices asked for, to have that many moves
(define covered-calls-trading-days-a-year 252)
(define covered-calls-days-a-year 365)
(define covered-calls-seconds-a-stock 0.9)           ; about how long Schwab takes to answer for one
(define covered-calls-most-stocks 500)               ; more than this many are refused: choose some first

(define covered-calls-some-friday (date 2026 1 2))
(define covered-calls-first-third-friday 15)         ; the third Friday of a month is from the 15th to the 21st

(define (covered-calls--third-friday year month)
  (let ((day (date year month covered-calls-first-third-friday)))
    (date-add-days day (mod (- (days-between covered-calls-some-friday day)) 7))))

(define (covered-call-expiration &key (least-days covered-calls-least-days) (from (today)))
  "The monthly expiration at least least-days after from: the third Friday of a month, or the trading day before it when the
market is closed that day. Monthly options trade the most, so their bids and asks are closest together."
  (let loop ((month-start (date (date-year from) (date-month from) 1)))
    (let* ((friday (covered-calls--third-friday (date-year month-start) (date-month month-start)))
           (expiration (if (trading-day? friday) friday (add-trading-days friday -1))))
      (if (>= (days-between from expiration) least-days)
          expiration
          (loop (date-add-months month-start 1))))))

; ---------------------------------------------------------------------------
; How much the stock has moved
; ---------------------------------------------------------------------------

(define (covered-calls--earnings-move? day earnings)
  "Whether the move that ended on the day has the earnings report in it: the report's day, or the trading day after, since many
report after the close."
  (and (not (null? earnings)) (>= day earnings) (<= day (add-trading-days earnings 1))))

(define (covered-call-actual-volatility prices &key (earnings '()) (moves covered-calls-volatility-moves))
  "The stock's volatility over its latest daily moves, as a year's (0.25 is 25%): the standard deviation of the moves of
prices, a table of date and close, oldest first. The moves on its earnings report (a date, or '()) and the day after are left
out, because the calls it is compared with expire before the next report. NaN with too few moves."
  (let* ((closes (table-column prices "close"))
         (days (table-column prices "date"))
         (count (vector-length closes))
         (first-move (max 1 (- count moves)))
         (ordinary '()))
    (do ((place first-move (+ place 1))) ((>= place count))
      (unless (covered-calls--earnings-move? (vector-ref days place) earnings)
        (push (log (/ (vector-ref closes place) (vector-ref closes (- place 1)))) ordinary)))
    (if (< (length ordinary) covered-calls-least-moves)
        nan
        (* (sqrt covered-calls-trading-days-a-year) (vector-stdev (list->vector ordinary))))))

; ---------------------------------------------------------------------------
; One stock
; ---------------------------------------------------------------------------

(define (covered-calls--missing? number)
  "Whether the number is NaN, which is the only number not equal to itself."
  (not (= number number)))

(defstruct covered-call-limits        ; what a call must pass (see the top of the file)
  delta least-volatility-ratio most-spread least-open-interest allow-earnings allow-dividends)

(define covered-call-columns
  '("ticker" "name" "price" "strike" "expiration" "bid" "ask" "delta" "premium %" "premium % a year" "if called %" "breakeven"
    "implied volatility %" "actual volatility %" "volatility ratio" "bid-ask %" "open interest"
    "next earnings" "next ex-dividend" "value rank" "quality rank" "momentum rank" "fails"))

(define (covered-calls--date value)
  "A cell of the table as a date: a date already, YYYY-MM-DD text (as a saved screen has it), or '()."
  (if (string? value) (string->date value) value))

(define (covered-calls--by? day expiration)
  "Whether the day (a date, or '()) is known, and no later than the expiration."
  (and (not (null? day)) (<= day expiration)))

(define (covered-calls--known-problems stock expiration limits)
  "What is wrong with selling a call on the stock (a row of company-screen) that can be told without its options: a list of text."
  (filter (lambda (problem) problem)
    (list (and (not (equal? (row-ref stock "options") 1)) "no options")
          (and (not (covered-call-limits-allow-earnings limits))
               (covered-calls--by? (covered-calls--date (row-ref stock "next earnings")) expiration)
               "earnings before it expires")
          (and (not (covered-call-limits-allow-dividends limits))
               (covered-calls--by? (covered-calls--date (row-ref stock "next ex-dividend")) expiration)
               "ex-dividend before it expires"))))

(define (covered-calls--nearest-call chain delta)
  "The call of chain above the stock's price, with a bid, whose delta is nearest: a row, or '() if none is near enough."
  (let* ((calls (table-where chain "type" "Call"))
         (above (table-filter calls (vector-and (vector> (table-column calls "strike") (table-column calls "underlying-price"))
                                                (vector> (table-column calls "bid") 0)
                                                (vector-not (vector-nan? (table-column calls "delta")))))))
    (if (= (table-row-count above) 0)
        '()
        (let* ((distance (vector-abs (- (table-column above "delta") delta)))
               (nearest (first (table-rows (table-sort (table-add-column above "distance" distance) "distance")))))
          (if (<= (row-ref nearest "distance") covered-calls-delta-slack) nearest '())))))

(define (covered-calls--row stock price expiration numbers problems)
  "A row of the screen. numbers are its columns from strike to open interest, but for the expiration."
  (append (list (row-ref stock "ticker") (row-ref stock "name") price (first numbers) expiration)
          (cdr numbers)
          (list (covered-calls--date (row-ref stock "next earnings")) (covered-calls--date (row-ref stock "next ex-dividend"))
                (row-ref stock "value rank") (row-ref stock "quality rank") (row-ref stock "momentum rank")
                (string-join problems "; "))))

(define covered-calls--number-count 13)      ; strike, bid, ask, delta, ... open interest

(define (covered-calls--row-without-a-call stock expiration problems)
  (covered-calls--row stock (row-ref stock "price") expiration (vector->list (make-vector covered-calls--number-count nan)) problems))

(define (covered-calls--call-problems ratio spread open-interest limits)
  "What is wrong with a call: a list of text."
  (filter (lambda (problem) problem)
    (list (cond ((covered-calls--missing? ratio) "volatility unknown")
                ((< ratio (covered-call-limits-least-volatility-ratio limits)) "not priced above how much it moves")
                (else #f))
          (and (> spread (covered-call-limits-most-spread limits)) "bid and ask far apart")
          (and (< open-interest (covered-call-limits-least-open-interest limits)) "little open interest"))))

(define (covered-call-row stock chain prices expiration limits &key (today (today)))
  "The row of covered-call-screen for one stock: stock is its row of company-screen, chain its calls that expire on expiration (from
schwab-option-chain), and prices its daily prices (from schwab-price-history)."
  (let ((known (covered-calls--known-problems stock expiration limits))
        (call (covered-calls--nearest-call chain (covered-call-limits-delta limits))))
    (if (null? call)
        (covered-calls--row-without-a-call stock expiration (append known '("no call near that delta with a bid")))
        (let* ((price (row-ref call "underlying-price")) (strike (row-ref call "strike"))
               (bid (row-ref call "bid")) (ask (row-ref call "ask"))
               (days (max 1 (days-between today expiration)))
               (premium (* 100 (/ bid price)))
               (implied (row-ref call "implied-volatility"))
               (actual (covered-call-actual-volatility prices :earnings (covered-calls--date (row-ref stock "last earnings"))))
               (ratio (if (covered-calls--missing? actual) nan (/ implied actual)))
               (spread (* 100 (/ (- ask bid) (/ (+ ask bid) 2))))
               (open-interest (row-ref call "open-interest")))
          (covered-calls--row stock price expiration
                              (list strike bid ask (row-ref call "delta") premium (* premium (/ covered-calls-days-a-year days))
                                    (* 100 (- (/ (+ strike bid) price) 1)) (- price bid)
                                    (* 100 implied) (* 100 actual) ratio spread open-interest)
                              (append known (covered-calls--call-problems ratio spread open-interest limits)))))))

; ---------------------------------------------------------------------------
; The screen
; ---------------------------------------------------------------------------

(define (covered-calls--ask-about creds stock expiration limits)
  "The row of one stock, with what Schwab says of its calls and prices, unless it fails by what is known already."
  (let ((known (covered-calls--known-problems stock expiration limits))
        (ticker (row-ref stock "ticker")))
    (if (pair? known)
        (covered-calls--row-without-a-call stock expiration known)
        (let ((chain (stock-returns--ask-schwab
                       (lambda () (schwab-option-chain creds ticker :expiration expiration :type "CALL")))))
          (if (= (table-row-count chain) 0)
              (covered-calls--row-without-a-call stock expiration '("no calls that expire then"))
              (covered-call-row stock chain
                                (stock-returns--ask-schwab
                                  (lambda () (schwab-price-history creds ticker
                                               :start-date (date-add-days (today) (- covered-calls-history-days)))))
                                expiration limits))))))

(define (covered-calls--say-which-are-not-there tickers stocks)
  "Say which of the tickers stocks hasn't: one too small for the screen, say, or spelled differently (BRKB, not BRK.B)."
  (let ((missing (filter (lambda (ticker) (= (table-row-count (table-where stocks "ticker" ticker)) 0)) tickers)))
    (when (pair? missing)
      (display (format "Not in the table of stocks, so left out: {}.\n" (string-join missing ", "))))))

(define (covered-calls--in-order calls)
  "The calls that pass first, then the rest, each from the highest volatility ratio to the lowest."
  (let ((passes? (vector= (vector-map (lambda (fails) (string-length fails)) (table-column calls "fails")) 0))
        (ratio (table-column calls "volatility ratio")))
    (let ((numbered (table-add-columns calls (list (cons "passes" passes?) (cons "ratio" (vector-where (vector-nan? ratio) 0 ratio))))))
      (table-drop-columns (table-sort numbered '("passes" "ratio") #t) '("passes" "ratio")))))

(define (covered-call-screen creds stocks &key (tickers '()) (expiration (covered-call-expiration)) (delta covered-calls-delta)
                                               (least-volatility-ratio covered-calls-least-volatility-ratio)
                                               (most-spread covered-calls-most-spread)
                                               (least-open-interest covered-calls-least-open-interest)
                                               (allow-earnings #f) (allow-dividends #f))
  "The call to sell on each of stocks (a table from company-screen, or some of its rows; only the tickers, if they are given), and
whether it passes: a table with a row for each stock, those that pass first, the highest volatility ratio (implied over actual
volatility) first. The call is the one that expires on expiration (a date: the next monthly one, three weeks away or more) with its
delta nearest delta, above the stock's price. Columns: premium % (the bid, over the stock's price), premium % a year (if it
could be done again and again, which it can't be counted on to be), if called % (the gain if the shares are taken at the strike,
premium and all), breakeven, both volatilities, bid-ask % (of the middle), open interest, the next earnings and ex-dividend days,
the ranks from company-screen, and fails: why it doesn't pass, empty if it does. allow-earnings and allow-dividends let a
call pass that spans one. Run it while the market is open: after the close bids and asks are far apart, and little passes."
  (let* ((chosen (if (null? tickers) stocks (table-where stocks "ticker" tickers)))
         (count (table-row-count chosen))
         (day (if (string? expiration) (string->date expiration) expiration))
         (limits (make-covered-call-limits :delta delta :least-volatility-ratio least-volatility-ratio :most-spread most-spread
                                           :least-open-interest least-open-interest :allow-earnings allow-earnings
                                           :allow-dividends allow-dividends)))
    (covered-calls--say-which-are-not-there tickers stocks)
    (when (= count 0) (error "covered-call-screen: there are no stocks to look at"))
    (when (> count covered-calls-most-stocks)
      (error "covered-call-screen:" count "stocks are too many to ask Schwab about, one at a time: choose some first, with"
             "company-screen-candidates or table-filter (at most" covered-calls-most-stocks "at once)"))
    (let ((to-ask (length (filter (lambda (stock) (null? (covered-calls--known-problems stock day limits))) (table-rows chosen)))))
      (display (format "Asking Schwab about the calls of {} {} that expire {}: about {:.0f} seconds.\n"
                       to-ask (if (= to-ask 1) "stock" "stocks") (date->string day) (ceiling (* covered-calls-seconds-a-stock to-ask)))))
    (unless (market-open?)
      (display "The market is closed: the bids and asks are those of the close, often far apart. Run it again while it is open.\n"))
    (covered-calls--in-order
      (table-from-rows (map (lambda (stock) (covered-calls--ask-about creds stock day limits)) (table-rows chosen))
                       covered-call-columns))))

(define (covered-calls-that-pass calls)
  "The rows of a table from covered-call-screen that fail nothing."
  (table-where calls "fails" ""))

(define (covered-calls--count-failures calls)
  "How many of the calls fail for each reason: a table of reason and stocks, the most first."
  (let ((reasons (append-map (lambda (fails) (if (equal? fails "") '() (string-split fails "; ")))
                             (vector->list (table-column calls "fails")))))
    (table-sort (table-group-by (make-table "why not" (list->vector reasons)) "why not" '(("stocks" count))) "stocks" #t)))

(define covered-calls-formats
  '(("price" ",.2f") ("strike" ",.2f") ("bid" ",.2f") ("ask" hide) ("delta" ".2f") ("premium %" ".1f") ("premium % a year" ".0f")
    ("if called %" ".1f") ("breakeven" ",.2f") ("implied volatility %" ".0f") ("actual volatility %" ".0f") ("volatility ratio" ".2f")
    ("bid-ask %" ".0f") ("open interest" ",.0f") ("name" hide) ("expiration" hide) ("fails" hide)))

(define (show-covered-calls calls &key (count 20))
  "Show a table from covered-call-screen: the calls that pass, the best paid for the risk first, and how many fail for each reason."
  (let ((passing (covered-calls-that-pass calls)))
    (display (format "{} of {} stocks have a call that passes, expiring {}:\n" (table-row-count passing) (table-row-count calls)
                     (date->string (vector-ref (table-column calls "expiration") 0))))
    (when (> (table-row-count passing) 0)
      (display-table passing covered-calls-formats :max-rows count)
      (display "Premiums are at the bid. If the stock falls below the breakeven you lose money, as its owner would, less the premium;\n")
      (display "above the strike, you gain the \"if called\" and no more. Check the earnings day before you sell: companies move them.\n"))
    (when (< (table-row-count passing) (table-row-count calls))
      (display "\nWhy the others don't (a stock can fail for several reasons):\n")
      (display-table (covered-calls--count-failures calls)))))
