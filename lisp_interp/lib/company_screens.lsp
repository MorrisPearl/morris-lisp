; company_screens.lsp
;
; What to do with the table that company-screen makes: choose the companies worth reading about, and keep a copy of the
; table now and then, so that in time you can see whether companies chosen that way did better than the rest. See
; "Choosing companies, and checking the choice" in lisp_library_reference.md.
;
;   (define stocks (company-screen creds))
;   (company-screen-candidates stocks)                        ; cheap, good, and rising: a few dozen
;   (company-screen-candidates stocks :least-momentum-rank 0) ; whether they are rising or not
;
;   (save-company-screen stocks "screens.db")                 ; keep it, once a month, say
;   (define results (company-screen-results "screens.db"))    ; how the candidates of each saved screen did by the next one
;   (show-company-screen-results results)
;
; A rule for choosing can look good because it was fitted to the past. The saved screens are the honest test: each has
; only what was known on its day, so nothing that happened later can have crept into the choice.

; ---------------------------------------------------------------------------
; Choosing
; ---------------------------------------------------------------------------

(define candidates-least-market-cap 1000)        ; millions of dollars
(define candidates-least-dollar-volume 10e6)     ; dollars traded a day
(define candidates-least-rank 75)                ; the value rank and the quality rank, within the industry
(define candidates-least-momentum-rank 50)       ; among all stocks: in the upper half
(define candidates-most-price-to-earnings 25)
(define candidates-most-price-to-estimate 20)
(define candidates-least-free-cash-flow-yield 4) ; percent
(define candidates-most-net-debt-to-ebitda 3)

(define (company-screens--at-least stocks name least)
  "Which stocks have at least this much in the column (not those where it is empty)."
  (vector>= (table-column stocks name) least))

(define (company-screens--at-most-if-known stocks name most)
  "Which stocks have at most this much in the column, or have nothing there."
  (vector-or (vector<= (table-column stocks name) most) (vector-nan? (table-column stocks name))))

(define (company-screens--at-least-if-known stocks name least)
  "Which stocks have at least this much in the column, or have nothing there."
  (vector-or (vector>= (table-column stocks name) least) (vector-nan? (table-column stocks name))))

(define (company-screen-candidates stocks &key (least-market-cap candidates-least-market-cap)
                                               (least-dollar-volume candidates-least-dollar-volume)
                                               (least-value-rank candidates-least-rank)
                                               (least-quality-rank candidates-least-rank)
                                               (least-momentum-rank candidates-least-momentum-rank)
                                               (most-price-to-earnings candidates-most-price-to-earnings)
                                               (most-price-to-estimate candidates-most-price-to-estimate)
                                               (least-free-cash-flow-yield candidates-least-free-cash-flow-yield)
                                               (most-net-debt-to-ebitda candidates-most-net-debt-to-ebitda))
  "The companies of stocks (a table from company-screen) that are cheap, good, and rising: large enough to trade, a
value rank and a quality rank in the top quarter of their industry, a momentum rank in the upper half of all stocks, a net
income that passes the income check, and, since a rank only compares a company with its industry, a price that isn't high
for its earnings, last year's and next year's, or for its free cash flow, and not too much debt. Next year's estimate, free
cash flow, and debt count against a company only where they are known: a bank has no free cash flow here, and a foreign
company no estimate in dollars. Each limit can be changed (market cap in $ millions, yields in percent). A place to begin
reading, not a list to buy."
  (table-filter stocks
    (vector-and (company-screens--at-least stocks "market cap ($M)" least-market-cap)
                (company-screens--at-least stocks "dollar volume a day" least-dollar-volume)
                (company-screens--at-least stocks "income check" 1)
                (company-screens--at-least stocks "value rank" least-value-rank)
                (company-screens--at-least stocks "quality rank" least-quality-rank)
                (if (> least-momentum-rank 0)
                    (company-screens--at-least stocks "momentum rank" least-momentum-rank)
                    (make-vector (table-row-count stocks) 1))
                (vector<= (table-column stocks "price/earnings") most-price-to-earnings)
                (company-screens--at-most-if-known stocks "price/estimate" most-price-to-estimate)
                (company-screens--at-least-if-known stocks "free cash flow yield %" least-free-cash-flow-yield)
                (company-screens--at-most-if-known stocks "net debt/EBITDA" most-net-debt-to-ebitda))))

; ---------------------------------------------------------------------------
; Keeping copies
; ---------------------------------------------------------------------------
; Each saved screen is a table of its own in the SQLite file, "screen 2026-12-17", so that a later version of
; company-screen can have more columns than an earlier one.

(define company-screens--prefix "screen ")

(define (company-screens--day-text day)
  (if (string? day) day (date->string day)))

(define (save-company-screen stocks path &key (day (today)))
  "Keep stocks, a table from company-screen, in the SQLite file at path (made if it isn't there), as the screen of the day.
Saving twice in a day keeps the second. Returns the days saved so far (saved-company-screens). Save the whole screen, not
just the candidates: the rest are what they are compared with."
  (with-sqlite (conn path)
    (sqlite-write-table conn (string-append company-screens--prefix (company-screens--day-text day)) stocks 'replace))
  (saved-company-screens path))

(define (saved-company-screens path)
  "The days of the screens saved in the file at path, oldest first, and how many stocks each has: a table of day and stocks."
  (with-sqlite (conn path)
    (let ((names (vector->list (table-column
                   (sqlite-query conn "SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE ? ORDER BY name" '() '()
                                 (list (string-append company-screens--prefix "%")))
                   "name"))))
      (table-from-rows
        (map (lambda (name)
               (list (string->date (substring name (string-length company-screens--prefix) (string-length name)))
                     (vector-ref (table-column (sqlite-query conn (string-append "SELECT COUNT(*) AS n FROM \"" name "\"")) "n") 0)))
             names)
        '("day" "stocks")))))

(define (saved-company-screen path day)
  "The screen saved on the day (a date, or YYYY-MM-DD text) in the file at path: a table, as company-screen made it."
  (with-sqlite (conn path)
    (sqlite-query conn (string-append "SELECT * FROM \"" company-screens--prefix (company-screens--day-text day) "\""))))

; ---------------------------------------------------------------------------
; How the choice did
; ---------------------------------------------------------------------------
; A stock's return from one saved screen to the next is what its price gained, plus its dividend yield for the days between.
; If it split, its price alone would be wrong: the number of shares (the market value over the price) then jumps, and the
; return is what the market value gained. Every stock chosen counts the same.

(define company-screens--split-factor 1.3)       ; the number of shares changes by more than this only in a split (or a merger)
(define company-screens--days-a-year 365)

(define (company-screens--returns before after days)
  "The stocks of the screen before that are in the screen after too, and each one's return over the days between, in percent:
a table of ticker and return %."
  (let* ((columns '("ticker" "price" "market cap ($M)" "dividend yield %"))
         (both (table-join (table-select before columns) (table-select after columns) "ticker"))
         (price-growth (/ (table-column both "price_right") (table-column both "price")))
         (value-growth (/ (table-column both "market cap ($M)_right") (table-column both "market cap ($M)")))
         (share-growth (/ value-growth price-growth))
         (split? (vector-or (vector> share-growth company-screens--split-factor)
                            (vector< share-growth (/ 1 company-screens--split-factor))))
         (growth (vector-where split? value-growth price-growth))
         (dividends (* (table-column both "dividend yield %") (/ days company-screens--days-a-year))))
    (make-table "ticker" (table-column both "ticker")
                "return %" (+ (* 100 (- growth 1)) dividends))))

(define (company-screens--average-return returns tickers)
  "The average return of those of the tickers (a vector) that returns has, and how many those are: (average count)."
  (let* ((chosen (table-join (make-table "ticker" tickers) returns "ticker"))
         (known (table-filter chosen (vector-not (vector-nan? (table-column chosen "return %")))))
         (count (table-row-count known)))
    (list (if (= count 0) nan (vector-mean (table-column known "return %"))) count)))

(define (company-screens--one-period path from to choose among)
  "A row of company-screen-results: how the stocks chosen from the screen saved on one day had done by the next."
  (let* ((before (saved-company-screen path from))
         (compared (among before))
         (chosen (choose before))
         (returns (company-screens--returns before (saved-company-screen path to) (days-between from to)))
         (ours (company-screens--average-return returns (table-column chosen "ticker")))
         (everyones (company-screens--average-return returns (table-column compared "ticker"))))
    (list from to (table-row-count chosen) (- (table-row-count chosen) (second ours))
          (first ours) (first everyones) (- (first ours) (first everyones)))))

(define company-screen-results-columns
  '("from" "to" "chosen" "gone" "chosen return %" "all return %" "difference %"))

(define (company-screen-results path &key (choose company-screen-candidates) (among (lambda (screen) screen)))
  "How the stocks that choose picks from each saved screen had done by the next one saved, beside all of the screen's stocks:
a table of from, to, chosen (how many it picked), gone (how many of them aren't in the next screen: bought, merged, or
failed; they are left out of the average), chosen return %, all return % (averages, each stock counting the same, dividends
included), and difference %. choose is a function of a screen's table that gives some of its rows; among is another, for what
to compare with instead of every stock, such as the companies over $1 billion."
  (let ((days (vector->list (table-column (saved-company-screens path) "day"))))
    (when (< (length days) 2)
      (error "company-screen-results: there must be two saved screens or more, to see how the stocks of one had done by the next;"
             path "has" (length days)))
    (table-from-rows (map (lambda (from to) (company-screens--one-period path from to choose among))
                          (reverse (cdr (reverse days))) (cdr days))
                     company-screen-results-columns)))

(define (company-screens--compound returns)
  "What returns in percent, one after another, come to, in percent."
  (* 100 (- (exp (vector-sum (vector-log (+ 1 (/ returns 100))))) 1)))

(define company-screens--enough-periods 24)      ; fewer than this many periods say little

(define (show-company-screen-results results)
  "Show a table from company-screen-results, and what it comes to."
  (let* ((known (table-filter results (vector-not (vector-nan? (table-column results "difference %")))))
         (periods (table-row-count known))
         (better (vector-sum (vector> (table-column known "difference %") 0))))
    (display-table results '(("chosen return %" ".1f") ("all return %" ".1f") ("difference %" ".1f")) :max-rows #f)
    (display (format "\nOver {} {}, the stocks chosen made {:.1f}% and all of them {:.1f}%. The chosen did better in {}.\n"
                     periods (if (= periods 1) "period" "periods")
                     (company-screens--compound (table-column known "chosen return %"))
                     (company-screens--compound (table-column known "all return %")) better))
    (when (< periods company-screens--enough-periods)
      (display (format "That is too few periods to tell skill from luck: {} or more would begin to.\n" company-screens--enough-periods)))
    (display "Trading costs and taxes are left out.\n")))
