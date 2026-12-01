-- DiscountMate "did it work?" reports (1 Dec 2026). Written by the site Worker (src/worker/codes.ts).
-- One row per brand · store · offer · anonymous device · day: a device can report a code once a day (the latest answer wins).
--   voter: a random id the browser keeps in localStorage (no account, no cookie, nothing personal).
--   net: SHA-256 of the network (IPv4 /24, IPv6 /48), cut to 16 hex characters. Used only for rate limits.
--   saved: dollars the shopper says they saved (optional, only when worked = 1, capped at 2000). Shown as "reported", never as checked.
CREATE TABLE IF NOT EXISTS code_reports (
  brand TEXT NOT NULL,
  store TEXT NOT NULL,
  offer TEXT NOT NULL,
  voter TEXT NOT NULL,
  day TEXT NOT NULL,
  worked INTEGER NOT NULL,
  saved REAL,
  net TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  PRIMARY KEY (brand, store, offer, voter, day)
);
CREATE INDEX IF NOT EXISTS code_reports_offer ON code_reports (brand, store, offer, created_at);
CREATE INDEX IF NOT EXISTS code_reports_net ON code_reports (net, created_at);
