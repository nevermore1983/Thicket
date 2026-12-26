"""AppContext: opens the data folder and builds the services the UI uses.

This is the one place where the pieces are wired together, so every other
module can stay small and receive exactly what it needs.
"""

from __future__ import annotations

import logging
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from wildlife.config.paths import DataPaths
from wildlife.data import snapshot
from wildlife.data.db import Database, connect, is_temporary
from wildlife.data.migrate import available_migrations, current_version, migrate
from wildlife.domain.errors import DatabaseError
from wildlife.services.backup import BackupService
from wildlife.services.calendar import CalendarService
from wildlife.services.ebird import EbirdImporter
from wildlife.services.events import EventHub
from wildlife.services.export import ExportService
from wildlife.services.health import HealthService
from wildlife.services.import_history import ImportHistory
from wildlife.services.inaturalist import InaturalistImporter
from wildlife.services.map import MapService
from wildlife.services.outings import OutingService
from wildlife.services.photos import PhotoService
from wildlife.services.places import PlaceService
from wildlife.services.saved_filters import SavedFilters, SpeciesNotes
from wildlife.services.settings import SettingsService
from wildlife.services.sightings import SightingService
from wildlife.services.sounds import SoundService
from wildlife.services.species_catalogue import SpeciesCatalogue
from wildlife.services.species_packs import SpeciesPacks
from wildlife.services.spreadsheet_import import SpreadsheetImporter
from wildlife.services.statistics import StatisticsService
from wildlife.services.stats import StatsService
from wildlife.services.updates import UpdateCheck
from wildlife.services.wildlife_import import WildlifeImporter

log = logging.getLogger(__name__)
DAMAGED = "Your Thicket data file looks damaged. You can restore it from a backup."
# Runs an upgrade's work, and returns what it returns (AppContext.open)
Upgrader = Callable[[Callable[[], int]], int]
UNREADABLE = (
    "Thicket couldn't read its data file just now. Another program (such as antivirus or "
    "a sync app) may be using it. Close Thicket, wait a moment and start it again. If it "
    "keeps happening, you can restore it from a backup."
)


def quick_check(conn: sqlite3.Connection) -> None:
    """SQLite's quick check of the whole data file: raises DatabaseError if it's damaged."""
    try:
        check = conn.execute("PRAGMA quick_check").fetchone()[0]
    except sqlite3.DatabaseError as exc:
        # (or held by another program for longer than SQLite waits: not damage)
        message = UNREADABLE if is_temporary(exc) else DAMAGED
        raise DatabaseError(message, detail=str(exc)) from exc
    if check != "ok":
        raise DatabaseError(DAMAGED, detail=f"quick_check: {check}")


def _upgrade(paths: DataPaths) -> int:
    """Bring the data file up to date (migrate), on a connection of its own, so this can
    run on any thread. No check of the whole file here: that waits until the window is
    showing (check_data_file). Only an upgrade, which changes the file, checks first, and
    makes a safety copy. Returns the data file's version."""
    conn = connect(paths.database)
    try:

        def safety_copy(old: int, new: int) -> None:
            quick_check(conn)
            dest = paths.internal_backups / snapshot.timestamped_name(
                f"before-upgrade-v{old}-to-v{new}"
            )
            snapshot.take_snapshot(conn, dest)
            result = snapshot.verify(dest)
            if not result.ok:
                raise DatabaseError(
                    "Couldn't make a safety copy before upgrading, so nothing was changed.",
                    detail=str(result),
                )
            log.info("Safety copy before upgrade: %s", dest)

        started = time.perf_counter()
        version = migrate(conn, backup=safety_copy)
        log.info("Data file at version %s (%.1f s)", version, time.perf_counter() - started)
        return version
    finally:
        conn.close()


@dataclass
class AppContext:
    paths: DataPaths
    db: Database
    events: EventHub
    settings: SettingsService
    schema_version: int
    catalogue: SpeciesCatalogue = field(init=False)
    species_packs: SpeciesPacks = field(init=False)
    sightings: SightingService = field(init=False)
    places: PlaceService = field(init=False)
    outings: OutingService = field(init=False)
    photos: PhotoService = field(init=False)
    sounds: SoundService = field(init=False)
    backup: BackupService = field(init=False)
    stats: StatsService = field(init=False)
    calendar: CalendarService = field(init=False)
    map: MapService = field(init=False)
    statistics: StatisticsService = field(init=False)
    inaturalist: InaturalistImporter = field(init=False)
    ebird: EbirdImporter = field(init=False)
    export: ExportService = field(init=False)
    spreadsheet: SpreadsheetImporter = field(init=False)
    wildlife_import: WildlifeImporter = field(init=False)
    health: HealthService = field(init=False)
    import_history: ImportHistory = field(init=False)
    saved_filters: SavedFilters = field(init=False)
    species_notes: SpeciesNotes = field(init=False)
    updates: UpdateCheck = field(init=False)

    def __post_init__(self) -> None:
        self.catalogue = SpeciesCatalogue(self.db, self.events)
        self.species_packs = SpeciesPacks(self.catalogue, self.settings)
        self.sightings = SightingService(self.db, self.events, self.settings)
        self.places = PlaceService(self.db, self.events)
        self.outings = OutingService(self.db, self.events, self.settings)
        self.photos = PhotoService(self.paths, self.db, self.events, self.settings)
        self.sounds = SoundService(self.paths, self.db, self.events, self.settings)
        self.backup = BackupService(self.paths, self.db, self.events, self.settings)
        self.stats = StatsService(self.db, self.settings)
        self.calendar = CalendarService(self.db, self.settings)
        self.map = MapService(self.db, self.settings)
        self.statistics = StatisticsService(self.db, self.settings)
        self.inaturalist = InaturalistImporter(
            self.paths, self.db, self.events, self.settings, self.photos, self.sounds
        )
        self.ebird = EbirdImporter(self.paths, self.db, self.events, self.settings, self.photos)
        self.export = ExportService(self.paths, self.db, self.settings)
        self.wildlife_import = WildlifeImporter(
            self.paths, self.db, self.events, self.photos, self.sounds
        )
        self.health = HealthService(self.paths, self.db, self.backup, self.catalogue)
        self.import_history = ImportHistory(self.db, self.sightings, self.events)
        self.saved_filters = SavedFilters(self.db, self.events)
        self.species_notes = SpeciesNotes(self.db, self.events)
        self.updates = UpdateCheck(self.db, self.events, self.settings)
        self.spreadsheet = SpreadsheetImporter(
            self.paths, self.db, self.events, self.settings, self.photos
        )

    def check_data_file(self) -> None:
        """The start-up check of the whole data file. The window runs it in the background
        once it's showing: it reads every page, a few seconds with several regions'
        species installed. Raises DatabaseError if the file is damaged."""
        started = time.perf_counter()
        with self.db.connection() as conn:
            quick_check(conn)
        log.info("Data file checked: sound (%.1f s)", time.perf_counter() - started)

    def set_today(self, today) -> None:
        """Fix 'today' (used by tests and demos so dates are predictable)."""
        self.sightings._today = lambda: today
        self.outings._today = lambda: today
        self.stats.today = lambda: today
        self.statistics.today = lambda: today
        self.inaturalist._today = lambda: today
        self.ebird._today = lambda: today
        self.spreadsheet._today = lambda: today
        self.updates._today = lambda: today

    @classmethod
    def open(cls, paths: DataPaths, while_upgrading: Upgrader = lambda work: work()) -> AppContext:
        """Open the data folder. A data file from an earlier version of Thicket is upgraded
        first, by `while_upgrading(work)`: it runs `work` and returns what that returns.
        Thicket runs it in the background while a window says so (ui/upgrading.py), as it
        can take a while; by default it just runs."""
        paths.ensure()
        try:
            db = Database(paths.database)
        except sqlite3.DatabaseError as exc:  # so damaged SQLite can't even open it
            # (or held by another program for longer than Database waits: not damage)
            message = UNREADABLE if is_temporary(exc) else DAMAGED
            raise DatabaseError(message, detail=str(exc)) from exc
        try:
            with db.connection() as conn:
                stored = current_version(conn)

            def work() -> int:
                return _upgrade(paths)

            # Not for a new data file (version 0), nor one that's up to date (or newer: then
            # `work` says Thicket needs updating)
            upgrading = 0 < stored < available_migrations()[-1].version
            version = while_upgrading(work) if upgrading else work()
        except Exception:
            db.close()
            raise
        events = EventHub()
        log.info("Opened %s (schema v%s)", paths.database, version)
        return cls(paths, db, events, SettingsService(db, events), version)

    def close(self) -> None:
        self.db.close()
