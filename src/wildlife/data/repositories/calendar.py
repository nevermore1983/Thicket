"""SQL for the calendar: light rows per sighting, tagged with 'first ever' and 'first this year'.

Firsts are worked out from *all* countable records, so filtering the calendar
(e.g. to dragonflies only) never turns an old species into a new 'lifer'.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date

from wildlife.data import sql_filters
from wildlife.domain.filters import SightingFilter


@dataclass(frozen=True, slots=True)
class CalendarRow:
    id: int
    day: date
    time: str | None
    category_id: int
    species_id: int | None
    name: str
    lifer_day: bool  # this is the species' first-ever countable date
    year_first_day: bool  # the species' first countable date in this year


def rows_between(
    conn: sqlite3.Connection,
    flt: SightingFilter,
    start: date,
    end: date,
    include_probable: bool = False,
) -> list[CalendarRow]:
    """Every sighting from start to end (inclusive) that passes the filter, oldest first."""
    if flt.date_from and flt.date_from > start:
        start = flt.date_from
    if flt.date_to and flt.date_to < end:
        end = flt.date_to
    if start > end:
        return []
    where, params = sql_filters.where(flt.with_(date_from=None, date_to=None), "v")
    countable = sql_filters.countable_sql("c", include_probable)
    countable_v = sql_filters.countable_sql("v", include_probable)
    params |= {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "year_start": date(start.year, 1, 1).isoformat(),
    }
    sql = f"""
        WITH firsts AS (
            SELECT c.species_id, MIN(c.observed_date) AS day
            FROM sighting_v c WHERE {countable} GROUP BY c.species_id
        ),
        year_firsts AS (
            SELECT c.species_id, MIN(c.observed_date) AS day
            FROM sighting_v c
            WHERE {countable} AND c.observed_date BETWEEN :year_start AND :end
            GROUP BY c.species_id, substr(c.observed_date, 1, 4)
        )
        SELECT v.id, v.observed_date, v.observed_time, v.category_id, v.species_id,
               COALESCE(v.common_name, v.scientific_name) AS name,
               ({countable_v}) AS ok,
               EXISTS (SELECT 1 FROM firsts f
                       WHERE f.species_id = v.species_id AND f.day = v.observed_date) AS lifer_day,
               EXISTS (SELECT 1 FROM year_firsts y
                       WHERE y.species_id = v.species_id AND y.day = v.observed_date) AS year_day
        FROM sighting_v v
        WHERE v.observed_date BETWEEN :start AND :end AND {where}
        ORDER BY v.observed_date, v.observed_time IS NULL, v.observed_time, v.id
    """
    return [
        CalendarRow(
            r[0],
            date.fromisoformat(r[1]),
            r[2],
            r[3],
            r[4],
            r[5],
            bool(r[6] and r[7]),
            bool(r[6] and r[8]),
        )
        for r in conn.execute(sql, params)
    ]


@dataclass(frozen=True, slots=True)
class DayExtra:
    """What the "On this day" card shows besides a day's species."""

    place: str | None  # where most of the day's sightings were
    places: int  # how many different places
    photo_id: int | None  # the day's first photo


def first_date(conn: sqlite3.Connection) -> date | None:
    """The date of the oldest sighting."""
    found = conn.execute("SELECT MIN(observed_date) FROM sighting_v").fetchone()[0]
    return date.fromisoformat(found) if found else None


def recorded_days(conn: sqlite3.Connection, days: Collection[date]) -> list[date]:
    """Those of `days` that have a sighting."""
    listed = json.dumps([d.isoformat() for d in days])
    return [
        date.fromisoformat(r[0])
        for r in conn.execute(
            "SELECT DISTINCT observed_date FROM sighting_v "
            "WHERE observed_date IN (SELECT value FROM json_each(?))",
            (listed,),
        )
    ]


def rows_on(
    conn: sqlite3.Connection, days: Collection[date], include_probable: bool = False
) -> list[CalendarRow]:
    """Every sighting on the given days, oldest first, with lifers marked. (Year firsts
    aren't worked out: `year_first_day` is always False.)"""
    countable = sql_filters.countable_sql("c", include_probable)
    countable_v = sql_filters.countable_sql("v", include_probable)
    sql = f"""
        WITH picked AS (
            SELECT v.* FROM sighting_v v
            WHERE v.observed_date IN (SELECT value FROM json_each(:days))
        ),
        firsts AS (
            SELECT c.species_id, MIN(c.observed_date) AS day
            FROM sighting_v c
            WHERE {countable} AND c.species_id IN (SELECT species_id FROM picked)
            GROUP BY c.species_id
        )
        SELECT v.id, v.observed_date, v.observed_time, v.category_id, v.species_id,
               COALESCE(v.common_name, v.scientific_name),
               ({countable_v}) AND f.day = v.observed_date
        FROM picked v LEFT JOIN firsts f ON f.species_id = v.species_id
        ORDER BY v.observed_date, v.observed_time IS NULL, v.observed_time, v.id
    """
    params = {"days": json.dumps([d.isoformat() for d in days])}
    return [
        CalendarRow(r[0], date.fromisoformat(r[1]), r[2], r[3], r[4], r[5], bool(r[6]), False)
        for r in conn.execute(sql, params)
    ]


def day_extra(conn: sqlite3.Connection, day: date) -> DayExtra:
    """Where the day's sightings were, and its first photo."""
    places = conn.execute(
        """SELECT COALESCE(NULLIF(place_name, ''), NULLIF(location_text, '')) AS name, COUNT(*)
           FROM sighting_v WHERE observed_date = ? AND name IS NOT NULL
           GROUP BY name ORDER BY 2 DESC, MIN(id)""",
        (day.isoformat(),),
    ).fetchall()
    photo = conn.execute(
        """SELECT p.id
           FROM sighting_v v JOIN sighting_photo sp ON sp.sighting_id = v.id
           JOIN photo p ON p.id = sp.photo_id AND p.deleted_at IS NULL
           WHERE v.observed_date = ?
           ORDER BY v.observed_time IS NULL, v.observed_time, v.id, sp.sort_order LIMIT 1""",
        (day.isoformat(),),
    ).fetchone()
    return DayExtra(
        places[0][0] if places else None,
        len(places),
        photo[0] if photo else None,
    )
