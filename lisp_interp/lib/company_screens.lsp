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
;   (save-monthly-company-screen creds "screens.db")          ; or make it and keep it, if this month has none yet
;   (define results (company-screen-results "screens.db"))    ; how the candidates of each saved screen did by the next one
;   (show-company-screen-results results)
;
;   (company-screen-backtest creds "past.db")                ; screens as they would have been on the first of each month since
;   (show-company-screen-results (add-benchmark-returns (company-screen-results "past.db") creds "SPY"))   ; January 2025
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
income that doesn't fail the income check, and, since a rank only compares a company with its industry, a price that isn't high
for its earnings, last year's and next year's, or for its free cash flow, and not too much debt. Next year's estimate, free
cash flow, debt, the dollars traded, and the income check count against a company only where they are known: a bank has no
free cash flow here, a foreign company no estimate in dollars, and a screen of a day in the past (company-screen-as-of) none of
the last two. Each limit can be changed (market cap in $ millions, yields in percent). A place to begin
reading, not a list to buy."
  (table-filter stocks
    (vector-and (company-screens--at-least stocks "market cap ($M)" least-market-cap)
                (company-screens--at-least-if-known stocks "dollar volume a day" least-dollar-volume)
                (vector-not (vector= (table-column stocks "income check") 0))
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

(define company-screens--fewest-stocks 3000)     ; a whole screen has about 4,600: one with fewer than this is missing something

(define (company-screens--saved-in-month saved day)
  "The latest of the days saved (from saved-company-screens) in the month of day, or '() if there is none."
  (let ((in-month (filter (lambda (one) (and (= (date-year one) (date-year day)) (= (date-month one) (date-month day))))
                          (vector->list (table-column saved "day")))))
    (if (null? in-month) '() (car (reverse in-month)))))

(define (save-monthly-company-screen creds path &key (day (today)) (fewest-stocks company-screens--fewest-stocks))
  "Make the screen of every company (company-screen, a minute or two) and keep it in the SQLite file at path, unless one of this
month is there already: so it can be called every day, and keeps the first screen of each month. It says what it did, and returns the
days saved so far. A screen of fewer than :fewest-stocks (3,000) is missing something, and isn't kept: it is an error, and
another day can try again.
examples/save_company_screen.lsp calls it, for a job that the computer runs each day."
  (let* ((saved (saved-company-screens path))
         (this-months (company-screens--saved-in-month saved day)))
    (if (not (null? this-months))
        (begin
          (display (format "{}: this month's screen is saved already, of {}.\n" (company-screens--day-text day) (date->string this-months)))
          saved)
        (let* ((stocks (company-screen creds))
               (count (table-row-count stocks)))
          (when (< count fewest-stocks)
            (error "save-monthly-company-screen: the screen has only" count "stocks, so it wasn't saved: something is missing from it"))
          (let ((saved-now (save-company-screen stocks path :day day)))
            (display (format "{}: saved the screen of {} stocks in {}.\n" (company-screens--day-text day) count path))
            saved-now)))))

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
; In screens that company-screen saved, the prices are as they traded, so a stock that split would have its price alone wrong:
; the number of shares (the market value over the price) then jumps, and the return is what the market value gained. A screen
; of a day in the past (company-screen-as-of, which has the column "stopped trading") has prices that allow for splits already,
; and its market values are worked out from them, so there the price alone is right. Every stock chosen counts the same.
;
; A stock that stopped trading in between isn't in the next screen. A screen of a day in the past (company-screen-as-of, given
; delisted-stocks-update's table) says what became of it: its return is what a holder got for a share ("value when it stopped":
; nothing if it went bankrupt, its last price if it was bought, 70% of it otherwise), and its dividends to its last day.

(define company-screens--split-factor 1.3)       ; the number of shares changes by more than this only in a split (or a merger)
(define company-screens--days-a-year 365)

(define (company-screens--date value)
  "A cell of a saved screen as a date: a date, YYYY-MM-DD text, or '() (or another value) for none."
  (cond ((string? value) (string->date value))
        ((date? value) value)
        (else '())))

(define (company-screens--ended-returns before from to)
  "The stocks of the screen before that stopped trading from the day from to before the day to, as its columns of how they ended
say (none, if it hasn't them), and each one's return to its end, in percent: a table of ticker and return %."
  (if (not (member "stopped trading" (table-column-names before)))
      (make-table "ticker" (vector) "return %" (vector))
      (let ((ended (filter (lambda (row)
                             (let ((stopped (company-screens--date (row-ref row "stopped trading"))))
                               (and (not (null? stopped)) (>= stopped from) (< stopped to))))
                           (table-rows before))))
        (make-table "ticker" (list->vector (map (lambda (row) (row-ref row "ticker")) ended))
                    "return %" (list->vector
                                 (map (lambda (row)
                                        (+ (* 100 (- (/ (row-ref row "value when it stopped") (row-ref row "price")) 1))
                                           (* (row-ref row "dividend yield %")
                                              (/ (days-between from (company-screens--date (row-ref row "stopped trading"))) company-screens--days-a-year))))
                                      ended))))))

(define (company-screens--returns before after from to)
  "The stocks of the screen before that are in the screen after too, and each one's return over the days from from to to, in
percent, with those that stopped trading in between (company-screens--ended-returns): a table of ticker and return %."
  (let* ((columns '("ticker" "price" "market cap ($M)" "dividend yield %"))
         (both (table-join (table-select before columns) (table-select after columns) "ticker"))
         (price-growth (/ (table-column both "price_right") (table-column both "price")))
         (value-growth (/ (table-column both "market cap ($M)_right") (table-column both "market cap ($M)")))
         (share-growth (/ value-growth price-growth))
         (split? (if (member "stopped trading" (table-column-names before))
                     (make-vector (table-row-count both) 0)
                     (vector-or (vector> share-growth company-screens--split-factor)
                                (vector< share-growth (/ 1 company-screens--split-factor)))))
         (growth (vector-where split? value-growth price-growth))
         (dividends (* (table-column both "dividend yield %") (/ (days-between from to) company-screens--days-a-year))))
    (table-append (make-table "ticker" (table-column both "ticker")
                              "return %" (+ (* 100 (- growth 1)) dividends))
                  (company-screens--ended-returns before from to))))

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
         (returns (company-screens--returns before (saved-company-screen path to) from to))
         (ours (company-screens--average-return returns (table-column chosen "ticker")))
         (everyones (company-screens--average-return returns (table-column compared "ticker"))))
    (list from to (table-row-count chosen) (- (table-row-count chosen) (second ours))
          (first ours) (first everyones) (- (first ours) (first everyones)))))

(define company-screen-results-columns
  '("from" "to" "chosen" "gone" "chosen return %" "all return %" "difference %"))

(define (company-screen-results path &key (choose company-screen-candidates) (among (lambda (screen) screen)))
  "How the stocks that choose picks from each saved screen had done by the next one saved, beside all of the screen's stocks:
a table of from, to, chosen (how many it picked), gone (how many of them aren't in the next screen, and whose end the screen
doesn't say: they are left out of the average; a screen of a day in the past says how a stock that stopped trading ended, and
it counts at what its holders got), chosen return %, all return % (averages, each stock counting the same, dividends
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
(define company-screens--clear-difference 2)     ; an average difference this many standard errors from 0 is unlikely to be luck

(define (company-screens--difference-in-words differences)
  "The average difference a period, its standard error, and what they say."
  (let* ((count (vector-length differences))
         (average (vector-mean differences))
         (error (/ (vector-stdev differences) (sqrt count))))
    (if (= error 0)
        (format "The chosen did {:+.2f} points better in every period.\n" average)
        (let ((errors (/ average error)))
          (format "On average the chosen did {:+.2f} points a period better, give or take {:.2f} (a standard error): {:.1f} standard errors from 0, {}.\n"
                  average error errors
                  (if (>= (abs errors) company-screens--clear-difference)
                      "more than luck would often make"
                      "which luck alone could well make"))))))

(define (show-company-screen-results results)
  "Show a table from company-screen-results (with a benchmark's column, if add-benchmark-returns added one), and what it comes to."
  (let* ((known (table-filter results (vector-not (vector-nan? (table-column results "difference %")))))
         (periods (table-row-count known))
         (better (vector-sum (vector> (table-column known "difference %") 0)))
         (benchmark (filter (lambda (name) (string-ends-with? name " return %"))
                            (filter (lambda (name) (not (member name company-screen-results-columns))) (table-column-names results)))))
    (display-table results (map (lambda (name) (list name ".1f")) (append '("chosen return %" "all return %" "difference %") benchmark))
                   :max-rows #f)
    (display (format "\nOver {} {}, the stocks chosen made {:.1f}% and all of them {:.1f}%{}. The chosen did better in {}.\n"
                     periods (if (= periods 1) "period" "periods")
                     (company-screens--compound (table-column known "chosen return %"))
                     (company-screens--compound (table-column known "all return %"))
                     (if (null? benchmark)
                         ""
                         (format ", and {} {:.1f}%" (substring (first benchmark) 0 (- (string-length (first benchmark)) (string-length " return %")))
                                 (company-screens--compound (table-column known (first benchmark)))))
                     better))
    (when (> periods 1)
      (display (company-screens--difference-in-words (table-column known "difference %"))))
    (when (< periods company-screens--enough-periods)
      (display (format "That is too few periods to tell skill from luck: {} or more would begin to.\n" company-screens--enough-periods)))
    (display "Trading costs and taxes are left out.\n")))

; ---------------------------------------------------------------------------
; Screens of days in the past
; ---------------------------------------------------------------------------
; company-screen-as-of makes the screen of a day in the past from what was known then (see lisp_company_screen_history.py for what
; it can't know, and for its survivors: companies that failed or were bought since aren't in it). Saved a month apart, such
; screens are tested by company-screen-results as saved screens are.

(define company-screens--backtest-start (date 2025 1 1))       ; the first first-of-a-month with a year of the database's weekly prices before it
(define company-screens--backtest-least-market-cap 300e6)

(define (company-screens--months-from start end months)
  "The first days of every months-th month from start's month to end (inclusive), oldest first."
  (let loop ((day (date (date-year start) (date-month start) 1)) (days '()))
    (if (> day end)
        (reverse days)
        (loop (date-add-months day months) (cons day days)))))

(define (company-screen-backtest creds path &key (from company-screens--backtest-start) (to (today)) (months 1)
                                                 (least-market-cap company-screens--backtest-least-market-cap) (dividends #t)
                                                 (database '()))
  "Make the screen of the first day of every months-th month from from to to, as it would have been then (company-screen-as-of),
and save each in the SQLite file at path; a day already saved there is skipped, so a run that was stopped carries on. Returns the
days saved (saved-company-screens); then company-screen-results shows how a choice from them would have done. The first time it
takes some minutes a screen, and about 15 more for the dividends; much less on another run the same day. :database is the one with
the weekly prices (the one on Cloudflare, unless you say), which must go back a year before from, for momentum."
  (let ((saved (vector->list (vector-map date->string (table-column (saved-company-screens path) "day")))))
    (dolist (day (filter (lambda (day) (< day (today))) (company-screens--months-from from to months)))
      (unless (member (date->string day) saved)
        (display (format "{}: the screen as it would have been\n" (date->string day)))
        (save-company-screen (if (null? database)
                                 (company-screen-as-of creds day :least-market-cap least-market-cap :dividends dividends)
                                 (company-screen-as-of creds day :least-market-cap least-market-cap :dividends dividends :database database))
                             path :day day))))
  (saved-company-screens path))

(define (company-screens--close-before prices day)
  "The close of the last day before day, in a table of date and close (oldest first)."
  (let ((before (table-filter prices (vector< (table-column prices "date") day))))
    (vector-ref (table-column before "close") (- (table-row-count before) 1))))

(define (company-screens--dividends-between dividends start end)
  "The dividends with ex-dates from start to the day before end, in a table of ex-date and amount."
  (if (= (table-row-count dividends) 0)
      0
      (let ((dates (table-column dividends "ex-date")))
        (vector-sum (vector-select (table-column dividends "amount") (vector-and (vector>= dates start) (vector< dates end)))))))

(define (add-benchmark-returns results creds symbol)
  "results (from company-screen-results) with a column of what symbol (a fund, such as SPY) returned in each period, dividends
included, from the close of the day before from to that of the day before to: \"SPY return %\", say. From Financial Modeling Prep."
  (let* ((first-day (vector-ref (table-column results "from") 0))
         (prices (fmp-prices creds symbol :from (date-add-days first-day -10)))
         (dividends (fmp-dividends creds symbol))
         (returns (map (lambda (from to)
                         (let ((start (company-screens--close-before prices from)) (end (company-screens--close-before prices to)))
                           (* 100 (- (/ (+ end (company-screens--dividends-between dividends from to)) start) 1))))
                       (vector->list (table-column results "from")) (vector->list (table-column results "to")))))
    (table-add-column results (string-append symbol " return %") (list->vector returns))))
