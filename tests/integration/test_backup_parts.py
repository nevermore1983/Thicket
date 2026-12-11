"""Backups in two parts (docs/32-smaller-backups-plan.md): the species lists are kept
once, in the backup folder's `species` folder, and each backup is only your own data."""

import json
import sqlite3
from datetime import UTC, date, datetime, timedelta

import pytest

from helpers import TODAY, jpeg_with_gps, taxon_id
from wildlife.context import AppContext
from wildlife.data import backup_parts, snapshot
from wildlife.data.restore import apply_pending_restore, check, latest_backup, request_restore
from wildlife.domain.errors import BackupError
from wildlife.domain.filters import SightingFilter
from wildlife.domain.models import SightingDraft
from wildlife.services.health import OK, PROBLEM, WARNING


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


def in_parts(ctx, kind="manual"):
    """Back up as your own data and a species copy: the first backup of the month is
    whole, so that one is made first if needed. Returns the new backup."""
    if not any(p.suffix == ".db" for p in ctx.backup.snapshots()):
        ctx.backup.backup_now("auto")
    ctx.backup.backup_now(kind)
    newest = ctx.backup.snapshots()[0]
    assert newest.suffix == ".backup"
    return newest


def species_files(ctx) -> list[str]:
    """The species copies in the backup folder ("<fingerprint>.db", or ".damaged")."""
    folder = ctx.backup.folder() / "species"
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def manifest(path) -> dict:
    return json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))


def change_species_lists_in(copy) -> None:
    """Change a species copy without any sign of damage: only its fingerprint shows it."""
    conn = sqlite3.connect(copy)
    conn.execute("UPDATE taxon SET common_name = 'Changed' WHERE id = (SELECT MIN(id) FROM taxon)")
    conn.commit()
    conn.close()


def last_month() -> str:
    return (datetime.now(UTC).replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def whole_copy(ctx, path):
    """The data file as it is now, for comparing with a restore later."""
    with ctx.db.connection() as conn:
        return snapshot.take_snapshot(conn, path)


def test_a_restore_gives_back_every_row_exactly(ctx, paths, tmp_path, monkeypatch):
    seen = seen_by_backups(monkeypatch, tmp_path)
    gone = add(ctx, "Vulpes vulpes", notes="an old fox earth")
    ctx.backup.backup_now("auto")  # the month's whole backup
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
    assert first.suffix == ".backup" and len(species_files(ctx)) == 1
    then = seen[-1]  # the data file as this backup saw it

    # After the backup: new and removed sightings, a new setting, and new species lists
    add(ctx, notes="a pond skater too")
    ctx.sightings.delete([robin.id])
    ctx.settings.update(theme="light")
    ctx.catalogue.add_species("Erithacus akahige", "Japanese Robin")
    ctx.backup.backup_now("manual")
    assert len(species_files(ctx)) == 2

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
    ctx.backup.backup_now("manual")  # the month's whole backup
    add(ctx, "Vulpes vulpes")
    ctx.backup.backup_now("auto")
    ctx.backup.backup_now("manual")
    root = ctx.backup.folder()
    (species,) = species_files(ctx)
    backups = ctx.backup.snapshots()
    assert [p.suffix for p in backups] == [".backup", ".backup", ".db"]
    assert {backup_parts.species_of(p) for p in backups[:2]} == {species.removesuffix(".db")}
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
    backup = in_parts(ctx)
    species = backup_parts.species_copy_of(backup)
    check(backup)  # sound to begin with

    change_species_lists_in(species)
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
    # At start-up, with a damaged data file, the whole backup is offered instead
    assert latest_backup(paths).path.suffix == ".db"


def test_a_backup_that_doesnt_fit_its_species_lists_changes_nothing(ctx, paths):
    add(ctx)
    backup = in_parts(ctx)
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
    old = ctx.backup.folder() / "snapshots" / f"{datetime.now(UTC):%Y-%m}-01_000000_auto.db"
    old.parent.mkdir(parents=True, exist_ok=True)
    whole_copy(ctx, old)  # as Thicket made them before 1.14.0 (it's this month's whole one)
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
    for kind in ("auto", "manual"):
        result = ctx.backup.backup_now(kind)
        assert result.ok and result.snapshot.endswith(".db")
    assert species_files(ctx) == []
    check(ctx.backup.snapshots()[0])


def test_a_sighting_of_a_missing_species_fails_the_backup(ctx, paths):
    add(ctx)
    ctx.backup.backup_now("auto")  # the month's whole backup
    conn = sqlite3.connect(paths.database)  # (this connection doesn't enforce the links)
    conn.execute("UPDATE sighting SET taxon_id = 999999")
    conn.commit()
    conn.close()
    with pytest.raises(BackupError) as failed:
        ctx.backup.backup_now("manual")
    assert "discarded" in failed.value.user_message
    assert [p.suffix for p in ctx.backup.snapshots()] == [".db"] and species_files(ctx) == []
    assert list(ctx.paths.backup_work.iterdir()) == []


# ---- housekeeping (step 2) ---------------------------------------------------------


def test_the_first_backup_of_each_month_is_whole_and_the_one_before_is_slimmed(ctx, paths):
    add(ctx)
    ctx.backup.backup_now("manual")
    ctx.backup.backup_now("auto")
    first, second = ctx.backup.snapshots()[::-1]
    assert first.suffix == ".db" and manifest(first)["whole"] is True
    assert second.suffix == ".backup" and manifest(second)["whole"] is False
    folder = first.parent
    for f in list(folder.iterdir()):  # as if both were made last month
        f.rename(folder / f"{last_month()}-15{f.name[10:]}")
    add(ctx, "Vulpes vulpes")

    ctx.backup.backup_now("auto")  # this month's first: whole
    newest, *older = ctx.backup.snapshots()
    assert newest.suffix == ".db" and newest.name.startswith(f"{datetime.now(UTC):%Y-%m}")
    # Last month's whole (manual: kept for good) is now your own data and its species copy
    assert sorted(p.suffix for p in older) == [".backup", ".backup"]
    slimmed = folder / f"{last_month()}-15{first.name[10:]}".replace(".db", ".backup")
    (species,) = species_files(ctx)
    assert manifest(slimmed)["whole"] is False
    assert manifest(slimmed)["species"] == backup_parts.species_of(slimmed) == species[:-3]

    ctx.backup.request_restore(slimmed)
    ctx.close()
    assert apply_pending_restore(paths).ok
    assert len(rows(paths.database)["sighting"]) == 1  # as it was then


def test_the_newest_whole_backup_is_always_kept(ctx):
    add(ctx)
    ctx.backup.backup_now("auto")
    for _ in range(3):  # later the same day: pruning keeps only the day's newest
        ctx.backup.backup_now("auto")
    assert [p.suffix for p in ctx.backup.snapshots()] == [".backup", ".db"]


def test_species_copies_no_backup_uses_are_removed(ctx):
    add(ctx)
    in_parts(ctx, "auto")
    (a,) = species_files(ctx)
    ctx.catalogue.add_species("Erithacus akahige", "Japanese Robin")
    ctx.backup.backup_now("auto")  # the day's earlier backup goes, and with it copy a
    (b,) = species_files(ctx)
    assert b != a

    # While a kept backup can't be read, nothing is removed: it might need one of them
    snapshots = ctx.backup.folder() / "snapshots"
    (snapshots / "2026-01-05_120000_manual.backup").write_bytes(b"not a backup" * 100)
    ctx.catalogue.add_species("Turdus celaenops", "Izu Thrush")
    ctx.backup.backup_now("auto")
    assert b in species_files(ctx) and len(species_files(ctx)) == 2


def test_the_health_check_reads_every_species_copy(ctx):
    add(ctx)
    in_parts(ctx)
    findings = ctx.health.check().findings
    assert any(f.level == OK and "species lists kept" in f.title for f in findings)


def test_a_damaged_species_copy_is_set_aside_and_made_again(ctx):
    add(ctx)
    backup = in_parts(ctx)
    (name,) = species_files(ctx)
    change_species_lists_in(ctx.backup.folder() / "species" / name)

    (found_it,) = [f for f in ctx.health.check().findings if "species lists" in f.title]
    assert found_it.level == PROBLEM and found_it.action == "backup_now"
    assert "1 backup" in found_it.title
    assert species_files(ctx) == [name.replace(".db", ".damaged")]
    with pytest.raises(BackupError) as refused:
        check(backup)
    assert "damaged" in refused.value.user_message

    ctx.backup.backup_now("manual")  # makes it again, from the data file
    assert species_files(ctx) == [name]
    check(backup)  # the earlier backup can be restored again


def test_a_damaged_species_copy_of_lists_since_changed_is_reported(ctx):
    add(ctx)
    in_parts(ctx)
    (name,) = species_files(ctx)
    change_species_lists_in(ctx.backup.folder() / "species" / name)
    ctx.catalogue.add_species("Erithacus akahige", "Japanese Robin")

    (found_it,) = [f for f in ctx.health.check().findings if "can't be restored" in f.title]
    assert found_it.level == WARNING and found_it.action is None
    assert found_it.title == "1 older backup can't be restored"
    assert "whole backup of" in found_it.detail


def test_a_species_copy_that_cant_be_read_just_now_is_left_alone(ctx, monkeypatch):
    add(ctx)
    in_parts(ctx)
    before = species_files(ctx)
    monkeypatch.setattr(backup_parts, "condition", lambda copy: backup_parts.UNREADABLE)
    (found_it,) = [f for f in ctx.health.check().findings if "species lists" in f.title]
    assert found_it.level == WARNING and "connected" in found_it.detail
    assert species_files(ctx) == before


def test_a_damaged_data_file_is_restored_from_the_newest_backup_in_parts(ctx, paths):
    add(ctx)
    in_parts(ctx)
    add(ctx, "Vulpes vulpes")
    newest = in_parts(ctx)
    ctx.close()
    paths.database.write_bytes(b"damaged" * 1000)
    found_it = latest_backup(paths)
    assert found_it.path == newest and found_it.sightings == 2
    request_restore(paths, found_it.path)
    assert apply_pending_restore(paths).ok
    assert len(rows(paths.database)["sighting"]) == 2
