"""SQL for sound recordings and their links to sightings.

A recording in the recycle bin keeps its link (see migration 0013), so whether a sighting
"has" a recording always means: linked, and not deleted.
"""

from __future__ import annotations

import sqlite3
import uuid as uuid_mod
from dataclasses import dataclass

from wildlife.data.repositories import NOW
from wildlife.domain.models import Sound


@dataclass(frozen=True, slots=True)
class NewSound:
    sha256: str
    rel_path: str
    original_name: str
    file_size: int
    duration_ms: int
    recorded_at: str | None = None
    recorded_source: str | None = None


def _sound(r: sqlite3.Row, sighting_ids: tuple[int, ...] = ()) -> Sound:
    return Sound(
        id=r["id"],
        uuid=r["uuid"],
        sha256=r["sha256"],
        rel_path=r["rel_path"],
        original_name=r["original_name"],
        file_size=r["file_size"],
        duration_ms=r["duration_ms"],
        recorded_at=r["recorded_at"],
        recorded_source=r["recorded_source"],
        sighting_ids=sighting_ids,
    )


def insert(conn: sqlite3.Connection, s: NewSound) -> int:
    return conn.execute(
        "INSERT INTO sound (uuid, sha256, rel_path, original_name, file_size, duration_ms, "
        "recorded_at, recorded_source) VALUES (?,?,?,?,?,?,?,?)",
        (
            str(uuid_mod.uuid4()),
            s.sha256,
            s.rel_path,
            s.original_name,
            s.file_size,
            s.duration_ms,
            s.recorded_at,
            s.recorded_source,
        ),
    ).lastrowid


def get(conn: sqlite3.Connection, sound_id: int) -> Sound | None:
    row = conn.execute("SELECT * FROM sound WHERE id = ?", (sound_id,)).fetchone()
    if row is None:
        return None
    links = conn.execute(
        "SELECT sighting_id FROM sighting_sound WHERE sound_id = ? ORDER BY sighting_id",
        (sound_id,),
    )
    return _sound(row, tuple(r[0] for r in links))


def by_sha(conn: sqlite3.Connection, sha256: str | None) -> Sound | None:
    row = conn.execute("SELECT id FROM sound WHERE sha256 = ?", (sha256,)).fetchone()
    return get(conn, row[0]) if row else None


def is_deleted(conn: sqlite3.Connection, sound_id: int) -> bool:
    row = conn.execute("SELECT deleted_at FROM sound WHERE id = ?", (sound_id,)).fetchone()
    return bool(row and row[0])


def for_sighting(conn: sqlite3.Connection, sighting_id: int) -> list[Sound]:
    rows = conn.execute(
        "SELECT s.* FROM sound s JOIN sighting_sound ss ON ss.sound_id = s.id "
        "WHERE ss.sighting_id = ? AND s.deleted_at IS NULL ORDER BY ss.sort_order, s.id",
        (sighting_id,),
    )
    return [_sound(r, (sighting_id,)) for r in rows]


def attach(conn: sqlite3.Connection, sighting_id: int, sound_ids: list[int]) -> None:
    """Put recordings on a sighting. One that was in the recycle bin comes out, for this
    sighting only: it doesn't reappear on the one it was removed from."""
    for sid in sound_ids:
        if is_deleted(conn, sid):
            conn.execute(
                "DELETE FROM sighting_sound WHERE sound_id = ? AND sighting_id <> ?",
                (sid, sighting_id),
            )
            restore(conn, [sid])
    start = conn.execute(
        "SELECT COALESCE(MAX(sort_order) + 1, 0) FROM sighting_sound WHERE sighting_id = ?",
        (sighting_id,),
    ).fetchone()[0]
    conn.executemany(
        "INSERT OR IGNORE INTO sighting_sound (sighting_id, sound_id, sort_order) VALUES (?, ?, ?)",
        [(sighting_id, sid, start + i) for i, sid in enumerate(sound_ids)],
    )


def remove(conn: sqlite3.Connection, sighting_id: int, sound_ids: list[int]) -> None:
    """Take recordings off a sighting. One that's on another sighting just loses this link;
    otherwise it goes to the recycle bin, still linked, so it can be put back here."""
    for sid in sound_ids:
        links = {
            r[0]
            for r in conn.execute(
                "SELECT sighting_id FROM sighting_sound WHERE sound_id = ?", (sid,)
            )
        }
        if links - {sighting_id}:
            conn.execute(
                "DELETE FROM sighting_sound WHERE sighting_id = ? AND sound_id = ?",
                (sighting_id, sid),
            )
        elif links:
            soft_delete(conn, [sid])


def reorder(conn: sqlite3.Connection, sighting_id: int, sound_ids: list[int]) -> None:
    conn.executemany(
        "UPDATE sighting_sound SET sort_order = ? WHERE sighting_id = ? AND sound_id = ?",
        [(i, sighting_id, sid) for i, sid in enumerate(sound_ids)],
    )


def ids_on(conn: sqlite3.Connection, sighting_ids: list[int]) -> list[int]:
    """Recordings linked to these sightings, the ones in the recycle bin included."""
    found: dict[int, None] = {}
    for start in range(0, len(sighting_ids), 500):  # SQLite takes 32,766 values at most
        chunk = sighting_ids[start : start + 500]
        marks = ",".join("?" * len(chunk))
        rows = conn.execute(
            f"SELECT DISTINCT sound_id FROM sighting_sound WHERE sighting_id IN ({marks})", chunk
        )
        found |= dict.fromkeys(r[0] for r in rows)
    return list(found)


def unlinked(conn: sqlite3.Connection, ids: list[int]) -> list[int]:
    """Of these recordings, the ones no sighting uses any more (not even one in the bin)."""
    return [i for i in ids if (s := get(conn, i)) is not None and not s.sighting_ids]


def bin_unlinked(conn: sqlite3.Connection, older_than_iso: str) -> int:
    """Put in the recycle bin recordings on no sighting at all, added before `older_than_iso`:
    left by a sighting form that was closed without saving."""
    return conn.execute(
        f"UPDATE sound SET deleted_at = {NOW} WHERE deleted_at IS NULL AND imported_at < ? "
        "AND NOT EXISTS (SELECT 1 FROM sighting_sound ss WHERE ss.sound_id = sound.id)",
        (older_than_iso,),
    ).rowcount


def soft_delete(conn: sqlite3.Connection, ids: list[int]) -> None:
    conn.executemany(
        f"UPDATE sound SET deleted_at = {NOW} WHERE id = ? AND deleted_at IS NULL",
        [(i,) for i in ids],
    )


def mark_deleted(conn: sqlite3.Connection, ids: list[int], when_iso: str) -> None:
    """Put recordings in the recycle bin as if deleted at `when_iso`."""
    conn.executemany("UPDATE sound SET deleted_at = ? WHERE id = ?", [(when_iso, i) for i in ids])


def restore(conn: sqlite3.Connection, ids: list[int]) -> None:
    conn.executemany("UPDATE sound SET deleted_at = NULL WHERE id = ?", [(i,) for i in ids])


def recycle_bin(conn: sqlite3.Connection) -> list[Sound]:
    """Recordings that can be put back on their sighting: ones removed from a sighting that
    isn't in the bin itself (a deleted sighting's recordings come back with it)."""
    rows = conn.execute(
        """SELECT s.*, ss.sighting_id AS on_sighting FROM sound s
           JOIN sighting_sound ss ON ss.sound_id = s.id
           JOIN sighting g ON g.id = ss.sighting_id AND g.deleted_at IS NULL
           WHERE s.deleted_at IS NOT NULL ORDER BY s.deleted_at DESC, s.id"""
    )
    return [_sound(r, (r["on_sighting"],)) for r in rows]


def deleted_before(conn: sqlite3.Connection, cutoff_iso: str) -> list[Sound]:
    rows = conn.execute(
        "SELECT * FROM sound WHERE deleted_at IS NOT NULL AND deleted_at <= ?", (cutoff_iso,)
    )
    return [_sound(r) for r in rows]


def hard_delete(conn: sqlite3.Connection, ids: list[int]) -> None:
    conn.executemany("DELETE FROM sound WHERE id = ?", [(i,) for i in ids])


def any_on_sightings(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM sighting_sound ss JOIN sound s ON s.id = ss.sound_id "
        "JOIN sighting g ON g.id = ss.sighting_id "
        "WHERE s.deleted_at IS NULL AND g.deleted_at IS NULL)"
    )
    return bool(row.fetchone()[0])


def live(conn: sqlite3.Connection) -> list[Sound]:
    """Every recording not in the recycle bin (for the missing-file check)."""
    return [_sound(r) for r in conn.execute("SELECT * FROM sound WHERE deleted_at IS NULL")]


def all_rel_paths(conn: sqlite3.Connection) -> list[str]:
    """Every recording's library file, the recycle bin's too (what a backup must copy)."""
    return [r[0] for r in conn.execute("SELECT rel_path FROM sound ORDER BY id")]
