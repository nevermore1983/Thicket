"""Backups in two parts (docs/32-smaller-backups-plan.md): the species lists are kept
once, in the backup folder's `species` folder, and each backup is only your own data."""

import sqlite3
from datetime import date

import pytest

from helpers import TODAY, jpeg_with_gps, taxon_id
from wildlife.context import AppContext
from wildlife.data import backup_parts, snapshot
from wildlife.data.restore import apply_pending_restore, check, latest_backup
from wildlife.domain.errors import BackupError
from wildlife.domain.filters import SightingFilter
from wildlife.domain.models import SightingDraft


def add(ctx, name="Erithacus rubecula", day=date(2026, 5, 3), **kw):
    return ctx.sightings.save(SightingDraft(taxon_id(ctx, name), day, **kw)).sighting


def rows(path) -> dict[str, list]:
    """Every row of every table in a data file, with each row's number, and how every
    table is defined: what "exactly as it was" means. The search indexes' rows are left
    out (they're checked by searching)."""
    conn = snapshot.open_read_only(path)
    try:
        out = {
            "(version)": [conn.execute("PRAGMA user_version").fetchone()],
            "(tables, indexes, triggers)": sorted(
                conn.execute("SELECT type, name, tbl_name, sql FROM sqlite_schema"), key=repr
            ),
        }
        tables = conn.execute(
            "SELECT name, sql FROM sqlite_schema WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        for name, sql in tables:
            if sql.upper().startswith("CREATE VIRTUAL") or "_fts_" in name:
                continue
            number = "" if "WITHOUT ROWID" in sql.upper() else "rowid, "
            out[name] = sorted(conn.execute(f'SELECT {number}* FROM "{name}"'), key=repr)
    finally:
        conn.close()
    return out


def found(path, text: str) -> list[int]:
    """The sightings whose notes or place text the search index finds `text` in."""
    conn = snapshot.open_read_only(path)
    try:
        query = "SELECT rowid FROM sighting_text_fts WHERE sighting_text_fts MATCH ? ORDER BY rowid"
        return [r[0] for r in conn.execute(query, (f'"{text}"',))]
    finally:
        conn.close()


def seen_by_backups(monkeypatch, tmp_path) -> list:
    """A whole copy of the data file each time a backup takes its snapshot, from the
    same moment: what restoring that backup must give back."""
    real, copies = snapshot.take_snapshot, []

    def taking(conn, target):
        made = real(conn, target)
        copies.append(real(conn, tmp_path / f"seen-{len(copies)}.db"))
        return made

    monkeypatch.setattr(snapshot, "take_snapshot", taking)
    return copies


def whole_copy(ctx, path):
    """The data file as it is now, for comparing with a restore later."""
    with ctx.db.connection() as conn:
        return snapshot.take_snapshot(conn, path)


def test_a_restore_gives_back_every_row_exactly(ctx, paths, tmp_path, monkeypatch):
    seen = seen_by_backups(monkeypatch, tmp_path)
    gone = add(ctx, "Vulpes vulpes", notes="an old fox earth")
    ctx.backup.backup_now("auto")  # makes the species copy, holding the data as it was then
    robin = add(ctx, notes="by the garden pond", location_text="Old orchard")
    add(ctx, "Vulpes vulpes", notes="crossing the lane at dusk")
    ctx.sightings.delete([gone.id])
    photo = ctx.photos.import_files([jpeg_with_gps(tmp_path / "robin.jpg")]).imported[0]
    ctx.photos.attach(robin.id, [photo.id])
    ctx.saved_filters.save("Foxes", SightingFilter(text="fox"))
    ctx.settings.update(theme="dark")
    ctx.backup.backup_now("manual")  # the backup to restore: the same species copy
    first = ctx.backup.backups()[0].path
    assert first.suffix == ".backup" and len(list((ctx.backup.folder() / "species").iterdir())) == 1
    then = seen[-1]  # the data file as this backup saw it

    # After the backup: new and removed sightings, a new setting, and new species lists
    add(ctx, notes="a pond skater too")
    ctx.sightings.delete([robin.id])
    ctx.settings.update(theme="light")
    ctx.catalogue.add_species("Erithacus akahige", "Japanese Robin")
    ctx.backup.backup_now("manual")
    assert len(list((ctx.backup.folder() / "species").iterdir())) == 2

    ctx.backup.request_restore(first)
    ctx.close()
    outcome = apply_pending_restore(paths)
    assert outcome.ok, outcome.message
    assert rows(paths.database) == rows(then)
    for text in ("pond", "orchard", "dusk", "fox earth", "skater"):  # the search finds the same
        assert found(paths.database, text) == found(then, text), text
    assert found(paths.database, "pond") == [robin.id] and found(paths.database, "skater") == []
    conn = sqlite3.connect(paths.database)  # SQLite's own check: the index fits the sightings
    try:
        conn.execute(
            "INSERT INTO sighting_text_fts (sighting_text_fts, rank) VALUES ('integrity-check', 1)"
        )
    finally:
        conn.close()
    again = AppContext.open(paths)  # and Thicket opens it as usual
    try:
        again.set_today(TODAY)
        assert again.sightings.totals(SightingFilter(text="orchard"))[0] == 1
        assert [m.taxon.id for m in again.catalogue.search("akahige")] == []
    finally:
        again.close()


def test_backups_share_one_copy_of_the_species_lists(ctx):
    add(ctx)
    ctx.backup.backup_now("manual")
    add(ctx, "Vulpes vulpes")
    ctx.backup.backup_now("auto")
    root = ctx.backup.folder()
    species = list((root / "species").iterdir())
    backups = ctx.backup.snapshots()
    assert len(species) == 1 and [p.suffix for p in backups] == [".backup", ".backup"]
    assert {backup_parts.species_of(p) for p in backups} == {species[0].stem}
    conn = snapshot.open_read_only(backups[0])
    try:
        kept = {r[0] for r in conn.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}
    finally:
        conn.close()
    with ctx.db.connection() as live:
        assert kept == set(backup_parts.own_tables(live)) | {backup_parts.PART_TABLE}
    assert not any(backup_parts.is_species(t) for t in kept)

    ctx.catalogue.add_species("Erithacus akahige", "Japanese Robin")  # the lists change
    ctx.backup.backup_now("manual")
    assert len(list((root / "species").iterdir())) == 2


def test_a_backup_whose_species_lists_are_missing_or_changed_is_refused(ctx, paths):
    add(ctx)
    ctx.backup.backup_now("manual")
    backup = ctx.backup.snapshots()[0]
    species = backup_parts.species_copy_of(backup)
    check(backup)  # sound to begin with

    # Changed without any sign of damage: only the fingerprint shows it
    conn = sqlite3.connect(species)
    conn.execute("UPDATE taxon SET common_name = 'Changed' WHERE id = (SELECT MIN(id) FROM taxon)")
    conn.commit()
    conn.close()
    with pytest.raises(BackupError) as refused:
        check(backup)
    assert "species lists kept with this backup are damaged" in refused.value.user_message

    species.unlink()
    with pytest.raises(BackupError) as refused:
        check(backup)
    assert "aren't in the backup folder" in refused.value.user_message
    with pytest.raises(BackupError):
        ctx.backup.request_restore(backup)
    ctx.close()
    assert latest_backup(paths) is None  # never offered at start-up either


def test_a_backup_that_doesnt_fit_its_species_lists_changes_nothing(ctx, paths):
    add(ctx)
    ctx.backup.backup_now("manual")
    backup = ctx.backup.snapshots()[0]
    ctx.backup.request_restore(backup)
    ctx.close()
    conn = sqlite3.connect(backup)  # a backup that no longer matches (as if edited)
    conn.execute("ALTER TABLE place ADD COLUMN extra TEXT")
    conn.commit()
    conn.close()
    before = rows(paths.database)
    outcome = apply_pending_restore(paths)
    assert not outcome.ok and "doesn't match" in outcome.message
    assert rows(paths.database) == before
    assert not list(paths.root.glob("*.restoring*"))  # nothing half-made left behind


def test_whole_backups_from_before_still_restore(ctx, paths, tmp_path):
    add(ctx)
    old = ctx.backup.folder() / "snapshots" / "2026-11-30_101500_auto.db"
    old.parent.mkdir(parents=True, exist_ok=True)
    whole_copy(ctx, old)  # as Thicket made them before 1.14.0
    add(ctx, "Vulpes vulpes")
    ctx.backup.backup_now("manual")
    assert [p.suffix for p in ctx.backup.snapshots()] == [".backup", ".db"]
    then = whole_copy(ctx, tmp_path / "then.db")

    ctx.backup.request_restore(old)
    ctx.close()
    assert apply_pending_restore(paths).ok
    restored = rows(paths.database)
    assert len(restored["sighting"]) == 1 and restored != rows(then)


def test_a_data_file_that_cant_be_split_is_backed_up_whole(ctx, monkeypatch):
    monkeypatch.setattr(backup_parts, "fingerprint", lambda path: None)
    add(ctx)
    result = ctx.backup.backup_now("manual")
    assert result.ok and result.snapshot.endswith(".db")
    assert not (ctx.backup.folder() / "species").exists()
    check(ctx.backup.snapshots()[0])


def test_a_sighting_of_a_missing_species_fails_the_backup(ctx, paths):
    add(ctx)
    conn = sqlite3.connect(paths.database)  # (this connection doesn't enforce the links)
    conn.execute("UPDATE sighting SET taxon_id = 999999")
    conn.commit()
    conn.close()
    with pytest.raises(BackupError) as failed:
        ctx.backup.backup_now("manual")
    assert "discarded" in failed.value.user_message
    root = ctx.backup.folder()
    assert list((root / "snapshots").iterdir()) == [] and not (root / "species").exists()
    assert list(ctx.paths.backup_work.iterdir()) == []
