"""Windows Thicket opens and waits on are freed once closed (docs/35-tidy-up-plan.md,
section 2). Before 1.16.1, Add a region, Add photos to a sighting and the pop-up menus
stayed in memory, hidden, until Thicket closed: each opening left one more behind.

Each test opens a window as Thicket does, closes it as you would, then counts the
windows left. The internet is pretend, and slow on purpose where it matters."""

import time
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QMenu

from helpers import US_PACK, serve_packs
from wildlife import app
from wildlife.services.species_packs import PackError


def windows() -> list[str]:
    """The dialogs and menus that exist now, once Qt has freed what it's been asked to."""
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    return sorted(
        type(w).__name__ for w in QApplication.allWidgets() if isinstance(w, QDialog | QMenu)
    )


@contextmanager
def closing(before_closing=lambda window: None):
    """Close the window or menu opened inside this block, as soon as it's on screen. A menu
    can close by itself first (on a busy PC, when another window comes forward). So this
    stops looking at the end of the block: it once went on to close a later test's window."""
    looking = True

    def close() -> None:
        if not looking:
            return
        window = QApplication.activePopupWidget() or QApplication.activeModalWidget()
        if window is None:
            QTimer.singleShot(20, close)
            return
        before_closing(window)
        if isinstance(window, QMenu):
            window.close()
        else:
            window.reject()

    QTimer.singleShot(50, close)
    try:
        yield
    finally:
        looking = False


def photo() -> SimpleNamespace:
    return SimpleNamespace(id=1, taken_at="2026-10-01 10:00:00")


OPENERS = {
    "Add a region": lambda w: w.settings_page._add_pack(),
    "Recycle bin": lambda w: w.settings_page._open_bin(),
    "Your own species": lambda w: w.settings_page._own_species(),
    "Add photos to a sighting": lambda w: w.photos_page._add_to_existing(),
    "Fix the time": lambda w: w.photos_page._fix_time(),
    "Import photos menu": lambda w: w.photos_page._import_menu(),
    "Saved filters menu": lambda w: w.sightings_page.filter_bar._saved_menu(w),
    "Category menu": lambda w: w.sightings_page.filter_bar._category_menu(w),
    "Date menu": lambda w: w.sightings_page.filter_bar._date_menu(w),
    "Place menu": lambda w: w.sightings_page.filter_bar._place_menu(w),
    "Choose dates": lambda w: w.sightings_page.filter_bar._custom_dates(),
    "Change species": lambda w: w.sightings_page._change_species(),
    "Map's right-click menu": lambda w: w.map_page._context_menu(51.5, -0.1, 12),
    "Statistics period": lambda w: w.statistics_page._ask_dates(),
}


@pytest.mark.parametrize("name", OPENERS)
def test_a_closed_window_is_freed(window, qtbot, monkeypatch, name):
    serve_packs(window.ctx, [("us-ca", "California", US_PACK)])
    monkeypatch.setattr(window.photos_page, "selected_inbox_photos", lambda: [photo()])
    monkeypatch.setattr(window.sightings_page, "selected", lambda: [])
    before = windows()
    for _ in range(2):  # each opening used to leave one more behind
        with closing():
            OPENERS[name](window)
        qtbot.wait(100)  # Add a region's list arrives, if it's going to
    assert windows() == before


def slow_list(monkeypatch, ctx, fails: bool) -> None:
    """The list of regions arrives (or fails) half a second after it's asked for."""

    def offered(refresh: bool = False):
        time.sleep(0.5)
        if fails:
            raise PackError("No internet connection.")
        return []

    monkeypatch.setattr(ctx.species_packs, "offered", offered)


@pytest.mark.parametrize("fails", [False, True], ids=["arrives", "fails"])
def test_add_a_region_closed_before_its_list_arrives(window, qtbot, monkeypatch, fails):
    """The list (or the problem getting it) arrives after the window has gone: it's
    dropped, not given to a window that no longer exists (which would be an error)."""
    slow_list(monkeypatch, window.ctx, fails)
    before = windows()
    with closing():
        window.settings_page._add_pack()
    qtbot.wait(800)  # the answer arrives
    assert windows() == before


def test_the_welcome_closed_before_its_list_arrives(window, qtbot, monkeypatch):
    """The first-run welcome fetches regions when you choose "Somewhere else"."""
    from wildlife.config import windows_region

    ctx = window.ctx
    slow_list(monkeypatch, ctx, fails=False)
    monkeypatch.setattr(ctx.catalogue, "needs_install", lambda: True)
    monkeypatch.setattr(ctx.catalogue, "installed_version", lambda: None)  # a first start
    monkeypatch.setattr(ctx.backup, "is_due", lambda: False)
    monkeypatch.setattr(windows_region, "windows_country", lambda: None)

    def somewhere_else(welcome) -> None:
        while welcome.pages.currentIndex() != welcome.region_index:
            welcome._next()
        welcome.elsewhere.setChecked(True)  # asks for the list

    before = windows()
    with closing(somewhere_else):
        app._start_jobs(ctx, window.theme, window)
    qtbot.wait(800)
    assert windows() == before
