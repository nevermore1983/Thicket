"""Recordings on the screens: the sighting form, the player and its picture, the filter and
the recycle bin. Nothing is ever heard, and no speakers are needed (GitHub's machines have
none): the players' sound goes nowhere, except in one test, where it's muted."""

import math
import shutil
import struct
import time
import wave
from datetime import date
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent, QImage
from PySide6.QtWidgets import QFileDialog, QMessageBox, QPushButton

from helpers import jpeg_with_gps, taxon_id
from wildlife.domain.codes import Evidence
from wildlife.domain.filters import SightingFilter
from wildlife.domain.models import SightingDraft
from wildlife.media import qt_multimedia
from wildlife.ui import accessibility
from wildlife.ui.components import sound_player
from wildlife.ui.components.sound_player import SoundPlayer
from wildlife.ui.pages.settings_page import RecycleBinDialog
from wildlife.ui.panels import editor_sounds

SAMPLES = Path(__file__).parents[1] / "fixtures" / "sounds"
REALLY_OPEN, REAL_SPEAKERS = SoundPlayer._open, sound_player.speakers


@pytest.fixture(autouse=True)
def silent(monkeypatch):
    def unplugged(self, at):
        REALLY_OPEN(self, at)
        self._player.setAudioOutput(None)

    monkeypatch.setattr(SoundPlayer, "_open", unplugged)
    monkeypatch.setattr(sound_player, "speakers", qt_multimedia().QAudioDevice)
    yield
    SoundPlayer._playing = None


@pytest.fixture
def speakers_here(qapp):
    return REAL_SPEAKERS() or pytest.skip("this PC has no speakers or headphones")


def tone(path: Path, seconds: float = 6, pitch: int = 6000) -> Path:
    rate = 24000
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        one = [int(9000 * math.sin(2 * math.pi * pitch * i / rate)) for i in range(rate // 10)]
        w.writeframes(struct.pack(f"<{len(one)}h", *one) * int(seconds * 10))
    return path


def sighting_with(ctx, *files, day=date(2026, 5, 3)):
    s = ctx.sightings.save(SightingDraft(taxon_id(ctx, "Erithacus rubecula"), day)).sighting
    sounds = ctx.sounds.add_files(files).sounds
    ctx.sounds.attach(s.id, [x.id for x in sounds])
    return s


def open_form(window, sighting=None):
    if sighting:
        window.edit_sighting(sighting.id)
    else:
        window.add_sighting_of(taxon_id(window.ctx, "Erithacus rubecula"))
    return window.panel.current()


def added(qtbot, form):
    qtbot.waitUntil(lambda: not form._adding_sounds and not form._adding_photos, timeout=20_000)


def players(window) -> list[SoundPlayer]:
    return window.panel.current().findChildren(SoundPlayer)


# ---- the form ------------------------------------------------------------------------------
def test_adding_a_recording_fills_in_the_form(window, qtbot, tmp_path, monkeypatch):
    first = tone(tmp_path / "20260503_051200.wav", 2)
    later = tone(tmp_path / "20260503_063000.wav", 3)
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *a: ([str(later), str(first)], ""))
    form = open_form(window)
    qtbot.keyClick(form._sound_zone, Qt.Key.Key_Return)  # as a click does
    assert not form.save_btn.isEnabled() and form.save() is None  # not until they're in
    added(qtbot, form)
    assert form.date.date().toPython() == date(2026, 5, 3) and form.time.text() == "05:12"
    assert Evidence(form.evidence.currentData()) is Evidence.HEARD
    note = form._photo_note.text()
    assert "from the file name" in note and "evidence to Heard" in note
    result = form.save()
    sounds = window.ctx.sounds.for_sighting(result.sighting.id)
    assert [s.original_name for s in sounds] == ["20260503_063000.wav", "20260503_051200.wav"]
    assert result.sighting.evidence is Evidence.HEARD


def test_what_you_set_yourself_is_kept(window, qtbot, tmp_path):
    form = open_form(window)
    form.date.setDate(form.date.date().addDays(-1))
    day = form.date.date()
    form.evidence.setCurrentIndex(form.evidence.findData(Evidence.SEEN))
    form.evidence.activated.emit(form.evidence.currentIndex())  # chosen by hand
    form._add_sound_files([tone(tmp_path / "20260503_051200.wav", 1)])
    added(qtbot, form)
    assert form.date.date() == day and len(form._sounds) == 1
    assert Evidence(form.evidence.currentData()) is Evidence.SEEN
    assert form._photo_note.isHidden()


def test_a_recorder_with_its_clock_ahead_doesnt_set_the_date(window, qtbot, tmp_path):
    form = open_form(window)
    before = form.date.date()
    form._add_sound_files([tone(tmp_path / "20990503_051200.wav", 1)])
    added(qtbot, form)
    assert form.date.date() == before and "date" not in form._photo_note.text()


def test_a_photo_means_seen(window, qtbot, tmp_path):
    form = open_form(window)
    evidence = lambda: Evidence(form.evidence.currentData())  # noqa: E731
    form._add_sound_files([tone(tmp_path / "a.wav", 1)])
    added(qtbot, form)
    assert evidence() is Evidence.HEARD
    form._add_photo_files([jpeg_with_gps(tmp_path / "p.jpg")])
    added(qtbot, form)
    assert evidence() is Evidence.SEEN
    form._remove_photo(form._photos[0])
    assert evidence() is Evidence.HEARD
    form._remove_sound(form._sounds[0])
    assert evidence() is Evidence.SEEN


def test_editing_never_changes_the_evidence(window, qtbot, tmp_path):
    form = open_form(window, sighting_with(window.ctx))
    form._add_sound_files([tone(tmp_path / "20260601_051200.wav", 1)])
    added(qtbot, form)
    form.notes.setPlainText("By the gate")
    result = form.save()
    assert result.sighting.evidence is Evidence.SEEN
    assert result.sighting.observed_date == date(2026, 5, 3)
    assert len(window.ctx.sounds.for_sighting(result.sighting.id)) == 1
    result.undo.run()  # the recording and the notes both go back
    assert window.ctx.sounds.for_sighting(result.sighting.id) == []
    assert window.ctx.sightings.get(result.sighting.id).notes is None


def test_removing_a_recording_and_undoing_it(window, qtbot, tmp_path):
    ctx = window.ctx
    s = sighting_with(ctx, tone(tmp_path / "a.wav", 1), tone(tmp_path / "b.wav", 2))
    form = open_form(window, s)
    remove = [b for b in form.findChildren(QPushButton) if b.accessibleName() == "Remove a.wav"]
    remove[0].click()
    result = form.save()
    assert [x.original_name for x in ctx.sounds.for_sighting(s.id)] == ["b.wav"]
    assert len(ctx.sounds.recycle_bin()) == 1
    result.undo.run()
    assert [x.original_name for x in ctx.sounds.for_sighting(s.id)] == ["a.wav", "b.wav"]
    assert ctx.sounds.recycle_bin() == []


def drop(zone, files) -> None:
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(f)) for f in files])
    where, left = QPointF(5, 5), Qt.MouseButton.LeftButton
    zone.dropEvent(
        QDropEvent(where, Qt.DropAction.CopyAction, data, left, Qt.KeyboardModifier.NoModifier)
    )


@pytest.mark.parametrize("box", ["_photo_zone", "_sound_zone"])
def test_photos_and_recordings_dropped_together_go_to_the_right_place(window, qtbot, tmp_path, box):
    form = open_form(window)
    drop(getattr(form, box), [tone(tmp_path / "a.wav", 1), jpeg_with_gps(tmp_path / "p.jpg")])
    added(qtbot, form)
    assert [s.original_name for s in form._sounds] == ["a.wav"]
    assert [p.original_name for p in form._photos] == ["p.jpg"]


def test_a_file_that_isnt_sound_is_explained(window, qtbot, tmp_path):
    (tmp_path / "broken.wav").write_text("nothing to hear")
    form = open_form(window)
    drop(form._sound_zone, [tmp_path / "broken.wav"])
    added(qtbot, form)
    note = form.f_sounds.note
    assert "Couldn't add broken.wav" in note.text() and note.property("role") == "error"
    assert form.save_btn.isEnabled() and form._sounds == []


def test_big_recordings_are_asked_about(window, qtbot, tmp_path, monkeypatch):
    big = tone(tmp_path / "big.wav", 1)
    monkeypatch.setattr(editor_sounds, "ASK_BYTES", 1000)
    answers, asked = [QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Yes], []

    def question(_parent, title, text, *rest):
        asked.append(text)
        return answers.pop(0)

    monkeypatch.setattr(QMessageBox, "question", question)
    form = open_form(window)
    form._add_sound_files([big])
    assert form._adding_sounds == 0 and "“big.wav”" in asked[0]  # Cancel: nothing is copied
    form._add_sound_files([big])
    added(qtbot, form)
    assert len(form._sounds) == 1 and len(asked) == 2


# ---- the player ------------------------------------------------------------------------------
def test_the_picture_shows_the_sound(window, qtbot, tmp_path):
    ctx = window.ctx
    s = sighting_with(ctx, tone(tmp_path / "a.wav", 2, pitch=6000))
    window.open_sighting(s.id)
    (player,) = players(window)
    qtbot.waitUntil(lambda: player.picture._tinted is not None, timeout=20_000)
    shades = QImage(str(ctx.sounds.cached_picture(player.sound)))
    strongest = max(range(shades.height()), key=lambda y: shades.pixelColor(50, y).red())
    assert abs(strongest / shades.height() - 0.5) < 0.02  # 6 kHz: half way up to 12
    # opened again, it's there straight away
    window.open_sighting(s.id)
    assert players(window)[0].picture._tinted is not None


def test_playing_moves_the_line_and_pausing_stops_it(window, qtbot, tmp_path):
    window.open_sighting(sighting_with(window.ctx, tone(tmp_path / "a.wav")).id)
    (player,) = players(window)
    player.play_btn.click()
    assert player.play_btn.accessibleName() == "Pause a.wav"
    qtbot.waitUntil(lambda: player.picture.value() > 300, timeout=10_000)
    player.play_btn.click()
    at = player.picture.value()
    qtbot.wait(300)
    assert player.picture.value() == at and not player.is_playing
    assert player.play_btn.accessibleName() == "Play a.wav"


def test_clicking_in_the_picture_plays_from_there(window, qtbot, tmp_path):
    window.open_sighting(sighting_with(window.ctx, tone(tmp_path / "a.wav")).id)
    (player,) = players(window)
    middle = player.picture.rect().center()
    qtbot.mouseClick(player.picture, Qt.MouseButton.LeftButton, pos=middle)
    start = player.picture.value()
    assert player.is_playing and abs(start - 3000) < 100
    seen = []
    player.picture.valueChanged.connect(seen.append)
    qtbot.waitUntil(lambda: player.picture.value() > start + 200, timeout=10_000)
    assert min(seen) > start - 100 and max(seen) < 5000  # from the middle, not the start


def test_it_goes_back_to_the_start_at_the_end(window, qtbot, tmp_path):
    window.open_sighting(sighting_with(window.ctx, tone(tmp_path / "a.wav", 1)).id)
    (player,) = players(window)
    player.play()
    qtbot.waitUntil(lambda: not player.is_playing, timeout=10_000)
    assert player.picture.value() == 0 and player.time.text() == "0:00 / 0:01"
    player.play()  # and it can be played again
    qtbot.waitUntil(lambda: player.picture.value() > 100, timeout=10_000)


def test_one_plays_at_a_time_and_closing_the_panel_stops_it(window, qtbot, tmp_path):
    ctx = window.ctx
    s = sighting_with(ctx, tone(tmp_path / "a.wav", pitch=3000), tone(tmp_path / "b.wav"))
    window.open_sighting(s.id)
    a, b = players(window)
    a.play()
    qtbot.waitUntil(lambda: a.picture.value() > 0, timeout=10_000)
    b.play()
    assert not a.is_playing and b.is_playing
    assert a._player.playbackState().name == "PausedState"
    window.edit_sighting(s.id)  # over the top of it: Back returns to it
    assert SoundPlayer._playing is None and b._player is None
    window.panel.back()
    b.play()
    window.panel.close_panel()
    assert SoundPlayer._playing is None
    # nothing holds the file: it can be deleted for good
    qtbot.wait(100)
    ctx.sounds.remove(s.id, [x.id for x in ctx.sounds.for_sighting(s.id)])
    assert ctx.sounds.purge_recycle_bin(0) == 2
    assert not list(ctx.paths.sounds.rglob("*.wav"))
    assert not list((ctx.paths.thumbnails / "sounds").rglob("*.png"))


def test_it_really_uses_the_speakers(window, qtbot, tmp_path, monkeypatch, speakers_here):
    """Muted, on a PC that has some."""

    def muted(self, at):
        REALLY_OPEN(self, at)
        self._output.setMuted(True)

    monkeypatch.setattr(SoundPlayer, "_open", muted)
    monkeypatch.setattr(sound_player, "speakers", lambda: speakers_here)
    window.open_sighting(sighting_with(window.ctx, tone(tmp_path / "a.wav")).id)
    (player,) = players(window)
    player.play()
    assert player._player.audioOutput().device() == speakers_here
    qtbot.waitUntil(lambda: player.picture.value() > 300, timeout=10_000)


def test_the_arrow_keys_move_through_it(window, qtbot, tmp_path):
    window.open_sighting(sighting_with(window.ctx, tone(tmp_path / "a.wav")).id)
    (player,) = players(window)
    qtbot.keyClick(player.picture, Qt.Key.Key_Right)
    qtbot.keyClick(player.picture, Qt.Key.Key_Right)
    assert player.time.text() == "0:02 / 0:06" and not player.is_playing
    player.play()
    qtbot.waitUntil(lambda: player.picture.value() > 2100, timeout=10_000)


def test_a_pc_with_no_speakers(window, qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(sound_player, "speakers", lambda: None)
    window.open_sighting(sighting_with(window.ctx, tone(tmp_path / "a.wav", 1)).id)
    (player,) = players(window)
    player.play_btn.click()
    assert "No speakers or headphones" in player.note.text() and not player.note.isHidden()
    assert not player.is_playing and player._player is None


def test_a_missing_file_is_explained(window, qtbot, tmp_path):
    ctx = window.ctx
    s = sighting_with(ctx, tone(tmp_path / "a.wav", 1))
    ctx.sounds.path_of(ctx.sounds.for_sighting(s.id)[0]).unlink()
    window.open_sighting(s.id)
    (player,) = players(window)
    assert "missing" in player.picture.message and not player.play_btn.isEnabled()
    assert "Health check" in player.note.text()


def test_a_damaged_file_is_explained(window, qtbot, tmp_path):
    ctx = window.ctx
    s = sighting_with(ctx, tone(tmp_path / "a.wav", 1))
    ctx.sounds.path_of(ctx.sounds.for_sighting(s.id)[0]).write_bytes(b"not sound now")
    window.open_sighting(s.id)
    (player,) = players(window)
    qtbot.waitUntil(lambda: "couldn't be read" in player.picture.message, timeout=20_000)
    player.play()
    qtbot.waitUntil(lambda: "couldn't be played" in player.note.text(), timeout=10_000)
    assert not player.is_playing


def test_every_kind_of_file_plays(window, qtbot):
    s = sighting_with(window.ctx, *sorted(SAMPLES.glob("tone.*")))
    window.open_sighting(s.id)
    found = players(window)
    assert len(found) == 9
    for player in found:
        player.play()
        qtbot.waitUntil(lambda p=player: p.picture.value() > 0, timeout=10_000)
        assert player.note.isHidden(), player.sound.original_name


def test_closing_the_panel_gives_up_on_a_long_picture(window, qtbot, tmp_path, monkeypatch):
    """An hour-long recording takes a while to draw: Thicket mustn't stay open for it."""
    told = []

    def slow(_path, stop):
        for _ in range(1000):
            if stop():
                told.append(True)
                return None
            time.sleep(0.01)
        return None

    s = sighting_with(window.ctx, tone(tmp_path / "a.wav", 1))
    monkeypatch.setattr(window.ctx.sounds, "_picture_of", slow)
    window.open_sighting(s.id)
    qtbot.wait(100)
    window.panel.close_panel()
    qtbot.waitUntil(lambda: bool(told), timeout=5_000)


def test_everything_has_a_name_and_can_be_reached(window, qtbot, tmp_path):
    s = sighting_with(window.ctx, tone(tmp_path / "a.wav", 1))
    window.open_sighting(s.id)
    assert accessibility.check(window.panel) == []
    form = open_form(window, s)
    assert accessibility.check(form) == []
    assert form._sound_zone.accessibleName() == "Add recordings"


def test_a_form_closed_straight_away_causes_no_error(window, qtbot):
    """It puts the cursor in a box a moment after opening: not if it has gone by then."""
    s = sighting_with(window.ctx)
    window.open_sighting(s.id)
    for _ in range(3):
        window.edit_sighting(s.id)
        window.panel.back()
    qtbot.wait(50)  # an error here would fail the test


# ---- the filter ------------------------------------------------------------------------------
def chips(window) -> dict:
    found = window.sightings_page.filter_bar.findChildren(QPushButton)
    return {b.text(): b for b in found if not b.isHidden()}


def test_the_filter_appears_once_there_are_recordings(window, qtbot, tmp_path):
    ctx, page = window.ctx, window.sightings_page
    window.go("sightings")
    sighting_with(ctx, day=date(2026, 5, 1))
    qtbot.wait(100)
    assert "With recordings" not in chips(window)
    s = sighting_with(ctx, tone(tmp_path / "a.wav", 1))
    qtbot.waitUntil(lambda: "With recordings" in chips(window), timeout=5_000)
    chips(window)["With recordings"].click()
    assert [r.id for r in page.model.rows] == [s.id]
    ctx.sounds.remove(s.id, [ctx.sounds.for_sighting(s.id)[0].id])  # in the recycle bin
    qtbot.waitUntil(lambda: page.model.rows == [], timeout=5_000)
    chips(window)["With recordings  ✕"].click()
    assert len(page.model.rows) == 2 and "With recordings" not in chips(window)


def test_the_filter_can_be_saved_and_follows_you_to_other_pages(window, tmp_path):
    ctx = window.ctx
    s = sighting_with(ctx, tone(tmp_path / "a.wav", 1))
    sighting_with(ctx)
    ctx.saved_filters.save("Songs", SightingFilter(has_sounds=True))
    (saved,) = ctx.saved_filters.all()
    assert saved.filter == SightingFilter(has_sounds=True)
    assert [x.id for x in ctx.sightings.page(saved.filter, "date", True, 0, 9)] == [s.id]


# ---- the recycle bin ----------------------------------------------------------------------------
def test_the_recycle_bin_lists_and_restores_recordings(window, qtbot, tmp_path):
    ctx = window.ctx
    s = sighting_with(ctx, tone(tmp_path / "a.wav", 1))
    sound = ctx.sounds.for_sighting(s.id)[0]
    ctx.sounds.remove(s.id, [sound.id])
    dialog = RecycleBinDialog(ctx, window)
    assert [dialog.list.item(i).text() for i in range(dialog.list.count())] == [
        "Recording: a.wav  ·  from Robin, 3 May 2026"
    ]
    dialog.list.selectAll()
    dialog._restore()
    dialog.deleteLater()
    assert [x.id for x in ctx.sounds.for_sighting(s.id)] == [sound.id]


def test_emptying_the_recycle_bin(window, qtbot, tmp_path, monkeypatch):
    ctx, asked = window.ctx, []
    s = sighting_with(ctx, tone(tmp_path / "a.wav", 1))
    gone = sighting_with(ctx, shutil.copy(SAMPLES / "tone.wav", tmp_path / "b.wav"))
    ctx.sounds.remove(s.id, [ctx.sounds.for_sighting(s.id)[0].id])
    ctx.sightings.delete([gone.id])
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *a: asked.append(a[2]) or QMessageBox.StandardButton.Yes,
    )
    window.go("settings")
    window.settings_page.refresh()
    window.settings_page._empty_bin()
    assert "1 sighting and 1 recording, with their files" in asked[0]
    assert not list(ctx.paths.sounds.rglob("*.wav"))
