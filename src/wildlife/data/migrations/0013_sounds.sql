-- Migration 0013 (version 1.22.0): sound recordings on sightings.
-- Plan: docs/43-sound-recordings-plan.md, section 4.
--
-- Recordings have tables of their own, shaped like the photos' (0001), so everything that
-- shows photos carries on as it was.

-- One row per sound file in the library (sounds/YYYY/MM/<sha256>.<ext>)
CREATE TABLE sound (
    id              INTEGER PRIMARY KEY,
    uuid            TEXT    NOT NULL UNIQUE,
    sha256          TEXT    NOT NULL UNIQUE CHECK (length(sha256) = 64),
    rel_path        TEXT    NOT NULL UNIQUE,   -- relative to the data folder, '/' separators
    original_name   TEXT    NOT NULL,
    file_size       INTEGER NOT NULL CHECK (file_size > 0),
    duration_ms     INTEGER NOT NULL CHECK (duration_ms > 0),
    recorded_at     TEXT,                      -- local 'YYYY-MM-DD HH:MM:SS', if it's known
    -- 'file' (written inside it by the recorder), 'file_name', 'manual'
    recorded_source TEXT    CHECK (recorded_source IN ('file', 'file_name', 'manual')),
    source          TEXT,                      -- the website it came from, and its id there
    source_id       TEXT,
    imported_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    deleted_at      TEXT,
    CHECK ((recorded_at IS NULL) = (recorded_source IS NULL)),
    CHECK ((source IS NULL) = (source_id IS NULL))
) STRICT;

CREATE INDEX sound_deleted ON sound (deleted_at) WHERE deleted_at IS NOT NULL;
CREATE UNIQUE INDEX sound_source ON sound (source, source_id) WHERE source_id IS NOT NULL;

-- Which recordings belong to which sightings: a dawn chorus can be on several. Unlike a
-- photo's, a recording's link stays when it goes to the recycle bin, so restoring it puts
-- it back on its sighting (recordings have no Inbox to return to).
CREATE TABLE sighting_sound (
    sighting_id  INTEGER NOT NULL REFERENCES sighting (id) ON DELETE CASCADE,
    sound_id     INTEGER NOT NULL REFERENCES sound (id)    ON DELETE CASCADE,
    sort_order   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (sighting_id, sound_id)
) STRICT, WITHOUT ROWID;

CREATE INDEX sighting_sound_sound ON sighting_sound (sound_id);
