-- Migration 0014 (version 1.23.0): which of a website's photos and recordings have been
-- dealt with. Plan: docs/44-inaturalist-recordings-plan.md, section 4.
--
-- Thicket can look on iNaturalist for files your imported sightings lack. This list stops it
-- offering one you removed, or one it has already under another number (the same recording
-- used for two observations). A file is listed once it's in the library, and stays listed
-- whatever you do with it, even after the recycle bin is emptied.
CREATE TABLE source_file (
    source    TEXT NOT NULL,  -- 'inaturalist'
    record_id TEXT NOT NULL,  -- the observation it's from (sighting.source_id); '' if not known
    kind      TEXT NOT NULL CHECK (kind IN ('photo', 'sound')),
    file_id   TEXT NOT NULL,  -- the website's own number for the file
    PRIMARY KEY (source, record_id, kind, file_id)
) STRICT, WITHOUT ROWID;

-- Once a sighting has gone for good (an import undone, or the recycle bin emptied), importing
-- its observation again is a fresh start.
CREATE TRIGGER sighting_source_files AFTER DELETE ON sighting WHEN old.source_id IS NOT NULL
BEGIN
    DELETE FROM source_file WHERE source = old.source AND record_id = old.source_id;
END;

-- The photos fetched so far. (No recordings: 1.22.0 didn't fetch any.)
INSERT INTO source_file
SELECT DISTINCT p.source, s.source_id, 'photo', p.source_id
FROM photo p
JOIN sighting_photo sp ON sp.photo_id = p.id
JOIN sighting s        ON s.id = sp.sighting_id AND s.source = p.source
WHERE p.source_id IS NOT NULL AND s.source_id IS NOT NULL;

-- ...and those you've since taken off their sighting: which one it was isn't known.
-- (CROSS JOIN makes SQLite start from the photo's own links. Left to choose, it read every
-- iNaturalist sighting for each photo: half a minute for 40,000 photos.)
INSERT INTO source_file
SELECT p.source, '', 'photo', p.source_id
FROM photo p
WHERE p.source_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sighting_photo sp CROSS JOIN sighting s ON s.id = sp.sighting_id
    WHERE sp.photo_id = p.id AND s.source = p.source AND s.source_id IS NOT NULL);
