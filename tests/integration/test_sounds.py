"""Sound recordings: added, looked after, backed up, and brought back exactly."""

import json
import shutil
import sqlite3
import struct
import threading
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from helpers import MINI_CATALOGUE, TODAY, jpeg_with_gps, taxon_id
from wildlife.config.paths import DataPaths
from wildlife.context import AppContext
from wildlife.data import restore, snapshot
from wildlife.data.db import connect
from wildlife.data.migrate import available_migrations, migrate
from wildlife.data.repositories import taxa as taxa_repo
from wildlife.domain.errors import SoundError
from wildlife.domain.models import SightingDraft
from wildlife.media.sound_reader import read_length
from wildlife.services import sounds as module
from wildlife.services.export import ExportOptions
from wildlife.services.health import OK, PROBLEM, WARNING

SAMPLES = Path(__file__).parents[1] / "fixtures" / "sounds"
TONES = sorted(SAMPLES.glob("tone.*"))


def wav(path: Path, contents: bytes = b"\1\0" * 800, note: str = "") -> Path:
    """A small WAV file, with an AudioMoth-style note inside if given."""
    info = note.encode() + b"\0"
    info += b"\0" * (len(info) % 2)
    listed = b"INFOICMT" + struct.pack("<I", len(info)) + info if note else b""
    parts = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16)
    if listed:
        parts += b"LIST" + struct.pack("<I", len(listed)) + listed
    parts += b"data" + struct.pack("<I", len(contents)) + contents
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(parts)) + b"WAVE" + parts)
    return path


def heard(ctx, day=date(2026, 5, 3)):
    draft = SightingDraft(taxon_id(ctx, "Erithacus rubecula"), day)
    return ctx.sightings.save(draft).sighting


def with_recording(ctx, tmp_path, name="robin.wav", contents=b"\1\0" * 800):
    """(a sighting, the recording on it)"""
    sighting = heard(ctx)
    sound = ctx.sounds.add_files([wav(tmp_path / name, contents)]).added[0]
    ctx.sounds.attach(sighting.id, [sound.id])
    return sighting, ctx.sounds.get(sound.id)


def names(ctx, sighting) -> list[str]:
    return [s.original_name for s in ctx.sounds.for_sighting(sighting.id)]


@pytest.fixture(autouse=True)
def quick(monkeypatch, request, ctx, qapp):
    """The real reader is only used where a test asks for it (`real_reader`)."""
    if "real_reader" not in request.fixturenames:
        ctx.sounds._length_of = lambda _path: 1234


@pytest.fixture
def real_reader():
    return None


@pytest.fixture
def other(tmp_path):
    """A second, empty library (like a new PC)."""
    ctx = AppContext.open(DataPaths(tmp_path / "Other").ensure())
    with ctx.db.transaction() as conn:
        taxa_repo.install_catalogue(conn, MINI_CATALOGUE)
    ctx.set_today(TODAY)
    ctx.sounds._length_of = lambda _path: 1234
    yield ctx
    ctx.close()


# ---- the reader -----------------------------------------------------------------------
def test_there_is_a_tone_for_every_kind_of_file():
    assert {t.suffix for t in TONES} == {
        *(".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aiff", ".amr")
    }


@pytest.mark.parametrize("tone", TONES, ids=lambda t: t.suffix)
def test_every_format_is_read(tone, real_reader):
    assert 1900 <= read_length(tone) <= 2100  # each lasts two seconds


def test_the_reader_works_on_a_background_thread(ctx, real_reader):
    """As Thicket uses it: adding files never runs on the window's own thread."""
    out = []
    job = threading.Thread(target=lambda: out.append(ctx.sounds.add_files(TONES)))
    job.start()
    job.join(60)
    assert not job.is_alive()
    assert out[0].failed == [] and len(out[0].added) == len(TONES)
    assert all(1900 <= s.duration_ms <= 2100 for s in out[0].added)


def test_files_that_arent_sound_are_refused(ctx, tmp_path, real_reader):
    empty, text, cut, silent = (tmp_path / f"{n}.wav" for n in ("empty", "text", "cut", "silent"))
    empty.write_bytes(b"")
    text.write_text("not sound " * 50)
    cut.write_bytes((SAMPLES / "tone.wav").read_bytes()[:20])
    wav(silent, b"")
    picture = Path(shutil.copy(jpeg_with_gps(tmp_path / "p.jpg"), tmp_path / "picture.mp3"))
    files = [empty, text, cut, silent, picture, tmp_path / "gone.wav", tmp_path / "p.jpg"]
    summary = ctx.sounds.add_files(files)
    assert [name for name, _ in summary.failed] == [f.name for f in files]
    assert summary.sounds == [] and not list(ctx.paths.sounds.rglob("*.*"))
    with pytest.raises(SoundError):
        read_length(text)


# ---- adding ----------------------------------------------------------------------------
def test_a_recording_is_copied_in_unchanged(ctx, tmp_path):
    source = wav(tmp_path / "20260503_051200.WAV")
    sound = ctx.sounds.add_files([source]).added[0]
    assert sound.rel_path == f"sounds/2026/05/{sound.sha256}.wav"
    assert ctx.sounds.path_of(sound).read_bytes() == source.read_bytes()
    assert (sound.recorded_at, sound.recorded_source) == ("2026-05-03 05:12:00", "file_name")
    assert sound.original_name == "20260503_051200.WAV" and sound.duration_ms == 1234


def test_the_same_recording_is_kept_once_and_can_be_on_two_sightings(ctx, tmp_path):
    first, sound = with_recording(ctx, tmp_path)
    second = heard(ctx)
    again = ctx.sounds.add_files([shutil.copy(tmp_path / "robin.wav", tmp_path / "copy.wav")])
    assert again.added == [] and again.duplicates[0].id == sound.id
    ctx.sounds.attach(second.id, [sound.id])
    assert ctx.sounds.get(sound.id).sighting_ids == (first.id, second.id)
    # off one of them: it stays on the other, and out of the recycle bin
    undo = ctx.sounds.remove(first.id, [sound.id])
    assert names(ctx, first) == [] and names(ctx, second) == ["robin.wav"]
    assert ctx.sounds.recycle_bin() == []
    undo.run()
    assert names(ctx, first) == names(ctx, second) == ["robin.wav"]


def test_a_file_that_is_too_big_is_refused_without_reading_it(ctx, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "MAX_BYTES", 1000)
    monkeypatch.setattr(module, "file_sha256", lambda p: pytest.fail("it was read"))
    summary = ctx.sounds.add_files([wav(tmp_path / "long.wav")])
    assert "MB" in summary.failed[0][1] and summary.sounds == []


def test_nothing_is_left_behind_if_saving_fails(ctx, tmp_path, monkeypatch):
    def broken(*args):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(module.repo, "insert", broken)
    with pytest.raises(sqlite3.OperationalError):
        ctx.sounds.add_files([wav(tmp_path / "robin.wav")])
    assert not list(ctx.paths.sounds.rglob("*.*"))


# ---- when it was recorded --------------------------------------------------------------
def test_an_audiomoths_own_note_is_used_before_the_name(ctx, tmp_path):
    """The name says 04:12 without saying it's UTC; the note inside does."""
    note = "Recorded at 04:12:00 03/05/2026 (UTC) by AudioMoth 0123456789ABCDEF"
    sound = ctx.sounds.add_files([wav(tmp_path / "20260503_041200.WAV", note=note)]).added[0]
    expected = datetime(2026, 5, 3, 4, 12, tzinfo=UTC).astimezone()
    assert sound.recorded_at == expected.strftime("%Y-%m-%d %H:%M:%S")
    assert sound.recorded_source == "file"


def test_the_date_inside_an_m4a(ctx, tmp_path):
    moment = datetime(2026, 5, 3, 4, 12, tzinfo=UTC)
    seconds = int((moment - datetime(1904, 1, 1, tzinfo=UTC)).total_seconds())
    data = bytearray((SAMPLES / "tone.m4a").read_bytes())
    at = data.index(b"mvhd") + 8  # after its name, version and flags
    data[at : at + 4] = struct.pack(">I", seconds)
    (tmp_path / "New Recording 5.m4a").write_bytes(data)
    (tmp_path / "20260601_080000.m4a").write_bytes(data)
    expected = moment.astimezone().strftime("%Y-%m-%d %H:%M:%S")
    assert module.recorded_at(tmp_path / "New Recording 5.m4a") == (expected, "file")
    assert module.recorded_at(tmp_path / "20260601_080000.m4a") == (
        "2026-06-01 08:00:00",
        "file_name",  # a phone may write the date inside when the recording ends
    )
    assert module.recorded_at(SAMPLES / "tone.m4a") == (None, None)  # it says 0


@pytest.mark.parametrize("cut", [0, 7, 12, 30, 50, 70])
def test_damaged_files_have_no_date_rather_than_an_error(tmp_path, cut):
    note = "Recorded at 04:12:00 03/05/2026 (UTC) by AudioMoth"
    whole = wav(tmp_path / "a.wav", note=note).read_bytes()
    (tmp_path / "b.wav").write_bytes(whole[:cut])
    assert module.recorded_at(tmp_path / "b.wav") == (None, None)
    m4a = (SAMPLES / "tone.m4a").read_bytes()
    (tmp_path / "c.m4a").write_bytes(m4a[: m4a.index(b"mvhd") + cut // 12])
    assert module.recorded_at(tmp_path / "c.m4a") == (None, None)


# ---- the recycle bin --------------------------------------------------------------------
def test_a_removed_recording_can_be_put_back(ctx, tmp_path):
    sighting, sound = with_recording(ctx, tmp_path)
    undo = ctx.sounds.remove(sighting.id, [sound.id])
    assert names(ctx, sighting) == []
    assert [s.id for s in ctx.sounds.recycle_bin()] == [sound.id]
    undo.run()
    assert names(ctx, sighting) == ["robin.wav"] and ctx.sounds.recycle_bin() == []
    ctx.sounds.remove(sighting.id, [sound.id])
    ctx.sounds.restore([sound.id])
    assert names(ctx, sighting) == ["robin.wav"]


def test_a_recording_moved_to_another_sighting_leaves_the_first(ctx, tmp_path):
    """Removed from one sighting, then added to another: it mustn't come back on both."""
    first, sound = with_recording(ctx, tmp_path)
    ctx.sounds.remove(first.id, [sound.id])
    second = heard(ctx)
    ctx.sounds.attach(second.id, [sound.id])
    assert names(ctx, first) == [] and names(ctx, second) == ["robin.wav"]


def test_the_order_is_kept(ctx, tmp_path):
    sighting = heard(ctx)
    files = [wav(tmp_path / f"{n}.wav", bytes([n, 0]) * 800) for n in (1, 2, 3)]
    one, two, three = (s.id for s in ctx.sounds.add_files(files).added)
    ctx.sounds.set_sighting_sounds(sighting.id, [three, one, two])
    assert names(ctx, sighting) == ["3.wav", "1.wav", "2.wav"]
    ctx.sounds.set_sighting_sounds(sighting.id, [two, three], removed=[one])
    assert names(ctx, sighting) == ["2.wav", "3.wav"]


def test_only_old_deleted_recordings_are_removed_for_good(ctx, tmp_path):
    sighting, sound = with_recording(ctx, tmp_path)
    path = ctx.sounds.path_of(sound)
    ctx.sounds.remove(sighting.id, [sound.id])
    assert ctx.sounds.purge_recycle_bin() == 0 and path.exists()  # deleted just now
    assert ctx.sounds.purge_recycle_bin(0) == 1 and not path.exists()


def test_a_deleted_sightings_recordings_go_and_come_back_with_it(ctx, tmp_path):
    sighting, sound = with_recording(ctx, tmp_path)
    ctx.sightings.delete([sighting.id])
    assert ctx.sounds.recycle_bin() == []  # it's the sighting that's listed in the bin
    assert ctx.sounds.tidy(datetime.now(UTC) + timedelta(days=9)) == 0
    ctx.sightings.restore([sighting.id])
    assert names(ctx, sighting) == ["robin.wav"]
    ctx.sightings.delete([sighting.id])
    ctx.sightings.purge_recycle_bin(0)
    assert ctx.sounds.purge_recycle_bin(0) == 1
    assert not ctx.sounds.path_of(sound).exists()


def test_a_removed_recording_isnt_offered_once_its_sighting_is_deleted_too(ctx, tmp_path):
    """There'd be nowhere to put it back; it's offered again if the sighting is restored."""
    sighting, sound = with_recording(ctx, tmp_path)
    ctx.sounds.remove(sighting.id, [sound.id])
    ctx.sightings.delete([sighting.id])
    assert ctx.sounds.recycle_bin() == []
    ctx.sightings.restore([sighting.id])
    assert [s.id for s in ctx.sounds.recycle_bin()] == [sound.id]


def test_an_old_deleted_sightings_recordings_go_when_it_does(ctx, tmp_path):
    """At start-up, 30 days on: its recordings don't wait another 30 days."""
    sighting, sound = with_recording(ctx, tmp_path)
    ctx.sightings.delete([sighting.id])
    long_ago = (datetime.now(UTC) - timedelta(days=31)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with ctx.db.transaction() as conn:
        conn.execute("UPDATE sighting SET deleted_at = ?", (long_ago,))
    assert ctx.sightings.purge_recycle_bin() == 1
    assert ctx.sounds.purge_recycle_bin() == 1
    assert not ctx.sounds.path_of(sound).exists()


def test_emptying_the_bin_spares_a_recording_another_sighting_has(ctx, tmp_path):
    first, sound = with_recording(ctx, tmp_path)
    second = heard(ctx)
    ctx.sounds.attach(second.id, [sound.id])
    ctx.sightings.delete([first.id])
    ctx.sightings.purge_recycle_bin(0)
    assert ctx.sounds.purge_recycle_bin(0) == 0
    assert names(ctx, second) == ["robin.wav"] and ctx.sounds.path_of(sound).exists()


def test_undoing_a_new_sighting_bins_its_recording(ctx, tmp_path):
    result = ctx.sightings.save(
        SightingDraft(taxon_id(ctx, "Erithacus rubecula"), date(2026, 5, 3))
    )
    sound = ctx.sounds.add_files([wav(tmp_path / "robin.wav")]).added[0]
    ctx.sounds.attach(result.sighting.id, [sound.id])
    result.undo.run()
    with ctx.db.connection() as conn:
        assert module.repo.is_deleted(conn, sound.id)


def test_recordings_from_a_form_that_was_never_saved_are_tidied_away(ctx, tmp_path):
    ctx.sounds.add_files([wav(tmp_path / "robin.wav")])
    soon = datetime.now(UTC) + timedelta(hours=3)
    assert ctx.sounds.tidy() == ctx.sounds.tidy(soon) == 0  # the form may still be open
    assert ctx.sounds.tidy(datetime.now(UTC) + timedelta(days=2)) == 1
    # adding it again brings it back out
    sighting = heard(ctx)
    again = ctx.sounds.add_files([tmp_path / "robin.wav"]).sounds[0]
    ctx.sounds.attach(sighting.id, [again.id])
    assert names(ctx, sighting) == ["robin.wav"]


# ---- backups -------------------------------------------------------------------------------
def test_backup_wipe_restore(ctx, tmp_path):
    """The one that matters most: everything lost but the backup, and it all comes back."""
    sighting, sound = with_recording(ctx, tmp_path)
    binned_on, binned = with_recording(ctx, tmp_path, "binned.wav", b"\2\0" * 800)
    ctx.sounds.remove(binned_on.id, [binned.id])
    contents = {s.rel_path: ctx.sounds.path_of(s).read_bytes() for s in (sound, binned)}
    for kind in ("auto", "manual"):  # the first this month is whole, the second in parts
        result = ctx.backup.backup_now(kind)
    assert result.snapshot.endswith(".backup")
    folder = tmp_path / "kept"
    shutil.copytree(ctx.backup.folder(), folder)
    ctx.close()
    shutil.rmtree(ctx.paths.root)

    for made in sorted((folder / "snapshots").glob("*.*")):
        if made.suffix == ".json":
            continue
        paths = DataPaths(tmp_path / f"New {made.suffix[1:]}").ensure()
        restore.request_restore(paths, made)
        outcome = restore.apply_pending_restore(paths)
        assert outcome.ok and (outcome.sounds_copied, outcome.photos_copied) == (2, 0)
        again = AppContext.open(paths)
        try:
            assert [s.sha256 for s in again.sounds.for_sighting(sighting.id)] == [sound.sha256]
            assert [s.sha256 for s in again.sounds.recycle_bin()] == [binned.sha256]
            assert {rel: (paths.root / rel).read_bytes() for rel in contents} == contents
        finally:
            again.close()


def test_recordings_are_copied_once_and_kept_while_a_backup_needs_them(ctx, tmp_path):
    sighting, sound = with_recording(ctx, tmp_path)
    ctx.backup.backup_now("manual")
    copy = ctx.backup.folder() / sound.rel_path
    made = copy.stat().st_mtime_ns
    stranger = copy.with_name("my notes.txt")
    stranger.write_text("not Thicket's")
    ctx.sounds.remove(sighting.id, [sound.id])
    ctx.sounds.purge_recycle_bin(0)
    ctx.backup.backup_now("manual")
    assert copy.stat().st_mtime_ns == made  # the first backup still needs it
    for snap in (ctx.backup.folder() / "snapshots").glob("*manual*"):
        snap.unlink()
    ctx.backup.backup_now("manual")
    assert not copy.exists() and stranger.exists()


def test_a_new_recording_means_a_backup_is_needed(ctx, tmp_path):
    sighting = heard(ctx)
    ctx.backup.backup_now("auto")
    assert not ctx.backup.needed_on_exit()
    sound = ctx.sounds.add_files([wav(tmp_path / "robin.wav")]).added[0]
    assert ctx.backup.needed_on_exit()
    ctx.sounds.attach(sighting.id, [sound.id])
    ctx.backup.backup_now("auto")
    ctx.sounds.remove(sighting.id, [sound.id])
    assert ctx.backup.needed_on_exit()


def test_data_from_before_recordings(tmp_path):
    """1.21.0's data (version 12) upgrades with nothing lost, and its backups restore."""
    paths = DataPaths(tmp_path / "Old").ensure()
    conn = connect(paths.database)
    migrate(conn, migrations=[m for m in available_migrations() if m.version <= 12])
    with conn:
        taxa_repo.install_catalogue(conn, MINI_CATALOGUE)
    conn.execute(
        "INSERT INTO sighting (uuid, taxon_id, observed_date) "
        "SELECT 'old-one', id, '2026-05-03' FROM taxon WHERE common_name = 'Robin'"
    )
    sha = "a" * 64
    conn.execute(
        "INSERT INTO photo (uuid, sha256, rel_path, original_name, file_size) "
        f"VALUES ('p', '{sha}', 'photos/2026/05/{sha}.jpg', 'robin.jpg', 5)"
    )
    folder = tmp_path / "Backups"
    backup = snapshot.take_snapshot(conn, folder / "snapshots" / "2026-05-03_080000_auto.db")
    copy = folder / "photos" / "2026" / "05" / f"{sha}.jpg"
    copy.parent.mkdir(parents=True)
    copy.write_bytes(b"photo")
    assert snapshot.library_paths(backup) == {f"photos/2026/05/{sha}.jpg"}
    conn.close()

    ctx = AppContext.open(paths)
    assert ctx.schema_version == available_migrations()[-1].version
    ctx.close()
    assert len(list(paths.internal_backups.glob("*before-upgrade-v12-to-v*.db"))) == 1

    paths = DataPaths(tmp_path / "Restored").ensure()
    restore.request_restore(paths, backup)
    outcome = restore.apply_pending_restore(paths)
    assert outcome.ok and (outcome.photos_copied, outcome.sounds_copied) == (1, 0)
    ctx = AppContext.open(paths)
    with ctx.db.connection() as conn:
        assert conn.execute("SELECT uuid, observed_date FROM sighting").fetchall()[0][:] == (
            "old-one",
            "2026-05-03",
        )
        assert conn.execute("SELECT COUNT(*) FROM sound").fetchone()[0] == 0
    ctx.close()


# ---- the health check -------------------------------------------------------------------------
def findings(ctx) -> dict:
    return {f.title: f for f in ctx.health.check().findings}


def test_the_health_check_says_nothing_if_there_are_no_recordings(ctx):
    assert not [title for title in findings(ctx) if "recording" in title]


def test_a_missing_recording_comes_back_from_the_backup(ctx, tmp_path):
    _, sound = with_recording(ctx, tmp_path)
    assert findings(ctx)["Every recording is in place (1)"].level == OK
    ctx.backup.backup_now("manual")
    ctx.sounds.path_of(sound).unlink()
    missing = findings(ctx)["1 recording is missing"]
    assert missing.level == PROBLEM and missing.action == "restore_files"
    assert ctx.health.bring_back_files() == 1
    assert "Every recording is in place (1)" in findings(ctx)


def test_a_missing_recording_is_found_in_a_folder(ctx, tmp_path):
    _, sound = with_recording(ctx, tmp_path)
    ctx.sounds.path_of(sound).unlink()
    assert findings(ctx)["1 recording is missing"].action == "find_sounds"
    assert ctx.sounds.find_in_folder(tmp_path / "Thicket") == 0
    assert ctx.sounds.find_in_folder(tmp_path) == 1
    assert ctx.sounds.path_of(sound).exists()


def test_changed_and_strange_files_are_reported(ctx, tmp_path):
    sighting, sound = with_recording(ctx, tmp_path)
    ctx.sounds.path_of(sound).write_bytes(b"something else")
    stray = ctx.paths.sounds / "stray.wav"
    stray.write_bytes(b"x")
    found = findings(ctx)
    assert found["1 recording was changed outside Thicket"].items == ("robin.wav",)
    strange = found["1 file in the recordings folder isn't in your library"]
    assert strange.level == WARNING and strange.items == ("sounds/stray.wav",)
    ctx.sounds.remove(sighting.id, [sound.id])  # one in the recycle bin isn't "strange"
    assert "1 file in the recordings folder isn't in your library" in findings(ctx)


# ---- exports ------------------------------------------------------------------------------------
def exported(ctx, tmp_path, fmt="archive") -> Path:
    return ctx.export.export(ExportOptions(fmt), tmp_path / f"out-{fmt}").path


def test_the_complete_export_round_trip(ctx, other, tmp_path):
    first, sound = with_recording(ctx, tmp_path, "20260503_051200.wav")
    second = heard(ctx)
    ctx.sounds.attach(second.id, [sound.id])
    path = exported(ctx, tmp_path)
    with zipfile.ZipFile(path) as z:
        assert z.read(sound.rel_path) == ctx.sounds.path_of(sound).read_bytes()
        assert "sound recordings" in z.read("README.txt").decode()

    plan = other.wildlife_import.preview(path)
    assert (plan.sounds_to_add, plan.sounds_missing) == (1, 0)
    result = other.wildlife_import.run(plan)
    assert result.skipped == [] and "1 recordings" in result.describe()
    for uuid in (first.uuid, second.uuid):
        with other.db.connection() as conn:
            new_id = conn.execute("SELECT id FROM sighting WHERE uuid = ?", (uuid,)).fetchone()[0]
        (there,) = other.sounds.for_sighting(new_id)
        assert (there.uuid, there.sha256, there.original_name) == (
            sound.uuid,
            sound.sha256,
            "20260503_051200.wav",
        )
        assert (there.recorded_at, there.recorded_source) == ("2026-05-03 05:12:00", "file_name")
    assert other.wildlife_import.preview(path).sounds_to_add == 0  # nothing the second time

    result.undo.run()
    with other.db.connection() as conn:
        assert module.repo.is_deleted(conn, result.sounds[0])


def test_the_data_only_export_says_which_recordings_it_lacks(ctx, other, tmp_path):
    with_recording(ctx, tmp_path)
    plan = other.wildlife_import.preview(exported(ctx, tmp_path, "json"))
    assert (plan.sounds_to_add, plan.sounds_missing) == (0, 1)
    assert len(other.wildlife_import.run(plan).added) == 1


def test_only_an_export_with_recordings_needs_the_newer_layout(ctx, tmp_path):
    heard(ctx)
    before = json.loads(exported(ctx, tmp_path, "json").read_bytes())
    assert before["format_version"] == 1 and "sounds" not in before  # as 1.21.0 made them
    with_recording(ctx, tmp_path)
    after = json.loads(exported(ctx, tmp_path, "json").read_bytes())
    assert after["format_version"] == 2 and len(after["sounds"]) == 1


def test_exports_for_sharing_leave_recordings_out(ctx, tmp_path):
    with_recording(ctx, tmp_path)
    options = ExportOptions("csv", with_photos=True)
    path = ctx.export.export(options, tmp_path / "shared").path
    with zipfile.ZipFile(path) as z:
        assert not [n for n in z.namelist() if n.endswith(".wav")]


def test_a_missing_file_is_counted_in_the_export(ctx, other, tmp_path):
    _, sound = with_recording(ctx, tmp_path)
    ctx.sounds.path_of(sound).unlink()
    summary = ctx.export.export(ExportOptions("archive"), tmp_path / "out")
    assert "1 recordings missing" in summary.describe()
    assert other.wildlife_import.preview(summary.path).sounds_missing == 1
