"""Day-by-day summaries for the calendar's year, month and week views."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date

from wildlife.data.db import Database
from wildlife.data.repositories import calendar as repo
from wildlife.domain import on_this_day as dates
from wildlife.domain.filters import SightingFilter
from wildlife.services.settings import SettingsService

TOP_NAMES = 6


@dataclass(frozen=True, slots=True)
class DaySummary:
    day: date
    sightings: int
    species: int  # different kinds seen (species, or broader groups like 'Gull')
    category_ids: tuple[int, ...]  # most-seen category first
    names: tuple[str, ...]  # up to TOP_NAMES species to show: new ones first, then the most seen
    new_names: int  # how many of `names` (from the start) are lifers or year firsts
    lifers: int
    year_firsts: int  # includes lifers (a lifer is also new for the year)

    @property
    def headline(self) -> str:
        return self.names[0]


@dataclass(frozen=True, slots=True)
class Firsts:
    """Which sightings were 'firsts'. Only the earliest sighting of a species that day is marked."""

    lifers: frozenset[int]
    year_firsts: frozenset[int]

    def mark(self, sighting_id: int) -> str | None:
        if sighting_id in self.lifers:
            return "lifer"
        if sighting_id in self.year_firsts:
            return "year"
        return None


@dataclass(frozen=True, slots=True)
class PastDay:
    """One earlier year's row on the "On this day" card."""

    summary: DaySummary
    years_ago: int
    place: str | None  # where most of the day's sightings were
    places: int  # how many different places
    photo_id: int | None


@dataclass(frozen=True, slots=True)
class OnThisDay:
    days: tuple[PastDay, ...]  # newest first; empty when there's nothing to show
    nearby: bool  # nothing on the exact date, so these are the closest days


def summarise(rows: list[repo.CalendarRow]) -> dict[date, DaySummary]:
    by_day: dict[date, list[repo.CalendarRow]] = {}
    for row in rows:
        by_day.setdefault(row.day, []).append(row)
    out = {}
    for day, items in by_day.items():
        cats = Counter(r.category_id for r in items)
        kinds = Counter(r.species_id or r.name for r in items)  # subspecies count as their species
        names: dict = {}
        for r in items:
            names.setdefault(r.species_id or r.name, r.name)
        firsts = _firsts(items)
        lifers = [r for r in items if r.id in firsts.lifers]
        year = [r for r in items if r.id in firsts.year_firsts]
        # New species first (lifers, then year firsts, in time order), then the most seen;
        # sorted() is stable, so equal counts stay in the order they were seen.
        order = [r.species_id or r.name for r in lifers + year]
        new_kinds = list(dict.fromkeys(order))
        rest = [k for k in sorted(kinds, key=lambda k: -kinds[k]) if k not in new_kinds]
        out[day] = DaySummary(
            day=day,
            sightings=len(items),
            species=len(kinds),
            category_ids=tuple(c for c, _ in sorted(cats.items(), key=lambda kv: (-kv[1], kv[0]))),
            names=tuple(names[k] for k in (new_kinds + rest)[:TOP_NAMES]),
            new_names=len(new_kinds),
            lifers=len(lifers),
            year_firsts=len(year),
        )
    return out


def _firsts(rows: list[repo.CalendarRow]) -> Firsts:
    """Rows arrive in time order, so the first one seen per species is the 'first'."""
    lifers, year, seen_l, seen_y = set(), set(), set(), set()
    for r in rows:
        key = (r.day, r.species_id)
        if r.lifer_day and key not in seen_l:
            seen_l.add(key)
            lifers.add(r.id)
        if r.year_first_day and key not in seen_y:
            seen_y.add(key)
            year.add(r.id)
    return Firsts(frozenset(lifers), frozenset(year))


class CalendarService:
    def __init__(self, db: Database, settings: SettingsService) -> None:
        self._db, self._settings = db, settings

    def _rows(self, flt: SightingFilter, start: date, end: date) -> list[repo.CalendarRow]:
        with self._db.connection() as conn:
            return repo.rows_between(
                conn, flt, start, end, self._settings.current.count_probable_ids
            )

    def days(self, flt: SightingFilter, start: date, end: date) -> dict[date, DaySummary]:
        """Summaries for days that have sightings (days without any are simply missing)."""
        return summarise(self._rows(flt, start, end))

    def firsts(self, flt: SightingFilter, start: date, end: date) -> Firsts:
        """Which sightings in the range are lifers / first of the year (for the day lists)."""
        return _firsts(self._rows(flt, start, end))

    def on_this_day(self, today: date) -> OnThisDay:
        """What you saw on today's date in earlier years. If that's nothing at all, the
        closest day to it in each year, up to 3 days away (docs/40)."""
        with self._db.connection() as conn:
            first = repo.first_date(conn)
            if first is None:
                return OnThisDay((), False)
            ago = dates.exact_days(today, first)
            found = repo.recorded_days(conn, ago)
            nearby = not found
            if nearby:
                ago = dates.nearby_days(today, first)
                found = dates.closest(today, repo.recorded_days(conn, ago), ago)
            rows = repo.rows_on(conn, found, self._settings.current.count_probable_ids)
            summaries = summarise(rows)
            days = []
            for day in sorted(summaries, reverse=True):
                extra = repo.day_extra(conn, day)
                days.append(
                    PastDay(summaries[day], ago[day], extra.place, extra.places, extra.photo_id)
                )
        return OnThisDay(tuple(days), nearby and bool(days))
