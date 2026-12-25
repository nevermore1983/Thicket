"""Dialogs: first-run welcome (installs the species list) and the search popup."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from wildlife.context import AppContext
from wildlife.domain.dates import DateQuery, parse_date_query
from wildlife.domain.filters import SightingFilter
from wildlife.domain.regions import regions_of_country
from wildlife.ui.components.visuals import fmt_date, plural, swatch
from wildlife.ui.regions import RegionPicker, problem_text
from wildlife.ui.theme.icons import pixmap
from wildlife.ui.theme.manager import ThemeManager
from wildlife.ui.workers import run_in_background

# The welcome's note when Windows' country has several packs (docs/27 section 4)
SEVERAL_PACKS = {
    "US": "Windows is set to the United States: choose your state below.",
    "CA": "Windows is set to Canada: choose your province or territory below.",
    "AU": "Windows is set to Australia: choose your state or territory below.",
    "RU": "Windows is set to Russia: choose European Russia, or all of Russia, below.",
}


class FirstRunDialog(QDialog):
    """Welcome → your name → installing the species list → backups → done."""

    def __init__(
        self,
        ctx: AppContext,
        theme: ThemeManager,
        updating: bool = False,
        country: str | None = None,
    ) -> None:
        """`country`: Windows' country setting ('KE'), for the region page's suggestion
        (the app reads it; tests make one up)."""
        super().__init__()
        self.ctx, self.theme, self.country = ctx, theme, country
        self._suggestion = ""  # what the region page says about Windows' country
        self._suggested = None  # the pack that suggestion chose, if it chose one
        self._picker_note = ""  # what the region search last said
        self._loading = False  # the list of regions is on its way
        self.setWindowTitle("Welcome to Thicket" if not updating else "Updating the species list")
        self.setMinimumWidth(520)
        self.setModal(True)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 18)
        v.setSpacing(14)
        self.pages = QStackedWidget()
        v.addWidget(self.pages)
        foot = QHBoxLayout()
        self.step_label = QLabel()
        self.step_label.setProperty("role", "caption")
        foot.addWidget(self.step_label, 1)
        self.next_btn = QPushButton("Continue")
        self.next_btn.setProperty("variant", "primary")
        self.next_btn.clicked.connect(self._next)
        foot.addWidget(self.next_btn)
        v.addLayout(foot)
        self._installed = False
        self.region_index = -1
        self._states_asked = False

        if not updating:
            self.pages.addWidget(
                self._page(
                    "Welcome to Thicket",
                    "Thicket keeps your sightings on this PC. It works without internet, and you can export "
                    f"everything at any time.<br><br><span style='color:{theme.tokens.text_3}'>Your data folder: "
                    f"{ctx.paths.root}</span>",
                )
            )
            name_page = self._page(
                "What's your name?",
                "Optional. It's added to exports as the recorder, the way biological records "
                "are credited. You can change it later in Settings.",
            )
            self.name = QLineEdit(ctx.settings.current.recorder_name)
            self.name.setPlaceholderText("e.g. Sam Recorder")
            name_page.layout().addWidget(self.name)
            self.pages.addWidget(name_page)
            self.region_index = self.pages.addWidget(self._region_page())
        install = self._page(
            "Installing the UK species list",
            "About 106,000 names of UK animals, plants and fungi from the UK Species Inventory "
            "(Natural History Museum). "
            "This takes a few seconds and only happens once.",
        )
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress_text = QLabel("Starting…")
        self.progress_text.setProperty("role", "muted")
        install.layout().addWidget(self.progress)
        install.layout().addWidget(self.progress_text)
        self.install_index = self.pages.addWidget(install)
        self.tell = None
        if not updating:
            last = self._page(
                "Your data is backed up automatically",
                "Thicket makes a verified backup every day and when you close it after changes. For the best "
                "protection, choose a backup folder on another drive (or a cloud-synced folder) in "
                "<b>Settings › Backup</b>.",
            )
            self.tell = QCheckBox("Tell me when there's a new version of Thicket")
            self.tell.setChecked(ctx.settings.current.tell_of_updates)
            how = QLabel(
                "Checks GitHub at most once a day. You can change it later in Settings › "
                "Online features."
            )
            how.setProperty("role", "muted")
            how.setWordWrap(True)
            last.layout().addSpacing(10)
            last.layout().addWidget(self.tell)
            last.layout().addWidget(how)
            self.pages.addWidget(last)
        self._update_step()

    def _page(self, title: str, text: str) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("EmptyStateTitle")
        body = QLabel(text)
        body.setWordWrap(True)
        body.setTextFormat(Qt.TextFormat.RichText)
        body.setProperty("role", "muted")
        v.addWidget(heading)
        v.addWidget(body)
        v.addStretch(1)
        return page

    def _update_step(self) -> None:
        i, n = self.pages.currentIndex(), self.pages.count()
        self.step_label.setText(f"Step {i + 1} of {n}" if n > 1 else "")
        self.next_btn.setText("Finish" if i == n - 1 else "Continue")
        if i == self.install_index and not self._installed:
            self.next_btn.setEnabled(False)
            self._install()

    def _next(self) -> None:
        if hasattr(self, "name") and self.pages.currentWidget() is self.name.parentWidget():
            self.ctx.settings.update(recorder_name=self.name.text().strip())
        on_region_page = self.pages.currentIndex() == self.region_index
        if on_region_page and not self.in_uk.isChecked() and self.chosen_pack() is None:
            self.state_note.setText(
                "Choose your region first: "
                + (
                    "type its name, or pick it from the list."
                    if self.picker.list.count()
                    else "the list is on its way."
                )
            )
            return
        if self.pages.currentIndex() == self.pages.count() - 1:
            if self.tell is not None:
                self.ctx.settings.update(tell_of_updates=self.tell.isChecked())
            self.accept()
            return
        self.pages.setCurrentIndex(self.pages.currentIndex() + 1)
        self._update_step()

    def _install(self) -> None:
        def progress(step: str, fraction: float) -> None:
            self.progress.setValue(int(fraction * 100))
            self.progress_text.setText(step + "…")

        def done(count: int) -> None:
            pack = self.chosen_pack()
            if pack is not None:  # the UK list is in: now the country's or state's pack
                self._install_pack(pack, count)
                return
            self._finished(f"Done: {count:,} names installed.")

        def failed(exc: BaseException) -> None:
            self.progress_text.setText(
                "Couldn't install the species list. Details are in the log; please "
                "restart Thicket to try again."
            )
            self.progress_text.setProperty("role", "error")
            self.next_btn.setText("Close")
            self.next_btn.setEnabled(True)
            self._installed = True

        run_in_background(
            lambda report: self.ctx.catalogue.install(report),
            on_done=done,
            on_error=failed,
            on_progress=progress,
            owner=self,
        )

    def _finished(self, text: str, problem: bool = False) -> None:
        self._installed = True
        self.progress.setValue(100)
        self.progress_text.setText(text)
        if problem:
            self.progress_text.setProperty("role", "error")
            self.progress_text.style().polish(self.progress_text)
        self.next_btn.setEnabled(True)
        if self.pages.currentIndex() == self.pages.count() - 1:
            self.next_btn.setText("Finish")

    # ---- where you record (docs/16-regions-plan.md, docs/27-find-your-region-plan.md) ---
    def _region_page(self) -> QWidget:
        page = self._page(
            "Where do you record?",
            "Thicket's species list and suggestions follow it. You can change it, or add "
            "another region, in Settings › Region.",
        )
        layout = page.layout()
        layout.takeAt(layout.count() - 1)  # the stretch: the choices go above it
        self.in_uk = QRadioButton("United Kingdom")
        self.in_uk.setChecked(True)
        layout.addWidget(self.in_uk)
        self.elsewhere = QRadioButton("Somewhere else: its species from GBIF (downloaded once)")
        layout.addWidget(self.elsewhere)
        self.picker = RegionPicker("it's the first choice above")
        self.picker.list.setMinimumHeight(220)
        self.picker.hide()  # shown under its choice once chosen
        self.picker.noted.connect(self._picker_noted)
        self.picker.changed.connect(self._update_note)  # a region chosen by hand
        self.picker.activated.connect(self._next)  # a double-click goes on, as Continue does
        layout.addWidget(self.picker, 1)
        self.elsewhere.toggled.connect(self._show_picker)
        self.state_note = QLabel()
        self.state_note.setWordWrap(True)
        self.state_note.setProperty("role", "muted")
        layout.addWidget(self.state_note)
        return page

    def _show_picker(self, chosen: bool) -> None:
        self.picker.setVisible(chosen)
        if chosen:
            self.picker.filter.setFocus()
            self._ask_for_states()  # only now: choosing the UK never goes online
        self._update_note()

    def _picker_noted(self, note: str) -> None:
        self._picker_note = note
        self._update_note()

    def _update_note(self) -> None:
        """The line under the choices, about "Somewhere else" only, so it never contradicts
        the UK being chosen (docs/30-code-audit-4.md, A2): the list on its way, what the
        search found, or, until you type or choose another region, Windows' suggestion."""
        if not self.elsewhere.isChecked():
            text = ""
        elif self._loading:
            text = "Getting the list of regions…"
        elif self._picker_note or self.picker.filter.text():
            text = self._picker_note
        elif self._suggested is not None and self.picker.chosen() != self._suggested:
            text = ""  # you chose another region from the list
        else:
            text = self._suggestion
        self.state_note.setText(text)

    def _ask_for_states(self) -> None:
        """Fetch the regions offered, once, when you first choose somewhere else."""
        if self._states_asked:
            return
        self._states_asked = True
        self._loading = True

        def show(packs) -> None:
            self._loading = False
            self.picker.set_packs(packs)
            self._suggest()
            self._update_note()

        def failed(exc: BaseException) -> None:
            self._loading = False
            self.in_uk.setChecked(True)  # nothing to choose from: back to the UK list
            self.elsewhere.setEnabled(False)
            self.state_note.setText(
                f"{problem_text(exc)} You can carry on with the UK list and add a region "
                "later in Settings › Region."
            )

        run_in_background(self.ctx.species_packs.offered, on_done=show, on_error=failed, owner=self)

    def _suggest(self) -> None:
        """Bring Windows' country into view in the list (docs/27 section 4)."""
        regions = regions_of_country(self.country)
        if not regions or self.picker.filter.text():  # nothing to suggest, or already typing
            return
        self._suggested = self.picker.suggest(regions)
        if self._suggested is not None:
            self._suggestion = (
                f"{self._suggested.name} is chosen, as Windows is set to it. "
                "Type to find another region."
            )
        elif len(regions) > 1 and self.picker.list.count():
            self._suggestion = SEVERAL_PACKS.get(self.country.upper(), "")

    def chosen_pack(self):
        """The region chosen on the region page, or None (the UK)."""
        if self.region_index < 0 or self.in_uk.isChecked():
            return None
        return self.picker.chosen()

    def _install_pack(self, pack, uk_count: int) -> None:
        def progress(step: str, fraction: float) -> None:
            self.progress.setValue(int(fraction * 100))
            self.progress_text.setText(step + "…")

        def done(count: int) -> None:
            self.ctx.catalogue.set_region(pack.region)
            self._finished(f"Done: the UK list and {count:,} species for {pack.name}.")

        def failed(exc: BaseException) -> None:
            self._finished(
                f"The UK list is in, but {pack.name} couldn't be added: {problem_text(exc)} "
                "You can add it later in Settings › Region.",
                problem=True,
            )

        run_in_background(
            lambda report: self.ctx.species_packs.install(pack, report),
            on_done=done,
            on_error=failed,
            on_progress=progress,
            owner=self,
        )

    def reject(self) -> None:  # closing early is fine once the list is in
        if self._installed or self.install_index != self.pages.currentIndex():
            super().reject()


class SearchPopup(QFrame):
    """Suggestions under the global search box: a date, species, places, and 'all matching'."""

    chosen = Signal(object)  # SightingFilter
    date_chosen = Signal(object)  # DateQuery: open it in the calendar

    def __init__(self, ctx: AppContext, theme: ThemeManager, edit: QLineEdit) -> None:
        super().__init__(
            edit.window()
        )  # an overlay inside the window, so typing focus stays in the box
        self.hide()
        self.setObjectName("SearchPopup")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ctx, self.theme, self.edit = ctx, theme, edit
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.list = QListWidget()
        self.list.setObjectName("Suggestions")
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.itemClicked.connect(self._choose)
        v.addWidget(self.list)
        self._timer = QTimer(self, singleShot=True, interval=120)
        self._timer.timeout.connect(self._refresh)
        edit.textEdited.connect(lambda _: self._timer.start())
        edit.installEventFilter(self)

    def _add(self, text: str, flt: SightingFilter | DateQuery, icon=None, hint: str = "") -> None:
        item = QListWidgetItem(f"{text}{'   ' + hint if hint else ''}")
        if icon is not None:
            item.setIcon(icon)
        item.setData(Qt.ItemDataRole.UserRole, flt)
        self.list.addItem(item)

    def _refresh(self) -> None:
        text = self.edit.text().strip()
        self.list.clear()
        if not text:
            self.hide()
            return
        t = self.theme.tokens
        when = parse_date_query(text, self.ctx.sightings._today())
        if when is not None:
            self._add(
                f"Open {when.label} in the calendar", when, pixmap("calendar", t.text_2, 16), "date"
            )
        for m in [m for m in self.ctx.catalogue.search(text, 6) if m.uses][:4]:
            hint = plural(m.uses, "sighting")
            if seen := self.ctx.stats.seen_range(m.taxon.id):
                first, last = (fmt_date(d, "medium") for d in seen)
                hint += f" · first {first}" + (f" · last {last}" if last != first else "")
            self._add(
                m.taxon.display_name,
                SightingFilter(taxon_ids=frozenset({m.taxon.id})),
                swatch(self.ctx.catalogue.category(m.taxon.category_id), t, 16),
                hint,
            )
        for place in [p for p in self.ctx.places.all() if text.lower() in p.name.lower()][:3]:
            self._add(
                place.name,
                SightingFilter(place_ids=frozenset({place.id})),
                pixmap("pin", t.text_2, 16),
                "place",
            )
        self._add(
            f"All sightings matching “{text}”",
            SightingFilter(text=text),
            pixmap("search", t.text_2, 16),
            "Enter",
        )
        # Enter picks the date if the text is one, else "all matching"
        self.list.setCurrentRow(0 if when is not None else self.list.count() - 1)
        rows = self.list.count()
        self.list.setFixedHeight(sum(self.list.sizeHintForRow(i) for i in range(rows)) + 8)
        self.setFixedWidth(self.edit.width())
        self.move(self.edit.mapTo(self.parentWidget(), QPoint(0, self.edit.height() + 4)))
        self.adjustSize()
        self.show()
        self.raise_()

    def _choose(self, item: QListWidgetItem | None = None) -> None:
        item = item or self.list.currentItem()
        if item is None:
            return
        self.hide()
        choice = item.data(Qt.ItemDataRole.UserRole)
        (self.date_chosen if isinstance(choice, DateQuery) else self.chosen).emit(choice)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self._timer.isActive():
                    self._timer.stop()
                    self._refresh()
                if self.list.count():
                    self._choose()
                return True
            if self.isVisible() and key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                row = self.list.currentRow() + (1 if key == Qt.Key.Key_Down else -1)
                self.list.setCurrentRow(max(0, min(self.list.count() - 1, row)))
                return True
            if key == Qt.Key.Key_Escape and self.isVisible():
                self.hide()
                return True
        if event.type() == QEvent.Type.FocusOut:
            # `self` as the timer's context: Qt cancels it if the popup is destroyed first
            QTimer.singleShot(150, self, self._hide_unless_hovered)
        return super().eventFilter(obj, event)

    def _hide_unless_hovered(self) -> None:
        if not self.list.underMouse():
            self.hide()
