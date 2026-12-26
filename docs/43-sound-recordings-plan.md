# Sound recordings on sightings: plan

**Date:** 26 December 2026. **Target:** Thicket 1.22.0.

**Your choices (26 Dec):** the spectrogram now, and iNaturalist's recordings in a later release.

**Steps 1 and 2 done (26 Dec):** results in sections 10 and 11. Step 3's notes are in section 12. **Released as 1.22.0 (26 Dec).**

Plenty of birds are heard and never seen, and the recording is then the only evidence. At the moment, Thicket has nowhere to keep one. This adds:

1. **Recordings on a sighting,** beside its photos.
2. **A player** in the sighting's panel, with a picture of the sound.
3. **The same care as photos:** backups, restore, the health check, the recycle bin and exports.

Your original files are never changed, and nothing is uploaded.

**The data file changes** (to format 13), so the first start shows "Updating your data". Thicket makes a safety copy first, as before. After that, an older Thicket can't open your data.

---

## 1. What you'd see

**In the sighting form,** a **Recordings** row under Photos:

> **Recordings** · [Add recordings…] or drop them here
> ♪ chiffchaff.wav · 0:42　[Remove]

- **Date and time** are filled in from the recording when it has them, and only if you haven't set them yourself. A note says where they came from, as with photos.
- **Evidence** changes from Seen to **Heard** on a new sighting, if you haven't chosen it yourself and there are no photos. The note says so.

**In the sighting's panel,** a player for each recording:

> ▶　[ a picture of the sound, with a line that moves as it plays ]　0:12 / 0:42

- **The picture is a spectrogram:** time runs left to right, high notes are at the top, and louder sounds are stronger. Many birds can be recognised by its shape. Click anywhere in it to play from there.
- **One plays at a time,** and it stops when you close the panel or open another sighting.

**On the Sightings page,** a filter: **With recordings**.

## 2. Which files

**WAV, MP3, M4A, AAC, FLAC, Ogg, Opus, AIFF and AMR.** That covers phones, Merlin (which saves WAV) and most field recorders.

I tried the sound player that comes with Qt, the toolkit Thicket is built on:

| One-minute test file | Opens | Time to read all of it |
|---|---|---|
| WAV | Yes | 0.1 s |
| M4A | Yes | 0.5 s |
| MP3 | Yes | 0.5 s |
| FLAC | Yes | 0.7 s |
| WAV, ten minutes | Yes | 2.1 s |

Qt says it can also read the other formats. Step 1 tested each one: see section 10.

**Big files:** a WAV takes about 6 MB a minute, so an hour is about 350 MB, and your backups keep a second copy. Thicket asks before adding a file over 100 MB, and refuses one over 500 MB.

## 3. When it was recorded

Unlike photos, sound files have no standard place for the date. Thicket would look in this order:

1. **An AudioMoth's own note,** which it writes inside each WAV file.
2. **The file's name,** if it holds a full date and time, such as `20260503_051200.WAV`.
3. **The date inside an M4A,** which phones usually write. It can be when the recording ended, so the name comes first.
4. **Otherwise it leaves the date alone,** and you set it as you do now.

**The catch is the time zone.** Some recorders use universal time (UTC), which is an hour behind the clock in a British summer. AudioMoth does this unless it's told otherwise. Its file names don't say so, but its note does, which is why the note comes first. For any other recorder, the time in the name is taken as clock time, so it's a suggestion you can see and change.

The date Windows shows for a file isn't used, because copying often changes it. Positions aren't read either: recordings rarely have one.

## 4. How it's stored

- **The files** go in a `sounds` folder beside `photos`, in the same way: by year and month, named by their contents. Adding the same file twice stores it once.
- **One recording can be on several sightings.** A dawn chorus might have six species in it.
- **There are two new tables:** one for recordings, and one for which sightings they belong to.

| Way to store them | Good | Bad |
|---|---|---|
| **Their own tables** (my choice) | The photo pages, grid, viewer and Inbox don't change, so they can't break. | Backups, exports and the health check each need to learn about a second kind of file. |
| In the photo table, marked as sounds | Backups would cover them straight away. | Everything that shows photos would have to remember to leave sounds out. Miss one, and you'd get a broken picture. |

**Removing a recording** from its last sighting puts it in the recycle bin for 30 days, and you can undo it. Recordings don't get an Inbox in this version.

## 5. Looking after them

This part matters most: a recording that isn't backed up could be lost.

- **Backups** copy new recordings, as they do photos. Restoring brings them back.
- **The health check** looks for missing or changed files, and can bring them back from a backup.
- **The complete export** (.zip) includes them, and importing it brings them back. An older Thicket would refuse an export that has recordings and ask you to update. Otherwise it would leave them out without saying so.
- **Exports for sharing** don't include recordings. A recording can hold voices, and some recorders write details such as the position into the file.

## 6. What it adds to the download

Qt's player needs about 22 MB of extra files on disk, most of it FFmpeg, the library that reads the formats. The installer is 164 MB now. It should grow by less than 22 MB because it's compressed, and step 2 measures it.

| Way to play | Good | Bad |
|---|---|---|
| **Qt's player, using FFmpeg** (my choice) | Opened every test file. It's the one Qt is developing. | The larger download. |
| Qt's player, using Windows' own sound support | Adds only about 2 MB. | Qt is dropping it in its next major version. In my try it reported every test file as unplayable. |
| Open the file in your usual music app | Adds nothing. | No player or picture in Thicket. |

FFmpeg's licence (LGPL 2.1 or later) fits with Thicket's. It has to be named in the third-party notices.

## 7. What it doesn't do

- **Record from your PC's microphone,** or edit and trim recordings.
- **Identify the bird.** Merlin does that well.
- **Video.**
- **Bat recordings:** the sound is too high to hear, and the picture stops at 12 kHz, so they'd be stored but not much use.

## 8. Steps

1. **Storing and looking after them:** the data file, reading each format, dates, backups, restore, the health check, the recycle bin and exports. Nothing to see yet.
2. **The screens:** the form, the player and its picture, and the filter. Then a packaged build, to check that it plays there and measure its size.
3. **Release 1.22.0:** the help, features and privacy pages, the specification, the changelog and the version number.

**Checks along the way**
- Every format in the list, and files that are empty, damaged, or not really sound.
- Backup, wipe, restore: the recordings come back identical. The same for the complete export.
- Data from 1.21.0 upgrades, with nothing lost.
- A PC with no speakers or headphones: a clear message, not an error. GitHub's test machines may be like this, so the tests mustn't need any.
- The spectrogram is made in the background and kept, so opening a sighting stays quick.
- 1.22.0 is also the first real test of the new-version notice: a PC on 1.21.0 with the notice turned on should be told.

## 9. Your choices (made 26 Dec)

1. **The spectrogram: include it now?** I suggest yes. It's what makes a recording useful for identification, and the same picture is where you click to move around. Without it, there'd be a plain bar.
2. **Recordings from iNaturalist: now or later?** Thicket already marks a sound-only observation as Heard, but doesn't fetch the sound. Its sound files are on a site Thicket already uses for photos. I suggest later, in a release of its own, once recordings are working well.
3. **What do you record with?** For example Merlin, your phone's recorder, or an AudioMoth. One file name from it is enough for me to check that the date and time are read correctly. I don't need the recording itself.

**Sources:** [Qt Multimedia](https://doc.qt.io/qt-6/qtmultimedia-index.html) (its two players, and the Windows one being dropped), [Qt's page on FFmpeg](https://doc.qt.io/qt-6/qtmultimedia-attribution-ffmpeg.html) (the licence), [eBird: smartphone recording tips](https://support.ebird.org/en/support/solutions/articles/48001064305-smartphone-recording-tips) (Merlin and WAV).

## 10. Step 1 results (26 Dec)

**Done:** recordings can be stored, dated, backed up, restored, health-checked, exported and imported. Nothing shows in Thicket yet: the form and the player are step 2.

**What was checked**
- **All 1,261 tests pass,** 78 of them new. The tests were tried against 23 deliberate mistakes in the code. Four showed gaps, so I added the missing tests. One is still not caught: it removes a second safeguard in the backup clean-up, and the first one (the backup just made lists every recording) still does the job.
- **Backup, wipe, restore:** with everything gone but the backup, the recordings came back identical, including one in the recycle bin. This was tried with both kinds of backup, whole and in parts.
- **The complete export** brings recordings into an empty library identically. An export without recordings is still in the old layout, so 1.21.0 can read it.
- **Upgrading:** in copies of two made-up libraries of 20,000 sightings, the new step added its two tables and left all 23 others exactly as they were. A backup made before the upgrade restores too.
- **Size:** an hour of WAV (346 MB) was added in 0.5 seconds.

**Formats:** a test file of each kind opens: WAV, MP3, M4A, AAC, FLAC, Ogg, Opus, AIFF and AMR. One gap: Ogg files usually hold a kind of sound called Vorbis. Qt includes a reader for it, but I had no such file to try.

**Changed from the plan**
- **AudioMoth times are read properly,** time zone included (section 3).
- **A recording in the recycle bin remembers its sighting,** so restoring it puts it back there. Photos go to the Inbox instead, which recordings don't have.
- **If you add a recording and then close the form without saving,** the copy goes to the recycle bin after a day.

**Not tried:** files from a real recorder. The date styles, and the AudioMoth note, have only been tested with made-up files.

**For step 2:** the packaged app leaves out Qt's sound library until then, so only a copy run from the source can add recordings. Emptying the recycle bin in Settings must also remove recordings, and the bin must list them.

## 11. Step 2 results (26 Dec)

**Done:** recordings can be added on the sighting form and played, with their picture, in the sighting's panel. There's a "With recordings" filter on the Sightings page, and the recycle bin lists, restores and empties them. The packaged app reads, draws and plays sound.

**Size:** 21 MB more on disk (584 MB to 605 MB). The new files compress to about 7.5 MB, so the installer should grow by about that. The release run will show the real figure.

**Speed:** the picture of a ten-minute recording takes about 2.5 seconds, so an hour takes about 15. It's made in the background, once, and kept with the thumbnails. Closing the panel stops it.

### FFmpeg could write into the data file

This was the most important thing found in this step. **No released version has the problem,** because none includes FFmpeg.

While the new tests ran, one of them found its (made-up) data file damaged. In the middle of it was FFmpeg's own message: "Input #0, wav, from…".

- **Why:** Windows gives a program a number, called a handle, for its error messages. FFmpeg notes that number when it loads, and prints details of every file it opens there. If the number is closed, Windows can give it to the next file that's opened. If that's the data file, the messages go into it.
- **Could it have happened to you?** Probably rarely. The installed app normally has no such number at all. But a program that starts Thicket can pass it an out-of-date one.
- **The fix is two safeguards, either of which is enough.** FFmpeg is loaded while the number points at Windows' bin (`NUL`), and it's told to print nothing. If neither can be done, there's no sound rather than a risk to your data. The installed app also does the first for every other library, before it opens any file.
- **How it was checked:** both ways it can happen are now tests, each with only one safeguard working. Without safeguards, the damage happened every time. Afterwards I checked every data file the full set of tests left behind: the only damaged ones were those damaged on purpose.

**Also changed**
- **Photos and recordings can be dropped on either box** in the form. Each goes to the right place.
- **Both boxes can be reached with the keyboard.** The photo box couldn't be before.
- **Closing a form straight after opening it** could cause an error in the background. It no longer does.

**Not tried:** listening. The tests are silent, so nobody has yet heard Thicket play a recording. Files from a real recorder haven't been tried either.

**For step 3:** the help, features and privacy pages, the specification, the changelog and the version number.

## 12. Step 3: preparing 1.22.0 (26 Dec)

**Written:** the changelog, a help section, a card on the features page, two changes to the privacy page, the specification and the version number. The download size on the home page now says about 170 MB. It said 150, but 1.21.0 was already 164.

### Windows without its media features

Qt's sound plugin needs three files that belong to Windows (`mfplat.dll`, `mf.dll` and `mfreadwrite.dll`). The "N" editions of Windows come without them until the free Media Feature Pack is added.

- **What happened without the plugin:** Qt gave no error. It read a two-second test file as a thousandth of a second long, and Thicket would have stored that.
- **Now Thicket notices,** doesn't add the recording, and says to add the Media Feature Pack. If the Windows files are there but the plugin still won't load, it says to install Thicket again. Both are tested.
- **Not tried on a real "N" edition.** The tests imitate one by hiding the plugin.

GitHub's build machine might have lacked those files too, so the release run now adds that part of Windows when it's missing. On the 1.22.0 run that step finished in under a second, so the files were probably there already.

### The release

- **It passed on the first attempt,** including the first sound tests on GitHub. The tests took 691 seconds.
- **The installer is 170.7 MB.** 1.21.0's was 164.
- **The version tag was pushed first, and the website only after the release had passed,** so the site never described a version that couldn't be downloaded.
- **Someone has now listened:** a recording played in the packaged app before the release sounded right.

**Also:** the complete export is now called "Everything, with photos and recordings (.zip)".
