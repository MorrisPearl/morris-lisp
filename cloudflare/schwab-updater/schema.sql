-- The tables the updater reads and writes. Safe to run again, and on a database that already has the data of financial_data.db: nothing is changed
-- that exists. (The tables' columns are the ones the Lisp library makes: industry_returns.lsp.)

CREATE TABLE IF NOT EXISTS ticker_industry (ticker TEXT, industry TEXT);

CREATE TABLE IF NOT EXISTS weekly_prices (ticker TEXT, period TEXT, close REAL, PRIMARY KEY (ticker, period));
CREATE TABLE IF NOT EXISTS weekly_prices_asked (ticker TEXT PRIMARY KEY, last_period TEXT, periods INTEGER, note TEXT);
CREATE TABLE IF NOT EXISTS monthly_prices (ticker TEXT, period TEXT, close REAL, PRIMARY KEY (ticker, period));
CREATE TABLE IF NOT EXISTS monthly_prices_asked (ticker TEXT PRIMARY KEY, last_period TEXT, periods INTEGER, note TEXT);

CREATE TABLE IF NOT EXISTS stock_dividends (ticker TEXT PRIMARY KEY, annual_dividend REAL, payments_per_year INTEGER, ex_date TEXT);
CREATE TABLE IF NOT EXISTS stock_dividend_history (ticker TEXT, ex_date TEXT, payment REAL, annual_dividend REAL, payments_per_year INTEGER,
                                                   first_seen TEXT, last_seen TEXT, PRIMARY KEY (ticker, ex_date));

-- Each stock's return over a year, its market capitalization and its dividend (industry_returns.lsp describes it; the updater asks for it once a week).
CREATE TABLE IF NOT EXISTS stock_returns (ticker TEXT PRIMARY KEY, year_end TEXT, start_date TEXT, end_date TEXT, start_price REAL, end_price REAL,
                                          dividend REAL, market_cap REAL, return REAL, note TEXT);

-- The market data (financial_data.lsp, finra_database.lsp). time_series has a row for each day, instrument and term; tba_prices one for each day, product,
-- agency, settlement and coupon that had trades.
CREATE TABLE IF NOT EXISTS time_series (date TEXT, instrument TEXT, term TEXT, value REAL, PRIMARY KEY (date, instrument, term));
CREATE INDEX IF NOT EXISTS time_series_by_instrument ON time_series (instrument, term, date);
CREATE TABLE IF NOT EXISTS tba_prices (
  date TEXT, product TEXT, agency TEXT, settlement TEXT, settlement_month TEXT, coupon TEXT, coupon_rate REAL,
  average_price REAL, weighted_average_price REAL, bottom_5_average_price REAL, quartile_2_price REAL, quartile_3_price REAL,
  quartile_4_price REAL, top_5_average_price REAL, standard_deviation REAL, volume_thousands REAL, trades REAL,
  PRIMARY KEY (date, product, agency, settlement, coupon));

-- The updater's own: its settings (the Schwab tokens, encrypted; a lock; the day the dividends were last asked for) and a log of what it did.
-- cloud_settings holds the key to your Schwab account. Nothing that serves this database to other programs should ever show it.
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS cloud_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, started TEXT, what TEXT, result TEXT);
