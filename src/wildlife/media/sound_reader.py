"""Is this file really sound, and how long does it last? Asked of Qt's own sound reader.

This is the one module outside the screens that uses Qt. The services are plain Python, so
`SoundService` is handed `read_length` rather than importing Qt itself, and Qt's sound
library (20 MB, a tenth of a second to load) is only loaded when a recording is read.
No speakers are needed: the sound is decoded, never played.
"""

from __future__ import annotations

import time
from pathlib import Path

from wildlife.domain.errors import SoundError

PATIENCE_S = 20.0  # without any sound arriving: a drive that has gone, or a stuck reader


def read_length(path: Path) -> int:
    """How long the recording lasts, in milliseconds. Raises SoundError if no sound can be
    read from it. Only the start is decoded, so an hour-long file is as quick as a short one.

    Runs on any thread: it waits in an event loop of its own."""
    from PySide6.QtCore import QEventLoop, QTimer, QUrl
    from PySide6.QtMultimedia import QAudioDecoder

    decoder, loop = QAudioDecoder(), QEventLoop()
    heard: list[int] = []  # samples in the first part that has any
    timer = QTimer()
    timer.setSingleShot(True)

    def ready() -> None:
        frames = decoder.read().frameCount()
        if frames > 0:
            heard.append(frames)
            loop.quit()

    decoder.bufferReady.connect(ready)
    decoder.finished.connect(loop.quit)
    # QueuedConnection: a file that can't be opened may fail inside start(), before the
    # loop is running, and a quit() then would be lost
    from PySide6.QtCore import Qt

    decoder.error.connect(loop.quit, Qt.ConnectionType.QueuedConnection)
    timer.timeout.connect(loop.quit)
    decoder.setSource(QUrl.fromLocalFile(str(path)))
    started = time.perf_counter()
    decoder.start()
    timer.start(int(PATIENCE_S * 1000))
    loop.exec()
    duration, problem = decoder.duration(), decoder.errorString()
    decoder.stop()
    decoder.setSource(QUrl())  # lets go of the file, so it can be moved or deleted
    if not heard:
        waited = time.perf_counter() - started
        raise SoundError(
            f"“{path.name}” isn't a recording Thicket can read.",
            detail=f"{problem or 'no sound in it'} ({waited:.1f} s)",
        )
    return max(duration, 1)
