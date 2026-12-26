"""Starting Thicket: logging, data folder, database, theme, then the main window."""

from __future__ import annotations

import argparse
import logging
import sys
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QCoreApplication, Qt, QThread, QThreadPool, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from wildlife import __version__
from wildlife.config.paths import DataPaths, default_data_root
from wildlife.config.std_handles import discard_library_messages
from wildlife.context import AppContext
from wildlife.domain.errors import WildlifeError
from wildlife.logging_setup import setup_logging

if TYPE_CHECKING:
    from wildlife.data.restore import RestoreOutcome

log = logging.getLogger("wildlife")
# Thicket was called WildLife up to 1.1.0. Names Windows remembers keep that first name,
# so upgrades find everything where it was (packaging/installer.iss lists them all).
APP_USER_MODEL_ID = "WildLife.WildLife"  # also in packaging/installer.iss
RUNNING_MUTEX = "WildLife.Running"  # the installer waits while this exists (AppMutex)
_running = None  # the mutex handle, kept open until Thicket exits


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="wildlife", description="Thicket wildlife journal")
    parser.add_argument("--data-dir", type=Path, help="use this data folder instead of the default")
    parser.add_argument("--debug", action="store_true", help="write detailed logs")
    # Used to check a packaged build: open the window, then close and exit 0.
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    # Set when Thicket restarts itself (after choosing a backup to restore): wait for the
    # old window to close instead of handing over to it.
    parser.add_argument("--restarting", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if getattr(sys, "frozen", False):  # the installed app, which has no console
        discard_library_messages()  # before any file is opened
    paths = DataPaths(args.data_dir or default_data_root()).ensure()
    setup_logging(paths.logs, debug=args.debug)
    log.info("Starting Thicket %s", __version__)

    # Where QSettings keeps window and view choices (the registry): the first name, kept
    QCoreApplication.setOrganizationName("WildLife")
    QCoreApplication.setApplicationName("WildLife")
    QCoreApplication.setApplicationVersion(__version__)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    from wildlife.ui.web import scheme

    scheme.prepare()  # before QApplication: the map's web engine needs it
    _set_app_id()
    app = QApplication(sys.argv[:1])
    app.setWindowIcon(QIcon(str(resources.files("wildlife.resources.icons") / "wildlife.ico")))

    # Imported after QApplication exists (these create Qt objects)
    from wildlife.ui import error_handler
    from wildlife.ui.main_window import MainWindow
    from wildlife.ui.single_instance import InstanceServer
    from wildlife.ui.theme.manager import ThemeManager

    if not args.smoke_test and _already_running(args.restarting):
        log.info("Already running; asked the existing window to come forward")
        return 0
    _mark_running()

    reporter = error_handler.ErrorReporter()
    error_handler.install(reporter)
    opened = open_data(paths)
    if opened is None:
        return 1
    ctx, restored = opened

    theme = ThemeManager(app, ctx.settings.current.theme)
    theme.apply()
    window = MainWindow(ctx, theme)
    reporter.set_window(window)
    if not args.smoke_test:
        InstanceServer(lambda: (window.showNormal(), window.raise_(), window.activateWindow()), app)
    window.show()
    if args.smoke_test:
        ctx.settings.update(allow_online=False)  # a build check must not depend on the internet
        QTimer.singleShot(500, lambda: _run_smoke_checks(window, app))
    else:
        QTimer.singleShot(0, lambda: _after_start(ctx, theme, window, restored))
    try:
        return app.exec()
    finally:
        # Let background work (e.g. an automatic backup) finish before the data file is
        # closed: closing it under a running job could crash, or cut a backup short.
        QThreadPool.globalInstance().waitForDone(60_000)
        ctx.close()
        log.info("Closed")


def open_data(paths: DataPaths) -> tuple[AppContext, RestoreOutcome | None] | None:
    """Open the data folder: (context, outcome of a restore done just now, or None).

    A restore chosen earlier is applied first, before anything opens the database. If
    the data can't be opened, you're told why and offered the latest backup; choosing it
    restores it (keeping a safety copy) and tries again. None if Thicket can't start."""
    from wildlife.data.restore import apply_pending_restore
    from wildlife.ui.upgrading import run_while_showing  # "Updating your data..."

    restored = apply_pending_restore(paths)
    try:
        return AppContext.open(paths, run_while_showing), restored
    except WildlifeError as exc:
        log.exception("Could not open data")
        if not _startup_failed(exc.user_message, paths):
            return None
    restored = apply_pending_restore(paths)  # the latest backup, chosen just now
    try:
        return AppContext.open(paths, run_while_showing), restored
    except WildlifeError as again:
        log.exception("Could not open the restored data either")
        _startup_failed(again.user_message, paths, offer_restore=False)
        return None


def _set_app_id() -> None:
    """Tell Windows this is Thicket, not "Python": the taskbar then shows Thicket's icon
    and groups its windows with the Start-menu shortcut (the installer uses the same ID)."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)


def _mark_running() -> None:
    """Let the installer see Thicket is open, so it asks you to close it first instead
    of replacing files under a running app. Windows removes the mark when Thicket exits."""
    global _running
    if sys.platform == "win32":
        import ctypes

        _running = ctypes.windll.kernel32.CreateMutexW(None, False, RUNNING_MUTEX)


def _run_smoke_checks(window, app) -> None:
    """A build check must never wait for a person: any error is logged and exits with 1."""
    try:
        _smoke_checks(window, app)
    except Exception:
        log.exception("Smoke test FAILED")
        app.exit(1)


def _smoke_checks(window, app) -> None:
    """Checks a packaged build can reach its bundled files and run the map
    (used by scripts/build_exe.py). Quits when done."""
    from wildlife.services.species_catalogue import bundled_catalogue, read_records

    path, info = bundled_catalogue()
    first = read_records(path)[0]
    log.info(
        "Smoke test: catalogue %s, %s taxa, first %s",
        info["version"],
        f"{info['taxa']:,}",
        first["k"],
    )
    _smoke_raw()
    _smoke_sqlite()
    _smoke_ssl()
    _smoke_world_map()
    _smoke_sound()
    if app.windowIcon().isNull():
        raise RuntimeError("The app icon wasn't bundled")
    log.info("Smoke test: icon ok")
    window.go("map")
    waited = 0

    def check_map() -> None:
        nonlocal waited
        page = window.map_page
        if page.ready or page.failed or waited >= 20_000:
            log.info("Smoke test: map %s", "ready" if page.ready else "FAILED")
            if page.ready:
                log.info("Smoke test OK")
            app.quit()
            return
        waited += 250
        QTimer.singleShot(250, check_map)

    check_map()


def _smoke_raw() -> None:
    """Prove the RAW libraries (rawpy with LibRaw, and numpy) were bundled and load.
    Rendering RAW files is covered by the tests, against tests/fixtures/photos/sample.dng."""
    import numpy
    import rawpy

    version = ".".join(map(str, rawpy.libraw_version))
    log.info("Smoke test: RAW ok (LibRaw %s, numpy %s)", version, numpy.__version__)


def _smoke_sqlite() -> None:
    """Prove the bundled SQLite can list a table's pages (dbstat). Backups in parts need it
    (docs/32); without it every backup would quietly be kept whole. python.org's Windows
    build of Python has a SQLite without it, uv's own Python one with it (docs/14)."""
    import sqlite3

    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("SELECT COUNT(*) FROM dbstat").fetchone()
    finally:
        conn.close()
    log.info("Smoke test: SQLite %s, page list ok", sqlite3.sqlite_version)


def _smoke_ssl() -> None:
    """Prove Python's downloads run on the OpenSSL it was built for. PyInstaller's Qt
    support can bundle another copy with the same name from elsewhere on the build
    machine (docs/14)."""
    import ssl

    built_for = ssl._OPENSSL_API_VERSION  # (3, 5, 0, 10, 0) for 3.5.10
    if built_for != ssl.OPENSSL_VERSION_INFO:
        wanted = f"{built_for[0]}.{built_for[1]}.{built_for[3]}"
        raise RuntimeError(
            f"Python was built for OpenSSL {wanted}, but {ssl.OPENSSL_VERSION} was bundled"
        )
    ssl.create_default_context()  # reads Windows' trusted certificates into it
    log.info("Smoke test: %s, as Python was built for", ssl.OPENSSL_VERSION)


def _smoke_world_map() -> None:
    """Prove the offline world map's tiles were bundled and read as the map page asks for
    them (docs/33). Drawing them needs a graphics card, which GitHub's build machines lack."""
    from wildlife.ui.web.scheme import world_tiles_file
    from wildlife.ui.web.world import world_tiles

    path = world_tiles_file()
    if not path.is_file():
        raise RuntimeError(f"The world map's tiles weren't bundled: {path} is missing")
    level_0 = world_tiles(path).tile(0, 0, 0)
    if not level_0:
        raise RuntimeError("The world map's tiles have no map of the whole world")
    log.info("Smoke test: world map tiles ok (the whole world in %s bytes)", f"{len(level_0):,}")


def _smoke_sound() -> None:
    """Prove Qt's sound library and FFmpeg were bundled: a made-up second of sound is read,
    its picture drawn, and the player started. Its sound goes nowhere, so no speakers are
    needed (GitHub's build machines have none)."""
    import tempfile
    import wave
    from pathlib import Path

    from PySide6.QtCore import QEventLoop, QUrl

    from wildlife.media import qt_multimedia
    from wildlife.media.sound_reader import read_length
    from wildlife.media.spectrogram import spectrogram

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "second.wav"
        with wave.open(str(path), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(8000)
            f.writeframes(b"\x00\x20\x00\xe0" * 4000)
        length, picture = read_length(path), spectrogram(path)
        player, loop, reached = qt_multimedia().QMediaPlayer(), QEventLoop(), []
        player.positionChanged.connect(lambda at: at > 0 and (reached.append(at), loop.quit()))
        QTimer.singleShot(10_000, loop, loop.quit)
        player.setSource(QUrl.fromLocalFile(str(path)))
        player.play()
        loop.exec()
        player.stop()
        player.setSource(QUrl())  # lets go of the file, so the folder can be deleted
    if not reached:
        raise RuntimeError(f"Sound isn't played: {player.errorString() or 'it never started'}")
    formats = qt_multimedia().QMediaFormat
    codecs = formats().supportedAudioCodecs(formats.ConversionMode.Decode)
    if picture is None or not 900 <= length <= 1100 or len(codecs) < 5:
        raise RuntimeError(f"Sound isn't read properly: {length} ms, {len(codecs)} formats")
    log.info(
        "Smoke test: sound ok (%s ms read, %s formats, played to %s ms)",
        *(length, len(codecs), reached[0]),
    )


def _already_running(restarting: bool) -> bool:
    from wildlife.ui.single_instance import another_instance_is_running

    if not restarting:
        return another_instance_is_running()
    for _ in range(40):  # the old window is closing: wait up to ~12 s for it to go
        if not another_instance_is_running(ask_to_show=False):
            return False
        QThread.msleep(300)
    return another_instance_is_running()


def _after_start(ctx: AppContext, theme, window, restored=None) -> None:
    """Jobs that run once the window is showing. First the data file's check, in the
    background; the jobs that change the file wait until it has passed."""
    if restored is not None:
        window.show_restore_outcome(restored)
    window.check_data_file(then=lambda: _start_jobs(ctx, theme, window))


def _start_jobs(ctx: AppContext, theme, window) -> None:
    """Once the data file has passed its check: install the species list if needed, empty
    the recycle bins of old items, remove old safety copies, and back up if one is due."""
    from wildlife.ui.components.common import freed_after
    from wildlife.ui.dialogs import FirstRunDialog

    if ctx.catalogue.needs_install():
        from wildlife.config.windows_region import windows_country

        updating = ctx.catalogue.installed_version() is not None
        country = None if updating else windows_country()  # for the region page only
        with freed_after(FirstRunDialog(ctx, theme, updating=updating, country=country)) as first:
            first.exec()
    ctx.catalogue.link_renamed_once()
    ctx.catalogue.give_back_names_once()
    removed = ctx.sightings.purge_recycle_bin()
    if removed:
        log.info("Emptied %d old sightings from the recycle bin", removed)
    ctx.outings.purge_deleted()
    ctx.photos.purge_recycle_bin()  # after sightings: their unused photos go with them
    ctx.sounds.tidy()
    ctx.sounds.purge_recycle_bin()  # after sightings, for the same reason
    ctx.backup.tidy_safety_copies()
    if ctx.backup.is_due():
        window.backup_now("auto")
    window.slim_old_backups()
    window.check_for_update()


def _startup_failed(message: str, paths: DataPaths, offer_restore: bool = True) -> bool:
    """Explain why the data can't be opened. Offers the latest good backup if there is
    one; returns True if it was chosen (it's then noted to be restored)."""
    from wildlife.data.restore import latest_backup, request_restore
    from wildlife.ui.components.common import freed_after

    latest = latest_backup(paths) if offer_restore else None
    box = QMessageBox(QMessageBox.Icon.Critical, "Thicket", message)
    info = f"Data folder: {paths.root}"
    restore = None
    if latest is not None:
        when = latest.created.astimezone()
        info += (
            f"\n\nYour latest backup is from {when:%d %b %Y at %H:%M} "
            f"({latest.sightings:,} sightings). Restoring it keeps a safety copy of the "
            "current data file."
        )
        restore = box.addButton("Restore latest backup", QMessageBox.ButtonRole.AcceptRole)
    box.setInformativeText(info)
    open_folder = box.addButton("Open data folder", QMessageBox.ButtonRole.ActionRole)
    box.addButton(QMessageBox.StandardButton.Close)
    with freed_after(box):
        box.exec()
        clicked = box.clickedButton()
    if restore is not None and clicked is restore:
        request_restore(paths, latest.path)
        return True
    if clicked is open_folder:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.root)))
    return False


if __name__ == "__main__":
    raise SystemExit(main())
