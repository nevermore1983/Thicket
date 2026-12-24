"""Read-only queries for the To look for list (domain/look_for.py): the region's most
recorded species, and the species you have sightings of."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from datetime import date

from wildlife.data.repositories.taxa import ENGLISH_NAME, UK, current_region, names_language
from wildlife.data.sql_filters import countable_sql
from wildlife.domain.look_for import GROUP_RULES, Candidate, Recorded

# Enough of each group's species to choose 100 from: some share a name, and people, farm
# animals and pets are left out later
_ENOUGH = 1000


def _group_sql() -> str:
    """GROUP_RULES in SQL, for a row of `taxon`."""
    rules = " ".join(
        f"WHEN tax_{rank} IN ({', '.join(repr(name) for name in names)}) "
        f"THEN {repr(group) if group else 'NULL'}"
        for rank, names, group in GROUP_RULES
    )
    return f"CASE {rules} END"


def most_recorded(conn: sqlite3.Connection, uk_records: Mapping[str, int]) -> list[Candidate]:
    """The region's species with a name in the language it shows, most recorded first in
    each group. `uk_records`: the UK's records for each UK list key. (A pack you download
    has its region's own; the UK list only has a rough order.)"""
    region = current_region(conn)
    if region == UK:
        counted = (
            "SELECT k.taxon_id, j.value AS records "
            "FROM json_each(:records) j JOIN taxon_key k ON k.key = j.key"
        )
    else:
        counted = (
            "SELECT taxon_id, priority AS records FROM taxon_region "
            "WHERE region = :region AND priority > 0"
        )
    language = names_language(conn, region)
    name = "taxon.common_name"  # as shown: in the region's language, else English
    if language:
        name = (
            "(SELECT l.name FROM taxon_local l WHERE l.region = :region "
            "AND l.language = :language AND l.taxon_id = taxon.id)"
        )
    rows = conn.execute(
        f"""WITH counted AS ({counted}),
        named AS (
            SELECT taxon.id, {name} AS name, records, {_group_sql()} AS grp
            FROM counted JOIN taxon ON taxon.id = counted.taxon_id
            WHERE taxon.rank = 'species' AND taxon.is_hidden = 0),
        ranked AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY grp ORDER BY records DESC, id) AS place
            FROM named WHERE name IS NOT NULL AND grp IS NOT NULL)
        SELECT taxon.id, name, {ENGLISH_NAME}, scientific_name, category_id, grp, records
        FROM ranked JOIN taxon ON taxon.id = ranked.id
        WHERE place <= {_ENOUGH} ORDER BY grp, place""",
        {"region": region, "language": language, "records": json.dumps(dict(uk_records))},
    )
    return [Candidate(*row) for row in rows]


def recorded(conn: sqlite3.Connection, include_probable: bool = False) -> list[Recorded]:
    """Every species you have sightings of, with when you last saw it by the life list's
    rule, and when you last recorded it without that counting."""
    countable = countable_sql("v", include_probable)
    rows = conn.execute(
        f"""WITH yours AS (
            SELECT v.species_id AS id,
                   MAX(CASE WHEN {countable} THEN v.observed_date END) AS last_seen,
                   MAX(CASE WHEN v.is_not_wild = 0 AND NOT ({countable})
                       THEN v.observed_date END) AS unsure,
                   MAX(CASE WHEN v.is_not_wild THEN v.observed_date END) AS captive
            FROM sighting_v v WHERE v.species_id IS NOT NULL GROUP BY v.species_id)
        SELECT taxon.id, common_name, {ENGLISH_NAME}, scientific_name,
               CASE WHEN EXISTS (SELECT 1 FROM taxon_region r
                                 WHERE r.region = :region AND r.taxon_id = taxon.id)
                    THEN {_group_sql()} END,
               last_seen, unsure, captive
        FROM yours JOIN taxon ON taxon.id = yours.id""",
        {"region": current_region(conn)},
    )
    return [
        Recorded(*row[:5], *(date.fromisoformat(day) if day else None for day in row[5:]))
        for row in rows
    ]
