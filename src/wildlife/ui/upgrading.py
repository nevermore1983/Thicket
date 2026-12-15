"""The small window shown while Thicket upgrades its data file for a new version.

The upgrade (a safety copy, then the changes: 20 seconds and more with many species
lists) runs on a background thread, so this window keeps drawing and Windows never calls
Thicket "not responding". It appears only if the upgrade takes more than a moment.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QWidget

log = logging.getLogger(__name__)
SHOW_AFTER_S = 0.5  # a quicker upgrade shows no window at all
CHECK_EVERY_MS = 50


class UpgradingWindow(QWidget):
    """The "Updating your data…" window, with a moving bar: how long it takes isn't known."""

    def __init__(self) -> None:
        # A title bar without a close button: an upgrade can't be stopped halfway
        flags = (
            Qt.WindowType.Dialog | Qt.WindowType.CustomizeWindowHint | Qt.WindowType.WindowTitleHint
        )
        super().__init__(None, flags)
        self._done = False
        self.setWindowTitle("Thicket")
        heading = QLabel("Updating your data…")
        font = heading.font()
        font.setPointSizeF(font.pointSizeF() * 1.3)
        font.setBold(True)
        heading.setFont(font)
        text = QLabel(
            "This version of Thicket keeps your data in a slightly new way. Updating it "
            "happens only once, and can take up to a minute with many species lists."
        )
        text.setWordWrap(True)
        bar = QProgressBar()
        bar.setRange(0, 0)  # moving to and fro
        bar.setTextVisible(False)
        bar.setAccessibleName("Updating your data")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(12)
        layout.addWidget(heading)
        layout.addWidget(text)
        layout.addWidget(bar)
        self.setFixedWidth(440)

    def done(self) -> None:
        """The upgrade has finished (or failed): the window closes."""
        self._done = True
        self.close()
        self.deleteLater()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Alt+F4, or anything else, while upgrading: the upgrade finishes first. (Only
        # until then: Qt won't quit while a window refuses to close.)
        if self._done:
            event.accept()
        else:
            event.ignore()


def run_while_showing(work: Callable[[], int]) -> int:
    """Run `work`, the upgrade, on a background thread; if it takes more than a moment,
    show the window until it's done. Returns what `work` returns, or raises its error
    (AppContext.open's `while_upgrading`)."""
    outcome: dict[str, object] = {}

    def run() -> None:
        try:
            outcome["result"] = work()
        except BaseException as exc:  # raised again below, on this thread
            outcome["error"] = exc

    thread = threading.Thread(target=run, name="upgrade")
    window = UpgradingWindow()
    loop = QEventLoop()
    started = time.monotonic()

    def check() -> None:  # every 50 ms, on this thread
        if not thread.is_alive():
            loop.quit()
        elif not window.isVisible() and time.monotonic() - started >= SHOW_AFTER_S:
            log.info("Upgrading the data file: showing that it is")
            window.show()

    timer = QTimer(interval=CHECK_EVERY_MS)
    timer.timeout.connect(check)
    thread.start()
    timer.start()
    loop.exec()  # windows keep drawing until check() ends it
    timer.stop()
    thread.join()
    window.done()
    if "error" in outcome:
        raise outcome["error"]  # type: ignore[misc]
    return outcome["result"]  # type: ignore[return-value]
