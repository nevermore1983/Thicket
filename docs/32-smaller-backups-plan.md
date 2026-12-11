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
  | None | 1.6 GB | 0.6 GB | 1.1 GB |
  | 1 | 2.8 GB | 0.8 GB | 1.8 GB |
  | 14 | 8.4 GB | 2.2 GB | 5.2 GB |

  These include choice 1's whole backup. The 14-region row was measured on a simulated year (step 3, below), and the others worked out the same way. A year's backups use one more version of the species lists than the number of changes: the one the year started with. So 3 changes keep 4 species copies, plus the whole backup: 5 copies of the lists. Changing every month keeps 11, plus the whole one. (This plan first said 1.4 GB and 5.1 GB for 14 regions. It counted one species copy per change, and left out the whole backup.)

  If the species lists change before every backup (say you add one of your own species every day), each backup carries them, as today, plus your own data: a few MB more per backup than now.
- **Backing up is faster:** 2.5 s instead of 5 s with 14 regions on an SSD (measured after step 1), and about 6 s instead of 8 s on a hard disk (step 3). The species lists are only copied and checked when they've changed.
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
3. If it's the month's first backup (no whole backup was made this month), keep the snapshot whole, as every backup used to be, and check it in full. That's choice 1. Otherwise:
4. If there's no species copy with that fingerprint: copy the snapshot into the backup folder as the species copy, and check it (integrity and links, as every backup is checked today).
5. Copy your own tables from the snapshot into the backup file, and check that. Then delete the snapshot.
6. Prune as now (7 days, 4 weeks, 12 months, every manual backup), keeping the newest whole backup too. An older whole backup that pruning keeps is rewritten as your own data and a species copy ("slimmed"). Then remove the species copies no kept backup uses.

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
- **A damaged species copy that matches your current species lists is remade** from your data file at the next backup. That covers the newest backups, the ones you're most likely to want. The health check sets a damaged copy aside (`<fingerprint>.damaged`) and offers "Back up now"; the new copy has the same name, so every backup that used the old one can be restored again.
- **Choice 1:** the newest whole backup, at most a month old, independent of the rest.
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

The restore gave back the same own tables, row for row, and the same species fingerprint.

**Step 2 done (11 December).** In `BackupService`:
- the month's first backup is whole, and `_rotate` always keeps the newest whole backup;
- `_slim_older_whole` slims older whole backups that pruning keeps, but only those made whole by this version (manifest `"whole": true`); backups from before 1.14.0 are left for step 3;
- `_prune_species` removes the species copies no kept backup uses; if a kept backup can't be read, nothing is removed that time;
- `check_species_copies` reads every species copy in use in full, sets a damaged one aside, and works out whether the next backup can make it again.

The health check reports what that finds, in three cases:
- **Can be made again** (a problem): "Back up now" makes it again.
- **Can't be made again** (a warning): the species lists have changed since.
- **Couldn't be read just now** (a warning): left as it is.

Backups made in the same second are now numbered across kinds ("…_101500-2_manual"), and put in order by time and that number. Before, an auto and a manual backup made in the same second came out in any order.

Tests: 8 more in `tests/integration/test_backup_parts.py`, and the step 1 ones now start with the month's whole backup. All 7 deliberate breaks were caught. On the same 428 MB library:

| | Time | Backup folder after |
|---|---:|---:|
| The month's whole backup | 5.8 s | |
| In parts, writing the species copy | 5.6 s | |
| In parts | 2.3 s | 863 MB: one whole backup and one species copy |
| Next month's whole backup, last month's slimmed | 6.5 s | 870 MB |
| The health check's look at the species copies | 4.2 s (7.7 s when one is damaged) | |
| Making a damaged species copy again | 5.9 s | 877 MB |

In the real Health window: the damaged copy was reported with "Back up now", and after backing up the next check said "The species lists kept for your backups are sound".

**Step 3 done (11 December).**
- **Choice 2:** `BackupService.slim_old_backups` rewrites every whole backup but the newest as your own data and a species copy. It's started in the background at start-up (`MainWindow.slim_old_backups`, from `app._start_jobs`), and a toast says how much room it freed. It does one backup at a time, taking the backup lock for each, so a backup asked for meanwhile (the one on exit, say) waits for one at most. Closing Thicket stops it after the backup it's on (`stop_slimming`), and the rest are done at the next start. A backup that can't be slimmed stays whole.
- **Before a whole backup is removed,** `backup_parts.same_own_rows` compares every row of your own tables in the new `.backup` with the whole one: the same tables, row counts, values and row numbers. If anything differs, the whole one stays.
- **Every earlier data-file version:** a test makes a backup as Thicket would have left it at each of versions 1 to 9 (made by version 1, given data, then upgraded one version at a time), slims them all, and checks each restores row for row.
- **The Python the release is built with.** Thicket 1.4.1, built on GitHub, has python.org's Python, whose SQLite has no page list (`dbstat`). Built that way, 1.14.0 would have kept every backup whole. The release now uses uv's own Python 3.13.14, the same as this PC (docs/14 §10). A test, the app's smoke test and the release workflow all check the page list is there. That Python's licence file leaves out OpenSSL and libffi, so the notices now credit them separately.

Tests: 11 more, across `test_backup_parts.py`, `test_startup.py` and `test_notices.py`. Each new check was confirmed by breaking the code on purpose (7 ways) and watching a test fail.

**The simulated year** (`year_sim.py`, kept outside the repository): a made-up library inflated to 428 MB with 20,000 sightings, 3 new sightings and one backup a day for 365 days, run by Thicket's own backup code with a pretend clock, on this PC's hard disk:

| | Lists changed 3 times | Changed every month |
|---|---:|---:|
| Backups kept | 21, one of them whole | 21, one of them whole |
| Species copies | 4 | 11 |
| Backup folder | 2.2 GB | 5.2 GB |
| The same 21 backups made whole | 8.8 GB | 8.8 GB |
| A backup, typically | 5.7 s | 6.5 s |
| The slowest backup (a month's whole one) | 11.1 s | 14.4 s |

The old whole backup took 7.3 to 9.1 s on the same disk. After each year, every one of the 21 backups kept passed Restore's check. The oldest, one from the middle and the newest were each put back together and checked in full, with their sightings all there (20,153 to 21,095).

## 6. Not in this plan

- **Compressing backups.** It would make the species copies about 60% smaller (420 MB to 179 MB, measured), at 12 s per copy. It helps most if your species lists change often (the last column in section 1): worth a look once this plan is in use.
- **Keeping your own species out of the species copies.** Then adding one wouldn't need a new species copy. Only worth doing if people add their own species often.
- **Photos.** The backup's photo folder already keeps each photo once, whatever the number of backups.
- **Safety copies** (made before an upgrade or a restore). Old ones are now removed (commit fc0720b): the newest 3 and the last 90 days' stay.
