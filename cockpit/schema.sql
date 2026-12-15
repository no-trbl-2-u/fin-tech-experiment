-- The cockpit's one table (spec 41, chunk 41.9). The lead runs this once against the D1 database fin-tech-cockpit.
-- A scheduled Claude session writes one row for each Robinhood account a day (skill cockpit-real-money); the Worker
-- only reads. The columns are the contract's and no others. last4 is the last four digits of the account number: the
-- number itself is never stored.
CREATE TABLE IF NOT EXISTS real_money (
  as_of_utc TEXT NOT NULL,
  account_label TEXT NOT NULL,
  last4 TEXT NOT NULL CHECK (length(last4) = 4 AND last4 NOT GLOB '*[^0-9]*'),
  total_value REAL NOT NULL,
  cash REAL NOT NULL,
  equity_value REAL NOT NULL,
  crypto_value REAL NOT NULL,
  positions_json TEXT NOT NULL,
  PRIMARY KEY (as_of_utc, last4)
);
-- the latest row of each account, and its recent copies
CREATE INDEX IF NOT EXISTS real_money_latest ON real_money (last4, as_of_utc DESC);
