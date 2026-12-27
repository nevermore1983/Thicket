"""Downloading photos and recordings from iNaturalist: the progress display that the import
window uses too, and the window that looks for what your imported sightings are missing
(docs/44-inaturalist-recordings-plan.md).
"""

from __future__ import annotations

import threading
from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from wildlife.context import AppContext
from wildlife.domain.errors import WildlifeError
from wildlife.services.inaturalist import PHOTO, SOUND, FetchResult, Missing, Progress
from wildlife.ui.components.common import button
from wildlife.ui.components.visuals import plural
from wildlife.ui.workers import run_in_background

# Work done on a worker thread, given a way to report progress and to ask if it should stop
Work = Callable[[Progress, Callable[[], bool]], object]
DETAILS = "Something went wrong. Details are in the log."


def _message(exc: BaseException) -> str:
    return exc.user_message if isinstance(exc, WildlifeError) else DETAILS


class WebWork(QWidget):
    """A progress bar, a line of text and a Stop button, shown while work is under way."""

    done = Signal(object)  # what the work returned
    failed = Signal(str)  # why it couldn't be done

    def __init__(self) -> None:
        super().__init__()
        self._stop = threading.Event()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.text = QLabel()
        self.text.setProperty("role", "muted")
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.TextFormat.PlainText)
        self.stop_btn = button("Stop downloading", "secondary", None, None, self.stop)
        v.addWidget(self.bar)
        v.addWidget(self.text)
        v.addWidget(self.stop_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self._idle()

    def start(self, work: Work, first: str, step: str, can_stop: bool = True) -> None:
        """Run `work` in the background, showing `first`, then `step` ("Downloading {} of {}")
        as it goes."""
        self._stop = stop = threading.Event()  # a new one: earlier work may still be stopping
        self.bar.setRange(0, 0)
        self.show()
        self.text.setText(first)
        self.stop_btn.setEnabled(True)
        self.stop_btn.setVisible(can_stop)

        def run(report):
            def progress(done: int, total: int) -> None:
                if total:
                    report(step.format(f"{done:,}", f"{total:,}"), done / total)

            return work(progress, stop.is_set)

        def finished(result) -> None:
            self._idle()
            self.done.emit(result)

        def broke(exc: BaseException) -> None:
            self._idle()
            self.failed.emit(_message(exc))

        run_in_background(run, finished, broke, self._progress, owner=self)

    def stop(self) -> None:
        """Stops after the file being downloaded now. What has arrived is kept."""
        self._stop.set()
        self.stop_btn.setEnabled(False)

    def _progress(self, step: str, fraction: float) -> None:
        self.bar.setRange(0, 100)
        self.bar.setValue(int(fraction * 100))
        self.text.setText(step)

    def _idle(self) -> None:
        self.hide()
        self.text.setText("")


def result_text(result: FetchResult, again: str = "") -> str:
    """What arrived, why anything didn't, and `again`: how to get the rest."""
    parts = [f"{result.describe()}."]
    if result.sound_problem:
        parts.append(result.sound_problem)
    if again and (result.cancelled or result.failed):
        parts.append(again)
    return " ".join(parts)


class MissingFilesDialog(QDialog):
    """Looks as soon as it opens. Nothing is downloaded until you press the button."""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.missing: Missing | None = None
        self.outcome: FetchResult | None = None
        self.setWindowTitle("Photos and recordings from iNaturalist")
        self.setMinimumSize(500, 280)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 18)
        v.setSpacing(12)
        self.title = QLabel()
        self.title.setObjectName("EmptyStateTitle")
        self.title.setWordWrap(True)
        self.text = QLabel()
        self.text.setProperty("role", "muted")
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.TextFormat.PlainText)
        self.looking, self.downloading = WebWork(), WebWork()
        for w in (self.title, self.text, self.looking, self.downloading):
            v.addWidget(w)
        v.addStretch(1)
        foot = QHBoxLayout()
        foot.addStretch(1)
        self.close_btn = button("Cancel", "secondary", None, None, self.reject)
        self.again_btn = button("Look again", "secondary", None, None, self.look)
        self.go_btn = button("Download", "primary", None, None, self.download)
        for b in (self.close_btn, self.again_btn, self.go_btn):
            foot.addWidget(b)
        v.addLayout(foot)
        self.looking.done.connect(self._found)
        self.looking.failed.connect(lambda why: self._say("Couldn't look", why, again=True))
        self.downloading.done.connect(self._downloaded)
        self.downloading.failed.connect(
            lambda why: self._say("The download stopped", why, again=True)
        )
        self.look()

    def _say(self, title: str, text: str, *, again: bool = False, files: int = 0) -> None:
        self.title.setText(title)
        self.text.setText(text)
        self.text.setVisible(bool(text))
        self.again_btn.setVisible(again)
        self.go_btn.setVisible(files > 0)
        self.go_btn.setText(f"Download {plural(files, 'file')}")
        self.close_btn.setText("Cancel" if files else "Close")

    def look(self) -> None:
        self._say("Looking on iNaturalist…", "")
        self.close_btn.setText("Cancel")
        self.looking.start(
            self.ctx.inaturalist.look,
            "Asking about your imported sightings…",
            "Asked about {} of {} sightings",
            can_stop=False,  # Cancel does
        )

    def _found(self, missing: Missing) -> None:
        self.missing = missing
        if not missing.count():
            self._say(
                "Nothing is missing",
                "Thicket has what iNaturalist has for your imported sightings, apart from "
                "anything you've removed, or where you added your own instead.",
            )
            return
        photos, sounds = missing.count(PHOTO), missing.count(SOUND)
        kinds = "photos" if not sounds else "recordings" if not photos else "files"
        self._say(
            "Found on iNaturalist",
            f"iNaturalist has {missing.describe()}, that {'isn' if photos + sounds == 1 else 'aren'}'t "
            f"in Thicket. Most {kinds} are 3 MB or less. You can stop at any time, and what "
            "has arrived is kept.",
            files=missing.count(),
        )
        self.go_btn.setFocus()

    def download(self) -> None:
        missing = self.missing
        self._say("Downloading…", "")
        self.downloading.start(
            lambda progress, cancelled: self.ctx.inaturalist.fetch(missing, progress, cancelled),
            "Starting…",
            "Downloading {} of {}",
        )

    def _downloaded(self, result: FetchResult) -> None:
        self.outcome = result
        title = "Stopped" if result.cancelled else "Finished"
        again = "Look again to get the rest."
        self._say(title, result_text(result, again), again=bool(result.cancelled or result.failed))

    def reject(self) -> None:
        self.looking.stop()
        self.downloading.stop()  # what arrived is kept
        super().reject()
