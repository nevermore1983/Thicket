"""The "Updating your data…" window shown while Thicket upgrades its data file
(ui/upgrading.py, docs/34 step 2)."""

import threading
import time

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel

from wildlife.domain.errors import DatabaseError
from wildlife.ui import upgrading
from wildlife.ui.upgrading import UpgradingWindow, run_while_showing


def showing() -> list[UpgradingWindow]:
    return [
        w
        for w in QApplication.topLevelWidgets()
        if isinstance(w, UpgradingWindow) and w.isVisible()
    ]


def test_a_long_upgrade_shows_the_window_and_thicket_keeps_responding(qtbot):
    ran_on = []
    seen = []

    def work() -> int:
        ran_on.append(threading.current_thread())
        time.sleep(1.2)
        return 11

    # Fires only if Thicket's own thread is free to handle things during the upgrade
    QTimer.singleShot(900, lambda: seen.extend(showing()))
    assert run_while_showing(work) == 11
    assert ran_on and ran_on[0] is not threading.main_thread()
    assert len(seen) == 1
    assert "Updating your data…" in [label.text() for label in seen[0].findChildren(QLabel)]
    assert showing() == []  # and gone when it's done


def test_a_quick_upgrade_shows_no_window(qtbot, monkeypatch):
    shown = []
    monkeypatch.setattr(UpgradingWindow, "show", lambda self: shown.append(self))
    assert run_while_showing(lambda: 11) == 11
    assert shown == []


def test_a_failed_upgrade_hands_on_its_error_and_the_window_goes(qtbot, monkeypatch):
    monkeypatch.setattr(upgrading, "SHOW_AFTER_S", 0.0)
    seen = []

    def work() -> int:
        time.sleep(0.3)
        raise DatabaseError("Thicket couldn't upgrade your data.")

    QTimer.singleShot(200, lambda: seen.extend(showing()))
    with pytest.raises(DatabaseError, match="couldn't upgrade"):
        run_while_showing(work)
    assert len(seen) == 1 and showing() == []


def test_the_window_cant_be_closed_halfway(qtbot):
    window = UpgradingWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    window.close()  # as Alt+F4 does
    assert window.isVisible()
    window.done()  # but once the upgrade is done, it closes (or Thicket couldn't quit)
    assert not window.isVisible()
