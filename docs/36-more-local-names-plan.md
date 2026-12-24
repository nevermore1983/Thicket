# More species names in local languages: plan

**Date:** 16 December 2026. **Target:** new species packs, and Thicket 1.17.0 for their credits.

Since 1.13.0 you can choose to see a region's species in its own language (docs/31-local-names-plan.md). In much of Europe and the Americas nearly everything people record has a name. Elsewhere, few species have one: in Korea, Israel, Turkey, Greece, India, Indonesia, Vietnam and Kenya, not even the birds do.

All these names come from one place: GBIF's Backbone Taxonomy of 2023. This plan adds more open sources, to fill the gaps.

**Your choices (16 Dec):** new sources **only fill gaps**; birds take the **current IOC list's** names; **iNaturalist left out**; go ahead with step 1.

**Step 1 done (16 Dec):** results in section 11. **Your choices:** Brazil, Hong Kong and Macao keep today's bird names; Wikipedia titles are used, with the filter; go ahead with step 2.

**Step 2 done (16 Dec):** the builder; results in section 12. **Your choices (17 Dec):** Portuguese-speaking Africa and Timor-Leste keep today's bird names, like Brazil; the other changes go ahead; go ahead with step 3. Applied in 12.9.

**Found along the way (17 Dec):** French and German names that GBIF calls English. Fixed in the builder: section 13.

**Step 3 done (17 Dec):** Thicket 1.17.0 shows the credits the pack list gives: section 14. Released as 1.17.0; the packs that need its credits come at step 4.

**Step 4 started (17 Dec):** the names file is published as its own release, `names-2026-12-17` (not marked latest; SHA-256 `802817c5…`), and the packs run points at it. Next: the packs run, then checking the packs in the app.

**Packs run done (17 Dec):** `packs-2026-12-3` passed every step in 1 h 48 min, and Thicket now offers its packs: 318 regions, none added or missing, 238 MB in all (226 MB before). The pack list credits GBIF, the IOC World Bird List, Catalogue of Life and Wikidata, and gives the names file's SHA-256. Species counts moved by at most 2% (newer GBIF records). Next: checking the packs in the app, then the help page.

**Help page (18 Dec):** it names the four sources (the 14.3 draft), says "where there are names" in place of "where GBIF has the names" (five places), and tells you how to get the newer names for a region added before 17 December.

**Step 4 done (24 Dec):** updating a region to the new packs, checked with Thicket's own code: section 15. This plan is finished.

---

## 1. What you'd get

- **Birds in more languages.** Korean, Greek, Turkish, Hebrew, Romanian, Croatian, Serbian, Bulgarian and others would get bird names, if the current IOC list has them (step 1 checks). In most of those countries birds are half or more of what people record: 77% in Turkey, 71% in Israel.
- **More mammals, plants and insects** in Japanese, Chinese, Korean, Russian, Italian, Polish, Ukrainian, Czech and others. Today Japan's names are almost all birds, so a plant or an insect keeps its English name.
- **Search finds more:** typing a name in the region's language finds the species even when you've chosen English names.
- **Some languages will stay thin.** No open source has many names in Hindi, Bengali, Swahili or Māori, for example. Each language in the Names list already says how many species it names, so you can see before choosing.

Nothing changes until you update a region's pack in **Add a region**, which marks it "update available". The names you see today stay the same, unless you choose otherwise (section 4).

## 2. How many species have a name today

I measured every country region that has its own language, 192 of them. The measurement used the pack builder's own rules, the Backbone file and December's species counts, so the results match the packs. (US states, Canadian provinces and Australian states are left out, because only Quebec and New Brunswick have a language other than English, and docs/31 measured those.)

"Records" weighs each species by how often it's recorded there, so it's close to what you'd see in your own sightings.

| Region | Language | Share of records with a name | Birds with a name |
|---|---|---:|---:|
| Germany | German | 92% | 97% |
| France | French | 86% | 98% |
| Mexico | Spanish | 71% | 96% |
| Brazil | Portuguese | 69% | 94% |
| Italy | Italian | 58% | 97% |
| Poland | Polish | 53% | 90% |
| China | Chinese | 43% | 92% |
| Japan | Japanese | 35% | 95% |
| Russia | Russian | 35% | 96% |
| South Korea | Korean | 12% | 0% |
| Ukraine | Ukrainian | 10% | 23% |
| Ireland | Irish | 10% | 0% |
| Croatia | Croatian | 5% | 0% |
| Romania | Romanian | 5% | 1% |
| New Zealand | Māori | 4% | 4% |
| Israel | Hebrew | 3% | 0% |
| Turkey | Turkish | 3% | 1% |
| Greece | Greek | 3% | 0% |
| Vietnam | Vietnamese | 2% | 0% |
| Kenya | Swahili | 1% | 0% |
| India | Hindi | 0% | 0% |

**What's missing, by kind:**
- **Where birds are named** (Japan, China, Italy, Poland, Russia), mammals, plants and insects mostly aren't. In Japan, birds have names but plants and insects have none, and those are half of the records.
- **Where birds aren't named** (Korea, Greece, Turkey, Israel, India, Indonesia, Kenya), nearly nothing is, and birds are most of the records: 77% in Turkey and 93% in India.
- **The reason:** the Backbone's bird names in other languages come from the IOC's multilingual list of 2021 (version 11.2), as GBIF imported it. That copy has no Korean, Greek, Turkish or Hebrew. The current IOC list is version 15.2.

## 3. The sources

### 3.1 The IOC multilingual bird list, version 15.2

- **What:** the IOC World Bird List's names in many languages, one file (Excel, 7.8 MB). It's updated twice a year.
- **Licence:** Creative Commons Attribution 3.0. Thicket must credit it.
- **Why:** birds are most of what people record, and Thicket already prefers the IOC list's names for birds (docs/31). This would simply use the current list instead of the 2021 copy inside the Backbone.
- **Not known yet:** which languages it has. Its website doesn't list them, and the file needs downloading to see (step 1).

### 3.2 Catalogue of Life (the "Extended Release")

- **What:** the world's main list of species, with 2,038,478 common names. GBIF made it its own taxonomy in 2026, in place of the Backbone, which GBIF says will never be updated again. Updated monthly; the latest is 20 November 2026.
- **Licence:** Creative Commons Attribution (CC BY). Thicket must credit it.
- **How it compares** (names for anything, from species to whole families):

  | Language | Backbone (2023) | Catalogue of Life (Nov 2026) |
  |---|---:|---:|
  | Korean | 2,121 | 38,471 |
  | Turkish | 2,751 | 29,311 |
  | Hebrew | 961 | 11,436 |
  | Greek | 3,153 | 6,151 |
  | Japanese | 27,558 | 101,784 |
  | Chinese | 25,895 | 140,942 |
  | Russian | 15,037 | 98,890 |
  | Ukrainian | 2,127 | 24,541 |
  | Croatian | 1,273 | 13,281 |
  | Serbian | 1,127 | 10,446 |
  | Polish | 15,117 | 37,952 |
  | Italian | 20,667 | 35,146 |
  | Thai | 2,928 | 18,778 |
  | Arabic | 5,813 | 18,692 |
  | Persian | 594 | 4,024 |
  | Irish | 199 | 2,321 |
  | Hindi | 513 | 1,259 |
  | Māori | 260 | 1,378 |
  | Malay | 11,692 | 2,929 |
  | Swahili | 1,344 | 882 |

  Most languages get several times as many names. Malay and Swahili have fewer, so the Backbone's names stay too.
- **Matching species:** Catalogue of Life gives species new identifiers, while the packs use the Backbone's. GBIF publishes a table from one to the other; otherwise scientific names match nearly always. Step 1 checks which works.

### 3.3 Wikidata

- **What:** the free database behind Wikipedia. Species there have a "common name" field, with about 800,000 names in its 80 best-covered languages.
  - The most: Chinese 213,000 (with its variants), Spanish 32,000, Norwegian 47,000, Finnish 31,000, Dutch 31,000, German 29,000, French 25,000, Korean 23,000, Portuguese 23,000, Czech 21,000 and Japanese 17,000.
  - Few: Hebrew 504, Greek 305, Turkish 1,384, and fewer than 140 each in Hindi, Swahili and Māori.
- **Licence:** public domain (CC0). No credit is required, but Thicket would give one.
- **Matching species is exact:** 3.3 million Wikidata entries carry their GBIF Backbone number, the same number the packs use.
- **Worth knowing:** each entry's title in a language's Wikipedia is often its common name ("ニホンジカ" for the Sika Deer). Titles would add many more names, but sometimes they're just the scientific name. Step 1 measures them separately, with samples to look at, before deciding.

### 3.4 Left out

- **iNaturalist** has names in many languages, added by its users. Its terms pages refuse automated reading, so I couldn't check whether its names may be included in Thicket's packs. If you'd like it considered, I can read the terms in the browser with you.
- **Avibase** and most national lists aren't openly licensed, and adding national lists one at a time would take years.

## 4. Choosing one name per language

The rules from docs/31 stay:
1. Birds take the IOC list's name.
2. Other species take the name most sources agree on.
3. Ties go to national lists, then the IOC list, then the rest.
4. Names are tidied, written the way the region writes the language (Chinese characters, no Latin letters in Japanese), and capitalised as the language does.

**New sources can be used in two ways:**
- **A. Only to fill gaps (my recommendation).** A species that has a name in that language today keeps it. A new source gives a name only where there's none. The names you see now never change, and only new names need checking.
- **B. Every source counts.** All sources vote together. Names would change where newer sources disagree with the Backbone. Possibly better, but changes everywhere would need reviewing, and they'd surprise anyone who has already chosen a language.

**Birds and the newer IOC list:** a bird whose IOC name has changed since 2021 would take the current one. That follows the existing rule ("birds take the IOC list's name"), but it does change some names you see now. Step 1 lists every bird whose name would change, per language, for you to look at.

**Search is different:** names for search (up to 3 per language) can come from every source. That doesn't change what you see, only what typing finds.

**Language codes:** Catalogue of Life writes languages with three letters (`kor`), Wikidata with variants (`zh-hans`, `zh-tw`, `nb`). Each is mapped to the codes the regions use (`ko`, `zh`, `no`). Simplified and traditional Chinese are still told apart by their characters (docs/31).

## 5. Building the packs the same way every time

Today the packs run downloads the Backbone file and checks it against its fingerprint (SHA-256), so a rebuild gives the same names.

The new sources change monthly (Catalogue of Life) or daily (Wikidata), so:
- **A new script** (`scripts/build_extra_names.py`) reads the IOC file, Catalogue of Life and Wikidata. It writes one file: each pack species' extra names, by language and source.
- **That file is published as a release file** on GitHub, with its fingerprint, like the Backbone. The packs run downloads it and checks the fingerprint.
- **Updating the names** later means running the script again and publishing a new file. That's a choice made each time, not something that happens on its own.

## 6. What it costs

Step 1 measures each of these on trial packs:
- **Pack size:** each name is a few bytes, and packs are mostly scientific names, families and counts. The 1.13.0 names added 0.4–3% (Belgium, with three languages, 9%).
- **Your data file:** each searchable name goes into two search indexes. With 14 regions the file is 420 MB today. I expect a few percent more.
- **Adding or updating a region:** a little longer, in proportion.
- **The packs run** reads three more sources: a few more minutes on GitHub.

## 7. In the app

- **No change is needed** for the names themselves. Packs keep the same format, so older Thicket versions install them as before.
- **Credits:** Settings shows "GBIF.org and the GBIF Backbone Taxonomy, CC BY 4.0" for packs, written into Thicket. The IOC list and Catalogue of Life ask to be credited too.
  - So Thicket 1.17.0 would show each pack's credit from the pack list itself. A later change of sources then needs no new version.
  - The website's help says where names come from. That page gets the new sources and counts.
- **Older versions** would still show only GBIF's credit. To keep the credit right, 1.17.0 comes out before the new packs are published. Older versions show GBIF's credit only; the website gives the full one.

## 8. Steps

| Step | What | Then |
|---|---|---|
| 1 | **Download and measure.** The IOC file (7.8 MB), Catalogue of Life's November release (I'll find its size first) and Wikidata's species names (tens of MB, through its query service). Count how many of each region's species gain a name, by source and kind. Trial packs for 12 regions: Japan, China, South Korea, Israel, Turkey, Greece, Italy, Poland, Ukraine, Croatia, Kenya and India. For each, a review page of its 40 most recorded species, every bird whose name would change, and samples of Wikipedia titles. | I ask before downloading. Then a report, and your choices |
| 2 | **The builder.** The extra-names script, the rules in section 4, tests on made-up data, and the deliberate breaks as before. | A report, and your OK |
| 3 | **Thicket 1.17.0.** Credits from the pack list, help page, changelog, a local build. | I ask before committing, pushing and tagging |
| 4 | **The packs run** with the extra names, and checking the published packs in the app. | I ask before starting it |

Downloads go to `local_data/` on drive E:, which is never put on GitHub.

## 9. Your choices

1. **Gaps only, or every source counts** (section 4)? I recommend **gaps only**: the names you see now stay, and only new ones need checking.
2. **Birds: the current IOC list's names**, even where they differ from today's (you'd see the list of changes in step 1 before anything is published)? I recommend **yes**: it's the rule Thicket already follows, just with a newer list.
3. **iNaturalist:** leave it out, or should I read its terms with you first?
4. **Go ahead with step 1?** That starts with me asking before each download.

## 10. Not in this plan

- **Moving the packs to Catalogue of Life's taxonomy.** GBIF has replaced the Backbone with it, and GBIF's downloads now use its identifiers by default. The packs still ask for the Backbone's identifiers, which GBIF says keeps working. A full move would change every pack species' identifier, which your sightings refer to, so it needs its own plan. This plan takes only names from Catalogue of Life, which doesn't affect that.
- **Welsh, Scottish Gaelic and Irish names for the UK list.** The UK's species come from the Natural History Museum's list, not a pack, and it has no Names choice. Catalogue of Life has 20,764 Welsh names, so it's possible, but it's a different piece of work. Say if you'd like a plan for it.
- **Thicket's own words** (menus, buttons, help) stay in English.

## 11. Step 1 results (16 Dec)

### 11.1 What was downloaded

All of it is in `local_data/names/`, which never goes on GitHub.

| Source | Size | What's in it | On pack species |
|---|---|---|---|
| IOC multilingual list 15.2 | 5.4 MB (the website said 7.8) | 11,227 birds in 45 languages | 9,807 birds |
| Catalogue of Life XR, 20 Nov 2026 | 1.26 GB | 2 million common names, 1.5 million of them in the regions' languages | 199,383 species |
| Wikidata's common names | 27 MB | 800,496 names | 456,698 names |
| Wikipedia titles, 15 languages | 30 MB | only the trial regions' languages, for now | 399,000 titles (261,000 Chinese) |

- **Matching** is by scientific name, or by a synonym the Backbone knows. A name is used only when exactly one pack species matches, never a guess between two.
  - Catalogue of Life doesn't carry GBIF's numbers, so it's matched this way too, within the same kingdom.
- **IOC's newer languages** cover their own country's birds: Greek 516 species, Korean 567, Hebrew 1,154, Romanian 414. The older ones cover nearly all 11,227.
- **Wikidata** came through QLever, a public copy of Wikidata run by the University of Freiburg, one query at a time with pauses. It asked me to slow down 9 times, and I waited each time.

### 11.2 How many more records get a name

The share of a region's records that show a name in its language, adding one source at a time (gaps only):

| Region | Language | Today | + IOC 15.2 | + Catalogue of Life | + Wikidata | + Wikipedia titles | Birds renamed |
|---|---|---:|---:|---:|---:|---:|---:|
| Japan | ja | 35% | 37% | 81% | 82% | 87% | 20 |
| China | zh | 43% | 46% | 67% | 87% | 91% | 188 |
| Taiwan | zh | 72% | 73% | 94% | 96% | 96% | 39 |
| South Korea | ko | 12% | 41% | 83% | 86% | 90% | 0 |
| Israel | he | 3% | 71% | 93% | 93% | 96% | 2 |
| Israel | ar | 20% | 72% | 85% | 85% | 92% | 98 |
| Turkey | tr | 3% | 78% | 90% | 90% | 91% | 1 |
| Greece | el | 3% | 50% | 72% | 72% | 73% | 0 |
| Italy | it | 58% | 59% | 79% | 80% | 80% | 2 |
| Poland | pl | 53% | 54% | 82% | 84% | 89% | 1 |
| Ukraine | uk | 10% | 42% | 75% | 76% | 81% | 25 |
| Croatia | hr | 5% | 59% | 76% | 76% | 80% | 0 |
| Kenya | sw | 1% | 1% | 16% | 16% | 18% | 0 |
| India | hi | 0% | 0% | 27% | 27% | 59% | 0 |
| India | bn | 0% | 0% | 61% | 61% | 75% | 0 |
| India | ta | 0% | 0% | 72% | 73% | 90% | 0 |
| Russia | ru | 35% | 35% | 80% | 81% | 81% | 62 |
| Romania | ro | 5% | 51% | 59% | 60% | 60% | 1 |
| Bulgaria | bg | 0% | 83% | 87% | 87% | 87% | 0 |
| Serbia | sr | 0% | 65% | 76% | 76% | 76% | 0 |
| Indonesia | id | 3% | 42% | 52% | 52% | 52% | 0 |
| Vietnam | vi | 2% | 2% | 32% | 33% | 33% | 0 |
| Iran | fa | 0% | 56% | 60% | 60% | 60% | 0 |
| Ireland | ga | 10% | 10% | 53% | 58% | 58% | 0 |
| New Zealand | mi | 4% | 4% | 55% | 55% | 55% | 0 |
| Brazil | pt | 69% | 71% | 78% | 78% | 78% | 0 (see 11.3) |
| Portugal | pt | 77% | 78% | 87% | 87% | 87% | 297 |
| Mexico | es | 71% | 72% | 86% | 86% | 86% | 0 |
| France | fr | 86% | 86% | 94% | 95% | 95% | 19 |
| Germany | de | 92% | 92% | 96% | 96% | 96% | 84 |

- **Across all 192 regions and their languages:** 63.8% of records show a local name today, 83.7% with IOC 15.2, Catalogue of Life and Wikidata, and 85.6% with Wikipedia titles too.
- **Of the 84 languages,** 64 name fewer than half the records today. Afterwards, 32 do. Still low: Swahili, Vietnamese, Malay, Urdu, Burmese and the Pacific languages, which the sources have few names in.
- **Catalogue of Life gives the most, especially beyond birds.** Share of species named, today → with everything:
  - Japan's mammals 1% → 95%, plants 0% → 62%.
  - South Korea's insects 2% → 75%.
  - Poland's plants 9% → 65%.
- **Birds come mostly from IOC 15.2.** In South Korea, Israel, Turkey, Greece and Croatia, almost no bird has a name today; afterwards 93–99% do.

### 11.3 Birds whose name changes

Taking IOC 15.2's names changes 5,120 shown names across all regions (a language's change counts once in every region that speaks it). Mostly they're:
- **Spelling and characters:** simplified characters in China (小鵐 → 小鹀), German spelling (Bläßhuhn → Blässhuhn), Dutch IJ (Ijsvogel → IJsvogel), Russian (камышевка → камышовка).
- **Splits:** names that now match Thicket's English name, which already follows IOC. *Bubulcus ibis* is "Western Cattle Egret" in English, and becomes 西方牛背鷺 in Chinese instead of plain 牛背鷺.
- **Lists renamed:** IOC's German names follow the newer German list (Großer Brachvogel → Brachvogel, Dunkler Wasserläufer → Dunkelwasserläufer).

**Problems found:**
1. **Brazil.** Outside Portugal, IOC 15.2's Portuguese column now has longer names, which aren't the ones Brazilian birders use: bem-te-vi → bem-te-vi-de-coroa, pardal → pardal-de-telhado, urubu → urubu-preto. Today's are the short names from IOC's 2021 list. 379 of Brazil's birds would change.
   - The table above already treats Brazil like Spanish in Latin America: today's names stay, and IOC 15.2 only fills gaps. That's choice 1.
2. **Hong Kong and Macao.** IOC's Traditional Chinese column now mostly uses Taiwan's names. Taiwan's 39 changes look right, but 30 of Hong Kong's would change to Taiwan's (白胸翡翠 → 蒼翡翠, 燕雀 → 花雀).
3. **One wrong cell.** IOC 15.2 gives Medium Egret (*Ardea intermedia*) the Traditional Chinese name of Capped Heron, 藍嘴黑頂鷺. Step 2 would keep a short list of known wrong cells, with a test, and leave those species with today's name.
4. **My own mistake, fixed.** My first count gave both Chinese columns to Taiwan, so mainland names won some ties there. Now each column goes only where its characters are used, as the builder already does for other sources.

**For step 2:** if IOC 15.2's names were simply added to the old ones, the old ones would usually still win, because more sources agree with them ("Großer Brachvogel" has six). So the builder must *replace* the 2021 list's names with 15.2's.

### 11.4 Wikipedia titles

- **In most languages the titles are real common names:** Japanese and Korean plants (イロハモミジ, 찔레꽃), Polish and Ukrainian trees (Dąb szypułkowy, Дуб звичайний), Bengali and Tamil birds.
- **But some only spell out the scientific or English name in another alphabet:**
  - हिमेंटोपस हिमेंटोपस is "Himantopus himantopus";
  - लिटिल कॉर्मोरेंट is "Little Cormorant".
  - In Hindi, that's more than half of them.
- **A filter catches these.** Each letter's Unicode name says how it sounds ("DEVANAGARI LETTER MA"), so a title's consonants can be compared with the scientific and English names. Titles that match are left out:
  - 1,419 in Hindi;
  - 261 in Italian, where the title is often just the scientific name again;
  - 69 in Japanese (ヘテロシグマ・アカシオ);
  - few elsewhere.
- **Short names are kept:** 4 consonants or fewer. Those are often where the Latin came from (サザンカ gave *Camellia sasanqua* its name).
- **A title left out costs nothing** compared with today: that species simply has no local name, as now.
- **With the filter,** India's Hindi goes from 27% to 59% of records (72% without it).
- **Only the trial regions' 15 languages were fetched.** If titles are used, step 2's names file fetches them for every region's languages.

### 11.5 Also found

- **Serbian:** IOC's names are in Latin letters. Catalogue of Life has 8,479 in Latin letters and 1,967 in Cyrillic. Unless you say otherwise, Serbian keeps Latin letters only, so one pack doesn't mix two alphabets.
- **Pack size, estimated** from the published packs:
  - Most grow 1–3% (Germany 1.6%, France 3.1%).
  - Belgium and Switzerland about 6%, Japan 9%, China 11%.
  - Real sizes come with the builder in step 2.
- **No installable trial packs yet.** Step 1 made review pages instead; real packs need step 2's builder.

### 11.6 The review page

`build/more-names-trial.md` (on your PC, never on GitHub) covers the 12 trial regions plus Brazil. For each one:
- the coverage table;
- the 40 most recorded species, each name with where it comes from;
- every bird whose name would change;
- Catalogue of Life's names for species that aren't birds;
- Wikipedia titles used, and those left out.

### 11.7 Your choices

**Answered 16 Dec:** yes to all three, with the filter.

1. **Brazil, Hong Kong and Macao:** keep today's bird names there, with IOC 15.2 only filling gaps, as for Spanish in Latin America? I recommend **yes**: IOC's columns now follow other countries' usage there.
2. **Wikipedia titles:** use them with the filter, use all of them, or leave them out? I recommend **with the filter**.
3. **Go ahead with step 2** (the builder)?

## 12. Step 2 results (16 Dec)

### 12.1 What was built

**The names script** (`scripts/build_extra_names.py`) reads the three sources and writes one file, `build/extra-names.jsonl.gz` (24.5 MB):
- **Each name is matched to one GBIF species**, by its scientific name or an older one. A name that could be two species is left out, never guessed. So is a bird the IOC list has split since 2021: none of its new names is sure to fit GBIF's species.
- **Wikidata's answers** are kept in `local_data/names/wikidata` (81 MB). The script asks only for what's missing: one question at a time, half a minute apart, waiting as long as the server asks.
- **Wikipedia titles** that only spell out a Latin or English name are left out: 120,363 of them, in all languages.
- **The same sources give the same file, byte for byte.** It records each source's fingerprint (SHA-256) and the credit line for the packs.

**The builder** (`scripts/build_species_packs.py --extra-names FILE`):
- **Today's names stay.** Birds take the IOC list's current name, except in Brazil, Hong Kong and Macao.
- **Gaps are filled** by the IOC list first, then Catalogue of Life and Wikidata together (the name most of them agree on), then Wikipedia titles.
- **Spanish in Latin America:** the IOC list's names join the second group, as you chose in docs/31.
- **Serbian** names are in Latin letters only.
- **Search names from the new sources** must be written the region's way, as shown names already are: no traditional Chinese in China.
- **The pack list's credit** names the new sources, and the list records the names file's fingerprint.

**The packs run** downloads the names file and checks its fingerprint. Until the file is published (step 4), its address is empty and packs are built as before.

**Tests:** 31 new ones on made-up data; all 1,029 pass. 27 deliberate breaks, each caught by a test.

### 12.2 More names, every region

Across all 194 regions with languages, **64.4% of records have a name in the region's language today, 87.5% with the new sources** (step 1 estimated 85.6%). 64 of 84 languages are under half today; 24 afterwards.

| Language | Today | New | | Language | Today | New |
|---|---|---|---|---|---|---|
| Chinese | 63% | 93% | | Russian | 39% | 89% |
| Japanese | 35% | 87% | | Ukrainian | 10% | 81% |
| Korean | 12% | 90% | | Croatian | 5% | 79% |
| Arabic | 27% | 88% | | Serbian | 0% | 70% |
| Hebrew | 3% | 96% | | Italian | 44% | 70% |
| Turkish | 3% | 90% | | Hindi | 0% | 59% |
| Greek | 2% | 75% | | Indonesian | 3% | 58% |
| Polish | 53% | 89% | | Vietnamese | 2% | 51% |
| Portuguese | 71% | 81% | | Swahili | 1% | 16% |

(Shares of records, over every region that uses the language.)

502,432 gaps are filled: species, language and region. Catalogue of Life and Wikidata fill 415,923, Wikipedia titles 71,746 and the IOC list 14,763.

### 12.3 Names that change

**Nothing changes for species that aren't birds.** For birds, **5,016 names change** to the IOC list's current ones. None change in Brazil, Hong Kong or Macao. (After your choices: 3,837, with none in Portuguese-speaking Africa or Timor-Leste either. See 12.9.)

| Language | Changes | Where |
|---|---|---|
| Arabic | 1,821 | About 20 countries, 70–100 each. Mostly the article dropped (الهدهد → هدهد), some new names (Egypt's أبو قردان, the Cattle Egret, → بلشون الماشية) |
| Portuguese | 1,477 | Angola 445, Mozambique 325, Portugal 298, Guinea-Bissau 197, Cabo Verde 78, Timor-Leste 74, São Tomé 60 |
| French | 681 | Mostly central and west Africa: newer taxonomy ("Prinia" → "Apalis"), spellings ("Ruwenzori" → "Rwenzori"), a typo fixed ("Élanion blac") |
| Chinese | 346 | China 160, Malaysia 94, Singapore 54, Taiwan 38 |
| Russian | 198 | Russia and Central Asia |
| German | 163 | Germany 78, Belgium 46 ("Ziegenmelker" → "Nachtschwalbe") |
| 18 others | 330 | 59 Dutch, 58 Spanish, 48 Danish... |

Step 1 showed you only the trial regions' changes. Arabic outside Israel, Portuguese in Africa and French in Africa are new to you here. The review page (12.7) lists every change.

**One fix touches today's names:** 50 shown names (China, Malaysia, Singapore) and the search names of 138 species (in China's and Taiwan's packs alone) contain a character no font has: a private character some Chinese lists use for a rare one (橙翅噪鶥 followed by an empty box). They're never used now. Most of those birds then show the IOC list's simplified name (橙翅噪鹛).

### 12.4 Trial packs

Today's published packs for 19 regions, rebuilt with the new names:
- **Today's names come out the same** as in the published packs for every species, except the names with an empty box above and one Spanish fish (a name the builder asks GBIF's website for, which this offline check skips).
- **All 19 install** with Thicket's own code (`scripts/check_species_packs.py`).

| Pack | Today | New | |
|---|---|---|---|
| Taiwan | 1.52 MB | 1.94 MB | +27.5% |
| China | 3.63 MB | 4.50 MB | +24.1% |
| South Korea | 1.34 MB | 1.60 MB | +19.2% |
| Czechia | 1.14 MB | 1.29 MB | +13.2% |
| Finland | 2.30 MB | 2.56 MB | +11.2% |
| Poland | 1.83 MB | 2.01 MB | +9.4% |
| Germany | 3.60 MB | 3.76 MB | +4.4% |
| Italy | 2.75 MB | 2.83 MB | +2.9% |
| Sweden, Kenya, New Zealand | | | under 1% |
| All 19 | 39.8 MB | 42.9 MB | +7.6% |

Most growth is real names: China's pack today has a Chinese name for 4% of its species, 63% with the new sources. **Your data file** grows by the same kind of share: a region's species take 9.5 MB more with China's new pack (+16%), 5.1 MB with Taiwan's, 2.2 MB with Germany's and about nothing with Sweden's.

### 12.5 Found and fixed

- **German names mistaken for English.** 147 GBIF lists named after a mammal family ("Bovidae", "Pteropodidae") call names in other languages English. The title filter then left out real names like "Buntbock" and "Pécari du Chaco". It no longer counts those lists as English. (Today's packs also show some of these as extra English names: fixed in section 13.)
- **A new IOC name that can't be shown** ("wróbel (zwyczajny)" with its brackets, or a name with a traditional character in China) no longer replaces today's name.
- **Names with a character no font has** are dropped from all sources; invisible marks are taken out.
- **Search names in the other Chinese script** were a third of China's new search names. They're left out (only from the new sources).
- **My own slip:** my first run of the names script used an older version of the filter. Everything above is from the final version.

### 12.6 What it doesn't do yet

- **The names file isn't published**, and no pack uses it yet. That's step 4.
- **Thicket still shows only GBIF's credit.** Step 3 (1.17.0) shows each pack's credit from the pack list.

### 12.7 The review page

`build/more-names-step2.md` (on your PC, never on GitHub) lists, region by region, every bird whose name would change, with today's name and the new one. Updated on 17 December for your choices: 3,837 changes.

### 12.8 Your choices

1. **Portuguese-speaking Africa and Timor-Leste** (1,179 bird names): take the IOC list's current names as built, or keep today's as in Brazil, with the current list only filling gaps?
2. **The other changes** (Arabic, French, Portugal, Chinese...): go ahead as you chose, or keep any other region's names?
3. **Go ahead with step 3** (Thicket 1.17.0)?

**Your answers (17 Dec):** keep today's names there; the other changes are OK; yes.

### 12.9 Your choices, applied (17 Dec)

- **The builder:** Angola, Mozambique, Guinea-Bissau, Cabo Verde, São Tomé and Príncipe and Timor-Leste joined Brazil, Hong Kong and Macao in `IOC_2021_KEPT`. Portugal is now the only region on the current list's Portuguese names. Its column there is Portugal's own.
- **Bird names that change:** 3,837 (was 5,016). The 1,179 in those six regions are all gone, and nothing else changed: every other region's shown names are the same as in 12.3.
- **No names lost:** the current list still fills the gaps there. Gaps filled stay at 502,432, and the share of records with a Portuguese name in those regions is the same as step 2 measured.
- **Checks:** the test now covers all seven Portuguese-speaking regions and Portugal. 5 deliberate breaks, all caught (one is step 2's list, without Africa).
- **Found while checking:** against today's published packs, Germany's and Spain's packs now differ in 97 and 27 species' search names. That's the family-list fix (section 13): it adds names like "Reh", "Feldhase", "Maulwurf", "Corzo" and "Gamo". The shown names stay the same.

## 13. Found along the way: French and German names called English (17 Dec)

### 13.1 The problem

GBIF has 147 lists named after a family ("Bovidae", "Pteropodidae"). All but one are mammal lists. Each gives a species its English, French, German and Spanish names, in that order, then sometimes more names, and calls them all English. You can see it in how often each place agrees with another source's English name:

| Place in the list | Same as another source's English name | Looks French, German or Spanish |
|---|---|---|
| 1st | 66% | 1% |
| 2nd to 4th | 2–3% | 55–74% |
| 5th and later | 50–56% | 1% |

- **Today's packs show French and German names as extra English ones.** South Africa's Smith's Bush Squirrel has "Ecureuil de Smith" and "Smith-Buschhérnchen".
- **A real local name the same as one of them is left out of search:** "Pipistrelle commune" in France, "Reh" in Germany.
- The one list that isn't a mammal one, "Alpheidae" (snapping shrimps), is in English, with one or two names a species.

### 13.2 Rules tried

On all 318 packs, with today's names:

| Rule | Shown English names that change | Species whose other English names change |
|---|---|---|
| Ignore the lists completely | 118, and 148 species lose their only name | about 4,100 |
| Skip each species' 2nd to 4th names | 6 | 3,672 |
| **The same, unless another source gives that name too** | **none** | **3,627** |

Ignoring the lists completely would call the Llama "Guanaco", another species: their English names count as votes for the name to show.

### 13.3 What the builder does now

- **The third rule** (`only_english()` in the builder), used when it reads GBIF's names. It leaves out 13,086 names.
- **No shown English name changes** in any pack.
- **3,627 species lose foreign names** from their other English names. The Eastern Grey Kangaroo gets "Great Grey Kangaroo" and "Forester" in place of "Grand Kangourou" and "Canguro gris oriental".
- **284 species gain real local search names:** "Pipistrelle commune" in France, "Reh" in Germany, Austria and Switzerland, "Ciervo" in Spain. Shown local names don't change.
- **Tests:** 3 new ones, with invented names. 9 deliberate breaks, all caught.
- **Not fixed:** in about 1% of species a list's order is shifted (the Levant Mole's starts with the Spanish "Topo oriental"). The lists' scanning mistakes stay too ("Northern Bown Bandicoot", "Red ole").

### 13.4 The names script keeps ignoring these lists

- **The same rule made the names file worse.** Tried in the names script's title filter, it left out 120 more Wikipedia titles, and about 95 of them were real local names: Malay "Harimau" (the tiger), Afrikaans "Blouwildebees", Malagasy "Fosa", "alpaca" in Spanish, Dutch and Portuguese. The lists' later names include local names that English books use too.
- **The two ask different questions.** The builder asks "can this be an English search word?"; the filter asks "is this name only English?". So the names script ignores these lists completely, as before. It takes which lists they are from the builder (`FAMILY_LIST`), so the two can't drift apart.
- **The names file is unchanged** (SHA-256 983fce44…), so the numbers in sections 11 and 12 stand.
- **Tests:** 2 deliberate breaks, both caught.

### 13.5 When packs change

At the next packs run (step 4), together with the newer names.

## 14. Step 3 results (17 Dec)

### 14.1 What was built

- **The pack list gains `credits`:** short texts Thicket shows word for word. GBIF's comes first, then the newer names' sources: "IOC World Bird List, multilingual version, CC BY 3.0", "Catalogue of Life, CC BY 4.0", "Wikidata, CC0". The long `citation`, with its links, stays for the website.
- **The names file carries its sources' credits**, and the builder adds them to the pack list. Its names are unchanged; its SHA-256 is now 802817c5….
- **Thicket 1.17.0 keeps each pack's credits** when it installs the pack (data file version 12). Settings › Data › Species list and About show each source once. A pack installed before 1.17.0, or from a list without credits, keeps GBIF's credit.
- **Thicket only shows short plain texts:** at most 10, each up to 200 characters, on one line, with no markup. Anything else, and the packs are credited to GBIF alone, as before.
- **The pack checker** fails a packs run whose credits Thicket wouldn't show, or one that uses newer names without crediting them.

### 14.2 Checks

- **Tests:** 15 new ones; all 1,047 pass. 18 deliberate breaks, all caught.
- **The update when 1.17.0 first starts**, on invented libraries: 2.3 s with the UK list (86 MB), 16 s with ten regions (433 MB). Nearly all of it is the usual safety copy.
- **Local build:** the smoke test passed (7.1 s, map drawn), and the new data file version is in the app folder.

### 14.3 Held for step 4

- **The website's help page** will name the new sources. The website goes live with every push to GitHub, so that change waits until the packs with the new names are published. The draft, for the "names" section's first bullet:

  > The names come from GBIF, the IOC World Bird List, Catalogue of Life and Wikidata. Some languages have many and others only a few. If there are none yet in your region's languages, Settings says so. Thicket 1.17.0 and later credit each source in Settings.

### 14.4 Settled from 12.8 (17 Dec)

- **Portuguese-speaking Africa and Timor-Leste** keep today's bird names, and **the other bird name changes** go ahead: 12.9.

## 15. Step 4 results (24 Dec)

The names file and the packs were published on 17 December (`names-2026-12-17`, `packs-2026-12-3`), and the help page on 18 December.

**Checked in two throwaway libraries,** each with the UK list and one region. Thicket's own code added the 5 December pack, then downloaded the 17 December one from GitHub and updated:

| | South Korea | Germany |
|---|---:|---:|
| Species named in the region's language, before | 792 | 14,726 |
| After | 13,528 | 19,731 |
| Names that changed | 0 | 78 |
| Names lost | 0 | 0 |

- **Germany's 78 changes** are all birds, and all on the review page approved on 17 December (12.9).
- **60 test sightings in each** were identical afterwards, in every column. The region and its names choice were kept.
- **The new names show and can be searched:** 30 of 30 tried in each.
- **Settings** credits GBIF, the IOC World Bird List, Catalogue of Life and Wikidata.

**One line in Settings changed,** for the next release. "GBIF has no species names in Swahili for Kenya yet" is now "Kenya's species pack has no names in Swahili yet": names come from four sources, and a pack added before 17 December may lack names that the newer one has.
