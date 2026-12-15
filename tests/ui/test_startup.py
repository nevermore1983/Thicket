"""Starting Thicket when its data can't be opened (app.open_data and its dialog).

The real dialog is built; only the click is pretended (QMessageBox.exec is replaced by
picking one of its buttons), so the text, the buttons and what they do are all tested."""

from datetime import UTC, date, datetime

import pytest
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox

from helpers import taxon_id
from wildlife import app
from wildlife.context import DAMAGED
from wildlife.data import snapshot
from wildlife.domain.errors import DatabaseError
from wildlife.domain.filters import SightingFilter
from wildlife.domain.models import SightingDraft
from wildlife.services.backup import SlimResult


def damage(paths) -> None:
    paths.database.write_bytes(b"not a database" * 600)
    for side in ("-wal", "-shm"):
        paths.database.with_name(paths.database.name + side).unlink(missing_ok=True)


@pytest.fixture
def answer(monkeypatch, qtbot):  # qtbot: the dialog needs a running Qt application
    """Pretend you click the button with this text; records what the dialog said."""
    seen: dict = {}

    def use(button_text: str):
        def fake_exec(box: QMessageBox) -> int:
            seen["text"], seen["info"] = box.text(), box.informativeText()
            seen["buttons"] = [b.text() for b in box.buttons()]
            seen["clicked"] = next(b for b in box.buttons() if b.text() == button_text)
            return 0

        monkeypatch.setattr(QMessageBox, "exec", fake_exec)
        monkeypatch.setattr(QMessageBox, "clickedButton", lambda box: seen["clicked"])
        return seen

    opened: list = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url))
    use.opened_folder = opened
    return use


def test_healthy_data_just_opens(ctx, paths, answer):
    ctx.close()
    seen = answer("Close")
    opened = app.open_data(paths)
    assert opened is not None and opened[1] is None  # no restore was due
    opened[0].close()
    assert seen == {}  # no dialog


def test_damaged_data_offers_the_latest_backup_and_opens_it(ctx, paths, answer):
    ctx.sightings.save(SightingDraft(taxon_id(ctx, "Erithacus rubecula"), date(2026, 5, 3)))
    ctx.backup.backup_now("manual")
    ctx.close()
    damage(paths)
    seen = answer("Restore latest backup")
    opened = app.open_data(paths)
    assert "Restore latest backup" in seen["buttons"]
    assert "1 sightings" in seen["info"] and "safety copy" in seen["info"]
    assert opened is not None
    restored_ctx, outcome = opened
    try:
        assert outcome.ok
        assert restored_ctx.sightings.totals(SightingFilter())[0] == 1
    finally:
        restored_ctx.close()


def test_damaged_data_is_not_opened_if_you_close_the_message(ctx, paths, answer):
    ctx.backup.backup_now("manual")
    ctx.close()
    damage(paths)
    answer("Close")
    assert app.open_data(paths) is None


def test_with_no_backup_it_offers_the_data_folder(ctx, paths, answer):
    ctx.close()
    damage(paths)
    seen = answer("Open data folder")
    assert app.open_data(paths) is None
    assert "Restore latest backup" not in seen["buttons"]
    assert str(paths.root) in seen["info"]
    assert len(answer.opened_folder) == 1  # opened in Explorer


# ---- the check of the whole data file, once the window is showing ----------------------
def test_start_up_jobs_wait_for_the_data_file_check(window, monkeypatch, qtbot):
    """The window doesn't wait for the check; the jobs that change the file do."""
    ran = []
    monkeypatch.setattr(app, "_start_jobs", lambda ctx, theme, win: ran.append(ctx))
    app._after_start(window.ctx, window.theme, window)
    assert ran == []  # not yet: the check is running in the background
    qtbot.waitUntil(lambda: ran == [window.ctx])


def test_a_damaged_file_found_after_opening_offers_a_backup_and_changes_nothing(
    window, monkeypatch, qtbot, answer
):
    def damaged() -> None:
        raise DatabaseError(DAMAGED, detail="quick_check: page 7 is damaged")

    ran, restoring = [], []
    monkeypatch.setattr(app, "_start_jobs", lambda *args: ran.append(args))
    monkeypatch.setattr(window.ctx, "check_data_file", damaged)
    monkeypatch.setattr(window, "restore_backup", lambda: restoring.append(True))
    seen = answer("Restore a backup…")
    app._after_start(window.ctx, window.theme, window)
    qtbot.waitUntil(lambda: restoring == [True])  # the list of backups to choose from
    assert seen["text"] == DAMAGED and "Close" in seen["buttons"]
    assert "safety copy" in seen["info"]
    assert ran == []  # no backup of a damaged file, and nothing emptied from the bins


def test_start_up_jobs_remove_old_safety_copies(window, monkeypatch):
    ctx = window.ctx
    monkeypatch.setattr(ctx.catalogue, "needs_install", lambda: False)
    monkeypatch.setattr(ctx.backup, "is_due", lambda: False)
    folder = ctx.paths.internal_backups
    old = folder / "2025-01-01_090000_before-upgrade-v8-to-v9.db"
    old.write_bytes(b"x")
    for n in range(3):  # three newer ones
        (folder / f"{datetime.now(UTC):%Y-%m-%d}_09000{n}_before-restore.db").write_bytes(b"x")
    app._start_jobs(ctx, window.theme, window)
    assert not old.exists()
    assert len(list(folder.glob("*.db"))) == 3


def test_start_up_gives_back_names_an_update_took_before_1_16_1(window, monkeypatch):
    """docs/35-tidy-up-plan.md, section 1: a species a pack update had left out lost all
    its names, so it couldn't be found. The first start of 1.16.1 gives them back."""
    ctx = window.ctx
    monkeypatch.setattr(ctx.catalogue, "needs_install", lambda: False)
    monkeypatch.setattr(ctx.backup, "is_due", lambda: False)
    with ctx.db.transaction() as conn:
        conn.execute("DELETE FROM taxon_name WHERE taxon_id = ?", (taxon_id(ctx, "Alcedo atthis"),))
    assert not ctx.catalogue.search("Kingfisher")
    app._start_jobs(ctx, window.theme, window)
    assert ctx.catalogue.search("Kingfisher")[0].taxon.scientific_name == "Alcedo atthis"


def test_start_up_slims_backups_made_before_1_14(window, monkeypatch, qtbot):
    ctx = window.ctx
    monkeypatch.setattr(ctx.catalogue, "needs_install", lambda: False)
    monkeypatch.setattr(ctx.backup, "is_due", lambda: False)
    folder = ctx.backup.folder() / "snapshots"
    folder.mkdir(parents=True)
    for month in ("09", "10", "11"):  # whole backups, as made before 1.14.0
        with ctx.db.connection() as conn:
            snapshot.take_snapshot(conn, folder / f"2026-{month}-01_090000_manual.db")
    app._start_jobs(ctx, window.theme, window)
    qtbot.waitUntil(lambda: [p.suffix for p in ctx.backup.snapshots()].count(".db") == 1)
    assert sorted(p.suffix for p in ctx.backup.snapshots()) == [".backup", ".backup", ".db"]


def test_the_space_slimming_frees_is_shown(window, monkeypatch, qtbot):
    freed = SlimResult(slimmed=18, freed=6_100_000_000)
    monkeypatch.setattr(window.ctx.backup, "slim_old_backups", lambda: freed)
    window.slim_old_backups()
    message = "Made 18 older backups smaller · 6.1 GB freed"
    qtbot.waitUntil(lambda: message in window.toasts.messages())


def test_closing_thicket_stops_slimming(window, monkeypatch):
    stopped = []
    monkeypatch.setattr(window.ctx.backup, "stop_slimming", lambda: stopped.append(True))
    monkeypatch.setattr(window.ctx.backup, "needed_on_exit", lambda: False)
    window.close()
    assert stopped == [True]


def test_the_smoke_test_passes_on_pythons_own_openssl():
    app._smoke_ssl()


def test_the_smoke_test_stops_a_build_with_another_openssl(monkeypatch):
    import ssl

    monkeypatch.setattr(ssl, "OPENSSL_VERSION_INFO", (3, 5, 0, 6, 0))  # Git's, in Python's place
    with pytest.raises(RuntimeError, match="was built for OpenSSL"):
        app._smoke_ssl()


def test_the_smoke_test_reads_the_world_maps_tiles():
    app._smoke_world_map()


def test_the_smoke_test_stops_a_build_without_the_world_maps_tiles(monkeypatch, tmp_path):
    from wildlife.ui.web import scheme

    monkeypatch.setattr(scheme, "ASSETS", tmp_path)  # the map page's files, but no tiles
    with pytest.raises(RuntimeError, match="tiles weren't bundled"):
        app._smoke_world_map()
