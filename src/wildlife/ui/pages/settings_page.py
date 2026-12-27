"""Settings: only options that matter, each explained in a line."""

from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from wildlife import __version__
from wildlife.config.settings import Theme
from wildlife.context import AppContext
from wildlife.domain.errors import OnlineServiceError
from wildlife.domain.filters import SightingFilter
from wildlife.domain.names import language_name, name_languages
from wildlife.feedback import form_url
from wildlife.services.import_history import SOURCE_NAMES
from wildlife.services.stats import uk_records_credit
from wildlife.services.updates import whats_new_url
from wildlife.ui.components.common import (
    Callout,
    Page,
    PathLabel,
    Segmented,
    button,
    freed_after,
)
from wildlife.ui.components.visuals import fmt_date, plural
from wildlife.ui.regions import AddPackDialog, region_name
from wildlife.ui.theme.manager import ThemeManager
from wildlife.ui.workers import run_in_background


def _or_list(codes) -> str:
    """'French', 'French or Dutch', 'French, Dutch or German'."""
    names = [language_name(code) for code in codes]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]


def _row(title: str, explanation: str, control: QWidget) -> QFrame:
    row = QFrame()
    row.setObjectName("SettingsRow")
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 12, 0, 12)
    text = QVBoxLayout()
    text.setSpacing(2)
    name = QLabel(title)
    name.setProperty("role", "rowTitle")
    sub = QLabel(explanation)
    sub.setProperty("role", "muted")
    sub.setWordWrap(True)
    text.addWidget(name)
    text.addWidget(sub)
    layout.addLayout(text, 1)
    layout.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
    # A text box or menu is named after its row ("Your name"), with the explanation read too
    for field in [control, *control.findChildren(QWidget)]:
        if isinstance(field, (QLineEdit, QComboBox)) and not field.accessibleName():
            field.setAccessibleName(title)
            field.setAccessibleDescription(explanation)
    return row


def _section(title: str, rows: list[QWidget]) -> QFrame:
    card = QFrame()
    card.setObjectName("Card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(18, 16, 18, 8)
    layout.setSpacing(0)
    heading = QLabel(title)
    heading.setProperty("role", "sectionTitle")
    layout.addWidget(heading)
    layout.addSpacing(4)
    for i, r in enumerate(rows):
        r.setProperty("first", i == 0)  # no divider directly under the heading
        layout.addWidget(r)
    return card


def _open_form(kind: str) -> None:
    """Report a problem or suggest an idea: GitHub's form, in the browser."""
    QDesktopServices.openUrl(QUrl(form_url(kind)))


def _pair(*widgets: QWidget) -> QWidget:
    holder = QWidget()
    h = QHBoxLayout(holder)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(8)
    for w in widgets:
        h.addWidget(w)
    return holder


class SettingsPage(QWidget):
    backup_requested = Signal()
    import_requested = Signal(str)  # 'inaturalist', 'ebird', 'csv' or 'wildlife'
    export_requested = Signal()
    missing_files_requested = Signal()  # look on iNaturalist for photos and recordings
    health_requested = Signal()
    restore_requested = Signal()
    show_sightings = Signal(object)  # SightingFilter
    shortcuts_requested = Signal()
    toast = Signal(str, object)

    def __init__(self, ctx: AppContext, theme: ThemeManager) -> None:
        super().__init__()
        self.ctx, self.theme = ctx, theme
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._page: Page | None = None
        self.refresh()

    def refresh(self) -> None:
        if self._page is not None:
            scroll = self._page.findChild(QWidget, "PageScroll")
            position = scroll.verticalScrollBar().value() if scroll else 0
            self._layout.removeWidget(self._page)
            self._page.deleteLater()
        else:
            position = 0
        self._page = self._build()
        self._layout.addWidget(self._page)
        scroll = self._page.findChild(QWidget, "PageScroll")
        if scroll:
            scroll.verticalScrollBar().setValue(position)

    def _build(self) -> Page:
        ctx, theme, s = self.ctx, self.theme, self.ctx.settings.current
        page = Page("Settings")

        # general
        name = QLineEdit(s.recorder_name)
        name.setPlaceholderText("e.g. Sam Recorder")
        name.setMinimumWidth(240)
        name.editingFinished.connect(lambda: ctx.settings.update(recorder_name=name.text().strip()))
        page.add(
            _section(
                "General", [_row("Your name", "Added to exports as the recorder. Optional.", name)]
            )
        )
        page.add(_section("Region", self._region_rows()))

        # appearance
        self.theme_choice = Segmented(
            [(Theme.SYSTEM, "System"), (Theme.LIGHT, "Light"), (Theme.DARK, "Dark")], s.theme
        )
        self.theme_choice.changed.connect(self._set_theme)
        page.add(
            _section(
                "Appearance",
                [_row("Theme", "Follow Windows, or always use light or dark.", self.theme_choice)],
            )
        )

        # recording
        remember = QComboBox()
        for label, hours in (("1 hour", 1), ("3 hours", 3), ("12 hours", 12), ("Never", 0)):
            remember.addItem(label, hours)
        remember.setCurrentIndex(max(0, remember.findData(s.remember_place_hours)))
        remember.activated.connect(
            lambda i: ctx.settings.update(remember_place_hours=remember.itemData(i))
        )
        probable = QCheckBox("Count them")
        probable.setChecked(s.count_probable_ids)
        probable.toggled.connect(lambda on: ctx.settings.update(count_probable_ids=on))
        page.add(
            _section(
                "Recording",
                [
                    _row(
                        "Remember the last place for",
                        "New sightings start at the place you used last, for this long.",
                        remember,
                    ),
                    _row(
                        "Probable identifications",
                        "When off, only certain identifications add to your life and year lists.",
                        probable,
                    ),
                ],
            )
        )

        # online
        online = QCheckBox("Allow")
        online.setChecked(s.allow_online)
        online.toggled.connect(lambda on: ctx.settings.update(allow_online=on))
        page.add(
            _section(
                "Online features",
                [
                    _row(
                        "Allow online features",
                        "For the map's background, species packs, iNaturalist's photos and "
                        "recordings, and new versions. Map tiles come from OpenFreeMap: only the areas you view are "
                        "requested, and your sightings never leave this PC. When off, a plain "
                        "map of coasts, rivers and borders, built into Thicket, shows instead.",
                        online,
                    ),
                    self._updates_row(),
                ],
            )
        )

        # backup
        page.add(_section("Backup", self._backup_rows()))

        # import & export
        page.add(_section("Import & export", self._exchange_rows()))

        # data
        in_bin = self._bin_contents()
        anything = any(n for n, _ in in_bin)
        open_bin = button("Open…", "secondary", "trash", theme, self._open_bin)
        open_bin.setEnabled(anything)
        empty_bin = _pair(open_bin, button("Empty now", "secondary", None, None, self._empty_bin))
        empty_bin.setEnabled(anything)
        folder = PathLabel(str(ctx.paths.root))
        folder.setProperty("role", "muted")
        data_rows: list[QWidget] = []
        if ctx.paths.is_cloud_synced():
            data_rows.append(
                Callout(
                    theme,
                    "alert",
                    "Your data folder is inside a cloud-synced folder (such as OneDrive). Syncing a "
                    "database while Thicket is open can damage it. Keep live data on this PC and "
                    "use the cloud folder for backups instead.",
                    tone="warning",
                )
            )
        data_rows += [
            _row(
                "Data folder",
                "Your database, photos, recordings and logs live here.",
                _pair(
                    folder,
                    button(
                        "Open folder",
                        "secondary",
                        "folder",
                        theme,
                        lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(ctx.paths.root))),
                    ),
                ),
            ),
            _row(
                "Recycle bin",
                " · ".join(plural(n, word) for n, word in in_bin if n or word != "recording")
                + " · "
                "emptied automatically after "
                f"{s.recycle_bin_days} days",
                empty_bin,
            ),
            _row(
                "Health check",
                "Checks your data file, every photo and recording, backups and the species list.",
                button("Check now", "secondary", "shield", theme, self.health_requested.emit),
            ),
            _row(
                "Species list",
                f"UK Species Inventory, version {ctx.catalogue.installed_version() or 'not installed'}"
                " · Natural History Museum, CC BY 4.0"
                f". Species to look for: {uk_records_credit()}" + self._pack_credit(),
                QLabel(""),
            ),
        ]
        page.add(_section("Data", data_rows))

        # about
        page.add(
            _section(
                "About",
                [
                    _row(
                        f"Thicket {__version__}",
                        "Free software under the GNU General Public License v3 (LICENSE.txt "
                        f"in the program folder). Data format version {ctx.schema_version}. Species names: UK Species Inventory, Natural History "
                        f"Museum (CC BY 4.0). Species to look for: {uk_records_credit()}{self._pack_credit()}. Map data © OpenStreetMap contributors.",
                        _pair(
                            button(
                                "Keyboard shortcuts",
                                "secondary",
                                None,
                                None,
                                self.shortcuts_requested.emit,
                            ),
                            button(
                                "Open log folder",
                                "secondary",
                                None,
                                None,
                                lambda: QDesktopServices.openUrl(
                                    QUrl.fromLocalFile(str(ctx.paths.logs))
                                ),
                            ),
                        ),
                    ),
                    _row(
                        "Feedback",
                        "Opens a form on GitHub in your browser, with Thicket's version filled "
                        "in. Nothing is sent until you submit it there (needs a free account).",
                        _pair(
                            button(
                                "Report a problem…",
                                "secondary",
                                None,
                                None,
                                lambda: _open_form("problem"),
                            ),
                            button(
                                "Suggest an idea…",
                                "secondary",
                                None,
                                None,
                                lambda: _open_form("idea"),
                            ),
                        ),
                    ),
                ],
            )
        )
        page.finish()
        return page

    def _updates_row(self) -> QFrame:
        """Being told of new versions, and checking for one now (services/updates.py)."""
        s = self.ctx.settings.current
        tell = QCheckBox("Tell me")
        tell.setAccessibleName("Tell me about new versions")
        tell.setChecked(s.tell_of_updates)
        tell.toggled.connect(lambda on: self.ctx.settings.update(tell_of_updates=on))
        self._check_now = button("Check now", "secondary", None, None, self._check_for_update)
        self._check_now.setAccessibleName("Check for a new version now")
        both = _pair(tell, self._check_now)
        both.setEnabled(s.allow_online)
        row = _row(
            "New versions",
            "Checks GitHub at most once a day, and tells you on the dashboard. Nothing about "
            "you or your sightings is sent."
            if s.allow_online
            else "To check for new versions, allow online features first.",
            both,
        )
        self._update_status = QLabel()
        self._update_status.setProperty("role", "muted")
        self._update_status.setWordWrap(True)
        self._whats_new = button("See what's new", "link", None, None, self._open_whats_new)
        text = row.layout().itemAt(0).layout()
        text.addWidget(self._update_status)
        text.addWidget(self._whats_new, 0, Qt.AlignmentFlag.AlignLeft)
        self.show_update_status()
        return row

    def show_update_status(self, problem: str = "") -> None:
        """What the last check found, under "New versions"; or why it couldn't check."""
        updates = self.ctx.updates
        newer = updates.newer()
        if problem:
            text = f"Couldn't check. {problem}"
        elif newer:
            text = f"Thicket {newer} is available. You have {__version__}."
        elif updates.checked_today():
            text = f"Checked today: you have the latest version, {__version__}."
        else:
            text = ""
        self._update_status.setText(text)
        self._update_status.setVisible(bool(text))
        self._whats_new.setVisible(bool(newer))

    def _check_for_update(self) -> None:
        def answered(problem: str = "") -> None:
            self._check_now.setText("Check now")
            self._check_now.setEnabled(True)
            self.show_update_status(problem)

        def failed(exc: BaseException) -> None:
            known = isinstance(exc, OnlineServiceError)
            answered(exc.user_message if known else "Details are in the log.")

        self._check_now.setText("Checking…")
        self._check_now.setEnabled(False)
        run_in_background(
            self.ctx.updates.check, on_done=lambda _: answered(), on_error=failed, owner=self
        )

    def _open_whats_new(self) -> None:
        QDesktopServices.openUrl(QUrl(whats_new_url(self.ctx.updates.newer() or "")))

    def _backup_rows(self) -> list[QWidget]:
        ctx, theme = self.ctx, self.theme
        rows: list[QWidget] = []
        last = ctx.backup.last_result()
        if last is None:
            rows.append(
                Callout(
                    theme, "shield", "No backup yet. One is made automatically each day.", "warning"
                )
            )
        else:
            when = datetime.fromisoformat(last.when).astimezone()
            stamp = f"{fmt_date(when.date(), 'medium')} at {when:%H:%M}"
            if last.ok:
                rows.append(
                    Callout(
                        theme,
                        "shield",
                        f"<b>Last backup: {stamp}, verified.</b> "
                        f"{plural(len(ctx.backup.snapshots()), 'snapshot')} kept.",
                        "good",
                    )
                )
            else:
                rows.append(
                    Callout(
                        theme,
                        "alert",
                        f"<b>Last backup failed ({stamp}).</b> {last.message}",
                        "warning",
                    )
                )
        if ctx.backup.uses_default_folder():
            rows.append(
                Callout(
                    theme,
                    "alert",
                    "Backups are on the same drive as your data, which won't help if the "
                    "drive fails. Choose another drive or a cloud-synced folder.",
                    "warning",
                )
            )
        where = PathLabel(str(ctx.backup.folder()))
        where.setProperty("role", "muted")
        change = button("Change…", "secondary", "folder", theme, self._choose_folder)
        rows.append(
            _row(
                "Backup folder",
                "Best on another drive or a cloud-synced folder.",
                _pair(where, change),
            )
        )
        auto = QCheckBox("On")
        auto.setChecked(ctx.settings.current.auto_backup)
        auto.toggled.connect(lambda on: ctx.settings.update(auto_backup=on))
        rows.append(
            _row(
                "Automatic backups",
                "Daily, and when you close Thicket after making changes.",
                auto,
            )
        )
        rows.append(
            _row(
                "Back up now",
                "Takes a few seconds. You can keep working.",
                button("Back up now", "primary", "shield", theme, self.backup_requested.emit),
            )
        )
        rows.append(
            _row(
                "Restore",
                "Bring back your data as it was in an earlier backup. Your current data is "
                "kept as a safety copy.",
                button("Restore…", "secondary", "rotate", theme, self.restore_requested.emit),
            )
        )
        return rows

    def _exchange_rows(self) -> list[QWidget]:
        theme = self.theme

        def importer(kind: str) -> QPushButton:
            return button(
                "Import…", "secondary", "upload", theme, lambda: self.import_requested.emit(kind)
            )

        rows: list[QWidget] = [
            _row(
                "From iNaturalist",
                "Your observations from an iNaturalist export. Importing again later only adds "
                "what's new or changed.",
                importer("inaturalist"),
            ),
            *([self._missing_files_row()] if self.ctx.inaturalist.has_sightings() else []),
            _row(
                "From eBird",
                "Your eBird checklists, from Download My Data (or a life list). Importing "
                "again later only adds what's new.",
                importer("ebird"),
            ),
            _row(
                "From a spreadsheet",
                "Any table of sightings saved as CSV (Excel, Google Sheets, other apps).",
                importer("csv"),
            ),
            _row(
                "From a Thicket export",
                "Sightings, photos and recordings exported from Thicket on this or another PC.",
                importer("wildlife"),
            ),
            _row(
                "Export",
                "A spreadsheet, Darwin Core for iRecord / NBN Atlas, map data, or everything "
                "with photos and recordings.",
                button("Export…", "secondary", "download", theme, self.export_requested.emit),
            ),
        ]
        for batch in self.ctx.import_history.batches()[:5]:
            rows.append(self._batch_row(batch))
        return rows

    def _missing_files_row(self) -> QWidget:
        online = self.ctx.settings.current.allow_online
        look = button(
            "Look for them", "secondary", "search", self.theme, self.missing_files_requested.emit
        )
        look.setAccessibleName("Look for photos and recordings on iNaturalist")
        look.setEnabled(online)
        return _row(
            "Photos and recordings from iNaturalist",
            "Looks for any that your imported sightings don't have yet. Nothing is downloaded "
            "until you've seen how many there are."
            if online
            else "To look for any your imported sightings don't have, allow online features first.",
            look,
        )

    def _batch_row(self, batch) -> QWidget:
        when = datetime.fromisoformat(batch.imported_at).astimezone()
        source = SOURCE_NAMES.get(batch.source, batch.source)
        title = f"Imported {fmt_date(when.date(), 'medium')} · {source}"
        if batch.live:
            detail = f"{batch.file_name or ''} · {plural(batch.live, 'sighting')}"
        else:
            detail = f"{batch.file_name or ''} · removed"
        show = button(
            "Show",
            "link",
            None,
            None,
            lambda: self.show_sightings.emit(SightingFilter(import_batch_id=batch.id)),
        )
        remove = button("Remove…", "ghost", None, None, lambda: self._remove_batch(batch))
        show.setEnabled(bool(batch.live))
        remove.setEnabled(bool(batch.live))
        return _row(title, detail, _pair(show, remove))

    def _remove_batch(self, batch) -> None:
        answer = QMessageBox.question(
            self,
            "Remove this import?",
            f"Move the {plural(batch.live, 'sighting')} from this import to the recycle bin? "
            "You can undo this, or restore them from the bin for "
            f"{self.ctx.settings.current.recycle_bin_days} days.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Yes:
            undo = self.ctx.import_history.remove(batch.id)
            self.toast.emit(
                f"Import removed ({plural(batch.live, 'sighting')} in the recycle bin)",
                undo.run if undo else None,
            )
            self.refresh()

    # ---- actions --------------------------------------------------------------
    def _set_theme(self, key: str) -> None:
        theme = Theme(key)
        self.ctx.settings.update(theme=theme)
        self.theme.set_theme(theme)

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose where backups go")
        if folder:
            self.ctx.settings.update(backup_folder=folder)
            self.toast.emit("Backup folder changed. Making a backup there now.", None)
            self.backup_requested.emit()

    def _open_bin(self) -> None:
        with freed_after(RecycleBinDialog(self.ctx, self)) as dialog:
            dialog.exec()
            restored = dialog.restored
        if restored:
            self.toast.emit(f"Restored {plural(restored, 'item')}", None)
        self.refresh()

    def _pack_credit(self) -> str:
        """The packs' credits, once a region's pack is added (their licences ask for them):
        each source once, as the pack list gave them (docs/36, section 7)."""
        states = [p for p in self.ctx.catalogue.packs() if p["source"] == "gbif"]
        if not states:
            return ""
        return f". Species packs ({len(states)}): " + "; ".join(self.ctx.catalogue.pack_credits())

    # ---- region (docs/16-regions-plan.md) ---------------------------------------
    def _region_rows(self) -> list[QWidget]:
        region = QComboBox()
        current = self.ctx.catalogue.region()
        for pack in self.ctx.catalogue.packs():
            region.addItem(pack["name"], pack["region"])
        region.setCurrentIndex(max(0, region.findData(current)))
        region.activated.connect(lambda i: self._choose_region(region.itemData(i)))
        add = button("Add a region…", "secondary", "plus", self.theme, lambda: self._add_pack())
        packs = len(self.ctx.catalogue.packs())
        own = len(self.ctx.catalogue.own_species())
        manage = button("Change or remove…", "secondary", None, None, self._own_species)
        manage.setEnabled(own > 0)
        names = self._names_row(current)
        return [
            _row(
                "Where you record",
                "Species suggestions and common names follow it. Your sightings stay as they are.",
                region,
            ),
            *([names] if names else []),
            _row(
                "Species packs",
                f"{plural(packs, 'region')} added. Species for regions in Europe, the "
                "Americas, the Caribbean, Africa, the Middle East, Asia, Australia, New "
                "Zealand, the Pacific and Antarctica come from GBIF; adding one needs the "
                "internet once.",
                add,
            ),
            _row(
                "Your own species",
                (
                    f"{plural(own, 'species', 'species')} you added. Change their names or "
                    "group, or remove one you no longer use."
                    if own
                    else "None yet. To add one, type its name in the species box when "
                    "recording: if it isn't in the list, the last suggestion adds it."
                ),
                manage,
            ),
        ]

    def _names_row(self, region: str) -> QFrame | None:
        """Names (docs/31-local-names-plan.md): English, or one of the region's languages.
        None for a region with only English names (the UK, the US...)."""
        languages = name_languages(region)
        if not languages:
            return None
        where = region_name(self.ctx, region)
        counts = self.ctx.catalogue.local_name_counts(region)
        if named := [code for code in languages if counts.get(code)]:
            choice = QComboBox()
            choice.addItem("English", "")
            for code in named:
                choice.addItem(f"{language_name(code)} ({counts[code]:,} species)", code)
            choice.setCurrentIndex(max(0, choice.findData(self.ctx.catalogue.names_language())))
            choice.activated.connect(lambda i: self._choose_names(choice.itemData(i) or None))
            return _row(
                "Names",
                f"{where}'s species in English or {_or_list(named)}. A species with no name "
                "in that language keeps its English one. Searching finds every name.",
                choice,
            )
        listed = _or_list(languages)
        if not self.ctx.catalogue.has_local_names(region):  # added before 1.13.0
            update = button("Update…", "secondary", None, None, lambda: self._add_pack(region))
            update.setAccessibleName(f"Update {where}'s species pack")
            return _row(
                "Names",
                f"To show {where}'s species in {listed}, update its species pack: it was "
                "added before Thicket had names in other languages.",
                update,
            )
        english = QLabel("English")
        english.setProperty("role", "muted")
        return _row(
            "Names",
            f"{where}'s species pack has no names in {listed} yet, so its species are in English.",
            english,
        )

    def _choose_names(self, language: str | None) -> None:
        if language == self.ctx.catalogue.names_language():
            return
        self.ctx.catalogue.set_names_language(language)
        self.toast.emit(
            f"Showing species names in {language_name(language) if language else 'English'}",
            None,
        )
        self.refresh()

    def _own_species(self) -> None:
        from wildlife.ui.own_species import OwnSpeciesDialog

        with freed_after(OwnSpeciesDialog(self.ctx.catalogue, self)) as dialog:
            dialog.exec()
            changed = dialog.changed
        if changed:
            self.refresh()

    def _choose_region(self, region: str) -> None:
        if region == self.ctx.catalogue.region():
            return
        self.ctx.catalogue.set_region(region)
        self.toast.emit(
            f"Showing {region_name(self.ctx, region)}'s species names and suggestions", None
        )
        self.refresh()

    def _add_pack(self, region: str | None = None) -> None:
        with freed_after(AddPackDialog(self.ctx, self, region)) as dialog:
            added = dialog.installed_region if dialog.exec() else None
        if added:
            name = region_name(self.ctx, added)
            shown = self.ctx.catalogue.region() == added
            self.toast.emit(
                f"{name} added" + (": its names and suggestions are shown" if shown else ""), None
            )
            self.refresh()

    def _bin_contents(self) -> list[tuple[int, str]]:
        """How many sightings, and photos and recordings deleted on their own, are in the
        recycle bin. Those of deleted sightings are in the bin with their sighting, so they
        aren't counted twice."""
        loose = [p for p in self.ctx.photos.recycle_bin() if not p.sighting_ids]
        return [
            (len(self.ctx.sightings.recycle_bin()), "sighting"),
            (len(loose), "photo"),
            (len(self.ctx.sounds.recycle_bin()), "recording"),
        ]

    def _empty_bin(self) -> None:
        parts = [plural(n, word) for n, word in self._bin_contents() if n]
        what = " and ".join([", ".join(parts[:-1]), parts[-1]] if len(parts) > 1 else parts)
        answer = QMessageBox.question(
            self,
            "Empty the recycle bin?",
            f"Permanently delete {what}, with their files? This can't be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Yes:
            removed = self.ctx.sightings.purge_recycle_bin(0)
            files = self.ctx.photos.purge_recycle_bin(0)  # theirs too, and loose photos
            sounds = self.ctx.sounds.purge_recycle_bin(0)
            self.toast.emit(
                f"Recycle bin emptied ({plural(removed, 'sighting')}, {plural(files, 'photo')}"
                + (f", {plural(sounds, 'recording')})" if sounds else ")"),
                None,
            )
            self.refresh()


class RecycleBinDialog(QDialog):
    """Deleted sightings, photos and recordings, kept for 30 days: select and restore."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx, self.restored = ctx, 0
        self.setWindowTitle("Recycle bin")
        self.setMinimumSize(520, 420)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 16)
        note = QLabel(
            "Deleted sightings, photos and recordings are kept for "
            f"{ctx.settings.current.recycle_bin_days} days. "
            "Select any to restore."
        )
        note.setProperty("role", "muted")
        note.setWordWrap(True)
        v.addWidget(note)
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        for sid, name, observed, deleted in ctx.sightings.recycle_bin():
            item = QListWidgetItem(
                f"{name}  ·  seen {fmt_date(date.fromisoformat(observed), 'medium')}"
                f"  ·  deleted {deleted[:10]}"
            )
            item.setData(Qt.ItemDataRole.UserRole, ("sighting", sid))
            self.list.addItem(item)
        for photo in ctx.photos.recycle_bin():
            if photo.sighting_ids:
                continue  # in the bin with its sighting: restoring the sighting brings it back
            item = QListWidgetItem(f"Photo: {photo.original_name}")
            item.setData(Qt.ItemDataRole.UserRole, ("photo", photo.id))
            self.list.addItem(item)
        for sound in ctx.sounds.recycle_bin():
            on = ctx.sightings.get(sound.sighting_ids[0])
            item = QListWidgetItem(
                f"Recording: {sound.original_name}  ·  from {on.display_name}, "
                f"{fmt_date(on.observed_date, 'medium')}"
            )
            item.setData(Qt.ItemDataRole.UserRole, ("sound", sound.id))
            self.list.addItem(item)
        v.addWidget(self.list, 1)
        buttons = QDialogButtonBox()
        restore = buttons.addButton("Restore selected", QDialogButtonBox.ButtonRole.AcceptRole)
        restore.setProperty("variant", "primary")
        buttons.addButton(QDialogButtonBox.StandardButton.Close)
        restore.clicked.connect(self._restore)
        buttons.rejected.connect(self.reject)
        v.addWidget(buttons)

    def _restore(self) -> None:
        chosen = [i.data(Qt.ItemDataRole.UserRole) for i in self.list.selectedItems()]
        sightings = [i for kind, i in chosen if kind == "sighting"]
        photos = [i for kind, i in chosen if kind == "photo"]
        sounds = [i for kind, i in chosen if kind == "sound"]
        if sightings:
            self.ctx.sightings.restore(sightings)
        if photos:
            self.ctx.photos.restore(photos)  # back to the Photo Inbox
        if sounds:
            self.ctx.sounds.restore(sounds)  # back on their sightings
        self.restored += len(chosen)
        self.accept()
