import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from helpers import TODAY, taxon_id
from wildlife.domain.errors import BackupError
from wildlife.domain.models import SightingDraft
from wildlife.services.photos import read_info

FIXTURES = Path(__file__).parents[1] / "fixtures" / "photos"


def test_read_info_from_heic_and_jpeg():
    for name in ("sample.heic", "sample.jpg"):
        info = read_info(FIXTURES / name)
        assert (info.width, info.height) == (300, 400)  # upright after rotation
        assert info.taken_at == "2026-10-10 10:42:07"
        assert info.latitude == pytest.approx(51.4955, abs=1e-4)
        assert info.longitude == pytest.approx(0.1975, abs=1e-4)
        assert info.gps_accuracy_m == pytest.approx(4.7)
        assert info.camera == "Apple iPhone 16"


def test_photo_without_exif_still_imports(ctx):
    summary = ctx.photos.import_files([FIXTURES / "no_exif.jpg"])
    assert len(summary.imported) == 1 and summary.imported[0].taken_at is None


def test_import_copies_into_library_and_skips_duplicates(ctx, tmp_path):
    copy = tmp_path / "IMG_0001.HEIC"
    shutil.copy(FIXTURES / "sample.heic", copy)
    first = ctx.photos.import_files([FIXTURES / "sample.heic", FIXTURES / "sample.jpg"])
    again = ctx.photos.import_files([copy])
    assert len(first.imported) == 2 and not first.failed
    assert len(again.imported) == 0 and len(again.duplicates) == 1  # same image, different name
    photo = first.imported[0]
    assert photo.rel_path.startswith("photos/2026/10/") and ctx.photos.path_of(photo).exists()
    assert ctx.photos.inbox_count() == 2  # not attached to a sighting yet


def test_bad_files_are_reported_not_fatal(ctx, tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("hello")
    summary = ctx.photos.import_files([FIXTURES / "corrupt.jpg", notes, FIXTURES / "sample.jpg"])
    assert len(summary.imported) == 1
    assert {name for name, _ in summary.failed} == {"corrupt.jpg", "notes.txt"}


def test_attach_and_detach(ctx):
    photo = ctx.photos.import_files([FIXTURES / "sample.jpg"]).imported[0]
    s = ctx.sightings.save(
        SightingDraft(taxon_id=taxon_id(ctx, "Erithacus rubecula"), observed_date=TODAY)
    )
    ctx.photos.attach(s.sighting.id, [photo.id])
    assert [p.id for p in ctx.photos.for_sighting(s.sighting.id)] == [photo.id]
    assert ctx.sightings.get(s.sighting.id).photo_count == 1
    assert ctx.photos.inbox_count() == 0
    ctx.photos.detach(s.sighting.id, [photo.id])
    assert ctx.photos.inbox_count() == 1


def test_thumbnail_is_made_once_and_upright(ctx):
    photo = ctx.photos.import_files([FIXTURES / "sample.jpg"]).imported[0]
    thumb = ctx.photos.thumbnail(photo, 256)
    assert thumb is not None and thumb.suffix == ".webp"
    from PIL import Image

    with Image.open(thumb) as im:
        assert im.height > im.width  # portrait, i.e. the EXIF rotation was applied
    assert ctx.photos.thumbnail(photo, 256) == thumb


def test_missing_original_gives_no_thumbnail(ctx):
    photo = ctx.photos.import_files([FIXTURES / "sample.jpg"]).imported[0]
    ctx.photos.path_of(photo).unlink()
    assert ctx.photos.thumbnail(photo, 1024) is None


# ---- backups ----------------------------------------------------------------
def test_backup_snapshot_manifest_and_photo_mirror(ctx):
    ctx.photos.import_files([FIXTURES / "sample.jpg"])
    ctx.sightings.save(
        SightingDraft(taxon_id=taxon_id(ctx, "Erithacus rubecula"), observed_date=TODAY)
    )
    result = ctx.backup.backup_now("manual")
    assert result.ok and result.sightings == 1 and result.photos_copied == 1
    snap = Path(result.snapshot)
    manifest = json.loads(snap.with_suffix(".json").read_text())
    assert manifest["integrity"] == "ok" and manifest["counts"]["sighting"] == 1
    assert ctx.backup.last_result().ok
    assert ctx.backup.backup_now("manual").photos_copied == 0  # photos only copied once


def test_backups_keep_going_where_wildlife_put_them(ctx, tmp_path):
    """Thicket was called WildLife: a chosen folder's "WildLife Backups" stays in use."""
    ctx.settings.update(backup_folder=str(tmp_path / "new drive"))
    assert ctx.backup.folder() == tmp_path / "new drive" / "Thicket Backups"
    earlier = tmp_path / "old drive" / "WildLife Backups"
    earlier.mkdir(parents=True)
    ctx.settings.update(backup_folder=str(tmp_path / "old drive"))
    assert ctx.backup.folder() == earlier
    assert Path(ctx.backup.backup_now("manual").snapshot).is_relative_to(earlier)


def test_backup_to_missing_drive_fails_clearly(ctx):
    ctx.settings.update(backup_folder="Z:\\definitely\\not\\here")
    with pytest.raises(BackupError) as err:
        ctx.backup.backup_now()
    assert "drive connected" in err.value.user_message
    assert ctx.backup.last_result().ok is False


def test_backup_is_due_daily_and_after_failures(ctx):
    assert ctx.backup.is_due()
    ctx.backup.backup_now("auto")
    assert not ctx.backup.is_due()
    assert ctx.backup.is_due(now=datetime.now(UTC) + timedelta(hours=25))
    ctx.settings.update(auto_backup=False)
    assert not ctx.backup.is_due()


def test_backup_needed_on_exit_only_after_changes(ctx):
    ctx.backup.backup_now("auto")
    assert not ctx.backup.needed_on_exit()
    ctx.sightings.save(
        SightingDraft(taxon_id=taxon_id(ctx, "Erithacus rubecula"), observed_date=TODAY)
    )
    assert ctx.backup.needed_on_exit()


def test_rotation_keeps_daily_weekly_monthly_and_manual(ctx):
    folder = ctx.backup.folder() / "snapshots"
    folder.mkdir(parents=True)
    start = datetime(2026, 10, 11)
    for d in range(400):  # a year+ of daily automatic snapshots
        day = start - timedelta(days=d)
        (folder / f"{day:%Y-%m-%d}_090000_auto.db").write_bytes(b"x")
    (folder / "2025-01-01_120000_manual.db").write_bytes(b"x")
    ctx.backup._rotate(folder)
    kept = sorted(p.stem for p in folder.glob("*.db"))
    assert "2025-01-01_120000_manual" in kept
    assert all(f"2026-10-{d:02d}_090000_auto" in kept for d in range(5, 12))  # last 7 days
    assert len(kept) <= 1 + 7 + 4 + 12


# ---- safety copies (made before an upgrade or a restore) -------------------------------
def test_old_safety_copies_go_but_the_newest_three_and_recent_ones_stay(ctx, paths):
    folder = paths.internal_backups
    now = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)

    def made(days_ago: int, label: str) -> Path:
        path = folder / f"{now - timedelta(days=days_ago):%Y-%m-%d_%H%M%S}_{label}.db"
        path.write_bytes(b"x")
        return path

    newest = [
        made(5, "before-upgrade-v9-to-v10"),
        made(100, "before-restore"),
        made(200, "before-upgrade-v8-to-v9"),  # old, but one of the newest three
    ]
    old_restore, old_upgrade = made(250, "before-restore"), made(300, "before-upgrade-v7-to-v8")
    side = Path(f"{old_restore}-wal")
    side.write_bytes(b"x")
    damaged = folder / f"{now - timedelta(days=400):%Y-%m-%d_%H%M%S}_before-restore-damaged"
    damaged.mkdir()
    (damaged / "wildlife.db").write_bytes(b"x")
    yours = folder / "2020-01-01_090000_my-own-copy.db"  # not a name Thicket gives
    yours.write_bytes(b"x")

    removed = ctx.backup.tidy_safety_copies(now)
    assert set(removed) == {old_restore, old_upgrade}
    assert not old_restore.exists() and not old_upgrade.exists() and not side.exists()
    assert all(p.exists() for p in newest)
    assert (damaged / "wildlife.db").exists() and yours.exists()  # never touched
    assert ctx.backup.tidy_safety_copies(now) == []  # nothing more to do


def test_safety_copies_from_the_last_three_months_all_stay(ctx, paths):
    now = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    for days_ago in (1, 20, 40, 60, 89):
        when = now - timedelta(days=days_ago)
        (paths.internal_backups / f"{when:%Y-%m-%d_%H%M%S}_before-restore.db").write_bytes(b"x")
    assert ctx.backup.tidy_safety_copies(now) == []
    assert len(list(paths.internal_backups.glob("*.db"))) == 5


# ---- the backup's photo folder ---------------------------------------------------------
def test_backup_drops_photo_copies_no_kept_backup_needs(ctx, tmp_path):
    """The backup's photo folder only ever grew. A copy is now removed once neither your
    library nor any backup still kept refers to it, so every kept backup restores whole."""
    from wildlife.data import snapshot

    ctx.settings.update(backup_folder=str(tmp_path / "drive"))
    gone, kept = ctx.photos.import_files(
        [FIXTURES / "sample.jpg", FIXTURES / "sample.heic"]
    ).imported
    first = Path(ctx.backup.backup_now("manual").snapshot)
    mirror = ctx.backup.folder() / "photos"
    gone_copy = mirror / gone.rel_path.removeprefix("photos/")
    kept_copy = mirror / kept.rel_path.removeprefix("photos/")
    yours = mirror / "my notes.txt"
    yours.write_text("not Thicket's", encoding="utf-8")
    ctx.photos.delete([gone.id])
    ctx.photos.purge_recycle_bin(older_than_days=0)  # deleted for good
    ctx.backup.backup_now("manual")
    assert gone_copy.exists()  # the first backup still needs it
    snapshot.remove(first)  # that backup is no longer kept
    ctx.backup.backup_now("manual")
    assert not gone_copy.exists()
    assert kept_copy.exists() and yours.exists()


def test_an_unreadable_backup_means_no_photo_copies_are_removed(ctx, tmp_path):
    ctx.settings.update(backup_folder=str(tmp_path / "drive"))
    photo = ctx.photos.import_files([FIXTURES / "sample.jpg"]).imported[0]
    ctx.backup.backup_now("manual")
    copy = ctx.backup.folder() / "photos" / photo.rel_path.removeprefix("photos/")
    ctx.photos.delete([photo.id])
    ctx.photos.purge_recycle_bin(older_than_days=0)
    for snap in ctx.backup.snapshots():
        snap.write_bytes(b"damaged")  # can't tell which photos it needs
    ctx.backup.backup_now("manual")
    assert copy.exists()  # so nothing is removed
