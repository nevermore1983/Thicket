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
1. The name most sources agree on. Capitals don't matter for counting: "merle noir" and "Merle noir" are one name.
2. Ties go to the most trusted source:
   - **national lists first** (Sweden's Dyntaxa, Germany's animal list, Belgium's list, Brazil's flora);
   - **then the IOC multilingual bird list;**
   - **then everything else.**
3. Names are tidied as English ones are. Lists like "pombo-doméstico / pombo-das-rochas" and notes in brackets are left out. The first letter is a capital: "Rougegorge familier".

**Particular cases:**
- **Chinese** has one language code for both scripts. Thicket can tell them apart: simplified names fit the mainland character set (GB2312), and traditional ones fit Taiwan's and Hong Kong's (Big5).
  - China, Singapore and Malaysia get simplified: 原鸽.
  - Taiwan, Hong Kong and Macao get traditional: 原鴿.
  - Chinese and Japanese "names" written in Latin letters ("Da xióngmāo", from the IUCN list) are left out.
- **Spanish and Portuguese** differ between Europe and the Americas: Spain says "Gorrión común" and much of Latin America "Gorrión casero".
  - GBIF records the country for only 3–7% of names, so country alone can't decide.
  - Step 1's trial compares Spain with Mexico and Portugal with Brazil. You then choose the rule.
  - The IOC list's Spanish bird names, which follow Spain's, are one option for everywhere.
- **Norwegian** has three codes in GBIF (no, nb, nn). They're offered as one choice, "Norwegian".

**The pack format:** a new field `lp`, one name per language: `{"fr": "Rougegorge familier"}`.
- The `ln` names stay as they are, for searching.
- Older Thicket versions ignore the new field.
- Packs grow a little; step 1 measures by how much.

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

1. **The builder and a trial.**
   - One name per language (section 3), with tests on made-up data.
   - Trial builds of France, Belgium, Germany, Spain, Mexico, Brazil, Portugal, Japan, China, Taiwan and Quebec from download 0002116 (no new GBIF download needed).
   - **You:** look at each trial pack's 40 most recorded species, and choose the Spanish/Portuguese rule.
2. **The app.** Migration, install, the Names choice, the profile and the picker, sorting, scripts, tests. Speed checked with the benchmark.
3. **Publish the packs.** The packs run, as before. I'll ask before pushing the tag.
4. **Release Thicket 1.13.0.** The changelog, README, website and help.

As before, you approve the end of each step.

## 6. Not in this plan

- **Names GBIF doesn't have:** Swahili, Hebrew, Hindi, Māori and others. Another source of names could add them later (the "fill the gaps" idea).
- **Welsh and Scottish Gaelic names for the UK list.**
- **Thicket's own words in other languages:** its menus, buttons and help.
- **Two names in lists**, such as "Rougegorge familier (Robin)".
