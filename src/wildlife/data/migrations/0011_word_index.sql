-- Migration 0011 (version 1.16.0): faster one- and two-letter species searches.
-- Plan: docs/34-faster-short-search-plan.md.
--
-- A search of three or more letters uses the trigram index (taxon_name_fts). A shorter
-- one finds names where a word starts with what was typed: "ro" finds Robin and Red
-- Robin. Until now that meant checking every name, which grows slow as regions are
-- added. Two indexes let it look at far fewer.

-- The start of every word of every name, with lookups for the first one and two letters:
-- "ro" goes straight to the names with a word starting "ro". It only finds the names that
-- could match: the search still checks them as before, so its suggestions don't change.
-- detail = 'none' and columnsize = 0 keep it small: it says which names have the word,
-- not where. Kept in step with the names by the triggers below, like taxon_name_fts.
-- Part of the species lists, so backups keep it in the shared species copy (backup_parts).
CREATE VIRTUAL TABLE taxon_name_words USING fts5 (
    name,
    content = 'taxon_name',
    content_rowid = 'id',
    tokenize = 'unicode61 remove_diacritics 0',
    prefix = '1 2',
    detail = 'none',
    columnsize = 0
);
INSERT INTO taxon_name_words (taxon_name_words) VALUES ('rebuild');

CREATE TRIGGER taxon_name_words_ai AFTER INSERT ON taxon_name BEGIN
    INSERT INTO taxon_name_words (rowid, name) VALUES (new.id, new.name);
END;
CREATE TRIGGER taxon_name_words_ad AFTER DELETE ON taxon_name BEGIN
    INSERT INTO taxon_name_words (taxon_name_words, rowid, name) VALUES ('delete', old.id, old.name);
END;
CREATE TRIGGER taxon_name_words_au AFTER UPDATE OF name ON taxon_name BEGIN
    INSERT INTO taxon_name_words (taxon_name_words, rowid, name) VALUES ('delete', old.id, old.name);
    INSERT INTO taxon_name_words (rowid, name) VALUES (new.id, new.name);
END;

-- Species by how commonly they're recorded in your region: a short search looks first at
-- the 1,000 or so most recorded, and often needs to look no further.
CREATE INDEX taxon_priority ON taxon (priority);
