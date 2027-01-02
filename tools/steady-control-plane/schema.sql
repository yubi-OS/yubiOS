-- SPDX-License-Identifier: LGPL-2.1-or-later
-- Staging inventory v1. No raw invitations, private keys or signed bodies.
CREATE TABLE IF NOT EXISTS pairings (
  tenant TEXT NOT NULL,
  code_hash TEXT NOT NULL,
  expires_at INTEGER NOT NULL,
  PRIMARY KEY (tenant, code_hash)
);
CREATE TABLE IF NOT EXISTS devices (
  tenant TEXT NOT NULL,
  id TEXT NOT NULL,
  pairing TEXT NOT NULL,
  cert TEXT NOT NULL,
  fingerprint TEXT NOT NULL,
  public_key TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','active','revoked')),
  created_at INTEGER NOT NULL,
  changed_at INTEGER NOT NULL,
  nonce_hash TEXT,
  nonce_expires INTEGER,
  last_seen INTEGER,
  inventory TEXT CHECK (inventory IS NULL OR json_valid(inventory)),
  PRIMARY KEY (tenant, id),
  UNIQUE (tenant, pairing),
  UNIQUE (tenant, cert),
  UNIQUE (tenant, fingerprint)
);
CREATE TABLE IF NOT EXISTS events (
  tenant TEXT NOT NULL,
  device TEXT NOT NULL,
  kind TEXT NOT NULL,
  at INTEGER NOT NULL,
  FOREIGN KEY (tenant, device) REFERENCES devices(tenant, id)
);
CREATE INDEX IF NOT EXISTS device_history ON events(tenant, device, at);
CREATE TRIGGER IF NOT EXISTS record_enrollment AFTER INSERT ON devices
BEGIN
  INSERT INTO events VALUES(NEW.tenant, NEW.id, NEW.status, NEW.created_at);
END;
CREATE TRIGGER IF NOT EXISTS record_transition AFTER UPDATE OF status ON devices
WHEN OLD.status <> NEW.status
BEGIN
  INSERT INTO events VALUES(NEW.tenant, NEW.id, NEW.status, NEW.changed_at);
END;
CREATE TRIGGER IF NOT EXISTS record_first_contact AFTER UPDATE OF last_seen ON devices
WHEN OLD.last_seen IS NULL AND NEW.last_seen IS NOT NULL
BEGIN
  INSERT INTO events VALUES(NEW.tenant, NEW.id, 'first-inventory', NEW.last_seen);
END;
