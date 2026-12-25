"""Being told of new versions: Settings, the dashboard and the welcome window (docs/42)."""

from dataclasses import replace

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QScrollArea

from helpers import MINI_CATALOGUE, TODAY, taxon_id
from wildlife import app
from wildlife.data.repositories import taxa as taxa_repo
from wildlife.domain.errors import OnlineServiceError
from wildlife.domain.models import SightingDraft
from wildlife.services import updates
from wildlife.ui.components.rows import RowButton
from wildlife.ui.dialogs import FirstRunDialog

ROBIN = "Erithacus rubecula"
SHA = "0" * 64


@pytest.fixture
def net(ctx, monkeypatch):
    """GitHub says 1.21.0 is the newest; this is 1.20.1. Set `reply` for another answer."""

    class Net(list):
        reply = f"{SHA}  Thicket-Setup-1.21.0.exe\n".encode()

    net = Net()

    def fetch(url):
        net.append(url)
        if isinstance(net.reply, Exception):
            raise net.reply
        return net.reply

    monkeypatch.setattr(updates, "__version__", "1.20.1")
    ctx.updates._fetch = fetch
    return net


@pytest.fixture
def opened(monkeypatch):
    """The addresses given to the browser."""
    urls = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: urls.append(url.toString()))
    return urls


def settle():
    for _ in range(4):
        QApplication.processEvents()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)


def tell_box(window) -> QCheckBox:
    return next(b for b in window.settings_page.findChildren(QCheckBox) if b.text() == "Tell me")


def notices(window) -> list[RowButton]:
    settle()
    return [
        r
        for r in window.dashboard.findChildren(RowButton)
        if any("is available" in label.text() for label in r.findChildren(QLabel))
    ]


def test_told_on_the_dashboard(window, net, opened, qtbot):
    window.ctx.sightings.save(SightingDraft(taxon_id(window.ctx, ROBIN), TODAY))
    window.go("dashboard")
    window.check_for_update()
    settle()
    assert net == [] and not notices(window)  # not asked for yet
    window.go("settings")
    settle()
    tell_box(window).click()
    qtbot.waitUntil(lambda: window.ctx.updates.notice() == "1.21.0")
    window.go("dashboard")
    qtbot.waitUntil(lambda: len(notices(window)) == 1)
    row = notices(window)[0]
    qtbot.keyClick(row, Qt.Key.Key_Return)
    assert opened == ["https://nevermore1983.github.io/Thicket/changelog.html#v1-21-0"]
    window.ctx.settings.update(tell_of_updates=False)
    qtbot.waitUntil(lambda: not notices(window))
    assert len(net) == 1


def test_an_open_dashboard_shows_it_when_the_answer_comes(window, net, qtbot):
    window.ctx.sightings.save(SightingDraft(taxon_id(window.ctx, ROBIN), TODAY))
    window.go("dashboard")
    settle()
    window.ctx.settings.update(tell_of_updates=True)
    qtbot.waitUntil(lambda: len(notices(window)) == 1)


def test_starting_thicket_checks(window, net, monkeypatch, qtbot):
    ctx = window.ctx
    monkeypatch.setattr(ctx.catalogue, "needs_install", lambda: False)
    monkeypatch.setattr(ctx.backup, "is_due", lambda: False)
    app._start_jobs(ctx, window.theme, window)
    qtbot.wait(100)
    assert net == []  # off until you turn it on
    # as if it had been turned on before (turning it on now would check straight away)
    ctx.settings._current = replace(ctx.settings.current, tell_of_updates=True)
    app._start_jobs(ctx, window.theme, window)
    qtbot.waitUntil(lambda: len(net) == 1)


def test_a_window_left_open_checks_after_midnight(window, net, qtbot):
    window.ctx.settings.update(tell_of_updates=True)
    qtbot.waitUntil(lambda: window.ctx.updates.checked_today())
    window.ctx.set_today(TODAY.replace(day=TODAY.day + 1))
    window._new_day()
    qtbot.waitUntil(lambda: len(net) == 2)


def test_check_now(window, net, opened, qtbot):
    page = window.settings_page
    window.go("settings")
    settle()
    assert page._update_status.isHidden() and page._whats_new.isHidden()

    def check() -> str:
        page._check_now.click()
        assert not page._check_now.isEnabled()  # one at a time
        qtbot.waitUntil(lambda: page._check_now.isEnabled() and page._check_now.isVisible())
        return page._update_status.text()

    net.reply = f"{SHA}  Thicket-Setup-1.20.1.exe\n".encode()
    assert "you have the latest version" in check() and page._whats_new.isHidden()
    net.reply = OnlineServiceError("Couldn't connect. Check your internet connection.")
    assert check() == "Couldn't check. Couldn't connect. Check your internet connection."
    net.reply = f"{SHA}  Thicket-Setup-1.21.0.exe\n".encode()
    assert check().startswith("Thicket 1.21.0 is available.")
    page._whats_new.click()
    assert opened == ["https://nevermore1983.github.io/Thicket/changelog.html#v1-21-0"]
    window.ctx.sightings.save(SightingDraft(taxon_id(window.ctx, ROBIN), TODAY))
    window.go("dashboard")
    assert not notices(window)  # checking once doesn't turn the notice on
    assert not window.ctx.settings.current.tell_of_updates


def test_both_wait_for_online_features(window, net):
    window.ctx.settings.update(tell_of_updates=True, allow_online=False)
    window.go("settings")
    settle()
    assert not tell_box(window).isEnabled()
    assert not window.settings_page._check_now.isEnabled()
    assert any(
        "allow online features first" in label.text()
        for label in window.settings_page.findChildren(QLabel)
    )
    assert net == []


def test_the_welcome_offers_it_unticked(ctx, net, theme, monkeypatch, qtbot):
    def quick_uk_list(report=lambda s, f: None):
        with ctx.db.transaction() as conn:
            return taxa_repo.install_catalogue(conn, MINI_CATALOGUE, version="test")

    monkeypatch.setattr(ctx.catalogue, "install", quick_uk_list)
    for tick in (False, True):
        dialog = FirstRunDialog(ctx, theme)
        qtbot.addWidget(dialog)
        while dialog.pages.currentIndex() < dialog.pages.count() - 1:
            qtbot.waitUntil(dialog.next_btn.isEnabled)
            dialog._next()
        qtbot.waitUntil(dialog.next_btn.isEnabled)
        assert not dialog.tell.isChecked()
        dialog.tell.setChecked(tick)
        dialog._next()
        assert dialog.result() == FirstRunDialog.DialogCode.Accepted
        assert ctx.settings.current.tell_of_updates == tick
    assert net == []  # the window checks, once the start-up jobs are done
    assert FirstRunDialog(ctx, theme, updating=True).tell is None


@pytest.fixture
def theme():
    from wildlife.config.settings import Theme
    from wildlife.ui.theme.manager import ThemeManager

    return ThemeManager(QApplication.instance(), Theme.LIGHT)


def test_long_dates_fit_the_species_panel(window):
    """Two wide dates side by side hid the panel's right-hand margin."""
    from datetime import date

    ctx = window.ctx
    ctx.set_today(date(2026, 10, 11))
    for day in (date(2020, 8, 26), date(2026, 8, 26)):
        ctx.sightings.save(SightingDraft(taxon_id(ctx, ROBIN), day))
    window.open_species(taxon_id(ctx, ROBIN))
    settle()
    for area in window.panel.findChildren(QScrollArea):
        if area.isVisible():
            assert area.widget().minimumSizeHint().width() <= area.viewport().width()
