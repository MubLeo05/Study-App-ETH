-- Tabelle für die anonyme Nutzungszählung
CREATE TABLE IF NOT EXISTS sessions (
  id         TEXT PRIMARY KEY,  -- zufällige ID pro Installation
  first_seen INTEGER NOT NULL,  -- Unix-Zeit des ersten Lebenszeichens
  last_seen  INTEGER NOT NULL,  -- Unix-Zeit des letzten Lebenszeichens
  closed     INTEGER NOT NULL DEFAULT 0,  -- 1 = App wurde sauber geschlossen
  version    TEXT
);
CREATE INDEX IF NOT EXISTS idx_sessions_last_seen ON sessions (last_seen);

-- Studiengang-Vorlagen (z. B. BSc Maschinenbau): Fächer, KP und Übungen, die alle abonnieren können.
-- Enthält keine Noten und keinen Aufgaben-Status. Schreiben darf nur der Ersteller (ADMIN_TOKEN).
CREATE TABLE IF NOT EXISTS vorlagen (
  id      TEXT PRIMARY KEY,           -- z. B. "bsc-mavt"
  version INTEGER NOT NULL,           -- steigt bei jeder Veröffentlichung um 1
  updated INTEGER NOT NULL,           -- Unix-Zeit der letzten Veröffentlichung
  data    TEXT NOT NULL               -- die Vorlage als JSON
);
