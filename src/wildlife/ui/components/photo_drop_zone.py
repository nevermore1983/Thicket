"""'Drop photos here or click to choose': the boxes the sighting editor adds photos and
recordings with."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
)

from wildlife.ui.components.visuals import plural
from wildlife.ui.theme.icons import pixmap
from wildlife.ui.theme.manager import ThemeManager


class DropZone(QFrame):
    """'Drop photos here or click to choose' box (or `noun` "recording")."""

    def __init__(
        self, theme: ThemeManager, on_files, on_click, noun: str = "photo", icon: str = "camera"
    ) -> None:
        super().__init__()
        self._noun, self._icon_name = noun, icon
        self._invitation = f"Drop {noun}s here or click to choose"
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"Add {noun}s")
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme, self._on_files, self._on_click = theme, on_files, on_click
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 12, 14, 12)
        h.setSpacing(10)
        self._icon = QLabel()
        self._text = QLabel(self._invitation)
        self._text.setProperty("role", "muted")
        h.addWidget(self._icon)
        h.addWidget(self._text, 1)
        self._count = 0
        theme.changed.connect(self._paint)
        self._paint()

    def _paint(self) -> None:
        self._icon.setPixmap(pixmap(self._icon_name, self._theme.tokens.text_2, 20))

    def set_count(self, n: int) -> None:
        self._count = n
        self._text.setText(
            f"{plural(n, self._noun)} attached. Drop or click to add more."
            if n
            else self._invitation
        )

    def set_busy(self, busy: bool) -> None:
        self._text.setText(f"Adding {self._noun}s…" if busy else self._text.text())
        if not busy:
            self.set_count(self._count)

    def mousePressEvent(self, event) -> None:
        self._on_click()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self._on_click()
            return
        super().keyPressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setProperty("over", True)
            self.style().polish(self)

    def dragLeaveEvent(self, event) -> None:
        self.setProperty("over", False)
        self.style().polish(self)

    def dropEvent(self, event: QDropEvent) -> None:
        self.setProperty("over", False)
        self.style().polish(self)
        files = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if files:
            self._on_files(files)
