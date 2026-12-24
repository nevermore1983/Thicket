# Tidy-up after 1.19.0: plan

**Date:** 24 December 2026. **Target:** Thicket 1.19.1, and a new set of region packs.

**Your choices (24 Dec):** option A, count only open records; and yes to the shrinking sidebar.

**Step 1 done (24 Dec):** the app's fixes; results in section 6.

**Step 2 under way (24 Dec):** the builder's changes are made (section 7). The trial count is next.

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

**What it costs:** a species with only non-commercial records in a region leaves that region's pack. I compared six groups (birds, mammals, butterflies and moths, orchids and their relatives, daisies and their relatives, fungi):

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

- **Capitals:** a lone capital S after an apostrophe becomes a small one, unless the whole name is in capitals. Run over every English name in my test packs, the rule changed only the names it should.
- **Open records only:** the question sent to GBIF now counts only CC0 and CC BY records. A test runs it on a small made-up table, with one record of each licence.
- **How GBIF writes the licences:** its guide doesn't say how its tables write them. Its search says "CC_BY_4_0"; its download records use web addresses. The question accepts both, for the two open licences only. If neither is right, the trial comes back empty and the builder stops.
- **The new credit:** "GBIF.org (records published under CC0 or CC BY 4.0) and the GBIF Backbone Taxonomy, CC BY 4.0". Every version since 1.17.0 shows it, as it comes with the packs.
- **A safeguard:** the builder can reuse an earlier GBIF count. It now refuses one that counted every record, so the new credit can't go on old numbers.
