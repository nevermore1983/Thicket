# Thicket — code audit 4 (version 1.12.0)

**Date:** 4 December 2026
**Scope:** everything since audit 3 (docs/22-code-audit-3.md, version 1.5.1): seven releases, 1.6.0 to 1.12.0. That's about 2,000 changed lines in 17 files:
- regions and species packs for the whole world;
- merging a species a pack added twice under another name;
- the region search and the welcome's suggestion from Windows;
- short searches in Chinese, Japanese and other scripts;
- year-first dates;
- the pack builder's GBIF SQL download, the checker and the workflows.

Then the app as a whole: speed, accessibility, libraries and the GitHub side.
**Status:** bugs A1–A3 and improvements B2–B5 **fixed in version 1.12.1**. B1 is left for later (see below). 835 tests pass (828 before).

**How it was done:**
- I read every changed line: app code, pack builder, checker and workflows.
- I proved each suspected bug with a real run on invented data ("confirmed" below), using throwaway tests built on the test suite's fake pack server.
- I measured installs, the species merge, region switching and search on a library holding 10 real published packs (Brazil, China, California, Papua New Guinea and six smaller ones: 293,718 species, 842,215 names).
- I ran the full test suite with warnings shown, the speed benchmark on the 20,000-sighting demo library and the accessibility audit over every page.
- I checked the libraries for newer versions, and GitHub for issues.

---

## 1. Bugs

| # | Severity | What goes wrong | Where | Confirmed |
|---|---|---|---|---|
| A1 | **Medium** | **Typing your region's name and pressing Enter doesn't choose it.** On the welcome, typing "Kenya" leaves Kenya as the only region shown, but nothing is chosen. Pressing Enter (or Continue) then says "Choose your region first: type its name, or pick it from the list.", which is what you just did. You have to click Kenya in the list as well. In Add a region, Enter does nothing, because Download and add stays greyed out until a region is clicked. This is the first screen everyone outside the UK sees. | `ui/regions.py` `RegionPicker`; `ui/dialogs.py` `_next` | ✅ run (welcome); by reading (Add a region) |
| A2 | Low | **The welcome can say another region is chosen after you've gone back to the UK.** With Windows set to Kenya, choosing "Somewhere else" says "Kenya is chosen, as Windows is set to it." Choosing "United Kingdom" again leaves that note showing. The same happens if you go back before the list has arrived. Only the UK list is installed, which is right; the note is wrong. | `ui/dialogs.py` `_show_picker`, `_suggest` | ✅ run |
| A3 | Cosmetic | **After a failed download, Add a region's messages stay red.** Once a download fails, later ordinary lines ("1 region. Choose one, then Download and add.", and a retry's progress) are shown in the error colour. This is older than 1.5.1, but since 1.10.0 the search also writes to that line, so it shows more often. | `ui/regions.py` `AddPackDialog._failed` | ✅ run |

## 2. Improvements

| # | Worth it? | What |
|---|---|---|
| B1 | Later | **One- and two-letter species searches get slower as packs are added.** The species picker searches when you pause typing, on the window's own thread. Typing "a" takes 51 ms with the UK list, 127 ms with the UK list and Brazil, and 217 ms with 10 big packs. Three letters or more stay at 1–4 ms. Short searches look for a word starting anywhere in every name, which reads all of them. Matching only the start of a name for one letter, or searching in the background, would keep it quick. |
| B2 | Yes | **Pressing Down in the region search** could move straight into the list, as it does in the species picker. Today it takes Tab and then an arrow. (Fixing A1 is the important part; this goes with it.) |
| B3 | Yes | **PySide6 6.12.0 → 6.12.1**, a bug-fix release of the Qt library Thicket is built on. It needs a full test run and a build. The dev tools ruff (0.17.6) and pytest (9.2.0) have small updates too. |
| B4 | Small | **The accessibility script doesn't open Add a region or the welcome's region page.** I checked their controls by hand: every one has a name a screen reader can say. Adding them to `scripts/audit_ui.py` would keep it that way. |
| B5 | Tidy-up | A comment in `services/species_packs.py` says the biggest pack is about 2 MB. Brazil's is 4.9 MB, still well under the 30 MB limit. |

## 3. Checked and fine

- **Tests and lint:** 828 tests pass, lint and formatting are clean, and the run shows no warnings.
- **Merging a species a pack added twice** (`taxa.link_renamed`, 1.6.1):
  - It moves everything that refers to the species: sightings (keeping an import's "not edited" mark), notes, names, region details, keys, name matches, the family tree and saved filters.
  - Nothing outside the database stores a species' id.
  - It takes about 1 s, even with 300,000 species.
  - It runs once at start-up, and again after restoring a backup from before 1.6.1.
- **Downloading a pack:**
  - The size and SHA-256 are checked, and every record is checked before anything is installed. If anything is wrong, nothing changes.
  - Updating a pack only adds. A species merged into a UK one stays linked after later updates.
- **Installs and region switching:**
  - Installs take 2–17 s each with 10 packs in one library (Brazil is the slowest).
  - Switching region takes about 1.2 s.
- **The list of packs:**
  - 1.6.1 and later skip regions they don't know.
  - 1.6.0's list and the US-only list never include a region those versions can't show.
  - If Add a region is closed while its list is still loading, nothing goes wrong: the window belongs to the Settings page.
- **The pack builder:**
  - **Areas:** each pack is the sum of its areas in the GBIF download. Russia is split at 60°E, US, Canadian and Australian states are split by GADM, and Jervis Bay goes into New South Wales.
  - **The lorikeet:** Australia's Rainbow Lorikeet split adds no second copy. GBIF holds that key as a synonym, and the published Queensland pack has it once, with no repeated keys.
  - **The l-for-I fix:** across every English name in GBIF's Backbone it changes about 36 names. Every one is a genuine scanning error: "lsland" → Island, "lguana" → Iguana, "lrrawaddy" → Irrawaddy, "lhering" → Ihering. It never changes a real word.
  - **Failures stop the run:** an empty download, a failed one or one that's too slow stops the build, and the download is asked for only once.
- **Workflows:**
  - Actions are pinned by SHA, and the packs workflow has only the permission it needs to publish a release.
  - The GBIF password reaches only the build step, and runs start only from a tag you push.
- **Dates:** year-first dates (2026/05/03, 2026.05.03, 2026年5月3日, 2026년 5월 3일) are read everywhere. Month-first territories read 05/03 as 3 May.
- **Search:**
  - Three letters or more: 1–4 ms with 842,000 names.
  - One or two Chinese or Japanese characters: about 50 ms.
  - "Isbjørn" finds Polar Bear.
- **Speed (20,000 sightings, 4,485 photos):** every target is met. Start-up takes 2.5 s (target 3 s). Saving a sighting takes 25–29 ms, search 35–41 ms and calendar views under 55 ms. The map's pins take 0.76 s and statistics 0.4 s. Backups take 2.6–6 s, and memory stays under 455 MB (limit 600 MB).
  - The first two runs, straight after the heavy tests, measured start-up at 5.8–6.7 s and the map at 6.1 s once. Timed stage by stage, start-up was 2.8 s, and two later runs gave 2.5 s and 0.76 s. The PC was busy, not Thicket.
- **Accessibility audit:** no high or medium findings on any page. The "review" notes (14) are wording, as accepted in earlier audits ("record", "location"). The "low" notes are all "Tab never reaches…": they come from walking the window with Tab, which depends on the window being in front, so their number changes between runs (58, 0, 16 and 16).
- **GitHub:** no issues or pull requests are open.

## 4. The fixes (version 1.12.1)

- **A1:** when the region search finds just one region, it's chosen (`RegionPicker`). Typing "Kenya" and pressing Enter goes on with Kenya on the welcome, and adds it in Add a region. A search that finds several chooses none, as before.
- **B2:** Down in the region search moves into the list, to the region chosen or the first one showing. Enter there goes on, as Continue does.
- **A2:** the welcome's note only talks about "Somewhere else" while it's chosen (`_update_note`). Going back to United Kingdom clears it, also before the list has arrived. Choosing "Somewhere else" again brings it back. Windows' suggestion ("Kenya is chosen…") goes once you pick another region yourself.
- **A3:** Add a region's status line is shown in the error colour only for a problem (`_say`).
- **B3:** PySide6 6.12.1 (with its parts, shiboken6 and the web engine), ruff 0.17.6 and pytest 9.2.0.
  - All tests pass, and the speed benchmark meets every target: start-up 2.8 s, map 0.70 s.
  - The packaged app builds and passes its smoke test: it opens, draws the map and closes cleanly.
- **B4:** `scripts/audit_ui.py` also opens Add a region and the welcome's region page, with a made-up list of packs, so it never goes online. Neither has a finding: the welcome has only the usual wording note ("record").
- **B5:** the comment gives Brazil's pack (about 5 MB) as the biggest.
- **B1, left for later:** I measured where the time goes, on a library holding the UK list, Brazil, China and California (741,523 names).
  - Reading every name takes 70–100 ms for "a", and ranking its 128,000 matches most of the rest.
  - Cheaper ways of matching word starts were slower in SQLite (`instr` with `lower`: 160–180 ms).
  - Using the existing name index for a one-letter search was slower for common letters (160 ms for "a"), and faster only for rare ones like "z".
  - The real fixes are bigger than a bug-fix release:
    - **A word index:** a new search table in every library, built when it's upgraded.
    - **Searching in the background:** this changes how the species picker answers Enter straight after typing.

New tests:
- `test_typing_a_regions_name_and_pressing_enter_goes_on_with_it`
- `test_a_search_that_finds_several_regions_chooses_none`
- `test_add_a_region_adds_the_region_typed_when_enter_is_pressed`
- `test_down_goes_from_the_search_into_the_list`
- `test_going_back_to_the_uk_takes_the_note_about_another_region_away`
- `test_going_back_to_the_uk_before_the_list_arrives`
- `test_after_a_failed_download_the_status_line_is_ordinary_again`

Each failed on 1.12.0's code, apart from the "several regions" one, which guards what already worked.
