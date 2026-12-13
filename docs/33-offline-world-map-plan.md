# Offline world map: plan

**Date:** 13 December 2026. **Target:** Thicket 1.15.0.

When online maps are off (Settings › Online features), when there's no internet, or when you choose **Plain outline**, the map draws its own background: one small file, `ui/web/assets/uk-outline.geojson`. It was drawn by hand in Phase 8, when Thicket was for the UK only: Great Britain in 159 points, Ireland in 37, and 7 islands as rough shapes of 4–6 points.

Thicket now has 319 regions around the world, and that outline shows none of them except the UK and Ireland:
- **Someone in Kenya, Japan or Fiji sees their pins on empty blue.** The map still opens on their region, but there's nothing there to recognise.
- **"Choose on map" is guesswork for them:** there's no coast to aim at.
- **Even in the UK it's rough.** Shetland, the Isles of Scilly and the Channel Islands aren't there at all, and Jersey and Guernsey are Thicket regions of their own.

This plan replaces the outline with a map of the whole world, kept inside Thicket so it needs no internet.

**Your choices (13 Dec):**
1. **Detail: both levels.** The lighter map for the world and continents, the finer one closer in (section 7).
2. **Borders: yes, with disputed ones dashed** (section 4).
3. **Rivers: not now** (section 8).
4. **Download: approved,** the 7 files in section 2 from Natural Earth's GitHub repository, tag v5.1.2.
5. **After step 1: a tiled map (option B).** The finer map, loaded as one file, used far too much memory. Section 7 explains the tiled map instead.

---

## 1. What you get

- **Offline, the map shows the world's land, its large lakes and country borders,** in the theme's colours, light and dark. It's the same plain look as today, everywhere.
- **More detail as you zoom in.** At continent or country scale a lighter map draws quickly. Closer in, a finer one takes over: good enough for a county or a large reserve. It's still no street map: no roads, towns or names. The online map keeps those.
- **Everywhere the plain background is used today:** the Map page and "Choose on map", when online maps are off, when the internet is down, or when **Plain outline** is chosen.
- **The map's corner credits the source,** "Made with Natural Earth", in place of today's "Outline approximate".
- **Size:** Natural Earth's files are 22 MB before trimming (section 2). As map tiles, measured in step 2a: 6.0 MB more in the app and about 4.6 MB more to download (section 7).

## 2. Where the map comes from

**Natural Earth**, version 5.1.2 (May 2022, the latest). It's the usual source for world maps at this scale, made by cartographers and kept up to date by volunteers. Its licence begins "Everything here is public domain": no permission is needed and credit is optional. Thicket credits it anyway, on the map and in the third-party notices.

The files, as GeoJSON from Natural Earth's own GitHub repository (tag v5.1.2):

| What | Lighter map (1:50 million) | Finer map (1:10 million) |
|---|---:|---:|
| Land | 1.6 MB | 10.2 MB |
| Small islands (not in the finer land file) | n/a | 1.3 MB |
| Lakes | 0.9 MB | 5.0 MB |
| Country borders | 0.8 MB | 2.3 MB |
| **Total** | **3.3 MB** | **18.8 MB** |

A new script, `scripts/build_world_map.py`, downloads each file from that tag and stops unless its SHA-256 checksum matches the one written in the script. It then trims them:
- it keeps the shapes, and only the details Thicket uses (whether a border is disputed);
- it rounds positions to 0.001° (about 100 m), finer than the data itself;
- it writes the results to `ui/web/assets/world/`.

The trimmed files are committed to the repository, as the UK outline is now. So building Thicket never needs the internet, and the files only change if someone runs the script again.

**Not chosen:**
- **OpenStreetMap's coastlines.** They're far more detailed, but over 700 MB for the world, and their licence asks more of us (attribution and share-alike).
- **An offline "map pack" of tiles.** This was the original idea in the specification (and docs/08). It needs a Go tool, its own style and font files, and is far bigger for the whole world. The online map's tile cache (up to 300 MB) already helps where you've looked before.

## 3. Two levels of detail, and keeping the map fast

**Replaced by section 7.** Step 1 measured this approach: the finer map took Thicket to 941 MB. What follows is the original plan, kept for the record.

MapLibre, which draws the map, reads a GeoJSON file in full before it draws any of it. The lighter files are small. The finer ones, 19 MB before trimming, could slow the map's first load (0.7 s today with 20,000 pins; the target is 2 s) and add to memory (the target is 600 MB, Thicket and its map engine together). So:

- **The lighter map loads with the page,** as the UK outline does now.
- **The finer map loads only when you first zoom in** past about level 5, roughly a large country filling the screen. Step 1 finds the level where the switch looks right. Many people who look at the map zoomed out never load it.
- **If the finer map still costs too much,** the fall-back is the lighter map alone: much better than today's outline, though rough close up. A tiled format, which loads only the part on screen, is the bigger fix for later (section 7).

Step 1 measures before anything is built: first load, memory, and the pause when the finer map first appears.

## 4. Borders

Natural Earth draws borders as they are on the ground. It marks some as disputed or undefined (Kashmir, Western Sahara and others). Two possible approaches:
- **Draw borders, with the disputed ones dashed,** as many maps do. This helps you find your way offline, and Thicket's regions are themselves countries and territories.
- **No borders:** only land, lakes and coast. That's neutral, but harder to find your way.

## 5. Checking it

**Tests:**
- **Every one of the 319 regions shows land when the map opens on it.** This covers the start view, from Kenya at level 5.8 to Nauru at 12.4 (an island 6 km across), so no region opens on empty sea.
- **Known land is land and known sea is sea.** Points inland on each continent, the middle of the North Sea, and (if lakes are kept) the middle of Lake Victoria.
- **The script:** checksums are enforced, and trimming keeps every shape and rounds as stated (on small made-up files).
- **The map page:** the plain background loads the world files, the finer map arrives after zooming in, and the page reports no JavaScript errors.
- **Speed and memory:** the benchmark keeps the map's first load within 2 s with 20,000 pins, and memory within 600 MB.
- **The packaged app:** its smoke test still draws the map.

As before, each check is confirmed by breaking the code on purpose and watching the test fail.

**By eye:** screenshots in light and dark of the world, Kenya, Fiji (which crosses the 180° line), and a UK reserve close up, all offline.

## 6. Steps and your choices

Each step ends with tests passing and your OK.

1. **Download and measure.** With your OK, download the files in section 2 (and the rivers, if chosen). Write the script, make the trimmed files, and measure: size, first load, memory, and the zoom-in pause. Then report the numbers, with screenshots.
2. **Build it.** The map's plain style with both levels, a border colour in both themes, the credit, the notices, the tests, and remove `uk-outline.geojson`.
3. **Words and release.** docs/08, the help page's Map section, the features page and the changelog, then 1.15.0.

**Step 1 done (13 December).** The 7 files were downloaded, and each matched the fingerprint GitHub lists for it; their SHA-256 checksums are now in `scripts/build_world_map.py`. Trimmed:
- **lighter map:** 2.1 MB, 113,000 points;
- **finer map:** 13.9 MB, 809,000 points.

Rounding to 100 m removed few points: Natural Earth's are mostly further apart than that. Compressed, both add about 2.2 MB to the download.

Natural Earth cuts land that crosses the 180° line, and Antarctica along the South Pole. An outline drawn round each piece would show those cuts as straight lines through Fiji, the far east of Russia and Antarctica. So the script keeps those pieces' coasts as separate lines, without the cuts, and the map doesn't outline the pieces themselves.

Measured on the stress library (20,000 sightings, the map at 1360 × 860, offline):

| Offline map | View | Fully drawn | Memory (Thicket + map engine) |
|---|---|---:|---:|
| Today's UK outline | world | 1.18 s | 333 MB |
| Lighter map only | world | 1.18 s | 446 MB |
| Lighter map only | UK (zoom 7) | 1.42 s | 431 MB |
| With the finer map | UK (zoom 7) | 3.21 s | **941 MB** |
| Finer map thinned to 500 m | UK (zoom 7) | 2.09 s | **770 MB** |

The UK view at zoom 7 is what you see on a first visit: Thicket fits the map to all your sightings. So nearly everyone would load the finer map at once.

- **The finer map as one file is far over the 600 MB limit.** MapLibre keeps several copies of every point of a GeoJSON file, one per zoom band it prepares, and the finer file has 809,000 points. Thinning it to 500 m still leaves 414,000 points, and the result is still over.
- **The lighter map alone costs no time and about 110 MB.** But 7 of the 319 regions would open on empty blue, because their land is too small for it: Monaco (the lighter map's nearest coast point is 6.6 km from it), Saint Barthélemy, Cocos (Keeling) Islands, Norfolk Island, Pitcairn, Tokelau and the US Minor Outlying Islands. With the finer map, every region shows land.
- **Close up, even the finer map is only a rough shape.** Jersey at its start view (zoom 11.2) is a polygon of 47 points (9 in the lighter map). Natural Earth is made for whole countries and continents.

**The way on (your choice):**
- **A. Lighter map, plus the smallest islands from the finer one.** Simple, and quick to finish. But Monaco would still open on empty blue, since it's no island, and close up it's rough.
- **B. A tiled map from the finer data.** The map is cut into small squares (vector tiles) at each zoom level, stored in one file inside Thicket, and MapLibre loads only the squares on screen. Memory stays low whatever the detail, and every region shows land. My own script would make the squares, with no new tools to download. Thicket would serve them from a small SQLite file, as it already serves the map page. It's a bigger job: about as much again as steps 2 and 3 together.

The questions asked (answers at the top):
1. **Detail:** both levels, the finer one loaded when you zoom in, or the lighter map only (smaller and simpler, rough close up)?
2. **Borders:** draw country borders, with disputed ones dashed, or no borders?
3. **Rivers:** not now, or the main rivers too? They help to find your way. They're 0.8 MB at the lighter level and 7.3 MB at the finer one, before trimming.
4. **Download:** may I download the files from Natural Earth's GitHub repository, tag v5.1.2? The 7 files in section 2 come to 22 MB, or 9 files and 30 MB with rivers.

## 7. The tiled map (your choice B)

### What changes

- **One file of map tiles replaces the two map files.** It's `ui/web/assets/world/world.mbtiles`, made by `scripts/build_world_map.py`.
- **Both levels of detail stay:**
  - zoom levels 0–3 (the world down to a continent) use the lighter map, which Natural Earth's cartographers drew for that scale;
  - levels 4–7 (a large country down to a county) use the finer map;
  - closer in, MapLibre enlarges the level-7 tiles, because Natural Earth has no more detail to give.
- **MapLibre loads only the tiles on screen,** a handful at a time. So memory shouldn't depend on how detailed the map is.
- **Every region shows land at its start view,** Monaco and the six small island regions included.
- **The map page gets simpler.** There's no switching between files as you zoom: one tiled source, with the same layers as now.

### How map tiles work

At zoom level *z*, the world is a grid of 2^z × 2^z squares:
- 1 square at level 0;
- 4 at level 1;
- 16,384 at level 7.

Each tile holds only the shapes inside its square:
- **cut** at the square's edges;
- **simplified** to what can be seen at that zoom: a bend smaller than a pixel is left out;
- **written** as a *vector tile*, the format MapLibre reads natively. The online map is made of the same kind of tiles.

A tile of open sea holds nothing, so it isn't stored at all.

### The tile maker

`scripts/build_world_map.py` grows from step 1's version. It's plain Python with no new libraries, so there's nothing new to download.

1. **Read and trim** Natural Earth's files, as in step 1.
2. **Split into quarters, level by level.** Each shape starts in the one level-0 tile and is cut into the four quarters below, then those into theirs, down to level 7. Each point is handled once per level. Cutting the 81,000-point outline of Eurasia separately for each of its thousands of level-7 tiles would be far too slow. This is how MapLibre's own GeoJSON code works, too.
3. **Simplify per level.** Each point is ranked once by how far it bends the line (Douglas–Peucker). Each level keeps the points that matter at its scale.
4. **Coasts as separate lines.** A tile's land is a shape cut at the tile's edges. If the map outlined it, every tile edge would show as a line. So the land is only filled, and the coasts and lake shores come as lines of their own. The 180° and South Pole cuts from step 1 are left out of them.
5. **Encode each tile.** A vector tile is a small binary message (Protocol Buffers). Writing one by hand takes about 100 lines:
   - numbers are written in a compact variable-length form;
   - each point is stored as a step from the one before;
   - an outer ring runs clockwise and a hole the other way, which is how MapLibre tells them apart.
6. **Store the tiles in one SQLite file,** in the standard MBTiles layout. Map tools such as QGIS can open it, so it's easy to inspect.

### Serving and drawing

- **Thicket's own `wildlife://` address handler gets one more route,** `world/{z}/{x}/{y}.pbf`. It reads the tile from the MBTiles file, read-only. A tile that isn't there is open sea, so the handler sends an empty tile.
- **In `map.js`,** the plain style has one vector source, credited "Made with Natural Earth", and these layers:
  - land;
  - lakes;
  - coasts;
  - borders, with disputed ones dashed.

  The colours follow the theme as now.

### Size and the repository

I estimated the tiles file at 5–10 MB, compressing to about 2–3 MB in the installer. Step 2a measured 6.0 MB, and about 4.6 MB in the installer: the tiles are already gzipped, so the installer can't compress them much more. Unzipped tiles would save 0.9 MB of download, but the file would grow to about 9.5 MB, so they stay gzipped, as the MBTiles standard has them.

The file is committed to the repository, as the UK species list is (3.2 MB). So building Thicket needs neither the internet nor the tile maker. It only changes if Natural Earth publishes a new version and someone runs the script again. The GeoJSON files from step 1 aren't committed.

### Checking it

Each check is confirmed by breaking the code on purpose and watching it fail.

- **Tiles read back correctly.** The tests have their own small tile reader. A tile written from made-up shapes reads back the same: points, kinds, which borders are disputed, and the rings' direction.
- **Cutting:**
  - a shape across a tile edge is cut at the edge, with a small overlap so neighbouring tiles meet without a seam;
  - a line is split where it leaves the tile;
  - the 180° cuts never become coast.
- **Every one of the 319 regions shows land when the map opens on it.** This is read from the real tiles file, not from Natural Earth's data.
- **The handler:**
  - it serves a tile;
  - it sends an empty tile for open sea;
  - it refuses anything outside the map's own files.
- **The map page:** the offline map tests draw from the tiles with no JavaScript errors.
- **Speed and memory:** within the targets, which are 2 s for 20,000 pins and 600 MB. I expect it to be close to the lighter map's 446 MB.
- **The packaged app:** its smoke test checks that it can serve a tile, so a release missing the tiles file fails its build.
- **By eye:** in light and dark, at the world, Kenya, Fiji (which crosses 180°), Antarctica, Monaco and Jersey, and across tile edges.

### Risks

- **Speed of the tile maker in plain Python.** The finer map has about 1.3 million points once coasts are separate lines, each handled at 4 levels, and the lighter map about 0.2 million at the other 4. I expect a few minutes; it runs only when Natural Earth changes. If it's much slower, I'd stop the finer tiles at level 6.
- **Lines where tiles meet.** The overlap and the separate coast lines are the usual cure; the screenshots across tile edges check it.

### Steps (replacing steps 2 and 3 in section 6)

1. **2a. The tile maker.** Cutting, simplifying, encoding, and the MBTiles file, with their tests and the every-region test. Measure the file size and how long it takes.
2. **2b. Serving and drawing.** The handler route, `map.js`, colours in both themes, the credit and third-party notices, and the smoke test. Measure speed and memory, and take the screenshots.
3. **3. Words and release.** docs/03 and docs/08, the help and features pages, the changelog, then 1.15.0.

Each ends with the tests passing and your OK.

### Step 2a done (13 December)

- **The file:** `world.mbtiles` is 6.0 MB, with 11,375 tiles (8,061 of them at level 7) holding 4.9 MB of gzipped tile data. It took 10 seconds to make, using at most 230 MB of memory. Building it twice gives the identical file.
- **Tests** (12 new, all with made-up shapes or files except where they read the tiles file):
  - every tile is read back with the tests' own reader, written from the specification;
  - outlines and holes are turned the specification's way;
  - shapes are cut at tile edges, with the overlap;
  - a line comes back as two pieces where it leaves a tile and returns;
  - the 180° and South Pole cuts never become coast, and land beside the 180° line carries on into the next tile's overlap;
  - small bends and tiny islands are left out far out, and level 7 keeps every point;
  - the MBTiles file: its rows count from the bottom, and levels 0–3 come from the lighter map and 4–7 from the finer one;
  - a file that isn't Natural Earth's is refused;
  - from the real file: every level has tiles, and **every one of the 319 regions shows land** in a 700 × 440 view, a little smaller than the map in Thicket's smallest window.

  Each test was checked by breaking the code it tests and watching it fail.
- **A bug the pictures found.** At level 2, Antarctica had large white wedges. The lighter map's Antarctica has a row of points along the South Pole cut, 1.40625° apart. One lay exactly on a tile's overlap edge, where the cut shape turns. Simplifying dropped it, since it was on a straight line. Now a point exactly on a cut is always kept, like the points cutting makes, and a test repeats the case with made-up land.
- **Two regions' start views changed.** The US Virgin Islands (zoom 9.6) and São Tomé and Príncipe (zoom 8.4) opened on the sea between their islands in a small window. They now start at zooms 8.6 and 7.6, which show all their main islands.

### Step 2b done (13 December)

- **Serving.** The map page asks for `wildlife://app/world/2/1/3.pbf` (level, column, row), and `ui/web/world.py` reads that tile from `world.mbtiles`:
  - the file is opened read-only, once, and shared by every request;
  - the file's rows count from the bottom, so the row is turned over;
  - open sea is an empty tile;
  - a level deeper than 7, or a column or row off the map, is refused. MapLibre enlarges level 7 itself.
- **Drawing.** The plain map has five layers from the tiles: land, lakes, coasts, borders, and disputed borders drawn dashed. Their colours come from the theme, so they change with light and dark. Its credit reads "Made with Natural Earth". The UK outline file is gone.
- **Words.** The basemap choice "Plain outline" is now "Plain map". The banners and the setting's help say "a plain map of coasts and borders" instead of "a rough outline of Britain".
- **Third-party notices** list "Natural Earth (the offline world map) 5.1.2". It's public domain, and the version is read from the tiles file itself.
- **The packaged app's smoke test** reads the tile of the whole world. A build without the tiles file fails. A local build passed it, with the 6.0 MB file bundled.
- **Speed and memory** (the made-up library of 20,000 sightings, a 1360 × 860 window, opening at zoom 7 over the UK, then six views: Kenya, Fiji, Antarctica, Monaco, Jersey, the world):

  | | Pins shown | Map drawn | Memory | Each view | Memory after the views |
  |---|---:|---:|---:|---:|---:|
  | UK outline (1.14.1) | 0.89 s | 1.31 s | 352 MB | about 0.33 s | 362 MB |
  | World tiles | 0.81 s | 1.24 s | 346 MB | 0.32–0.35 s | 377 MB |

  Well within the targets of 2 s and 600 MB, and lighter than the 446 MB I expected. The dark theme was the same (1.07 s, 358 MB). There were no errors.
- **A bug the measuring found** (also in 1.14.1). Jumping from zoom 7 to the whole world left a cluster showing "53" where it held 19,381 sightings, until something moved the map again. Here's why:
  - While the map moves, MapLibre keeps the old tiles for a moment so their badges can fade out. It hides a new badge drawn in the same place.
  - It lets the old tiles go only *after* drawing a frame. If nothing else has changed, it then stops drawing, so the screen keeps a frame with the old badge.
  - Now `map.js` asks for one more frame when the map settles after a move. A test checks that the frame comes, and that drawing then stops.
- **Tests.** There are new tests for:
  - the handler and the tile reading, with a made-up file;
  - the whole-world tile in the real file;
  - which addresses count as tiles;
  - the map drawing land, coasts and borders, with its credit;
  - the page fetching a tile, open sea, and a refused level;
  - the land colour in both themes;
  - the smoke test, with and without the tiles file;
  - the notices.

  Six deliberate breaks were each caught:
  - a wrong tile address in `map.js`;
  - no tile route;
  - rows not turned over;
  - sea refused instead of empty;
  - a smoke test that reads nothing;
  - no frame after settling.
- **Two things Qt does that the tests had to allow for:**
  - when the handler refuses an address, the page sees status 404, but reading the refusal's body never finishes;
  - a JavaScript list of words comes back to Python as an empty text.

### Step 3: words and release (13 December)

- **docs/03** describes the tiles, their handler and Natural Earth among the dependencies. It no longer lists the UK map pack that was never made, or the old `wildlife-tiles://` handler.
- **docs/08** notes the change beside the old outline.
- **docs/18** marks C2, the audit's "offline map is UK-only", fixed.
- **The website:**
  - the features page says the offline map shows the world's coasts and borders;
  - the help page has no Map section, so it needed nothing;
  - the privacy page said "a plain background", and now says what that is.
- **The changelog** has 1.15.0, including the badge fix. Its web page is rebuilt from it.

## 8. Not in this plan

- **Rivers** (your choice 3). Natural Earth has them, so adding them later is easy.
- **Place names offline.** Labels need font files and a label layer; the online map has them.
- **Roads, towns, hills.** Natural Earth's scale is too coarse for them, and they'd make the files much bigger.
- **State and province borders** (US states, Canadian provinces and the like): 21 MB at the finer level before trimming.
- **Finer map data than Natural Earth's** (OpenStreetMap's coasts, for close-up views). The tiled map could carry it, but the data is far bigger and its licence asks more (section 2).
