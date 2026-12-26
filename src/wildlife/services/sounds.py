"""Sound recordings: copying them into the library, when they were made, and looking after them.

As with photos, originals are copied into the library (sounds/YYYY/MM/<sha256>.<ext>) and
never changed, and the file name is the contents' hash, so the same recording added twice is
stored once. Unlike photos there's no Inbox: a recording belongs to at least one sighting,
or it's in the recycle bin (docs/43-sound-recordings-plan.md).
"""

from __future__ import annotations

import logging
import struct
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import BinaryIO

from PIL import Image

from wildlife.config.paths import DataPaths
from wildlife.data.db import Database
from wildlife.data.files import copy_atomically, file_sha256, put_back_missing, write_atomically
from wildlife.data.repositories import sounds as repo
from wildlife.domain.errors import NotFoundError, SoundError
from wildlife.domain.models import Sound
from wildlife.domain.sound_files import (
    MAX_BYTES,
    date_from_comment,
    date_from_mac_seconds,
    date_from_name,
    is_sound,
)
from wildlife.media.sound_reader import check_ready, read_length
from wildlife.services.events import EventHub
from wildlife.services.settings import SettingsService
from wildlife.services.sightings import Undo

log = logging.getLogger(__name__)
TOPIC = "sounds"
UNSAVED_FOR = timedelta(days=1)  # a form left open this long: its recordings are tidied away


@dataclass
class SoundSummary:
    added: list[Sound] = field(default_factory=list)
    duplicates: list[Sound] = field(default_factory=list)  # already in the library
    failed: list[tuple[str, str]] = field(default_factory=list)  # (file name, reason)

    @property
    def sounds(self) -> list[Sound]:
        """Everything usable: new recordings plus ones already in the library."""
        return self.added + self.duplicates


# ---- when it was recorded ---------------------------------------------------------------
def recorded_at(
    path: Path, name: str | None = None, *, note_only: bool = False
) -> tuple[str | None, str | None]:
    """('YYYY-MM-DD HH:MM:SS', 'file' or 'file_name'), or (None, None) if nothing says.

    An AudioMoth's note comes first, as it alone gives the time zone. Then the file's name,
    then the date a phone writes in an M4A, which can be when the recording ended. With
    `note_only`, for a file from a website, only the note is used: the website chose the
    name, and may have written the date itself."""
    try:
        with path.open("rb") as f:
            comment, made = _wav_comment(f), _m4a_date(f)
    except (OSError, struct.error) as exc:  # the file itself is checked elsewhere
        log.info("No date read inside %s: %s", path.name, exc)
        comment, made = "", None
    if found := date_from_comment(comment):
        return found, "file"
    if note_only:
        return None, None
    if found := date_from_name(name or path.name):
        return found, "file_name"
    return (made, "file") if made else (None, None)


def _wav_comment(f: BinaryIO) -> str:
    """The comment inside a WAV file (its LIST INFO ICMT part), or ''."""
    f.seek(0)
    head = f.read(12)
    if len(head) < 12 or head[:4] not in (b"RIFF", b"RF64") or head[8:] != b"WAVE":
        return ""
    for _ in range(64):  # parts: 4-letter name, size, contents (padded to an even size)
        part = f.read(8)
        if len(part) < 8:
            return ""
        size = struct.unpack("<I", part[4:])[0]
        if part[:4] == b"LIST" and size <= 65536:
            info = f.read(size)
            at = info.find(b"ICMT")
            if info[:4] == b"INFO" and at >= 0 and at + 8 <= len(info):
                length = struct.unpack("<I", info[at + 4 : at + 8])[0]
                return info[at + 8 : at + 8 + length].split(b"\0")[0].decode("latin-1")
            f.seek(size % 2, 1)
        else:
            f.seek(size + size % 2, 1)
    return ""


def _m4a_date(f: BinaryIO) -> str | None:
    """When an M4A says it was made (its 'mvhd' box), or None."""
    f.seek(0)
    if f.read(8)[4:] != b"ftyp":
        return None
    end, at = f.seek(0, 2), 0
    for _ in range(256):  # boxes: size, 4-letter name, contents; 'mvhd' is inside 'moov'
        f.seek(at)
        head = f.read(16)
        if len(head) < 16:
            return None
        size, kind, body = struct.unpack(">I", head[:4])[0], head[4:8], at + 8
        if size == 1:  # too long for four bytes: the real size follows
            size, body = struct.unpack(">Q", head[8:16])[0], at + 16
        if kind == b"moov":
            at = body
            continue
        if kind == b"mvhd":
            f.seek(body)
            version = f.read(4)[0]
            wide = version == 1
            return date_from_mac_seconds(
                struct.unpack(">Q" if wide else ">I", f.read(8 if wide else 4))[0]
            )
        if size < 8 or at + size > end:
            return None
        at += size
    return None


def draw_picture(path: Path, stop: Callable[[], bool]) -> object:
    from wildlife.media.spectrogram import spectrogram  # numpy is only loaded if needed

    return spectrogram(path, stop)


# ---- the service ------------------------------------------------------------------------
class SoundService:
    def __init__(
        self,
        paths: DataPaths,
        db: Database,
        events: EventHub,
        settings: SettingsService,
        length_of: Callable[[Path], int] = read_length,
        picture_of: Callable[[Path, Callable[[], bool]], object] = draw_picture,
        check_ready: Callable[[], None] = check_ready,
    ) -> None:
        self._paths, self._db, self._events, self._settings = paths, db, events, settings
        self._length_of = length_of  # milliseconds; raises SoundError if it isn't sound
        self._picture_of = picture_of  # rows of 0-255 (or None if told to stop)
        self.check_ready = check_ready  # raises SoundError if this PC can't read recordings

    # ---- adding ------------------------------------------------------------------
    def add_files(
        self,
        files: Iterable[Path],
        progress: Callable[[int, int], None] = lambda d, t: None,
        *,
        from_website: bool = False,
    ) -> SoundSummary:
        """Copy recordings into the library. They then need attaching to a sighting: any
        that never are go to the recycle bin (`tidy`). `from_website`: see `recorded_at`."""
        files, summary = [Path(f) for f in files], SoundSummary()
        for i, path in enumerate(files):
            progress(i, len(files))
            try:
                sound, is_new = self._add_one(path, from_website)
            except SoundError as exc:
                log.info("Recording not added: %s", exc)
                summary.failed.append((path.name, exc.user_message))
            except OSError as exc:
                log.warning("Couldn't add %s: %s", path, exc)
                summary.failed.append((path.name, "The file couldn't be read or copied"))
            else:
                (summary.added if is_new else summary.duplicates).append(sound)
        progress(len(files), len(files))
        if summary.added:
            self._events.publish(TOPIC, tuple(s.id for s in summary.added))
        return summary

    def _add_one(self, path: Path, from_website: bool) -> tuple[Sound, bool]:
        if not is_sound(path):
            raise SoundError("Not a type of recording Thicket takes")
        size = path.stat().st_size
        if size > MAX_BYTES:
            raise SoundError(
                f"It's {size / 1e6:,.0f} MB, and the most Thicket keeps is "
                f"{MAX_BYTES / 1e6:,.0f} MB. A shorter clip of the part you want will do."
            )
        sha = file_sha256(path)
        with self._db.connection() as conn:
            known = repo.by_sha(conn, sha)
        if known is not None:
            if not self.path_of(known).exists():
                copy_atomically(path, self.path_of(known))
                log.info("Adding it again put back the missing file of recording %s", known.id)
            return known, False
        duration = self._length_of(path)
        when, source = recorded_at(path, note_only=from_website)
        folder = when or datetime.now().strftime("%Y-%m-%d")
        rel = f"sounds/{folder[:4]}/{folder[5:7]}/{sha}{path.suffix.lower()}"
        dest = self._paths.root / rel
        if not dest.exists():
            copy_atomically(path, dest)
        try:
            with self._db.transaction() as conn:
                sound_id = repo.insert(
                    conn,
                    repo.NewSound(sha, rel, path.name, dest.stat().st_size, duration, when, source),
                )
                return repo.get(conn, sound_id), True
        except Exception:
            dest.unlink(missing_ok=True)  # don't leave unrecorded files behind
            raise

    # ---- reading -----------------------------------------------------------------
    def get(self, sound_id: int) -> Sound:
        with self._db.connection() as conn:
            sound = repo.get(conn, sound_id)
        if sound is None:
            raise NotFoundError("That recording no longer exists.")
        return sound

    def for_sighting(self, sighting_id: int) -> list[Sound]:
        with self._db.connection() as conn:
            return repo.for_sighting(conn, sighting_id)

    def path_of(self, sound: Sound) -> Path:
        return self._paths.root / sound.rel_path

    def any(self) -> bool:
        """Is there a recording on any sighting? (If not, there's no filter for them.)"""
        with self._db.connection() as conn:
            return repo.any_on_sightings(conn)

    # ---- the picture ----------------------------------------------------------------
    def cached_picture(self, sound: Sound) -> Path | None:
        """The recording's picture if it has been made already."""
        path = self._picture_path(sound)
        return path if path.exists() else None

    def picture(self, sound: Sound, stop: Callable[[], bool] = lambda: False) -> Path | None:
        """The recording's picture (a grey PNG: white is loudest), made on first use and kept
        with the thumbnails. The whole recording is read, about 15 seconds for an hour of it,
        so ask in the background; `stop` can say it's no longer wanted, which gives None."""
        path = self._picture_path(sound)
        if path.exists():
            return path
        source = self.path_of(sound)
        if not source.exists():
            raise SoundError(f"The file of “{sound.original_name}” is missing.")
        shades = self._picture_of(source, stop)
        if shades is None:
            return None
        write_atomically(path, lambda tmp: Image.fromarray(shades).save(tmp, "PNG"))
        return path

    def _picture_path(self, sound: Sound) -> Path:
        return self._paths.thumbnails / "sounds" / sound.sha256[:2] / f"{sound.sha256}.png"

    # ---- on sightings --------------------------------------------------------------
    def set_sighting_sounds(
        self, sighting_id: int, sound_ids: list[int], removed: Iterable[int] = ()
    ) -> None:
        """What the sighting form saves, in one step: these recordings on the sighting, in
        this order, and `removed` taken off it (to the recycle bin, unless another sighting
        has them)."""
        gone = [i for i in removed if i not in sound_ids]
        with self._db.transaction() as conn:
            repo.remove(conn, sighting_id, gone)
            repo.attach(conn, sighting_id, sound_ids)
            repo.reorder(conn, sighting_id, sound_ids)
        self._events.publish("sightings", (sighting_id,))
        self._events.publish(TOPIC, (*sound_ids, *gone))

    def attach(self, sighting_id: int, sound_ids: list[int]) -> None:
        if not sound_ids:
            return
        with self._db.transaction() as conn:
            repo.attach(conn, sighting_id, sound_ids)
        self._events.publish("sightings", (sighting_id,))
        self._events.publish(TOPIC, tuple(sound_ids))

    def remove(self, sighting_id: int, sound_ids: list[int]) -> Undo:
        """Take recordings off a sighting, to the recycle bin unless another has them."""
        with self._db.connection() as conn:
            before = [s.id for s in repo.for_sighting(conn, sighting_id)]
        self.set_sighting_sounds(sighting_id, [i for i in before if i not in sound_ids], sound_ids)
        noun = "recording" if len(sound_ids) == 1 else f"{len(sound_ids)} recordings"
        return Undo(f"Remove {noun}", lambda: self.set_sighting_sounds(sighting_id, before))

    # ---- the recycle bin -------------------------------------------------------------
    def recycle_bin(self) -> list[Sound]:
        with self._db.connection() as conn:
            return repo.recycle_bin(conn)

    def restore(self, ids: list[int]) -> None:
        """Out of the recycle bin, back on the sighting each was removed from."""
        with self._db.transaction() as conn:
            repo.restore(conn, ids)
            on = {s for i in ids if (found := repo.get(conn, i)) for s in found.sighting_ids}
        self._events.publish("sightings", tuple(sorted(on)))
        self._events.publish(TOPIC, tuple(ids))

    def tidy(self, now: datetime | None = None) -> int:
        """Put in the recycle bin recordings that were added in a sighting form which was
        then closed without saving. Only ones a day old: a form may be open now."""
        before = ((now or datetime.now(UTC)) - UNSAVED_FOR).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._db.transaction() as conn:
            moved = repo.bin_unlinked(conn, before)
        if moved:
            log.info("%d recordings on no sighting moved to the recycle bin", moved)
        return moved

    def purge_recycle_bin(self, older_than_days: int | None = None) -> int:
        """Permanently remove recordings deleted more than N days ago, files and all.
        The only time Thicket ever deletes a recording."""
        days = (
            self._settings.current.recycle_bin_days if older_than_days is None else older_than_days
        )
        cutoff = (datetime.now(UTC) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._db.transaction() as conn:
            doomed = repo.deleted_before(conn, cutoff)
            repo.hard_delete(conn, [s.id for s in doomed])
        for sound in doomed:
            try:
                self._picture_path(sound).unlink(missing_ok=True)
                self.path_of(sound).unlink(missing_ok=True)
            except OSError as exc:  # open in another program: the health check reports it
                log.warning("Left recording file %s: %s", sound.rel_path, exc)
        if doomed:
            log.info("Recycle bin: removed %d recordings", len(doomed))
            self._events.publish(TOPIC, tuple(s.id for s in doomed))
        return len(doomed)

    # ---- missing files -----------------------------------------------------------------
    def find_in_folder(
        self, folder: Path, progress: Callable[[int, int], None] = lambda d, t: None
    ) -> int:
        """Look through `folder` for missing recordings, and put back every file whose
        contents match. Returns how many came back."""
        with self._db.connection() as conn:
            files = [(s.sha256, s.rel_path, s.file_size) for s in repo.live(conn)]
        found = put_back_missing(files, self._paths.root, folder, progress)
        if found:
            log.info("Found %d missing recordings in %s", found, folder)
            self._events.publish(TOPIC, ())
        return found
