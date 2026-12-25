# "On this day" and the Map buttons: plan

**Date:** 25 December 2026. **Target:** Thicket 1.20.0.

**Your choices (25 Dec):** look up to 3 days either side when the date has nothing (option A). The card goes below "Your 2026 so far".

**Step 1 done (25 Dec):** results in section 5.

**Step 2 prepared (25 Dec):** 1.20.0 is ready to publish (section 6).

Two things:

1. **On this day:** a card on the dashboard with what you saw on today's date in earlier years.
2. **The Map page's buttons,** which are squeezed until you can't read them when there isn't much room.

The data file's structure doesn't change, so there's no "Updating your data" step. Nothing is downloaded.

---

## 1. On this day

### 1.1 What you'd see

A card on the dashboard, below "Your 2026 so far", with one row for each earlier year:

> **On this day**
>
> **2025** · 1 year ago
> 12 sightings, 8 species: Kingfisher ★, Robin, Wren and 5 more · Minsmere
>
> **2022** · 4 years ago
> 1 sighting: Red Fox · Garden

- **Clicking a row** opens that day in the calendar, which already shows a day's sightings, outings and map.
- **A picture:** one of that day's photos if there is one, otherwise the category's icon.
- **Lifers** (★) are named first, as they're the ones you'd most like to be reminded of.
- **Newest year first,** five rows at most, then a "Show all" link.

One row per year, not per sighting, because a busy day adds up: the 20,000-sighting demo libraries have 16 to 59 sightings on 17 May alone.

### 1.2 Days with nothing

How often would today's date have anything? I counted on the demo libraries (made-up sightings):

| Library | Days of the year with something on that date | Within 3 days either side |
|---|---|---|
| 1,500 sightings over 3 years | 110 of 365 | 337 of 365 |
| 20,000 sightings over 10 years | 363 to 365 | 365 |

So in a small library, the exact date alone would be empty two days out of three.

- **Option A (recommended):** when the exact date has nothing, look up to 3 days either side. The card is then headed "Around this day", and each row gives its date ("23 Dec 2025").
- **Option B:** the exact date only.

Either way, the card is hidden when there's nothing to show, so new users don't see an empty box.

### 1.3 Details

- **29 February:** in ordinary years, its sightings are shown on 28 February.
- **Around New Year:** "a year ago" is counted back from today, so on 1 January the card can show 30 December of the year before last. Sightings from the last few days never count as "earlier years".
- **At midnight** the card changes to the new day by itself, as the rest of the dashboard does.
- **Speed:** finding the day's sightings took under 1 ms in a library of 20,000.

## 2. The Map page's buttons

### 2.1 What's wrong

I said this happened in the smallest window. It's worse than that. I measured where the words start to be cut:

| Map showing | Side panel open | Side panel closed |
|---|---|---|
| Pins, Grid squares | windows under about 1,270 px | never |
| Heat | windows under about 1,500 px | windows under about 1,060 px |

Heat is worst because it has an extra box ("Weight: sightings"). With Heat chosen in the smallest window and the panel open, the "Pins", "Heat" and "Grid squares" buttons are blank.

**Why:** the buttons are in one row that can't wrap. It needs 549 px (775 px in Heat), and the smallest window with the panel open has 468 px.

### 2.2 The fix

Let the row wrap onto a second line when it's too narrow, as words do. Thicket already has a layout that does this, used for chips. Every button keeps its full words, and the map is about 45 px shorter while there are two lines. Where everything fits on one line, nothing changes.

The row below (the filters, and "… sightings on the map") gets the same check, with the filters switched on and long place names.

---

## 3. Steps

1. **Build both,** with tests:
   - On this day: the exact date, nearby dates, 29 February, New Year, deleted sightings, a library with nothing to show, and midnight.
   - The Map page: no button cut short at any width from 1,024 to 1,500 px, in all three modes, with the panel open and closed.
   - Screenshots of both, light and dark, for you to look at.
2. **Publish 1.20.0,** with your OK: the changelog, the help page and the website's features page, then the release.

## 4. Your choices

1. **Days with nothing:** A, look up to 3 days either side (recommended), or B, the exact date only?
2. **Where the card goes:** below "Your 2026 so far" (recommended), or at the bottom of the dashboard?

## 5. Step 1: built (25 Dec)

**On this day**

- As planned. Each row also says when the day covered more than one place: "Epping Forest and 1 other place".
- When it shows nearby days, a line says why: "Nothing on 16 October in earlier years, so here are the closest days." Each year gets one row, its closest day.
- Long rows end in "…" in a narrow window, with the whole text in the tooltip.
- "Show all 8 years" adds the older rows where they are, without the page jumping to the top.
- Working it all out takes about 2 ms (4 ms at most) in a library of 20,000 sightings.

**The buttons**

- The Map page's buttons wrap, and none is cut short from 1,024 to 1,500 px, in all three modes, with the panel open and closed.
- **The filters had the same problem on Sightings, Calendar and Photos.** All the pages share one filter bar, so making it wrap fixed them all.
- "Weight: individuals counted" is now "Weight: individuals", so Heat needs two lines in the smallest window, not three. The tooltip still has the full wording.
- At 1,360 px with the panel closed, all five pages with filters look exactly as before, compared pixel by pixel.

**Checks:** 1,141 tests pass, 21 of them new. I broke the code in 10 ways to see if the tests noticed. They caught 6 at first. Two of the misses were cases I hadn't tested, and one was a weak test: with wrapping switched off, the buttons overlapped and nothing failed. Those three are caught now. The last change gives the same results either way, so there was nothing to catch.

**Noticed, not changed:** in the smallest window with the side panel open, the dashboard has to be scrolled sideways (913 px of content in 512 px of room). It did that before too: the four totals and the three columns of cards don't rearrange.

## 6. Step 2: 1.20.0 prepared (25 Dec)

- The changelog, the website's help page ("On this day") and features page, and the version number.
- All 1,141 tests pass, and the packaged app passes its self-test.
- The website's dashboard pictures are the old ones, without the new card.
- Still to come, on GitHub before it publishes: all the tests again, and the install, upgrade and uninstall checks.
