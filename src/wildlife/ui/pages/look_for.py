"""The To look for list on My species (docs/38-species-to-look-for-plan.md): how many of
the region's most recorded species you've seen, group by group, and the ones you haven't."""

from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QHeaderView,
    QLabel,
    QPushButton,
    QStackedWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from wildlife.context import AppContext
from wildlife.domain.look_for import GROUPS, LookForSpecies
from wildlife.domain.names import sort_key
from wildlife.ui.components.flow_layout import flow_box
from wildlife.ui.components.tables import NameItem, NumberItem, filling, list_table
from wildlife.ui.components.visuals import fmt_date, plural, swatch
from wildlife.ui.theme.manager import ThemeManager

ALL = "all"
ROOMY = 700  # width from which there's room for a button for each group, and a Group column


class LookForView(QWidget):
    open_profile = Signal(int)  # taxon id
    add_sighting = Signal(int)  # taxon id
    changed = Signal()  # another group is shown

    def __init__(self, ctx: AppContext, theme: ThemeManager) -> None:
        super().__init__()
        self.ctx, self.theme = ctx, theme
        self.year: int | None = None  # None: never seen; a year: not seen in it
        self.group = ALL
        self.species: list[LookForSpecies] = []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        self._chip_box, flow = flow_box(6)
        self._one = QButtonGroup(self)  # one group at a time
        self.chips: dict[str, QPushButton] = {}
        for key in (ALL, *GROUPS):
            chip = self.chips[key] = QPushButton()
            chip.setProperty("chip", True)
            chip.setCheckable(True)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _=False, k=key: self.show_group(k))
            self._one.addButton(chip)
            flow.addWidget(chip)
        self.chips[ALL].setText("All groups")
        self.chips[ALL].setChecked(True)
        v.addWidget(self._chip_box)
        self.groups = QComboBox()  # in place of the buttons when the side panel is open
        self.groups.setAccessibleName("Which group")
        self.groups.activated.connect(lambda i: self.show_group(self.groups.itemData(i)))
        self.groups.hide()
        v.addWidget(self.groups)
        self.table = list_table(["Species", "Group", "Most recorded", "Your sightings"])
        self.table.setAccessibleName("Species to look for")
        self.table.horizontalHeaderItem(2).setToolTip(
            "Its place in the group: #1 is the species people record most in your region.\n"
            "Some are recorded a lot because they're surveyed a lot, not because they're "
            "easy to find."
        )
        self.table.sortByColumn(2, Qt.SortOrder.AscendingOrder)  # the most recorded first
        for col in (1, 2, 3):
            self.table.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
            )
        self.table.itemSelectionChanged.connect(self._selected)
        self.table.doubleClicked.connect(lambda i: self.add_sighting.emit(self.taxon_at(i.row())))
        self.nothing = QLabel()
        self.nothing.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.nothing.setWordWrap(True)
        self.nothing.setProperty("role", "muted")
        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)
        self.stack.addWidget(self.nothing)
        v.addWidget(self.stack, 1)

    # ---- what's shown -------------------------------------------------------
    def load(self, year: int | None) -> None:
        """Read the lists again. year None: species you've never seen."""
        self.year = year
        self.species = self.ctx.stats.look_for()
        shown = {s.group for s in self.species}
        for key, chip in self.chips.items():
            chip.setVisible(key in shown or (key == ALL and bool(shown)))
            if key != ALL:
                seen, total = self._seen(key)
                chip.setText(f"{GROUPS[key]}  {seen}/{total}")
                chip.setToolTip(self.progress(key))
                chip.setAccessibleName(self.progress(key))
        if self.group != ALL and self.group not in shown:  # another region
            self.group = ALL
        self.groups.clear()
        for key in (ALL, *GROUPS):
            if key == ALL or key in shown:
                self.groups.addItem(self.chips[key].text(), key)
        self._fill()

    def show_group(self, group: str) -> None:
        self.group = group
        self._fill()
        self.changed.emit()

    def _seen(self, group: str) -> tuple[int, int]:
        """(how many you've seen, how many there are) on a group's list."""
        species = [s for s in self.species if s.group == group]
        return sum(s.seen(self.year) for s in species), len(species)

    def progress(self, group: str) -> str:
        """ "Birds: you've seen 82 of the 100 most recorded" """
        seen, total = self._seen(group)
        when = f" in {self.year}" if self.year else ""
        return f"{GROUPS[group]}: you've seen {seen} of the {total} most recorded{when}"

    def summary(self) -> str:
        """The line under the list."""
        rows = self.table.rowCount()
        text = f"{rows:,} species to look for" if self.group == ALL else self.progress(self.group)
        if not rows:
            return "" if self.group == ALL else text
        return f"{text} · click for a profile, double-click to add a sighting"

    def _fill(self) -> None:
        self.chips[self.group].setChecked(True)
        self.groups.setCurrentIndex(self.groups.findData(self.group))
        rows = [
            s
            for s in self.species
            if not s.seen(self.year) and (self.group == ALL or s.group == self.group)
        ]
        tokens = self.theme.tokens
        language = self.ctx.catalogue.names_language()
        order = list(GROUPS)
        table = self.table
        with filling(table):
            table.setRowCount(0)  # the row selected would be another species now
            table.setRowCount(len(rows))
            for i, s in enumerate(rows):
                name = NameItem(s.name, sort_key(s.name, language))
                name.setIcon(QIcon(swatch(self.ctx.catalogue.category(s.category_id), tokens, 18)))
                name.setData(Qt.ItemDataRole.UserRole, s.taxon_id)
                name.setToolTip(html.escape(s.scientific_name))
                table.setItem(i, 0, name)
                table.setItem(i, 1, QTableWidgetItem(GROUPS[s.group]))
                place = order.index(s.group) * 1000 + s.place  # group by group, fish last
                table.setItem(i, 2, NumberItem(place, f"#{s.place}"))
                last = s.last_seen.toordinal() if s.last_seen else 0
                yours = NumberItem(last, self._your_sightings(s))
                yours.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                table.setItem(i, 3, yours)
        self._fit()
        if not rows:
            self.nothing.setText(self._why_nothing())
        self.stack.setCurrentWidget(table if rows else self.nothing)

    def _your_sightings(self, s: LookForSpecies) -> str:
        if doubt := s.doubt(self.year):
            return f"Recorded, but {doubt}"
        return f"Last seen {fmt_date(s.last_seen, 'medium')}" if s.last_seen else "None yet"

    def _why_nothing(self) -> str:
        if not self.species:
            return "There's no list for your region yet: its species list isn't ready."
        total = len(self.species) if self.group == ALL else self._seen(self.group)[1]
        when = f" in {self.year}" if self.year else ""
        return (
            f"You've seen all {plural(total, 'species', 'species')} on this list{when}. Well done!"
        )

    # ---- using it -----------------------------------------------------------
    def taxon_at(self, row: int) -> int:
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def _selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if len(rows) == 1:
            self.open_profile.emit(self.taxon_at(rows[0].row()))

    def _fit(self) -> None:
        """When the side panel leaves less room: a menu of groups in place of the buttons,
        and no Group column, as the swatch beside each name shows it."""
        roomy = self.width() >= ROOMY
        self._chip_box.setVisible(roomy)
        self.groups.setVisible(not roomy and bool(self.species))
        self.table.setColumnHidden(1, self.group != ALL or not roomy)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()
