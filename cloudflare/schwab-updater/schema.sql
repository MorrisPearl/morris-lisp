-- The tables the updater reads and writes. Safe to run again, and on a database that already has the data of financial_data.db: nothing is changed
-- that exists. (The tables' columns are the ones the Lisp library makes: industry_returns.lsp.)

CREATE TABLE IF NOT EXISTS ticker_industry (ticker TEXT, industry TEXT);

CREATE TABLE IF NOT EXISTS weekly_prices (ticker TEXT, period TEXT, close REAL, PRIMARY KEY (ticker, period));
CREATE TABLE IF NOT EXISTS weekly_prices_asked (ticker TEXT PRIMARY KEY, last_period TEXT, periods INTEGER, note TEXT);
CREATE TABLE IF NOT EXISTS monthly_prices (ticker TEXT, period TEXT, close REAL, PRIMARY KEY (ticker, period));
CREATE TABLE IF NOT EXISTS monthly_prices_asked (ticker TEXT PRIMARY KEY, last_period TEXT, periods INTEGER, note TEXT);

-- The stocks that no longer trade, whose weekly prices are in weekly_prices too: what they were, their last day, how they ended and what a holder then had; and
-- each company that was looked at, by its SEC number, and what became of it (src/delisted-stocks.js; lisp_interp/lisp_delisted_stocks.py says how they are found).
CREATE TABLE IF NOT EXISTS delisted_stocks (ticker TEXT PRIMARY KEY, cik INTEGER, name TEXT, industry TEXT, fmp_industry TEXT, last_day TEXT,
                                            last_close REAL, ended TEXT, value_at_end REAL, sic TEXT);
CREATE TABLE IF NOT EXISTS delisted_asked (cik INTEGER PRIMARY KEY, note TEXT);

CREATE TABLE IF NOT EXISTS stock_dividends (ticker TEXT PRIMARY KEY, annual_dividend REAL, payments_per_year INTEGER, ex_date TEXT);
CREATE TABLE IF NOT EXISTS stock_dividend_history (ticker TEXT, ex_date TEXT, payment REAL, annual_dividend REAL, payments_per_year INTEGER,
                                                   first_seen TEXT, last_seen TEXT, PRIMARY KEY (ticker, ex_date));

-- The splits of our stocks (from Financial Modeling Prep), and whether their prices have been read again since: src/splits.js describes it.
CREATE TABLE IF NOT EXISTS stock_splits (ticker TEXT, date TEXT, numerator REAL, denominator REAL, asked TEXT, settled INTEGER, result TEXT,
                                         PRIMARY KEY (ticker, date));

-- Each stock's return over a year, its market capitalization and its dividend (industry_returns.lsp describes it; the updater asks for it once a week).
CREATE TABLE IF NOT EXISTS stock_returns (ticker TEXT PRIMARY KEY, year_end TEXT, start_date TEXT, end_date TEXT, start_price REAL, end_price REAL,
                                          dividend REAL, market_cap REAL, return REAL, note TEXT);

-- What Financial Modeling Prep says of each stock, each stock asked once every 28 days (src/fmp.js, whose ASKED_OF_EACH_STOCK makes the same tables):
-- analysts' estimates for each fiscal year not over, the firms that rated it in the year before by their latest rating, and the price targets, each kept
-- by the day asked; each earnings report and the latest quarter's balance sheet, by their own day; the company's profile (its sector and industry); and
-- the day each stock was last asked.
CREATE TABLE IF NOT EXISTS analyst_estimates (ticker TEXT, asked TEXT, fiscal_year_end TEXT, eps_analysts INTEGER, revenue_analysts INTEGER,
                                              eps_average REAL, eps_low REAL, eps_high REAL, revenue_average REAL,
                                              PRIMARY KEY (ticker, asked, fiscal_year_end));
CREATE TABLE IF NOT EXISTS analyst_ratings (ticker TEXT, asked TEXT, firms INTEGER, buy INTEGER, hold INTEGER, sell INTEGER, other INTEGER,
                                            PRIMARY KEY (ticker, asked));
CREATE TABLE IF NOT EXISTS price_targets (ticker TEXT, asked TEXT, consensus REAL, median REAL, high REAL, low REAL, PRIMARY KEY (ticker, asked));
CREATE TABLE IF NOT EXISTS price_target_summaries (ticker TEXT, asked TEXT, last_month_count INTEGER, last_month_average REAL,
                                                   last_quarter_count INTEGER, last_quarter_average REAL, last_year_count INTEGER,
                                                   last_year_average REAL, all_time_count INTEGER, all_time_average REAL, PRIMARY KEY (ticker, asked));
CREATE TABLE IF NOT EXISTS earnings_reports (ticker TEXT, date TEXT, eps_actual REAL, eps_estimated REAL, revenue_actual REAL, revenue_estimated REAL,
                                             PRIMARY KEY (ticker, date));
CREATE TABLE IF NOT EXISTS balance_sheets (ticker TEXT, date TEXT, reported_currency TEXT, total_debt REAL, lease_obligations REAL, net_debt REAL,
                                           cash_and_short_term_investments REAL, total_assets REAL, total_equity REAL, PRIMARY KEY (ticker, date));
CREATE TABLE IF NOT EXISTS stock_profiles (ticker TEXT, asked TEXT, company_name TEXT, sector TEXT, industry TEXT, exchange TEXT, country TEXT,
                                           ipo_date TEXT, is_actively_trading INTEGER, PRIMARY KEY (ticker));
CREATE TABLE IF NOT EXISTS fmp_asked (ticker TEXT PRIMARY KEY, asked TEXT, note TEXT);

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
