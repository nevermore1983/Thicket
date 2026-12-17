"""The word-start index of species names and the index on priority (docs/34-faster-short-
search-plan.md, step 1): made by the upgrade to data-file version 11, kept in step with the
names whatever changes them, and kept with the species lists in backups."""

import copy
import itertools
import sqlite3
import string
import threading
from datetime import UTC, datetime

from helpers import FRANCE_PACK, MINI_CATALOGUE, TODAY, US_PACK, taxon_id
from wildlife.config.paths import DataPaths
from wildlife.context import AppContext
from wildlife.data import backup_parts, migrate, snapshot
from wildlife.data.repositories import taxa as taxa_repo
from wildlife.data.restore import apply_pending_restore
from wildlife.domain.filters import SightingFilter
from wildlife.domain.models import SightingDraft

# What a short search matches today: a name, or a word in it, starting with the text
LATEST = migrate.available_migrations()[-1].version  # what an upgrade goes to now
WORD_START = "(name LIKE :q || '%' OR name LIKE '% ' || :q || '%' OR name LIKE '%-' || :q || '%')"
SHORT = list(string.ascii_lowercase) + [
    "".join(p) for p in itertools.product(string.ascii_lowercase, repeat=2)
]
# Species of your own with accents, hyphens and apostrophes, which the test lists don't have
TRICKY = [
    ("Aegithalos testus", "Mésange à longue-queue"),
    ("Anser testus", "Ross's Goose"),
    ("Apteryx testus", "Ōkārito Kiwi"),
    ("Otus testus", "Petit-duc scops"),
    ("Sylvia testus", "Ölands-Grasmücke"),
]


def in_step(conn: sqlite3.Connection) -> None:
    """Raises unless the word index holds exactly the names, no more and no fewer. (Plain
    'integrity-check' only checks the index against itself; rank 1 compares the names.)"""
    conn.execute(
        "INSERT INTO taxon_name_words (taxon_name_words, rank) VALUES ('integrity-check', 1)"
    )


def by_index(conn: sqlite3.Connection, text: str) -> set[str]:
    """The names the word index finds with a word starting with `text`."""
    query = (
        "SELECT n.name FROM taxon_name_words w JOIN taxon_name n ON n.id = w.rowid "
        "WHERE taxon_name_words MATCH ?"
    )
    return {r[0] for r in conn.execute(query, (f'"{text}"*',))}


def by_pattern(conn: sqlite3.Connection, text: str) -> set[str]:
    """The names a short search matches today, found by checking every one."""
    query = f"SELECT name FROM taxon_name WHERE {WORD_START}"
    return {r[0] for r in conn.execute(query, {"q": text})}


def made_by_1_15(path):
    """A data file as Thicket 1.15.0 left it (data-file version 10): the test species list
    and a sighting of a Robin."""
    conn = sqlite3.connect(path, autocommit=True)
    conn.execute("PRAGMA foreign_keys = ON")
    for migration in migrate.available_migrations()[:10]:
        migrate.apply_migration(conn, migration)
    conn.execute("BEGIN")
    taxa_repo.install_catalogue(conn, MINI_CATALOGUE)
    conn.execute(
        "INSERT INTO sighting (uuid, taxon_id, observed_date) VALUES ('sighting-1', "
        "(SELECT id FROM taxon WHERE scientific_name = 'Erithacus rubecula'), '2026-05-03')"
    )
    conn.execute("COMMIT")
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 10
    conn.close()
    return path


def names_in(path) -> set[str]:
    """The names of the tables, indexes and triggers in a data file."""
    conn = snapshot.open_read_only(path)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_schema")}
    finally:
        conn.close()


def test_a_new_library_has_both_indexes(ctx):
    with ctx.db.connection() as conn:
        in_step(conn)
        assert "Robin" in by_index(conn, "ro") and "Red Fox" in by_index(conn, "f")
    assert "taxon_priority" in names_in(ctx.paths.database)


def test_it_finds_every_name_a_short_search_matches(ctx):
    """The new search will check only the names the index finds, so it must find every
    name today's search matches: for every one- and two-letter search, in any case."""
    ctx.catalogue.install_pack(list(FRANCE_PACK), "fr", "France", "2026-12")
    for scientific, common in TRICKY:
        ctx.catalogue.add_species(scientific, common)
    searches = [*SHORT, "Ro", "RO", "rO", "é", "Mé", "Ō", "ō", "Ōk", "Ö", "öl", "Gr", "1"]
    with ctx.db.connection() as conn:
        for text in searches:
            assert by_pattern(conn, text) <= by_index(conn, text), text
        # (and those names were really there to be found)
        assert "Ōkārito Kiwi" in by_pattern(conn, "Ō")
        assert "Petit-duc scops" in by_pattern(conn, "du")
        assert "Ölands-Grasmücke" in by_pattern(conn, "Gr")
        assert "Ross's Goose" in by_pattern(conn, "go")


def test_it_follows_every_change_to_the_names(ctx):
    def check():
        with ctx.db.connection() as conn:
            in_step(conn)

    ctx.catalogue.install_pack(list(US_PACK), "us-ca", "California", "2026-10")  # added
    check()
    ctx.catalogue.install_pack(list(US_PACK), "us-ca", "California", "2026-11")  # updated
    ctx.catalogue.install_pack(list(FRANCE_PACK), "fr", "France", "2026-12")  # local names
    ctx.catalogue.set_region("fr")
    check()
    typo = ctx.catalogue.add_species("Erithacus akahigi", "Japanese Robn")  # your own
    unused = ctx.catalogue.add_species("Novagenus inventus", "Invented Warbler")
    ctx.catalogue.rename_species(typo.id, "Erithacus akahige", "Japanese Robin", typo.category_id)
    ctx.catalogue.remove_species(unused.id)  # its names go with it
    with ctx.db.connection() as conn:
        in_step(conn)
        assert "Japanese Robin" in by_index(conn, "ja")
        assert by_index(conn, "robn") == set() and by_index(conn, "invented") == set()

    updated = copy.deepcopy(MINI_CATALOGUE)  # an update of the UK list
    robin = next(r for r in updated if r["s"] == "Erithacus rubecula")
    robin["en"] = ["European Robin", "Ruddock"]
    with ctx.db.transaction() as conn:
        taxa_repo.install_catalogue(conn, updated)
    check()


def test_it_follows_a_name_changed_in_place(ctx):
    """Nothing changes a name in place today (a renamed species gets new name rows), but a
    later version might: the index has a trigger for it, as the trigram index does."""
    with ctx.db.transaction() as conn:
        conn.execute("UPDATE taxon_name SET name = 'Robyn' WHERE name = 'Robin'")
    with ctx.db.connection() as conn:
        in_step(conn)
        assert "Robyn" in by_index(conn, "ro") and "Robin" not in by_index(conn, "ro")


def test_upgrading_a_library_from_1_15_makes_both_indexes(paths):
    made_by_1_15(paths.database)
    ctx = AppContext.open(paths)  # upgrades, after a safety copy
    try:
        assert ctx.schema_version == LATEST
        with ctx.db.connection() as conn:
            in_step(conn)
            assert "Robin" in by_index(conn, "ro")
    finally:
        ctx.close()
    assert "taxon_priority" in names_in(paths.database)
    (safety,) = paths.internal_backups.iterdir()
    assert safety.name.endswith(f"before-upgrade-v10-to-v{LATEST}.db")


def test_only_an_upgrade_goes_through_while_upgrading(paths, tmp_path):
    """Thicket shows "Updating your data…" through `while_upgrading` (ui/upgrading.py):
    for an upgrade, but not for a new data file or one that's up to date."""
    calls = []

    def while_upgrading(work):
        calls.append(work)
        return work()

    made_by_1_15(paths.database)
    AppContext.open(paths, while_upgrading).close()  # upgraded
    AppContext.open(paths, while_upgrading).close()  # up to date
    AppContext.open(DataPaths(tmp_path / "new"), while_upgrading).close()
    assert len(calls) == 1


def test_the_upgrade_can_run_on_another_thread(paths):
    """As Thicket runs it, so the window keeps drawing: on a connection of its own."""
    made_by_1_15(paths.database)

    def on_another_thread(work):
        result = []
        thread = threading.Thread(target=lambda: result.append(work()))
        thread.start()
        thread.join()
        return result[0]

    ctx = AppContext.open(paths, on_another_thread)
    try:
        ctx.set_today(TODAY)
        assert ctx.schema_version == LATEST
        with ctx.db.connection() as conn:
            in_step(conn)
            assert "Robin" in by_index(conn, "ro")
        assert [s.display_name for s in ctx.sightings.page(SightingFilter())] == ["Robin"]
        assert ctx.catalogue.search("ro", 8)[0].matched_name == "Robin"  # yours, first
        assert len(list(paths.internal_backups.glob(f"*before-upgrade-v10-to-v{LATEST}*"))) == 1
    finally:
        ctx.close()


def test_a_backup_made_by_1_15_restores_and_upgrades(ctx, paths):
    old = ctx.backup.folder() / "snapshots" / f"{datetime.now(UTC):%Y-%m}-01_000000_auto.db"
    old.parent.mkdir(parents=True, exist_ok=True)
    made_by_1_15(old)
    ctx.backup.request_restore(old)
    ctx.close()
    assert apply_pending_restore(paths).ok
    again = AppContext.open(paths)
    try:
        again.set_today(TODAY)
        assert again.schema_version == LATEST
        with again.db.connection() as conn:
            in_step(conn)
            assert "Robin" in by_index(conn, "ro")
        assert [s.display_name for s in again.sightings.page(SightingFilter())] == ["Robin"]
    finally:
        again.close()


def test_backups_keep_the_word_index_with_the_species_lists(ctx, tmp_path):
    """Each backup is your own data; the species copy it goes with has the index (docs/32)."""
    ctx.sightings.save(SightingDraft(taxon_id(ctx, "Erithacus rubecula"), TODAY))
    ctx.backup.backup_now("manual")  # the month's whole backup
    ctx.backup.backup_now("manual")  # in two parts
    part = ctx.backup.snapshots()[0]
    assert part.suffix == backup_parts.SUFFIX
    assert not {n for n in names_in(part) if n.startswith(("taxon_name", "taxon_priority"))}
    species = names_in(backup_parts.species_copy_of(part))
    assert {"taxon_name_words", "taxon_name_words_data", "taxon_priority"} <= species
    whole = backup_parts.assemble(part, tmp_path / "whole.db")
    conn = sqlite3.connect(whole)
    try:
        in_step(conn)
        assert "Robin" in by_index(conn, "ro")
    finally:
        conn.close()


def test_backups_count_every_table_made_for_the_species_lists_as_theirs(ctx):
    """A table made for the species lists (named "taxon…", or SQLite's tables for one)
    that backups didn't count as theirs: an ordinary table would be copied into every
    backup, and a search index would be left out of the species copy's fingerprint and
    built again at every restore."""
    with ctx.db.connection() as conn:
        tables = [r[0] for r in conn.execute("SELECT tbl_name FROM sqlite_schema")]
    assert [t for t in tables if t.startswith("taxon") and not backup_parts.is_species(t)] == []
