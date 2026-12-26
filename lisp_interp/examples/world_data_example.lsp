; World Bank and IMF data: statistics for every country, as tables, charted and mapped. No key is needed.
; See "World Bank and IMF data" in the library manual.

; --- 1. Finding a statistic ----------------------------------------------------------------
(display-table (table-head (worldbank-search "gdp per capita") 8))
(display-table (table-head (imf-indicators "debt") 8))

; --- 2. A few countries over the years ---------------------------------------------------------
; A column per country, to chart: the World Bank's GDP growth, and the IMF's government debt with its forecasts.
(define growth (worldbank-series "NY.GDP.MKTP.KD.ZG" '("USA" "CHN" "IND" "DEU") :start-year 2015))
(plot-chart (map (lambda (code) (list code (table-column growth "year") (table-column growth code)))
                 '("USA" "CHN" "IND" "DEU"))
            :title "Real GDP growth, percent")
(define debt (imf-series "GGXWDG_NGDP" '("USA" "JPN" "ITA" "DEU") :start-year 2005))
(plot-chart (map (lambda (code) (list code (table-column debt "year") (table-column debt code)))
                 '("USA" "JPN" "ITA" "DEU"))
            :title "Government debt, percent of GDP, with the IMF's forecasts")

; --- 3. Every country, on a map ----------------------------------------------------------------
; A row per country, its codes the same as world-shapes'. :latest #t gives each country's newest value,
; since some countries report later than others.
(define income (worldbank-data "NY.GDP.PCAP.CD" :start-year 2020 :latest #t))
(display-table (table-head income 5) '(("value" ",.0f")))
(define countries (world-shapes "admin0"))
(plot-map countries :data income :key "country" :fill "value" :log #t :format "${:,.0f}"
          :fill-label "GDP per person" :title "GDP per person, latest year")
(define inflation (imf-data "PCPIPCH" :start-year 2027 :end-year 2027))
(plot-map (world-shapes "admin0" :in "Africa") :data inflation :key "country" :fill "2027" :colors "YlOrRd"
          :fill-max 30 :fill-label "percent" :title "Inflation the IMF forecasts for 2027")
