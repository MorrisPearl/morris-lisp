; Do jobs, unemployment and house prices where a bank does business foretell its losses and profits?
; (The data is on Cloudflare; the first run downloads the FDIC's Call Reports and branches, some minutes.)

; what has happened where one bank lends (12266 is a certificate number)
(display-table (bank-local-economy creds 12266))

; every signal against every later result, for banks of $100 million or more: the columns are explained in the investment manual
(define results (bank-economy-backtest creds))
(display-table (table-where results "result" "charge-offs next year"))
(display-table (table-where results "result" "return on assets next year"))

; the same for community banks, and since 2013
(display-table (bank-economy-backtest creds :max-assets 1e9 :first-year 2013))
