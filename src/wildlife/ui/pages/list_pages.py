"""Places and My species: simple lists for now (maps and profiles come in later phases)."""

from __future__ import annotations

import html
from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from wildlife.context import AppContext
from wildlife.domain import geo
from wildlife.domain.filters import SightingFilter
from wildlife.domain.names import sort_key
from wildlife.ui.components.common import EmptyState, button
from wildlife.ui.components.tables import NameItem, NumberItem, filling, list_table
from wildlife.ui.components.visuals import fmt_date, plural, swatch
from wildlife.ui.pages.look_for import LookForView
from wildlife.ui.theme.manager import ThemeManager


class _ListPage(QWidget):
    def __init__(
        self,
        title: str,
        subtitle: str,
        actions: list[QWidget],
        table: QTableWidget,
        empty: EmptyState,
    ) -> None:
        super().__init__()
        self.setObjectName("Page")
        table.setAccessibleName(title)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 16)
        v.setSpacing(14)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        t = QLabel(title)
        t.setObjectName("PageTitle")
        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("PageSubtitle")
        self.subtitle.setWordWrap(True)
        titles.addWidget(t)
        titles.addWidget(self.subtitle)
        head.addLayout(titles, 1)
        for a in actions:
            head.addWidget(a)
        v.addLayout(head)
        self.stack = QStackedWidget()
        self.stack.addWidget(table)
        holder = QWidget()
        hv = QVBoxLayout(holder)
        hv.setContentsMargins(0, 0, 0, 0)
        hv.addWidget(empty)
        hv.addStretch(1)
        self.stack.addWidget(holder)
        v.addWidget(self.stack, 1)
        self.footer = QLabel()
        self.footer.setProperty("role", "muted")
        self.footer.setWordWrap(True)
        v.addWidget(self.footer)


class PlacesPage(_ListPage):
    edit_place = Signal(int)
    new_place = Signal()

    def __init__(self, ctx: AppContext, theme: ThemeManager) -> None:
        table = list_table(["Place", "Sightings", "Species", "Last visit", "Grid reference"])
        empty = EmptyState(
            theme,
            "pin",
            "No places yet",
            "Save the spots you visit often, like your garden or a local reserve, to record faster.",
            [button("New place", "primary", "plus", theme, lambda: self.new_place.emit())],
        )
        super().__init__(
            "Places",
            "Spots you visit often. A sighting inside a place's circle is given that place.",
            [button("New place", "primary", "plus", theme, lambda: self.new_place.emit())],
            table,
            empty,
        )
        self.ctx, self.theme, self.table = ctx, theme, table
        table.doubleClicked.connect(
            lambda idx: self.edit_place.emit(
                table.item(idx.row(), 0).data(Qt.ItemDataRole.UserRole)
            )
        )
        self.refresh()

    def refresh(self) -> None:
        places = self.ctx.places.all()
        usage = self.ctx.places.usage()
        with filling(self.table):
            self._fill_places(places, usage)
        for col, width in ((1, 100), (2, 90), (3, 120), (4, 140)):
            self.table.horizontalHeader().resizeSection(col, width)
        self.stack.setCurrentIndex(0 if places else 1)
        self.footer.setText(
            f"{plural(len(places), 'place')} · double-click to edit" if places else ""
        )

    def _fill_places(self, places, usage) -> None:
        self.table.setRowCount(len(places))
        for row, p in enumerate(places):
            sightings, species, last = usage.get(p.id, (0, 0, None))
            # Favourites first, as the places menu lists them
            key = ("0" if p.is_favourite else "1") + sort_key(p.name)
            name = NameItem(("★ " if p.is_favourite else "") + p.name, key)
            name.setData(Qt.ItemDataRole.UserRole, p.id)
            self.table.setItem(row, 0, name)
            self.table.setItem(row, 1, NumberItem(sightings))
            self.table.setItem(row, 2, NumberItem(species))
            last_item = NumberItem(
                date.fromisoformat(last).toordinal() if last else 0,
                fmt_date(date.fromisoformat(last), "medium") if last else "Never",
            )
            last_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 3, last_item)
            self.table.setItem(
                row,
                4,
                QTableWidgetItem(
                    geo.grid_ref_for(p.latitude, p.longitude, 1000)
                    or f"{p.latitude:.3f}, {p.longitude:.3f}"
                ),
            )


# My species' To look for lists (docs/38)
NEVER, THIS_YEAR = "never", "this year"


class SpeciesPage(_ListPage):
    show_sightings = Signal(object)
    open_profile = Signal(int)  # taxon id
    add_requested = Signal()
    add_sighting_of = Signal(int)  # taxon id

    def __init__(self, ctx: AppContext, theme: ThemeManager) -> None:
        table = list_table(["Species", "Category", "Sightings", "First seen", "Last seen"])
        empty = EmptyState(
            theme,
            "leaf",
            "Your species list is empty",
            "Each species you record is added here, with when you first and last saw it.",
            [button("Add sighting", "primary", "plus", theme, lambda: self.add_requested.emit())],
        )
        self.which = QComboBox()
        self.which.setToolTip("Your life list, the list for one year, or species to look for")
        self.which.setAccessibleName("Which list")
        self.which.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        super().__init__(
            "My species",
            "Your life list: every wild species you've identified with certainty.",
            [self.which],
            table,
            empty,
        )
        self.ctx, self.theme, self.table = ctx, theme, table
        self.year: int | None = None
        self.looking = ""  # a To look for list: NEVER or THIS_YEAR
        self.look_for = LookForView(ctx, theme)
        self.look_for.open_profile.connect(self.open_profile)
        self.look_for.add_sighting.connect(self.add_sighting_of)
        self.look_for.changed.connect(lambda: self.footer.setText(self.look_for.summary()))
        self.stack.addWidget(self.look_for)
        self.which.activated.connect(lambda i: self._choose(self.which.itemData(i)))
        table.itemSelectionChanged.connect(self._selected)
        table.doubleClicked.connect(self._open)
        theme.changed.connect(self.refresh)
        self.refresh()

    def _fill_years(self) -> None:
        self.which.blockSignals(True)
        self.which.clear()
        self.which.addItem("Life list", None)
        for year in self.ctx.stats.years_recorded():
            self.which.addItem(f"{year} list", year)
        self.which.insertSeparator(self.which.count())
        self.which.addItem("To look for: never seen", NEVER)
        self.which.addItem("To look for: this year", THIS_YEAR)
        self.which.setCurrentIndex(max(0, self.which.findData(self.looking or self.year)))
        self.which.blockSignals(False)

    def _choose(self, which: int | str | None) -> None:
        """A year's list, one of the To look for lists, or (None) the life list."""
        self.looking = which if which in (NEVER, THIS_YEAR) else ""
        self.year = None if self.looking else which
        self.refresh()

    def _show_look_for(self) -> None:
        code = self.ctx.catalogue.region()
        region = next((p["name"] for p in self.ctx.catalogue.packs() if p["region"] == code), code)
        self.subtitle.setText(
            f"The most recorded species in your region ({region}) that "
            + (
                "aren't on your life list."
                if self.looking == NEVER
                else "you haven't seen this year."
            )
        )
        self.look_for.load(None if self.looking == NEVER else self.ctx.stats.today().year)
        self.stack.setCurrentWidget(self.look_for)
        self.footer.setText(self.look_for.summary())

    def refresh(self) -> None:
        self._fill_years()
        if self.looking:
            self._show_look_for()
            return
        rows = self.ctx.stats.life_list(self.year)
        t = self.theme.tokens
        language = self.ctx.catalogue.names_language()
        self.subtitle.setText(
            "Your life list: every wild species you've identified with certainty."
            if self.year is None
            else f"Species you recorded in {self.year}, with the first and last time that year. "
            "★ marks lifers (new to your life list that year)."
        )
        header = self.table.horizontalHeader()
        for col in (1, 2, 3, 4):  # only as wide as needed, so names keep the room
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        with filling(self.table):
            self.table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                category = self.ctx.catalogue.category(r.category_id)
                label = (r.common_name or r.scientific_name) + ("  ★" if r.is_lifer else "")
                name = NameItem(label, sort_key(r.common_name or r.scientific_name, language))
                name.setIcon(QIcon(swatch(category, t, 18)))
                name.setData(Qt.ItemDataRole.UserRole, r.taxon_id)
                name.setToolTip(
                    html.escape(r.scientific_name) + ("  (lifer)" if r.is_lifer else "")
                )
                self.table.setItem(i, 0, name)
                self.table.setItem(i, 1, QTableWidgetItem(category.name))
                self.table.setItem(i, 2, NumberItem(r.sightings))
                first = NumberItem(r.first_seen.toordinal(), fmt_date(r.first_seen, "medium"))
                last = NumberItem(r.last_seen.toordinal(), fmt_date(r.last_seen, "medium"))
                for item in (first, last):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                    )
                self.table.setItem(i, 3, first)
                self.table.setItem(i, 4, last)
        self.stack.setCurrentIndex(0 if rows else 1)
        where = "on your life list" if self.year is None else f"in {self.year}"
        lifers = sum(r.is_lifer for r in rows)
        self.footer.setText(
            f"{plural(len(rows), 'species', 'species')} {where}"
            + (f", {plural(lifers, 'lifer')}" if lifers else "")
            + " · click for a profile, double-click to see the sightings"
            if rows
            else ""
        )

    def _taxon_at(self, row: int) -> int:
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def _selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if len(rows) == 1:
            self.open_profile.emit(self._taxon_at(rows[0].row()))

    def _open(self, index) -> None:
        flt = SightingFilter(taxon_ids=frozenset({self._taxon_at(index.row())}))
        if self.year is not None:
            flt = flt.with_(date_from=date(self.year, 1, 1), date_to=date(self.year, 12, 31))
        self.show_sightings.emit(flt)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # When the side panel leaves less room, drop Category: the swatch beside each name shows it
        self.table.setColumnHidden(1, self.width() < 760)
