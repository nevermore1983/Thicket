"""Sound file rules: which files are taken, and when their names say they were recorded."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from wildlife.domain.sound_files import (
    date_from_comment,
    date_from_mac_seconds,
    date_from_name,
    is_sound,
)


def local(moment: datetime) -> str:
    return moment.astimezone().strftime("%Y-%m-%d %H:%M:%S")


def test_which_files_are_sound():
    assert is_sound("chiffchaff.WAV") and is_sound("a.b.m4a") and is_sound("song.opus")
    assert not is_sound("photo.jpg") and not is_sound("clip.mp4") and not is_sound("wav")


@pytest.mark.parametrize(
    ("name", "when"),
    [
        ("20260503_051200.WAV", "2026-05-03 05:12:00"),  # AudioMoth
        ("20260503_051200T.WAV", "2026-05-03 05:12:00"),  # AudioMoth, started by a sound
        ("SMA01234_20260503_051200.wav", "2026-05-03 05:12:00"),  # Song Meter
        ("2026-05-03 05_12_30 dawn.wav", "2026-05-03 05:12:30"),
        ("2026-05-03_05-12.mp3", "2026-05-03 05:12:00"),
        ("2026.05.03 05.12.30.m4a", "2026-05-03 05:12:30"),
        ("Voice 260503_051200.m4a", "2026-05-03 05:12:00"),  # Samsung
        ("260503_051200.WAV", "2026-05-03 05:12:00"),  # field recorders
        ("VID_20260503_051200.m4a", "2026-05-03 05:12:00"),
        ("ZOOM0001.wav", None),
        ("20260503_0001.wav", None),  # a counter, not a minute past midnight
        ("20260503.wav", None),  # a date with no time
        ("2026-05-03 12 chiffchaffs.wav", None),
        ("20261345_051200.wav", None),  # no such date
        ("20260503_256199.wav", None),  # no such time
        ("18990101_000000.wav", None),
        ("120260503_051200.wav", None),  # part of a longer number
        ("chiffchaff.wav", None),
    ],
)
def test_dates_in_names(name, when):
    assert date_from_name(name) == when


def test_a_pixels_name_is_utc():
    moment = datetime(2026, 5, 3, 4, 12, 0, tzinfo=UTC)
    assert date_from_name("PXL_20260503_041200123.m4a") == local(moment)


@pytest.mark.parametrize(
    ("zone", "hours"),
    [("UTC", 0), ("UTC+1", 1), ("UTC-3:30", -3.5), ("UTC+05:45", 5.75), ("UTC-10", -10)],
)
def test_an_audiomoths_note_gives_its_time_zone(zone, hours):
    note = f"Recorded at 04:12:00 03/05/2026 ({zone}) by AudioMoth 0123456789ABCDEF at medium gain"
    moment = datetime(2026, 5, 3, 4, 12, tzinfo=timezone(timedelta(hours=hours)))
    assert date_from_comment(note) == local(moment)


@pytest.mark.parametrize(
    "note",
    [
        "",
        "Recorded in the garden",
        "Recorded at 04:12:00 33/05/2026 (UTC) by AudioMoth",
        "Recorded at 04:12:00 03/05/2026 (UTC+99) by AudioMoth",
        "Recorded at 04:12:00 03/05/0001 (UTC) by AudioMoth",
    ],
)
def test_notes_that_say_nothing_useful(note):
    assert date_from_comment(note) is None


def test_an_m4as_date_counts_from_1904():
    moment = datetime(2026, 5, 3, 4, 12, tzinfo=UTC)
    seconds = int((moment - datetime(1904, 1, 1, tzinfo=UTC)).total_seconds())
    assert date_from_mac_seconds(seconds) == local(moment)
    assert date_from_mac_seconds(0) is None  # it doesn't say
    assert date_from_mac_seconds(5) is None and date_from_mac_seconds(2**63) is None
