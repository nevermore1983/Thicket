# Species to look for: plan

**Date:** 24 December 2026. **Target:** Thicket 1.19.0.

**Your choices (24 Dec):** all four as suggested in section 7.

**Step 1 done (24 Dec):** the UK numbers are made and the lists checked; results in section 10. Three things in this plan changed: where the UK numbers come from, the cut-off, and names that several species share.

**Step 2 done (24 Dec):** the list is on My species, and the Redpoll counts on the life list. Results in section 11.

**Step 3 done (24 Dec):** the credit, the words and the changelog (section 12). Released as 1.19.0.

Thicket shows what you've seen. It doesn't show what you haven't, so it can't answer "what's common round here that I've never noticed?". This plan adds that: the most recorded species in your region that aren't on your life list, group by group.

---

## 1. What you get

On the **My species** page, next to the life list and the year lists, a new list: **To look for**.

- **A line for each group,** such as "Birds: 82 of the 100 most recorded in the United Kingdom", so you can see how far you've got.
- **The ones you haven't seen,** commonest first, with each one's place in the order ("#83").
- **Two versions:** never seen, or not seen yet this year.
- **Click a species** for its profile, and add a sighting of it from there.
- **It keeps itself up to date.** Record a Marsh Frog and it leaves the list. Delete the sighting and it comes back.
- **It follows your region.** Choose France in Settings, and the list becomes France's.

It needs no internet, sends nothing anywhere, and doesn't change your sightings.

What it won't be:
- **Not a promise that a species is easy to find.** The order is how often people *record* each species. Some are recorded a lot because they're surveyed a lot.
- **Not about where you are.** It covers your whole region. It can't tell Cornwall from Shetland.
- **Not a guide to where to look.** It never says where a species has been seen. That matters for species that are easily disturbed.

## 2. Where the order comes from

**Regions you've downloaded already have it.** Each pack stores how many GBIF records every species has there. Thicket uses the numbers to order its suggestions.

**The UK list doesn't.** It has a rough score from 0 to 10 instead. That's fine for suggestions, but useless here: 139 birds share the top score.

**The answer is already on this PC.** The GBIF file that the packs were made from on 4 December counted every country, the UK included. I matched it to Thicket's UK list, and the order looks right:

| Group | The most recorded in the UK |
|---|---|
| Birds | Woodpigeon, Robin, Blackbird, Carrion Crow, Blue Tit |
| Butterflies and moths | Meadow Brown, Small White, Speckled Wood, Large White |
| Dragonflies and damselflies | Common Darter, Common Blue Damselfly, Blue-tailed Damselfly |
| Mammals | Grey Squirrel, Hedgehog, Soprano Pipistrelle, Common Pipistrelle |
| Reptiles and amphibians | Common Frog, Great Crested Newt, Common Toad, Common Lizard |
| Plants | Common Nettle, Hawthorn, Ribwort Plantain, Creeping Buttercup |
| Fungi and lichens | Common Orange Lichen, Netted Shield Lichen, Dark Crottle |

Only the commonest species are needed: a small file, built into Thicket. **Changed in step 1:** the numbers now count only records with an open licence, and the file is 8 KB (section 10).

**Your data file doesn't change.** Thicket would read the UK numbers from that file when it needs them. So there's no upgrade on first start, and older backups work as before. Suggestions while you type stay in the order they have now.

## 3. What the trial lists showed

I made trial lists for the UK, France, California, Brazil and South Africa, using made-up sightings. Each problem below needs a rule.

| What went wrong | Rule |
|---|---|
| **"Other" is mostly microbes.** Brazil's list starts with *Salmonella*. | Leave the "Other" group out. |
| **Many species have only a scientific name:** 65 of the UK's top 100 fungi and lichens, and 79 of Brazil's insects and other invertebrates. | Show only species with a name in the language you've chosen. They're the ones most people can look up. |
| **Small groups run out.** The UK's "top 100" mammals include Bearded Seal, Raccoon and Human. | Take at most 100, and only species with at least 0.5% as many records as the commonest in their group (1% before step 1). That gives 53 UK mammals. Leave out people, farm animals and pets. |
| **Sea fish swamp the reptiles and amphibians,** which share a group in Thicket. The top of the list is Haddock, Whiting and Herring, from fishing surveys. | On this list, show fish on their own. |
| **A few species have two scientific names.** Large Skipper is *Ochlodes sylvanus* in the UK list and *Ochlodes venata* in France's, so France's list would ask you to find one you've seen. | If you've seen a species with the same English name in the same genus, count it as seen. (The name alone isn't enough: Brazil has a different "Common Blue".) |
| **Several species can share a vague name.** Brazil's list had "Orb Weavers" five times. | One line for each name: the most recorded species that has it. Seeing any of that region's species with the name counts. (Added in step 1.) |
| **Some UK species didn't match the GBIF file by name,** such as Lesser Whitethroat and Buff Ermine: 487 of the well-recorded ones. | Match them in step 1, using GBIF's fuller list of old names, and check the biggest ones by eye. |

## 4. What counts as "seen"

**The same rule as your life list:** a wild species you were certain about, plus "probable" ones if you've chosen to count those in Settings. So a species is always on one list or the other, never both.

- **Seen anywhere counts.** A Mallard you saw in Kent isn't on California's list. Life lists work the same way.
- **If you've recorded a species but weren't certain,** it stays on the list with a note saying so. It's a good one to look for again.

## 5. Time of year: not in this version

It would be better still if the list knew that Swallows are a summer bird. The numbers Thicket has are totals for all years and months, so it can't tell.

It would need a new download from GBIF, counted by month, and every pack rebuilt with the extra numbers. I haven't measured how much bigger that would make the packs. I'd build the simple list first, and decide later whether that's worth doing.

## 6. Speed

On the largest test library (20,000 sightings and 10 regions), finding the list took 47 to 84 ms once Thicket had read the data, and up to 0.4 s the first time. The page should feel instant.

**Limits for step 2:** the list ready within 0.2 s with 20,000 sightings, and within 0.5 s the first time. Start-up no slower.

## 7. Your choices

1. **Where it goes.** I'd put it on **My species**, in the same menu as the life list and year lists. A page of its own would add a ninth item to the side menu. A card on the dashboard could come later.
2. **How long the lists are.** I'd compare you with the 100 most recorded in each group, with the 1% rule from section 3. It could be 50 for shorter lists, or 200 for keener recorders.
3. **"Not seen yet this year".** I'd include it. It's the same search with one more condition, and gives the list a fresh start every January.
4. **Fish.** I'd show them on their own, last. They could be left out instead, as many are sea fish that few people ever see alive.

## 8. The steps

**Step 1: the UK numbers.**
- Make the small UK file with a script, from the GBIF file already on this PC. Nothing to download.
- Match the species that didn't match by name, and review the biggest by eye.
- Confirm which GBIF download it came from, its licence, and the credit it needs.
- Show you the finished lists for the UK and four other regions, before any screen is built.

**Step 2: build it.**
- The search, the new list on My species, and adding a sighting from a species you haven't seen.
- Tests with made-up sightings: every rule in sections 3 and 4, changing region and language, adding and deleting a sighting, the end of a year, and an empty library. Each confirmed by breaking it on purpose.
- Speed on the largest test library, screenshots in light and dark, and the packaged app's self-test.

**Step 3: words and release.** The credit in Settings and About, the features and help pages, the changelog, then 1.19.0.

I'd stop for your approval after each step.

## 9. Risks

- **"Commonest" can mislead.** Bats and newts rank high because they're surveyed for planning. The list should say "most recorded", never "most common".
- **The UK numbers will age,** as they're built into Thicket. The order of common species changes slowly, and they can be remade whenever the packs are.
- **Regions with few records** give odd lists. South Africa's most recorded mammals are seals, from research counts. The rules help, but won't fix every case.

## 10. Step 1 results (24 Dec)

**The licence changed the plan.** GBIF marks the counts file CC BY-NC, "non-commercial", because some of the records in it are: about 125 million of the UK's 274 million. Thicket is under the GPL, which lets anyone use it for anything, so I didn't want to build those numbers into it.

**So the UK numbers count only records under CC0 or CC BY.** The file on this PC says which species to ask about, then GBIF's public search gives each one's open records. An open count can't be higher than the total, so the script keeps asking until no species left could get in.

The order hardly changes for most groups. Of the 100 most recorded birds, all 100 are the same; plants 95, mammals 97. Butterflies and moths change most (73), because many moth records are non-commercial. That's why the cut-off is now 0.5%.

**What was made:**
- **`scripts/build_uk_records.py`** makes the file in about a minute: 1,116 species, 8 KB. It's in `build/look-for/` for now, and goes into Thicket in step 2.
- **Matching names.** 57,817 of GBIF's 85,098 UK animals, plants and fungi match the UK list. Twelve were matched by hand, such as the Bullhead and the Common Spotted-orchid. Of the 25 best-recorded ones still unmatched, the only familiar ones are the Redpoll, the Rhododendron and the Snowy Waxcap. The UK list doesn't have those as ordinary species, so they can't be on a life list either.
- **13 tests,** with invented species. Fifteen deliberate breaks were each caught.

**Checks:** eight species asked about one at a time. Seven matched the file exactly. The eighth, Hoof Fungus, is 9 higher in the file, because GBIF has it under two entries and the file adds them up.

**The lists:** `build/look-for/lists.md` has the UK, France, California, Brazil and South Africa. They found two mistakes of mine: reptiles were missing outside the UK, and vague names were repeated.

| Species on each list | UK | France | California | Brazil | South Africa |
|---|---:|---:|---:|---:|---:|
| Birds | 100 | 100 | 100 | 100 | 100 |
| Mammals | 53 | 60 | 100 | 100 | 100 |
| Butterflies and moths | 97 | 100 | 100 | 100 | 100 |
| Dragonflies and damselflies | 43 | 79 | 95 | 91 | 100 |
| Reptiles and amphibians | 14 | 67 | 100 | 100 | 100 |
| Plants | 100 | 100 | 100 | 100 | 100 |
| Fungi and lichens | 100 | 100 | 100 | 100 | 100 |
| Insects and other invertebrates | 100 | 100 | 100 | 100 | 100 |
| Fish | 98 | 68 | 100 | 100 | 100 |

**Still odd, and left alone:** surveys push some species up. The UK's top mammal is the Soprano Pipistrelle, and South Africa's is the Antarctic Fur Seal.

**Found on the way, not part of this feature:**
- **The Redpoll can't be on a life list.** The UK list files it as a subspecies with no species above it, so Thicket doesn't count it. The same goes for its five subspecies, such as the Lesser Redpoll, and 90 other subspecies and varieties, most of them obscure.
- **The packs' credits leave out "non-commercial".** Their record counts come from the same kind of GBIF file, but the credits only mention CC BY 4.0.
- **Some pack names have a stray capital,** such as "Lorquin'S Admiral": 470 of 592,433 species in the 19 packs checked.

## 11. Step 2 results (24 Dec)

**What was built**
- **Two new choices in the menu on My species:** "To look for: never seen" and "To look for: this year".
- **A button for each group** with how far you've got, such as "Birds 82/100". Click one to see only that group. With the side panel open there's no room for them, so they become a menu.
- **The list:** species, group, place in the group (#83), and your sightings: "None yet", "Last seen 5 Jul 2025", or "Recorded, but not certain".
- **Adding a sighting.** A species you haven't recorded now has an **Add sighting** button on its profile, in place of the two that had nothing to show. Double-clicking a line does the same.

**Changed along the way**
- "All groups" goes group by group, birds first and fish last. Ordering by place alone put Haddock and Whiting at the top.
- "Not seen this year" also mentions an uncertain sighting from this year. Otherwise the list and the species' profile gave different dates.
- The note that some species are recorded a lot because they're surveyed a lot shows when you point at "Most recorded".

**The Redpoll**
- The UK list's maker now treats a two-word scientific name as a species. Rebuilding the list with the old rule gave today's file exactly. The new rule changes one entry of 105,791.
- The first start of 1.19.0 updates the UK list, which took 11 seconds with the largest test library.
- Region packs had added their own "Common Redpoll". It's joined to the UK's, with its sightings and notes. On the test library, only the Redpoll and its five subspecies changed, and no sightings were lost.
- 90 other subspecies and varieties with no species above them are left as they are.

**Checks**
- 1,116 tests pass, 38 of them new. Of 31 deliberate breaks, the first try caught 26. Three showed gaps in the tests, now filled. One showed a line that wasn't needed, and one is covered by step 1's tests, which I hadn't included. All 31 are caught now.
- **Speed,** with 20,000 sightings: the search takes 0.03 s for the UK and up to 0.12 s for Mexico, the slowest measured. The page appears in 0.08 to 0.22 s, against 0.16 s for the life list. So the biggest regions are just over the 0.2 s aimed for on repeat visits, and well inside the 0.5 s for the first. Start-up is no slower.
- The packaged app passes its self-test.

**Seen on the way, not changed:** in the smallest window (1,024 wide), the side panel runs about 40 pixels off the right-hand edge. 1.18.0 does the same.

## 12. Step 3: words and release (24 Dec)

- **The credit** is in Settings, under Data and in About: "Species to look for: GBIF.org (2026-12-24) UK occurrence records published under CC0 or CC BY 4.0". It's read from the numbers' own file, so it can't fall behind when they're remade.
- **The website's** features page has a line about the list, and its help page a new section, "Species to look for". They go live when they're pushed, so they wait for the release.
- **docs/03** lists the new files.
- **The changelog** has 1.19.0: the list, what it can't tell you, the Redpoll, and the update on first start.
