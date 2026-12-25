# Tidy-up after 1.19.0: plan

**Date:** 24 December 2026. **Target:** Thicket 1.19.1.

**Your choices (24 Dec):** yes to the shrinking sidebar. Option A at first; after the trial count (section 8), **option B**: keep every record, and say so in the credit.

**Step 1 done (24 Dec):** the app's fixes; results in section 6.

**Step 2 done (24 Dec):** the pack builder (sections 7 to 9).

**Step 3 done (24 Dec):** released as 1.19.2 (sections 9 and 10).

Three small problems turned up while building the last few features:

1. The region packs' credits don't mention that some of the records behind them are "non-commercial".
2. Some English names in the packs have a stray capital: "Lorquin'S Admiral".
3. In the smallest window, the side panel runs off the right-hand edge.

Before writing this I checked each one against today's code and packs.

---

## 1. The region packs' credits

### 1.1 What's wrong

Each region's pack holds a number for every species: how many GBIF records there are of it. Thicket uses it to put likely species first when you search, and for "Species to look for".

Each record on GBIF has one of three licences. Two are open (CC0 and CC BY). The third, CC BY-NC, says "not for commercial use". The packs count all three, but credit GBIF with "CC BY 4.0" only. How much is non-commercial varies (GBIF's search, 24 December):

| Region | Non-commercial records |
|---|---|
| Germany, Kenya | 28% |
| New Zealand | 27% |
| Japan | 13% |
| Brazil | 12% |
| California, South Africa | 10% |
| France | 5% |

The UK's numbers, new in 1.19.0, already count only open records.

### 1.2 Option A: count only open records (recommended)

The builder asks GBIF to count only CC0 and CC BY records, as the UK's numbers do. The credit is then true as it stands, and anyone can use the packs for anything, like Thicket itself.

**(Wrong, as the trial showed: section 8.)** **What it costs:** a species with only non-commercial records in a region leaves that region's pack. I compared six groups (birds, mammals, butterflies and moths, orchids and their relatives, daisies and their relatives, fungi):

| Region | Species that would go | Of those, with 10 or more records |
|---|---|---|
| Kenya | 928 of 11,687 (7.9%) | 62 |
| Iceland | 224 of 4,230 (5.3%) | 41 |
| New Zealand | 307 of 14,246 (2.2%) | 15 |

- **They're nearly all rarely recorded.** Two groups lose far more than the rest: Iceland's butterflies and moths (114 of 160) and Kenya's (608 of 4,271).
- **Nothing leaves your own list.** Packs only add species. One you already have stays, with its names and your sightings.
- **Someone adding the region for the first time** wouldn't find those species in it. They could still add one as their own species.
- **The order changes a little.** Of each region's 100 most recorded species, 91 to 99 stay the same in seven of the eight regions above. New Zealand keeps 74.

### 1.3 Option B: keep the counts and correct the credit

The credit would say that some of the record counts are CC BY-NC. No species leave. But the packs could then only be shared for non-commercial use, which is an awkward fit for a free program that anyone may use for anything.

### 1.4 Either way: packs you already have

They keep their old numbers until you update them, so their credit should be right too. Thicket 1.19.1 would show the old credit as "GBIF.org and the GBIF Backbone Taxonomy, CC BY 4.0 (some record counts CC BY-NC 4.0)". Updating a pack brings its new credit.

The licence list that comes with the program (third-party notices) gets the same correction. It also still says "US species packs", from before there were others.

## 2. Stray capitals

**What's wrong:** one of GBIF's sources capitalises the letter after an apostrophe. 470 of the 592,433 species entries in my test build of the packs show such a name: 186 different names, mostly North American insects, mosses, lichens and fungi. Examples: "Dryad'S Saddle", "Roesel'S Bush Cricket", "Curly Heron'S-Bill Moss".

**The fix:** the builder writes a lone capital S after an apostrophe as a small one: "Dryad's Saddle". Names that are all capitals are left alone, and so are names such as "O'Brien". I found no such names in other languages.

It's a change to the packs, so you see it after updating a region's pack. Searching already ignores capitals, so it works the same before and after.

## 3. The side panel in small windows

**What's wrong:** Thicket's smallest window is 1,024 pixels wide. With the side panel open, 42 pixels of it are past the window's edge, on every page. It fits from about 1,110 pixels.

**Why:** the sidebar is meant to shrink to icons when the window is narrow, but only below 900 pixels. The window can't be made that small, so it never happens.

**The fix:** the sidebar shrinks to icons when the panel is open and there isn't room for both, and comes back when you close the panel. I tried it at 1,024 pixels: the panel fits, and the page gets 524 pixels. The icons already have tooltips, and names for screen readers. In windows wider than about 1,110 pixels nothing changes.

---

## 4. Steps

1. **The app.** The sidebar, the credit for packs you already have, and the notices. Tests for each, and screenshots of the smallest window.
2. **The pack builder.** The capitals, and (option A) counting only open records.
   - A trial count on GitHub first, with your OK. It publishes nothing. The last ones took GBIF 61 to 76 minutes. Its first use of the licence filter needs checking, as GBIF's tables don't always name things as its search does.
   - Then I compare the trial with today's packs, region by region. The pack check refuses any pack that loses more than a fifth of its species. If a small island would, I'll show you before we go on.
3. **Publish,** with your OK each time: 1.19.1, then the new packs. The packs' run takes about 2 hours on GitHub.

The data file's structure doesn't change, so there's no "Updating your data" step.

**Left as it is:** "Portuguese Man'O War", in 8 packs. It's one name, and it's wrong in GBIF's source.

## 5. Your choices

1. **The counts:** A, only open records (recommended), or B, keep them all and correct the credit?
2. **The sidebar:** happy for it to shrink to icons while the panel is open in a small window?

## 6. Step 1: the app (24 Dec)

- **The sidebar** shrinks to icons while the side panel is open and the window is under 1,108 pixels wide. A test tries widths from 1,024 to 1,200 with the panel open, with and without an outing in progress, and the panel always fits.
  - My first version shrank it whenever a page had less room than it asks for. That would have reached windows about 1,310 pixels wide, further than you'd agreed, so it's a fixed width now.
  - An old test passed only because it first removed the window's smallest size, which is how the unused code went unnoticed. The new tests keep the real one.
- **The credit** for packs you already have now ends "(some record counts CC BY-NC 4.0)". New packs will bring a different credit, shown as it is.
- **The third-party notices** say "Region species packs". They also credit the UK's numbers, which I'd left out of them in 1.19.0 (Settings did credit them).

**Noticed, not changed:** in the smallest window with the panel open, the Map page's buttons are squeezed until their words are cut ("Pins", "Categ"). They have more room than before, but still not enough.

## 7. Step 2: the pack builder

**(Only the capitals fix stayed: section 9.)**

- **Capitals:** a lone capital S after an apostrophe becomes a small one, unless the whole name is in capitals. Run over every English name in my test packs, the rule changed only the names it should.
- **Open records only:** the question sent to GBIF now counts only CC0 and CC BY records. A test runs it on a small made-up table, with one record of each licence.
- **How GBIF writes the licences:** its guide doesn't say how its tables write them. Its search says "CC_BY_4_0"; its download records use web addresses. The question accepts both, for the two open licences only. If neither is right, the trial comes back empty and the builder stops.
- **The new credit:** "GBIF.org (records published under CC0 or CC BY 4.0) and the GBIF Backbone Taxonomy, CC BY 4.0". Every version since 1.17.0 shows it, as it comes with the packs.
- **A safeguard:** the builder can reuse an earlier GBIF count. It now refuses one that counted every record, so the new credit can't go on old numbers.

## 8. The trial count (24 Dec)

GBIF download [0015941-261214114630708](https://doi.org/10.15468/dl.mt3888), ready in 15 minutes. It worked: GBIF marks it CC BY 4.0, and 32 of 32 numbers checked against GBIF's search agree. Compared with the count of 4 December that today's packs come from (every licence, species with 5 or more records):

| | Species entries, all regions | Regions that would lose over a fifth |
|---|---|---|
| Today | 3,481,774 | |
| Open records only | 2,950,617 (15% fewer) | 114 of 318 |

- **The worst:** Macao keeps 23% of its species, Serbia and Andorra 31%, Hong Kong 48%, Poland 61%, Spain 65%.
- **Why section 1.2 was wrong:** I counted a species as kept if it had a single open record. A pack needs five. I also tried only three countries, and none of them was among the badly hit ones.
- **What would go:** hardly any of the most recorded species (14 of New Zealand's top 1,000; at most 2 in the seven other countries I checked). But moths suffer badly: Poland would lose 1,335 of its 2,514 butterflies and moths, the November Moth would leave Spain's pack, and Roe Deer would leave South Korea's. A quarter of the species with English names in Poland's and Spain's packs would go.

**A lower cut-off** wins some back, at a price:

| Open records needed | Today's entries kept | Rarer ones added | Packs under 80% |
|---|---|---|---|
| 5 | 84.6% | 3,373 | 114 |
| 3 | 90.5% | 605,013 | 13 |
| 2 | 93.0% | 1,274,606 | 3 |
| 1 | 95.7% | 2,864,332 | 1 |

The ones added have so few records that more of them will be mistakes or strays, and the packs grow. Even at 2, Poland loses 993 butterflies and moths.

## 9. Option B, and 1.19.1 (24 Dec)

- **The builder** counts every record again. The licence filter and its safeguard are gone; the capitals fix stays.
- **The credit** the builder writes for new packs is now word for word what 1.19.1 shows for today's: "GBIF.org and the GBIF Backbone Taxonomy, CC BY 4.0 (some record counts CC BY-NC 4.0)". So it appears once, whichever packs you have.
- **No new packs for now.** The capitals are the only change they'd bring, so that waits until the packs are next built.

## 10. Why it's 1.19.2 (24 Dec)

The run for 1.19.1 stopped at the tests, so it was never published. The app was fine; a new test wasn't. It asked for a window 1,360 pixels wide, but Windows keeps a window within the screen, and the screen of GitHub's test machine is smaller than that. The test now lifts that limit, and checks it got the width it asked for.

The tag v1.19.1 stays on GitHub, without a release.
