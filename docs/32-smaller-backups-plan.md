# Smaller backups: plan

**Date:** 11 December 2026. **Target:** Thicket 1.14.0.

Every backup is a whole copy of the data file. Nearly all of that file is the species lists: the UK list and each region you've added. Your own sightings, places, outings and settings are a few MB of it. So every backup copies the same species lists again, and they add up:

| Regions added | One backup | Kept after a year (20 backups) |
|---|---:|---:|
| None (UK only) | 81 MB | 1.6 GB |
| 1 (France) | 138 MB | 2.8 GB |
| 2 | 157 MB | 3.1 GB |
| 5 | 188 MB | 3.8 GB |
| 14 | 420 MB | 8.4 GB |

Measured 11 December on a throwaway library with the bundled UK list and locally built packs. "20 backups" is what Thicket's own pruning keeps after a year of daily use (run on a simulated year). A library with 20,000 sightings has about 9 MB of its own data.

This plan keeps the species lists once, and makes each backup only your own data.

**Your choices (11 Dec):**
1. **One whole backup as well: yes.** Backups share their copy of the species lists, so if that one file were damaged, every backup using it would be too (section 4). The newest whole backup of each month is kept as well, independent of the rest: one more copy (420 MB with 14 regions, 81 MB with none).
2. **Your backups from before 1.14.0 are slimmed down** when 1.14.0 first starts, which frees the space at once. Each old backup is rewritten, checked, and only then removed.
3. **Restoring with an older Thicket: accepted.** Backups made by 1.14.0 can only be restored by 1.14.0 or later. Older versions don't see them at all, so they can't restore one wrongly. Backups made before then can be restored by any version, as now.

The checkbox fix (website audit C1) and the safety-copy tidy-up wait for 1.14.0 too.

---

## 1. What you get

- **A backup is the size of your own data:** about 0.3 MB per 1,000 sightings, plus the species lists only when they've changed since the last backup.
- **How much it saves depends on how often your species lists change.** Each version of them that a kept backup uses needs one species copy. They change when you update a region's pack (packs were published 12 times between October and December 2026, mostly to add regions), and in the other ways listed in section 2. Disk use after a year:

  | Regions added | Today | Lists changed 3 times | Changed every month |
  |---|---:|---:|---:|
  | None | 1.6 GB | 0.3 GB | 1.1 GB |
  | 1 | 2.8 GB | 0.5 GB | 1.8 GB |
  | 14 | 8.4 GB | 1.4 GB | 5.1 GB |

  Choice 1 adds one more copy (81 MB to 420 MB). If the species lists change before every backup (say you add one of your own species every day), each backup carries them, as today. It's never bigger than now.
- **Backing up is faster:** 2.5 s instead of 5 to 10 s with 14 regions (measured after step 1). The species lists are only copied and checked when they've changed.
- **Nothing changes in the window.** Settings › Backup, "Back up now", the list of backups and Restore look and work as now. Restoring takes about as long as now: its longest part, checking the restored file (10 s with 14 regions), is the same.

## 2. What a backup is made of

Two kinds of file, in the backup folder:

- **Species copies:** `species/<fingerprint>.db`. A whole copy of the data file, made the first time Thicket backs up a given version of the species lists. It is itself a complete backup of that moment.
- **Backups:** `snapshots/2026-12-11_090000_auto.backup`, with its `.json` manifest as now. Every table except the species tables, as a small SQLite file: sightings, places, outings, photo details, species notes, categories, saved filters, settings, import history and the names imports have matched. The manifest also names the species copy it goes with.

**The species tables** are `taxon`, `taxon_key`, `taxon_name` (and its search index), `taxon_region`, `taxon_local` and `species_pack`. They change when you:
- add, update or remove a region;
- switch region or the names' language;
- add or change one of your own species (an import can add those too);
- change a species' category.

Saving a sighting, a place or an outing never touches them. So on most days a backup finds the species copy it needs already there.

**The fingerprint** tells whether the species lists have changed since an existing species copy was made. It's a SHA-256 of the pages that hold the species tables, read straight from the new snapshot, plus their table definitions and the data file's version. It takes 0.7 s with 14 regions. Copying a database with SQLite's backup API keeps those pages exactly as they are, so unchanged species lists give the same fingerprint. If SQLite's page list (`dbstat`) were missing from a build, the backup is kept whole, as before step 1. (The plan first said "fall back to reading the species tables row by row (5 s)"; keeping it whole is simpler and just as safe.)

## 3. Backing up and restoring

**Backing up** (in the background, as now):
1. Take a snapshot of the data file, as now (1 s), in `backup-work` in the data folder.
2. Fingerprint its species tables, and check that your own tables' links all lead somewhere (every sighting's species is in the list, and so on).
3. If there's no species copy with that fingerprint: copy the snapshot into the backup folder as the species copy, and check it (integrity and links, as every backup is checked today).
4. Copy your own tables from the snapshot into the backup file, and check that. Then delete the snapshot.
5. Prune as now (7 days, 4 weeks, 12 months, every manual backup), then remove the species copies no kept backup uses.

**Restoring:**
1. Check the backup, and its species copy in full: sound, and still with the fingerprint in its name.
2. Copy the species copy, and replace every table except the species tables with the backup's own. Their triggers are set aside meanwhile and put back after, and the sightings' search index is made again from the sightings.
3. Check the result: integrity and links, as now.
4. Then as now: the safety copy of your current data, the file put in place, missing photos brought back.

**Measured** (11 December, a throwaway library with 14 regions and 1,000 made-up sightings): the snapshot 420 MB; fingerprint 0.7 s (row by row: 5.0 s); your own data 0.29 MB, written in 0.02 s; putting a copy back together 1.0 s, and checking it 10.4 s, sound and with no broken links.

**A restore puts back exactly what was backed up.** The species copy has the same species tables, byte for byte (same fingerprint), and every other table comes from the backup. A test checks this: back up, restore, and compare every row of every table with the original.

## 4. Keeping it safe

Sharing has one risk that whole backups don't have: one damaged species copy affects every backup that uses it. So:

- **Each species copy is checked** when it's made, and again by the health check. That one reads every page, so it would find a fault the disk made later.
- **A damaged species copy that matches your current species lists is remade** from your data file at the next backup. That covers the newest backups, the ones you're most likely to want.
- **Choice 1:** the newest whole backup of each month, independent of the rest.
- **Written safely, as now:** each file is written under a temporary name and renamed only once complete, so an interrupted backup never looks like a finished one.
- **Old whole backups** (`.db` in `snapshots`) are restored as now.

## 5. Steps

Each step ends with tests passing, the app checked on a big throwaway library, and your OK.

1. **The new kind of backup.** Fingerprinting; writing a backup as a species copy plus your own data; restoring both the new kind and whole backups. The test that a restore gives back every row exactly. Old backups untouched.
2. **Housekeeping.** Removing species copies no backup uses; the health check checks them; remaking a damaged one; restoring the latest backup at start-up when the data file is damaged (`restore.latest_backup`); choice 1.
3. **Old backups and release.** Choice 2, if chosen. A simulated year on a 14-region library to confirm the sizes in section 1. Docs (docs/03 section 6.2, the help page's Backups section), then 1.14.0.

**Step 1 done (11 December).** `src/wildlife/data/backup_parts.py`; `BackupService._keep`; `restore.check` and `apply_pending_restore` take both kinds; the Restore dialog's file picker shows `.backup` files too. Tests in `tests/integration/test_backup_parts.py`:
- a restore gives back every row of every table, and every table, index and trigger definition, exactly as the backup saw them, even when the species copy was made at an earlier backup;
- backups share one species copy until the lists change;
- a backup whose species copy is missing, damaged or changed is refused, and never offered at start-up;
- a backup that doesn't fit its species copy changes nothing;
- whole backups from before still restore;
- a file that can't be split is kept whole;
- a sighting of a missing species fails the backup.

Each check was confirmed by breaking the code on purpose and watching the test fail. On a made-up library inflated to 428 MB (20,000 sightings):

| | Before | After step 1 |
|---|---:|---:|
| Each backup | 428 MB | 7.1 MB, plus one 428 MB species copy for all of them |
| Backing up | 5.1 s | 2.5 s (about 7 s when the lists have changed and a species copy is written) |
| Restoring | about the same | 14.7 s, safety copy and full checks included |

The restore gave back the same own tables, row for row, and the same species fingerprint. Until step 2, species copies no backup uses any more are not removed.

## 6. Not in this plan

- **Compressing backups.** It would make the species copies about 60% smaller (420 MB to 179 MB, measured), at 12 s per copy. It helps most if your species lists change often (the last column in section 1): worth a look once this plan is in use.
- **Keeping your own species out of the species copies.** Then adding one wouldn't need a new species copy. Only worth doing if people add their own species often.
- **Photos.** The backup's photo folder already keeps each photo once, whatever the number of backups.
- **Safety copies** (made before an upgrade or a restore). Old ones are now removed (commit fc0720b): the newest 3 and the last 90 days' stay.
