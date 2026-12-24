-- The database insider-purchases: what the officers, directors and large owners of every company have bought of its shares in the open market, as they told
-- the SEC, since 2016 (src/insider-purchases.js, which brings it up to date every day). What the columns mean: lisp_interp/lisp_insider_purchases.py.
-- Safe to run again: nothing that exists is changed.

-- A row for each purchase
CREATE TABLE IF NOT EXISTS insider_purchases (
  accession TEXT, line INTEGER, filed TEXT, traded TEXT, cik INTEGER, company TEXT, ticker TEXT, insider_cik INTEGER, insider TEXT,
  role TEXT, title TEXT, owners TEXT, security TEXT, shares REAL, price REAL, owned_after REAL, planned INTEGER, footnotes TEXT,
  PRIMARY KEY (accession, line));
CREATE INDEX IF NOT EXISTS insider_purchases_filed ON insider_purchases (filed);

-- The quarters ("2026Q3") whose file, of every form of the quarter, the SEC has published and we have read
CREATE TABLE IF NOT EXISTS insider_quarters (quarter TEXT PRIMARY KEY, purchases INTEGER, last_filed TEXT);

-- The forms filed since the last of those files, which are read one at a time
CREATE TABLE IF NOT EXISTS insider_forms_read (accession TEXT PRIMARY KEY, filed TEXT);

-- The API's: its data_version (src/api.js)
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT);
