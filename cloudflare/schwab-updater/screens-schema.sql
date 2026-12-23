-- The database company-screens: the company-screen of each month, each a table of its own, "screen 2026-12-17", made by src/company-screen.js (so a later
-- version of company-screen can have other columns than an earlier one). Safe to run again: nothing that exists is changed.

-- The API's: its data_version (src/api.js).
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT);
