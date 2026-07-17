CREATE TABLE IF NOT EXISTS process_profiles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    match_pattern   TEXT NOT NULL,
    match_type      TEXT NOT NULL DEFAULT 'name',
    display_name    TEXT NOT NULL,
    purpose         TEXT NOT NULL,
    why_running     TEXT DEFAULT '',
    close_effect    TEXT NOT NULL,
    keep_effect     TEXT DEFAULT '',
    risk_level      TEXT NOT NULL DEFAULT 'safe',
    kill_allowed    INTEGER NOT NULL DEFAULT 1,
    category        TEXT DEFAULT '',
    battery_impact  TEXT DEFAULT 'low'
);

CREATE TABLE IF NOT EXISTS kill_audit (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT NOT NULL,
    pid         INTEGER,
    name        TEXT,
    action      TEXT NOT NULL,
    reason      TEXT DEFAULT '',
    operator    TEXT DEFAULT 'operator'
);
