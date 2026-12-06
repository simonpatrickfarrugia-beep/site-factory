-- DiscountMate codes inbox (6 Dec 2026). Written by the imn-mail Email Worker (workers/mail/src/index.ts).
-- codes@discountmate.com.au is subscribed to store newsletters. Every email lands here (never forwarded to Simon);
-- the DiscountMate worker (.claude/skills/discountmate-worker) reads new rows, keeps only codes sent to every subscriber,
-- checks each one on the store's own site, then sets used_at.
CREATE TABLE IF NOT EXISTS code_inbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  brand TEXT NOT NULL,
  mail_from TEXT,
  subject TEXT,
  body TEXT,
  message_id TEXT UNIQUE,
  at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  used_at TEXT
);
CREATE INDEX IF NOT EXISTS code_inbox_new ON code_inbox (brand, used_at, at);
