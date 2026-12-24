"""Summary numbers for the dashboard, life and year lists, and species profiles."""

from __future__ import annotations

import gzip
import json
from collections.abc import Callable
from datetime import date
from functools import cache
from importlib import resources

from wildlife.data.db import Database
from wildlife.data.repositories import look_for as look_for_repo
from wildlife.data.repositories import stats as repo
from wildlife.domain.look_for import LookForSpecies, look_for
from wildlife.services.settings import SettingsService


@cache
def _uk_file() -> dict:
    """How often the UK's species are recorded (docs/38; scripts/build_uk_records.py)."""
    file = resources.files("wildlife.resources.species").joinpath("uk_records.json.gz")
    return json.loads(gzip.decompress(file.read_bytes()))


def uk_records() -> dict[str, int]:
    """The UK's most recorded species: UK list key -> GBIF records."""
    groups = _uk_file()["groups"]
    return {key: records for species in groups.values() for key, records in species.items()}


def uk_records_credit() -> str:
    """Whose records uk_records counts, and their licences, as Settings credits them."""
    return _uk_file()["source"]


class StatsService:
    def __init__(
        self, db: Database, settings: SettingsService, today: Callable[[], date] = date.today
    ) -> None:
        self._db, self._settings, self.today = db, settings, today

    def dashboard(self) -> repo.DashboardNumbers:
        with self._db.connection() as conn:
            return repo.dashboard(conn, self.today(), self._settings.current.count_probable_ids)

    def life_list(self, year: int | None = None) -> list[repo.LifeListRow]:
        """The life list, or a year list."""
        with self._db.connection() as conn:
            return repo.life_list(conn, self._settings.current.count_probable_ids, year)

    def look_for(self) -> list[LookForSpecies]:
        """The most recorded species in your region, group by group, and when you last saw
        each (docs/38)."""
        with self._db.connection() as conn:
            species = look_for_repo.most_recorded(conn, uk_records())
            yours = look_for_repo.recorded(conn, self._settings.current.count_probable_ids)
        return look_for(species, yours)

    def years_recorded(self) -> list[int]:
        with self._db.connection() as conn:
            return repo.years_recorded(conn)

    def seen_range(self, taxon_id: int) -> tuple[date, date] | None:
        """When a species was first and last seen."""
        with self._db.connection() as conn:
            found = repo.seen_range(conn, taxon_id)
        return (date.fromisoformat(found[0]), date.fromisoformat(found[1])) if found else None

    def species_profile(self, taxon_id: int) -> repo.SpeciesProfile:
        with self._db.connection() as conn:
            return repo.species_profile(conn, taxon_id)
