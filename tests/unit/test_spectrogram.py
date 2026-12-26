"""The picture of a recording (media/spectrogram.py), from made-up sound. No file is read."""

from itertools import pairwise

import numpy as np
import pytest

from wildlife.media.spectrogram import COLUMNS, RATE, ROWS, STEP, TOP_HZ, Columns, shades


def picture(sound: np.ndarray, part: int = 5000) -> np.ndarray:
    columns = Columns()
    for at in range(0, len(sound), part):
        columns.add(sound[at : at + part])
    return shades(columns.finish())


def tone(hertz: float, seconds: float, loudness: int = 8000) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return (np.sin(2 * np.pi * hertz * t) * loudness).astype(np.int16)


@pytest.mark.parametrize("hertz", [1000, 4000, 11000])
def test_a_note_is_drawn_at_its_height(hertz):
    drawn = picture(tone(hertz, 1)).astype(int)
    row = int(drawn.sum(axis=1).argmax())
    assert abs((ROWS - row) / ROWS * TOP_HZ - hertz) < 100
    assert drawn[row].min() >= 250 and np.median(drawn) == 0  # strong on a blank background


def test_time_runs_left_to_right():
    quiet = np.zeros(RATE, np.int16)
    drawn = picture(np.concatenate([quiet, quiet, tone(5000, 1), quiet])).astype(int)
    loud = np.flatnonzero(drawn.max(axis=0) > 128) / drawn.shape[1]
    assert abs(loud.min() - 0.5) < 0.02 and abs(loud.max() - 0.75) < 0.02


@pytest.mark.parametrize("seconds", [0.3, 3, 8.6, 9, 30, 100])
def test_the_picture_keeps_a_sensible_width(seconds):
    drawn = picture(tone(3000, seconds), part=100_000)
    pieces = (int(seconds * RATE) - 512) // STEP + 1
    assert drawn.shape[0] == ROWS
    assert drawn.shape[1] == pieces if pieces < 2 * COLUMNS else drawn.shape[1] <= 2 * COLUMNS
    assert drawn.shape[1] >= min(pieces, COLUMNS)


def test_events_stay_in_place_in_a_long_recording():
    """Columns are merged as the recording goes on; that mustn't shift anything."""
    sound = np.zeros(120 * RATE, np.int16)
    for second in (10, 60, 110):
        sound[second * RATE : (second + 1) * RATE] = tone(5000, 1)
    for part in (999, 48_000, 1_000_000):
        drawn = picture(sound, part).astype(int)
        loud = np.flatnonzero(drawn.max(axis=0) > 128) / drawn.shape[1] * 120
        starts = [loud[0], *(b for a, b in pairwise(loud) if b - a > 5)]
        assert np.allclose(starts, [10, 60, 110], atol=0.3), (part, starts)


def test_silence_is_blank_and_quiet_sound_isnt():
    assert picture(np.zeros(RATE, np.int16)).max() == 0
    assert picture(tone(5000, 1, loudness=60)).max() == 255


def test_a_click_too_short_for_one_piece():
    assert picture(tone(3000, 0.005)).shape == (ROWS, 1)
    assert picture(np.zeros(1, np.int16)).shape == (ROWS, 1)


def test_wind_doesnt_wash_out_the_birds():
    """A deep rumble a thousand times stronger than the song: the song is still strong."""
    rumble = tone(100, 2, loudness=25_000)
    song = np.concatenate([np.zeros(RATE, np.int16), tone(5000, 1, loudness=800)])
    drawn = picture(rumble + song).astype(int)
    row = ROWS - round(5000 / TOP_HZ * ROWS)
    right = drawn[row - 2 : row + 3, -150:].max(axis=0)
    assert np.median(right) > 200
