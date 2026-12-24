"""The tables on Places and My species: how they look, how they're filled quickly, and
cells that sort by number or by name."""

from __future__ import annotations

from contextlib import contextmanager

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem


def list_table(headers: list[str]) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(38)
    table.setShowGrid(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    table.horizontalHeader().setHighlightSections(False)
    table.horizontalHeader().setDefaultAlignment(
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    table.setSortingEnabled(True)
    # Qt's default is descending: without this, lists showed Z to A (fixed in Phase 10)
    table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
    return table


@contextmanager
def filling(table: QTableWidget):
    """Fill a table quickly. Sorting, and columns that size to their contents, would
    otherwise redo their work after every single cell: with 1,500 species that took
    over 100 seconds. Both are switched off while filling and run once at the end."""
    header = table.horizontalHeader()
    sized = [
        c
        for c in range(table.columnCount())
        if header.sectionResizeMode(c) == QHeaderView.ResizeMode.ResizeToContents
    ]
    table.setSortingEnabled(False)
    for c in sized:
        header.setSectionResizeMode(c, QHeaderView.ResizeMode.Interactive)
    try:
        yield
    finally:
        for c in sized:
            header.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        table.setSortingEnabled(True)


class NumberItem(QTableWidgetItem):
    """Sorts by number, not text."""

    def __init__(self, value: int, text: str | None = None) -> None:
        super().__init__(text if text is not None else f"{value:,}")
        self.setData(Qt.ItemDataRole.UserRole + 1, value)
        self.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def __lt__(self, other) -> bool:
        return (self.data(Qt.ItemDataRole.UserRole + 1) or 0) < (
            other.data(Qt.ItemDataRole.UserRole + 1) or 0
        )


class NameItem(QTableWidgetItem):
    """Sorts names as the language shown does, without capitals or accents: "Étourneau
    sansonnet" with the E's, not after Z (Qt compares the characters' codes)."""

    def __init__(self, text: str, key: str) -> None:
        super().__init__(text)
        self.setData(Qt.ItemDataRole.UserRole + 1, key)

    def __lt__(self, other) -> bool:
        return (self.data(Qt.ItemDataRole.UserRole + 1) or "") < (
            other.data(Qt.ItemDataRole.UserRole + 1) or ""
        )
