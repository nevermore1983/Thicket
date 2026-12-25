# The dashboard in small windows: plan

**Date:** 25 December 2026. **Target:** Thicket 1.20.1.

**Your choices (25 Dec):** "Needs attention" first when the cards are in one column, and the sidebar shrinks under 1,190 px.

**Step 1 done (25 Dec):** results in section 6. **Step 2 done (25 Dec):** results in section 7. **Released as 1.20.1 (25 Dec).**

Two things:

1. **No page should scroll sideways.** The dashboard does in many windows, and Statistics and Settings do in a few.
2. **New dashboard pictures for the website,** showing "On this day".

The data file's structure doesn't change, so there's no "Updating your data" step. Nothing is downloaded.

---

## 1. What's wrong

I tried every page in windows from 1,024 px (the smallest) to 1,700 px wide, with two made-up libraries. These are the windows where a page scrolls sideways:

| Page | Side panel open | Side panel closed |
|---|---|---|
| Dashboard | under about 1,470 px, or 1,580 px in the bigger library | under about 1,030 px, or 1,140 px in the bigger library |
| Statistics, Settings | about 1,110 to 1,180 px | never |
| All the others | never | never |

**Why the dashboard does it:**

- **The cards never rearrange.** The four totals are always side by side, and the cards below them always in two columns. Together they need 800 to 910 px. In the smallest window with the panel open, there are 512.
- **Long text pushes a card wider.** A long species or place name does it, and so does "On the same drive as your data. Choose another drive in Settings." That's why it's worse in a bigger library.

**Why Statistics and Settings do it:** they need about 505 px. Since 1.19.2 the sidebar shrinks to icons in windows under 1,108 px, to make room for the panel. Just above that, the sidebar is still full size and these pages get only 440 px. I set that number too low.

## 2. The fix

### 2.1 The dashboard

- **The totals** go two by two when four don't fit.
- **The cards below** go into one column when two don't fit.
- **Long names** end in "…", with the whole name in the tooltip, as "On this day" does already.
- **Advice and instructions wrap** onto a second line. They're never cut, as you need to read all of them.
- **Wide windows** look as they do now, or very nearly. I'll show you before and after at 1,280 px.

### 2.2 The sidebar

It shrinks to icons in windows under 1,190 px instead of 1,108, still only while the side panel is open. Every page then gets at least 510 px, which is enough for all of them.

## 3. The website's pictures

The home page's dashboard pictures (light and dark) date from October, and so does the picture shown when someone shares a link to the site.

- **The new ones** use the same made-up library, and pretend it's the same day in October. Taken now, the demo's year would stop in October, and in January the "so far" card would be empty.
- **"On this day" takes the place of "Recent sightings"** in the picture, as only the top of the page fits. The descriptions for screen readers, on all five pages, change to match.
- **The other pictures** (adding a sighting, calendar, map, statistics, species, import) are from October too. I'll compare them with today's app and tell you if any are out of date.

---

## 4. Steps

1. **The dashboard and the sidebar,** with tests:
   - No page scrolls sideways at any width from 1,024 to 1,700 px, with the panel open and closed, and with very long names.
   - Rearranging doesn't lose your place on the page, or what you had selected with the keyboard.
   - Screenshots, before and after, for you to look at.
2. **The pictures,** for you to look at before they go on the website.
3. **Publish 1.20.1,** with your OK. The new pictures go live with it.

## 5. Your choices

1. **The order in one column:** "Needs attention" first, then "Recent sightings" (recommended, as it's short and may need you to do something)? Or "Recent sightings" first, as in wide windows? Recent sightings has eight rows, so "Needs attention" would be a long way down.
2. **The sidebar:** happy for it to shrink to icons a little sooner, under 1,190 px, while the panel is open?

## 6. Step 1: the dashboard and the sidebar (25 Dec)

- **No page scrolls sideways** in windows from 1,024 to 1,700 px, with the panel open or closed. I checked both made-up libraries again, and a test does it with very long species and place names.
- **As planned:** the totals go two by two, the cards go into one column with "Needs attention" first, names end in "…" and advice wraps. The Tab key follows the order on screen.
- **The year's squares shrink too.** Once the page stopped scrolling, the smallest window cut off everything after October. Now the squares get as small as they need to, so the whole year shows, and each can still be clicked.
- **Wide windows:** the totals, the year and "On this day" are the same. The two columns below have steadier widths. Before, a long sentence could stretch the right-hand one, so it changed from library to library.

**Checks:** 1,148 tests pass, 7 of them new. I broke the code in 10 ways, and the tests caught 8 at first. Both misses were weak tests: one library had no long species name, and one test looked before the page had finished rearranging. All 10 are caught now.

**Noticed, not changed:** in the species panel, long dates in large type ("26 Sep 2026") make it up to 18 px too wide, which hides its right-hand margin. Nothing that can be read is lost.

## 7. Step 2: the website's pictures (25 Dec)

- **Retaken:** the dashboard (light and dark) and the picture shown when someone shares a link. All use made-up sightings and the same day as before, Sunday 18 October 2026.
- **Add sighting retaken too:** its list now ends with "Add “gold” as your own species…", which the old picture didn't show.
- **`scripts/screenshot.py --today 2026-10-18`** is a new option that pretends it's that day. Without it, the demo's year would stop in October while the date said December.
- **The descriptions** of the dashboard picture, for people who can't see it, now mention "on this day" instead of recent sightings. There were six, on five pages.
- **Left as they were:** the calendar and statistics pictures look the same as today's app. The species, map and iNaturalist ones differ only in a tick box or the width of a menu.

**Checks:** all 477 unit tests pass, including the website's. I looked at the home page in light and the features page in dark.

## 8. Step 3: 1.20.1 prepared (25 Dec)

- The changelog and the version number. The website's new pictures go live with it.
- All 1,148 tests pass, and the packaged app passes its self-test.
- Still to come, on GitHub before it publishes: all the tests again, and the install, upgrade and uninstall checks.
