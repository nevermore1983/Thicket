"""The app build bundles Python's own OpenSSL, and nothing else's (scripts/build_exe.py)."""

import os
import sys
from pathlib import Path

import PySide6
import pytest

from wildlife import media
from wildlife.domain.errors import SoundError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_exe  # noqa: E402

SSL, CRYPTO = "libssl-3-x64.dll", "libcrypto-3-x64.dll"


def _python_and_app(tmp_path, app_files):
    """A pretend Python DLL folder with its own OpenSSL, and an app folder holding app_files."""
    own, dist = tmp_path / "DLLs", tmp_path / "dist"
    (dist / "_internal").mkdir(parents=True)
    own.mkdir()
    (own / SSL).write_bytes(b"python's libssl 3.5.10")
    (own / CRYPTO).write_bytes(b"python's libcrypto 3.5.10")
    for name, data in app_files.items():
        (dist / "_internal" / name).write_bytes(data)
    return dist, own


def test_pythons_own_openssl_passes(tmp_path):
    dist, own = _python_and_app(
        tmp_path, {SSL: b"python's libssl 3.5.10", CRYPTO: b"python's libcrypto 3.5.10"}
    )
    assert build_exe.openssl_problems(dist, own) == []


def test_openssl_from_elsewhere_with_the_same_name_is_caught(tmp_path):
    # What PyInstaller's Qt support did with Git's copy on PATH
    dist, own = _python_and_app(
        tmp_path, {SSL: b"git's libssl 3.5.6", CRYPTO: b"python's libcrypto 3.5.10"}
    )
    problems = build_exe.openssl_problems(dist, own)
    assert len(problems) == 1
    assert SSL in problems[0]


def test_an_extra_openssl_python_doesnt_have_is_caught(tmp_path):
    dist, own = _python_and_app(
        tmp_path,
        {
            SSL: b"python's libssl 3.5.10",
            CRYPTO: b"python's libcrypto 3.5.10",
            "libssl-3.dll": b"another libssl",
        },
    )
    assert ["libssl-3.dll" in p for p in build_exe.openssl_problems(dist, own)] == [True]


def test_no_openssl_at_all_is_caught(tmp_path):
    dist, own = _python_and_app(tmp_path, {})
    assert build_exe.openssl_problems(dist, own) != []


def test_pyinstaller_looks_in_pythons_own_folder_first(monkeypatch):
    runs = []
    monkeypatch.setattr(build_exe, "version_file", lambda: Path("version.txt"))
    monkeypatch.setattr(build_exe.subprocess, "run", lambda cmd, **kw: runs.append(kw))
    build_exe.run_pyinstaller()
    first = runs[0]["env"]["PATH"].split(os.pathsep)[0]
    assert first == str(build_exe.python_dlls())
    # This Python (uv's own, as releases use) keeps its OpenSSL there
    assert (build_exe.python_dlls() / SSL).is_file()


@pytest.mark.parametrize("packaged", [False, True])
def test_ffmpeg_is_found_beside_qt_or_one_folder_up(tmp_path, monkeypatch, packaged):
    """PyInstaller moves FFmpeg out of PySide6's folder, to the one above."""
    (tmp_path / "PySide6").mkdir()
    folder = tmp_path if packaged else tmp_path / "PySide6"
    for name in media.FFMPEG:
        (folder / f"{name}-1.dll").touch()
    asked = []

    class Library:
        av_log_set_level = staticmethod(lambda level: None)
        av_log_get_level = staticmethod(lambda: media.PRINT_NOTHING)

    monkeypatch.setattr(PySide6, "__file__", str(tmp_path / "PySide6" / "__init__.py"))
    monkeypatch.setattr(media.ctypes, "CDLL", lambda path: asked.append(Path(path)) or Library())
    media._load_quietly()
    assert asked == [folder / f"{name}-1.dll" for name in media.FFMPEG]


def test_without_ffmpeg_theres_no_sound_rather_than_a_risk(tmp_path, monkeypatch):
    monkeypatch.setattr(PySide6, "__file__", str(tmp_path / "PySide6" / "__init__.py"))
    with pytest.raises(SoundError) as problem:
        media._load_quietly()
    assert "missing or damaged" in problem.value.user_message


def test_the_smoke_test_needs_the_sqlite_openssl_and_world_map_checks():
    log = "\n".join(
        [
            "Smoke test: catalogue 2026.11, 40,104 taxa, first Animalia",
            "Smoke test: RAW ok (LibRaw 0.21.4, numpy 2.3.5)",
            "Smoke test: SQLite 3.55.0, page list ok",
            "Smoke test: OpenSSL 3.5.10 1 Dec 2026, as Python was built for",
            "Smoke test: world map tiles ok (the whole world in 18,822 bytes)",
            "Smoke test: sound ok (1000 ms read, 11 formats, played to 50 ms)",
            "Smoke test: icon ok",
            "Smoke test: map ready",
            "Smoke test OK",
        ]
    )
    assert build_exe.smoke_log_ok(0, log) == (True, "map drawn")
    without_openssl = log.replace("Smoke test: OpenSSL", "Something else")
    assert build_exe.smoke_log_ok(0, without_openssl)[0] is False
    without_world_map = log.replace("Smoke test: world map", "Something else")
    assert build_exe.smoke_log_ok(0, without_world_map)[0] is False
    without_sound = log.replace("Smoke test: sound", "Something else")
    assert build_exe.smoke_log_ok(0, without_sound)[0] is False
