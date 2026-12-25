"""A layout that places widgets left to right and wraps onto new lines (like words).

Adapted from Qt's "Flow Layout" example. Used for chips and rows of buttons, so they
never push a narrow panel wider than it is, or get squeezed until they can't be read.
"""

from __future__ import annotations

from PySide6.QtCore import QMargins, QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QLayoutItem, QSizePolicy, QWidget


class FlowLayout(QLayout):
    def __init__(self, parent: QWidget | None = None, spacing: int = 6) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._spacing = spacing
        self._right_from: int | None = None
        self.setContentsMargins(QMargins(0, 0, 0, 0))

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def add_right(self, widget: QWidget) -> None:
        """Add a widget that sits at the right-hand edge, as long as everything fits on one
        line. (On two lines or more it follows the others.)"""
        if self._right_from is None:
            self._right_from = len(self._items)
        self.addWidget(widget)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._arrange(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._arrange(rect, apply=True)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _arrange(self, rect: QRect, apply: bool) -> int:
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        lines: list[list[tuple[bool, QLayoutItem, QSize]]] = []
        x = 0
        for index, item in enumerate(self._items):
            if item.isEmpty():
                continue  # a hidden widget takes no room
            size = item.sizeHint()
            size.setWidth(min(size.width(), max(area.width(), 0)))
            if not lines or x + size.width() > area.width():
                lines.append([])
                x = 0
            right = self._right_from is not None and index >= self._right_from
            lines[-1].append((right, item, size))
            x += size.width() + self._spacing
        spare = area.width() - (x - self._spacing) if len(lines) == 1 else 0
        if not lines:
            return m.top() + m.bottom()
        y = area.y()
        for line in lines:
            height = max(size.height() for _, _, size in line)
            x = area.x()
            for right, item, size in line:
                if right:  # the first one moves over to the right, and the rest follow it
                    x, spare = x + spare, 0
                if apply:
                    middle = (height - size.height()) // 2
                    item.setGeometry(QRect(QPoint(x, y + middle), size))
                x += size.width() + self._spacing
            y += height + self._spacing
        return y - self._spacing - rect.y() + m.bottom()


def flow_box(spacing: int = 6) -> tuple[QWidget, FlowLayout]:
    box = QWidget()
    layout = FlowLayout(box, spacing)
    policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
    policy.setHeightForWidth(True)
    box.setSizePolicy(policy)
    return box, layout
