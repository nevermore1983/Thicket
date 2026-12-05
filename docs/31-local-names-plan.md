# Species names in a region's own language: plan

**Date:** 5 December 2026. **Target:** Thicket 1.13.0.

Today every region's species have English names. Packs also carry up to three local-language names per species (`ln`), but only for searching: in France, typing "rougequeue noir" finds Black Redstart, which is still shown as "Black Redstart".

This plan lets you choose to see a region's species in its own language: "Rougegorge familier", "Rotkehlchen", "ヨーロッパコマドリ". Thicket's own words (menus, buttons, help) stay in English.

**Your choices (5 Dec):**
- **Per region.** Settings › Region gets a **Names** choice for the region you're in: English, or one of its languages. Belgium offers French, Dutch and German. Each region remembers its own choice. English stays the default, so nothing changes until you choose.
- **The other name in the profile and picker.** Lists, the calendar and the map show one name. The species profile and the species picker's suggestions also show the other name: "Rougegorge familier", with "Robin" underneath.
- **Exports use the name shown**, as they already do with each region's own English names. The scientific name is always in them too.

---

## 1. What you get

- **France, Names: French.** The sightings list says "Rougegorge familier", "Merle noir" and "Pie bavarde". The profile shows "Robin" underneath, and typing "robin" still finds it.
- **A species with no name in that language keeps its English name**, or its scientific name if it has none. Most insects have neither, as now.
- **Search is unchanged:** English, local and scientific names all find a species.
- **Switching region** shows that region's choice. The UK always shows the UK list's names.

## 2. How many species get a name

Measured in the published packs (packs-2026-12). "Records" weights each species by how often it's recorded, so it's close to what you'd see in your own sightings:

| Pack | Species with a local name | Birds | Mammals | Plants | Share of records |
|---|---:|---:|---:|---:|---:|
| Belgium | 59% | 99% | 90% | 74% | 97% |
| Netherlands | 43% | 97% | 75% | 47% | 94% |
| Sweden | 36% | 98% | 88% | 65% | 95% |
| Germany | 27% | 97% | 49% | 53% | 91% |
| Switzerland | 38% | 99% | 89% | 69% | 89% |
| France | 12% | 98% | 52% | 30% | 83% |
| Quebec | 27% | 99% | 63% | 83% | 98% |
| Spain | 7% | 95% | 78% | 10% | 78% |
| Mexico | 10% | 94% | 41% | 8% | 69% |
| Brazil | 12% | 91% | 20% | 13% | 67% |
| Italy | 5% | 95% | 69% | 9% | 57% |
| China | 5% | 92% | 25% | 2% | 44% |
| Japan | 16% | 91% | 11% | 2% | 39% |
| Kenya | 2% | 0% | 4% | 1% | 1% |

- **Europe and Quebec:** nearly everything people record has a name.
- **Latin America:** about two thirds.
- **Japan and China:** mostly birds. GBIF has few Japanese or Chinese names for plants and insects.
- **Kenya, and much of Africa and Asia:** GBIF has almost no names in Swahili, Hebrew, Hindi and many other languages. Those regions keep English. Each language in the Names list says how many species it names ("French: 7,450 species"), so you can see before choosing.

## 3. Choosing one name per language (the pack builder)

GBIF often has several names in a language for one species, from different sources. Measured in the Backbone, for the Robin in French:
- "Rougegorge familier": 3 sources (the IOC list, EUNIS and the Belgian list);
- "Rougegorge": 1 source (the IUCN Red List).

**The rule** is the one English names already use (docs/28 step 2), per language:
1. **Birds take the IOC multilingual list's name**, as their English names do. The exception is Spanish in Latin America and the Caribbean (your choice in step 1, below).
2. Otherwise, **the name most sources agree on**. Capitals don't matter for counting: "merle noir" and "Merle noir" are one name.
3. Ties go to the most trusted source:
   - **national lists first** (Sweden's Dyntaxa, Germany's animal list, Belgium's list, Brazil's flora);
   - **then the IOC multilingual bird list;**
   - **then everything else;**
   - **then the name listed most often.** For the Minnow, two sources list 18 French names each. "Vairon" appears six times, "Amarante" twice.
4. **Names are tidied.**
   - Lists like "pombo-doméstico / pombo-das-rochas" and notes in brackets are left out.
   - The first letter is a capital: "Rougegorge familier".
5. **Capitals as the language writes them** (step 1 found many names copied in Title Case):
   - Ordinary words are written small when the language's names write them small: "Mirlo Común" (the IOC list's Spanish) becomes "Mirlo común". This is measured: careful writers put them small 95–100% of the time in Spanish, Portuguese, Catalan, Dutch and French.
   - Places and people after "de", "du" or "van" get a capital when names clearly write them so, and no name starts with that word: "Bernache du canada" becomes "Bernache du Canada", but "Buis de sapin" stays.
   - Left as written: German nouns ("Großer Brachvogel"), French bird names, which follow CINFO's list ("Grand Cormoran"), and words with a capital inside ("Busard Saint-Martin", "IJsvogel").
6. **A species with no name in a language takes one from its older scientific names**, if only the genus changed: the Wigeon's French, Dutch and Japanese names are under *Anas penelope*. Synonyms that change the species' own word are left out: GBIF lists the Edible Frog's *Rana esculenta* under the Pool Frog.

**Particular cases:**
- **Chinese** has one language code for both scripts. Thicket tells them apart with two character sets: Taiwan's and Hong Kong's (Big5) and the mainland's older one (GB2312).
  - China, Singapore and Malaysia get simplified names: no character that only traditional Chinese uses (in Big5 but not GB2312). 原鸽, and also 白鹡鸰 and 小䴙䴘, whose bird characters are newer than GB2312.
  - Taiwan, Hong Kong and Macao get traditional names, which fit Big5: 原鴿.
  - Taiwan's names come with the mainland's in brackets: 白頭翁〔白頭鵯〕. The bracket is left out, as are Japanese fish names' older names: ヒナハゼ（イチマツハゼ）.
  - Chinese and Japanese "names" with Latin letters ("Da xióngmāo", "藤黄檀 Teng Huang Tan") or spaces ("美 丽沙鳅") are left out.
- **Spanish and Portuguese** differ between Europe and the Americas: Spain says "Gorrión común" and much of Latin America "Gorrión casero".
  - GBIF records the country for only 3–7% of names, so country alone can't decide.
  - **Your choice (5 Dec):**
    - Spanish in Latin America and the Caribbean takes the name most sources agree on: Mexico gets "Zopilote aura", "Gorrión casero" and "Golondrina tijereta".
    - Everywhere else, birds take the IOC list's names, which for Spanish are Spain's: "Golondrina común".
  - Portuguese is the same either way: no bird differs in Portugal, and one in Brazil.
- **Norwegian** has three codes in GBIF (no, nb, nn). They're offered as one choice, "Norwegian".

**The pack format:** a new field `lp`, one name per language: `{"fr": "Rougegorge familier"}`.
- The `ln` names stay as they are, for searching.
- Older Thicket versions ignore the new field.
- Packs grow by 0.4–3%, and Belgium, with three languages, by 9% (step 1).

## 4. In the app

- **The library (migration 0010):**
  - A table of each region's local names, by species and language.
  - Each region's Names choice.
  - As with every upgrade, a safety copy of your data is made first.
- **Installing a pack** stores its local names, and adds the shown ones to search.
- **Choosing a region's names** works as switching region does now: each species gets the chosen language's name, else its English one, so every screen, export and statistic follows.
- **Settings › Region › Names:** English, then each language of the region that has names, with its count. A pack installed before 1.13.0 has no `lp` names. The row then says to update it in Add a region, which already marks it "update available".
- **The species profile and the picker** show the other name too: the English one when a local name is shown, and the local one when English is.
- **Sorting ignores accents:** "Étourneau sansonnet" sorts with the E's, not after Z. Step 2 measures that this keeps the sightings list fast with 20,000 sightings.
- **Species merged by `link_renamed`** (docs/30) take their local names with them.
- **Scripts other than Latin:** Chinese, Japanese, Korean, Arabic, Hebrew, Thai and others. Step 2 checks they display properly in lists, the profile, the calendar and the map (Windows has fonts for all of them).

## 5. Steps

1. **The builder and a trial. Done (5 Dec).**
   - One name per language (section 3), with tests on made-up data.
   - Trial builds of France, Belgium, Germany, Spain, Mexico, Brazil, Portugal, Japan, China, Taiwan and Quebec from download 0002116 (no new GBIF download needed).
   - **You:** look at each trial pack's 40 most recorded species, and choose the Spanish/Portuguese rule.
2. **The app. Done (5 Dec).** Migration, install, the Names choice, the profile and the picker, sorting, scripts, tests. Speed checked with the benchmark.
3. **Publish the packs. Done (5 Dec).** The packs run, as before. I'll ask before pushing the tag.
4. **Release Thicket 1.13.0.** The changelog, README, website and help.
   - **Ready (5 Dec):**
     - **The changelog** covers the Names choice, the other name in the profile and picker, search, sorting, where the names come from (with counts from the published packs), every pack rebuilt with "update available" for older ones, and two smaller changes: long folder paths in Settings and Places listing favourites first.
     - **The README, the website's home and features cards, and Help** say species can be named in the local language. Help has a new section, "Names in your region's language".
     - **Checked:** 865 tests pass. The app built with PyInstaller passes its smoke test, with migration 0010 inside.

As before, you approve the end of each step.

### Step 1 results (5 December)

**The builder** (`scripts/build_species_packs.py`) writes `lp` with the rule in section 3. It has 7 new tests on made-up data (41 in the file).

**The trial:** 11 packs built from download 0002116. Apart from `lp`, every record is the same as in the published packs (Japan's has 4 record counts one apart, from GBIF's live lookups). With the final rule:

| Pack | Species with a name | Share of records | Pack size |
|---|---:|---:|---:|
| France | 8,170 | 86% | +1.4% |
| Belgium | Dutch 13,287, German 10,498, French 5,380 | 97%, 95%, 91% | +8.7% |
| Germany | 14,726 | 92% | +3.0% |
| Quebec | 4,471 | 98% | +2.7% |
| Spain | Spanish 3,902, Catalan 1,637 | 78%, 64% | +1.2% |
| Portugal | 2,503 | 77% | +0.9% |
| Mexico | 7,662 | 71% | +1.3% |
| Brazil | 10,948 | 69% | +1.4% |
| Japan | 5,335 | 35% | +1.2% |
| China | 2,528 | 43% | +0.5% |
| Taiwan | 850 | 72% | +0.4% |

Spain also has Basque (380 species) and Galician (25), but almost none of the species people record.

**What the first trial showed, and the fixes:**
- **Title Case:** 44% of the Spanish names came as "Mirlo Común", from the IOC list and EUNIS. Some French plant and dragonfly names were the same, and a few Dutch ones ("Kleine Bonte Specht"). Now fixed by rule 5.
- **Small letters for places:** "Bernache du canada", "Grue du canada" and "Herbe à robert". Fixed by rule 5.
- **Regional names:** the Minnow showed as "Amarante" and the Chub as "Aitel": each was the first of many regional names in a tie. Now "Vairon" and "Chevaine" (rule 3).
- **Chinese:** China lacked common birds (White Wagtail, Little Grebe), whose characters are outside GB2312. Taiwan's names carried the mainland's in brackets. Both are fixed.
- **Missing names:** many birds had no names under their current genus (Wigeon, Shoveler, Varied Tit, Great Egret). They now come from older names (rule 6). With the Chinese fix, Japan gains 167 names, China 253 and Belgium's Dutch 1,142.
- **Tried and dropped:** taking each part of a list ("verdelhão / verdilhão"). It gave "Écureuil" instead of "Écureuil roux" for the Red Squirrel, and Brazilian names in Portugal.

**Known limits:**
- A proper noun without "de" before it can lose its capital: "Chardon marie", "Capim colombia". These are rare.
- Some common species have no name in GBIF under any of their names: the Sardinian Warbler in Spanish and Portuguese, the Oriental Magpie in Chinese. China's Moorhen is only there in traditional characters.
- Fixing capitals needs a language's other names. In a pack run, the votes come from every pack's names. A small build of one region can give slightly different capitals.

### Step 2 results (5 December)

**What's in the app:**
- **Migration 0010:** a table `taxon_local` (region, language, species, name), and two columns on `species_pack`:
  - `names`: the region's choice, empty for English;
  - `local_names`: 1 once the pack was installed by 1.13.0 or later.
- **Installing a pack** stores its `lp` names and makes them searchable. Updating a pack replaces its names and keeps the region's choice.
- **Choosing a language** works as choosing a region does: `apply_region` writes the chosen language's name into each species, else its English one. Every screen, export and statistic follows. Switching back to English gives back the English names, and your own species keep the name you gave them.
- **Settings › Region › Names**, below "Where you record":
  - English, then each of the region's languages that names something, with its count: "French (8,170 species)".
  - A pack added before 1.13.0: "To show France's species in French, update its species pack", with an **Update…** button. It opens Add a region with that region chosen.
  - A region whose languages GBIF has no names in: "GBIF has no species names in Swahili for Kenya yet, so they're in English."
  - No row for the 125 regions whose packs list no other language: the UK, the US, Australia, Canada outside Quebec and New Brunswick, and English-speaking countries elsewhere.
- **The other name** (`other_names`):
  - The profile shows it under the name: "Robin" under "Rougegorge familier".
  - The picker shows it between the name and the scientific name, in the suggestions and once a species is chosen.
  - It's the English name when a local one is shown. Otherwise it's the name in the region's first language that has one: Belgium in English shows the French name, else the Dutch.
- **Sorting** ignores capitals and accents (`domain/names.sort_key`, the SQL function `sort_name`): "Étourneau sansonnet" comes with the E's.
  - In Swedish, Finnish, Danish and Norwegian, the letters those languages put after z stay there ("Ängspiplärka" after "Zebrafink").
  - Japanese voiced kana sort with their plain letter, as in a dictionary.
  - Used by: the sightings list sorted by species, My species, the life list, your own species, and Places. Places now also lists favourites first, as its menu always did.
- **Merged species** (`link_renamed`) take their local names with them.

**Tests:** 20 new (862 in all): 11 on the library, 6 on the screens, 4 on sorting and language names.

**Found and fixed while testing:**
- Installing a pack saved its last local name as the pack's name: France was called "Étourneau sansonnet" in Settings. A test caught it. The loop's variable had the same name as the pack's.
- Switching region got 0.5 s slower with 11 big packs. The fallback to your own species' names was looked up for every species without an English name. It now runs only for your own species.

**Speed.** A copy of the benchmark library (20,000 sightings) with all 11 trial packs: 390,605 species, 92,302 local names, 408 MB.
| | Before | Now |
|---|---:|---:|
| Choosing the names or the region | 1.1 s | 1.2 s |
| Sightings sorted by species (first 200) | 16 ms | 20 ms |

The life list takes 62 ms, and searching "rouge" 3 ms.

- The benchmark on its usual library (UK names) meets every target: start-up 2.8 s, map 0.77 s, statistics 0.31 s, backup 4.9 s.
- With the 11 packs and French names, everything but start-up meets its target too: lists 16–44 ms, map 0.74 s, statistics 0.30 s.
  - **Start-up:** 4.5 s, against a 3 s target. The start-up check reads the whole file: 2.1 s for 408 MB, 0.4 s for 90 MB. Local names are 4.7 MB of it; the rest is the 390,000 species and their search index. This is already true today with that many packs. Few people would add 11.
  - **Backup:** 10.0 s, on its 10 s limit, for the same reason.

**Scripts:** checked in screenshots.
- Japanese, simplified Chinese (China) and traditional Chinese (Taiwan) show properly in the sightings list, My species and the profile. The calendar shows French names with accents and apostrophes.
- One small difference: where English names are bold (the sightings list, the picker, the profile's heading), Chinese and Japanese names are in normal weight. Windows' interface font has no Chinese or Japanese letters, and the font Qt borrows them from isn't made bold.

### Step 3 results (5 December)

**Before the run:**
- **The pack checker** (`scripts/check_species_packs.py`) now checks the names to show. A pack fails if it has a name in a language that isn't its region's, an empty name, or names Thicket didn't keep. The checker also prints each language's share. 2 new tests (865 in all).
- **Add a region** shows "added: update available" for a pack added before 1.13.0, even when the version is the same. Without it, someone who added a pack from this run in 1.12.1 would see just "added" after updating Thicket, though their pack has no local names.
- **Thicket 1.12.1 and the new packs:** it installs a pack with `lp` normally and ignores the names. Tried with the trial France pack.

**The run:** the tag `packs-2026-12-2`.
- It took 1 hour 44 minutes, passed every check, and published 318 packs. The new download's DOI is 10.15468/dl.tzc7nu.
- `manifest-3.json` lists all 318 packs, all from `packs-2026-12-2` (version 2026-12-05): 3,441,566 species, 226 MB.
- `manifest-2.json` lists the 97 packs Thicket 1.6.0 knows and `manifest.json` the 51 US packs, as before.

**Checked here:** I downloaded 8 published packs with the app's own code. Each matched its checksum and installed.

| Pack | Species | Names to show |
|---|---:|---|
| France | 62,091 | French 8,170 |
| Belgium | 24,872 | Dutch 13,285, German 10,498, French 5,380 |
| Norway | 38,812 | Norwegian 7,518 |
| Japan | 52,637 | Japanese 5,335 |
| Mexico | 71,867 | Spanish 7,662 |
| Quebec | 15,710 | French 4,471 |
| Switzerland | 29,026 | German 11,483, French 5,251, Italian 1,349 |
| Brazil | 88,424 | Portuguese 10,948 |

- **The counts match the trial.** Only Belgium's Dutch differs, by 2.
- **Sample names:**
  - Rougegorge familier (France), Rotkehlchen and Pettirosso (Switzerland), Rødstrupe (Norway).
  - ハシブトガラス (Large-billed Crow, Japan), Zanate mexicano (Mexico), Geai bleu (Quebec), Bem-te-vi (Brazil).
  - Each shows its English name as the other name.
- **Gaps:** the Sika Deer has no Japanese name in its pack, and the Capybara no Portuguese one, so both stay in English.
- **Speed:** the names add nothing measurable to installing. Into a fresh library with the UK list, Brazil took 16.6 s with them and 16.9 s without (twice each).

## 6. Not in this plan

- **Names GBIF doesn't have:** Swahili, Hebrew, Hindi, Māori and others. Another source of names could add them later (the "fill the gaps" idea).
- **Welsh and Scottish Gaelic names for the UK list.**
- **Thicket's own words in other languages:** its menus, buttons and help.
- **Two names in lists**, such as "Rougegorge familier (Robin)".
