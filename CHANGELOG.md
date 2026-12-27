# Changes

Each version's notes are used for its download page on GitHub (`scripts/release_notes.py`).

## 1.23.1

**Recordings from iNaturalist.** Importing from iNaturalist now brings each observation's sound recordings, as well as its photos.

- **When you import,** leave **Also download the photos and recordings from iNaturalist** ticked. They arrive in the background, and you can stop at any time.
- **Imported some already?** Press **Look for them** in **Settings › Import & export**. Thicket asks iNaturalist what your imported sightings are missing, and tells you how many files there are before downloading any. You don't need a new export file.
- **What you've removed stays removed.** Thicket now remembers which files it has had from iNaturalist. The exception is a photo you deleted before 1.23.1 that has since left the recycle bin: it may be offered again.
- **Your own files come first.** If you've added your own photos to an imported sighting, **Look for them** doesn't offer iNaturalist's. The same goes for recordings.

Before you upgrade:

- **Your data is updated when 1.23.1 first starts,** after the usual safety copy. Older versions of Thicket can't open it after that.

Also:

- **Fixed: a stopped photo download couldn't be finished.** Thicket said to import the same file again, but that didn't fetch the rest. **Look for them** does. It also tries again for any photos that couldn't be fetched.
- **Fixed: deleted photos could come back.** If you'd deleted all of a sighting's iNaturalist photos, and the observation then changed on iNaturalist, importing it again could download them again.

There's no 1.23.0: a fault in one of its automatic tests stopped it before it was published.

## 1.22.0

**Sound recordings.** Plenty of birds are heard and never seen. You can now add recordings to a sighting, beside its photos, and play them in Thicket.

- **Add them on the sighting form:** drop them on the new **Recordings** box, or click it to choose files. WAV, MP3, M4A, AAC, FLAC, Ogg, Opus, AIFF and AMR all work.
- **The date and time are filled in** when the recording has them, from its name, from inside an M4A, or from an AudioMoth's own note. The evidence is set to **Heard** if there are no photos. Anything you've set yourself is left alone.
- **See the sound as well as hear it.** In the sighting's panel, each recording has a picture called a spectrogram: time runs left to right, and high notes are at the top. Click in it to play from there.
- **Find them again:** once you have some, the Sightings page has a **With recordings** filter.
- **Looked after like photos:** backups, the health check, the recycle bin and the complete export all include them. Your original files are never changed, and nothing is uploaded.
- **Big files:** Thicket asks before adding a recording over 100 MB, and doesn't take one over 500 MB.

Before you upgrade:

- **Your data is updated when 1.22.0 first starts,** after the usual safety copy. Older versions of Thicket can't open it after that.
- **Windows "N" editions** need Microsoft's free Media Feature Pack for recordings. Thicket tells you if it's missing. Everything else works without it.

Also:

- **Photos and recordings can go on either box** in the form: each ends up in the right place. Both boxes now work from the keyboard too.
- **The complete export is now called "Everything, with photos and recordings".** Exports made for sharing never include recordings, as they can hold people's voices.

## 1.21.0

**Thicket can tell you when there's a new version.** Until now, the only way to find out was to visit the website. It's off until you turn it on: tick **Tell me** in **Settings › Online features**.

- **A row on the dashboard,** at the top of **Needs attention**, says when a newer version is out. Click it to see what's new. There are no pop-ups.
- **Check now,** in Settings, checks once without turning anything on.
- **Thicket never downloads or installs a new version by itself.** You upgrade when you choose to, as before.
- **Private:** it reads a small file on GitHub, at most once a day, and sends nothing about you or your sightings. The [privacy page](https://nevermore1983.github.io/Thicket/privacy.html#online) says exactly what each online service is told.

Also:

- **"Allow online features" has its own row in Settings.** It was beside the map, but it has always covered everything Thicket does online.
- **The species panel's right-hand margin is back.** Two long dates side by side, under First seen and Last seen, could hide it.

## 1.20.1

**The dashboard fits small windows.** With the side panel open, you often had to scroll the dashboard sideways to see all of it: in windows under about 1,500 pixels wide, or a little more in a big library. Now it rearranges itself to fit.

- **When space is short,** the four totals go two by two, and the cards below go into one column, with **Needs attention** first.
- **"Your 2026 so far" always shows the whole year.** Its squares get smaller when they need to, and you can still click each one.
- **Long names end in "…"** when they don't fit. Point at one to see all of it.
- **Statistics and Settings** no longer scroll sideways either. While the side panel is open, the sidebar now shrinks to icons in windows under 1,190 pixels wide. It was about 1,100.

In wide windows, the dashboard's two columns of cards may be slightly wider or narrower than before. Nothing else changes there.

## 1.20.0

**On this day.** The dashboard now shows what you saw on today's date in earlier years, with a row for each year: how many sightings, which species, and where. Click a row to open that day in the calendar.

- **Lifers come first.** A species you'd never seen before that day is named first, with a star.
- **Nothing on today's date?** The card is then called **Around this day**, and shows each year's closest day, up to 3 days away. If there's nothing then either, there's no card.
- **The five latest years are shown,** with a link to show the rest.
- **29 February** has its day too: in ordinary years, its sightings are shown on the 28th.

Also:

- **The Map page's buttons no longer get squeezed.** With the side panel open, their words were cut short in windows under about 1,270 pixels wide, or 1,500 in **Heat**. Now they move onto a second line when there isn't room.
- **The filters do the same,** on every page that has them. With several chosen in a small window, you couldn't read them.
- In **Heat**, "Weight: individuals counted" is now "Weight: individuals". It works as before.

## 1.19.2

**The side panel fits small windows, and the region packs' credits are complete.**

- **The side panel no longer runs off the edge of a small window.** In the smallest one, 42 pixels of it were cut off on the right. Now the sidebar shrinks to icons while the panel is open and space is short, and comes back when you close it. In windows wider than about 1,100 pixels nothing changes.
- **The region packs' credit says that some of the records they count are non-commercial.** The packs count how often each species is recorded, from GBIF. Some of those records are licensed CC BY-NC 4.0, and Settings didn't say so. The packs themselves haven't changed. The UK's numbers, built into Thicket, count only openly licensed records.
- **The third-party notices** in the program folder now credit the UK's record counts too, and cover every region's pack.

There's no 1.19.1: a fault in one of its automatic tests stopped it before it was published.

## 1.19.0

**Species to look for.** Thicket has always shown what you've seen. Now it can also show what you haven't: the species recorded most in your region that aren't on your life list. On the **Species** page, open the menu at the top right and choose **To look for: never seen**, or **To look for: this year** for the ones you haven't seen this year.

- **See how far you've got in each group,** such as "Birds 82/100": you've seen 82 of the 100 most recorded birds. Click a group to see only that one. Smaller groups have fewer than 100, as rarely recorded species are left out.
- **It keeps itself up to date.** Record a species and it leaves the list. A species you weren't certain of stays, with a note. "Seen" follows the same rule as your life list, and seen anywhere in the world counts.
- **It follows your region,** and the language you've chosen for names. The UK's numbers are built in, and each region's come with its species pack. It works offline.
- **"Most recorded" isn't the same as easiest to find.** Some species are recorded a lot because they're surveyed a lot. The list covers the whole region and the whole year: it doesn't know where you are or what's in season.
- **Add a sighting from a species' profile.** A species you haven't recorded now has an **Add sighting** button there.

Also:

- **The Redpoll counts on your life list.** The UK Species Inventory files it as a subspecies with no species above it, so Thicket never counted Redpolls, or Lesser Redpolls, as a species. Now it does, so your life list may grow by one. If a region's species pack had added its own Common Redpoll, the two become one, and keep all your sightings and notes.
- **A one-time update when 1.19.0 first starts:** the UK species list is installed again, for the Redpoll. It takes a few seconds with the UK list, and in testing took about 11 seconds with ten regions.

## 1.18.0

**Rivers on the plain map.** The map built into Thicket shows when online maps are off, when there's no internet, or when you choose **Plain map**. Until now it had only land, large lakes, coasts and country borders, so inland there was little to recognise. Now it also draws the main rivers of the world, in blue: the greatest ones first, and more as you zoom in.

- **It's for finding your way, not for detail.** Small rivers and streams aren't there, and close up a river is drawn only roughly where it runs. Britain has the Thames, Severn, Trent, Tay, Tweed and Great Ouse, but not the Tyne, Mersey or Clyde: they aren't in the map data Thicket uses, from Natural Earth. The online maps show far more.
- **Nothing to turn on or download.** The app is about 2 MB bigger, and in testing the map was as fast as before.
- **Settings no longer says "GBIF has no species names in … yet"** for a region with no names in its own languages. It now says that the region's species pack has none, as packs take names from other sources too.

## 1.17.0

**Settings credits each source of your regions' species names.** Under **Settings › Data › Species list**, and in **About**, Thicket credits where the species packs you've added come from. Until now those words were written into Thicket, so they could only ever name GBIF. Now they come from the list of packs, each source once, so packs can take names from more sources, each asking to be credited, without a new version of Thicket. The regions you've added keep GBIF's credit until they're updated from a list that names more.

- **A one-time update when 1.17.0 first starts,** after the usual safety copy of your data: your data file now keeps each region's credits. In testing it took about 2 seconds with the UK list, and about 16 seconds with ten regions, nearly all of it the safety copy.

## 1.16.1

- **Species stay findable after a region is updated.** Each region's species list is rebuilt from GBIF's latest records, so an update can leave out a few rare species. When that happened, Thicket kept the species and your sightings of it, but took away all its names, so typing its name no longer found it. Between two test builds, 4 species left France's list, 10 left California's and 42 left China's. Now an update changes only the names of the species it contains. **Names already lost are given back** the first time 1.16.1 starts. Updating a region is also quicker: in testing, France's took about 5 s instead of 26–29 s.
- **Closed windows no longer stay in memory.** **Add a region**, **Add photos to a sighting** and the pop-up menus (the filter bar's, the map's right-click menu and **Import** on the Photos page) each stayed in memory, hidden, after closing, until Thicket closed. They're now freed when closed. If you close **Add a region** before the list of regions arrives, the late list is set aside.
- **Species packs come only from Thicket's own releases.** Thicket already checked each pack's checksum against the list of packs, and that list comes from Thicket's own GitHub release. Now a pack must also be a release file of Thicket's own GitHub account, or it isn't offered.
- **eBird checklists survive a move by export.** An outing made from an eBird checklist now says which checklist it came from in a Thicket export. If you move to a new PC by export and import eBird's **Download My Data** again later, new sightings join the same outing instead of a second one. Importing an export into a library that already has the checklist's outing adds its sightings to that outing. Backups always kept this link.

## 1.16.0

**Species suggestions after one or two letters are much faster.** As you type a species, Thicket suggests matches from the first letter. With one or two letters it used to read every name in your species lists, so each region you added made it slower: with nine regions, typing "a" froze the window for about a third of a second at every keystroke. Now it looks at your own species and your region's most recorded ones first, and a new index of the start of every word finds the rest. A one-letter search takes about 7 ms with the UK list (it was 40 ms), and about 15 ms with nine regions (it was 280 ms).

- **The same suggestions as before,** in the same order. The new search was checked against the old one on every search from "a" to "zz", in test libraries with one, two and ten regions.
- **Everywhere species are suggested:** the species box when you add or edit a sighting, change several sightings' species or match species in an import, and the main search box (Ctrl+K).
- **A one-time update when 1.16.0 first starts.** Thicket builds the new index, after the usual safety copy of your data. It takes a few seconds with the UK list, and about 20 seconds with nine regions. Your data file grows by about 5%, and adding a region takes about a fifth longer.

Also:

- **Thicket says when it's updating your data.** Until now no window appeared while Thicket updated your data for a new version, so a long update could look as if it hadn't started. Now a small **Updating your data…** window shows whenever it takes more than half a second.

## 1.15.0

**A map of the whole world, offline.** When online maps are off in Settings, or the internet is down, the map's background used to be a rough outline of Britain and Ireland. Anywhere else, your sightings sat on an empty background. Now it's a plain map of the whole world: land, large lakes, coasts and country borders, with disputed borders dashed. It's built into Thicket from Natural Earth's free maps, and follows the light and dark themes.

- **More detail as you zoom in.** Continents are drawn from a lighter map, and countries and counties from a finer one. It's still a plain map, with no roads, towns or place names: the online maps keep those.
- **Everywhere the plain background is used:** the Map page and **Choose on map**, whenever online maps are off or out of reach. The background choice **Plain outline** is now called **Plain map**.
- **Just as quick.** With 20,000 sightings, the map is drawn in 1.2 s and uses about as much memory as the old outline did. The download is about 5 MB bigger.

Also:

- **Cluster numbers are right after a big jump.** Jumping from close in to the whole world could leave a cluster showing an old number, such as 53 where it held 19,381 sightings, until the map moved again. The map now draws once more when it settles.

## 1.14.1

- **Newer Python, SQLite and OpenSSL inside Thicket.** Thicket now runs on Python 3.13.18 instead of 3.13.14. With it come SQLite 3.55.0, which stores your data, and OpenSSL 3.5.10, which secures Thicket's downloads, such as region species packs and iNaturalist photos. They bring the fixes made to all three since 1.14.0.
- **Downloads use Python's own OpenSSL again.** The way 1.14.0 was built let an older copy of OpenSSL, from another program on the build machine, take the place of the one that comes with Python. Downloads still worked and still checked each website's certificate, but missed recent OpenSSL fixes. The build now always takes Python's own copy, and checks that it did.

## 1.14.0

**Backups take far less room.** Nearly all of your data file is the species lists: the UK's and each region you've added. Every backup used to copy them again, so with 14 regions each backup was over 400 MB. Now each backup holds only your own data (sightings, places, outings, photo details and settings): a few MB. The species lists are kept once, in the backup folder's **species** folder, and shared by every backup made while they stay the same. They're copied again only when they change, such as when you add or update a region. In a simulated year of daily backups with 14 regions, the backups kept took 2.2 GB instead of 8.8 GB when the lists changed 3 times, and 5.2 GB when they changed every month.

- **Your backups from before 1.14.0 are made smaller too,** in the background, the first time 1.14.0 starts. Each is rewritten and compared row by row with the original, and only then is the original removed. Thicket says how much room that freed. If you close Thicket meanwhile, it carries on next time.
- **One whole backup is kept as well.** The first backup of each month is still a complete copy, so there's always a recent backup that needs nothing else.
- **Backing up is quicker:** 2.5 s instead of 5 s with 14 regions. The species lists are only copied and checked when they've changed.
- **The health check reads the kept species lists in full.** If a copy is ever damaged, it says so, and **Back up now** makes it again, so the backups that use it can be restored again.
- **Backups made by 1.14.0 need 1.14.0 or later to restore them.** Older versions don't see them at all, so they can't restore one wrongly. Backups made before 1.14.0 can be restored by any version, as before.
- **Moving to a new PC** works as before: copy the whole backup folder. The species lists are kept beside the backups, as the photos are.

Also:

- **Checkboxes you can see on the dark theme.** A checkbox's edge was hardly darker than the page: 1.1:1 on the dark theme and 1.7:1 on the light one, where controls need 3:1. It's now drawn in the theme's own colours (4.7:1 or more), and a ticked box shows the accent colour with a tick. Turned off, a checkbox keeps its tick and a radio button its dot, in grey. Before, a turned-off chosen radio button looked unchosen.
- **Old safety copies are removed.** Before an upgrade changes your data file, or a restore replaces it, Thicket keeps a copy of it as it was: 400 MB with many regions. None was ever removed. Now the newest 3 stay, and every one from the last 90 days; older ones go once your data file has passed its start-up check.
- **The health check's buttons stay in view** beside a long list of file names, such as missing photos. Before, long names made the window wider than the screen and pushed the buttons out of sight. Each name is now shortened in the middle to fit; point at the list to see them all, or right-click it to copy them.

## 1.13.2

- **Thicket opens faster with several regions installed.** Each time it starts, Thicket checks your data file for damage. With many regions' species installed, that check took a few seconds, and the window waited for it. Now the window opens straight away and the check runs behind it. The start-up backup waits until the check has passed, so a damaged file is never backed up over a good copy. If it is damaged, Thicket offers to restore a backup, as before.

## 1.13.1

- **Chinese, Japanese and Korean names in bold.** Where species are shown in Chinese, Japanese or Korean, they're now drawn in Windows' own fonts for those languages: Yu Gothic UI in Japan, Microsoft YaHei UI in China, Singapore and Malaysia, Microsoft JhengHei UI in Taiwan, Hong Kong and Macao, and Malgun Gothic in Korea. Names that should be bold are, each in one font. Before, Thicket borrowed older fonts with no bold, which drew some Chinese names in two fonts at once, and Taiwan's characters in their Japanese shapes. Everywhere else, the letters stay exactly as they were.
- **Names on the map are bold.** Pointing at a sighting on the map shows its species in bold, as elsewhere in Thicket. Before, it looked hardly bolder than the date beneath it.

## 1.13.0

**Species names in your region's own language.** In **Settings › Region › Names**, choose English or one of your region's languages: French in France, Dutch, French or German in Belgium, Swedish in Sweden, Japanese in Japan, Spanish in Mexico, and so on. English stays the default.

- **Everything follows your choice:** your sightings, lists, the calendar, the map, statistics and exports. A species with no name in that language keeps its English one.
- **The other name stays close:** the species profile shows "Robin" under "Rougegorge familier", and the species picker shows it as you type. With English chosen, they show the local name instead.
- **Search finds every name,** English, local or scientific, whichever language you've chosen.
- **Lists sort as the language does:** accents and capitals don't matter ("Étourneau sansonnet" comes with the E's), and Swedish, Finnish, Danish and Norwegian keep å, ä, æ, ö and ø after z.
- **The names come from GBIF.** Sweden's pack has 20,651 species named in Swedish, Germany's 14,726 in German, Brazil's 10,948 in Portuguese, France's 8,170 in French and Japan's 5,335 in Japanese. In France, Germany, Belgium and Quebec, most of the species people record have one; in Japan and China, fewer than half do. In Swahili, Māori and some other languages, GBIF has only a few hundred names so far.
- **Birds** take their names from the IOC's world list, except in Spanish in Latin America and the Caribbean, where they take the name most sources agree on.
- **Regions where English is the language,** such as the UK, the US and Australia, have no choice to make.

**Every pack rebuilt** on 5 December, with these names. A pack you added before 1.13.0 has none until you update it: **Settings › Region › Names** has an **Update…** button, and **Add a region…** marks those packs "update available".

Also:

- **Long folder paths in Settings** are shortened in the middle (`C:\Users\…\Thicket Backups`), so they no longer make the page wider than the window. Point at one to see it whole, or right-click it to copy it.
- **The Places page** lists your favourite places first, as a sighting's place menu does.

## 1.12.1

Fixes from a review of the code added since 1.5.1 ([docs/30-code-audit-4.md](https://github.com/nevermore1983/Thicket/blob/main/docs/30-code-audit-4.md)):

- **Typing your region's name chooses it.** On the welcome screen and in **Add a region…**, when your search finds just one region, it's chosen, so typing "Kenya" and pressing Enter goes on with Kenya. Before, the welcome said "Choose your region first" until you also clicked it. Pressing Down moves from the search into the list.
- **The welcome no longer says another region is chosen** (as Windows suggested) after you go back to United Kingdom, or pick a different region yourself.
- **Add a region** shows its messages in the usual colour again after a download fails.
- **Qt 6.12.1:** a bug-fix update of the library Thicket's windows and map are built on.

## 1.12.0

**Species packs for the Pacific islands and Antarctica.** 33 more regions in **Add a region…** and on the welcome screen:

- **Pacific Islands** (a new heading): from Papua New Guinea and Fiji to French Polynesia and the Pitcairn Islands, with Guam, Palau, Samoa, Tonga and Norfolk Island: 24 in all.
- **Antarctica** (a new heading): Antarctica, and Heard Island and McDonald Islands.
- **Under Europe:** Greenland, Svalbard and Jan Mayen, the Åland Islands, the Isle of Man, Jersey, Guernsey, and St Pierre and Miquelon.

What you get:

- **Names:** birds have the IOC names, spelt the British way, as in Asia, Africa and Latin America; eBird's names still find them.
- **Search in local languages:** French, Swedish, Danish, Norwegian, Fijian, Samoan, Tahitian, Tongan, Marshallese, Chamorro and Manx, where GBIF has the names. "Isbjørn" finds Polar Bear in Greenland.
- **The Isle of Man, Jersey and Guernsey:** with a pack, their own species are suggested first, as the UK's are. A species already in the UK list stays one species.
- **Sizes:** Papua New Guinea's pack has 22,953 species and New Caledonia's 20,206; Nauru's has 205. Each installs in about 5 seconds or less.
- **Dates:** in Guam, American Samoa, the Northern Mariana Islands and the US Minor Outlying Islands, dates like 05/03/2026 are read month first, as in the US.
- **Other names find regions too:** "PNG", "Tahiti", "Midway" and "Channel Islands" find theirs, "Easter Island" finds Chile and "Galapagos" finds Ecuador. When nothing matches, Thicket suggests checking the spelling or trying another name for the place.

**Every pack rebuilt** on 4 December from GBIF's latest records, now counted in one exact GBIF download with its own DOI, so most packs have a few more species (China's has 60,162). About 20 English names with a capital I misread as a small l ("Fiji Crested lguana") are put right. Packs you've already installed keep their old lists until you update them: **Settings › Region › Add a region…** marks them "update available".

## 1.11.0

**Species packs for the Middle East and Asia.** 48 more regions in **Add a region…** and on the welcome screen, under two new headings:

- **The Middle East:** from Israel and Jordan to Iran and the Gulf, 14 in all.
- **Asia:** from Afghanistan and Kazakhstan to Japan and Indonesia, with Taiwan, Hong Kong, Macao, Christmas Island and the Cocos Islands: 34 in all.

What you get:

- **Names:** birds have the IOC names, spelt the British way ("Grey-headed Woodpecker"), as in Africa and Latin America; eBird's names still find them.
- **Search in local languages:** Chinese, Japanese, Hebrew, Arabic, Malay and more, where GBIF has the names. "珠颈斑鸠" finds Spotted Dove in China and "シジュウカラ" finds Japanese Tit in Japan.
- **Short searches in Chinese, Japanese, Korean, Thai and other scripts written without spaces** match anywhere in a name, so "乌鸦" (crow) finds 大嘴乌鸦, Large-billed Crow.
- **Sizes:** China's pack has 59,592 species and Japan's 52,197. Each installs in about 12 seconds or less.
- **Dates:** spreadsheet dates written year first (2026/05/03, 2026.05.03, 2026年5月3日, 2026년 5월 3일) are now read everywhere. In the Philippines, dates like 05/03/2026 are read month first, as in the US.

**Better English names in every pack** downloaded from now on: when a species has several English names, the one most sources agree on comes first. The Giant Panda was "Bamboo Bear"; now it's "Giant Panda". The old name still finds the species. Packs you've already installed keep their old names until you update them: **Settings › Region › Add a region…** marks them "update available".

## 1.10.0

**Find your region by typing.** The welcome screen asks where you record with just two choices: **United Kingdom**, or **Somewhere else**, which shows one search over every region Thicket has packs for, under its heading.

- **Suggested from Windows:** if Windows is set to a country with a pack (Kenya, France, Brazil…), choosing Somewhere else has it ready. The UK stays chosen until you change it. For the US, Canada, Australia or Russia, the list opens at its heading so you can pick your state or province. The setting is read on your PC and never sent anywhere.
- **A kinder search**, on the welcome screen and in **Settings › Region › Add a region…**: accents and apostrophes don't matter ("Reunion", "Cote dIvoire"), "St" finds "Saint", and names people also use work too ("Ivory Coast", "Swaziland", "Holland", "Czech Republic", "NSW"). Only the names are searched, not the sizes.
- **It says when it can't help:** typing "England" or "Scotland" explains that the UK's list is built in, and a name Thicket has no pack for says which parts of the world it covers.
- **Easier to see:** a button you can't press yet now looks greyed out (it used to look ready), and the round choice buttons are clear in the dark theme.

## 1.9.0

**Species packs for Africa.** 60 more regions in **Add a region…**: every African country, plus Réunion, Mayotte, St Helena (with Ascension and Tristan da Cunha), Western Sahara, the British Indian Ocean Territory and the French Southern Territories.

- **Where you record:** the welcome screen now offers Africa too. Its list appears once you choose it.
- **Names:** birds have the IOC names, spelt the British way ("Grey Go-away-bird"), as in Latin America, Australia and New Zealand; eBird's names still find them. Everything else has GBIF's English names where there are any.
- **Search in local languages:** Arabic, French, Swahili, Afrikaans and more, where GBIF has the names. "punda milia" finds both zebras in Kenya, "العوسق" finds Common Kestrel in Morocco, and "Hadeda" finds Hadada Ibis in South Africa.
- **Sizes:** South Africa's pack has 51,139 species and Madagascar's 22,476. Each installs in about 10 seconds or less.
- **Dates and the map:** spreadsheet dates are read day-first. The map opens on your country or island.

## 1.8.0

**Species packs for Latin America and the Caribbean.** 52 more regions in **Add a region…**: every country and territory from Mexico to Tierra del Fuego, every Caribbean island, Bermuda, the Falklands and South Georgia.

- **Where you record:** the welcome screen now offers Latin America and the Caribbean too. Its list appears once you choose it.
- **Names:** birds have the IOC names, spelt the British way ("Blue-grey Tanager"), as in Australia and New Zealand; eBird's names still find them. Everything else has GBIF's English names where there are any.
- **Search in the local language:** Spanish, Portuguese, French or Dutch, where GBIF has the names. "bem-te-vi" finds Great Kiskadee in Brazil, "colibrí" finds hummingbirds, and "pizote" finds White-nosed Coati.
- **The biggest packs yet:** Brazil's has 87,529 species and Mexico's 71,595. They still download and install in under half a minute.
- **Dates and the map:** spreadsheet dates are read day-first, except in Puerto Rico and the US Virgin Islands, which write them the US way; the switch on the import page changes it for one file. The map opens on your country or island.

## 1.7.0

**Species packs for Canada, Australia and New Zealand.** 22 more regions in **Add a region…**: every Canadian province and territory, every Australian state and territory, and New Zealand.

- **Where you record:** the welcome screen now offers Canada, Australia and New Zealand too. Each list appears once you choose it, so the page stays short.
- **Names:**
  - Canada has the names North American birders and naturalists use, as in the US packs. In Québec and New Brunswick you can also search in French: "mésange à tête noire" finds Black-capped Chickadee.
  - Australia and New Zealand have the IOC bird names Australian and New Zealand birders use, and their own names for everything else, spelt the British way ("Grey Butcherbird"). Weeds and pests that came from Britain keep their UK names, such as Spear Thistle.
  - New Zealand's Māori names are searchable where GBIF has them, which so far is only a few birds.
- **Dates and the map:** spreadsheet dates are read month-first in Canada, as in the US, and day-first in Australia and New Zealand; the switch on the import page changes it for one file. The map opens on your province, state or country.
- **Better names in other packs** (packs update from Settings › Region):
  - US packs now use the American Ornithological Society's newer names: Canada Jay (not Gray Jay), Thick-billed Longspur, and Common Gull for *Larus canus* (North America's bird is the Short-billed Gull). The old names still find them.
  - European packs spell "Grey" the British way for species the UK list doesn't have.

## 1.6.1

**Species packs for Russia, Turkey and the Caucasus.** Six more regions in **Add a region…**: European Russia (west of the Urals), all of Russia, Turkey, Georgia, Armenia and Azerbaijan. Russian names are searchable in both Russia packs.

- Fixed: a European or US pack could add a second copy of a species the UK list calls by a newer name, such as the Lesser Whitethroat (*Curruca curruca*, still *Sylvia curruca* in GBIF's list), which showed as "Grey Whitethroat". Packs now link to the UK species through its older names, and keep its UK name. If you installed a pack in 1.6.0, the copies are merged when Thicket 1.6.1 first starts: any sightings, notes and saved filters on them move to the UK species.

## 1.6.0

**Species packs for Europe.** Every European country, from Ireland and Iceland to Greece and Ukraine, has its own species pack (46 in all; Russia and Turkey may follow later).

- **Where you record:** the welcome screen offers the United Kingdom, **Elsewhere in Europe** (then a country) or the United States. In Settings › Region, **Add a region…** lists Europe's countries and the US states, with a search box.
- **Names in British English:** a species that's also in the UK list keeps its UK name, so a Robin is "Robin" in France too. Other species get English names from GBIF, preferring those used in Britain and Ireland.
- **Search in the local language:** typing "rougequeue noir" finds Black Redstart in France, and "pit-roig" finds Robin in Spain. Each pack carries names in its country's languages.
- Suggestions put the species most recorded in that country first. The map opens on the country, and spreadsheet dates are read day-first, as in the UK.
- As before, packs only add species: your sightings never change, and a species you already have (from the UK list, a US pack or one of your own) stays one species.

## 1.5.1

Fixes and improvements from a check of the code ([docs/22-code-audit-3.md](https://github.com/nevermore1983/Thicket/blob/main/docs/22-code-audit-3.md)).

- Fixed: an eBird **Download My Data** file imported before 1.5.0 never got its outings. Import it again, and the sightings it brought in are grouped into one outing per checklist. (Nothing else changes: they still update from later downloads.)
- Fixed: when eBird renames a species (it updates its names every year), your next download no longer brings those sightings in a second time.
- Fixed: removing an eBird import later (Settings › Import & export) now puts away the outings it made, instead of leaving them empty. Undo brings them back.
- Fixed: an eBird checklist with no duration, imported on the day it was made, no longer looks like an outing in progress.
- Fixed: adding your own species under an older scientific name of a species in the list (such as *Parus caeruleus*, the Blue Tit) made a second copy of it. Thicket now says which species it is. "Larus sp." isn't accepted as a species any more, and hybrids written with both genus names are.
- **Change or remove your own species**, in Settings › Region › Your own species. A species can be removed if no sighting uses it.
- Before an eBird import, the check page says how many outings it will make.
- Outings made from eBird checklists at one of your places are named by the place and date (such as "Rainham Marshes · Sun 12 Oct 2026"), and link to their checklist on eBird.
- Updated the libraries that read photos (Pillow 13.0, rawpy 0.28).

## 1.5.0

- **Add your own species.** If a species isn't in your list (an escape, a new arrival, one from a region whose pack you haven't added), the species box now offers "Add … as your own species" as its last suggestion. Give it a name and its scientific name; its group comes from a known species of the same genus. It works like any other species, travels with your exports, and if a species pack adds it later, the two become one.
- **eBird checklists become outings.** Importing eBird's Download My Data now makes an outing for each checklist, with its date, start and end time, place, comments and whether it was a complete list, and groups its sightings in it. A newer download uses the same outings, and Undo import removes them too.
- **Choose on map for places**: the place editor has the same map button as the sighting editor, for putting a place's centre where you click.
- **Report a problem or suggest an idea** from Settings › About. Each opens a short form on GitHub in your browser, with Thicket's and Windows' versions filled in. Nothing is sent unless you submit it there. When Thicket shows "Something went wrong", **Report it…** copies the details for you to paste in.

## 1.4.2

Fixes from a full check of the code.

- Fixed: an iNaturalist or eBird file with the same record in it twice (two exports pasted together, say) stopped the import with an error. The second copy is now skipped, as "Appears twice in this file".
- Fixed: a species brought in by a Thicket export from another PC (one from a US state's species pack, say) couldn't be found by name afterwards, in the species picker or in search. Species imported before this version are put right when you upgrade.
- Fixed: outside the UK, an iNaturalist observation from before 1970 could stop the whole import.
- Fixed: on the welcome screen, choosing the United States and pressing Continue before the list of states had loaded set up only the UK list. Thicket now waits for you to choose a state.
- The welcome screen now goes online only if you choose the United States, as the privacy page says. Choosing the UK never connects to anything.
- Sorting the sightings list by Place now uses the location names it shows, such as eBird hotspots.

## 1.4.1

- Fixed: sightings imported with a location name but no saved place, such as eBird hotspots, showed "No location", as if the location was lost. The name now shows in the sightings list, the calendar and the sighting's details (as "Location name"). iNaturalist's place names show the same way.
- eBird: importing **Download My Data** after a life list now fills in those sightings' times and exact positions, instead of calling them already imported. A sighting you've edited in Thicket keeps your version.

## 1.4.0

- **Import from eBird** (Settings › Import & export › From eBird). Thicket reads eBird's **Download My Data** file, with every species on every checklist and its position, time, count and notes, or a life or year list. Each sighting links back to its checklist on eBird. Importing a newer download later adds only what's new, and a life list followed by the full data doesn't double anything up. Escaped and domestic birds are marked not wild. The website's Help page has a step-by-step guide.

## 1.3.0

- **Choose on map:** when adding or editing a sighting, the button beside the position box opens a map. Click where you saw it, drag the pin to adjust, and the grid reference (or coordinates outside Britain) is filled in, with the place it's in. Zoom in for a more precise position. From the keyboard, the arrow keys move the map and Enter picks its centre.
- Fixed: after changing some settings (such as online features), switching between light and dark could show an error message.
- Thicket is free software under the GNU General Public License v3. The licence comes with the app (`LICENSE.txt` in the program folder) and is mentioned in Settings › About.

## 1.2.1

- Fixed: switching between light and dark while Thicket was open (in Settings, or when Windows switches by itself) turned the map's clusters black and hid their numbers until Thicket was restarted.
- Thicket has a website: [nevermore1983.github.io/Thicket](https://nevermore1983.github.io/Thicket/), with a tour of the features, help with installing and backing up, and exactly what Thicket connects to.

## 1.2.0

WildLife is now called **Thicket**.

- The new name is on the window, the Start menu, the installer and exports. Nothing else changes.
- Installing Thicket over WildLife upgrades it in place. Your sightings, photos, settings and backups carry straight on, and the old Start-menu and desktop shortcuts are replaced by Thicket ones. A taskbar pin keeps working.
- Exports made by WildLife import into Thicket as usual.
- Behind the scenes some names stay as they were, so nothing goes missing: the data folder is still `%LOCALAPPDATA%\WildLife`, and a backup folder you chose keeps its "WildLife Backups" folder. New backup folders are called "Thicket Backups".

## 1.1.0

WildLife now works outside the UK, starting with the United States.

- **Where you record:** choose the UK or a US state, when WildLife first starts or in Settings › Region.
- **Species packs for every US state** (and DC), downloaded in the app: species recorded in that state from GBIF, with the common names US birders and naturalists use, most-recorded first in suggestions. Each pack is checked against its published checksum before it's installed. Packs only add species: a species already in your list is never copied, so your life list counts it once.
- Species suggestions and common names follow your region ("robin" suggests American Robin in Ohio, Robin in the UK). Either name finds a species.
- The map opens on your region. Grid squares, which use the British grid, are offered in the UK only.
- Positions outside Great Britain are shown as latitude and longitude.
- Spreadsheet dates are read month/day in the US and day/month in the UK, with a switch on the import page.
- iNaturalist times in UTC are converted with your PC's time zone outside the UK.
- Exports say where each species name comes from: the UK Species Inventory or GBIF.

## 1.0.3

The first version available to download from GitHub.

- If another program (such as antivirus or a sync app) is briefly using the data file when WildLife starts, WildLife now waits a few seconds and tries again. It used to call this "damaged" and offer an older backup. If the file still can't be read, the message says so plainly. "Damaged" is kept for files that really are damaged.
- The third-party notices now state that WildLife's terms don't restrict modifying the Qt libraries it includes, as Qt's licence (the LGPL) requires for a public download.

## 1.0.2

- Rotating a photo removes its old thumbnails.
- Backups tidy their photo folder. A photo copy is removed only when neither your library nor any backup still kept needs it.
- Spreadsheet exports are safe to open in Excel: text starting with `=`, `+`, `-` or `@` is kept as text, not run as a formula.
- Pages showing "today" are redrawn just after midnight.
- Fixed: a backup folder with `#` or `%` in its name showed its backups as empty in the restore list.

## 1.0.1

Fixes from a full code audit (see [docs/15-code-audit.md](https://github.com/nevermore1983/Thicket/blob/main/docs/15-code-audit.md)).

- Importing a photo that's in the recycle bin brings it back, instead of leaving it hidden there.
- Deleting a place that an outing uses explains why it can't be deleted.
- One backup runs at a time, so two can't spoil each other.
- Saving a sighting waits for photos still being added.
- Undoing an edit also brings back the photos it had.
- "Empty now" empties photos too.
- `_` and `%` in a search match only themselves. Bulk changes work on any number of sightings.

## 1.0.0

The first release: recording sightings, photos (including RAW and HEIC), calendar, map, statistics, outings, places, iNaturalist and spreadsheet import, exports, automatic verified backups, restore and a health check.
