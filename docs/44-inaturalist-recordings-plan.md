# Recordings from iNaturalist: plan

**Date:** 26 December 2026. **Target:** Thicket 1.23.0.

**Your choice (26 Dec):** a button in Settings for what's missing. **Steps 1 and 2 done (26 and 27 Dec):** results in sections 10 and 11. Step 3's notes are in section 12. **Released as 1.23.1 (27 Dec).** Section 13 says why it isn't 1.23.0.

Thicket 1.22.0 can keep sound recordings, but importing from iNaturalist only brings photos. This adds:

1. **Recordings with an import,** alongside the photos.
2. **A way to get what's missing** for observations you've already imported.
3. **A fix:** a stopped download can't be finished today, though Thicket says it can (section 2).

---

## 1. What you'd see

**When you import,** the tick box covers both:

> ☑ Also download the photos and recordings from iNaturalist

They arrive in the background, as photos do now. The result says "12 photos and 3 recordings added".

**In Settings › Import & export,** a new row, shown once you've imported from iNaturalist:

> **Photos and recordings from iNaturalist** · Looks for any that your imported sightings don't have yet.　[Look for them]

It works in two parts, so nothing is downloaded until you've agreed:

1. **Look.** "iNaturalist has 3 photos and 12 recordings that aren't in Thicket, for 14 sightings."
2. **Download.** You press the button, and can stop at any time. Pressing **Look for them** again carries on from there.

No export file is needed, because Thicket already keeps each sighting's iNaturalist number.

## 2. The fault this fixes

If you stop a photo download, Thicket says "the rest can be fetched by importing the same file again". **That isn't true.** I tried it with made-up data: every row counts as "already in Thicket", so the button says "Nothing to import" and no photos arrive. It's the same when some photos fail to download. It has been like this since photo downloads were added.

There's no way round it in Thicket today, apart from adding the photos yourself. The new button is the fix, and the message will point to it.

## 3. What iNaturalist gives

I looked at the details of 400 public observations with sound, without downloading any recordings:

| | Found | What it means |
|---|---|---|
| **Where the files are** | All 432 on `static.inaturalist.org` | Thicket already uses this site for photos, so there's no new site to allow. |
| **Types** | 256 M4A, 128 WAV, 48 MP3 | Thicket already reads all three. |
| **Size** | 0.04 to 3.1 MB, in the 24 I checked | Similar to photos. |
| **More than one recording** | 26 of the 400 | All of them are fetched, in iNaturalist's order. |
| **Photos as well** | 65 of the 400 | One question to iNaturalist can cover both. |

**It asks no more than today.** The answer Thicket already gets for photos lists the recordings too.

## 4. How it works

- **Each file is fetched once.** Thicket already has a place to store a recording's iNaturalist number, added in 1.22.0.
- **The same checks as your own files.** A recording must really be sound that Thicket can read. If it isn't, it's counted as "couldn't be fetched", and the rest carry on.
- **No date is taken from the file,** unless it has an AudioMoth's note. The date inside an M4A could be when iNaturalist prepared the file, and the sighting has its own date anyway.
- **If Windows' media features are missing,** Thicket says so once before downloading any recordings. Photos still arrive.
- **Undo import** already sends an import's recordings to the recycle bin, and importing again brings them back. Tests will cover both for iNaturalist's recordings.
- **Recordings that iNaturalist has hidden** are left out.

### Not bringing back what you deleted

The new button must not return a photo or recording you removed on purpose. There's a second trap: if you used one recording for two observations, iNaturalist gives it two numbers, but Thicket keeps one copy with one number. The other would look missing for ever.

So I'd add **a small list of the iNaturalist files Thicket has already dealt with.** It starts with the photos already in your library, the recycle bin included. Anything on the list is never offered again.

- **The cost:** the data file changes, to format 14. You'd see "Updating your data" once, a safety copy is made first, and older versions can't open the library afterwards.
- **The limit:** Thicket can't know about photos you deleted before 1.23.0 and that have since left the recycle bin. Those may be offered once. That's one reason it shows the number before downloading.

## 5. Privacy

- **What's sent stays the same:** the numbers of your observations, and only to iNaturalist.
- **When is new:** also when you press **Look for them**. It never looks by itself, and needs **Allow online features**. The privacy page will say this.
- **Sharing exports** still never include recordings.

## 6. Steps

| Step | What | You can try |
|---|---|---|
| **1. Fetching** | Recordings with photos, the list of files dealt with, looking for what's missing. No screens yet. | Nothing to see: tests only |
| **2. Screens** | The tick box, the Settings row, the corrected message. | The whole thing, in a separate library |
| **3. Release 1.23.0** | Help, features and privacy pages, specification, changelog. | The release |

**Tests use invented observations and a pretend internet,** as the photo tests do. The main ones:

- recordings arrive on the right sightings, in order, beside photos
- stop part-way, look again, and exactly the rest arrives
- nothing deleted comes back, even after the recycle bin is emptied
- one recording on two observations isn't offered again
- a file that isn't sound, a file that won't download, and iNaturalist being unavailable
- undo, then import again
- a 1.22.0 library updates to the new format with nothing lost

**What tests can't show:** that a real file from iNaturalist downloads and plays. At step 2, I'd ask you to import one of your own observations that has sound. If you have none, I'd ask to download one openly licensed recording.

## 7. Time and size

- **Looking:** iNaturalist is asked about 100 observations at a time, with a second's pause. For 5,000 observations, that's a minute or more.
- **Downloading:** a half-second pause after each file, as now, plus the download itself.
- **The installer** stays about the same size, as nothing new goes in it.

## 8. Not in this release

- **Other people's recordings,** for example to compare a call. They'd raise copyright questions.
- **Sending recordings to iNaturalist.**
- **eBird's recordings:** I haven't looked at whether its export links to them.

## 9. Your choice

**How should Thicket fetch what's missing for observations already imported?**

- **A button in Settings (my suggestion).** One click, and no new export file.
- **By importing the export again.** This makes today's message true with no new row in Settings, but you'd have to get an export file each time.

## 10. Step 1: what was done (26 Dec)

**Built:** fetching recordings with photos, looking for what's missing, and the list of files dealt with (data format 14). No screens yet.

**Different from the plan**
- **The list notes which observation each file is from.** iNaturalist lets two observations share a photo, so the photo's number alone wasn't enough. It also means that undoing an import clears its part of the list, so importing again is a fresh start.
- **A sighting with your own photos isn't offered iNaturalist's.** They'd probably be smaller copies of the same ones. The same goes for recordings, as 1.22.0's help said to add those yourself. If only some of a sighting's files arrived, the rest are still offered.
- **Files on other websites aren't offered.** Thicket doesn't connect to those sites, so they'd be offered for ever and never arrive.

**A fault this also fixes:** if an observation changed on iNaturalist, importing it again could bring back its photos if you'd deleted them all. (I saw this in the code, and didn't try it on 1.22.0.) Now it only brings what's new there.

**A problem found on the way:** updating the data took 33 seconds for a made-up library of 40,000 photos. For each photo, the database was reading through every iNaturalist sighting. With the order fixed, it takes less than a tenth of a second, and a test guards it.

**Tests:** 24 on downloading, 4 of them reworked from before. I also broke the code on purpose in 21 ways. The tests caught 19, so I added checks for the other two.

**Not tried yet:** a real download from iNaturalist (step 2), and the packaged app.

## 11. Step 2: what was done (26 Dec)

**In the import window:** the tick box is now "Also download the photos and recordings from iNaturalist". If a download is stopped or a file fails, the message says to use **Look for them** in Settings, which works.

**In Settings › Import & export:** the new row, shown once something has come from iNaturalist. It opens a small window that looks straight away, says how many files there are, and downloads only when you press the button. From there you can stop, look again, or try again if iNaturalist can't be reached.

**Also changed:** the online features, export and Thicket export wording now mentions recordings. 1.22.0 had missed these.

**Tests:** 11 for the screens. One follows the message's own instructions: it stops an import's download, goes to Settings, looks, and gets the rest. I broke the screens' code in 14 ways. The tests missed three at first, and now catch all of them.

**A real download works (27 Dec).** You have no observations with sound, so I used one CC0 recording, a Blackbird, with your permission. In a new, separate library, I imported the observation with the box unticked, and nothing was asked of iNaturalist. **Look for them** found the recording. It was downloaded only after pressing the button, saved with the sighting, and its picture was drawn. Looking again found nothing missing.

**For step 3:** the help page (its section on importing, and the line saying recordings aren't downloaded), the features and privacy pages, the specification, the changelog and the version number.

## 12. Step 3: preparing 1.23.0 (27 Dec)

**Written:** the changelog, the help page (the import steps, and a new part on getting what's missing), the features, home and privacy pages, the specification and the version number. The help page's picture of the import window is new, as its tick box changed.

**Also fixed on the website:** links to a part of a help section landed with its heading hidden under the page's top bar.

**One test failed once,** when the PC was busy: the one that types "robin" into the species box with French names on. It didn't fail again in 332 tries, so the cause isn't known. The search gave the right species for every part of the word. The test used to read the list as soon as it appeared. Now it waits for the finished list, and says what was in the box if that never comes.

**Someone has now listened:** the Blackbird, played in the packaged app, sounded right.

## 13. Why it's 1.23.1 (27 Dec)

The run for 1.23.0 stopped at the tests, so it was never published. The app was fine; a test from step 1 wasn't. An AudioMoth notes the time in UTC, and Thicket turns it into the PC's own time. The test expected British Summer Time, so it passed here and failed on GitHub's machine, whose clock is UTC.

The test now works in any time zone. All the tests can also be run here on a UTC clock (`TZ=UTC0`), which gave the same failure as GitHub. That's now part of the checks before a release.

The tag v1.23.0 stays on GitHub, without a release. **1.23.1 passed on its first run.** Its installer is 170.7 MB, the same as 1.22.0's.
