"""A backup in two parts (docs/32-smaller-backups-plan.md).

Nearly all of the data file is the species lists (420 MB with 14 regions); your own data
is a few MB. The species lists change only when you add or update a region, switch region
or names language, or change your own species or a species' category. So they're kept
once, and each backup is only your own data:

    species/<fingerprint>.db     a whole snapshot: the first with these species lists
    snapshots/<name>.backup      every table but the species tables

Restoring copies the species copy and puts the backup's tables in place of its own, so
the result is the data file exactly as it was when backed up: the species tables are
the same, page for page (same fingerprint), and every other table comes from the backup.
Thicket before 1.14.0 looks only for `.db` files in `snapshots`, so it never sees these.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import sqlite3
from pathlib import Path

from wildlife.data import snapshot
from wildlife.domain.errors import BackupError

SUFFIX = ".backup"
# The species lists: the tables the bundled list and the packs fill, and the names' index
SPECIES_TABLES = frozenset(
    {"taxon", "taxon_key", "taxon_name", "taxon_region", "taxon_local", "species_pack"}
)
PART_TABLE = "thicket_backup"  # in a .backup file: the species copy it goes with
FORMAT = "thicket-species-1"  # changes if the fingerprint is ever worked out differently
FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")  # a species copy's name: Thicket's own
SET_ASIDE = ".damaged"  # a species copy that failed its check: made again at the next backup
SOUND, DAMAGED, UNREADABLE = "sound", "damaged", "unreadable"


def is_species(table: str) -> bool:
    """One of the species tables, or one of their names' search indexes (and the tables
    SQLite keeps them in): the trigram index and the word-start index (docs/34)."""
    return table in SPECIES_TABLES or table.startswith(("taxon_name_fts", "taxon_name_words"))


def species_copy(backup_folder: Path, fingerprint: str) -> Path:
    return backup_folder / "species" / f"{fingerprint}.db"


def species_copies(backup_folder: Path) -> list[Path]:
    """Thicket's own species copies in a backup folder, and any set aside as damaged.
    Anything else in the `species` folder is someone else's: never touched."""
    folder = backup_folder / "species"
    if not folder.is_dir():
        return []
    return sorted(
        p
        for p in folder.iterdir()
        if p.suffix in (".db", SET_ASIDE) and FINGERPRINT.match(p.stem) and p.is_file()
    )


def condition(copy: Path) -> str:
    """SOUND, DAMAGED (it fails SQLite's full check, or its species lists aren't the
    ones its name says any more) or UNREADABLE (it couldn't be read just now: another
    program has it open, or the drive has gone; that isn't damage)."""
    try:
        if snapshot.verify(copy).ok and fingerprint(copy) == copy.stem:
            return SOUND
        return DAMAGED
    except sqlite3.OperationalError:  # can't open, can't read, busy: not the file's fault
        return UNREADABLE
    except sqlite3.DatabaseError:  # "malformed", "not a database"
        return DAMAGED
    except OSError:
        return UNREADABLE


def set_aside(copy: Path) -> Path:
    """Rename a damaged species copy (<fingerprint>.damaged), so the next backup makes it
    again if your species lists are still the same. The backups that use it can then be
    restored again: the new copy has the same name, and the same species lists."""
    aside = copy.with_suffix(SET_ASIDE)
    os.replace(copy, aside)
    return aside


def fingerprint(path: Path) -> str | None:
    """A SHA-256 of the species tables in snapshot `path`: their pages exactly as stored,
    their definitions, and the data file's version. SQLite's backup API copies pages as
    they are, so unchanged species lists give the same fingerprint. None if the file
    can't be split (this SQLite has no page list, or the file uses something this doesn't
    handle): it's then kept whole, as before."""
    conn = snapshot.open_read_only(path)
    try:
        schema = conn.execute(
            "SELECT type, name, tbl_name, COALESCE(sql, '') FROM sqlite_schema ORDER BY type, name"
        ).fetchall()
        if any(name == "sqlite_sequence" for _, name, _, _ in schema):
            return None  # AUTOINCREMENT counters would belong to both parts
        mine = [row for row in schema if is_species(row[2])]
        names = [name for _, name, _, _ in mine]
        marks = ", ".join("?" * len(names))
        try:
            pages = [
                r[0]
                for r in conn.execute(
                    f"SELECT pageno FROM dbstat WHERE name IN ({marks}) ORDER BY pageno", names
                )
            ]
        except sqlite3.OperationalError:  # no dbstat in this build of SQLite
            return None
        size = conn.execute("PRAGMA page_size").fetchone()[0]
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    finally:
        conn.close()
    digest = hashlib.sha256(f"{FORMAT} v{version} {size}\n".encode())
    for row in mine:
        digest.update(repr(tuple(row)).encode())
    with path.open("rb") as f:
        for page in pages:
            f.seek((page - 1) * size)
            digest.update(page.to_bytes(4, "big"))
            digest.update(f.read(size))
    return digest.hexdigest()


def own_tables(conn: sqlite3.Connection, schema: str = "main") -> dict[str, list[str]]:
    """Your own tables in a database and their columns: every table but the species
    tables, SQLite's own, and the sightings' search index (made again from the
    sightings when restoring)."""
    rows = conn.execute(f"SELECT name, sql FROM {schema}.sqlite_schema WHERE type = 'table'")
    tables = {name: (sql or "") for name, sql in rows}
    virtual = [n for n, sql in tables.items() if sql.upper().startswith("CREATE VIRTUAL")]
    own = sorted(
        n
        for n in tables
        if not is_species(n)
        and not n.startswith("sqlite_")
        and n != PART_TABLE
        and n not in virtual
        and not any(n.startswith(f"{v}_") for v in virtual)  # a virtual table's own tables
    )
    return {n: _columns(conn, schema, n, tables[n]) for n in own}


def _columns(conn: sqlite3.Connection, schema: str, table: str, sql: str) -> list[str]:
    """The columns to copy. A table's hidden row number is copied too unless a column is
    the row number (INTEGER PRIMARY KEY) or the table has none (WITHOUT ROWID), so every
    row comes back with the number it had."""
    info = conn.execute(f'PRAGMA {schema}.table_info("{table}")').fetchall()
    columns = [c[1] for c in info]
    keys = [c for c in info if c[5]]
    has_alias = len(keys) == 1 and keys[0][2].upper() == "INTEGER"
    if has_alias or "WITHOUT ROWID" in " ".join(sql.upper().split()):
        return columns
    return ["rowid", *columns]


def _listed(columns: list[str]) -> str:
    return ", ".join(c if c == "rowid" else f'"{c}"' for c in columns)


def broken_links(path: Path) -> int:
    """How many rows of your own tables in snapshot `path` point at something that isn't
    there (a sighting at a species not in the list, say). A backup in two parts can only
    check these once it's put together, so they're checked here, in the whole snapshot,
    before it's split: only your tables, so it's quick however long the species lists."""
    conn = snapshot.open_read_only(path)
    try:
        return sum(
            len(conn.execute(f'PRAGMA foreign_key_check("{table}")').fetchall())
            for table in own_tables(conn)
        )
    finally:
        conn.close()


def write_own(source: Path, dest: Path, species: str) -> Path:
    """Your own tables from snapshot `source` into `dest`, a new .backup file that names
    its species copy. Written under a temporary name, renamed once complete."""
    part = dest.with_name(dest.name + ".part")
    part.unlink(missing_ok=True)
    # Opened by address (uri=True), so the snapshot's "?mode=ro" below is understood
    conn = sqlite3.connect(part.resolve().as_uri(), uri=True, autocommit=True)
    try:
        conn.execute("ATTACH ? AS snap", (source.resolve().as_uri() + "?mode=ro",))
        conn.execute("BEGIN")
        for table, columns in own_tables(conn, "snap").items():
            sql = conn.execute(
                "SELECT sql FROM snap.sqlite_schema WHERE type = 'table' AND name = ?", (table,)
            ).fetchone()[0]
            conn.execute(sql)  # CREATE TABLE ...: made in this file (the main one)
            cols = _listed(columns)
            conn.execute(f'INSERT INTO main."{table}" ({cols}) SELECT {cols} FROM snap."{table}"')
        conn.execute(f"CREATE TABLE {PART_TABLE} (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.execute(f"INSERT INTO {PART_TABLE} VALUES ('species', ?)", (species,))
        version = conn.execute("PRAGMA snap.user_version").fetchone()[0]
        conn.execute(f"PRAGMA main.user_version = {int(version)}")
        conn.execute("COMMIT")
        conn.execute("DETACH snap")
    except BaseException:
        conn.close()
        part.unlink(missing_ok=True)  # never a half-written backup
        raise
    conn.close()
    os.replace(part, dest)
    return dest


def same_own_rows(whole: Path, backup: Path) -> bool:
    """Whether .backup file `backup` holds exactly the rows of whole backup `whole`'s own
    tables: the same tables, the same number of rows, and every row the same, column for
    column and with the same row number. Checked before a whole backup is removed for
    its slimmed form, whatever version of Thicket made it."""
    conn = sqlite3.connect(backup.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        conn.execute("ATTACH ? AS whole", (whole.resolve().as_uri() + "?mode=ro",))
        tables = own_tables(conn, "main")
        if tables != own_tables(conn, "whole"):
            return False
        for table, columns in tables.items():
            cols = _listed(columns)
            counts = [
                conn.execute(f'SELECT COUNT(*) FROM {s}."{table}"').fetchone()[0]
                for s in ("main", "whole")
            ]
            if counts[0] != counts[1]:
                return False
            for a, b in (("main", "whole"), ("whole", "main")):
                differs = conn.execute(
                    f'SELECT 1 FROM (SELECT {cols} FROM {a}."{table}" '
                    f'EXCEPT SELECT {cols} FROM {b}."{table}") LIMIT 1'
                ).fetchone()
                if differs:
                    return False
        return True
    finally:
        conn.close()


def species_of(backup: Path) -> str:
    """The fingerprint of the species copy a .backup file goes with. Raises
    sqlite3.DatabaseError if the file doesn't say."""
    conn = snapshot.open_read_only(backup)
    try:
        row = conn.execute(f"SELECT value FROM {PART_TABLE} WHERE key = 'species'").fetchone()
    finally:
        conn.close()
    if row is None or not FINGERPRINT.match(str(row[0])):
        raise sqlite3.DatabaseError(f"{backup.name} doesn't name its species copy")
    return row[0]


def species_copy_of(backup: Path) -> Path:
    """The species copy a .backup file goes with, in the same backup folder. Raises
    BackupError if it isn't there."""
    path = species_copy(backup.parent.parent, species_of(backup))
    if path.is_file():
        return path
    if path.with_suffix(SET_ASIDE).exists():
        raise BackupError(
            "The species lists kept with this backup are damaged, so it can't be "
            "restored. Try an older one.",
            detail=str(path.with_suffix(SET_ASIDE)),
        )
    raise BackupError(
        "The species lists this backup goes with aren't in the backup folder any more, "
        "so it can't be restored. Try an older one.",
        detail=str(path),
    )


def assemble(backup: Path, dest: Path) -> Path:
    """Put a .backup together with its species copy, as `dest`: the whole data file as it
    was when backed up. Raises BackupError if the two don't belong together."""
    species = species_copy_of(backup)
    part = dest.with_name(dest.name + ".part")
    part.unlink(missing_ok=True)
    shutil.copyfile(species, part)
    # Foreign keys are off (SQLite's default): the tables go in one by one, and the
    # whole result is checked afterwards (snapshot.verify)
    conn = sqlite3.connect(part.resolve().as_uri(), uri=True, autocommit=True)
    try:
        _replace_own_tables(conn, backup)
    except BaseException:
        conn.close()
        part.unlink(missing_ok=True)  # never a half-made data file
        raise
    conn.close()
    os.replace(part, dest)
    return dest


def _replace_own_tables(conn: sqlite3.Connection, backup: Path) -> None:
    """In a copy of the species copy (`conn`), every table but the species tables with the
    backup's own."""
    conn.execute("ATTACH ? AS own", (backup.resolve().as_uri() + "?mode=ro",))
    theirs, mine = own_tables(conn, "main"), own_tables(conn, "own")
    if theirs != mine:
        raise BackupError(
            "This backup doesn't match the species lists kept with it, so it can't be "
            "restored. Try an older one.",
            detail=f"tables {sorted(set(theirs) ^ set(mine))} or their columns differ",
        )
    conn.execute("BEGIN")
    # Your tables' triggers are set aside while their rows are replaced, so nothing they
    # do (such as keeping the sightings' search index) depends on the order of the copy
    marks = ", ".join("?" * len(mine))
    triggers = conn.execute(
        "SELECT name, sql FROM main.sqlite_schema "
        f"WHERE type = 'trigger' AND tbl_name IN ({marks}) ORDER BY rowid",
        list(mine),
    ).fetchall()
    for name, _ in triggers:
        conn.execute(f'DROP TRIGGER main."{name}"')
    for table, columns in mine.items():
        cols = _listed(columns)
        conn.execute(f'DELETE FROM main."{table}"')
        conn.execute(f'INSERT INTO main."{table}" ({cols}) SELECT {cols} FROM own."{table}"')
    for _, sql in triggers:
        conn.execute(sql)
    for (name,) in conn.execute(
        "SELECT name FROM main.sqlite_schema WHERE type = 'table' AND sql LIKE 'CREATE VIRTUAL%'"
    ).fetchall():
        if not is_species(name):  # the sightings' search index, made again from them
            conn.execute(f'INSERT INTO main."{name}" ("{name}") VALUES (\'rebuild\')')
    conn.execute("COMMIT")
    conn.execute("DETACH own")
