"""Plays one recording, with its picture (a spectrogram): time runs left to right, high
notes are at the top, and louder sounds are stronger. Click in the picture to play from there.

Qt's player and the speakers are only touched once you press Play. One recording plays at a
time, and it stops when its panel closes or shows something else.
"""

from __future__ import annotations

import logging
import threading
from datetime import date

import shiboken6
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from wildlife.context import AppContext
from wildlife.domain.errors import SoundError
from wildlife.domain.models import Sound
from wildlife.media import qt_multimedia
from wildlife.ui.components.common import ElidedLabel, follow_theme
from wildlife.ui.components.visuals import fmt_date, fmt_length, mix
from wildlife.ui.theme.icons import icon
from wildlife.ui.theme.manager import ThemeManager
from wildlife.ui.workers import run_in_background

log = logging.getLogger(__name__)
TOP_KHZ = 12  # the picture's top edge (media/spectrogram.py)
MARKS_KHZ = (4, 8)


def speakers():
    """The speakers or headphones sound goes to now, or None if there aren't any."""
    device = qt_multimedia().QMediaDevices.defaultAudioOutput()
    return None if device.isNull() else device


class SoundPicture(QSlider):
    """The picture, with a line where the sound has got to. It's a slider, so the arrow keys
    move through the recording and screen readers understand it."""

    chosen = Signal(int, bool)  # milliseconds; True if clicked (so play from there)

    def __init__(self, theme: ThemeManager, name: str, length_ms: int) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self._theme = theme
        self._shades: QImage | None = None
        self._tinted: QImage | None = None
        self.message = "Drawing the sound…"
        self.setRange(0, max(1, length_ms))
        self.setSingleStep(1000)
        self.setPageStep(10_000)
        self.setFixedHeight(104)
        self.setMinimumWidth(120)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"Position in {name}")
        self.setToolTip(
            "Time runs left to right, high notes are at the top, and louder sounds are "
            "stronger. Click to play from there."
        )
        follow_theme(theme, self, self._tint)

    def sizeHint(self) -> QSize:
        return QSize(400, 104)

    def show_picture(self, path: str) -> None:
        shades = QImage(path).convertToFormat(QImage.Format.Format_Grayscale8)
        if shades.isNull():
            self.show_message("The picture couldn't be drawn")
            return
        self._shades = shades
        self._tint()

    def show_message(self, text: str) -> None:
        self.message = text
        self.update()

    def _tint(self) -> None:
        """Colour the grey picture for the theme: blank is the background."""
        if self._shades is not None:
            t, s = self._theme.tokens, self._shades
            low, middle, high = QColor(t.surface_2), QColor(t.accent), QColor(t.text)
            colours = [mix(low, middle, i / 150) for i in range(150)]
            colours += [mix(middle, high, i / 105) for i in range(106)]
            tinted = QImage(
                s.constBits(),
                s.width(),
                s.height(),
                s.bytesPerLine(),
                QImage.Format.Format_Indexed8,
            )
            tinted.setColorTable([c.rgb() for c in colours])
            self._tinted = tinted.convertToFormat(QImage.Format.Format_RGB32)
        self.update()

    # ---- drawing ----------------------------------------------------------------------
    def paintEvent(self, _event) -> None:
        t = self._theme.tokens
        p = QPainter(self)
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(area, 6, 6)
        p.setClipPath(shape)
        p.fillRect(area, QColor(t.surface_2))
        small = self.font()
        small.setPixelSize(11)
        p.setFont(small)
        if self._tinted is None:
            p.setPen(QColor(t.text_2))
            p.drawText(area, int(Qt.AlignmentFlag.AlignCenter), self.message)
        else:
            p.drawImage(area, self._tinted)
            for khz in MARKS_KHZ:
                self._mark(p, area, khz)
        if self.value() > 0:
            x = area.left() + area.width() * self.value() / self.maximum()
            p.setPen(QPen(QColor(t.danger), 2))
            p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        p.setClipping(False)
        focused = self.hasFocus()
        p.setPen(QPen(QColor(t.accent if focused else t.border), 2 if focused else 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(shape)
        p.end()

    def _mark(self, p: QPainter, area: QRectF, khz: int) -> None:
        """A small '4 kHz' at that height, on a patch of background so it can be read."""
        t = self._theme.tokens
        y = area.bottom() - area.height() * khz / TOP_KHZ
        text = f"{khz} kHz"
        box = QRectF(area.left(), y - 7, p.fontMetrics().horizontalAdvance(text) + 14, 14)
        back = QColor(t.surface_2)
        back.setAlpha(215)
        p.fillRect(box, back)
        p.setPen(QColor(t.text_2))
        p.drawLine(QPointF(area.left(), y), QPointF(area.left() + 4, y))
        p.drawText(box.adjusted(8, 0, 0, 0), int(Qt.AlignmentFlag.AlignVCenter), text)

    # ---- choosing where ------------------------------------------------------------------
    def _move_to(self, event, clicked: bool) -> None:
        share = (event.position().x() - 1) / max(1, self.width() - 2)
        self.setValue(round(min(1.0, max(0.0, share)) * self.maximum()))
        self.chosen.emit(self.value(), clicked)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._move_to(event, True)

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._move_to(event, False)

    def mouseReleaseEvent(self, event) -> None:
        event.accept()

    def wheelEvent(self, event) -> None:
        event.ignore()  # the wheel scrolls the panel

    def keyPressEvent(self, event) -> None:
        before = self.value()
        super().keyPressEvent(event)
        if self.value() != before:
            self.chosen.emit(self.value(), False)


class SoundPlayer(QWidget):
    _playing: SoundPlayer | None = None  # the one that is, in the whole app

    def __init__(self, ctx: AppContext, theme: ThemeManager, sound: Sound) -> None:
        super().__init__()
        self.ctx, self.theme, self.sound = ctx, theme, sound
        self._length = max(1, sound.duration_ms)
        self._player = self._output = None  # Qt's, made by the first Play
        self._pending: int | None = None  # where to start, once the file has been opened
        # Qt doesn't say it has reached the end if the speakers have gone meanwhile
        self._at_the_end = QTimer(self, singleShot=True, interval=500)
        self._at_the_end.timeout.connect(self._ended)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.play_btn = QPushButton()
        self.play_btn.setFixedSize(36, 32)
        self.play_btn.clicked.connect(self.toggle)
        head.addWidget(self.play_btn)
        self.name = ElidedLabel(sound.original_name)
        head.addWidget(self.name, 1)
        self.time = QLabel()
        self.time.setProperty("role", "muted")
        head.addWidget(self.time)
        v.addLayout(head)
        self.picture = SoundPicture(theme, sound.original_name, self._length)
        self.picture.chosen.connect(self._position_chosen)
        v.addWidget(self.picture)
        self.note = QLabel()
        self.note.setProperty("role", "help")
        self.note.setWordWrap(True)
        self.note.hide()
        v.addWidget(self.note)
        if sound.recorded_at:
            day, _, clock = sound.recorded_at.partition(" ")
            self.time.setToolTip(
                f"Recorded {fmt_date(date.fromisoformat(day), 'medium')}, {clock[:5]}"
            )
        self._show_time(0)
        follow_theme(theme, self, self._paint)
        self._load_picture()

    # ---- the picture ------------------------------------------------------------------
    def _load_picture(self) -> None:
        if not self.ctx.sounds.path_of(self.sound).exists():
            self.picture.show_message("The recording's file is missing")
            self.play_btn.setEnabled(False)
            self._say("Settings › Health check can look for it, in your backup or in a folder.")
            return
        if made := self.ctx.sounds.cached_picture(self.sound):
            self.picture.show_picture(str(made))
            return
        closed = threading.Event()
        self.destroyed.connect(lambda: closed.set())  # don't finish it for nobody

        def done(path) -> None:
            if path is not None:
                self.picture.show_picture(str(path))

        def failed(exc: BaseException) -> None:
            if not isinstance(exc, (SoundError, OSError)):
                raise exc  # to the error reporter
            self.picture.show_message("No picture: the recording couldn't be read")

        sounds, sound = self.ctx.sounds, self.sound
        run_in_background(
            lambda: sounds.picture(sound, closed.is_set), on_done=done, on_error=failed, owner=self
        )

    # ---- playing --------------------------------------------------------------------------
    @property
    def is_playing(self) -> bool:
        return SoundPlayer._playing is self

    def toggle(self) -> None:
        if self.is_playing:
            self.pause()
        else:
            self.play()

    def play(self) -> None:
        try:
            out = speakers()
        except SoundError as exc:
            self._say(exc.user_message)
            return
        if out is None:
            self._say("No speakers or headphones found. Connect some, then press Play again.")
            return
        other = SoundPlayer._playing
        if other is not None and other is not self and shiboken6.isValid(other):
            other.pause()
        self.note.hide()
        at = self.picture.value()
        if at >= self.picture.maximum():
            at = 0  # it had reached the end: again from the start
        if self._player is None:
            self._open(at)
        elif self._pending is None:
            self._player.setPosition(at)
        self._output.setDevice(out)  # they may have changed since last time
        SoundPlayer._playing = self
        self._player.play()
        self._paint()

    def _open(self, at: int) -> None:
        sound = qt_multimedia()
        player = sound.QMediaPlayer(self)
        self._output = sound.QAudioOutput(player)
        player.setAudioOutput(self._output)
        player.positionChanged.connect(self._moved)
        player.durationChanged.connect(self._length_known)
        player.mediaStatusChanged.connect(self._status_changed)
        player.errorOccurred.connect(self._failed)
        self._player, self._pending = player, at
        player.setSource(QUrl.fromLocalFile(str(self.ctx.sounds.path_of(self.sound))))

    def pause(self) -> None:
        self._at_the_end.stop()
        if SoundPlayer._playing is self:
            SoundPlayer._playing = None
        if self._player is not None:
            self._player.pause()
        self._paint()

    def _close(self) -> None:
        """Stop, and let go of the file, so it can be moved or deleted. The place is kept."""
        self.pause()
        if self._player is not None:
            player, self._player, self._output = self._player, None, None
            player.disconnect(self)
            player.stop()
            player.setSource(QUrl())
            player.deleteLater()

    def _status_changed(self, status) -> None:
        known = qt_multimedia().QMediaPlayer.MediaStatus
        opened = (known.LoadedMedia, known.BufferedMedia)
        if status in opened and self._pending is not None:
            at, self._pending = self._pending, None  # it can only be set once it's open
            if at:
                self._player.setPosition(at)
        elif status == known.EndOfMedia:
            self._ended()

    def _ended(self) -> None:
        if self.is_playing:
            self.pause()
            self._show_time(0)
            self.picture.setValue(0)

    def _length_known(self, length: int) -> None:
        if length > 0:
            self._length = length
            self.picture.setRange(0, length)
            self._show_time(self.picture.value())

    def _moved(self, at: int) -> None:
        if self._pending is None and self.is_playing:
            self.picture.setValue(at)
            self._show_time(at)
            if at >= self._length:
                self._at_the_end.start()

    def _position_chosen(self, at: int, clicked: bool) -> None:
        self._show_time(at)
        if self._pending is not None:
            self._pending = at
        elif self._player is not None:
            self._player.setPosition(at)
        if clicked and not self.is_playing and self.play_btn.isEnabled():
            self.play()

    def _failed(self, _error, message: str) -> None:
        log.warning("Couldn't play recording %s: %s", self.sound.id, message)
        self._close()
        self._say("This recording couldn't be played.")

    # ---- showing ----------------------------------------------------------------------------
    def _say(self, text: str) -> None:
        self.note.setText(text)
        self.note.show()

    def _show_time(self, at: int) -> None:
        self.time.setText(f"{fmt_length(at, self._length)} / {fmt_length(self._length)}")

    def _paint(self) -> None:
        word = "Pause" if self.is_playing else "Play"
        self.play_btn.setIcon(icon(word.lower(), self.theme.tokens.text, 18))
        self.play_btn.setToolTip(word)
        self.play_btn.setAccessibleName(f"{word} {self.sound.original_name}")

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        if not event.spontaneous():  # that's the window being minimised: keep playing
            self._close()
