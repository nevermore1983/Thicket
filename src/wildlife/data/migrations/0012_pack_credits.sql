-- Migration 0012 (version 1.17.0): each species pack's credits, from the pack list.
-- Plan: docs/36-more-local-names-plan.md, section 7.
--
-- Until now Thicket credited every pack to GBIF, in words written into the app. Packs can
-- now take names from more sources (the IOC World Bird List, Catalogue of Life, Wikidata),
-- each asking to be credited, so the pack list says whose data a pack holds, and Settings
-- shows it. A change of sources then needs no new version of Thicket.

-- The pack's credits as the pack list gave them when it was installed: a JSON list of
-- short texts ("GBIF.org and the GBIF Backbone Taxonomy, CC BY 4.0", ...). NULL for the
-- UK list, and for a pack installed before 1.17.0: GBIF's credit, as before.
ALTER TABLE species_pack ADD COLUMN credits TEXT;
