-- Tabelle für die anonyme Nutzungszählung
CREATE TABLE IF NOT EXISTS sessions (
  id         TEXT PRIMARY KEY,  -- zufällige ID pro Installation
  first_seen INTEGER NOT NULL,  -- Unix-Zeit des ersten Lebenszeichens
  last_seen  INTEGER NOT NULL,  -- Unix-Zeit des letzten Lebenszeichens
  closed     INTEGER NOT NULL DEFAULT 0,  -- 1 = App wurde sauber geschlossen
  version    TEXT
);
CREATE INDEX IF NOT EXISTS idx_sessions_last_seen ON sessions (last_seen);
