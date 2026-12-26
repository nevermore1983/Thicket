"""Rules about sound files themselves: which Thicket takes, how big they may be, and what
a file's name or its recorder's own notes say about when it was made.

Sound files have no standard place for the date, unlike a photo's EXIF, so what's found is
a suggestion you can change. Pure functions on names and text: no file is opened here.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from wildlife.domain.photo_files import date_from_name as phone_date

SOUND_SUFFIXES = (
    ".wav",
    ".mp3",
    ".m4a",
    ".aac",
    ".flac",
    ".ogg",
    ".oga",
    ".opus",
    ".aiff",
    ".aif",
    ".amr",
)
ASK_BYTES = 100 * 1024 * 1024  # bigger than this, Thicket asks first (about 18 minutes of WAV)
MAX_BYTES = 500 * 1024 * 1024  # and never more than this: every backup folder keeps a copy
STAMP = "%Y-%m-%d %H:%M:%S"

# 20260503_051200, 2026-05-03 05.12.00, 2026-05-03_05-12. A time without separators needs
# its seconds: in "20260503_0001" the last part is a counter, not a minute past midnight.
_DATED = re.compile(
    r"(?<!\d)(\d{4})([-_.]?)(\d{2})\2(\d{2})[ T_-]{1,3}"
    r"(?:(\d{2})(\d{2})(\d{2})|(\d{2})[-_.:](\d{2})(?:[-_.:](\d{2}))?)(?!\d)"
)
# "Voice 260503_051200" (Samsung phones), and field recorders' "260503_051200"
_SHORT = re.compile(r"^(?:Voice[ _])?(\d{2})(\d{2})(\d{2})[_-](\d{2})(\d{2})(\d{2})$", re.I)
# An AudioMoth's note in its WAV files: "Recorded at 04:12:00 03/05/2026 (UTC) by AudioMoth"
_AUDIOMOTH = re.compile(
    r"Recorded at (\d{2}):(\d{2}):(\d{2})(?:\.\d+)? (\d{2})/(\d{2})/(\d{4}) "
    r"\(UTC(?:([+-])(\d{1,2})(?::(\d{2}))?)?\)"
)


def is_sound(path: Path | str) -> bool:
    return str(path).lower().endswith(SOUND_SUFFIXES)


def _stamp(*parts: str | int | None) -> str | None:
    """'YYYY-MM-DD HH:MM:SS' from year, month, day, hour, minute and second, or None if
    there's no such moment (or it's too far off to be when something was recorded)."""
    try:
        moment = datetime(*(int(p or 0) for p in parts))
    except ValueError:
        return None
    return moment.strftime(STAMP) if 1990 <= moment.year <= 2100 else None


def to_local(moment: datetime) -> str | None:
    """A moment that knows its time zone, as this PC's clock would have shown it."""
    try:
        local = moment.astimezone()
    except (OSError, OverflowError, ValueError):  # Windows can't place it: a nonsense date
        return None
    return _stamp(local.year, local.month, local.day, local.hour, local.minute, local.second)


def date_from_name(name: str) -> str | None:
    """'YYYY-MM-DD HH:MM:SS' if a sound file's name holds a full date and time, else None.
    Read as clock time, except for a Pixel's PXL_ names, which are known to be UTC."""
    if found := phone_date(name):
        return found
    stem = Path(name).stem
    if m := _DATED.search(stem):
        return _stamp(m[1], m[3], m[4], m[5] or m[8], m[6] or m[9], m[7] or m[10])
    if m := _SHORT.match(stem):
        return _stamp(2000 + int(m[1]), *m.groups()[1:])
    return None


def date_from_comment(text: str) -> str | None:
    """When an AudioMoth recorded a file, from the note it writes inside, which gives the
    time zone (its file names don't). As this PC's clock would have shown it."""
    m = _AUDIOMOTH.search(text)
    if m is None:
        return None
    ahead = timedelta(hours=int(m[8] or 0), minutes=int(m[9] or 0))
    try:
        zone = timezone(-ahead if m[7] == "-" else ahead)
        clock = (int(m[i]) for i in (1, 2, 3))
        moment = datetime(int(m[6]), int(m[5]), int(m[4]), *clock, tzinfo=zone)
    except ValueError:
        return None
    return to_local(moment)


def date_from_mac_seconds(seconds: int) -> str | None:
    """When an M4A says it was made: seconds since 1904, in UTC. 0 means it doesn't say."""
    if seconds <= 0:
        return None
    try:
        return to_local(datetime(1904, 1, 1, tzinfo=UTC) + timedelta(seconds=seconds))
    except OverflowError:
        return None
