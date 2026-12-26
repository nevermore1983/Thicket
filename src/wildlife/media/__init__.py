"""Sound: reading recordings, and the one safe way to get at Qt's sound library.

`qt_multimedia()` must be used instead of importing PySide6.QtMultimedia (a test checks).
Qt's sound library uses FFmpeg, whose own private C library notes the program's error
output when it loads, and prints details of every file it opens there. That once ended up
inside a test's data file (config/std_handles.py says how). So before Qt can load FFmpeg:

  1. it's loaded here, while the error output points at Windows' bin, NUL;
  2. it's told to print nothing.

Either would do. If neither can be done, there's no sound rather than a risk to your data.
"""

from __future__ import annotations

import ctypes
import logging
import threading
from pathlib import Path
from types import ModuleType

from wildlife.config.std_handles import messages_discarded
from wildlife.domain.errors import SoundError

log = logging.getLogger(__name__)
FFMPEG = ("avutil", "swresample", "swscale", "avcodec", "avformat")  # each needs those before
PRINT_NOTHING = -8  # FFmpeg's AV_LOG_QUIET
_lock = threading.Lock()
_ffmpeg: list[ctypes.CDLL] = []  # loaded, and quiet


def qt_multimedia() -> ModuleType:
    """PySide6.QtMultimedia, once FFmpeg is loaded and quiet. Raises SoundError if it can't be."""
    with _lock:
        if not _ffmpeg:
            _ffmpeg.extend(_load_quietly())
    from PySide6 import QtMultimedia

    return QtMultimedia


def _load_quietly() -> list[ctypes.CDLL]:
    import PySide6

    qt = Path(PySide6.__file__).parent
    folders = (qt, qt.parent)  # beside Qt, or one up in the packaged app
    try:
        with messages_discarded():
            loaded = []
            for name in FFMPEG:
                (path,) = next(f for d in folders if (f := list(d.glob(f"{name}-*.dll"))))
                loaded.append(ctypes.CDLL(str(path)))
        avutil = loaded[0]
        avutil.av_log_set_level(PRINT_NOTHING)
        if avutil.av_log_get_level() != PRINT_NOTHING:
            raise OSError("FFmpeg wouldn't be quiet")
    except (OSError, ValueError, AttributeError, StopIteration) as exc:
        raise SoundError(
            "Thicket's sound files are missing or damaged, so recordings can't be read or "
            "played. Installing Thicket again should put them back.",
            detail=f"FFmpeg in {qt}: {exc!r}",
        ) from exc
    log.info("Sound library loaded")
    return loaded
