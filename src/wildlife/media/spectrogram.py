"""A picture of a recording: time runs left to right, high notes are at the top, and louder
sounds are stronger. Many birds can be recognised by the shapes (docs/43, section 1).

The sound is cut into short overlapping pieces, and a Fourier transform gives how loud each
pitch is in each piece. A recording can last hours, so its pieces are never all kept: when
there are twice as many columns as the picture needs, each pair is averaged into one.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np

from wildlife.media.sound_reader import read_samples

RATE = 24_000  # samples a second: enough for pitches up to 12 kHz, above nearly all birds
TOP_HZ = RATE // 2
PIECE = 512  # samples: 21 ms, long enough to tell notes 47 Hz apart
STEP = 128  # a new piece every 5 ms
ROWS = PIECE // 2
COLUMNS = 800  # at least this many once the recording is long enough, and under twice it
BATCH = 256 * STEP  # samples worked on at once
LOWEST_ROW = 6  # under 300 Hz it's wind and traffic: drawn, but not used to set the strength
RANGE_DB = (30.0, 60.0)  # from blank to strongest: the least and the most
SILENT_DB = 20.0  # what the last bit of a 16-bit sample gives: nothing to see below it


class Columns:
    """The picture's columns so far, from sound given a part at a time."""

    def __init__(self) -> None:
        self._window = np.hanning(PIECE).astype(np.float32)
        self._waiting: list[np.ndarray] = []  # samples not worked on yet
        self._waiting_size = 0
        self._loose = np.zeros((0, ROWS), np.float32)  # pieces that don't fill a column yet
        self._done = np.zeros((0, ROWS), np.float32)
        self._pieces_each = 1  # in every column

    def add(self, samples: np.ndarray) -> None:
        self._waiting.append(samples)
        self._waiting_size += samples.size
        if self._waiting_size >= BATCH + PIECE:
            self._work()

    def _work(self) -> None:
        sound = np.concatenate(self._waiting)
        count = max(0, (sound.size - PIECE) // STEP + 1)
        if count:
            pieces = np.lib.stride_tricks.sliding_window_view(sound, PIECE)[: count * STEP : STEP]
            spectrum = np.fft.rfft(pieces * self._window, axis=1)[:, 1:]  # without 0 Hz
            loudness = (spectrum.real**2 + spectrum.imag**2).astype(np.float32)
            self._loose = np.concatenate([self._loose, loudness])
            self._gather()
        rest = sound[count * STEP :]
        self._waiting, self._waiting_size = [rest], rest.size

    def _gather(self) -> None:
        each = self._pieces_each
        full = len(self._loose) // each
        if full:
            new = self._loose[: full * each].reshape(full, each, ROWS).mean(axis=1)
            self._loose = self._loose[full * each :]
            self._done = np.concatenate([self._done, new])
        while len(self._done) >= 2 * COLUMNS:
            pairs = len(self._done) // 2
            if len(self._done) % 2:  # an odd one out goes back to waiting for its partner
                odd = np.repeat(self._done[-1:], self._pieces_each, axis=0)
                self._loose = np.concatenate([odd, self._loose])
            self._done = self._done[: pairs * 2].reshape(pairs, 2, ROWS).mean(axis=1)
            self._pieces_each *= 2

    def finish(self) -> np.ndarray:
        """Loudness by column, then by pitch from low to high."""
        if self._waiting_size and not len(self._done) and self._waiting_size < PIECE:
            self._waiting.append(np.zeros(PIECE - self._waiting_size, np.int16))
        if self._waiting:
            self._work()
        if len(self._loose):  # the last, part-filled column
            self._done = np.concatenate([self._done, self._loose.mean(axis=0, keepdims=True)])
            self._loose = self._loose[:0]
        return self._done


def shades(loudness: np.ndarray) -> np.ndarray:
    """The picture: 0 (blank) to 255 (loudest), high notes in the first row.

    Quiet and loud recordings both use the whole range: blank is the usual background,
    and the strongest is the loudest that isn't a one-off click."""
    decibels = 10 * np.log10(loudness.T[::-1] + 10 ** (SILENT_DB / 10))
    heard = decibels[: ROWS - LOWEST_ROW]
    least, most = RANGE_DB
    loudest = max(float(np.percentile(heard, 99.8)), SILENT_DB + least)
    blank = min(max(float(np.median(heard)), loudest - most), loudest - least)
    return (np.clip((decibels - blank) / (loudest - blank), 0, 1) * 255).astype(np.uint8)


def spectrogram(path: Path, stop: Callable[[], bool] = lambda: False) -> np.ndarray | None:
    """The recording's picture, or None if `stop` said to give up part way (the panel it's
    for has closed). Raises SoundError if the recording can't be read."""
    columns = Columns()

    def hear(part: bytes) -> bool:
        columns.add(np.frombuffer(part, np.int16))
        return not stop()

    read_samples(path, RATE, hear)
    return None if stop() else shades(columns.finish())
