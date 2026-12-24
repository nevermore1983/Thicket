# Rivers on the offline map: plan

**Date:** 24 December 2026. **Target:** Thicket 1.18.0.

**Your choices (24 Dec):** download all 12 files, try blue rivers, start step 1.

**Step 1 done (24 Dec):** results in section 9. **Your choice:** the main file and the biggest extras.

**Step 2 done (24 Dec):** built in; results in section 10.

**Step 3 done (24 Dec):** the words, the docs and the changelog: section 11. **Released as 1.18.0** the same day.

Since 1.15.0, Thicket has a plain map of the whole world built in (docs/33-offline-world-map-plan.md). It shows when online maps are off, when there's no internet, or when you choose **Plain map**. It draws land, large lakes, coasts and country borders.

Away from a coast or a border there's little to recognise. In the middle of France, Kansas or Congo, your pins sit on a blank page. Rivers are the best landmark to add: they reach inland, people know them, and wildlife follows them.

They were left out of docs/33 to keep that job small. This plan adds them.

---

## 1. What you get

- **The main rivers, everywhere the plain map shows:** the Map page and "Choose on map".
- **More of them as you zoom in:** only the great rivers on the world view, then smaller ones.
- **Drawn in a quiet blue,** light and dark, thinner than the pins and never over them.
- **Nothing to turn on.** It needs no internet and no change to your data.

What it won't be:
- **Not every river.** This map is made for countries and continents. Streams and most small rivers aren't in it.
- **Not exact close up.** A river can be drawn some way from its real course, as coasts are today. It shows roughly where you are, not which bank.
- **No river names.** Words on the map need font files and a new kind of layer (docs/33, section 8).

## 2. Where the rivers come from

**Natural Earth 5.1.2** again: the same source, version and licence (public domain) as the rest of the plain map.

| File | Used for | Size |
|---|---|---:|
| `ne_50m_rivers_lake_centerlines` | far out (levels 0–3) | 0.8 MB |
| `ne_10m_rivers_lake_centerlines` | closer in (levels 4–7) | 7.3 MB |
| `ne_10m_rivers_europe` | extra, smaller rivers in Europe | 2.5 MB |
| `ne_10m_rivers_north_america` | the same for North America | 8.7 MB |
| `ne_10m_rivers_australia` | the same for Australia | 0.9 MB |

The last three are optional (choice 1). They hold smaller rivers for three parts of the world, and nothing similar exists for the others. Until step 1 opens the files, I don't know how many rivers the main file has in Britain, or how much the extras add.

**The map's 7 existing files are needed again too** (22 MB). They weren't kept after the last build, and all the tiles are made together. So step 1 downloads 30 MB, or 42 MB with the extras. That's to this PC only. Nobody using Thicket downloads these files.

## 3. How it's built

The tile maker (`scripts/build_world_map.py`) already cuts, simplifies and writes lines. Rivers are one more kind of line, so most of the work is choosing what to show:

- **A new "river" layer** in each tile, beside land, lakes, coasts and borders.
- **Big rivers first.** Natural Earth ranks its rivers by importance. Each level shows them down to a certain rank, so the world view isn't a tangle. Step 1 finds the ranks by eye.
- **No lines across lakes.** Natural Earth joins the river going into a lake to the one coming out with a line through the middle. Those lines are left out, or hidden under the lake.
- **Rivers that dry up** are marked as such. I'd draw them like the others: a dry riverbed is still a landmark. Dashes already mean a disputed border.
- **Overlaps.** The extra files may repeat rivers the main file has. Step 1 checks, so no river is drawn twice.

**In `map.js`,** one new layer goes above the land and below lakes, coasts, borders and pins.

**The colour.** The plain map is all greys: white land, grey sea, grey coasts and borders. Rivers in grey would look like borders, most of all where a border follows a river, as along the Rhine or the Rio Grande. So rivers get a blue of their own, one for each theme.

**Nothing else changes:** how Thicket serves tiles, the online maps, your data file and backups.

## 4. Size and speed

| | Today | Limit for this plan |
|---|---:|---:|
| The tiles file | 6.0 MB | 8 MB |
| Installer | 154.7 MB | about 2 MB more |
| Map drawn, 20,000 sightings | 1.24 s (at 1.15.0) | 2 s |
| Memory after six views | 377 MB (at 1.15.0) | 600 MB |

My guess is 0.5 to 1.5 MB for the rivers, but it's only a guess. If they come out over the limit, the smallest ones go first.

The tiles file is kept in the repository, so each new version adds its full size to the project's history for good. I'd commit it once, when the look is settled, not after every try.

## 5. Checking it

**The rest of the map mustn't change.** Every tile's land, lakes, coasts and borders must be the same as in today's file. That one check shows the rebuild did nothing but add rivers.

**Tests:**
- known rivers are where they should be: the Thames, Nile, Amazon, Mississippi and Yangtze;
- big rivers show far out, and small ones only closer in;
- lines through lakes are left out;
- a river crossing a tile's edge carries on into the next tile;
- the map draws rivers in the theme's colour, under the pins, with no errors;
- the packaged app's smoke test still reads the tiles.

Each is checked by breaking the code on purpose and watching the test fail.

**Speed and memory:** the 20,000-sighting library again, before and after, on the same PC on the same day.

**By eye,** in light and dark: the world, Britain, France, the Rhine and the Rio Grande (borders along rivers), the Amazon, Egypt, and a lake with rivers in and out.

## 6. Steps

Each ends with your OK.

1. **Download and try.** Get the files, add rivers to the tile maker, and make trial tiles outside the repository. Report the size, and what the main file has with and without the extras. You'd see screenshots, and nothing in Thicket changes yet.
2. **Build it.** The final tiles, the map layer and its colours, the tests, and the speed and memory measurements.
3. **Words and release.** Four messages in Thicket, the features page and the privacy page say "coasts and borders", and would say "coasts, rivers and borders". Then docs/08, the changelog, and 1.18.0. It would also carry the Settings line fixed on 24 December (docs/36, section 15).

## 7. Your choices

1. **The extra rivers for Europe, North America and Australia?** I recommend downloading them for step 1 and deciding from the screenshots. They'd suit you if you record in Britain. Against them: those three parts of the world would show more rivers than Africa, Asia and South America.
2. **Blue rivers?** I recommend it, so they can't be taken for borders. The map would no longer be all grey.
3. **The download:** 42 MB from Natural Earth's GitHub repository, tag v5.1.2: the 7 files from docs/33 and the 5 above. Without the extras it's 9 files, 30 MB. The 7 are checked against the checksums already in the script. For the 5 new ones, I'd compare each with the fingerprint GitHub lists, then add its checksum to the script.

## 8. Not in this plan

- **River names,** and place names in general (docs/33, section 8).
- **Finer rivers than Natural Earth's.** OpenStreetMap has nearly all of them, but the data is far bigger and its licence asks more.
- **Bluer sea and lakes.** They stay grey. If blue rivers make that look odd, you'd see it in step 1's screenshots.

## 9. Step 1 results (24 Dec)

**The files.** All 12 match the fingerprints GitHub lists, and the 7 old ones also match the script's checksums. They're kept in `local_data/natural-earth-5.1.2/` this time, outside the repository.

**Nothing else on the map changes.** Built without rivers, the new script makes a file identical to today's, byte for byte. With rivers, no tile's land, lakes, coasts or borders differ.

**Three mixes:**

| | Tiles file | More than today |
|---|---:|---:|
| Today | 5.99 MB | |
| Main file only | 7.45 MB | 1.46 MB |
| **Main file and the biggest extras** | **7.83 MB** | **1.84 MB** |
| Main file and all the extras | 8.68 MB | 2.69 MB: over the limit of 8 MB |

"Biggest" means rank 10 of the extras' ranks 10 to 13.

**Britain and Ireland** are thin in Natural Earth whichever is chosen:
- the main file has the Thames, Severn, Trent, Shannon, Ness, Oich and the Caledonian Canal;
- the biggest extras add the Tay, Tweed, Swale (with the Yorkshire Ouse), Great Ouse, Blackwater, Annalee, Suir and more of the Shannon;
- all the extras add the Wye and the Barrow;
- none has the Tyne, Mersey, Clyde, Spey or Welsh Dee.

**What the screenshots changed:**
- **Rivers under borders.** Along the Rhine and the Rio Grande the border hid the river. Drawn wider than the border, the river shows on both sides of it.
- **Which rivers come first.** The extra files put their rivers ahead of bigger ones in the main file: the Tay showed before the Severn. Now all of the main file's rivers show by level 5.
- **Lines through lakes are kept, under the lake.** The lake hides them. Where a lake is too small to be drawn, the river carries on instead of breaking.
- **Repeats:** almost none. At most 2.5% of an extra file's length lies within about 3 km of a river in the main file.

**Not measured yet:** speed and memory, in step 2.

## 10. Step 2 results (24 Dec)

**What was built:**
- **The tiles file** is 7.83 MB (it was 5.99 MB). Its land, lakes, coasts and borders are the same as before in all 11,373 tiles.
- **`scripts/build_world_map.py`** has a "river" layer. `river_level` decides which level first shows a river, and leaves out ranks past 10.
- **`map.js`** draws rivers over the land and under lakes, coasts, borders and pins. They're wider than a border, and get wider as you zoom in.
- **A new theme colour, `river`:** `#a3cbe3` in light and `#3f6b8a` in dark.
- **The third-party notices** mention rivers.

**Speed and memory** (the made-up library of 20,000 sightings, the middle of three runs each, taken in turn):

| | Pins shown | Map drawn | Memory | Each of six views | Memory after them |
|---|---:|---:|---:|---:|---:|
| Before | 0.77 s | 1.06 s | 302 MB | 0.32-0.34 s | 345 MB |
| With rivers | 0.63 s | 0.92 s | 293 MB | 0.33-0.34 s | 337 MB |

So rivers cost nothing you'd notice. They don't make the map faster, either: the "before" runs unpacked the old files first, which probably explains the difference.

**Tests** (18 new, 1,065 in all):
- made-up rivers show from their own level, carry on across tile edges, and are left out when too small;
- in the real file, rivers pass within 10 km of eight towns that stand on them, from Luxor to Perth, and only from the right level. (Measured, it's within 2 km.) The Wye, too small to include, isn't there;
- the map draws rivers in the right order, and recolours them with the theme.

Eleven deliberate breaks were each caught.

**The packaged app** built and passed its smoke test, with the new tiles file inside.

## 11. Step 3: words and release (24 Dec)

- **In Thicket,** the five messages that said "a plain map of coasts and borders" now say "coasts, rivers and borders": two on the Map page, two in "Choose on map", and one in Settings.
- **The website's** features and privacy pages say the same. They go live with the release, not before.
- **docs/03 and docs/08** mention the rivers, and the tiles file's new size.
- **The changelog** has 1.18.0: the rivers, which British ones are missing and why, and the Settings line from docs/36.
