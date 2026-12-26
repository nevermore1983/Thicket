"""Reading sound files with Qt's own sound reader: is this really sound, how long does it
last, and its samples for drawing a picture of it (media/spectrogram.py).

This package is the one part outside the screens that uses Qt. The services are plain
Python, so `SoundService` is handed these functions rather than importing Qt itself, and
Qt's sound library (20 MB, a tenth of a second to load) is only loaded when a recording is
read. No speakers are needed: the sound is decoded, never played.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from wildlife.domain.errors import SoundError
from wildlife.media import qt_multimedia

PATIENCE_S = 20.0  # without any sound arriving: a drive that has gone, or a stuck reader


def _decode(path: Path, hear: Callable[[object], bool], rate: int | None = None) -> int:
    """Read the recording a part at a time, giving `hear` each part (a QAudioBuffer) until
    it returns False. With `rate`, parts are 16-bit mono at that many samples a second.
    Returns the length in milliseconds the file claims; raises SoundError if it can't be read.

    Runs on any thread: it waits in an event loop of its own."""
    from PySide6.QtCore import QEventLoop, Qt, QTimer, QUrl

    sound = qt_multimedia()
    decoder, loop, timer = sound.QAudioDecoder(), QEventLoop(), QTimer()
    if rate:
        wanted = sound.QAudioFormat()
        wanted.setSampleRate(rate)
        wanted.setChannelCount(1)
        wanted.setSampleFormat(sound.QAudioFormat.SampleFormat.Int16)
        decoder.setAudioFormat(wanted)
    timer.setSingleShot(True)
    problems: list[BaseException | str] = []
    heard, enough = 0, False

    def ready() -> None:
        nonlocal heard, enough
        while not enough and decoder.bufferAvailable():
            part = decoder.read()
            if part.frameCount() <= 0:
                continue
            heard += part.frameCount()
            timer.start(int(PATIENCE_S * 1000))  # still arriving
            try:
                enough = not hear(part)
            except Exception as exc:  # raised below: Qt can't pass it on from here
                problems.append(exc)
                enough = True
        if enough:
            loop.quit()

    def out_of_patience() -> None:
        problems.append(f"no sound for {PATIENCE_S:.0f} s")
        loop.quit()

    decoder.bufferReady.connect(ready)
    decoder.finished.connect(loop.quit)
    # QueuedConnection: a file that can't be opened may fail inside start(), before the
    # loop is running, and a quit() then would be lost
    decoder.error.connect(loop.quit, Qt.ConnectionType.QueuedConnection)
    timer.timeout.connect(out_of_patience)
    decoder.setSource(QUrl.fromLocalFile(str(path)))
    started = time.perf_counter()
    decoder.start()
    timer.start(int(PATIENCE_S * 1000))
    loop.exec()
    duration, trouble = decoder.duration(), decoder.errorString()
    decoder.stop()
    decoder.setSource(QUrl())  # lets go of the file, so it can be moved or deleted
    if problems and isinstance(problems[0], Exception):
        raise problems[0]
    if not heard or problems:
        waited = time.perf_counter() - started
        why = trouble or (problems[0] if problems else "no sound in it")
        raise SoundError(
            f"“{path.name}” isn't a recording Thicket can read.",
            detail=f"{why} ({waited:.1f} s)",
        )
    return duration


def check_ready() -> None:
    """Raises SoundError, saying why, if this PC can't read recordings at all."""
    qt_multimedia()


def read_length(path: Path) -> int:
    """How long the recording lasts, in milliseconds. Raises SoundError if no sound can be
    read from it. Only the start is decoded, so an hour-long file is as quick as a short one."""
    return max(_decode(path, lambda _part: False), 1)


def read_samples(path: Path, rate: int, hear: Callable[[bytes], bool]) -> None:
    """Give `hear` the whole recording as 16-bit mono sound, a part at a time, until it
    returns False."""
    _decode(path, lambda part: hear(bytes(part.constData())), rate)
