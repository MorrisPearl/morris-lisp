-- The database store-locations: how many stores (restaurants, hospitals, warehouses ...) companies have in each state, as the tables of their annual reports
-- (10-Ks) say, since 2005. store-locations-update, in the Lisp interpreter (lisp_interp/lisp_store_backtest.py), reads the reports, and
-- load-store-locations.py puts what it read here. Safe to run again: nothing that exists is changed.

-- A row for each company whose reports were looked at. delisted is 1 if its stock had stopped trading when it was last looked at.
CREATE TABLE IF NOT EXISTS companies (cik INTEGER PRIMARY KEY, ticker TEXT, name TEXT, industry TEXT, delisted INTEGER);

-- A row for each report. kind is where the numbers were ("table" or "list"), counts what is counted ("store"), checked 1 if the states add up to the table's
-- own total, 0 if they don't, and NULL if it has none, and states the numbers, as JSON: {"TX": 269, "NM": 33}. All four are NULL if the report has no such table.
-- note is what went wrong, if it couldn't be read, and '' otherwise.
CREATE TABLE IF NOT EXISTS filings (
  cik INTEGER, filed TEXT, report_date TEXT, url TEXT PRIMARY KEY, kind TEXT, counts TEXT, checked INTEGER, states TEXT, note TEXT);

-- The API's: its data_version (src/api.js)
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT);
