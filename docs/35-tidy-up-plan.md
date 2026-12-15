# Tidy-up release: plan

**Date:** 15 December 2026. **Target:** Thicket 1.16.1.

This release clears up the small things the code audits left open, plus one older wish:

1. Names that can drop out of species search after a species pack is updated (audit 2, docs/21).
2. Two windows that stay in memory after you close them (audit 2).
3. Species-pack download addresses that aren't limited to Thicket's own releases (audit 2).
4. Thicket exports that don't say which eBird checklist an outing came from (audit 3, docs/22 B5).

Before writing this, I checked each one against today's code (1.16.0), using made-up data. Two turned out a little different from what the audits said. The first is bigger than noted; the second is smaller.

**Your choice (15 Dec): option A** for the names (section 1.4).

---

## 1. Names that drop out of species search

### 1.1 What goes wrong

Each searchable name belongs to the species list that added it first: the UK list, or a region's pack. When two packs share a name, only the first keeps it. "Black Redstart" in both France's and Belgium's packs is an example. When a pack is updated, Thicket removes all of that pack's names, then adds the new version's names.

Audit 2 noted the small case: a name shared with another pack drops out if the first pack's update no longer has it. Checking again, I found a bigger case:

- **A species that a pack update leaves out loses all its names.** Packs only add species, so the species stays in your list, with your sightings of it. But typing its name no longer finds it, so you can't choose it for a new sighting.
- **Why it happens:** each pack is built from GBIF's record counts, and those change.
- **How often:** between my November and December test builds, 4 species left France's pack, 10 left California's and 42 left China's, out of 35,000–62,000 each. They're rare species, but if you've seen one, it matters.
- **The UK list:** the same would happen there, if a new Thicket version ever brings an updated one.

**Confirmed** with a made-up library: the UK test list plus California, France and Belgium packs.
- After California's update left out Northern Cardinal, searching "Northern Cardinal" or "Cardinalis" found nothing.
- After France's update left out Black Redstart, it couldn't be found either, although Belgium's pack still has it.

### 1.2 The fix (option A, recommended)

A pack update removes only the names that the pack has really replaced:

1. **A species left out of the new version keeps its names**, including its name in the region's language. That matches what already happens to the species itself: it stays.
2. **A species still in the new version** gets the new version's names, as today. A name the pack dropped is removed, **unless another region you have still shows that name** for the species. In that case it stays, and belongs to that region from then on.
3. **A one-time repair at the first start of 1.16.1:**
   - A species with no searchable name gets back its scientific name and the English name Thicket shows for it. This rescues species that lost their names in an update before 1.16.1.
   - In my test libraries no species has lost its names, so the repair touches only species that did.
   - It runs again after you restore a backup from before 1.16.1, as the 1.6.1 merge of duplicate species does.

The data file's structure doesn't change. So first start needs no "Updating your data" step and no safety copy.

**What option A doesn't cover:** a pack's *extra* searchable names that another pack also has. These are older names, other spellings, and local-language names that aren't shown. If the first pack's update drops one, it's gone until the other pack's next update. The name Thicket shows and the scientific name always stay findable.

### 1.3 Option B: record every pack's names exactly

A new table records which packs have each name, and a name is removed only when no pack has it any more. It covers every case, but:
- **The data file changes (version 12).** First start shows the "Updating your data" window and makes a safety copy.
- **The file grows.** The table needs one row per name per pack: at least 1.3 million rows with nine regions. I'd measure the size.
- **It becomes exact only over time.** For packs you already have, Thicket can't know which other packs share a name. It learns that as each pack is updated.

### 1.4 Your choice

A or B? I recommend **A**. It fixes the cases that matter, species you can't find, with less change. Nothing on disk changes structure.

### 1.5 Tests

- A species left out of a pack update can still be found by every name it had, and keeps its name in the region's language.
- A name another region shows stays when the pack that added it drops it. It's removed once that region's own update drops it too.
- A name no region shows any more is removed, as today.
- The UK list follows the same rules.
- The repair gives names back, runs only once, and runs again after you restore an older backup.
- The search indexes stay in step with the names (the checks added in 1.16.0).
- Timing: on the test libraries, I'll time updates of the France and China packs before and after the change. They shouldn't get noticeably slower.

## 2. Windows kept after closing

### 2.1 What goes wrong

Audit 2 said that two windows stay in memory, hidden, until Settings is redrawn: the recycle bin and "Add a US state" (now Add a region). Checked again in 1.16.0:

- **The recycle bin is fine now.** Qt for Python (the library Thicket's windows are built with) now frees a closed window once nothing in Thicket refers to it.
- **Add a region is still kept.** It stays until Thicket closes, not just until Settings is redrawn, and each opening leaves one more behind. Its background download still refers to it.
- **Add photos to a sighting is kept the same way.** That's Photos › Add to existing sighting…, which the audit didn't mention.

It does no harm beyond a little memory each time, but it's untidy.

### 2.2 The fix

- **One shared helper:** every window Thicket opens and waits on is let go once it closes. Two windows already do this by hand (Choose on map, Add your own species); the helper makes all of them work the same way.
- **Late answers:** Add a region ignores an answer from the internet that arrives after it has closed. Today, keeping the window is what makes that safe (the audit noted this).
- **A guard for the future:** the code-hygiene test (`tests/unit/test_code_hygiene.py`) fails if a new window is opened without the helper.

### 2.3 Tests

- Opening and closing Add a region or Add photos to a sighting leaves no window behind. This includes closing Add a region while its list is still loading.
- A list that arrives after Add a region has closed causes no error.

## 3. Species-pack addresses

### 3.1 What goes wrong

Thicket downloads the list of packs from its own GitHub release. That list gives each pack's address, size and checksum. Thicket only connects to github.com and GitHub's file host, but it accepts any address on github.com, not just Thicket's releases.

It isn't a real risk. The list itself comes from Thicket's own release, and each pack must match its checksum. The fix adds a second lock to the door.

### 3.2 The fix

- A pack is offered only if its address is a release file of Thicket's GitHub account: `https://github.com/nevermore1983/…/releases/download/…`.
- Any other pack in the list is skipped and noted in the log.
- **Why the whole account, not just the Thicket repository:** if the repository were ever renamed again, older versions of Thicket could still download packs, because GitHub forwards the old addresses.

### 3.3 Tests

- A pack whose address is elsewhere is skipped, and the others are still offered.
- The addresses the pack builder writes are accepted. The test uses the builder's own setting, so the two can't drift apart.

## 4. The eBird checklist in Thicket exports

### 4.1 What goes wrong

When you import eBird's "Download My Data", each checklist becomes an outing. Thicket remembers which checklist it came from, so the next eBird import adds new sightings to the same outing.

A Thicket export (the .json or the .zip) keeps that link for each sighting, but **not for the outing**. Suppose you move to a new PC by exporting and importing, then import eBird again. A checklist with a new sighting then gets a second outing, on the same day and at the same place.

Backups keep the link, so this only affects moving by export.

### 4.2 The fix

- **Exports** include each outing's source and checklist id. Both are empty for outings you made yourself.
- **Importing an export:** if this library already has that checklist's outing, its sightings join it, so no second outing is made. If you deleted that outing here, it comes in without the link, as today.
- **Older and newer versions:** older exports still import, and older Thicket versions can read new exports, because they ignore fields they don't know. The format's version stays 1.

### 4.3 Tests

- Export, import into an empty library, then import a newer eBird file: the new sighting joins the same outing.
- Importing into a library that already has the checklist's outing joins it, with no error and no second outing.
- With that outing deleted here, the import still works, as today.
- An export made by 1.16.0 imports as before.

## 5. Steps

| Step | What | Then |
|---|---|---|
| 1 | Names (section 1) | A report, and your OK |
| 2 | Windows, pack addresses, eBird checklist (sections 2–4) | A report, and your OK |
| 3 | Docs, changelog, version 1.16.1, a local build and its smoke test | I ask before committing, pushing and tagging |

As in 1.16.0, I'll break each fix on purpose to check that a test catches it.

**Docs to update in step 3:**
- docs/21 section 5, and docs/22 section 4 and B5: marked fixed, with the corrections above.
- docs/03: the rule for names, and the outing fields in exports.
- CHANGELOG and the website's changelog.

The help page shouldn't need any change, because nothing you do in Thicket changes.

## 6. Not in this release

- Offline map extras (rivers, state borders, place names) and more local names. Each would get its own plan, if you want them.

## 7. Step 1 done: names (15 December)

**What changed:**
- **`taxa.install_pack`** now calls `_take_away_old_names`, which applies the rule in section 1.2.
  - A name the new version still has, spelt the same and filed the same (common, scientific or other), is left exactly as it is.
  - A name spelt or filed differently is taken away and goes back in with the new names.
  - A dropped name stays if it's the species' scientific name, or a name another region shows for it. In that second case it now belongs to that region.
  - The pack's names in its region's languages (`taxon_local`) are redone only for species the new version has.
- **`taxa.give_back_names`** gives a species with no searchable name its scientific name, its English name in each region, and its names in those regions' languages. **`SpeciesCatalogue.give_back_names_once`** runs it once, at start-up (`app._start_jobs`, after the 1.6.1 merge), and marks it done in the data file (`names_given_back`). Restoring a backup from before 1.16.1 brings back a file without that mark, so it runs again.

**Tests:** `tests/integration/test_pack_updates.py` (8 tests) and one in `tests/ui/test_startup.py`:
- a species an update leaves out is still found by every name, and keeps its name in the region's language;
- a name Belgium shows stays when France's update renames the species, and goes once Belgium's update renames it too;
- a name no region shows is taken away; an unchanged name keeps its row; a name filed or spelt differently is redone;
- the scientific name stays;
- the UK list follows the same rules;
- the repair gives names back once, again after a restore, and adds nothing to a list that has every name;
- start-up runs the repair.

The search indexes are checked against the names after each update.

**Deliberate breaks:** 9 of 9 caught. Each broke one part: left-out species losing names, no hand-over, hand-over ignoring local names, scientific name not kept, changed names not redone, local names lost, repair missing local names, repair running every time, repair not run at start.

**With real packs:** I updated France on a copy of the UK test library, from my November test build to the December one, then updated China on the nine-region library.

| Update | Before (1.16.0) | Now | Species left with no name |
|---|---:|---:|---|
| France, UK library | 26–29 s | 5.2 s | 3 before, 0 now |
| China, nine-region library | 28–29 s | 11 s | 455 before, 0 now |

- **Why updates got faster:** most names don't change between versions, and those are now left alone. Before, every name was taken out and put back, and each one updated both search indexes.
- **First installs:** France from scratch takes 22 s, the same as before, and gives the same 429,517 names.
- **The repair:** finding species with no name takes 30 ms with the UK list and 130 ms with nine regions, once. My test libraries, never updated, have none.

## 8. Step 2 done: windows, pack addresses, the eBird checklist (15 December)

### 8.1 Windows kept after closing

**Found while fixing it:** pop-up menus opened the same way are kept too, one per opening. That includes the filter bar's menus (saved filters, category, date, place), the map's right-click menu, and Photos › Import.

A small test showed what Qt for Python does with a closed window that nothing in Thicket refers to any more. It frees a dialog or a message box, but not a menu, and not a window that refers to itself (as Add photos to a sighting does through its own buttons).

**What changed:**
- **`freed_after(window)`** (`ui/components/common.py`): `with freed_after(SomeDialog(...)) as dialog: dialog.exec()` frees the window once Thicket is done with it. Every `exec()` in Thicket now goes through it: 14 dialogs, 7 menus and 3 message boxes. Choose on map and Add your own species did this by hand before; they use the helper now.
- **`run_in_background(..., owner=window)`** (`ui/workers.py`): an answer that arrives after its window has been freed is dropped and noted in the log. The import window already did this check inside its own code. Add a region and the welcome window now name themselves as `owner` for their list of regions and their downloads.
- **The guard:** `tests/unit/test_code_hygiene.py` fails if an `exec()` isn't inside `freed_after`. Qt's own event loops are the only exception.

**Tests:** `tests/ui/test_freed_windows.py` (17 tests).
- 14 windows and menus are each opened twice and closed, and the count of windows afterwards must be what it was before.
- Add a region is closed before its list arrives, both when the list arrives and when it fails.
- The welcome window is closed while it fetches the list of regions, through Thicket's own start-up code.

### 8.2 Pack addresses

- **`species_packs.RELEASE_FILE`:** a pack is offered only if its address is `https://github.com/nevermore1983/<repository>/releases/download/<release>/<file>`.
  - Each part must start with a letter, digit, `_` or `-`, so `..` and `%`-escapes can't get in.
  - Other packs are skipped with a warning in the log.
- **Tests:** these addresses are refused, while the list's other pack is still offered:
  - another account's release;
  - a file that isn't a release;
  - `..` or `%2e%2e` in the address;
  - one folder too many;
  - a `?query`;
  - a look-alike host;
  - GitHub's file host used directly;
  - plain `http`.

  The old repository name and a possible future one are accepted. So is every region's address as the pack builder writes it, using the builder's own `DOWNLOADS` setting.

### 8.3 The eBird checklist in exports

- **Export:** each outing now carries `source` and `source_id` (`services/export.py`).
- **Import (`services/wildlife_import.py`):**
  - An outing whose checklist this library already has, outside the recycle bin, isn't added again. Its sightings join the outing that's there.
  - If that outing is in the recycle bin here, the export's outing comes in without the link, as before.
  - The check page doesn't count a joined outing as new.
- **Tests:** 4, in `tests/integration/test_wildlife_import.py`:
  - moved by export, a later eBird download adds to the same outing;
  - eBird imported on both PCs: the export's sightings join the existing outing, and Undo leaves that outing in place;
  - an outing deleted here;
  - an export made before 1.16.1.

### 8.4 Checks

- **Deliberate breaks:** 14 of 14 caught.
  - Windows: Add a region, Add photos to a sighting and the category menu each left unfreed; an `exec()` outside the helper; late answers not dropped; Add a region's and the welcome's lists not tied to their windows.
  - Pack addresses: not checked at all; `..` and `%` allowed; any GitHub account allowed.
  - Exports: the checklist not exported; the existing outing not used; a deleted outing still linked; the check page counting a joined outing as new.
- **Full test suite:** 998 tests pass (965 after step 1, plus 33 new). Lint and formatting are clean.

## 9. Step 3 done: docs, changelog and version 1.16.1 (15 December)

- **Audits:** docs/21 section 5 and docs/22 section 4 and B5 are marked fixed in 1.16.1, with how the names and windows turned out different from what audit 2 said. docs/21's idea of Choose on map for places is marked done (in 1.5.0).
- **docs/03:** a key-decisions row for who owns a name and what an update does with it; the outing fields `source` and `source_id` in exports (section 6.3); `owner=` and `freed_after` in the threading section (7.1).
- **CHANGELOG** 1.16.1, and the website's changelog rebuilt from it. The help page needs no change: nothing you do in Thicket is different.
- **Version 1.16.1** in pyproject.toml, uv.lock, `wildlife/__init__.py` and the README.
- **Checks:** 998 tests pass; lint and formatting are clean; the local build's smoke test passed (8.8 s, map drawn), and the built program reports version 1.16.1. The privacy scan of every change found nothing.
