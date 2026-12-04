# Species packs for the Pacific islands, Antarctica and the last northern islands: plan

**Status:** plan, for approval (4 Dec 2026). Target: Thicket 1.12.0.

**Your choices (4 Dec 2026):**
- **Places:** all 33 places still without a pack, except Bouvet Island (76 species).
- **Headings:** two new headings, "Pacific Islands" and "Antarctica". The northern islands join Europe.
- **Bird names:** IOC names, spelt the British way, everywhere (US territories too).
- **GBIF's new limit:** fix it first, and add a check that stops any pack from quietly shrinking.
- **The fix (chosen 4 Dec, during step 1):** count species with one GBIF SQL download, using your GBIF account.

This is the last stage of "the rest of the world, one pack per country", after Latin America (docs/25), Africa (docs/26) and Asia (docs/28). After it, the only places GBIF has records for without a Thicket pack are Bouvet Island and the open sea.

## 1. First: GBIF changed its rules

While counting species for this plan (4 Dec), GBIF's answers changed shape.

- **The change:** a question that lists species now returns **at most 1,000 at a time**, and paging through the list stops after about **11,000**.
  - On 25 November the builder could still ask for 20,000 at a time. That's how China's pack got its 59,592 species.
  - GBIF now gives back 1,000 when asked for 20,000, without an error.
- **What would go wrong:** the builder takes a short answer to mean "that's all".
  - On the next packs run, every pack with more than 1,000 species would quietly shrink to 1,000. That's 271 of the 285 packs.
  - The checker wouldn't notice, because its minimum is 500 species.
  - **Nothing published is affected.** The packs on GitHub were all built on 25 November. No packs run will be started until this is fixed.
- **First idea: ask group by group.** When a question hits the ceiling, ask one kingdom, phylum, class… at a time. Step 1 tried it and found two problems:
  - **Long lists aren't reliable.** Asked for France's dicot plants (8,794 species, 9 pages), GBIF left out Oregon-grape (12,435 records) and listed one species twice. Asked for its order alone (365 species, one page), Oregon-grape was there. Rebuilt this way, Brazil lost Collared Trogon (2,546 records) and California lost European grape.
  - **GBIF's taxonomy has gaps.** Reptiles have no class, and some barnacles have no class or order. A group asked class by class would lose them: 1.4–2.2% of each pack, such as the Common Wall Lizard and the Green Turtle.
  - One-page questions only are exact for what they cover, but France alone took 2,311 questions and 11 minutes.
- **The fix: one SQL download.** GBIF can count records per place and species in a single query, run on its own computers. You get a public download with a DOI.
  - **One query covers every pack:** each country, each US, Canadian and Australian state (by its GADM area), and Russia west of 60°E apart from the rest of Russia. Each pack is the sum of its areas, so New South Wales includes Jervis Bay and "Russia (all)" is the west plus the rest. Then the species with 5 or more records are kept.
  - **Exact:** every record is counted, with no lists or pages to go wrong.
  - **Your GBIF account:** downloads need one. Its username and password go in two GitHub secrets, `GBIF_USER` and `GBIF_PASSWORD`, which you add yourself. Claude never sees them.
    - The download's public record shows its query, size and DOI, not who asked for it.
    - No emails are sent.
  - **Experimental:** GBIF calls SQL downloads experimental. If it changes them, the packs run stops or the shrink check fails. Either way nothing bad is published.
  - **Citation:** each manifest's citation names the download's DOI instead of "GBIF Occurrence Search". This is the way GBIF asks to be cited.
  - **Trials:** a new manual workflow, "GBIF species counts", asks for the download and reports its key. Downloads are public, so trial packs can then be built on this PC from that key (`--counts KEY`) without your password.
- **The shrink check:** the packs run fails if any pack has fewer than 80% of the species of its published version. A new region has nothing to compare with, so it's skipped. A change like GBIF's can then never slip through quietly.
- **GBIF asking us to slow down** ("429 Too Many Requests", seen during step 1) is now waited out, not counted as a failure.
- **How long:** unknown until the first download. Step 1 measures it.
- **First try (4 Dec):** download [0001916-261203113834103](https://doi.org/10.15468/dl.pnrqg7) took 76 minutes but had no rows. The SQL table differs from GBIF's search in two ways:
  - It stores the status "present" as `DETECTED`. The search accepts `PRESENT` as another name for it; the table doesn't.
  - Its plain `specieskey` is from Catalogue of Life. The GBIF Backbone keys, which the names come from, are `occurrence.gbif_classification.specieskey`.
  - Both are fixed, and GBIF's validator accepts the new query. The builder now stops if a download has no rows.
- **Second try (4 Dec):** download [0002116-261203113834103](https://doi.org/10.15468/dl.478uj6): 8,336,797 rows (183 MB), ready in **61 minutes**. The GitHub run that asked for it was cancelled after 1½ minutes, but GBIF made the download anyway.
- **Comparison** (built on this PC with `--counts 0002116-261203113834103`, against packs-2026-11-8):

  | Pack | Published | New | Gained | Lost |
  |---|---:|---:|---:|---:|
  | China | 59,592 | 60,162 | 612 | 42 |
  | Brazil | 87,925 | 88,429 | 512 | 8 |
  | France | 61,508 | 62,089 | 585 | 4 |
  | California | 35,140 | 35,194 | 64 | 10 |

  - **Lost:** I asked GBIF about 40 of China's 42 lost species and all of the others. None still has 5 or more records, because GBIF's data has changed since November.
  - **Back:** Oregon-grape (France, 12,436 records), Collared Trogon (Brazil, 2,546), European grape (California), and the reptiles (Common Wall Lizard, Green Turtle, Western Fence Lizard, Schlegel's Japanese Gecko).
  - **Record counts agree** with the published packs (Collared Trogon 2,541 then, 2,546 now), so the download counts by GBIF Backbone keys.
  - **Checks:** `check_species_packs.py --published` passes all four, shrink check included. Installs take 7.6–15.9 s.
  - **The packs run's time limit:** 61–76 minutes of waiting plus about 1 hour of building fits inside its 4 hours.

## 2. What you get

One pack per place: **33 in all**.

| Heading | Places |
|---|---|
| Pacific Islands (24) | **Melanesia:** Papua New Guinea, the Solomon Islands, Vanuatu, New Caledonia, Fiji |
| | **Micronesia:** Palau, Micronesia, Guam, the Northern Mariana Islands, the Marshall Islands, Kiribati, Nauru |
| | **Polynesia:** Samoa, American Samoa, Tonga, Tuvalu, Niue, Tokelau, the Cook Islands, Wallis and Futuna, French Polynesia, the Pitcairn Islands |
| | **Others:** Norfolk Island, the US Minor Outlying Islands (Midway, Wake, Johnston, Palmyra…) |
| Antarctica (2) | Antarctica, Heard Island and McDonald Islands |
| Europe (+7) | Greenland, Svalbard and Jan Mayen, the Åland Islands, the Isle of Man, Jersey, Guernsey, St Pierre and Miquelon |

**Staying where they are:**
- Hawaii is already a US state pack.
- Easter Island is in Chile's pack, and the Galápagos in Ecuador's.
- South Georgia and the French Southern Territories keep their headings (Latin America and Africa).

**About the northern islands:**
- **Greenland and St Pierre and Miquelon** are geographically North American. They go under Europe because they're Danish and French, as the Faroe Islands are, and searching finds them either way.
- **The Isle of Man, Jersey and Guernsey** have their own GBIF country codes, so the UK's built-in list was never cut for them.
  - With a pack, their own species are suggested first, the way the UK's are.
  - Species already in the UK list stay one species, as with every pack.

## 3. How the areas are cut

By GBIF's country code, as for Europe, Latin America, Africa and Asia. Every place has its own code.

Species with at least 5 records (GBIF, 4 Dec 2026, counted the new way):

| | Place | Species |
|---|---|---|
| Largest | Papua New Guinea | 22,999 |
| | New Caledonia | 20,301 |
| | French Polynesia | 9,685 |
| | Fiji | 7,699 |
| | the Åland Islands | 7,186 |
| | Antarctica | 6,935 |
| Smallest | Tuvalu | 567 |
| | the Pitcairn Islands | 471 |
| | Tokelau | 324 |
| | Nauru | 206 |

- **In all:** about 145,000 species. That's 108,000 in the Pacific, 7,500 in Antarctica and 29,000 in the northern islands.
- **No place needs splitting.** Papua New Guinea's pack will be about 1.3 MB.
- **Lower floors in the checker (`TINY`):** for places under its 500-species minimum or near it, as Bahrain and Djibouti have:

  | Place | Species | Floor |
  |---|---|---|
  | Nauru | 206 | 100 |
  | Tokelau | 324 | 200 |
  | the Pitcairn Islands | 471 | 300 |
  | Tuvalu | 567 | 400 |
  | Heard Island | 582 | 400 |

**Codes:** each region's code is its own two-letter code in lower case (`pg`, `fj`, `aq`, `im`…). None clashes with a code Thicket already uses.

## 4. Names

**Shown name: English.**
- **Birds** have the IOC names, spelt the British way, as in Asia, Africa and Latin America. eBird's names stay searchable, so American birders on Guam still find "Gray" spellings.
- **Everything else** has GBIF's English names.

**Searchable too (local names).** These are the languages GBIF's Backbone has names in (counted 4 Dec 2026):

| Language | Names | Where |
|---|---|---|
| Swedish | 75,100 | the Åland Islands |
| French | 68,000 | New Caledonia, French Polynesia, Wallis and Futuna, Vanuatu, St Pierre and Miquelon |
| Danish | 44,700 | Greenland |
| Norwegian | 46,800 (three spellings) | Svalbard and Jan Mayen |
| Fijian | 1,250 | Fiji |
| Samoan | 960 | Samoa, American Samoa |
| Tahitian | 910 | French Polynesia |
| Marshallese | 510 | the Marshall Islands |
| Tongan | 200 | Tonga |
| Chamorro | 100 | Guam, the Northern Mariana Islands |
| Manx | 65 | the Isle of Man |
| Bislama, Greenlandic | under 50 each | Vanuatu, Greenland |

GBIF has no names in Tok Pisin (Papua New Guinea), Palauan, Gilbertese (Kiribati), Tuvaluan, Nauruan, Niuean, Tokelauan, Cook Islands Māori, Hawaiian or Pitkern, so those places get English names only. Filling that gap needs another source of names. That's for later, together with Hebrew and Filipino (docs/28 step 4).

## 5. Dates and the map

**Dates.** Guam, American Samoa, the Northern Mariana Islands and the US Minor Outlying Islands write dates month first, as the US does. They join Puerto Rico, the US Virgin Islands and the Philippines in `MONTH_FIRST_TOO`. Everywhere else is day first. Year-first dates are already read everywhere.

**The map** opens on each place, with a centre and zoom chosen for each, as for Asia.
- **Antarctica:** the map can't show the South Pole itself; it stops at 85° south. Most records are on the Antarctic Peninsula and the coasts, so the map opens there. Step 2's trial checks that the map and grid squares behave.
- **Kiribati, Tuvalu, Fiji and others sit on the 180° meridian,** where longitude jumps from +180 to −180. The trial checks the map opens centred on the islands, not on the other side of the world.

## 6. In the app

- **Two new headings,** "Pacific Islands" and "Antarctica", come after Asia in the region list.
- **The welcome's suggestion works with no change:** if Windows is set to Fiji, Fiji is chosen.
- **Other names** (docs/27) gain the names people also use:

  | Typed | Finds |
  |---|---|
  | PNG | Papua New Guinea |
  | Tahiti | French Polynesia |
  | Midway, Wake Island | the US Minor Outlying Islands |
  | Jan Mayen | Svalbard and Jan Mayen |
  | Channel Islands | Jersey and Guernsey |
  | Easter Island, Rapa Nui | Chile |
  | Galapagos | Ecuador |
  | Federated States of Micronesia | Micronesia |
  | Aland | the Åland Islands (accents already don't matter) |

- **"No region called…":** it lists which parts of the world Thicket covers. Once every place has a pack, a list isn't useful. It will just say there's no region by that name, and suggest checking the spelling or trying another name for the place.
- **Words:** Add a region's introduction, Settings and the website will name the Pacific and Antarctica.

## 7. Publishing, and the packs run

- **One run, as before:** one pack per region, checked against the shrink check and the floors, then published.
- **How long:** the download's wait, plus about 1 hour to build 318 packs. Step 1 measures the wait.
- **Older Thicket versions:**
  - 1.6.1 and later skip regions they don't know, so the new places appear only from 1.12.0.
  - 1.6.0 (`manifest-2.json`) and the US-only list stay as they are. Their packs are rebuilt with the fix, so they keep their full size.

## 8. Steps

1. **The GBIF fix.**
   - Counts from a GBIF SQL download in `scripts/build_species_packs.py`, and the "GBIF species counts" workflow.
   - The shrink check in `scripts/check_species_packs.py` and the workflow.
   - Tests on made-up data.
   - **You:** add the secrets `GBIF_USER` and `GBIF_PASSWORD`, and run "GBIF species counts" once (after I push, with your OK).
   - **Comparison:** from that download, rebuild China, Brazil, France and California on this computer. Compare them with their published packs: how many species are gained and lost, and why.
2. **Regions and a trial.**
   - The 33 places with their codes, map views and languages, the two headings, the other names, the month-first territories and the new "No region called…" wording.
   - A trial build of Papua New Guinea, Fiji, Antarctica, Greenland and the Isle of Man, checked and installed with the app's code.
   - Look at the map for Antarctica and Kiribati.
   - Tests.
   - **Done (4 Dec):**
     - 319 regions in all. "Pacific Islands" and "Antarctica" come after Asia, and the 7 northern islands are under Europe. Thicket 1.6.0's list (`manifest-2.json`) leaves the northern islands out, as it does Turkey.
     - **Trial**, built from download 0002116 and checked and installed with the app's code:

       | Pack | Species | English name | Local names | Installed in |
       |---|---:|---:|---:|---:|
       | Papua New Guinea | 22,953 | 25% | 0% | 5.7 s |
       | Fiji | 7,649 | 38% | 8% (Fijian) | 2.9 s |
       | Antarctica | 6,901 | 7% | 0% | 2.0 s |
       | Greenland | 5,795 | 39% | 25% (Danish) | 2.3 s |
       | Isle of Man | 5,761 | 70% | 0.4% (Manx) | 2.7 s |

       - Antarctica's species are mostly lichens, mosses, tiny sea animals and microbes, which have no English names. Its penguins, seals, whales and krill all do.
       - Birds have the IOC names ("Pacific Golden Plover", "Raggiana Bird-of-paradise"). The Isle of Man has the UK list's ("Robin", "Jackdaw"), and Greenland has Danish names to search ("Isbjørn").
     - **The map** opens on each place. I looked at Antarctica, Fiji, Kiribati and Tuvalu:
       - Antarctica opens on the tip of the Antarctic Peninsula, with the South Shetlands.
       - Fiji, Kiribati (Tarawa) and Tuvalu (Funafuti) open on their islands, on the right side of the 180° meridian.
       - Fiji's view was widened to show Vanua Levu too, and Tuvalu's to show the whole atoll.
     - **Found and fixed:** 20 of GBIF's English names have a capital I scanned as a small l, as in "Fiji Crested lguana" and "Round lsland Day Gecko". The builder now puts them right.
3. **Publish the packs.** The lower floors, the release text, and the packs run. I'll ask before pushing.
   - **Ready (4 Dec):**
     - The floors went into `check_species_packs.py`, counted from download 0002116: Nauru 206 species (floor 100), Tokelau 324 (200), the Pitcairn Islands 471 (300), Tuvalu 568 (400) and Heard Island 582 (400). Every other new place has over 1,000.
     - The release text names the Pacific and Antarctica.
     - The 33 places hold 144,879 species in all.
     - **The run:** the tag `packs-2026-12`. It asks GBIF for a new download (about an hour), then builds, checks and publishes 318 packs.
   - **Done (4 Dec):**
     - The run took 2 hours, passed every check, and published 318 packs. The new download's DOI is 10.15468/dl.wzcqqa.
     - `manifest-3.json` lists all 318 packs, all from `packs-2026-12`, with all 33 new places. Only "uk" has no pack, because it's a heading.
     - `manifest-2.json` lists the 97 packs Thicket 1.6.0 knows, and `manifest.json` the 51 US packs. Neither lists a new place.
     - The new places run from Nauru (205 species) to Papua New Guinea (22,953).
     - **Checked here:** I downloaded 8 published packs (Nauru, Antarctica, Papua New Guinea, the Isle of Man, Greenland, China, Brazil and California). Each matched its SHA-256 and installed with the app's code, Brazil's 88,429 species in 16 s.
     - The big packs kept their sizes from step 1: China has 60,162 species, Brazil 88,429 and California 35,194.
4. **Release Thicket 1.12.0.** The changelog, README, website and help, and the version. I'll ask before pushing.
   - **Ready (4 Dec):**
     - **The changelog** covers the 33 packs, local-language search, the Isle of Man, Jersey and Guernsey, month-first dates, the other names and the new "No region called…" wording, and every pack being rebuilt (with the l-for-I names put right, and "update available" for installed packs).
     - **The README and the website's home, features, help and privacy pages** name the Pacific islands and Antarctica. The home and features cards are now headed "The UK and the rest of the world". Help has a line on what the new packs give you.

As before, you approve the end of each step.

## 9. Not in this plan

- Bouvet Island (76 species) and the open sea (GBIF's "ZZ" and "XZ").
- Splitting Papua New Guinea or New Caledonia by province: their packs are a fine size whole.
- Local names from sources other than GBIF.
