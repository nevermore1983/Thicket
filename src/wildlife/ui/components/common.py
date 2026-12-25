"""Small reusable building blocks: buttons, segmented control, empty state, callout, page."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager

import shiboken6
from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from wildlife.ui.theme.icons import icon, pixmap
from wildlife.ui.theme.manager import ThemeManager


def clear_layout(layout) -> None:
    """Remove and delete everything in a layout.

    Widgets are hidden straight away: deleteLater() only happens once the event
    loop runs, and until then an unplaced widget would still draw (at Qt's
    default 640 x 480 size) on top of whatever replaces it."""
    while layout.count():
        item = layout.takeAt(0)
        if (w := item.widget()) is not None:
            w.hide()
            w.deleteLater()


@contextmanager
def freed_after[W: QWidget](window: W) -> Iterator[W]:
    """A window Thicket opens and waits on (a dialog, a pop-up menu), freed once it's
    done with (docs/35-tidy-up-plan.md, section 2):

        with freed_after(RecycleBinDialog(ctx, self)) as dialog:
            dialog.exec()
            ...read what was chosen...

    Qt keeps a window for as long as its parent lives, and the parent is usually a page,
    kept until Thicket closes, so each opening would leave one more behind. Qt for
    Python frees some sooner, but not a menu, or a window that refers to itself.
    deleteLater() frees it once Qt is back in its event loop, so it can still be read
    inside the `with`. A background job that reports to the window should name it as
    run_in_background's `owner`: an answer arriving after it's freed is then dropped.
    (tests/unit/test_code_hygiene.py checks that every exec() goes through here.)"""
    try:
        yield window
    finally:
        window.deleteLater()


def follow_theme(theme: ThemeManager, widget: QWidget, paint: Callable[[], None]) -> None:
    """Paint `widget` now and again on every theme change, for as long as it exists.

    A plain function connected to a signal stays connected after its widget has been
    deleted (Qt only tidies up methods of the widget itself), and would then paint a
    deleted widget: an error. So the connection ends with the widget."""

    def repaint() -> None:
        if shiboken6.isValid(widget):
            paint()
        else:
            theme.changed.disconnect(repaint)

    paint()
    theme.changed.connect(repaint)


def button(
    text: str,
    variant: str = "secondary",
    icon_name: str | None = None,
    theme: ThemeManager | None = None,
    on_click: Callable[[], None] | None = None,
) -> QPushButton:
    """A themed button. variant: primary | secondary | ghost | link."""
    btn = QPushButton(text)
    btn.setProperty("variant", variant)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon_name and theme:

        def paint() -> None:
            t = theme.tokens
            colour = (
                t.accent_fg if variant == "primary" else t.accent if variant == "link" else t.text_2
            )
            btn.setIcon(icon(icon_name, colour, 16))

        follow_theme(theme, btn, paint)
    if on_click:
        btn.clicked.connect(on_click)
    return btn


class Segmented(QFrame):
    """A row of mutually exclusive options, e.g. System / Light / Dark."""

    changed = Signal(str)

    def __init__(
        self, options: Sequence[tuple[str, str]], current: str, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Segmented")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._buttons: dict[str, QPushButton] = {}
        for key, label in options:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            # never squeeze a label: the layout must find room elsewhere
            btn.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
            self._group.addButton(btn)
            btn.setChecked(key == current)
            self._buttons[key] = btn
            layout.addWidget(btn)
            btn.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            btn.toggled.connect(lambda on: on and self._tab_to_checked())
        self._tab_to_checked()

    def set_current(self, key: str) -> None:
        self._buttons[key].setChecked(True)

    def current(self) -> str | None:
        """The key of the option chosen."""
        return next((k for k, b in self._buttons.items() if b.isChecked()), None)

    def _tab_to_checked(self) -> None:
        """Tab reaches the row through its selected option; the arrow keys move between
        options (like radio buttons)."""
        for b in self._buttons.values():
            b.setFocusPolicy(
                Qt.FocusPolicy.StrongFocus if b.isChecked() else Qt.FocusPolicy.ClickFocus
            )

    def button_for(self, key: str) -> QPushButton:
        return self._buttons[key]


class EmptyState(QFrame):
    """Icon + title + explanation + optional actions. Every empty list gets one."""

    def __init__(
        self,
        theme: ThemeManager,
        icon_name: str,
        title: str,
        text: str,
        actions: Sequence[QPushButton] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("EmptyState")
        self._theme, self._icon_name = theme, icon_name
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 40, 24, 40)
        layout.setSpacing(8)
        self._icon = QLabel()
        self._icon.setObjectName("EmptyStateIcon")
        self._icon.setFixedSize(52, 52)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label = QLabel(title)
        title_label.setObjectName("EmptyStateTitle")
        body = QLabel(text)
        body.setObjectName("EmptyStateText")
        body.setWordWrap(True)
        # A wrapped label centred in a layout gets its height before its width and
        # clips to one line; a fixed width avoids that (the window is >= 1024 px wide).
        body.setFixedWidth(460)
        body.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        body.setMinimumHeight(body.heightForWidth(460))
        for w in (self._icon, title_label, body):
            layout.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
        if actions:
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addStretch()
            for a in actions:
                row.addWidget(a)
            row.addStretch()
            layout.addSpacing(8)
            layout.addLayout(row)
        self._paint()
        theme.changed.connect(self._paint)

    def _paint(self) -> None:
        self._icon.setPixmap(pixmap(self._icon_name, self._theme.tokens.accent_subtle_text, 26))


class Callout(QFrame):
    """A tinted note: tone is info | warning | good."""

    def __init__(self, theme: ThemeManager, icon_name: str, text: str, tone: str = "info") -> None:
        super().__init__()
        self.setObjectName("Callout")
        self.setProperty("tone", tone)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        self._icon = QLabel()
        self._icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._label = QLabel(text)
        self._label.setWordWrap(True)
        self._label.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self._icon)
        layout.addWidget(self._label, 1)

        def paint() -> None:
            t = theme.tokens
            colour = {"warning": t.warning, "good": t.good_text}.get(tone, t.text_2)
            self._icon.setPixmap(pixmap(icon_name, colour, 17))

        follow_theme(theme, self, paint)

    def set_text(self, text: str) -> None:
        self._label.setText(text)


class ElidedLabel(QLabel):
    """One line of text that ends in "…" when it doesn't fit, so long text never makes its
    page wider than the window. The whole text is what screen readers read, and its tooltip
    when it's cut."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self._full = text
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAccessibleName(text)

    def full_text(self) -> str:
        return self._full

    def sizeHint(self) -> QSize:
        width = self.fontMetrics().horizontalAdvance(self._full) + 2
        return QSize(width, super().sizeHint().height())

    def minimumSizeHint(self) -> QSize:
        return QSize(min(120, self.sizeHint().width()), super().minimumSizeHint().height())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:  # a theme can change the font
            self.updateGeometry()
            self._fit()

    def _fit(self) -> None:
        shown = self.fontMetrics().elidedText(
            self._full, Qt.TextElideMode.ElideRight, self.contentsRect().width()
        )
        if shown != self.text():
            self.setText(shown)
        self.setToolTip(self._full if shown != self._full else "")


class PathLabel(QLabel):
    """A file or folder path that fits the room it has: shortened in the middle when it
    must be ("C:\\Users\\…\\Thicket Backups"), so a long path never makes its page wider
    than the window. The whole path is in its tooltip and what screen readers read, and
    right-click → Copy path copies it."""

    SHORTEST = 120  # px: how narrow it may get before the page has to scroll sideways
    WIDEST = 360  # px: the most it asks for, so the text beside it keeps its room

    def __init__(self, path: str) -> None:
        super().__init__(path)
        self._path = path
        self.setToolTip(path)
        self.setAccessibleName(path)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
        copy = QAction("Copy path", self)
        copy.triggered.connect(lambda: QGuiApplication.clipboard().setText(self._path))
        self.addAction(copy)

    def path(self) -> str:
        return self._path

    def sizeHint(self) -> QSize:
        """As wide as the whole path, up to WIDEST."""
        margins = self.contentsMargins()
        width = self.fontMetrics().horizontalAdvance(self._path) + margins.left() + margins.right()
        return QSize(min(width + 2, self.WIDEST), super().sizeHint().height())

    def minimumSizeHint(self) -> QSize:
        return QSize(
            min(self.SHORTEST, self.sizeHint().width()), super().minimumSizeHint().height()
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:  # a theme can change the font
            self.updateGeometry()
            self._fit()

    def _fit(self) -> None:
        shown = self.fontMetrics().elidedText(
            self._path, Qt.TextElideMode.ElideMiddle, self.contentsRect().width()
        )
        if shown != self.text():
            self.setText(shown)


class Page(QWidget):
    """Standard page: a title row (title, subtitle, actions) above scrolling content."""

    def __init__(self, title: str, subtitle: str = "", actions: Sequence[QWidget] = ()) -> None:
        super().__init__()
        self.setObjectName("Page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setObjectName("PageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)
        body = QWidget()
        body.setObjectName("PageBody")
        scroll.setWidget(body)
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(28, 24, 28, 40)
        self.body.setSpacing(16)
        head = QHBoxLayout()
        head.setSpacing(12)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("PageTitle")
        titles.addWidget(title_label)
        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("PageSubtitle")
        self.subtitle.setVisible(bool(subtitle))
        titles.addWidget(self.subtitle)
        head.addLayout(titles, 1)
        for a in actions:
            head.addWidget(a, 0, Qt.AlignmentFlag.AlignBottom)
        self.body.addLayout(head)

    def add(self, widget: QWidget, stretch: int = 0) -> QWidget:
        self.body.addWidget(widget, stretch)
        return widget

    def finish(self) -> None:
        """Push content to the top."""
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        self.body.addWidget(spacer, 1)
