; backtest.lsp
; ============
; How a way of trading would have done on past prices: a rule says, each time it is asked, what share of the money to
; have in each investment; the backtest buys and sells to get there, pays a cost on what it trades, and keeps the rest
; in cash, earning interest.
;
;   (backtest prices rule [:start-value v :cost c :every n :cash-rate r :periods-per-year p])
;                                                     the value day by day, and what was traded and what it cost
;   (show-backtest result)                            its returns, worst fall, trading and costs, in a few lines
;   (plot-backtests results [:title t])               the values of one or more backtests, on one chart
;   (backtest-summary result)                         the same numbers as show-backtest, as a hash table
;
; Rules to start from (each makes a rule):
;
;   (fixed-weights-rule weights)                      always back to the same weights: (("SPY" . 0.6) ("TLT" . 0.4))
;   (buy-and-hold-rule weights)                       buy once, at the start, and never trade again
;   (moving-average-rule investment days)             all in the investment while its price is above its average of
;                                                     the last days, and all in cash when it is below
;
;   (covered-call-backtest prices symbol [:out-of-the-money m :every n :vol-ratio r ...])
;                                                     own a stock and sell a call on it each month (see Covered calls)
;
; THE RULE. A rule is a function of one argument, the prices so far: the table of prices cut off after today, so a rule
; can't look at a day that hasn't happened. It returns the weights it wants: a list of (name . weight), the share of the
; whole portfolio for each investment it names (0 for the others), and whatever the weights don't add up to is cash. A
; weight below 0 is a short position; weights that add up to more than 1 borrow cash, which then is below 0, at the
; same rate. A rule may also return #f, to trade nothing today.
;
; HOW IT TRADES. The prices are a table with a date column and a column for each investment, a row for each day (or
; week, or month), as schwab-price-history's closes, put side by side (see backtest-prices). On the first day, and then
; every :every days, the rule is asked; the portfolio is bought or sold to its weights at that day's prices -- the
; closing prices, which the rule has just seen, as if it could trade at the close -- and :cost (a share of what is
; traded, both buying and selling) comes out of cash, before the weights are applied, so they are weights of what is
; left after paying it. In between, the investments move with their prices, and cash
; earns :cash-rate (a rate for a year, a :periods-per-year-th of it each day). Prices with dividends left out (as
; Schwab's are) leave the dividends out of the backtest too.

(define backtest-default-cost 0.0005)           ; 5 basis points of what is traded: commission, and half the spread
(define backtest-trading-days 252)              ; days in a year of trading days, the default for :periods-per-year

(defstruct backtest-result
  days                ; a table: date, value, cash, turnover (what was traded, as a share of the value), cost, and
                      ; a weight column for each investment, its share of the value at the close
  investments         ; the names of the investments, the price columns
  start-value
  periods-per-year)

(define (backtest--investments prices)
  (filter (lambda (name) (not (equal? name "date"))) (table-column-names prices)))

(define (backtest--weight-of weights name)
  (let ((found (assoc name weights)))
    (if found (cdr found) 0)))

(define (backtest--check-weights weights investments)
  (for-each (lambda (entry)
              (unless (and (pair? entry) (member (car entry) investments) (number? (cdr entry)))
                (error "backtest: a rule's weights are a list of (name . weight), each name one of the prices' columns"
                       investments "-- not" entry)))
            weights))

(define (backtest prices rule &key (start-value 10000) (cost backtest-default-cost) (every 1) (cash-rate 0)
                                   (periods-per-year backtest-trading-days))
  "Runs rule over prices (see the top of backtest.lsp): a backtest-result, whose days table has, for each day, the
portfolio's value at the close, its cash, what was traded (turnover, as a share of the value) and what that cost, and
each investment's weight. It starts with start-value in cash; the rule is asked on the first day and every :every days
after."
  (let* ((investments (backtest--investments prices))
         (price-columns (map (lambda (name) (table-column prices name)) investments))
         (count (table-row-count prices))
         (cash-growth (+ 1 (/ cash-rate periods-per-year)))
         (shares (make-vector (length investments) 0.0))
         (cash start-value)
         (values-column '()) (cash-column '()) (turnover-column '()) (cost-column '()) (weight-rows '()))
    (dotimes (day count)
      (let* ((today-prices (list->vector (map (lambda (column) (vector-ref column day)) price-columns)))
             (cash-now (if (= day 0) cash (* cash cash-growth)))
             (held (vector-sum (vector-fill-nan (* shares today-prices) 0)))
             (value (+ cash-now held))
             (weights (if (= (remainder day every) 0) (rule (table-slice prices 0 (+ day 1))) #f))
             (traded 0)
             (paid 0))
        (set! cash cash-now)
        (when weights
          (backtest--check-weights weights investments)
          (let* ((now-held (vector-fill-nan (* shares today-prices) 0))
                 (wanted (list->vector (map (lambda (name) (backtest--weight-of weights name)) investments)))
                 ; The cost comes out of the money first, so the weights are of what is left: the cost of trading to
                 ; the weights of the whole value, a close enough guess at it, is taken off before the targets are set.
                 (expected-cost (* cost (vector-sum (vector-abs (- (* value wanted) now-held)))))
                 (targets (* (- value expected-cost) wanted)))
            (dotimes (place (length investments))
              (let ((price (vector-ref today-prices place))
                    (target (vector-ref targets place)))
                (when (and (not (= target 0)) (not (= price price)))
                  (error "backtest: the rule wants" (list-ref investments place) "on" (vector-ref (table-column prices "date") day)
                         "when it has no price"))))
            (set! traded (vector-sum (vector-abs (- targets now-held))))
            (set! paid (* cost traded))
            (set! shares (vector-fill-nan (/ targets today-prices) 0))
            (set! cash (- value (vector-sum targets) paid))))
        (let ((closing-value (+ cash (vector-sum (vector-fill-nan (* shares today-prices) 0)))))
          (push closing-value values-column)
          (push cash cash-column)
          (push (if (> closing-value 0) (/ traded closing-value) nan) turnover-column)
          (push paid cost-column)
          (push (vector->list (/ (vector-fill-nan (* shares today-prices) 0) closing-value)) weight-rows))))
    (let ((weight-rows (reverse weight-rows)))
      (make-backtest-result
        :days (append (list (cons "date" (table-column prices "date"))
                            (cons "value" (list->vector (reverse values-column)))
                            (cons "cash" (list->vector (reverse cash-column)))
                            (cons "turnover" (list->vector (reverse turnover-column)))
                            (cons "cost" (list->vector (reverse cost-column))))
                      (map (lambda (name place)
                             (cons (string-append "weight " name)
                                   (list->vector (map (lambda (row) (list-ref row place)) weight-rows))))
                           investments (iota (length investments))))
        :investments investments
        :start-value start-value
        :periods-per-year periods-per-year))))

; ---------------------------------------------------------------------------
; What came of it
; ---------------------------------------------------------------------------

(define (backtest-summary result)
  "A backtest's numbers, as a hash table: start-value, end-value, total-return (the whole time), annual-return (that,
as a rate a year, compounded), volatility (of the period returns, as a year's), worst-fall (the most the value fell from
a high before it, as a share of the high), turnover-per-year (what was traded in a year, on average, as a share of the
value), costs (all of them, in money), and periods."
  (let* ((days (backtest-result-days result))
         (values (table-column days "value"))
         (periods (- (vector-length values) 1))
         (per-year (backtest-result-periods-per-year result))
         (start (backtest-result-start-value result))
         (end (vector-ref values periods))
         (returns (vector-drop (vector-pct-change values 1) 1))
         (highs (backtest--running-highs values))
         (summary (make-hash-table)))
    (hash-table-set! summary "start-value" start)
    (hash-table-set! summary "end-value" end)
    (hash-table-set! summary "total-return" (- (/ end start) 1))
    (hash-table-set! summary "annual-return" (if (> periods 0) (- (expt (/ end start) (/ per-year periods)) 1) nan))
    (hash-table-set! summary "volatility" (if (> periods 1) (* (vector-stdev returns) (sqrt per-year)) nan))
    (hash-table-set! summary "worst-fall" (vector-max (/ (- highs values) highs)))
    (hash-table-set! summary "turnover-per-year"
                     (if (> periods 0) (* (/ (vector-sum (table-column days "turnover")) periods) per-year) nan))
    (hash-table-set! summary "costs" (vector-sum (table-column days "cost")))
    (hash-table-set! summary "periods" periods)
    summary))

(define (backtest--running-highs values)
  "Each element's largest value so far: the highest the values had been, up to and including it."
  (let ((highest (vector-ref values 0))
        (result (make-vector (vector-length values) 0.0)))
    (dotimes (place (vector-length values))
      (set! highest (max highest (vector-ref values place)))
      (vector-set! result place highest))
    result))

(define (show-backtest result)
  "Shows a backtest's summary: what it started and ended with, its returns, its worst fall, and its trading."
  (let ((summary (backtest-summary result))
        (days (backtest-result-days result)))
    (display (format "{} to {}, {} periods: {:,.0f} became {:,.0f}"
                     (date->string (vector-ref (table-column days "date") 0))
                     (date->string (vector-ref (table-column days "date") (hash-table-ref summary "periods")))
                     (hash-table-ref summary "periods") (hash-table-ref summary "start-value")
                     (hash-table-ref summary "end-value")))
    (newline)
    (display (format "return {:.1%} in all, {:.1%} a year; volatility {:.1%} a year; worst fall {:.1%}"
                     (hash-table-ref summary "total-return") (hash-table-ref summary "annual-return")
                     (hash-table-ref summary "volatility") (hash-table-ref summary "worst-fall")))
    (newline)
    (display (format "traded {:.0%} of its value a year, at a cost of {:,.0f} in all"
                     (hash-table-ref summary "turnover-per-year") (hash-table-ref summary "costs")))
    (newline)))

(define (plot-backtests results &key (title "Backtests") (names '()))
  "The values of the backtests in results (a backtest-result, or a list of them) on one chart, day by day. names, if
given, are what the legend calls them (otherwise backtest 1, backtest 2, ...)."
  (let* ((results (if (list? results) results (list results)))
         (labels (if (null? names)
                     (map (lambda (place) (format "backtest {}" (+ place 1))) (iota (length results)))
                     names)))
    (plot-chart (map (lambda (result label)
                       (let ((days (backtest-result-days result)))
                         (list label (table-column days "date") (table-column days "value"))))
                     results labels)
                :title title)))

; ---------------------------------------------------------------------------
; Rules to start from
; ---------------------------------------------------------------------------

(define (fixed-weights-rule weights)
  "A rule that always wants the same weights (a list of (name . weight)): run with :every n, it puts the portfolio back
to them every n days."
  (lambda (prices-so-far) weights))

(define (buy-and-hold-rule weights)
  "A rule that buys the weights on the first day and never trades again."
  (lambda (prices-so-far)
    (if (= (table-row-count prices-so-far) 1) weights #f)))

(define (moving-average-rule investment days)
  "A rule that is all in investment while its price is above its average over the last days (today's included), and
all in cash while it is below. Before there are that many days, it is in cash."
  (lambda (prices-so-far)
    (let* ((prices (table-column prices-so-far investment))
           (count (vector-length prices)))
      (if (< count days)
          (list (cons investment 0))
          (let ((average (vector-mean (vector-slice prices (- count days) count))))
            (list (cons investment (if (> (vector-ref prices (- count 1)) average) 1 0))))))))

; ---------------------------------------------------------------------------
; Covered calls
; ---------------------------------------------------------------------------
; covered-call-backtest owns a stock and, every :every days, sells a call on every share, :out-of-the-money above
; the price (0.05 is a strike 5% above it), expiring the day of the next sale. When it expires, the backtest pays what
; it is worth then, the stock's price less the strike if that is above 0 -- as if the call were bought back at the
; close, or the shares called away and bought again -- and then buys or sells shares so that all its money is in the
; stock, and sells the next call.
;
; There are no old option prices to be had, so each call is priced by Black-Scholes, at the stock's volatility over
; the last :vol-days days (its realized volatility) times :vol-ratio -- 1 if options are priced at the volatility the
; stock has just had, more if they are priced above it -- and sold for :price-cut less than that (0.1 is 10% less), as
; selling at the bid does. The premium goes into cash, which earns :rate (the rate in Black-Scholes too) and buys shares
; at the next sale. Each day in between, the value is the shares and cash less what the call sold is worth then, by
; Black-Scholes at the volatility it was sold at. The first :vol-days days are only for the first volatility: the
; backtest starts after them, so compare it with a backtest of buy-and-hold on the same days (see the manual).
; Taxes are left out, as everywhere in backtest.lsp: a call that ends in the money gains the stock's price less the
; strike in the backtest, but in a taxable account it is bought back at a loss or the shares are sold.

(define covered-call-default-out-of-the-money 0.05)
(define covered-call-default-every 21)           ; trading days from one sale to the next: about a month
(define covered-call-default-vol-days 63)        ; about three months of trading days
(define covered-call-default-price-cut 0.1)      ; sold 10% below Black-Scholes' price: about the bid, for BRK.B's calls
(define covered-call-default-rate 0.02)
(define covered-call-days-a-year 365.0)          ; calendar days, for the time to expiration

(define (covered-call--realized-vol closes place days periods-per-year)
  "The stock's volatility over the days before place (as a year's): the standard deviation of its daily log returns
from place - days to place."
  (let ((window (vector-slice closes (- place days) (+ place 1))))
    (* (sqrt periods-per-year)
       (vector-stdev (vector-log (/ (vector-slice window 1 (vector-length window))
                                    (vector-slice window 0 (- (vector-length window) 1))))))))

(define (covered-call--call-worth spot strike today expiration rate vol)
  "What a call is worth today: Black-Scholes before it expires, and the price less the strike (or 0) on the day."
  (let ((years (/ (days-between today expiration) covered-call-days-a-year)))
    (if (<= years 0)
        (max 0 (- spot strike))
        (bsm-price "call" spot strike years rate vol))))

(define (covered-call-backtest prices symbol &key (out-of-the-money covered-call-default-out-of-the-money)
                                                  (every covered-call-default-every)
                                                  (vol-days covered-call-default-vol-days) (vol-ratio 1)
                                                  (price-cut covered-call-default-price-cut)
                                                  (rate covered-call-default-rate) (cost backtest-default-cost)
                                                  (start-value 10000) (periods-per-year backtest-trading-days))
  "Owning symbol (a column of prices) and selling a call on every share every :every days (see Covered calls in
backtest.lsp): a backtest-result, for show-backtest, backtest-summary and plot-backtests, whose days table also has,
for each day, the strike of the call it is short (NaN when none), the premium taken in on the days it sells one, the
payout on the days one expires, and the volatility the call was priced at. It starts :vol-days days into the prices."
  (when (<= (table-row-count prices) vol-days)
    (error "covered-call-backtest: the prices have" (table-row-count prices) "days, and the first" vol-days
           "are only for the first volatility"))
  (let* ((closes (table-column prices symbol))
         (dates (table-column prices "date"))
         (count (vector-length closes))
         (cash-growth (+ 1 (/ rate periods-per-year)))
         (shares 0.0) (cash start-value)
         (calls 0.0) (strike nan) (expiration '()) (sold-vol nan)
         (rows '()))
    (do ((place vol-days (+ place 1))) ((= place count))
      (let* ((spot (vector-ref closes place))
             (today (vector-ref dates place))
             (sale-day? (= (remainder (- place vol-days) every) 0))
             (premium 0) (payout 0) (traded 0) (paid 0))
        (unless (= place vol-days) (set! cash (* cash cash-growth)))
        (when sale-day?
          ; The call sold last time expires today: pay what it is worth.
          (when (> calls 0) (set! payout (* calls (max 0 (- spot strike)))))
          (set! cash (- cash payout))
          (let* ((value (+ cash (* shares spot)))
                 (expiration-place (min (+ place every) (- count 1)))
                 (wanted-shares (/ value spot))
                 (expected-cost (* cost (abs (- wanted-shares shares)) spot))
                 (new-shares (/ (- value expected-cost) spot)))
            (set! traded (* (abs (- new-shares shares)) spot))
            (set! paid (* cost traded))
            (set! cash (- value (* new-shares spot) paid))
            (set! shares new-shares)
            (if (= expiration-place place)
                (begin (set! calls 0.0) (set! strike nan) (set! expiration '()) (set! sold-vol nan))
                (begin
                  (set! expiration (vector-ref dates expiration-place))
                  (set! strike (* spot (+ 1 out-of-the-money)))
                  (set! sold-vol (* vol-ratio (covered-call--realized-vol closes place vol-days periods-per-year)))
                  (set! calls shares)
                  (set! premium (* calls (- 1 price-cut)
                                   (covered-call--call-worth spot strike today expiration rate sold-vol))))))
          (set! cash (+ cash premium)))
        (let* ((owed (if (> calls 0) (* calls (covered-call--call-worth spot strike today expiration rate sold-vol)) 0))
               (value (- (+ cash (* shares spot)) owed)))
          (push (list today value cash (if (> value 0) (/ traded value) nan) paid (/ (* shares spot) value)
                      strike premium payout sold-vol)
                rows))))
    (make-backtest-result
      :days (table-from-rows (reverse rows)
                             (list "date" "value" "cash" "turnover" "cost" (string-append "weight " symbol)
                                   "strike" "premium" "payout" "vol"))
      :investments (list symbol)
      :start-value start-value
      :periods-per-year periods-per-year)))

; ---------------------------------------------------------------------------
; Prices to backtest on
; ---------------------------------------------------------------------------

(define (backtest-prices creds symbols &key (start-date (date-add-years (today) -10)) (end-date (today))
                                           (frequency "daily"))
  "The closing prices of each of symbols from Schwab (schwab-price-history), side by side: a table with a date column
and a column for each symbol, a row for each day all of them have a price. :frequency is \"daily\", \"weekly\" or
\"monthly\" (then run the backtest with :periods-per-year 52 or 12)."
  (reduce (lambda (so-far next) (table-join so-far next "date"))
          (map (lambda (symbol)
                 (let ((history (schwab-price-history creds symbol :start-date start-date :end-date end-date
                                                      :frequency frequency)))
                   (make-table "date" (table-column history "date") symbol (table-column history "close"))))
               symbols)))
