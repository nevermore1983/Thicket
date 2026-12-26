"""The sighting editor's recordings: adding them (in the background), filling in the date,
time and evidence from them, their list, and saving which are attached."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import shiboken6
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QWidget

from wildlife.domain.codes import Evidence
from wildlife.domain.models import Sound
from wildlife.domain.sound_files import ASK_BYTES, MAX_BYTES, SOUND_SUFFIXES
from wildlife.services.photos import SUPPORTED
from wildlife.services.sightings import SaveResult, Undo
from wildlife.services.sounds import SoundSummary
from wildlife.ui.components.common import ElidedLabel, clear_layout
from wildlife.ui.components.visuals import fmt_length, plural
from wildlife.ui.workers import run_in_background

log = logging.getLogger(__name__)


class EditorSounds:
    """Mixed into SightingEditor, whose ctx, f_sounds, _sounds, _sound_zone, _sound_rows and
    evidence and date/time fields it uses."""

    # ---- adding and showing ----------------------------------------------------------------
    def _browse_sounds(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in SOUND_SUFFIXES)
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add recordings", "", f"Recordings ({patterns})"
        )
        if files:
            self._add_sound_files([Path(f) for f in files])

    def _add_dropped_sounds(self, files: list[Path]) -> None:
        """Files dropped on the recordings box. Photos dropped there are welcome too."""
        photos = [f for f in files if f.suffix.lower() in SUPPORTED]
        if photos:
            self._add_photo_files(photos)
        if sounds := [f for f in files if f not in photos]:
            self._add_sound_files(sounds)

    def _big_ones_wanted(self, files: list[Path]) -> bool:
        """Big recordings are asked about first: your backups keep a second copy of each."""
        sizes = {f: f.stat().st_size for f in files if f.is_file()}
        big = {f: size for f, size in sizes.items() if ASK_BYTES < size <= MAX_BYTES}
        if not big:
            return True  # bigger still is refused as it's added, and says why
        megabytes = sum(big.values()) / 1e6
        what = f"“{next(iter(big)).name}” is" if len(big) == 1 else f"{len(big)} of these are big:"
        answer = QMessageBox.question(
            self,
            "Add a big recording?" if len(big) == 1 else "Add big recordings?",
            f"{what} {megabytes:,.0f} MB. Thicket keeps a copy, and so do your backups. "
            "A shorter clip of the part you want would take less room.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _add_sound_files(self, files: list[Path]) -> None:
        if not self._big_ones_wanted(files):
            return
        self._set_adding_sounds(+1)

        def done(summary: SoundSummary) -> None:
            if not shiboken6.isValid(self) or self._done:
                log.info("Recordings finished copying after the form closed: they'll be tidied")
                return
            self._set_adding_sounds(-1)
            here = {x.id for x in self._sounds}
            new = [s for s in summary.sounds if s.id not in here]
            if new:
                self._sounds += new
                self._mark_dirty()
                self._autofill_from_sounds(new)
            self._refresh_sounds()
            if summary.failed:
                name, why = summary.failed[0]
                others = len(summary.failed) - 1
                more = f" (and {plural(others, 'other file')})" if others else ""
                self.f_sounds.set_note(f"Couldn't add {name}{more}: {why}", "error")

        def failed(exc: BaseException) -> None:
            if shiboken6.isValid(self):
                self._set_adding_sounds(-1)
            raise exc  # to the error reporter

        run_in_background(lambda: self.ctx.sounds.add_files(files), on_done=done, on_error=failed)

    def _set_adding_sounds(self, change: int) -> None:
        """Recordings being added: Save waits until they're in, so none are left out."""
        self._adding_sounds += change
        self._sound_zone.set_busy(self._adding_sounds > 0)
        self._update_save_buttons()
        self.f_sounds.reset_note()

    def _autofill_from_sounds(self, sounds: list[Sound]) -> None:
        """Fill in the date and time from the first recording, unless you've set the date;
        and 'Heard', unless you've chosen the evidence or there are photos."""
        filled = []
        today = self.ctx.sightings._today()
        dated = [
            (moment, s.recorded_source)
            for s in sounds
            if s.recorded_at and (moment := datetime.fromisoformat(s.recorded_at)).date() <= today
        ]
        if dated and not self._date_touched:
            moment, source = min(dated)
            self._fill_date_and_time(moment.date(), f"{moment:%H:%M}")
            filled.append(
                "Filled in the date and time from your recording"
                + (" (from the file name)" if source == "file_name" else "")
            )
        if self._suggest_evidence():
            filled.append("set the evidence to Heard" if filled else "Set the evidence to Heard")
        if filled:
            self._photo_note.setText(f"{' and '.join(filled)}.")
            self._photo_note.show()

    def _suggest_evidence(self) -> bool:
        """'Heard' while there's a recording and no photo, until you choose for yourself.
        True if it has just become Heard."""
        if self._evidence_touched:
            return False
        heard = bool(self._sounds) and not self._photos
        wanted = Evidence.HEARD if heard else self._original.evidence
        if Evidence(self.evidence.currentData()) is wanted:
            return False
        self.evidence.setCurrentIndex(self.evidence.findData(wanted))
        return heard

    def _refresh_sounds(self) -> None:
        clear_layout(self._sound_rows)
        for sound in self._sounds:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(2, 0, 0, 0)
            h.setSpacing(8)
            h.addWidget(ElidedLabel(sound.original_name), 1)
            length = QLabel(fmt_length(sound.duration_ms))
            length.setProperty("role", "muted")
            h.addWidget(length)
            remove = QPushButton("Remove")
            remove.setProperty("variant", "link")
            remove.setAccessibleName(f"Remove {sound.original_name}")
            remove.clicked.connect(lambda _=False, s=sound: self._remove_sound(s))
            h.addWidget(remove)
            self._sound_rows.addWidget(row)
        self._sound_zone.set_count(len(self._sounds))
        self.f_sounds.control.setVisible(bool(self._sounds))

    def _remove_sound(self, sound: Sound) -> None:
        self._sounds = [s for s in self._sounds if s.id != sound.id]
        self._mark_dirty()
        self._suggest_evidence()
        self._refresh_sounds()

    def _save_sounds(self, result: SaveResult) -> SaveResult:
        """Put the recordings listed here on the sighting. For an edit, Undo then puts back
        the ones it had before, as well as everything else."""
        ids, before = [s.id for s in self._sounds], self._sounds_before
        if ids == before:
            return result
        sid, sounds = result.sighting.id, self.ctx.sounds
        sounds.set_sighting_sounds(sid, ids, [i for i in before if i not in ids])
        if not self.existing:
            return result
        rest = result.undo

        def undo() -> None:
            rest.run()
            sounds.set_sighting_sounds(sid, before, [i for i in ids if i not in before])

        return replace(result, undo=Undo(rest.description, undo))
