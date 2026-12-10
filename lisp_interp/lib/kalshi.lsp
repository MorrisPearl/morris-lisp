; kalshi.lsp
;
; Kalshi's prediction markets, and the chance of each of their answers worked out from a forecast, to find the
; markets whose prices are out of line -- and to test, on past days, whether trading on that would have made money.
; See "Kalshi prediction markets" in lisp_forecasting_manual.md.
;
; A MARKET is a yes-or-no contract that pays $1 if its answer comes true: "Will the high temperature in New York's
; Central Park on December 10 be 51 to 52 degrees?" Its price, from 1 to 99 cents, is the chance the market gives
; it. The markets of one EVENT (the high on December 10) split the possible numbers into ranges, one market each.
; A SERIES is the same kind of event every day (KXHIGHNY: New York's high, each day). Kalshi's prices, past and
; present, are public: no account is needed to read them.
;
; Each market here has its range as LOW and HIGH, the numbers it covers: a market on "51 to 52 degrees" of a number
; given in whole degrees covers 50.5 to 52.5, one on "57 or above" 56.5 to infinity, so that a forecast of the
; number, which is not in whole degrees, gives each market its chance. (:step says how the number is given: 1 for
; whole degrees, 0.1 for a figure such as the CPI's monthly change.)
;
; WEATHER. A forecast of tomorrow's high temperature is off by a couple of degrees, and by how much, and which way,
; depends on the place, the season, and the forecast. Nine weather models' forecasts (weather-models) are each
; corrected by how far off they were on the days before, and averaged, each weighted by how steady its errors were;
; the chance of each range comes from the combined forecast and the errors it made on the days before: the forecast
; plus each past error is one of the numbers it may turn out to be (as in empirical-bins, in forecasting.lsp). The
; forecasts are Open-Meteo's (open-meteo.com; no key needed), for the weather station the market is settled on;
; the numbers it turned out to be are the markets' own settled values.
;
;   kalshi-markets            a series' markets now, with their ranges and prices
;   kalshi-settled-markets    its markets that have been settled, back as far as Kalshi keeps them
;   weather-model-forecasts   each model's forecast of a day's high (or low) at a series' station
;   weather-model-weights     how the models are combined for a day: their biases, spreads, and weights
;   weather-forecast-errors   how far off one model's forecasts were, on the days before a date
;   kalshi-weather-compare    the markets of a day beside the chances the forecasts give them, and the edge
;   kalshi-weather-backtest   the same on past days, at the prices of the time: the trades, and what they made
;
; FEES. Kalshi charges a taker a fee of 0.07 x price x (1 - price) per contract (at most 1.75 cents, at 50 cents),
; rounded up to the cent on each order: kalshi-order-fee. An edge here is what is left after that fee, on an order
; of so many contracts.
;
; Usage:
;   (kalshi-markets "KXHIGHNY")
;   (kalshi-weather-compare "KXHIGHNY")                    ; tomorrow's markets
;   (kalshi-weather-backtest "KXHIGHNY" :from (date 2026 6 1) :to (date 2026 11 30))

(define kalshi-api "https://api.elections.kalshi.com/trade-api/v2")
(define kalshi--taker-fee-rate 0.07)        ; the fee is this times the price times one less the price
(define kalshi--page-size 1000)             ; the most markets Kalshi sends in one answer
(define kalshi--price-cache-hours 0.05)     ; prices of open markets are kept 3 minutes
(define kalshi--history-cache-hours (* 24 30))   ; what is settled doesn't change: kept 30 days
(define kalshi--seconds-per-hour 3600)
(define kalshi--seconds-per-day 86400)
(define kalshi--least-errors 20)            ; fewer past errors than this are too few to forecast with

; ---------------------------------------------------------------------------
; 1. Kalshi's answers
; ---------------------------------------------------------------------------

(define kalshi--tries 6)                    ; a request refused for coming too fast (or not answered in time) is tried
                                            ; this many times in all,
(define kalshi--first-wait-seconds 1)       ; after waiting this long, and twice as long before each try after

(define (kalshi-get path &optional (parameters '()) (cache-hours kalshi--price-cache-hours))
  "Kalshi's answer to a request of its API (path, such as \"/markets\", and parameters, a list of (name . value)
pairs), as Lisp data: a JSON object is a hash table. Kept for cache-hours. Kalshi refuses requests that come too
fast (HTTP 429), and sometimes doesn't answer in time: such a request is tried again, after a wait."
  (let ((url (if (null? parameters)
                 (string-append kalshi-api path)
                 (http-url (string-append kalshi-api path) parameters))))
    (let try ((tries-left kalshi--tries) (wait kalshi--first-wait-seconds))
      (catch-error (http-get-json url cache-hours)
                   (message)
                   (if (and (> tries-left 1) (or (string-contains? message "HTTP 429")
                                                 (string-contains? message "timed out")))
                       (begin (sleep wait)
                              (try (- tries-left 1) (* 2 wait)))
                       (error message))))))

(define (kalshi--all-pages path parameters key cache-hours)
  "Every item of a list that Kalshi sends a page at a time (the markets of a series, say): the items under key of
each page, the next page asked for with the cursor of the one before, until a page has none."
  (let loop ((cursor "") (items '()))
    (let* ((answer (kalshi-get path
                               (append parameters
                                       (list (cons "limit" kalshi--page-size))
                                       (if (equal? cursor "") '() (list (cons "cursor" cursor))))
                               cache-hours))
           (page (hash-table-ref answer key '()))
           (next (hash-table-ref answer "cursor" "")))
      (if (or (null? page) (null? next) (equal? next ""))
          (append items page)
          (loop next (append items page))))))

(define (kalshi--missing? x)
  "Whether a number is NaN, the number that stands for one Kalshi didn't give (NaN is the one number not equal to
itself)."
  (not (= x x)))

(define (kalshi--number value)
  "A number from Kalshi, which writes most of them as text (\"0.6900\"): NaN where there is none, or where the text
isn't a number (some old markets were settled on a word, \"No\", or a range, \"70° to 71°\")."
  (cond ((number? value) value)
        ((or (null? value) (equal? value "")) nan)
        (else (catch-error (string->number value) (message) nan))))

; ---------------------------------------------------------------------------
; 2. Markets
; ---------------------------------------------------------------------------

(defstruct kalshi-market
  ticker          ; KXHIGHNY-26DEC10-B51.5
  event           ; KXHIGHNY-26DEC10
  day             ; the day the event is about: 2026-12-10
  range           ; the range as Kalshi words it: "51° to 52°"
  low high        ; the numbers the market covers (see the top of the file)
  yes-bid yes-ask ; the best prices to sell and to buy "yes" at, in dollars
  last-price      ; the price of the last trade
  volume          ; the number of contracts traded
  result          ; "yes" or "no" once settled, else ""
  settled-value)  ; the number the market was settled on (the day's high), once settled, else NaN

(define kalshi--months '(("JAN" . 1) ("FEB" . 2) ("MAR" . 3) ("APR" . 4) ("MAY" . 5) ("JUN" . 6)
                         ("JUL" . 7) ("AUG" . 8) ("SEP" . 9) ("OCT" . 10) ("NOV" . 11) ("DEC" . 12)))

(define (kalshi--event-day event)
  "The day of an event from its ticker, which ends with it as year, month, and day: KXHIGHNY-26DEC10 is
2026-12-10. '() if it doesn't."
  (let ((text (car (last (string-split event "-")))))
    (if (and (= (string-length text) 7) (assoc (substring text 2 5) kalshi--months))
        (date (+ 2000 (string->number (substring text 0 2)))
              (cdr (assoc (substring text 2 5) kalshi--months))
              (string->number (substring text 5 7)))
        '())))

(define (kalshi--range strike-type floor cap step)
  "The numbers a market covers, (low . high), from how Kalshi gives its range: between floor and cap (both
included), greater than floor, or less than cap, of a number given in steps of step (1 for whole degrees)."
  (let ((half (/ step 2)))
    (cond ((equal? strike-type "between") (cons (- floor half) (+ cap half)))
          ((equal? strike-type "greater") (cons (+ floor half) inf))
          ((equal? strike-type "less") (cons (- inf) (- cap half)))
          (else (cons nan nan)))))

(define (kalshi--market json step)
  "A kalshi-market from Kalshi's description of one (a hash table)."
  (let ((range (kalshi--range (hash-table-ref json "strike_type" "")
                              (kalshi--number (hash-table-ref json "floor_strike" '()))
                              (kalshi--number (hash-table-ref json "cap_strike" '()))
                              step)))
    (make-kalshi-market
     :ticker (hash-table-ref json "ticker")
     :event (hash-table-ref json "event_ticker")
     :day (kalshi--event-day (hash-table-ref json "event_ticker"))
     :range (hash-table-ref json "yes_sub_title" "")
     :low (car range)
     :high (cdr range)
     :yes-bid (kalshi--number (hash-table-ref json "yes_bid_dollars" '()))
     :yes-ask (kalshi--number (hash-table-ref json "yes_ask_dollars" '()))
     :last-price (kalshi--number (hash-table-ref json "last_price_dollars" '()))
     :volume (kalshi--number (hash-table-ref json "volume_fp" '()))
     :result (hash-table-ref json "result" "")
     :settled-value (kalshi--number (hash-table-ref json "expiration_value" '())))))

(define (kalshi--sorted-markets markets)
  "The markets by day, and within a day by the numbers they cover: sorted by the low end of their ranges, and then
by day (sort keeps the order of those with the same day)."
  (sort (sort markets kalshi-market-low)
        (lambda (m) (days-between (date 2000 1 1) (kalshi-market-day m)))))

(define (kalshi-market-list series &key (status "open") (step 1))
  "The markets of a series (\"KXHIGHNY\") that Kalshi lists with this status -- \"open\", \"closed\" (no longer
trading, not yet settled), or \"settled\" (the last couple of months; kalshi-settled-markets has the rest) -- as a
list of kalshi-market structs, by day and range."
  (kalshi--sorted-markets
   (map (lambda (json) (kalshi--market json step))
        (kalshi--all-pages "/markets" (list (cons "series_ticker" series) (cons "status" status)) "markets"
                           (if (equal? status "settled") kalshi--history-cache-hours kalshi--price-cache-hours)))))

(define (kalshi-markets series &key (status "open") (step 1))
  "The markets of a series now, as a table: a row per market, with its ticker, day, range, the numbers it covers
(low, high), its bid, ask, and last price (in dollars), and the contracts traded. See kalshi-market-list."
  (table-from-rows (kalshi-market-list series :status status :step step)
                   (list "ticker" "day" "range" "low" "high" "yes-bid" "yes-ask" "last-price" "volume")))

(define (kalshi-settled-markets series &key (step 1))
  "Every settled market of a series that Kalshi keeps, as a list of kalshi-market structs, by day and range: those
settled before Kalshi's cutoff (a couple of months ago) from its historical records, the rest from its markets."
  (let* ((old (kalshi--all-pages "/historical/markets" (list (cons "series_ticker" series)) "markets"
                                 kalshi--history-cache-hours))
         (recent (kalshi--all-pages "/markets" (list (cons "series_ticker" series) (cons "status" "settled"))
                                    "markets" kalshi--history-cache-hours))
         (seen (make-hash-table))
         (markets '()))
    (dolist (json (append recent old))
      (unless (hash-table-ref seen (hash-table-ref json "ticker") #f)
        (hash-table-set! seen (hash-table-ref json "ticker") #t)
        (push (kalshi--market json step) markets)))
    (kalshi--sorted-markets (filter (lambda (m) (not (null? (kalshi-market-day m)))) markets))))

(define (kalshi-settled-values markets)
  "The number each day's event was settled on (the day's high, say), from its settled markets: a hash table of day
-> number."
  (let ((values (make-hash-table)))
    (dolist (m markets)
      (unless (kalshi--missing? (kalshi-market-settled-value m))
        (hash-table-set! values (kalshi-market-day m) (kalshi-market-settled-value m))))
    values))

(define (kalshi-fee price)
  "Kalshi's fee to a taker for one contract bought (or sold) at price, in dollars, before it is rounded up to the
cent on the order: 0.07 x price x (1 - price)."
  (* kalshi--taker-fee-rate price (- 1 price)))

(define kalshi--cents-per-dollar 100)
(define kalshi--rounding-slack 1e-9)        ; (so that 2 cents worked out as 2.0000000001 isn't rounded up to 3)

(define (kalshi-order-fee price contracts)
  "Kalshi's fee to a taker for an order of contracts bought (or sold) at price, in dollars, as it charges it: 0.07 x
contracts x price x (1 - price), rounded up to the cent. One contract at 50 cents pays 2 cents, not 1.75; a hundred
pay $1.75."
  (/ (ceiling (- (* kalshi--cents-per-dollar contracts (kalshi-fee price)) kalshi--rounding-slack))
     kalshi--cents-per-dollar))

; ---------------------------------------------------------------------------
; 3. Weather stations, and Open-Meteo's forecasts for them
; ---------------------------------------------------------------------------

(defstruct weather-station
  name                ; "New York (Central Park)"
  latitude longitude
  time-zone           ; for the days: "America/New_York"
  utc-offset          ; hours from UTC in standard time: -5
  series)             ; Kalshi's series settled on the station's highs and lows

; The stations of Kalshi's daily high and low temperature series in the United States, as the markets' rules name
; them (Central Park for New York, Midway for Chicago, and the airports), with where they are.
(define weather-stations
  (list
   (make-weather-station :name "New York (Central Park)" :latitude 40.779 :longitude -73.969
                         :time-zone "America/New_York" :utc-offset -5 :series '("KXHIGHNY" "KXLOWTNYC"))
   (make-weather-station :name "Chicago (Midway)" :latitude 41.786 :longitude -87.752
                         :time-zone "America/Chicago" :utc-offset -6 :series '("KXHIGHCHI" "KXLOWTCHI"))
   (make-weather-station :name "Miami" :latitude 25.788 :longitude -80.317
                         :time-zone "America/New_York" :utc-offset -5 :series '("KXHIGHMIA"))
   (make-weather-station :name "Austin" :latitude 30.183 :longitude -97.680
                         :time-zone "America/Chicago" :utc-offset -6 :series '("KXHIGHAUS" "KXLOWTAUS"))
   (make-weather-station :name "Los Angeles (LAX)" :latitude 33.938 :longitude -118.389
                         :time-zone "America/Los_Angeles" :utc-offset -8 :series '("KXHIGHLAX" "KXLOWTLAX"))
   (make-weather-station :name "Denver" :latitude 39.847 :longitude -104.656
                         :time-zone "America/Denver" :utc-offset -7 :series '("KXHIGHDEN" "KXLOWTDEN"))
   (make-weather-station :name "Philadelphia" :latitude 39.873 :longitude -75.227
                         :time-zone "America/New_York" :utc-offset -5 :series '("KXHIGHPHIL" "KXLOWTPHIL"))
   (make-weather-station :name "Boston" :latitude 42.361 :longitude -71.010
                         :time-zone "America/New_York" :utc-offset -5 :series '("KXHIGHTBOS"))
   (make-weather-station :name "Dallas (DFW)" :latitude 32.898 :longitude -97.019
                         :time-zone "America/Chicago" :utc-offset -6 :series '("KXHIGHTDAL" "KXLOWTDAL"))
   (make-weather-station :name "Seattle" :latitude 47.449 :longitude -122.309
                         :time-zone "America/Los_Angeles" :utc-offset -8 :series '("KXHIGHTSEA" "KXLOWTSEA"))
   (make-weather-station :name "Atlanta" :latitude 33.630 :longitude -84.442
                         :time-zone "America/New_York" :utc-offset -5 :series '("KXHIGHTATL"))
   (make-weather-station :name "Washington (National)" :latitude 38.848 :longitude -77.034
                         :time-zone "America/New_York" :utc-offset -5 :series '("KXHIGHTDC"))
   (make-weather-station :name "San Francisco (SFO)" :latitude 37.619 :longitude -122.375
                         :time-zone "America/Los_Angeles" :utc-offset -8 :series '("KXHIGHTSFO" "KXLOWTSFO"))
   (make-weather-station :name "Phoenix" :latitude 33.428 :longitude -112.004
                         :time-zone "America/Phoenix" :utc-offset -7 :series '("KXHIGHTPHX"))
   (make-weather-station :name "Las Vegas" :latitude 36.072 :longitude -115.163
                         :time-zone "America/Los_Angeles" :utc-offset -8 :series '("KXHIGHTLV"))
   (make-weather-station :name "Minneapolis" :latitude 44.883 :longitude -93.229
                         :time-zone "America/Chicago" :utc-offset -6 :series '("KXHIGHTMIN"))
   (make-weather-station :name "San Antonio" :latitude 29.534 :longitude -98.470
                         :time-zone "America/Chicago" :utc-offset -6 :series '("KXHIGHTSATX" "KXLOWTSATX"))
   (make-weather-station :name "New Orleans" :latitude 29.993 :longitude -90.251
                         :time-zone "America/Chicago" :utc-offset -6 :series '("KXHIGHTNOLA"))
   (make-weather-station :name "Houston (Hobby)" :latitude 29.646 :longitude -95.279
                         :time-zone "America/Chicago" :utc-offset -6 :series '("KXHIGHTHOU" "KXLOWTHOU"))
   (make-weather-station :name "Oklahoma City" :latitude 35.389 :longitude -97.601
                         :time-zone "America/Chicago" :utc-offset -6 :series '("KXHIGHTOKC"))))

(define (weather-station-of series)
  "The weather station a series is settled on, or an error that lists the series there are stations for."
  (let ((found (filter (lambda (s) (member series (weather-station-series s))) weather-stations)))
    (if (null? found)
        (error (string-append "weather-station-of: no station is known for the series " series
                              " -- these have one: "
                              (string-join (apply append (map weather-station-series weather-stations)) " ")))
        (car found))))

(define (weather--low-series? series)
  "Whether a series is of the day's low temperature (its name has LOW in it), not its high."
  (string-contains? series "LOW"))

(define weather-forecast-url "https://api.open-meteo.com/v1/forecast")
(define weather-history-url "https://previous-runs-api.open-meteo.com/v1/forecast")
(define weather--forecast-cache-hours 1)

(define (weather--place station)
  "The parameters of an Open-Meteo request that say where, in what units, and in which time zone's days."
  (list (cons "latitude" (weather-station-latitude station))
        (cons "longitude" (weather-station-longitude station))
        (cons "temperature_unit" "fahrenheit")
        (cons "timezone" (weather-station-time-zone station))))

(define (weather--daily-extremes times temperatures low?)
  "The highest (or, if low?, lowest) of hourly temperatures each day: a hash table of day -> temperature. times
are Open-Meteo's hours (\"2026-12-10T15:00\"); an hour with no temperature ('()) is left out."
  (let ((days (make-hash-table)))
    (for-each (lambda (time temperature)
                (unless (null? temperature)
                  (let* ((day (string->date (substring time 0 10)))
                         (before (hash-table-ref days day '())))
                    (hash-table-set! days day
                                     (cond ((null? before) temperature)
                                           (low? (min before temperature))
                                           (else (max before temperature)))))))
              times temperatures)
    days))

; The weather models whose forecasts are combined: those of the United States (NOAA's GFS, its National Blend of Models,
; and its HRRR for the next two days), Europe's (ECMWF), Germany's (ICON), Canada's (GEM), Japan's (JMA), France's
; (ARPEGE), and Britain's (the UK Met Office's), as Open-Meteo names them. Open-Meteo's other "seamless" models are
; Europe's regional ones, which outside Europe are these again; and its "gfs_seamless" is, in the United States for
; the next two days, the HRRR itself, so the GFS is "gfs_global". Each is a forecast made its own way; their errors
; are partly their own, so an average of them is usually nearer than any one.
(define weather-models '("gfs_global" "ncep_nbm_conus" "ncep_hrrr_conus" "ecmwf_ifs025" "icon_seamless"
                         "gem_seamless" "jma_seamless" "meteofrance_seamless" "ukmo_seamless"))

; Open-Meteo's own pick of the best model for each place and time: a forecast of one model, for comparison.
(define weather-single-model '("best_match"))

(define (weather--model-temperatures hourly variable model)
  "A model's hourly temperatures in Open-Meteo's answer: under variable_model (temperature_2m_gfs_seamless) when
several models were asked for, under variable alone when one was. '() if it has none."
  (hash-table-ref hourly (string-append variable "_" model) (hash-table-ref hourly variable '())))

(define (weather--model-days hourly variable models low?)
  "Each model's highs (or, if low?, lows) of each day in Open-Meteo's hourly answer: a hash table of model -> (a hash
table of day -> temperature)."
  (let ((by-model (make-hash-table)))
    (dolist (model models)
      (let ((temperatures (weather--model-temperatures hourly variable model)))
        (unless (null? temperatures)
          (hash-table-set! by-model model (weather--daily-extremes (hash-table-ref hourly "time") temperatures low?)))))
    by-model))

(define (weather-model-forecasts series day &key (models weather-models))
  "The latest forecasts of the high (or, for a series of lows, the low) temperature on day, in degrees Fahrenheit, at
the station the series is settled on, of each of the weather models: a hash table of model -> forecast (a model
with none for the day is left out)."
  (let* ((station (weather-station-of series))
         (answer (http-get-json (http-url weather-forecast-url
                                          (append (weather--place station)
                                                  (list (cons "hourly" "temperature_2m")
                                                        (cons "models" (string-join models ","))
                                                        (cons "start_date" (date->string day))
                                                        (cons "end_date" (date->string day)))))
                                weather--forecast-cache-hours))
         (by-model (weather--model-days (hash-table-ref answer "hourly") "temperature_2m" models
                                        (weather--low-series? series)))
         (forecasts (make-hash-table)))
    (dolist (model models)
      (let ((forecast (hash-table-ref (hash-table-ref by-model model (make-hash-table)) day '())))
        (unless (null? forecast)
          (hash-table-set! forecasts model forecast))))
    forecasts))

(define (weather-forecast series day)
  "Open-Meteo's latest forecast of the high (or, for a series of lows, the low) temperature on day, in degrees
Fahrenheit, at the station the series is settled on, from the model it picks as the best there: the highest
(lowest) of its hourly forecasts of that day."
  (hash-table-ref (weather-model-forecasts series day :models weather-single-model) (car weather-single-model) '()))

(define (weather-model-history series start end &key (lead 1) (models weather-models))
  "The forecasts each weather model made of each day's high (or low) at a series' station, from start to end: a hash
table of model -> (a hash table of day -> forecast). lead is how many days ahead they were made, 1 or more: 1 is
the forecast of each hour made a day before it (as on the afternoon before, for the next day). Open-Meteo's record
of the latest forecast of each hour (lead 0) isn't used: for the afternoon it has runs made later than the
morning, with hindsight a trader in the morning didn't have."
  (unless (>= lead 1)
    (error "weather-model-history: lead must be 1 or more -- the latest forecasts of each hour were made with hindsight"))
  (let* ((station (weather-station-of series))
         (variable (string-append "temperature_2m_previous_day" (number->string lead)))
         (answer (http-get-json (http-url weather-history-url
                                          (append (weather--place station)
                                                  (list (cons "hourly" variable)
                                                        (cons "models" (string-join models ","))
                                                        (cons "start_date" (date->string start))
                                                        (cons "end_date" (date->string end)))))
                                (if (< (days-between end (today)) 2) weather--forecast-cache-hours kalshi--history-cache-hours))))
    (weather--model-days (hash-table-ref answer "hourly") variable models (weather--low-series? series))))

(define (weather-forecast-history series start end &key (lead 1))
  "The forecasts that Open-Meteo's pick of the best model made of each day's high (or low) at a series' station, from
start to end: a hash table of day -> forecast. lead is as for weather-model-history."
  (hash-table-ref (weather-model-history series start end :lead lead :models weather-single-model)
                  (car weather-single-model) (make-hash-table)))

; ---------------------------------------------------------------------------
; 4. How far off the forecasts were, and the chance of each range
; ---------------------------------------------------------------------------

(define (weather--errors-between settled forecasts first-day last-day)
  "The errors of the forecasts of the days from first-day to last-day that have both a settled value (in the hash
table settled) and a forecast (in forecasts): a list of (day actual forecast error), by day. The error is what it
turned out to be less the forecast."
  (let ((rows '()))
    (do ((day first-day (date-add-days day 1)))
        ((> (days-between last-day day) 0) (reverse rows))
      (let ((actual (hash-table-ref settled day '()))
            (forecast (hash-table-ref forecasts day '())))
        (unless (or (null? actual) (null? forecast))
          (push (list day actual forecast (- actual forecast)) rows))))))

(define (weather--recorded-lead lead)
  "The lead of the recorded forecasts to judge forecasts of a lead by: the same, but at least 1 (see
weather-forecast-history). For a forecast made on the day itself, those of the day before are the freshest there
are without hindsight, and are off by a little more."
  (max lead 1))

(define (weather--error-rows series day days lead)
  "How far off the forecasts (made lead days ahead) of a series' highs (or lows) were on the days days before day,
for those that have been settled: a list of (day actual forecast error), by day."
  (let ((last-day (date-add-days day -1))
        (first-day (date-add-days day (- days))))
    (weather--errors-between (kalshi-settled-values (kalshi-settled-markets series))
                             (weather-forecast-history series first-day last-day :lead (weather--recorded-lead lead))
                             first-day last-day)))

(define (weather-forecast-errors series &key (day (today)) (days 90) (lead 1))
  "How far off the forecasts (made lead days ahead) of a series' highs (or lows) were, on the days before day: a
table of each of the last days days that has been settled, the number it was settled on, the forecast, and the
error (the actual less the forecast)."
  (table-from-rows (weather--error-rows series day days lead) (list "day" "actual" "forecast" "error")))

; COMBINING THE MODELS. Each model is corrected by its bias -- how far off its forecasts were on average, on the
; days before -- and weighted by how steady its errors were: by one over their variance once the bias is taken out.
; The combined forecast is the weighted average of the corrected forecasts, and its chances come, as for one
; model, from the errors the combined forecast would have made on the days before. With one model, that is the
; model's forecast plus its past errors.

(define weather--least-spread 0.5)          ; a model's errors are taken to spread by at least this many degrees

(defstruct weather-model-fit
  model       ; Open-Meteo's name for the model
  bias        ; how far off its forecasts were on average (what it turned out to be less the forecast)
  spread      ; the standard deviation of its errors, with the bias taken out
  weight)     ; one over the square of the spread

(define (weather--model-fits models histories settled first-day last-day)
  "The fit of each of the models that has forecasts of at least kalshi--least-errors of the settled days from
first-day to last-day, in histories (model -> (day -> forecast)): a list of weather-model-fit."
  (let ((fits '()))
    (dolist (model models)
      (let ((errors (map fourth (weather--errors-between settled (hash-table-ref histories model (make-hash-table))
                                                         first-day last-day))))
        (when (>= (length errors) kalshi--least-errors)
          (let* ((bias (kalshi--average errors))
                 (spread (max weather--least-spread
                              (sqrt (kalshi--average (map (lambda (e) (expt (- e bias) 2)) errors))))))
            (push (make-weather-model-fit :model model :bias bias :spread spread :weight (/ 1 (* spread spread)))
                  fits)))))
    (reverse fits)))

(define (weather--combined fits forecast-of)
  "The weighted average of the models' forecasts, each corrected by its bias: (forecast-of model) is the model's
forecast, or '() if it has none, and those without one are left out. '() if none has one."
  (let ((total 0) (weights 0))
    (dolist (fit fits)
      (let ((forecast (forecast-of (weather-model-fit-model fit))))
        (unless (null? forecast)
          (set! total (+ total (* (weather-model-fit-weight fit) (+ forecast (weather-model-fit-bias fit)))))
          (set! weights (+ weights (weather-model-fit-weight fit))))))
    (if (= weights 0) '() (/ total weights))))

(define (weather--ensemble forecasts-of-day histories settled first-day last-day models)
  "The combined forecast of a day, and the errors the combined forecast made on the settled days from first-day to
last-day: (forecast . errors), or '() if no model has both a forecast of the day and enough past errors.
forecasts-of-day is a hash table of model -> its forecast of the day; histories of model -> (day -> forecast)."
  (let* ((fits (weather--model-fits (filter (lambda (m) (not (null? (hash-table-ref forecasts-of-day m '())))) models)
                                    histories settled first-day last-day))
         (forecast (weather--combined fits (lambda (model) (hash-table-ref forecasts-of-day model '()))))
         (errors '()))
    (if (null? forecast)
        '()
        (begin
          (do ((day first-day (date-add-days day 1)))
              ((> (days-between last-day day) 0) 'done)
            (let ((actual (hash-table-ref settled day '()))
                  (past (weather--combined fits (lambda (model)
                                                  (hash-table-ref (hash-table-ref histories model (make-hash-table))
                                                                  day '())))))
              (unless (or (null? actual) (null? past))
                (push (- actual past) errors))))
          (cons forecast (reverse errors))))))

(define (weather-model-weights series &key (day (date-add-days (today) 1)) (days 90) (lead 1) (models weather-models))
  "How the weather models are combined for a day (tomorrow, unless given): a table of each model's latest forecast
of the day, its bias and the spread of its errors (in degrees) on the days days before, its corrected forecast,
and its weight in percent; and a last row, \"combined\", with the combined forecast and the spread of its errors."
  (let* ((last-day (date-add-days day (- -1 lead)))
         (first-day (date-add-days last-day (- 1 days)))
         (settled (kalshi-settled-values (kalshi-settled-markets series)))
         (histories (weather-model-history series first-day last-day :lead (weather--recorded-lead lead) :models models))
         (forecasts (weather-model-forecasts series day :models models))
         (fits (weather--model-fits (filter (lambda (m) (not (null? (hash-table-ref forecasts m '())))) models)
                                    histories settled first-day last-day))
         (total-weight (apply + (map weather-model-fit-weight fits)))
         (ensemble (weather--ensemble forecasts histories settled first-day last-day models))
         (tenth (lambda (x) (/ (round (* 10 x)) 10))))
    (when (null? ensemble)
      (error "weather-model-weights: no model has both a forecast of the day and enough past days -- give more :days"))
    (table-from-rows
     (append (map (lambda (fit)
                    (let ((forecast (hash-table-ref forecasts (weather-model-fit-model fit))))
                      (list (weather-model-fit-model fit) (tenth forecast) (tenth (weather-model-fit-bias fit))
                            (tenth (weather-model-fit-spread fit)) (tenth (+ forecast (weather-model-fit-bias fit)))
                            (kalshi--percent (/ (weather-model-fit-weight fit) total-weight)))))
                  fits)
             (list (list "combined" nan nan (tenth (vector-stdev (list->vector (cdr ensemble)))) (tenth (car ensemble))
                         100)))
     (list "model" "forecast" "bias" "spread" "corrected" "weight %"))))

(define (weather-chance low high forecast errors)
  "The chance that the number is from low to high, if it is forecast plus one of the past errors, each as likely
as the others (as in empirical-bins, in forecasting.lsp)."
  (let ((inside (filter (lambda (e) (let ((x (+ forecast e))) (and (>= x low) (< x high)))) errors)))
    (/ (length inside) (length errors))))

(define (kalshi--percent fraction)
  "A fraction as a percent, to a tenth: NaN stays NaN."
  (if (kalshi--missing? fraction) nan (/ (round (* 1000 fraction)) 10)))

(define (kalshi--fee-a-contract price contracts)
  "The fee on each contract of an order of contracts at price, as Kalshi charges it (rounded up to the cent on the
order)."
  (/ (kalshi-order-fee price contracts) contracts))

(define (kalshi--edge-row market chance contracts)
  "A market's row for the comparisons: what it is, its prices, the chance, and the edge of buying yes at the ask and
of buying no (selling yes) at the bid, after the fee on an order of contracts."
  (let* ((bid (kalshi-market-yes-bid market))
         (ask (kalshi-market-yes-ask market))
         (buy-yes (if (> ask 0) (- chance ask (kalshi--fee-a-contract ask contracts)) nan))
         (buy-no (if (> bid 0) (- bid chance (kalshi--fee-a-contract bid contracts)) nan)))
    (list (kalshi-market-ticker market) (kalshi-market-range market) bid ask
          (kalshi--percent chance)
          (kalshi--percent buy-yes)
          (kalshi--percent buy-no))))

(define kalshi--edge-columns
  (list "ticker" "range" "yes-bid" "yes-ask" "chance %" "buy yes edge %" "buy no edge %"))

(define (kalshi-weather-compare series &key (day (date-add-days (today) 1)) (days 90) (lead '()) (models weather-models)
                                         (contracts 1))
  "The markets of a series on day (tomorrow, unless given) beside the chance of each that the weather models'
forecasts give it, and the edge of trading each: a table of ticker, range, yes bid and ask (dollars), the chance
(percent), and the edge (percent of $1, after the fee on an order of contracts, rounded up to the cent as Kalshi rounds it) of buying yes at
the ask and of buying no at the bid (selling yes) -- positive is in your favor. The chances are from the combined forecast of the models and the errors it made
on the last days days (see weather-model-weights), for forecasts made lead days ahead: 1 for a day after today, 0
for today. models is weather-models, or a list of some of them, or weather-single-model."
  (let* ((lead (if (null? lead) (if (> (days-between (today) day) 0) 1 0) lead))
         (last-day (date-add-days day (- -1 lead)))
         (first-day (date-add-days last-day (- 1 days)))
         (ensemble (weather--ensemble (weather-model-forecasts series day :models models)
                                      (weather-model-history series first-day last-day
                                                             :lead (weather--recorded-lead lead) :models models)
                                      (kalshi-settled-values (kalshi-settled-markets series))
                                      first-day last-day models))
         (markets (filter (lambda (m) (equal? (kalshi-market-day m) day)) (kalshi-market-list series))))
    (when (or (null? ensemble) (< (length (cdr ensemble)) kalshi--least-errors))
      (error "kalshi-weather-compare: too few past days to judge the forecasts by -- give more :days"))
    (when (null? markets)
      (error (string-append "kalshi-weather-compare: " series " has no open markets on " (date->string day))))
    (let ((forecast (car ensemble))
          (errors (cdr ensemble)))
      (display (string-append (weather-station-name (weather-station-of series)) ", " (date->string day)
                              ": forecast " (number->string (/ (round (* 10 forecast)) 10))
                              " degrees; the forecasts of the last " (number->string (length errors))
                              " days were off by " (number->string (/ (round (* 10 (vector-mean (list->vector errors)))) 10))
                              " on average, give or take "
                              (number->string (/ (round (* 10 (vector-stdev (list->vector errors)))) 10))))
      (newline)
      (table-from-rows (map (lambda (m) (kalshi--edge-row m (weather-chance (kalshi-market-low m) (kalshi-market-high m)
                                                                            forecast errors)
                                                          contracts))
                            markets)
                       kalshi--edge-columns))))

; ---------------------------------------------------------------------------
; 5. Trading on past days
; ---------------------------------------------------------------------------

(define (kalshi--epoch-seconds day utc-hour)
  "The seconds since the start of 1970, in UTC, at an hour (UTC) of a day: how Kalshi gives times."
  (+ (* kalshi--seconds-per-day (days-between (date 1970 1 1) day)) (* kalshi--seconds-per-hour utc-hour)))

(define (kalshi--last-close candles side)
  "The closing price, in dollars, of side (\"yes_bid\" or \"yes_ask\") in the last of a list of hourly candles: NaN
if there are none, or no price."
  (if (null? candles)
      nan
      (let ((prices (hash-table-ref (car (last candles)) side '())))
        ; (Kalshi's historical records name the price "close", the others "close_dollars")
        (if (null? prices)
            nan
            (kalshi--number (hash-table-ref prices "close_dollars" (hash-table-ref prices "close" '())))))))

(define (kalshi--market-candles series ticker window)
  "A market's hourly candles in a window of time (the start_ts, end_ts, and period_interval parameters): from its
series, or, for a market settled before Kalshi's cutoff (a couple of months ago), from its historical records."
  (hash-table-ref (catch-error (kalshi-get (string-append "/series/" series "/markets/" ticker "/candlesticks")
                                           window kalshi--history-cache-hours)
                               (message)
                               (if (string-contains? message "HTTP 404")
                                   (kalshi-get (string-append "/historical/markets/" ticker "/candlesticks")
                                               window kalshi--history-cache-hours)
                                   (error message)))
                  "candlesticks" '()))

(define kalshi--hours-looked-back 3)        ; the candles of the hours before the time asked for are looked at
(define kalshi--minutes-per-candle 60)      ; hourly candles

(define (kalshi--last-volume candles)
  "The contracts traded in the last of a list of hourly candles: 0 if there are none."
  (if (null? candles)
      0
      (let* ((candle (car (last candles)))
             ; (Kalshi's historical records name it "volume", the others "volume_fp")
             (volume (kalshi--number (hash-table-ref candle "volume_fp" (hash-table-ref candle "volume" '())))))
        (if (kalshi--missing? volume) 0 volume))))

(define (kalshi-prices-at series markets seconds)
  "The yes bid and ask of each of the markets (of one event) at a time (seconds since 1970, UTC), and the contracts
traded in the hour before it, from Kalshi's hourly candles: a hash table of ticker -> (bid ask volume), the prices
in dollars. A market whose bid or ask was 0 then (none) has NaN for it."
  (let* ((window (list (cons "start_ts" (- seconds (* kalshi--hours-looked-back kalshi--seconds-per-hour)))
                       (cons "end_ts" seconds)
                       (cons "period_interval" kalshi--minutes-per-candle)))
         (event (kalshi-market-event (car markets)))
         (answer (kalshi-get (string-append "/series/" series "/events/" event "/candlesticks") window
                             kalshi--history-cache-hours))
         (tickers (hash-table-ref answer "market_tickers" '()))
         (by-ticker (make-hash-table)))
    (if (null? tickers)
        ; (Kalshi has no event candles for older events: each market's are asked for.)
        (dolist (m markets)
          (hash-table-set! by-ticker (kalshi-market-ticker m)
                           (kalshi--market-candles series (kalshi-market-ticker m) window)))
        (for-each (lambda (ticker candles) (hash-table-set! by-ticker ticker candles))
                  tickers (hash-table-ref answer "market_candlesticks")))
    (let ((prices (make-hash-table)))
      (dolist (ticker (hash-table-keys by-ticker))
        (let ((bid (kalshi--last-close (hash-table-ref by-ticker ticker) "yes_bid"))
              (ask (kalshi--last-close (hash-table-ref by-ticker ticker) "yes_ask")))
          (hash-table-set! prices ticker (list (if (> bid 0) bid nan) (if (and (> ask 0) (< ask 1)) ask nan)
                                               (kalshi--last-volume (hash-table-ref by-ticker ticker))))))
      prices)))

(defstruct weather-backtest
  summary   ; a table of what the trades made, and how the forecast's chances compare with the market's
  trades    ; a table of the trades: day, ticker, range, side, price, chance, outcome, contracts, profit
  markets   ; a table of every market priced: day, ticker, range, bid, ask, chance, outcome, volume
  market-rows)  ; the same, as a list of rows, for weather-backtest-again

(define (kalshi--trade market-row edge contracts)
  "The trade made on a market (a row: day ticker range bid ask chance outcome volume), if its edge after the fee is
more than edge: an order of contracts, filled only as far as the contracts traded in the hour before (volume) --
Kalshi keeps no record of how many were offered at the best price, so what traded is taken for what could have
been bought -- and charged the fee on the contracts filled, rounded up to the cent. A row of day, ticker, range,
side, price, chance, outcome, contracts filled, and profit in dollars; else '()."
  (destructuring-bind (day ticker range bid ask chance outcome volume) market-row
    (let ((filled (min contracts (floor volume))))
      (if (< filled 1)
          '()
          (let ((buy-yes (if (kalshi--missing? ask) (- inf) (- chance ask (kalshi--fee-a-contract ask filled))))
                (buy-no (if (kalshi--missing? bid) (- inf) (- bid chance (kalshi--fee-a-contract bid filled)))))
            (cond ((> buy-yes edge)
                   (list day ticker range "buy yes" ask chance outcome filled
                         (- (* filled (- outcome ask)) (kalshi-order-fee ask filled))))
                  ((> buy-no edge)
                   (list day ticker range "buy no" (- 1 bid) chance outcome filled
                         (- (* filled (- bid outcome)) (kalshi-order-fee bid filled))))
                  (else '())))))))

(define (kalshi--average xs)
  (if (null? xs) nan (/ (apply + xs) (length xs))))

; A market's row in a backtest is a list (day ticker range bid ask chance outcome volume), and a trade's row a list
; (day ticker range side price chance outcome contracts profit); these take them apart.
(define (kalshi--row-bid row) (list-ref row 3))
(define (kalshi--row-ask row) (list-ref row 4))
(define (kalshi--row-chance row) (list-ref row 5))
(define (kalshi--row-outcome row) (list-ref row 6))
(define (kalshi--trade-contracts trade) (list-ref trade 7))
(define (kalshi--trade-profit trade) (list-ref trade 8))
(define (kalshi--row-middle row) (/ (+ (kalshi--row-bid row) (kalshi--row-ask row)) 2))

(define (kalshi--backtest-summary market-rows trades)
  "The summary table of a backtest: the markets priced, the Brier scores of the forecast's chances, of the market's
(the middle of the bid and ask), and of the average of the two -- better than the market's only if the forecast
knows something the market doesn't -- the trades, how many won, and the profit."
  (let* ((two-sided (filter (lambda (row) (not (or (kalshi--missing? (kalshi--row-bid row))
                                                   (kalshi--missing? (kalshi--row-ask row)))))
                            market-rows))
         (brier (lambda (chance-of)
                  (kalshi--average (map (lambda (row) (expt (- (chance-of row) (kalshi--row-outcome row)) 2))
                                        two-sided))))
         (profits (map kalshi--trade-profit trades))
         (contracts (apply + (map kalshi--trade-contracts trades))))
    (table-from-rows
     (list (list "days" (length (remove-duplicates (map first market-rows))))
           (list "markets priced (a bid and an ask)" (length two-sided))
           (list "Brier score of the forecast's chances" (brier kalshi--row-chance))
           (list "Brier score of the market's (middle of bid and ask)" (brier kalshi--row-middle))
           (list "Brier score of half the forecast's and half the market's"
                 (brier (lambda (row) (/ (+ (kalshi--row-chance row) (kalshi--row-middle row)) 2))))
           (list "trades" (length trades))
           (list "trades that won" (length (filter (lambda (p) (> p 0)) profits)))
           (list "contracts bought" contracts)
           (list "profit, dollars" (apply + profits))
           (list "profit a contract, dollars" (if (= contracts 0) nan (/ (apply + profits) contracts))))
     (list "measure" "value"))))

(define (kalshi-weather-backtest series &key from to (lead 1) (hour 12) (days 90) (edge 0.03) (contracts 1)
                                  (models weather-models))
  "What trading a series' markets on the forecast's chances would have made, on each day from from to to: for each
day, the markets' bids and asks at hour (local standard time) lead days before it (1: noon the day before), the
chances from the models' combined forecast of the day (made lead days ahead, or, for lead 0, the day before: see
weather-model-history) and the errors it made on the days days before (those settled by then), and an order of
contracts on each market whose edge after the fee is more than edge (0.03: 3 cents) -- buying yes at the ask, or no
at the bid -- filled only as far as the contracts traded in the hour before, and charged Kalshi's fee as it charges
it, rounded up to the cent on the order. A weather-backtest struct: its summary (displayed too),
its trades, and every market priced, as tables. Kalshi's prices of each day are asked for once, and kept 30 days.
models is weather-models, or a list of some of them, or weather-single-model."
  (let* ((station (weather-station-of series))
         (all-markets (kalshi-settled-markets series))
         (settled (kalshi-settled-values all-markets))
         (histories (weather-model-history series (date-add-days from (- (+ days lead 1))) to
                                           :lead (weather--recorded-lead lead) :models models))
         (by-day (make-hash-table))
         (market-rows '()))
    (dolist (m all-markets)
      (hash-table-set! by-day (kalshi-market-day m) (cons m (hash-table-ref by-day (kalshi-market-day m) '()))))
    (do ((day from (date-add-days day 1)))
        ((> (days-between to day) 0) 'done)
      (let* ((markets (reverse (hash-table-ref by-day day '())))
             (decided (date-add-days day (- lead)))
             (forecasts-of-day (make-hash-table))
             (ensemble '()))
        (dolist (model models)
          (let ((forecast (hash-table-ref (hash-table-ref histories model (make-hash-table)) day '())))
            (unless (null? forecast)
              (hash-table-set! forecasts-of-day model forecast))))
        (unless (null? markets)
          (set! ensemble (weather--ensemble forecasts-of-day histories settled (date-add-days decided (- days))
                                            (date-add-days decided -1) models)))
        (when (and (not (null? ensemble)) (>= (length (cdr ensemble)) kalshi--least-errors))
          (let ((prices (kalshi-prices-at series markets
                                          (kalshi--epoch-seconds decided (- hour (weather-station-utc-offset station))))))
            (dolist (m markets)
              (destructuring-bind (bid ask volume) (hash-table-ref prices (kalshi-market-ticker m) (list nan nan 0))
                (push (list day (kalshi-market-ticker m) (kalshi-market-range m) bid ask
                            (weather-chance (kalshi-market-low m) (kalshi-market-high m) (car ensemble) (cdr ensemble))
                            (if (equal? (kalshi-market-result m) "yes") 1 0)
                            volume)
                      market-rows)))))))
    (kalshi--backtest-of (reverse market-rows) edge contracts)))

(define (kalshi--backtest-of market-rows edge contracts)
  "The weather-backtest of the markets priced (a list of rows: day ticker range bid ask chance outcome volume), with
an order of contracts on each whose edge is more than edge. Its summary is displayed."
  (let* ((trades (filter (lambda (t) (not (null? t))) (map (lambda (row) (kalshi--trade row edge contracts)) market-rows)))
         (summary (kalshi--backtest-summary market-rows trades)))
    (display summary)
    (newline)
    (make-weather-backtest
     :summary summary
     :trades (table-from-rows trades (list "day" "ticker" "range" "side" "price" "chance" "outcome" "contracts"
                                           "profit"))
     :markets (table-from-rows market-rows (list "day" "ticker" "range" "yes-bid" "yes-ask" "chance" "outcome"
                                                 "volume"))
     :market-rows market-rows)))

(define (weather-backtest-again backtest &key (edge 0.03) (contracts 1))
  "The same backtest's markets, at the same prices and chances, traded again with another edge or order size: a new
weather-backtest, made at once, without asking Kalshi or Open-Meteo again."
  (kalshi--backtest-of (weather-backtest-market-rows backtest) edge contracts))
