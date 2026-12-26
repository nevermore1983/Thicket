# A notice when there's a new version: plan

**Date:** 25 December 2026. **Target:** Thicket 1.21.0.

**Your choices (25 Dec):** offered in Settings and in the welcome window (unticked), and checked at most once a day.

**Step 1 done (25 Dec):** results in section 8. **Step 2 done (25 Dec):** results in section 9. **Released as 1.21.0 (25 Dec).**

At the moment, the only way to find out about a new version is to visit the website. This adds:

1. **A notice in Thicket** when a newer version is out. It's off until you turn it on.
2. **A "Check now" button,** for checking once without turning anything on.
3. **A small fix:** the species panel's right-hand margin, which long dates hide.

Thicket never downloads or installs a new version by itself. The notice opens the website, and you upgrade as you do now.

The data file's structure doesn't change, so there's no "Updating your data" step.

---

## 1. What you'd see

**In Settings › Online features,** a second row:

> **New versions** · Checks GitHub at most once a day, and tells you on the dashboard. Nothing about you or your sightings is sent.
> ☐ Tell me　[Check now]

- **Check now** answers beside the button: "You have the latest version", "Thicket 1.21.1 is available", or why it couldn't check.
- **"Allow online features" still rules everything.** With it off, both are greyed out, and the row says why. That tick box is on the map's row today, though it covers every online feature, so I'd give it a row of its own.

**On the dashboard,** a row at the top of **Needs attention**:

> **Thicket 1.21.1 is available**
> You have 1.21.0. Click to see what's new.

- **Clicking it** opens the website's changelog at that version, in your browser. The Download button is at the top of that page.
- **It goes away** once you've upgraded, or if you turn the notice off.
- **There's no pop-up,** and nothing interrupts you. If a check fails, for example with no internet, Thicket says nothing and tries again later. The log has the details.

## 2. How it finds out

Every release on GitHub already has a tiny file, `SHA256SUMS.txt`, which names its installer: `Thicket-Setup-1.20.1.exe`. GitHub has an address that always leads to the newest release's copy. I tried it today: 175 bytes, in about a second.

| Way to ask | Good | Bad |
|---|---|---|
| **The newest release's `SHA256SUMS.txt`** (my choice) | Already there, so releasing stays the same. Always matches what you can download. From the two addresses Thicket already uses for species packs. | Its layout now matters, so a test must guard it. |
| GitHub's service for programs (its API) | Made for this. | One more address to allow, and a limit of 60 requests an hour, shared by everyone on the same connection. |
| A file on Thicket's website | Simple. | The website updates about 15 minutes before a release is ready, so the notice could come too early. |

**Staying safe:**

- **Only the version number is used.** It must look exactly like one, or the answer is ignored. The web address you're sent to is built into Thicket, and never comes from the file.
- **Versions are compared as numbers.** As text, "1.9.0" would count as newer than "1.20.1".
- **It can't slow Thicket down.** It runs in the background after start-up, reads a few KB at most, and gives up after 10 seconds.

## 3. When it checks

- **Shortly after Thicket starts,** if it hasn't checked that day. If you leave Thicket open, it also checks after midnight.
- **Thicket remembers** the day it last checked and the newest version it found. So the notice still shows when you're offline, and starting Thicket five times doesn't mean five checks.
- **This is kept with your settings,** but saved separately, so a check doesn't redraw every page or cause an extra backup.

## 4. Privacy

The privacy page says Thicket makes "no update checks". That stops being true for anyone who turns this on, so the page has to change on the day 1.21.0 comes out:

- **A fourth row in its table,** saying what GitHub is told: that it's Thicket, and which version you have. As with any website, it sees your internet address.
- **Species packs and iNaturalist photos too:** Thicket already names itself and its version when it fetches those. The page doesn't say so, and it should.
- **A public number:** GitHub shows how many times each release file has been downloaded. Anyone could see roughly how many checks there have been, but not who made them.

The help page gets a short section, and the specification's "In-app update check: Later" is updated.

## 5. The species panel

In the species panel, "First seen" and "Last seen" show their dates in the same large type as the numbers. Two long dates side by side can be up to 18 px too wide, which hides the margin on the right.

The fix: dates in those two boxes get slightly smaller type. The numbers stay as they are.

---

## 6. Steps

1. **The check, Settings and the dashboard row,** plus the species panel fix, with tests. They use pretend answers, so they never go online:
   - Newer, same and older versions; 1.9 against 1.20; a damaged, empty or huge answer; no internet.
   - Nothing goes online while the notice is off, or while online features are off, whatever else you do in Thicket.
   - One check a day, and no more; a PC clock that was wrong; the row going away after upgrading.
   - The release instructions still write the installer's name the way Thicket reads it.
   - One real check by hand, with a copy that believes it's an older version.
   - Screenshots for you to look at.
2. **The website's words** (privacy and help), for you to read.
3. **Publish 1.21.0,** with your OK.

The first notice anyone can get is for the version *after* 1.21.0, as older versions can't check.

## 7. Your choices

1. **Where to offer it:**
   - **A (recommended):** in Settings, and also as an unticked box on the last page of the welcome window, which only new users see. Otherwise few people would find it.
   - **B:** in Settings only.
2. **How often it checks, when it's on:**
   - **A (recommended):** at most once a day. A fix for a serious fault would reach you the next day.
   - **B:** at most once a week. There'd be fewer notices, as some weeks have had several releases.

## 8. Step 1: built (25 Dec)

- **As planned:** the tick box and "Check now" in Settings, the row at the top of "Needs attention", the box in the welcome window, and the species panel's dates.
- **Settings also shows the answer,** with a "See what's new" link when there's a newer version.
- **Turning it on checks straight away,** unless today's check has been made. "Check now" counts as the day's check.
- **With no sightings yet,** the dashboard shows its welcome instead of the cards, so the notice waits for your first sighting. Settings shows it either way.
- **A real check:** a copy that believed it was 1.19.0 asked GitHub, and was told about 1.20.1 in 0.8 seconds. The link led to that version's notes.
- No page scrolls sideways because of the new row, from 1,024 to 1,700 px, and long dates now fit the species panel.

**Checks:** 1,183 tests pass, 35 of them new. I broke the code in 15 ways, and the tests caught 13 at first. The two misses were tests I hadn't written: the notice going when online features are turned off, and the check when Thicket starts. All 15 are caught now.

**A fault in an older test, fixed:** a photo viewer test failed in one run. The cause was another test, which closes a window or menu shortly after it opens. If a menu closed by itself first, which happens on a busy PC, the test's timer stayed behind and closed a later test's window. 1.20.1's code does the same, so this didn't come from the new work. Thicket itself was never affected, but it could have stopped a release on GitHub.

## 9. Step 2: the website's words (25 Dec)

- **Privacy page:** a fourth row for new versions, "no update checks" removed, and a line saying that Thicket gives its name and version when it goes online. It also mentions GitHub's public download counts.
- **The map is different.** Its background is fetched by the browser engine inside Thicket, which doesn't mention Thicket. It gives its own name and version, and says it's on Windows. The page now says that too.
- **Help page:** a new section, "Hearing about new versions".
- **The specification** now lists the check.

These go live with 1.21.0, not before.

## 10. Step 3: 1.21.0 prepared (25 Dec)

- The changelog and the version number. The privacy and help pages go live with it.
- All 1,183 tests pass, and the packaged app passes its self-test.
- Still to come, on GitHub before it publishes: all the tests again, and the install, upgrade and uninstall checks.

## 11. The first release run failed (25 Dec)

v1.21.0's first run on GitHub stopped at one test, so nothing was published. Installing the UK species list took 32.8 seconds, and the test allows 30.

- **Thicket hasn't got slower.** That code is the same as in 1.20.1, and it takes 12 seconds on the PC it's developed on. GitHub's machine was slow: all the tests took 644 seconds, against 317 to 563 for the eight releases before.
- **The three timed tests now allow four times as long on GitHub,** and are as strict as before everywhere else.
- **The second attempt passed, and published 1.21.0.** It was the same tag and the same code, without the change to the timed tests. The tests took 585 seconds.
