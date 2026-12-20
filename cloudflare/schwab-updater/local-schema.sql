-- The local economy database (local-economy): the BLS's counts of jobs and pay (Quarterly Census of Employment and Wages) and of people employed and
-- unemployed (Local Area Unemployment Statistics), for the United States, each state and each county. Loaded by load-local-economy.py (the history) and
-- then by src/local-economy.js once a month. Safe to run again: nothing that exists is changed.

-- A place. area is the BLS's code: "US000" (the United States), a state's 2 digits followed by 000, or a county's 5 digit Census (FIPS) code.
CREATE TABLE IF NOT EXISTS places (area TEXT PRIMARY KEY, level TEXT, name TEXT, state TEXT) WITHOUT ROWID;

-- QCEW: the jobs covered by unemployment insurance, at the employers' places of work, all industries and owners. One row a quarter, named by its last
-- month (YYYY-MM). jobs is the average of the quarter's three months; weekly_wage the average pay a week, dollars.
CREATE TABLE IF NOT EXISTS jobs (area TEXT, month TEXT, jobs REAL, weekly_wage REAL, establishments INTEGER, PRIMARY KEY (area, month)) WITHOUT ROWID;

-- LAUS: the people who live there who are employed and unemployed, one row a month (YYYY-MM), not seasonally adjusted. The unemployment rate is
-- unemployed / (employed + unemployed). The United States is the Current Population Survey's, which LAUS agrees with.
CREATE TABLE IF NOT EXISTS labor (area TEXT, month TEXT, employed REAL, unemployed REAL, PRIMARY KEY (area, month)) WITHOUT ROWID;

-- The API's: its data_version (src/api.js).
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT);
