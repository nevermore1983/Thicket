"""Photos and recordings from iNaturalist on screen: with an import, and "Look for them" in
Settings. The internet is a pretend one (fake_inaturalist.py)."""

import threading

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QPushButton

from fake_inaturalist import FakeInternet, connect_to, import_rows, photos, sounds
from helpers import inat_csv, inat_row
from wildlife.domain.errors import SoundError
from wildlife.ui.exchange.import_dialog import CHECK
from wildlife.ui.exchange.web_files import MissingFilesDialog

LOOK = "Look for photos and recordings on iNaturalist"


@pytest.fixture
def online(ctx, tmp_path):
    internet = FakeInternet(tmp_path)
    connect_to(ctx, internet)
    return internet


@pytest.fixture
def slow(ctx, online):
    """An internet that waits before each file (not the first) until `slow.set()`."""
    go = threading.Event()

    def fetch(url):
        if ("/photos/" in url or "/sounds/" in url) and online.downloads:
            assert go.wait(20)
        return online(url)

    ctx.inaturalist._fetch = fetch
    yield go
    go.set()


def settle():
    for _ in range(4):
        QApplication.processEvents()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)


def import_dialog(window, qtbot, tmp_path, *rows):
    path = tmp_path / "observations-1.csv"
    path.write_text(inat_csv(list(rows)), encoding="utf-8")
    dialog = window.import_data("inaturalist")
    dialog.open_file(path)
    qtbot.waitUntil(lambda: dialog.pages.currentIndex() == CHECK, timeout=10_000)
    return dialog


def look_button(window) -> QPushButton | None:
    window.go("settings")
    settle()
    found = [
        b for b in window.settings_page.findChildren(QPushButton) if b.accessibleName() == LOOK
    ]
    return found[0] if found else None


def looked(window, qtbot):
    """The "Look for them" window, once it has its answer."""
    dialog = window.look_for_missing_files()
    qtbot.waitUntil(lambda: dialog.title.text() != "Looking on iNaturalist…", timeout=10_000)
    return dialog


def buttons(dialog) -> list[str]:
    all_of_them = (dialog.close_btn, dialog.again_btn, dialog.go_btn)
    return [b.text() for b in all_of_them if b.isVisible()]


def test_an_import_brings_both(window, qtbot, tmp_path, online):
    online.sounds[1001] = [70]
    dialog = import_dialog(window, qtbot, tmp_path, inat_row(1))
    assert dialog.files_box.text() == ("Also download the photos and recordings from iNaturalist")
    assert dialog.files_box.isChecked() and "recordings" in dialog.files_note.text()
    dialog._import()
    qtbot.waitUntil(lambda: "added" in dialog.progress_text.text(), timeout=10_000)
    assert dialog.progress_text.text() == "2 photos and 1 recording added."
    assert dialog.undo_btn.isEnabled() and not dialog.download.bar.isVisible()
    (robin,) = dialog.outcome.added
    assert len(photos(window.ctx, robin)) == 2 and len(sounds(window.ctx, robin)) == 1
    dialog.reject()


def test_unticked_means_nothing_is_asked(window, qtbot, tmp_path, online):
    dialog = import_dialog(window, qtbot, tmp_path, inat_row(1))
    dialog.files_box.setChecked(False)
    dialog._import()
    qtbot.waitUntil(lambda: dialog.outcome is not None, timeout=10_000)
    assert online.asked == [] and not dialog.download.bar.isVisible()
    dialog.reject()


def test_a_stopped_import_says_where_to_get_the_rest_and_thats_true(
    window, qtbot, tmp_path, online, slow
):
    online.sounds[1001] = [70]
    dialog = import_dialog(window, qtbot, tmp_path, inat_row(1))
    dialog._import()
    qtbot.waitUntil(lambda: "1 of 3" in dialog.download.text.text(), timeout=10_000)
    assert dialog.download.stop_btn.isVisible() and not dialog.undo_btn.isEnabled()
    dialog.download.stop_btn.click()
    assert not dialog.download.stop_btn.isEnabled()  # it's stopping
    slow.set()
    qtbot.waitUntil(lambda: "added" in dialog.progress_text.text(), timeout=10_000)
    assert dialog.progress_text.text() == (
        "2 photos added. To get the rest, use “Look for them” in Settings › Import &amp; export."
    )
    (robin,) = dialog.outcome.added
    dialog.reject()

    look_button(window).click()
    finish = window.findChild(MissingFilesDialog)
    qtbot.waitUntil(lambda: finish.title.text() == "Found on iNaturalist", timeout=10_000)
    assert finish.text.text().startswith(
        "iNaturalist has 1 recording, for 1 sighting, that isn't in Thicket."
    )
    assert buttons(finish) == ["Cancel", "Download 1 file"]
    finish.go_btn.click()
    qtbot.waitUntil(lambda: finish.outcome is not None, timeout=10_000)
    assert (finish.title.text(), finish.text.text()) == ("Finished", "1 recording added.")
    assert buttons(finish) == ["Close"]
    assert sounds(window.ctx, robin) == ["inaturalist-70.wav"]
    finish.reject()


def test_the_settings_row(window, qtbot, tmp_path, online):
    assert look_button(window) is None  # nothing has come from iNaturalist
    import_rows(window.ctx, tmp_path, inat_row(1))
    qtbot.waitUntil(lambda: look_button(window) is not None, timeout=10_000)
    assert look_button(window).isEnabled() and online.asked == []
    window.ctx.settings.update(allow_online=False)
    qtbot.waitUntil(lambda: not look_button(window).isEnabled(), timeout=10_000)


def test_nothing_missing(window, qtbot, tmp_path, online):
    online.photos[1001] = []
    import_rows(window.ctx, tmp_path, inat_row(1))
    dialog = looked(window, qtbot)
    assert dialog.title.text() == "Nothing is missing" and buttons(dialog) == ["Close"]
    dialog.reject()


def test_no_answer_can_be_tried_again(window, qtbot, tmp_path, online):
    import_rows(window.ctx, tmp_path, inat_row(1))
    online.api_works = False
    dialog = looked(window, qtbot)
    assert (dialog.title.text(), dialog.text.text()) == ("Couldn't look", "Couldn't connect.")
    assert buttons(dialog) == ["Close", "Look again"]
    online.api_works = True
    dialog.again_btn.click()
    qtbot.waitUntil(lambda: dialog.title.text() == "Found on iNaturalist", timeout=10_000)
    assert buttons(dialog) == ["Cancel", "Download 2 files"]
    dialog.reject()


def test_stopping_and_looking_again(window, qtbot, tmp_path, online, slow):
    online.sounds[1001] = [70]
    import_rows(window.ctx, tmp_path, inat_row(1))
    dialog = looked(window, qtbot)
    dialog.go_btn.click()
    qtbot.waitUntil(lambda: "1 of 3" in dialog.downloading.text.text(), timeout=10_000)
    assert buttons(dialog) == ["Close"]
    dialog.downloading.stop_btn.click()
    slow.set()
    qtbot.waitUntil(lambda: dialog.outcome is not None, timeout=10_000)
    assert dialog.title.text() == "Stopped"
    assert dialog.text.text() == "2 photos added. Look again to get the rest."
    assert buttons(dialog) == ["Close", "Look again"]
    dialog.again_btn.click()
    qtbot.waitUntil(lambda: dialog.go_btn.text() == "Download 1 file", timeout=10_000)
    dialog.go_btn.click()
    qtbot.waitUntil(lambda: dialog.title.text() == "Finished", timeout=10_000)
    assert dialog.text.text() == "1 recording added."
    dialog.reject()


def test_if_this_pc_cant_read_recordings_it_says_why(window, qtbot, tmp_path, online):
    def check():
        raise SoundError("Windows came without its media features.")

    window.ctx.sounds.check_ready = check
    online.sounds[1001] = [70, 71]
    import_rows(window.ctx, tmp_path, inat_row(1))
    dialog = looked(window, qtbot)
    dialog.download()
    qtbot.waitUntil(lambda: dialog.outcome is not None, timeout=10_000)
    assert dialog.text.text() == (
        "2 photos added · 2 couldn't be fetched. Windows came without its media features. "
        "Look again to get the rest."
    )
    dialog.reject()


def test_closing_while_downloading_keeps_what_arrived(window, qtbot, tmp_path, online, slow):
    online.sounds[1001] = [70, 71, 72]
    (robin,) = import_rows(window.ctx, tmp_path, inat_row(1)).added
    dialog = looked(window, qtbot)
    dialog.download()
    qtbot.waitUntil(lambda: len(online.downloads) == 1, timeout=10_000)
    dialog.reject()
    settle()
    slow.set()
    qtbot.waitUntil(lambda: len(photos(window.ctx, robin)) >= 1, timeout=10_000)
    assert len(online.downloads) <= 2 and sounds(window.ctx, robin) == []


def test_closing_the_import_window_stops_its_download(window, qtbot, tmp_path, online, slow):
    online.sounds[1001] = [70, 71, 72]
    dialog = import_dialog(window, qtbot, tmp_path, inat_row(1))
    dialog._import()
    qtbot.waitUntil(lambda: len(online.downloads) == 1, timeout=10_000)
    (robin,) = dialog.outcome.added
    dialog.reject()
    settle()
    slow.set()
    qtbot.waitUntil(lambda: len(photos(window.ctx, robin)) >= 1, timeout=10_000)
    assert len(online.downloads) <= 2 and sounds(window.ctx, robin) == []


def test_a_strange_problem_is_explained_simply(window, qtbot, tmp_path, online, monkeypatch):
    import_rows(window.ctx, tmp_path, inat_row(1))

    def broken(*_args):
        raise RuntimeError("inner workings")

    monkeypatch.setattr(window.ctx.inaturalist, "look", broken)
    dialog = looked(window, qtbot)
    assert dialog.text.text() == "Something went wrong. Details are in the log."
    dialog.reject()
