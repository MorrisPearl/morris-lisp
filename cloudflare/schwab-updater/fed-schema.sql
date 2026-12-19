-- The database fed-holding-companies: the Federal Reserve's reports on bank holding companies (FR Y-9C, Y-9LP and Y-9SP),
-- from the files of https://www.ffiec.gov/npw/FinancialReport/FinancialDataDownload, loaded by load-fed-data.py.

-- One row for each holding company and report date. items is every value the file has for it, as JSON by the Fed's code for
-- it: json_extract(items, '$.BHCK4340') is a consolidated report's net income for the year to date, '$.BHSP4340' a small
-- parent company's. Amounts are in thousands of dollars.
CREATE TABLE IF NOT EXISTS filings (
    rssd  INTEGER NOT NULL,          -- the Fed's number of the holding company (the FDIC's RSSDHCR)
    date  TEXT NOT NULL,             -- the report date, as 2026-09-30
    name  TEXT,
    items TEXT NOT NULL,
    PRIMARY KEY (rssd, date));

-- As in the database finance: the API says which version of the data each page of an answer is of.
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
