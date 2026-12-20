-- The house price database (house-prices): Zillow's Home Value Index and Zillow Home Value Forecast, loaded by src/house-prices.js once a month.
-- Safe to run again: nothing that exists is changed.

-- A place: the United States, a state, a metropolitan area, or a county. place_id is Zillow's RegionID. fips is the Census code of a county (5 digits)
-- or a state (2); metro_id is the metropolitan area a county is in, where Zillow has that area.
CREATE TABLE IF NOT EXISTS places (place_id INTEGER PRIMARY KEY, level TEXT, name TEXT, state TEXT, fips TEXT, metro_id INTEGER);

-- The typical home's value (ZHVI: all homes, the middle third, smoothed and seasonally adjusted) in dollars, one row a month. month is YYYY-MM.
CREATE TABLE IF NOT EXISTS house_prices (place_id INTEGER, month TEXT, value REAL, PRIMARY KEY (place_id, month)) WITHOUT ROWID;

-- Zillow's forecast of the change in that value, in percent, from the end of base_month to `months` months later (1, 3 and 12). Only for the United
-- States and metropolitan areas. Each month's forecast is kept, so that in time they can be compared with what happened.
CREATE TABLE IF NOT EXISTS house_price_forecasts (place_id INTEGER, base_month TEXT, months INTEGER, percent REAL,
                                                  PRIMARY KEY (place_id, base_month, months)) WITHOUT ROWID;

-- The API's: its data_version (api.js).
CREATE TABLE IF NOT EXISTS cloud_settings (key TEXT PRIMARY KEY, value TEXT);
