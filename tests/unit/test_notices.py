"""The packaged app must credit everything it bundles (scripts/notices.py)."""

import ctypes
import importlib.metadata as md
import re
import sys
from pathlib import Path

from packaging.requirements import Requirement

from wildlife import media

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import notices  # noqa: E402


def _normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _runtime_packages(name: str, seen: set[str]) -> set[str]:
    """Every package `name` needs at run time, following their own requirements."""
    for line in md.requires(name) or []:
        requirement = Requirement(line)
        if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
            continue  # an optional extra, or not for this Python / Windows
        dep = _normal(requirement.name)
        if dep not in seen:
            seen.add(dep)
            _runtime_packages(dep, seen)
    return seen


def test_every_bundled_package_is_credited():
    bundled = _runtime_packages("wildlife", set())
    assert bundled <= notices.PYTHON_PACKAGES, bundled - notices.PYTHON_PACKAGES


def test_notices_and_licence_texts_are_written(tmp_path):
    copied = notices.write(tmp_path)
    text = (tmp_path / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
    for c in notices.components():
        assert c.name in text
    assert copied >= 10
    lgpl = (tmp_path / "licenses" / "Qt" / "LGPL-3.0.txt").read_text(encoding="utf-8")
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in lgpl and "Version 3" in lgpl
    gpl = (tmp_path / "licenses" / "Qt" / "GPL-3.0.txt").read_text(encoding="utf-8")
    assert gpl.lstrip().startswith("GNU GENERAL PUBLIC LICENSE")
    assert "END OF TERMS AND CONDITIONS" in gpl
    assert "Natural History Museum" in text  # the species list's required attribution
    assert "UK occurrence records published under CC0 or CC BY 4.0" in text  # docs/39
    assert "Natural Earth (the offline world map) 5.1.2" in text  # read from the tiles file


def test_ffmpeg_is_the_version_and_licence_we_say():
    """The GPL parts of FFmpeg, or its 'nonfree' ones, would need other terms."""
    media.qt_multimedia()  # loads it, as Thicket does
    library = media._ffmpeg[0]
    said = {}
    for name in ("av_version_info", "avutil_license", "avutil_configuration"):
        function = getattr(library, name)
        function.restype = ctypes.c_char_p
        said[name] = function().decode()
    assert said["av_version_info"].removeprefix("n") == notices.FFMPEG_VERSION
    assert said["avutil_license"] == "LGPL version 2.1 or later"
    assert "--enable-gpl" not in said["avutil_configuration"]
    assert "--enable-nonfree" not in said["avutil_configuration"]


def test_the_parts_of_python_its_own_licence_leaves_out_are_credited(tmp_path):
    """uv's Python (python-build-standalone) bundles OpenSSL and libffi, but its
    LICENSE.txt doesn't include their licences, as python.org's does."""
    notices.write(tmp_path)
    licences = tmp_path / "licenses"
    apache = (licences / "OpenSSL" / "Apache-2.0.txt").read_text(encoding="utf-8")
    assert apache.lstrip().startswith("Apache License") and "Version 2.0" in apache
    assert apache.rstrip().endswith("END OF TERMS AND CONDITIONS")
    libffi = (licences / "libffi" / "libffi-LICENSE.txt").read_text(encoding="utf-8")
    assert libffi.startswith("libffi - Copyright") and "Permission is hereby granted" in libffi
    text = (tmp_path / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
    assert "OpenSSL (part of Python) 3." in text
