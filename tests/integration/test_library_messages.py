"""What other people's libraries print must never end up in one of Thicket's own files.

FFmpeg notes the number (handle) of the error output when it loads. If that number later
means another file, its messages go there: it damaged a test's data file that way (docs/43,
section 11). Both ways it can happen are replayed here, each in a program of its own.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
TONE = ROOT / "tests" / "fixtures" / "sounds" / "tone.wav"
PROGRAM = """
import ctypes, sys
from ctypes import wintypes
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from wildlife import media
from wildlife.media.sound_reader import read_length

how, safeguard, folder, tone = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
k = ctypes.WinDLL("kernel32")
k.SetStdHandle.argtypes = (wintypes.DWORD, wintypes.HANDLE)
k.CloseHandle.argtypes = (wintypes.HANDLE,)
k.CreateFileW.restype = wintypes.HANDLE
k.CreateFileW.argtypes = (wintypes.LPCWSTR, *[wintypes.DWORD] * 2, wintypes.LPVOID,
                          *[wintypes.DWORD] * 2, wintypes.HANDLE)
def opened(name):
    return k.CreateFileW(str(folder / name), 0xC0000000, 7, None, 4, 0x80, None)
def read():
    app = QCoreApplication.instance() or QCoreApplication([])
    media.qt_multimedia()
    if safeguard == "handles":  # FFmpeg prints after all: only where it prints to saves us
        media._ffmpeg[0].av_log_set_level(32)
    read_length(tone)

ERROR = -12 & 0xFFFFFFFF
if safeguard == "quiet":  # FFmpeg notes the real number: only its silence saves us
    import contextlib
    media.messages_discarded = contextlib.nullcontext
if how == "closed":  # the error output closes after FFmpeg has loaded
    number = opened("messages.txt")
    k.SetStdHandle(ERROR, number)
    read()
    k.CloseHandle(number)
    tries = [opened("data.db")]
    while tries[-1] != number and len(tries) < 5000:
        tries.append(opened("data.db"))
    assert tries[-1] == number, "Windows didn't use the number again"
else:  # Thicket was started with a number that means nothing, until the data file gets it
    k.SetStdHandle(ERROR, opened("data.db"))
read()
print("read it")
"""


@pytest.mark.skipif(sys.platform != "win32", reason="about Windows' handles")
@pytest.mark.parametrize("safeguard", ["quiet", "handles"])
@pytest.mark.parametrize("how", ["closed", "stale"])
def test_each_safeguard_keeps_ffmpeg_out_of_the_data_file(tmp_path, how, safeguard):
    (tmp_path / "data.db").touch()
    done = subprocess.run(
        [sys.executable, "-c", PROGRAM, how, safeguard, str(tmp_path), str(TONE)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert "read it" in done.stdout, done.stderr
    assert (tmp_path / "data.db").read_bytes() == b""


@pytest.mark.skipif(sys.platform != "win32", reason="about Windows' handles")
def test_the_installed_app_discards_them_from_the_start(tmp_path):
    program = (
        "import ctypes, sys\n"
        "from wildlife.config.std_handles import discard_library_messages\n"
        "k = ctypes.WinDLL('kernel32'); k.GetStdHandle.restype = ctypes.c_void_p\n"
        "before = [k.GetStdHandle(n & 0xFFFFFFFF) for n in (-11, -12)]\n"
        "discard_library_messages()\n"
        "after = [k.GetStdHandle(n & 0xFFFFFFFF) for n in (-11, -12)]\n"
        "k.GetFileType.argtypes = (ctypes.c_void_p,)\n"
        "print(before != after, after[0] == after[1], k.GetFileType(after[0]))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", program], capture_output=True, text=True, timeout=60
    )
    assert done.stdout.split() == ["True", "True", "2"], done.stderr  # 2: a device, not a file


def test_qts_sound_library_is_only_used_through_the_safe_way():
    direct = re.compile(r"PySide6\.QtMultimedia\b|PySide6 import .*QtMultimedia")
    sources = (ROOT / "src" / "wildlife").rglob("*.py")
    users = [p for p in sources if direct.search(p.read_text(encoding="utf-8"))]
    assert [p.parent.name for p in users] == ["media"] and users[0].name == "__init__.py"
