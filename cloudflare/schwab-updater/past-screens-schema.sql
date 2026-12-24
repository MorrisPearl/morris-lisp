-- The database past-screens: the company-screen of the first of each month from January 2019 to December 2026, as it would have been then
-- (company-screen-as-of, in the Lisp interpreter), each a table of its own, "screen 2019-01-01". load-past-screens.py puts them here, from the file that
-- company-screen-backtest makes. The screens that company-screen itself has made since are in another database, company-screens (screens-schema.sql).
-- Safe to run again: nothing that exists is changed.

-- The API's: its data_version (src/api.js).
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT);
