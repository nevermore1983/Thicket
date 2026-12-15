# Faster short species searches: plan

**Date:** 15 December 2026. **Target:** Thicket 1.16.0.

When you type a species, Thicket suggests matches after every pause in typing. That happens in the species box (adding or editing a sighting, changing species for several sightings, matching species on import) and in the main search box (Ctrl+K). The product specification asks for **at most 200 ms per keystroke** (docs/02).

With three or more letters, the search uses its index and takes 1–50 ms. **With one or two letters it reads every name in your species lists.** With only the UK list that's quick enough, but each region you add makes it slower, and the window freezes while it searches. With nine regions, typing "a" freezes it for about 0.3–0.4 s on every keystroke.

This plan makes one- and two-letter searches fast, whatever regions you have, with exactly the same suggestions as today.

**Your choices (15 Dec):**
1. **The design (sections 3 and 4): approved.**
2. **Release: 1.16.0 on its own.** The small tidy-up items come afterwards, as a separate release.

---

## 1. What was measured (15 December)

Three test libraries, each a copy of the invented demo library (20,000 sightings), with region packs added through Thicket's own code:

| Library | Species | Names |
|---|---:|---:|
| UK list only | 105,791 | 197,546 |
| UK + France | 137,863 | 429,517 |
| UK + nine regions (France, Spain, California, Brazil, Mexico, China, Japan, India, South Africa) | 438,227 | 1,323,977 |

Each was timed on every search from "a" to "zz" (702 searches), calling the search exactly as the species box does (8 suggestions). Times are on this PC; "typical" is the median.

**Today:**

| Library | One letter: typical / slowest | Two letters: typical / slowest |
|---|---:|---:|
| UK list only | 39 / 56 ms | 23 / 48 ms |
| UK + France | 87 / 135 ms | 52 / 90 ms |
| UK + nine regions | 279 / 409 ms | 157 / 284 ms |

**Already fine, and not changed by this plan:**
- **Three or more letters:** 1–50 ms, through the existing trigram index.
- **Short searches in Chinese, Japanese, Korean and Thai** (which match anywhere in a name, docs/28): 12–85 ms.
- **Drawing the suggestion list:** about 8 ms. Nearly all the wait is the search itself.

## 2. Why it's slow

A short search finds names where a **word starts with** what you typed: "ro" finds **Ro**bin and Red **Ro**bin. The trigram index only helps from three letters, so today SQLite checks every name against three patterns: "starts with ro", "has a space then ro", "has a hyphen then ro". Two things cost time:

1. **Checking every name.** Merely reading all 1.32 million names takes 31 ms, but checking them against the patterns takes about 135 ms.
2. **Ranking all the matches.** "a" matches 232,000 of those names. All of them are ranked (your species first, then the region's most recorded, then the closest match) to pick the best 8. That adds up to 240 ms.

## 3. The fix: two shortcuts, same answers

### A. Your region's most recorded species first

Each species has a **priority** in your region: how commonly it's recorded there. The UK list uses a scale of 0–10, and region packs use GBIF's count of records. Suggestions are already ranked by it: after your own species come good matches among the most recorded.

So the search first looks only at **your own species and your region's 1,000 most recorded ones** (a few more when several share the same priority). If that gives 8 good suggestions, it stops. **This can't change the answer:** every species it didn't look at is less commonly recorded than all 8 it found, so it would have been ranked below them anyway. If there aren't 8, it goes on to B.

This answers most one-letter searches and common starts like "ro" or "bl", which are exactly the searches that match the most names.

A new **index on priority** lets SQLite find those 1,000 species at once, instead of reading all 438,000.

### B. An index of word starts

For the rest, a second name index lists the **start of every word** of every name, with lookups for the first one and two letters. "xa" goes straight to the few names with a word starting "xa", instead of checking 1.3 million.

It's an FTS5 table like today's trigram index, kept in step with the names in the same way: by triggers, whenever a name is added, changed or removed. It finds the names that could match. Today's three patterns then check them, so the results are exactly today's.

### C. Unchanged

- **Three or more letters** keep the trigram index.
- **Chinese, Japanese, Korean and Thai** keep their own short search.
- **A short search with punctuation** ("o'", "_e") keeps today's way. These are rare. In today's search `_` means "any letter", and the word index can't do that.

### D. One small tidy-up

When two of a species' names match equally well (its common and scientific names, say), today's search reports whichever it reads first. The prototype sometimes reported the other one. Nobody sees it today, but it decides whether the "also called …" note appears. So the new search uses a fixed rule: prefer the species' own names, then the name added first.

### The prototype

Both shortcuts were tried in scripts on copies of the test libraries, with the band of 1,000 species. For the library with nine regions, the region was set to the UK, France and Brazil in turn, because priorities depend on the region.

| Library | One letter: typical / slowest | Two letters: typical / slowest |
|---|---:|---:|
| UK list only | **7 / 9 ms** (today 39 / 56) | **6 / 14 ms** (today 23 / 48) |
| UK + France | **12 / 15 ms** (today 87 / 135) | **8 / 15 ms** (today 52 / 90) |
| UK + nine regions, as UK | **15 / 23 ms** (today 279 / 409) | **10 / 34 ms** (today 157 / 284) |
| …as France | 15 / 22 ms | 11 / 31 ms |
| …as Brazil | 12 / 17 ms | 9 / 39 ms |

- **The same species, in the same order, in every one of the 702 searches** in every library and region. So did 29 more with capitals, accented letters, digits and other alphabets (Greek, Russian, Hindi, Arabic, Hebrew).
- **The new index after a pack was added:** SQLite's `integrity-check` passed. But in step 1 it turned out that this plain form only checks the index against itself. Only `integrity-check` with `rank = 1` compares it with the names, so step 1 checks it again that way (section 9).

## 4. What it costs

| | UK list only | UK + nine regions |
|---|---:|---:|
| Bigger data file (word index + priority index) | +3.5 MB (+4%) | +21.5 MB (+5%) |
| One-time index build when 1.16.0 first starts (after the usual safety copy; measured in step 1, section 9) | 0.9 s | 7.5 s |

- **Adding a region takes about a fifth longer,** because its names also go into the new index. France took 23.2 s instead of 19.5 s.
- **A new user's first start takes 2 s longer.** That's when the UK list is installed, with its progress window: 12.4 s instead of 10.4 s.
- **The download doesn't grow.** The index is built on your PC.
- **Backups:** the new index is part of the species lists. So it's kept in the shared species copy (docs/32) and counts towards that copy's fingerprint, and a restore uses it as it is instead of building it again. Each backup stays just your own data. The first backup after the upgrade makes a new species copy, as it does after every upgrade that changes the data file.

## 5. Other ways, and why not

- **Searching in the background,** so typing never waits. The window wouldn't freeze, but suggestions would still arrive 0.3–0.4 s late with many regions. It also needs threads and a way to cancel a search that's out of date. With every search under 40 ms, it isn't needed.
- **Shortcut A alone** (tested). Rare pairs like "cz" don't find 8 among the top species, so it then checks every name anyway. It was slower than today.
- **Shortcut B alone** (tested). Two letters became fast, but one letter didn't: "a" still matches 232,000 names, and ranking them is the slow part.
- **Suggesting less for one letter** (only names that start with it, or only your species). That would be fast, but it changes what you see.
- **Remembering each letter's results.** The first time would still be slow, and the results go out of date whenever you add a sighting or a region.

## 6. Checking it

- **Tests: same answers as today.** Today's search is kept in the tests as the reference. The new search must give the same species, in the same order, for every one- and two-letter search on the test species list, plus capitals, accented letters and punctuation. That's with and without your own species, and with a region whose priorities are record counts.
- **Tests: the index stays in step** when names are added (packs, the UK list, your own species), renamed or removed. They check with SQLite's `integrity-check` with `rank = 1`, the form that compares the index with the names.
- **Tests: upgrades and backups.**
  - A library from 1.15.0 gets both indexes on upgrade.
  - A backup made by 1.15.0 restores and upgrades.
  - The new index goes in the species copy, not in each backup.
- **`scripts/benchmark.py`** gets one- and two-letter species searches, so future checks of the real window time them too.
- **Timing again** on the three test libraries, the scripts above, and the real window.

## 7. Steps and your choices

1. **Step 1: the indexes.** A data-file upgrade (schema v11) adds:
   - the word index and its triggers;
   - the index on priority;
   - the backup rules that keep them with the species lists.

   It comes with tests, and I'll measure the upgrade on the three test libraries.
2. **Step 2: the new short search.** Shortcuts A and B, the fixed rule for matching names, the tests against today's search, and the benchmark.
3. **Step 3: words and release.**
   - docs/03 (architecture);
   - the changelog: "Species suggestions after one or two letters are much faster, especially with several regions";
   - Thicket 1.16.0.

As before, I'll report at the end of each step and wait for your OK.

**Added after step 1 (your choice, 15 Dec):** a small **"Updating your data…"** window while the upgrade runs, as part of step 2. Until now no window appeared during an upgrade (section 9).

**Your choices:**
1. **Go ahead with this design (sections 3 and 4)?** I recommend it. It gives the same answers in a fraction of the time, and the costs are small and mostly one-time.
2. **Release:** 1.16.0 with just this, or also the small tidy-up items from the list: the three harmless loose ends from the audits, and the eBird checklist in exports? I'd release this on its own, and do the tidy-up as a separate small release afterwards.

## 8. Not in this plan

- **Matching "e" to "é" in short searches.** Typing "e" finds "Épervier" from three letters on, but not with one or two. The word index could do it, but it would change the suggestions, so it would be a choice for later.
- **Making the existing trigram index smaller.** It keeps word counts that the search never uses: 2 MB with the UK list, 13 MB with nine regions. Removing them would mean rebuilding that index during the upgrade, which takes much longer than building the new one.

## 9. Step 1 done (15 December)

**What's new:**
- **`data/migrations/0011_word_index.sql`** (data-file version 11):
  - the word index `taxon_name_words`, an FTS5 table over `taxon_name` (unicode61 without removing accents, with 1- and 2-letter prefix lookups, `detail = 'none'`, `columnsize = 0`), built from every name;
  - three triggers that keep it in step when a name is added, removed or changed;
  - the index `taxon_priority` on `taxon (priority)`.
- **`backup_parts.is_species`** counts the word index and SQLite's tables for it as part of the species lists.
- **`tests/integration/test_word_index.py`**, with 8 tests:
  - a new library has both indexes;
  - the word index finds every name today's short search matches, for every search from "a" to "zz" and 13 more with capitals and accents;
  - it follows every change to the names: packs added and updated, local names, a new region, your own species added, renamed and removed, the UK list updated, and a name changed in place;
  - a library from 1.15.0 upgrades;
  - a backup made by 1.15.0 restores and upgrades;
  - backups keep the index with the species lists, and every table made for them counts as theirs.
- **`test_backup_parts.rows()`** now leaves out every search index and its tables, not just names containing `_fts_`, as its description says.

**Checking the tests:**
- **Each piece was broken on purpose** to see which tests notice. The breaks were:
  - no rebuild on upgrade;
  - no add trigger;
  - no remove trigger;
  - a change trigger that forgets the old name;
  - no priority index;
  - backups not counting the word index;
  - words split only at spaces.
- **At first two went unnoticed.** Nothing changed a name in place, so a test was added for that. The backup break was only caught by the general test, which is right, as explained below. Now all 7 breaks are caught.
- **Results:** all 945 tests pass, and ruff is clean.

**The upgrade, measured** on copies of the test libraries, with the safety copy Thicket makes before every upgrade:

| Library | Safety copy | Upgrade | First start of 1.16.0 waits | Data file |
|---|---:|---:|---:|---:|
| UK list only | 1.6 s | 0.9 s | 2.5 s | +2.9 MB |
| UK + France | 4.0 s | 2.6 s | 6.6 s | +7.3 MB |
| UK + nine regions | 15.2 s | 7.5 s | 22.7 s | +21.0 MB |

After the upgrade, adding France took 22.6 s, and the word index still matched every name.

**Found along the way:**
- **SQLite's plain `integrity-check` doesn't compare the index with the names.** A name added behind the index's back passed it; only `rank = 1` caught it. So the prototype's check in section 3 proved less than it seemed. The tests and the measurements above use `rank = 1`.
- **What forgetting the backup rule would really do.** A backup in two parts never copies any search index; the species copy is a copy of the whole data file, index included. Not counting the word index wouldn't make backups bigger. It would leave the index out of the species copy's fingerprint, and every restore would build it again (7 s with nine regions). Section 4 now says so.
- **An upgrade that fails leaves the data file exactly as it was.** One test library still had an index of the same name from the prototype. Its upgrade stopped with an error, and the file was still version 10 with the same tables and indexes. (That index was from my prototype only; Thicket's own files never had it.)
- **Thicket shows nothing while it upgrades.** No window appears until the safety copy and the upgrade are done: 2.5 s with the UK list, 23 s with nine regions. Every upgrade so far has been like this, but this one takes longer. A small "Updating your data…" window would make the wait clear (a choice for you).

## 10. Step 2 done (15 December)

**The search** (`data/repositories/taxa.py`):
- **One or two letters and digits** now go through `_short`:
  - first your species and the region's top 1,000 (shortcut A);
  - if those don't give a full list of good matches, the names the word index finds (shortcut B), checked with the same three patterns as before (`WORD_START`).
- **The ranking itself is unchanged** and shared by every kind of search (`ranked_sql`). It has two additions:
  - **of a species' equally good names, its common name, then its scientific name, then the name added first** (section 3 D);
  - **a last tie-break, the species added first**, so the same search always gives the same list. Before, SQLite picked between exact ties as it liked.
- **Which letters may use the word index.** The index splits names into words at anything that isn't a letter or digit, judged by Unicode 6.1. Checked character by character, 21 of today's 138,495 letters and digits beyond plain English letters are word breaks to it: New Tai Lue vowel signs, which weren't letters yet in Unicode 6.1. None of them was a letter in Unicode 3.2 either, so the search asks Python's copy of Unicode 3.2. Anything else (punctuation, those 21) keeps the old way.

**The "Updating your data…" window** (`ui/upgrading.py`):
- **`AppContext.open` gets `while_upgrading`:** it's given the upgrade's work and runs it. By default it just runs it, so tests and scripts are unchanged. Only an upgrade goes through it, not a new data file or one that's up to date.
- **The upgrade uses a connection of its own** (`_upgrade`), so it can run on another thread. SQLite connections stay on the thread that opened them.
- **Thicket's `run_while_showing`** runs the work on a background thread. The window appears only after half a second, so a quick upgrade shows nothing. It has a moving bar and no close button, and it ignores Alt+F4 until the upgrade is done.
- **Found on the way:** Qt 6 won't quit while a window refuses to close. My first version refused for ever, and a test script that quit while it was open hung. Now it refuses only until the upgrade is done. A test checks both.

**Tests:**
- **`tests/integration/test_short_search.py`, 5 tests:**
  - **The new search gives exactly the list that checking every name gives.** This is checked for every search from "a" to "zz", plus 22 with capitals, accents, digits and punctuation, with lists of 1, 6, 8 and 20, and the band set to the top 3, 40 or 1,000 species. The library is the test list plus 1,500 invented species, a France pack of 800 (300 shared), species of your own, sightings (some in the recycle bin) and hidden species. It's tested as the UK (priorities 0–10) and as France (record counts). Both shortcuts are taken over 1,000 times each.
  - A letter that wasn't one in Unicode 6.1 still finds its names.
  - Every letter and digit of Unicode 3.2 is part of a word to SQLite, so a newer SQLite can't change it unnoticed.
  - Of equally good names, the species' common name is shown.
- **`tests/ui/test_upgrading.py`, 4 tests:**
  - a long upgrade shows the window, and Thicket keeps responding (the upgrade runs on another thread);
  - a quick upgrade shows none;
  - a failed upgrade hands on its error, and the window goes;
  - the window can't be closed halfway, but closes once it's done.
- **`tests/integration/test_word_index.py`, 2 more tests:** only an upgrade goes through `while_upgrading`, and the upgrade works on another thread.
- **Each piece was broken on purpose.** All 8 breaks of the search and all 5 breaks of the window are caught. At first, "trusts today's Unicode" wasn't caught. That's how the 21 New Tai Lue signs were found, and the test now uses one.

**Timed again with the real code,** on every search from "a" to "zz" with 8 suggestions:

| Library | One letter: typical / slowest | Two letters: typical / slowest |
|---|---:|---:|
| UK list only | **7 / 8 ms** (was 40 / 58) | **5 / 13 ms** (was 22 / 39) |
| UK + France | **10 / 14 ms** (was 85 / 135) | **8 / 15 ms** (was 50 / 90) |
| UK + nine regions, as UK | **14 / 20 ms** (was 277 / 428) | **9 / 36 ms** (was 153 / 349) |
| …as France | 14 / 23 ms | 10 / 32 ms |
| …as Brazil | 12 / 17 ms | 8 / 30 ms |

- **The same list as checking every name in all 3,510 searches.** Here that means the same species, the same order, the same counts of your sightings and the same names shown.
- **The word index was needed in about 500 of the 702 searches.** The top species alone answered every one-letter search and common starts like "ro".
- **`scripts/benchmark.py`** has a new row, "Species search, 1-2 letters (slowest)", with the spec's 200 ms target. On the UK + France library it took 17 ms, and every other target passed too.
- **Thicket's own start-up** (`app.open_data`) on a copy of the UK + France library from 1.15.0:
  - the upgrade took 6.7 s;
  - the window appeared, and its bar kept moving;
  - Thicket never paused for more than 77 ms;
  - afterwards the data file was version 11 and the search worked.

## 11. Step 3: words and release (15 December)

- **docs/03** describes:
  - the word-start index beside the trigram index;
  - how a short search uses the top species and then the word index;
  - the upgrade running in the background behind "Updating your data…";
  - `ui/upgrading.py` among the modules.
- **The website's help page** says, under Upgrading, that a new version sometimes updates your data at its first start, and what the window means. No other page describes the search or upgrades.
- **The changelog** has 1.16.0: the faster suggestions, what the one-time update costs, and the new window. Its web page is rebuilt from it.
- **Version 1.16.0** in pyproject.toml, uv.lock, `wildlife/__init__.py` and the README.
