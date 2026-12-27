"""Importing observations exported from iNaturalist.

The file is read into ordinary import records (see `domain.inaturalist`) and goes
through the shared import pipeline (`services.importer`): preview, then import as
one batch that can be undone. Each record keeps its iNaturalist id, so importing a
newer export later only adds what's new and updates what changed there.

Photos and recordings are a separate, optional step, because they need the internet:
`fetch_files` gets those of the sightings just imported. For sightings imported before,
`look` finds what's missing, and `fetch` gets it once you've agreed
(docs/44-inaturalist-recordings-plan.md).
"""

from __future__ import annotations

import json
import logging
import re
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from wildlife.config.paths import DataPaths
from wildlife.data.db import Database
from wildlife.data.repositories import imports as repo
from wildlife.data.repositories import photos as photos_repo
from wildlife.data.repositories import sounds as sounds_repo
from wildlife.data.repositories.imports import PHOTO, SOUND
from wildlife.domain.dates import local_clock
from wildlife.domain.errors import OnlineServiceError, SoundError
from wildlife.domain.inaturalist import SOURCE, read_file
from wildlife.domain.sound_files import is_sound
from wildlife.services import online
from wildlife.services.events import EventHub
from wildlife.services.importer import (  # noqa: F401  (re-exported for callers)
    ADD,
    SAME,
    SKIP,
    UPDATE,
    ImportPlan,
    ImportResult,
    PlannedRow,
    RecordImporter,
    name_variants,
)
from wildlife.services.photos import PhotoService
from wildlife.services.settings import SettingsService
from wildlife.services.sounds import SoundService

log = logging.getLogger(__name__)

_PHOTO_ID = re.compile(r"/photos/(\d+)/")
_PHOTO_SIZE = re.compile(r"/(square|thumb|small|medium|large|original)\.")
API = "https://api.inaturalist.org/v1/observations?id={}&per_page={}"
API_BATCH = 100


Progress = Callable[[int, int], None]


@dataclass(frozen=True, slots=True)
class WebFile:
    """A photo or recording on iNaturalist."""

    kind: str  # PHOTO or SOUND
    file_id: str
    url: str


@dataclass
class Missing:
    """Files on iNaturalist that Thicket doesn't have, by observation."""

    files: dict[str, list[WebFile]] = field(default_factory=dict)
    sightings: dict[str, int] = field(default_factory=dict)  # observation -> sighting id

    def count(self, kind: str | None = None) -> int:
        return sum(1 for files in self.files.values() for f in files if kind in (None, f.kind))

    def describe(self) -> str:
        """'3 photos and 12 recordings, for 14 sightings'"""
        n = len(self.files)
        what = _photos_and_recordings(self.count(PHOTO), self.count(SOUND))
        return f"{what}, for {n:,} sighting{'s' if n != 1 else ''}"


@dataclass
class FetchResult:
    photos: int = 0  # newly downloaded
    sounds: int = 0
    already: int = 0  # in the library before, now on their sighting too
    failed: list[tuple[str, str]] = field(default_factory=list)  # (observation, reason)
    cancelled: bool = False
    sound_problem: str | None = None  # why this PC can't read any recordings

    def describe(self) -> str:
        parts = [f"{_photos_and_recordings(self.photos, self.sounds)} added"]
        if self.already:
            parts.append(f"{self.already:,} already here")
        if self.failed:
            parts.append(f"{len(self.failed):,} couldn't be fetched")
        return " · ".join(parts)


def _photos_and_recordings(photos: int, sounds: int) -> str:
    counts = [(photos, "photo"), (sounds, "recording")]
    return (
        " and ".join(f"{n:,} {word}{'s' if n != 1 else ''}" for n, word in counts if n)
        or "0 photos"
    )


def _files_in(observation: dict) -> list[WebFile]:
    """Its photos, then its recordings, in iNaturalist's order. Ones iNaturalist has
    hidden (over copyright, say) are left out."""
    return [
        WebFile(kind, str(f["id"]), f[address])
        for kind, key, address in ((PHOTO, "photos", "url"), (SOUND, "sounds", "file_url"))
        for f in observation.get(key) or []
        if f.get("id") and f.get(address) and not f.get("hidden")
    ]


def _suffix(url: str) -> str:
    """'.m4a' for 'https://static.inaturalist.org/sounds/1.m4a?1798304958'"""
    return Path(url.split("?")[0]).suffix.lower()


class InaturalistImporter(RecordImporter):
    def __init__(
        self,
        paths: DataPaths,
        db: Database,
        events: EventHub,
        settings: SettingsService,
        photos: PhotoService,
        sounds: SoundService,
        today: Callable[[], date] = date.today,
        fetch: online.Fetch = online.fetch,
        pause: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(paths, db, events, settings, photos, today)
        self._sounds, self._fetch, self._pause = sounds, fetch, pause

    def preview(
        self, path: Path, progress: Callable[[int, int], None] = lambda d, t: None
    ) -> ImportPlan:
        records = read_file(path, local_clock(self.region()))  # UTC times: the region's clock
        return self.preview_records(records, path.name, SOURCE, progress)

    def has_sightings(self) -> bool:
        """Has anything here been imported from iNaturalist?"""
        with self._db.connection() as conn:
            return bool(repo.sightings_from(conn, SOURCE))

    # ---- photos and recordings (optional, online) --------------------------------------
    def fetch_files(
        self,
        result: ImportResult,
        progress: Progress = lambda d, t: None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> FetchResult:
        """Download the photos and recordings of the sightings just imported."""
        self._check_online()
        with self._db.connection() as conn:
            sightings = repo.sightings_from(conn, SOURCE)
        mine = {*result.added, *result.updated}
        sightings = {record: sid for record, sid in sightings.items() if sid in mine}
        first_photos = {
            record: result.image_urls[sid]
            for record, sid in sightings.items()
            if sid in result.image_urls
        }
        found = self._ask(list(sightings), first_photos)
        return self.fetch(self._missing(found, sightings, set(result.added)), progress, cancelled)

    def look(
        self,
        progress: Progress = lambda d, t: None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> Missing:
        """What iNaturalist has for the sightings imported from it that Thicket doesn't,
        leaving out anything you've removed. Nothing is downloaded or changed. (Stopped part
        way, it's what was found so far.) Raises OnlineServiceError if it can't tell."""
        self._check_online()
        with self._db.connection() as conn:
            sightings = repo.sightings_from(conn, SOURCE)
        found = self._ask(list(sightings), None, progress, cancelled)
        # A few old photos are on other websites, which Thicket doesn't connect to: offering
        # those would never come to anything
        found = {r: [f for f in files if online.is_allowed(f.url)] for r, files in found.items()}
        return self._missing(found, sightings)

    def _check_online(self) -> None:
        if not self._settings.current.allow_online:
            raise OnlineServiceError(
                "Photos and recordings need the internet. Turn on “Allow online features” in "
                "Settings first."
            )

    def _ask(
        self,
        records: list[str],
        first_photos: dict[str, str] | None,
        progress: Progress = lambda d, t: None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> dict[str, list[WebFile]]:
        """Every photo and recording of these observations, from iNaturalist's API. If it
        can't be reached: just the first photo of each, from the links in the export file
        (`first_photos`), or OnlineServiceError if there aren't any links to go by."""
        found: dict[str, list[WebFile]] = {}
        for start in range(0, len(records), API_BATCH):
            if cancelled():
                break
            progress(start, len(records))
            if start:
                self._pause(1.0)  # be gentle with iNaturalist's servers
            chunk = records[start : start + API_BATCH]
            try:
                data = json.loads(self._fetch(API.format(",".join(chunk), len(chunk))))
                found |= {str(o["id"]): files for o in data["results"] if (files := _files_in(o))}
            except (OnlineServiceError, ValueError, KeyError, TypeError, AttributeError) as exc:
                if first_photos is None:
                    if isinstance(exc, OnlineServiceError):
                        raise
                    raise OnlineServiceError(
                        "iNaturalist's answer wasn't the one Thicket expected. Try again later.",
                        detail=repr(exc),
                    ) from exc
                log.warning("iNaturalist API unavailable, using the export's photo links: %s", exc)
        for record, url in (first_photos or {}).items():
            if record not in found and (m := _PHOTO_ID.search(url)):
                found[record] = [WebFile(PHOTO, m[1], url)]
        progress(len(records), len(records))
        return found

    def _missing(
        self,
        found: dict[str, list[WebFile]],
        sightings: dict[str, int],
        just_added: set[int] = frozenset(),
    ) -> Missing:
        """Of the files found, the ones to fetch. Left out: files dealt with before, so what
        you removed stays away, and, for a sighting with only photos (or recordings) you
        added yourself, iNaturalist's copies of them."""
        with self._db.connection() as conn:
            dealt_with = repo.files_dealt_with(conn, SOURCE)
            have = {kind: repo.sightings_with(conn, kind) for kind in (PHOTO, SOUND)}
        fetched_before = {(record, kind) for record, kind, _ in dealt_with}
        out = Missing()
        for record, files in found.items():
            if (sid := sightings.get(record)) is None:
                continue
            wanted = []
            for f in files:
                if (record, f.kind, f.file_id) in dealt_with:
                    continue
                if sid not in just_added:
                    if ("", f.kind, f.file_id) in dealt_with:
                        continue
                    if sid in have[f.kind] and (record, f.kind) not in fetched_before:
                        continue
                wanted.append(f)
            if wanted:
                out.files[record], out.sightings[record] = wanted, sid
        return out

    def fetch(
        self,
        missing: Missing,
        progress: Progress = lambda d, t: None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> FetchResult:
        """Download these files, and put each on its sighting. What arrived is kept if it's
        stopped part way, and `look` finds the rest."""
        self._check_online()
        out = FetchResult()
        total, done = missing.count(), 0
        changed: list[int] = []  # sightings given files, announced in batches

        reused: dict[str, list[int]] = {PHOTO: [], SOUND: []}  # perhaps from the recycle bin

        def announce() -> None:
            topics = (("sightings", changed), ("photos", reused[PHOTO]), ("sounds", reused[SOUND]))
            for topic, ids in topics:
                if ids:
                    self._events.publish(topic, tuple(ids))
                    ids.clear()

        with tempfile.TemporaryDirectory(dir=self._paths.root, prefix="inat-") as tmp:
            for record, files in missing.files.items():
                sighting_id = missing.sightings[record]
                with self._db.connection() as conn:
                    if not repo.is_live(conn, sighting_id):  # deleted since it was looked up
                        done += len(files)
                        continue
                arrived: list[tuple[WebFile, int]] = []
                for file in files:
                    if cancelled():
                        out.cancelled = True
                        break
                    progress(done, total)
                    done += 1
                    try:
                        our_id, new = self._one_file(file, Path(tmp), out)
                    except OnlineServiceError as exc:
                        log.info("Not fetched, %s %s: %s", file.kind, file.file_id, exc)
                        out.failed.append((record, exc.user_message))
                        continue
                    arrived.append((file, our_id))
                    if not new:
                        out.already += 1
                        reused[file.kind].append(our_id)
                        continue
                    if file.kind == PHOTO:
                        out.photos += 1
                    else:
                        out.sounds += 1
                    self._pause(0.5)
                if arrived:
                    self._attach(record, sighting_id, arrived)
                    changed.append(sighting_id)
                    if len(changed) >= 25:  # not once per file: open pages would redraw constantly
                        announce()
                if out.cancelled:
                    break
        announce()
        progress(total, total)
        return out

    def _attach(self, record: str, sighting_id: int, arrived: list[tuple[WebFile, int]]) -> None:
        photo_ids = [i for f, i in arrived if f.kind == PHOTO]
        sound_ids = [i for f, i in arrived if f.kind == SOUND]
        with self._db.transaction() as conn:
            photos_repo.restore(conn, photo_ids)
            photos_repo.attach(conn, sighting_id, photo_ids)
            sounds_repo.attach(conn, sighting_id, sound_ids)  # (out of the bin, if need be)
            repo.note_files(conn, SOURCE, record, [(f.kind, f.file_id) for f, _ in arrived])

    def _one_file(self, file: WebFile, tmp: Path, out: FetchResult) -> tuple[int, bool]:
        """(our id for it, newly downloaded?). A file fetched before is reused."""
        with self._db.connection() as conn:
            known = repo.file_by_source(conn, file.kind, SOURCE, file.file_id)
        if known is not None:
            return known, False
        if file.kind == PHOTO:
            our_id, new = self._one_photo(file, tmp)
        else:
            our_id, new = self._one_sound(file, tmp, out)
        with self._db.transaction() as conn:
            repo.set_file_source(conn, file.kind, our_id, SOURCE, file.file_id)
        return our_id, new

    def _one_sound(self, file: WebFile, tmp: Path, out: FetchResult) -> tuple[int, bool]:
        if out.sound_problem is None:
            try:
                self._sounds.check_ready()
            except SoundError as exc:
                log.warning("No recordings will be fetched: %s", exc)
                out.sound_problem = exc.user_message
        if out.sound_problem:  # no point downloading what can't be read
            raise OnlineServiceError(out.sound_problem)
        name = f"inaturalist-{file.file_id}{_suffix(file.url)}"
        if not is_sound(name):
            raise OnlineServiceError("Not a type of recording Thicket takes")
        path = tmp / name
        path.write_bytes(self._fetch(file.url))
        summary = self._sounds.add_files([path], from_website=True)
        path.unlink(missing_ok=True)
        if summary.failed:
            raise OnlineServiceError(f"The recording couldn't be read ({summary.failed[0][1]}).")
        return summary.sounds[0].id, bool(summary.added)

    def _one_photo(self, file: WebFile, tmp: Path) -> tuple[int, bool]:
        data, error = None, None
        for size in ("original", "large", "medium"):
            try:
                data = self._fetch(_PHOTO_SIZE.sub(f"/{size}.", file.url, count=1))
                break
            except OnlineServiceError as exc:
                error = exc
        if data is None:
            raise error or OnlineServiceError("The photo couldn't be fetched.")
        path = tmp / f"inaturalist-{file.file_id}{_suffix(file.url) or '.jpg'}"
        path.write_bytes(data)
        summary = self._photos.import_files([path])
        path.unlink(missing_ok=True)
        if not summary.photos:
            reason = summary.failed[0][1] if summary.failed else "Not a photo"
            raise OnlineServiceError(f"The photo couldn't be read ({reason}).")
        return summary.photos[0].id, bool(summary.imported)
