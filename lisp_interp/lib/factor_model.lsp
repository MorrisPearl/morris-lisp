; factor_model.lsp
; ================
; What a stock's (or a fund's, or a portfolio's) returns have in common with the Fama-French factors -- the market, small
; companies against big ones, cheap stocks against expensive ones, and, if you ask, profitability, investment and
; momentum (see fama-french-factors) -- and what is left over, its alpha.
;
;   (factor-exposures returns factors [:frequency f :column c :factors names :lags n])
;                                                          the regression of returns, less the risk-free rate, on the factors
;   (stock-factor-exposures creds symbol [:years n :frequency f :five #t :momentum #t :lags n])
;                                                          the same for a stock's prices from Schwab
;   (show-factor-exposures fit)                            what was found, as a table and a few lines
;
; The regression is
;
;     return - risk-free = alpha + b1 * market-excess + b2 * size + b3 * value + ... + miss
;
; Each b is the stock's exposure to a factor: a market exposure of 1.2 means the stock rose 1.2% more than Treasury
; bills, on average, in a month the market did 1%; a size exposure above 0 means it moved with small companies; a value
; exposure above 0, with cheap ones. alpha is what it earned, on average, beyond what its exposures account for, a
; period at a time (annualized in the fit's alpha-per-year). r-squared is the share of the variance of its returns the
; factors account for; the rest is the stock's own.
;
; The returns are matched to the factors' by period: by month for monthly returns, by week (the Monday it starts) for
; weekly, by day for daily. So a month's return can be dated on any day of the month -- Schwab dates a monthly price
; by the month's first day, the factor library by its last.
;
; With :lags n the standard errors allow for misses that go together over n periods (Newey-West), as
; linear-regression's :lags does; it doesn't change the exposures.

(define factor-model-periods-per-year '(("monthly" . 12) ("weekly" . 52) ("daily" . 252)))
(define factor-model-monday 1)          ; date-day-of-week gives 1 for Monday

(defstruct factor-fit
  model                ; the linear-regression model, for model-report and the rest
  exposures            ; a table of term (intercept is alpha), coefficient, std_error, t_value, p_value
  alpha                ; alpha a period at a time
  alpha-per-year       ; alpha times the periods in a year
  r-squared            ; the share of the variance of the excess returns the factors account for
  periods              ; how many periods the regression used
  first-date           ; the first and last of them (the returns' dates)
  last-date
  frequency)

(define (factor-model--period-key day frequency)
  "The period day falls in, as a value that is the same for every day of it: the month's number, the week's Monday,
or the day itself."
  (cond ((equal? frequency "monthly") (date->month-number day))
        ((equal? frequency "weekly") (date-add-days day (- factor-model-monday (date-day-of-week day))))
        ((equal? frequency "daily") day)
        (else (error "factor-exposures: :frequency is \"monthly\", \"weekly\", or \"daily\", not" frequency))))

(define (factor-model--with-period table frequency)
  "table with a period column, each row's period (see factor-model--period-key)."
  (table-add-column table "period"
                    (list->vector (map (lambda (day) (factor-model--period-key day frequency))
                                       (vector->list (table-column table "date"))))))

(define (factor-model--factor-names factors)
  "The factors' columns: every column but date, risk-free and period."
  (filter (lambda (name) (not (member name '("date" "risk-free" "period")))) (table-column-names factors)))

(define (factor-model--r-squared model predictors excess)
  (- 1 (/ (vector-variance (model-residuals model predictors excess)) (vector-variance excess))))

(define (factor-exposures returns factors &key (frequency "monthly") (column "return") (factor-names '()) (lags 0))
  "The regression of returns, less the risk-free rate, on the factors: a factor-fit (see the top of factor_model.lsp).
returns is a table with a date column and a column of returns, as fractions (column, \"return\" unless given); factors
is a table from fama-french-factors at the same frequency (\"monthly\", \"weekly\", or \"daily\"). factor-names picks
some of the factors' columns (all of them, unless given). lags allows for misses that go together over that many
periods in the standard errors."
  (let* ((names (if (null? factor-names) (factor-model--factor-names factors) factor-names))
         (keyed-returns (factor-model--with-period (table-select returns (list "date" column)) frequency))
         (keyed-factors (table-drop-columns (factor-model--with-period factors frequency) '("date")))
         (joined (table-join keyed-returns keyed-factors "period"))
         (usable (table-filter joined (vector-not (vector-nan? (table-column joined column)))))
         (excess (vector-sub (table-column usable column) (table-column usable "risk-free")))
         (predictors (map (lambda (name) (cons name (table-column usable name))) names))
         (model (if (> lags 0)
                    (linear-regression predictors (cons "excess return" excess) :lags lags)
                    (linear-regression predictors (cons "excess return" excess))))
         (periods-per-year (cdr (assoc frequency factor-model-periods-per-year)))
         (dates (table-column usable "date")))
    (make-factor-fit :model model
                     :exposures (model-coefficient-table model)
                     :alpha (model-intercept model)
                     :alpha-per-year (* periods-per-year (model-intercept model))
                     :r-squared (factor-model--r-squared model predictors excess)
                     :periods (table-row-count usable)
                     :first-date (vector-ref dates 0)
                     :last-date (vector-ref dates (- (vector-length dates) 1))
                     :frequency frequency)))

(define (factor-model--returns-from-prices history)
  "A table of date and return from a price history (date and close): each period's close over the one before, less 1.
The first period, which has none before it, is left out."
  (let ((returns (vector-pct-change (table-column history "close") 1)))
    (table-slice (make-table "date" (table-column history "date") "return" returns) 1 (table-row-count history))))

(define (stock-factor-exposures creds symbol &key (years 5) (frequency "monthly") (five #f) (momentum #f) (lags 0)
                                              (end-date (today)))
  "factor-exposures for a stock, an ETF or a fund, from its prices over the last years (Schwab's price history at the
frequency) and the Fama-French factors (fama-french-factors, with :five and :momentum). Schwab's prices leave out
dividends, so its returns are the price's alone, and alpha is lower than the stock's whole return's by about its
dividend yield."
  (let ((history (schwab-price-history creds symbol :start-date (date-add-years end-date (- years)) :end-date end-date
                                       :frequency frequency))
        (factors (fama-french-factors :frequency frequency :five five :momentum momentum)))
    (factor-exposures (factor-model--returns-from-prices history) factors :frequency frequency :lags lags)))

(define (show-factor-exposures fit)
  "Shows a factor-fit: each exposure with its standard error, t value and p value (the intercept is alpha), and then
alpha a year, r-squared, and the periods it is from."
  (display-table (factor-fit-exposures fit)
                 '(("coefficient" ".4f") ("std_error" ".4f") ("t_value" ".2f") ("p_value" ".3f")))
  (display (format "alpha a year {:.2%}, r-squared {:.2f}, {} {} periods from {} to {}"
                   (factor-fit-alpha-per-year fit) (factor-fit-r-squared fit) (factor-fit-periods fit)
                   (factor-fit-frequency fit) (date->string (factor-fit-first-date fit))
                   (date->string (factor-fit-last-date fit))))
  (newline))
