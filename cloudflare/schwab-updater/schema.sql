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

-- The updater's own: its settings (the Schwab tokens, encrypted; a lock; the day the dividends were last asked for) and a log of what it did.
-- cloud_settings holds the key to your Schwab account. Nothing that serves this database to other programs should ever show it.
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS cloud_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, started TEXT, what TEXT, result TEXT);
