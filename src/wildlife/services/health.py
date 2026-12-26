"""The health check: is everything where it should be?

It looks at the data file, every photo file and recording, their folders, the thumbnail
cache, backups and the species list, and reports each in plain words, with a fix where
Thicket can make one safely (e.g. bringing lost photo files back from the backup).
It never deletes your photos or recordings: files it doesn't recognise are only reported.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from wildlife.config.paths import DataPaths
from wildlife.data import restore
from wildlife.data.db import Database
from wildlife.data.files import is_stale_part, remove_stale_parts
from wildlife.data.repositories import photos as photos_repo
from wildlife.data.repositories import sounds as sounds_repo
from wildlife.services.backup import BackupService
from wildlife.services.species_catalogue import SpeciesCatalogue

log = logging.getLogger(__name__)
OK, WARNING, PROBLEM = "ok", "warning", "problem"
Progress = Callable[[int, int], None]


@dataclass(frozen=True, slots=True)
class Finding:
    level: str  # OK, WARNING or PROBLEM
    title: str
    detail: str = ""
    action: str | None = None  # a fix the UI can offer (see HealthService.fix)
    action_label: str = ""
    items: tuple[str, ...] = ()  # e.g. the files concerned (first few)


@dataclass
class HealthReport:
    findings: list[Finding] = field(default_factory=list)
    seconds: float = 0.0

    @property
    def worst(self) -> str:
        levels = {f.level for f in self.findings}
        return PROBLEM if PROBLEM in levels else WARNING if WARNING in levels else OK


@dataclass(frozen=True, slots=True)
class LibraryFile:
    """A file the library should have."""

    rel: str
    name: str
    size: int | None  # None: only that it's there is checked


@dataclass(frozen=True, slots=True)
class Kind:
    """A kind of library file, and the words the report uses for it."""

    one: str
    many: str
    folder: str  # in the data folder, and in the backup folder
    folder_name: str
    find: str  # the action that looks for missing ones in a folder
    open_folder: str
    adding: str  # how to add a file that isn't in the library


PHOTOS = Kind(
    "photo file",
    "photo files",
    "photos",
    "photo folder",
    "find_photos",
    "open_photos_folder",
    "To add them, import them from Photos › Import.",
)
SOUNDS = Kind(
    "recording",
    "recordings",
    "sounds",
    "recordings folder",
    "find_sounds",
    "open_sounds_folder",
    "To keep one, add it to a sighting.",
)


def _n(n: int, one: str, many: str) -> str:
    """'1 photo file is' / '3 photo files are': counts that read naturally."""
    return f"{n:,} {one if n == 1 else many}"


def _size_text(n: int) -> str:
    if n >= 1e9:
        return f"{n / 1e9:.1f} GB"
    return f"{n / 1e6:.0f} MB" if n >= 1e6 else f"{max(n // 1000, 1) if n else 0} KB"


class HealthService:
    def __init__(
        self,
        paths: DataPaths,
        db: Database,
        backup: BackupService,
        catalogue: SpeciesCatalogue,
    ) -> None:
        self._paths, self._db, self._backup, self._catalogue = paths, db, backup, catalogue

    def check(self, progress: Progress = lambda d, t: None) -> HealthReport:
        started = datetime.now(UTC)
        report = HealthReport()
        report.findings.append(self._database())
        report.findings += self._photos(progress)
        report.findings += self._sounds(progress)
        report.findings.append(self._thumbnails())
        report.findings += self._backups()
        report.findings.append(self._species_list())
        report.seconds = (datetime.now(UTC) - started).total_seconds()
        log.info("Health check: %s in %.1f s", report.worst, report.seconds)
        return report

    # ---- the checks ----------------------------------------------------------------------
    def _database(self) -> Finding:
        with self._db.connection() as conn:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            keys = conn.execute("PRAGMA foreign_key_check").fetchall()
        if integrity == "ok" and not keys:
            return Finding(OK, "Your data file is sound", "Integrity and link checks passed.")
        return Finding(
            PROBLEM,
            "Your data file has errors",
            "Restore your most recent backup (Settings › Backup › Restore). Your current "
            "data is kept as a safety copy when you do.",
            "restore",
            "Restore…",
            (integrity[:200],) if integrity != "ok" else (f"{len(keys)} broken links",),
        )

    def _photos(self, progress: Progress) -> list[Finding]:
        with self._db.connection() as conn:
            live = photos_repo.live(conn)
            known = set(photos_repo.all_rel_paths(conn))
        files = [LibraryFile(p.rel_path, p.original_name, p.file_size) for p in live]
        files += [LibraryFile(p.raw_rel_path, "", None) for p in live if p.raw_rel_path]
        found = self._library(PHOTOS, files, known, progress)
        if not any(f.level == PROBLEM for f in found):
            found.insert(0, Finding(OK, f"Every photo file is in place ({len(live):,})"))
        return found

    def _sounds(self, progress: Progress) -> list[Finding]:
        """Nothing is said about recordings if there are none (nor files in their folder)."""
        with self._db.connection() as conn:
            live = sounds_repo.live(conn)
            known = set(sounds_repo.all_rel_paths(conn))
        files = [LibraryFile(s.rel_path, s.original_name, s.file_size) for s in live]
        found = self._library(SOUNDS, files, known, progress)
        if live and not any(f.level == PROBLEM for f in found):
            found.insert(0, Finding(OK, f"Every recording is in place ({len(live):,})"))
        return found

    def _library(
        self, kind: Kind, files: list[LibraryFile], known: set[str], progress: Progress
    ) -> list[Finding]:
        """What's wrong with the library's files of one kind: missing, changed, half-copied
        or not known. `known` also has the recycle bin's files."""
        missing: list[str] = []
        changed: list[str] = []
        for i, f in enumerate(files):
            if i % 200 == 0:
                progress(i, len(files))
            path = self._paths.root / f.rel
            if not path.exists():
                missing.append(f.rel)
            elif f.size is not None and path.stat().st_size != f.size:
                changed.append(f.name)
        progress(len(files), len(files))
        out: list[Finding] = []
        if missing:
            backup = self._backup.folder()
            recoverable = sum(1 for rel in missing if (backup / rel).exists())
            out.append(
                Finding(
                    PROBLEM,
                    f"{_n(len(missing), f'{kind.one} is', f'{kind.many} are')} missing",
                    (
                        f"{recoverable:,} of them are in your backup and can be brought back."
                        if recoverable
                        else "They aren't in your backup either. If you moved them, put them "
                        f"back in Thicket's {kind.folder_name}."
                    ),
                    "restore_files" if recoverable else kind.find,
                    "Bring back from backup" if recoverable else "Look in a folder…",
                    tuple(missing[:20]),
                )
            )
        if changed:
            out.append(
                Finding(
                    WARNING,
                    f"{_n(len(changed), f'{kind.one} was', f'{kind.many} were')} changed outside "
                    "Thicket",
                    "Another program saved over them. Thicket still uses them; the "
                    "backup keeps the version you imported.",
                    items=tuple(changed[:20]),
                )
            )
        partial, unknown = [], []
        for f in (self._paths.root / kind.folder).rglob("*"):
            if not f.is_file():
                continue
            rel = f.relative_to(self._paths.root).as_posix()
            if f.suffix == ".part":
                if is_stale_part(f):  # a recent one is a copy still running
                    partial.append(rel)
            elif rel not in known:
                unknown.append(rel)
        if partial:
            out.append(
                Finding(
                    WARNING,
                    f"{_n(len(partial), 'unfinished copy', 'unfinished copies')} in the "
                    f"{kind.folder_name}",
                    "Left by an import that was interrupted. They aren't in your library "
                    "and can be removed.",
                    "remove_partial",
                    "Remove them",
                    tuple(partial[:20]),
                )
            )
        if unknown:
            out.append(
                Finding(
                    WARNING,
                    f"{_n(len(unknown), 'file', 'files')} in the {kind.folder_name} "
                    f"{'isn' if len(unknown) == 1 else 'aren'}'t in your library",
                    f"Thicket leaves them alone. {kind.adding}",
                    kind.open_folder,
                    "Open folder",
                    tuple(unknown[:20]),
                )
            )
        return out

    def _thumbnails(self) -> Finding:
        files = [f for f in self._paths.thumbnails.rglob("*") if f.is_file()]
        size = sum(f.stat().st_size for f in files)
        return Finding(
            OK,
            f"Thumbnails: {len(files):,} small pictures, {_size_text(size)}",
            "Made as needed. Clearing them frees the space; they're remade when shown.",
            "clear_thumbnails" if files else None,
            "Clear" if files else "",
        )

    def _backups(self) -> list[Finding]:
        last = self._backup.last_result()
        out: list[Finding] = []
        if last is None or not last.ok:
            out.append(
                Finding(
                    PROBLEM,
                    "No working backup" if last is None else "The last backup failed",
                    last.message if last else "Make one now.",
                    "backup_now",
                    "Back up now",
                )
            )
        else:
            age = datetime.now(UTC) - datetime.fromisoformat(last.when)
            if age > timedelta(days=7):
                out.append(
                    Finding(
                        WARNING,
                        f"The last backup was {age.days} days ago",
                        "",
                        "backup_now",
                        "Back up now",
                    )
                )
            else:
                out.append(Finding(OK, "Backups are up to date"))
        out += self._species_copies()
        if self._backup.uses_default_folder():
            out.append(
                Finding(
                    WARNING,
                    "Backups are on the same drive as your data",
                    "If the drive fails, both are lost. Choose another drive or a "
                    "cloud-synced folder.",
                    "choose_backup_folder",
                    "Choose folder…",
                )
            )
        return out

    def _species_copies(self) -> list[Finding]:
        """The species lists kept once for all the backups (docs/32): every copy in use is
        read in full, as one damaged copy would affect every backup that uses it."""
        check = self._backup.check_species_copies()
        out: list[Finding] = []
        if check.remade_next:
            out.append(
                Finding(
                    PROBLEM,
                    f"The species lists kept for {_n(check.remade_next, 'backup', 'backups')} "
                    "were damaged or missing",
                    "Your data file still has the same species lists, so backing up makes "
                    "them again, and those backups can be restored again.",
                    "backup_now",
                    "Back up now",
                )
            )
        if check.lost:
            whole = (
                f" Your whole backup of {check.whole.astimezone():%d %b %Y} isn't affected."
                if check.whole
                else ""
            )
            out.append(
                Finding(
                    WARNING,
                    f"{_n(check.lost, 'older backup', 'older backups')} can't be restored",
                    "The species lists kept for them were damaged or missing, and yours have "
                    "changed since, so they can't be made again. Newer backups aren't "
                    f"affected.{whole}",
                )
            )
        if check.unreadable:
            out.append(
                Finding(
                    WARNING,
                    "The species lists kept for some backups couldn't be read",
                    "Is the backup drive connected? Check again when it is.",
                )
            )
        if check.sound and not out:
            out.append(Finding(OK, "The species lists kept for your backups are sound"))
        return out

    def _species_list(self) -> Finding:
        if self._catalogue.needs_install():
            return Finding(
                WARNING,
                "The species list needs updating",
                "Restart Thicket to install the newer list.",
            )
        return Finding(OK, f"Species list {self._catalogue.installed_version()} installed")

    # ---- fixes ---------------------------------------------------------------------------
    def bring_back_files(self) -> int:
        """Copy missing photo files and recordings back from the backup folder."""
        copied = len(restore.bring_back_files(self._paths, self._backup.folder()))
        log.info("Health check: brought back %d files from the backup", copied)
        return copied

    def remove_partial(self) -> int:
        return sum(
            remove_stale_parts(folder, recursive=True)
            for folder in (self._paths.photos, self._paths.sounds)
        )

    def clear_thumbnails(self) -> int:
        removed = 0
        for f in self._paths.thumbnails.rglob("*"):
            if f.is_file():
                f.unlink(missing_ok=True)
                removed += 1
        return removed
