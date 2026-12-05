-- Migration 0010 (version 1.13.0): species names in a region's own languages.
-- Plan: docs/31-local-names-plan.md.
--
-- From 1.13.0 a region's species pack names its species in each of the region's
-- languages: "Rougegorge familier" in France, French, Dutch and German names in Belgium.
-- Settings › Region › Names chooses, for each region, whether its English names are
-- shown (as before) or one of its languages'. Choosing copies those names into `taxon`,
-- as choosing a region does (migration 0007), so every screen shows them.

-- A region's names for its species, one per language, as its pack gives them
CREATE TABLE taxon_local (
    region    TEXT    NOT NULL,                   -- 'fr', 'be', 'ca-qc'
    language  TEXT    NOT NULL,                   -- 'fr', 'nl', 'zh'
    taxon_id  INTEGER NOT NULL REFERENCES taxon (id) ON DELETE CASCADE,
    name      TEXT    NOT NULL,                   -- 'Rougegorge familier'
    PRIMARY KEY (region, language, taxon_id)
) STRICT, WITHOUT ROWID;
CREATE INDEX taxon_local_taxon ON taxon_local (taxon_id);

-- The language whose names a region shows: NULL for English, as before
ALTER TABLE species_pack ADD COLUMN names TEXT;
-- 1 once the pack has been installed by 1.13.0 or later, which keeps its local names.
-- A pack installed before has none until it's updated (Settings › Region says so).
ALTER TABLE species_pack ADD COLUMN local_names INTEGER NOT NULL DEFAULT 0;
