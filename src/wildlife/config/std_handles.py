"""Where error messages printed by other people's libraries end up. It must never be in one
of Thicket's own files.

Windows gives a program numbers ("handles") for its output and error messages. Some
libraries keep a private note of those numbers when they load. If the number is later
closed, Windows can give it to the next file that's opened, and the library's messages are
then written into that file. FFmpeg did exactly this to a test's data file: "Input #0,
wav, from ..." in the middle of it (docs/43, section 11). A program can also be started
with numbers that mean nothing, which come to mean something later.

The cure is to have the numbers point at "NUL", Windows' bin, with a handle that's never
closed, whenever such a library loads.
"""

from __future__ import annotations

import contextlib
import sys
from collections.abc import Iterator

_OUTPUT, _ERROR = -11, -12  # Windows' names for the two handles
_nul: int | None = None  # open for as long as the program runs


def _windows():
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetStdHandle.argtypes, k.GetStdHandle.restype = (wintypes.DWORD,), wintypes.HANDLE
    k.SetStdHandle.argtypes = (wintypes.DWORD, wintypes.HANDLE)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = (
        *(wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID),
        *(wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE),
    )
    return k


def _point(k, which: int, handle: int | None) -> None:
    k.SetStdHandle(which & 0xFFFFFFFF, handle)


def _nul_handle(k) -> int:
    global _nul
    if _nul is None:
        read_write, share_all, open_existing = 0xC0000000, 7, 3
        handle = k.CreateFileW("NUL", read_write, share_all, None, open_existing, 0, None)
        if handle in (None, 2**64 - 1, 2**32 - 1):
            raise OSError("Windows' NUL couldn't be opened")
        _nul = handle
    return _nul


def discard_library_messages() -> None:
    """For the installed app, which has no window to print in: from now on, nothing a
    library prints goes anywhere. Called before any file is opened. (Thicket's own messages
    go to its log file, which doesn't use these.)"""
    if sys.platform == "win32":
        k = _windows()
        for which in (_OUTPUT, _ERROR):
            _point(k, which, _nul_handle(k))


@contextlib.contextmanager
def messages_discarded() -> Iterator[None]:
    """A library loaded inside this remembers NUL, not the real output."""
    if sys.platform != "win32":
        yield
        return
    k = _windows()
    before = {w: k.GetStdHandle(w & 0xFFFFFFFF) for w in (_OUTPUT, _ERROR)}
    for which in before:
        _point(k, which, _nul_handle(k))
    try:
        yield
    finally:
        for which, handle in before.items():
            _point(k, which, handle)
