"""Automatic, verified backups.

Each backup is a consistent snapshot of the database (SQLite's backup API) plus
a mirror of the photo library and the sound recordings. Neither ever changes once
stored, so the mirror only ever copies new files. Snapshots are kept on a rotating schedule:
the newest per day for 7 days, per week for 4 weeks, per month for 12 months,
plus every manual backup.

Since 1.14.0 (docs/32) a backup is only your own data (`.backup`), with the species
lists kept once in `species` and shared by every backup while they stay the same. The
first backup of each month is made whole (`.db`), as every backup used to be, and the
newest whole backup is always kept: it doesn't depend on any species copy.
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from wildlife import __version__
from wildlife.config.paths import DataPaths
from wildlife.data import backup_parts, restore, snapshot
from wildlife.data.db import Database
from wildlife.data.files import copy_atomically, remove_stale_parts, write_atomically
from wildlife.data.migrate import current_version
from wildlife.data.repositories import photos as photos_repo
from wildlife.data.repositories import sounds as sounds_repo
from wildlife.data.repositories import taxa as meta_repo
from wildlife.domain.errors import BackupError
from wildlife.services.events import EventHub
from wildlife.services.settings import SettingsService

log = logging.getLogger(__name__)
KEEP_DAILY, KEEP_WEEKLY, KEEP_MONTHLY = 7, 4, 12
# "2026-10-11_093012_auto.db", or "2026-10-11_093012-2_manual.db" for a second one that
# second. Any other .db file in the folder isn't one of Thicket's backups: left alone.
SNAPSHOT_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}(-\d+)?_[a-z]+$")
# A photo or recording in the library (and its backup copy) is named by its content hash
LIBRARY_FOLDERS = ("photos", "sounds")
LIBRARY_FILE = re.compile(r"^[0-9a-f]{64}\.[a-z0-9]+$")
# Safety copies, in the data folder's safety-copies: the data as it was before an upgrade
# changed it ("2026-12-05_101500_before-upgrade-v9-to-v10.db") or a restore replaced it
# ("..._before-restore.db"). A "-damaged" folder (a file too damaged to read, kept as it
# was, in case it can be rescued) and anything else there are never touched.
SAFETY_COPY_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2}_\d{6})_before-(restore|upgrade-v\d+-to-v\d+)$")
KEEP_SAFETY_COPIES, KEEP_SAFETY_DAYS = 3, 90


@dataclass(frozen=True, slots=True)
class BackupResult:
    when: str  # UTC ISO time
    kind: str  # auto | manual | exit
    ok: bool
    snapshot: str
    sightings: int
    photos_copied: int
    seconds: float
    message: str


@dataclass(frozen=True, slots=True)
class SlimResult:
    slimmed: int  # whole backups rewritten as your own data and a species copy
    freed: int  # bytes


@dataclass(frozen=True, slots=True)
class SpeciesCheck:
    """What `BackupService.check_species_copies` found."""

    sound: int  # species copies in use that passed the full check
    broken: dict[str, int]  # fingerprint -> backups using it, its copy damaged or missing
    unreadable: int  # species copies that couldn't be read just now
    current: str | None  # the fingerprint of your data file's species lists now
    whole: datetime | None  # when the newest whole backup was made (UTC)

    @property
    def remade_next(self) -> int:
        """Backups whose species copy the next backup makes again: your species lists are
        still the ones they use."""
        return sum(n for fp, n in self.broken.items() if fp == self.current)

    @property
    def lost(self) -> int:
        """Backups that can't be restored: their species copy can't be made again."""
        return sum(n for fp, n in self.broken.items() if fp != self.current)


class BackupService:
    def __init__(
        self, paths: DataPaths, db: Database, events: EventHub, settings: SettingsService
    ) -> None:
        self._paths, self._db, self._events, self._settings = paths, db, events, settings
        self._changed_since_backup = False
        self._lock = threading.Lock()
        self._stop_slimming = threading.Event()
        events.subscribe(self._on_change)

    def _on_change(self, event) -> None:
        if event.topic in ("sightings", "places", "photos", "sounds", "taxa"):
            self._changed_since_backup = True

    # ---- where ---------------------------------------------------------------
    def folder(self) -> Path:
        chosen = self._settings.current.backup_folder
        if not chosen:
            return self._paths.root / "backups"
        earlier = Path(chosen) / "WildLife Backups"  # made before the app was renamed
        return earlier if earlier.is_dir() else Path(chosen) / "Thicket Backups"

    def uses_default_folder(self) -> bool:
        return not self._settings.current.backup_folder

    # ---- status --------------------------------------------------------------
    def last_result(self) -> BackupResult | None:
        with self._db.connection() as conn:
            raw = meta_repo.get_meta(conn, "last_backup")
        return BackupResult(**json.loads(raw)) if raw else None

    def is_due(self, now: datetime | None = None) -> bool:
        if not self._settings.current.auto_backup:
            return False
        last = self.last_result()
        if last is None or not last.ok:
            return True
        now = now or datetime.now(UTC)
        return now - datetime.fromisoformat(last.when) > timedelta(hours=24)

    def needed_on_exit(self) -> bool:
        return self._settings.current.auto_backup and self._changed_since_backup

    # ---- doing it -------------------------------------------------------------
    def backup_now(self, kind: str = "manual") -> BackupResult:
        """Back up now. One backup runs at a time: a second request (the start-up
        backup, "Back up now", the backup on exit) waits for the first to finish."""
        with self._lock:
            # Cleared before the snapshot, so a change saved while this backup runs
            # still counts as "not backed up yet" (it's after the snapshot)
            changed, self._changed_since_backup = self._changed_since_backup, False
            try:
                return self._backup_now(kind)
            except BaseException:
                self._changed_since_backup |= changed  # nothing was backed up after all
                raise

    def _backup_now(self, kind: str) -> BackupResult:
        started = time.perf_counter()
        when = datetime.now(UTC)
        root = self.folder()
        try:
            (root / "snapshots").mkdir(parents=True, exist_ok=True)
            probe = root / ".write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError as exc:
            result = self._record(
                BackupResult(
                    when.isoformat(),
                    kind,
                    False,
                    "",
                    0,
                    0,
                    time.perf_counter() - started,
                    f"The backup folder isn't available ({root}). Is the drive connected?",
                )
            )
            raise BackupError(result.message, detail=str(exc)) from exc

        made = when.strftime("%Y-%m-%d_%H%M%S")
        stamp, n = made, 1
        while _taken(root / "snapshots", stamp):  # more than one backup within a second
            n += 1
            stamp = f"{made}-{n}"
        name = f"{stamp}_{kind}"
        whole = self._paths.backup_work / f"{name}.db.part"  # the snapshot, before it's split
        try:
            whole.unlink(missing_ok=True)  # left by a backup cut off part way
            with self._db.connection() as conn:
                snapshot.take_snapshot(conn, whole)
                schema = current_version(conn)
                photos = photos_repo.all_rel_paths(conn)
                sounds = sounds_repo.all_rel_paths(conn)
            target, check, species = self._keep(root, name, whole, when)
            copied = self._mirror(root, photos)
            recordings = self._mirror(root, sounds)
            manifest = {
                "app_version": __version__,
                "schema_version": schema,
                "created_utc": when.isoformat(),
                "kind": kind,
                "integrity": check.integrity,
                "counts": check.counts,
                "photos_in_library": len(photos),
                "sounds_in_library": len(sounds),
                "species": species,  # its species copy (None: a whole backup)
                "whole": species is None,
            }
            (root / "snapshots" / f"{name}.json").write_text(
                json.dumps(manifest, indent=2), encoding="utf-8"
            )
            self._rotate(root / "snapshots")
            self._slim_older_whole(root)
            self._prune_species(root)
            self._prune_mirror(root, [*photos, *sounds])
        except BackupError as exc:
            self._record(
                BackupResult(
                    when.isoformat(),
                    kind,
                    False,
                    "",
                    0,
                    0,
                    time.perf_counter() - started,
                    exc.user_message,
                )
            )
            raise
        except OSError as exc:
            result = self._record(
                BackupResult(
                    when.isoformat(),
                    kind,
                    False,
                    "",
                    0,
                    0,
                    time.perf_counter() - started,
                    "The backup couldn't be written. Check there is free space on the backup drive.",
                )
            )
            raise BackupError(result.message, detail=str(exc)) from exc
        finally:
            whole.unlink(missing_ok=True)  # kept as a species copy, or no longer needed
        try:
            restore.remember_backup_folder(self._paths, root)
        except OSError:
            log.warning("Couldn't note where backups are kept")
        result = BackupResult(
            when.isoformat(),
            kind,
            True,
            str(target),
            check.counts.get("sighting", 0),
            copied,
            round(time.perf_counter() - started, 2),
            "Backed up and verified",
        )
        log.info(
            "Backup %s: %s sightings, %s new photos, %s new recordings, %.2f s",
            name,
            result.sightings,
            copied,
            recordings,
            result.seconds,
        )
        return self._record(result)

    def _keep(
        self, root: Path, name: str, whole: Path, when: datetime
    ) -> tuple[Path, snapshot.Verification, str | None]:
        """Keep snapshot `whole` as backup `name`: as your own data, with the species copy
        it goes with (docs/32), or whole: the first backup of the month, or a data file
        that can't be split. Returns the backup, its check, and its species copy's
        fingerprint (None: whole)."""
        fingerprint = backup_parts.fingerprint(whole)
        if fingerprint is None or not _whole_this_month(root / "snapshots", when):
            target = root / "snapshots" / f"{name}.db"
            copy_atomically(whole, target)
            return target, _checked_or_removed(target), None
        return self._keep_parts(root, name, whole, fingerprint)

    def _keep_parts(
        self, root: Path, name: str, whole: Path, fingerprint: str
    ) -> tuple[Path, snapshot.Verification, str]:
        """Your own tables from snapshot `whole` as backup `name`, checked. The species
        copy is written, and checked in full, only if there's none for these species
        lists yet (or the last one was set aside as damaged)."""
        if links := backup_parts.broken_links(whole):
            raise BackupError(
                "The backup copy failed its check, so it was discarded. Your data is fine.",
                detail=f"{links} rows point at something missing",
            )
        species = backup_parts.species_copy(root, fingerprint)
        if not species.exists():
            species.parent.mkdir(parents=True, exist_ok=True)
            copy_atomically(whole, species)
            _checked_or_removed(species)
            log.info("Species copy %s… kept for the backups", fingerprint[:12])
        target = root / "snapshots" / f"{name}{backup_parts.SUFFIX}"
        backup_parts.write_own(whole, target, fingerprint)
        return target, _checked_or_removed(target, links=False), fingerprint

    def _record(self, result: BackupResult) -> BackupResult:
        with self._db.transaction() as conn:
            meta_repo.set_meta(conn, "last_backup", json.dumps(asdict(result)))
        self._events.publish("backup")
        return result

    def _mirror(self, root: Path, rel_paths: list[str]) -> int:
        """Copy library files the backup folder hasn't got yet, to the same place in it
        ('photos/2026/05/<hash>.jpg'). Returns how many were new."""
        copied = 0
        for rel in rel_paths:
            source, dest = self._paths.root / rel, root / rel
            if dest.exists() or not source.exists():
                continue
            copy_atomically(source, dest)
            copied += 1
        return copied

    def _prune_mirror(self, root: Path, current: list[str]) -> int:
        """Remove photo and recording copies from the backup that nothing needs any more:
        not your library, and not any backup still kept (so each one restores with all
        its files). If any kept backup can't be read, nothing is removed this time."""
        needed = set(current)
        try:
            for snap in _snapshots_in(root / "snapshots"):
                needed |= snapshot.library_paths(snap)
        except sqlite3.Error as exc:
            log.warning("Backup file tidy-up skipped (a backup couldn't be read): %s", exc)
            return 0
        removed = 0
        copies = [f for name in LIBRARY_FOLDERS for f in (root / name).rglob("*")]
        for f in copies:
            if not (f.is_file() and LIBRARY_FILE.match(f.name)):
                continue  # only Thicket's own copies are ever removed
            if f.relative_to(root).as_posix() not in needed:
                try:
                    f.unlink()
                    removed += 1
                except OSError as exc:
                    log.info("Left backup copy %s: %s", f.name, exc)
        if removed:
            log.info("Backup: removed %d file copies no kept backup needs", removed)
        return removed

    def _rotate(self, folder: Path) -> None:
        """Keep newest-per-day (7), per-week (4), per-month (12) automatic snapshots; all
        manual ones; and the newest whole backup, which needs no species copy."""
        snaps = _snapshots_in(folder)
        keep: set[Path] = set(_whole(snaps)[:1])
        days: list[str] = []
        weeks: list[str] = []
        months: list[str] = []
        for snap in snaps:
            stamp, kind = (
                snap.stem.split("_")[0],
                snap.stem.rsplit("_", 1)[-1],
            )  # "2026-10-11_093012_auto"
            if kind == "manual":
                keep.add(snap)
                continue
            day = datetime.strptime(stamp, "%Y-%m-%d")
            buckets = (
                (days, stamp, KEEP_DAILY),
                (weeks, f"{day.isocalendar()[0]}-W{day.isocalendar()[1]}", KEEP_WEEKLY),
                (months, stamp[:7], KEEP_MONTHLY),
            )
            for seen, bucket, limit in buckets:
                if bucket not in seen and len(seen) < limit:
                    seen.append(bucket)
                    keep.add(snap)
        for snap in snaps:
            if snap not in keep:
                snapshot.remove(snap)
        remove_stale_parts(folder)  # snapshots interrupted before they finished
        remove_stale_parts(folder.parent / "species")
        for name in LIBRARY_FOLDERS:
            remove_stale_parts(folder.parent / name, recursive=True)
        remove_stale_parts(self._paths.backup_work)

    def slim_old_backups(self) -> SlimResult:
        """Choice 2 (docs/32): rewrite every whole backup but the newest as your own data
        and a species copy, then remove the whole one. Run in the background at start-up:
        the first time 1.14.0 starts it slims the backups made before then.

        One backup at a time, letting go in between, so a backup asked for meanwhile (the
        backup on exit, say) waits for one at most. Stops when Thicket closes
        (`stop_slimming`); the rest are done the next time it starts. One that can't be
        slimmed stays whole, as it was."""
        self._stop_slimming.clear()
        root, tried, slimmed = self.folder(), set(), 0
        before = _usage(root)
        while not self._stop_slimming.is_set():
            with self._lock:
                left = [p for p in _whole(_snapshots_in(root / "snapshots"))[1:] if p not in tried]
                if not left:
                    break
                tried.add(left[0])
                slimmed += self._slim(root, left[0]) is not None
        if slimmed:
            with self._lock:
                self._prune_species(root)
        freed = max(before - _usage(root), 0)
        if slimmed:
            log.info("Slimmed %d whole backups: %.0f MB freed", slimmed, freed / 1e6)
        return SlimResult(slimmed, freed)

    def stop_slimming(self) -> None:
        """Thicket is closing: `slim_old_backups` stops after the backup it's on."""
        self._stop_slimming.set()

    def _slim_older_whole(self, root: Path) -> None:
        """Rewrite as your own data and a species copy the whole backups that pruning
        kept, but a newer whole backup has replaced (each month's first backup is
        whole). Only those made whole by this version (manifest "whole"): backups made
        before 1.14.0 are slimmed at start-up instead."""
        for path in _whole(_snapshots_in(root / "snapshots"))[1:]:
            if _manifest(path).get("whole"):
                self._slim(root, path)

    def _slim(self, root: Path, path: Path) -> Path | None:
        """A whole backup rewritten as your own data and its species copy. The whole file
        goes only once the new one is written and checked; if anything goes wrong it
        stays as it was. Returns the new backup, or None if it stays whole."""
        try:
            fingerprint = backup_parts.fingerprint(path)
            if fingerprint is None:
                return None
            target, _, _ = self._keep_parts(root, path.stem, path, fingerprint)
            if not backup_parts.same_own_rows(path, target):  # before the whole one goes
                target.unlink(missing_ok=True)
                raise BackupError("Its slimmed form didn't hold exactly the same data.")
        except (BackupError, OSError, sqlite3.Error) as exc:
            log.warning("Left the whole backup %s as it was: %s", path.name, exc)
            return None
        try:
            for extra in ("", "-wal", "-shm"):
                Path(str(path) + extra).unlink(missing_ok=True)
        except OSError as exc:  # never both kinds of the same backup
            target.unlink(missing_ok=True)
            log.warning("Left the whole backup %s as it was: %s", path.name, exc)
            return None
        manifest = _manifest(path) | {"species": fingerprint, "whole": False}
        try:
            write_atomically(
                path.with_suffix(".json"),
                lambda tmp: tmp.write_text(json.dumps(manifest, indent=2), encoding="utf-8"),
            )
        except OSError as exc:  # the manifest is only a description: the backup is sound
            log.info("Couldn't update %s: %s", path.with_suffix(".json").name, exc)
        log.info("Slimmed the whole backup %s", path.name)
        return target

    def _prune_species(self, root: Path) -> int:
        """Remove the species copies no kept backup uses, and those set aside as damaged
        once made again or no longer needed. If any kept backup can't be read, nothing
        is removed this time (it might need one of them)."""
        needed: set[str] = set()
        try:
            for snap in _snapshots_in(root / "snapshots"):
                if snap.suffix == backup_parts.SUFFIX:
                    needed.add(backup_parts.species_of(snap))
        except (sqlite3.Error, OSError) as exc:
            log.warning("Species copies not tidied (a backup couldn't be read): %s", exc)
            return 0
        removed = 0
        for copy in backup_parts.species_copies(root):
            remade = copy.suffix == backup_parts.SET_ASIDE and copy.with_suffix(".db").exists()
            if copy.stem in needed and not remade:
                continue
            try:
                copy.unlink()
            except OSError as exc:
                log.info("Left species copy %s: %s", copy.name, exc)
                continue
            log.info("Removed species copy %s… (no backup uses it)", copy.stem[:12])
            removed += 1
        return removed

    def check_species_copies(self) -> SpeciesCheck:
        """Check in full every species copy a kept backup uses (docs/32 section 4): it
        reads every page, so it finds faults the disk made since. A damaged copy is set
        aside: if your species lists are still the same, the next backup makes it again,
        and the backups that use it can be restored again. One that can't be read just
        now (the drive was unplugged) is left as it is."""
        with self._lock:  # not while a backup is writing or removing species copies
            root = self.folder()
            snaps = self.snapshots()
            uses: dict[str, int] = {}
            for snap in snaps:
                if snap.suffix == backup_parts.SUFFIX:
                    try:
                        fingerprint = backup_parts.species_of(snap)
                    except (sqlite3.Error, OSError):
                        continue  # not a species copy's problem
                    uses[fingerprint] = uses.get(fingerprint, 0) + 1
            sound, unreadable, broken = 0, 0, {}
            for fingerprint, n in uses.items():
                copy = backup_parts.species_copy(root, fingerprint)
                state = backup_parts.condition(copy) if copy.exists() else backup_parts.DAMAGED
                if state == backup_parts.SOUND:
                    sound += 1
                elif state == backup_parts.UNREADABLE:
                    unreadable += 1
                else:
                    if copy.exists():
                        try:
                            backup_parts.set_aside(copy)
                            log.warning("Species copy %s… is damaged: set aside", fingerprint[:12])
                        except OSError as exc:
                            log.warning("Couldn't set aside species copy %s: %s", copy.name, exc)
                    broken[fingerprint] = n
            current = self._current_fingerprint() if broken else None
        whole = _whole(snaps)
        return SpeciesCheck(
            sound,
            broken,
            unreadable,
            current,
            restore.describe(whole[0]).created if whole else None,
        )

    def _current_fingerprint(self) -> str | None:
        """The fingerprint of your data file's species lists now (from a snapshot: the
        data file itself may have recent changes in its -wal side file)."""
        work = self._paths.backup_work / "fingerprint.db.part"
        try:
            work.unlink(missing_ok=True)
            with self._db.connection() as conn:
                snapshot.take_snapshot(conn, work)
            return backup_parts.fingerprint(work)
        except (OSError, sqlite3.Error) as exc:
            log.warning("Couldn't fingerprint the species lists: %s", exc)
            return None
        finally:
            work.unlink(missing_ok=True)

    def snapshots(self) -> list[Path]:
        return _snapshots_in(self.folder() / "snapshots")

    def tidy_safety_copies(self, now: datetime | None = None) -> list[Path]:
        """Remove old safety copies. Each is a whole copy of the data file (400 MB with
        many regions), and none was ever removed. The newest 3 stay, and every one from the
        last 90 days: one made before a restore may hold the only copy of changes made
        since that backup. Returns those removed. Run only once the data file has passed
        its check: if it's damaged, an old copy may be wanted."""
        folder = self._paths.internal_backups
        if not folder.is_dir():
            return []
        copies = sorted(
            (p for p in folder.glob("*.db") if p.is_file() and SAFETY_COPY_NAME.match(p.stem)),
            reverse=True,  # newest first: the names start with a sortable time
        )
        now = now or datetime.now(UTC)
        removed = []
        for path in copies[KEEP_SAFETY_COPIES:]:
            stamp = SAFETY_COPY_NAME.match(path.stem)[1]
            made = datetime.strptime(stamp, "%Y-%m-%d_%H%M%S").replace(tzinfo=UTC)
            if now - made <= timedelta(days=KEEP_SAFETY_DAYS):
                continue
            try:
                snapshot.remove(path)
            except OSError as exc:  # e.g. open in another program: try again next time
                log.warning("Couldn't remove the old safety copy %s: %s", path.name, exc)
                continue
            log.info("Removed an old safety copy: %s", path.name)
            removed.append(path)
        remove_stale_parts(folder)  # safety copies interrupted before they finished
        return removed

    # ---- restoring -------------------------------------------------------------------
    def backups(self) -> list[restore.BackupInfo]:
        """The backups in the backup folder, newest first."""
        return [restore.describe(p) for p in self.snapshots()]

    def request_restore(self, backup: Path) -> restore.BackupInfo:
        """Check `backup` and arrange for it to be restored when Thicket restarts."""
        return restore.request_restore(self._paths, backup)


def _snapshots_in(folder: Path) -> list[Path]:
    """Thicket's own backups in `folder`, newest first (their names start with a
    sortable timestamp): whole ones (.db) and your own data (.backup, docs/32). Other
    files there are someone else's: never touched."""
    if not folder.exists():
        return []
    found = (
        p
        for p in folder.iterdir()
        if p.suffix in (".db", backup_parts.SUFFIX) and SNAPSHOT_NAME.match(p.stem) and p.is_file()
    )
    return sorted(found, key=_made, reverse=True)


def _made(path: Path) -> tuple[str, int]:
    """When a backup was made, for putting backups in order: its time, then which one it
    was within that second ("..._101500" is the first, "..._101500-2" the second; by
    name alone the first would sort after the second)."""
    stamp, _, rest = path.stem.partition("_")
    time_and_n = rest.rsplit("_", 1)[0]  # "101500" or "101500-2"
    clock, _, n = time_and_n.partition("-")
    return f"{stamp}_{clock}", int(n or 1)


def _whole(snaps: list[Path]) -> list[Path]:
    """The whole backups among `snaps` (newest first, as given)."""
    return [p for p in snaps if p.suffix == ".db"]


def _whole_this_month(folder: Path, when: datetime) -> bool:
    """Whether a whole backup was made this month (UTC, as in the backups' names)."""
    month = when.strftime("%Y-%m")
    return any(p.name.startswith(month) for p in _whole(_snapshots_in(folder)))


def _usage(root: Path) -> int:
    """Bytes the backups and species copies take up (not the photo copies)."""
    total = 0
    for folder in (root / "snapshots", root / "species"):
        for f in folder.iterdir() if folder.is_dir() else []:
            with contextlib.suppress(OSError):  # removed meanwhile
                total += f.stat().st_size
    return total


def _manifest(path: Path) -> dict:
    try:
        meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return meta if isinstance(meta, dict) else {}


def _taken(folder: Path, stamp: str) -> bool:
    """Whether a backup of any kind was made at `stamp` ("2026-10-11_093012", or
    "..._093012-2" for the second that second), so each one has its own place in order."""
    return any(p.suffix in (".db", backup_parts.SUFFIX) for p in folder.glob(f"{stamp}_*"))


def _checked_or_removed(path: Path, links: bool = True) -> snapshot.Verification:
    """Check a file as written to the backup folder; one that fails is removed."""
    check = snapshot.verify(path, links)
    if not check.ok:
        path.unlink(missing_ok=True)
        raise BackupError(
            "The backup copy failed its check, so it was discarded. Your data is fine.",
            detail=str(check),
        )
    return check
