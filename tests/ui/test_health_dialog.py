"""The health check window: every fix button stays in view, however long the names a
finding lists."""

from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication, QPushButton

from wildlife.services.health import PROBLEM, WARNING, Finding, HealthReport
from wildlife.ui.maintenance.health_dialog import NameList


def name(n: int) -> str:
    """A photo file's name in the library: as long as the real ones."""
    return (
        f"photos/2025/05/{n:04d}"
        + "ddbb4de73a0e3f6b41b8942a1ea302f44192ac0031eb4089835a5916fb2b.jpg"
    )


def report_with_long_names() -> HealthReport:
    return HealthReport(
        [
            Finding(
                PROBLEM,
                "4,507 photo files are missing",
                "They aren't in your backup either.",
                "find_photos",
                "Look in a folder…",
                items=tuple(name(n) for n in range(8)),
            ),
            Finding(
                WARNING, "Backups are on the same drive", "", "choose_backup_folder", "Choose…"
            ),
        ]
    )


def test_fix_buttons_stay_in_view_beside_long_names(window, qtbot):
    dialog = window.health_check()
    qtbot.waitUntil(lambda: dialog.report is not None, timeout=10_000)
    dialog.resize(dialog.minimumSize())
    dialog.show_report(report_with_long_names())
    qtbot.wait(300)  # the window lays itself out again
    viewport = dialog.scroll.viewport()
    assert dialog.scroll.horizontalScrollBar().maximum() == 0  # nothing wider than the window
    for label in ("Look in a folder…", "Choose…"):
        (fix,) = [b for b in dialog.findChildren(QPushButton) if b.text() == label]
        where = QRect(fix.mapTo(viewport, QPoint(0, 0)), fix.size())
        assert viewport.rect().contains(where), label

    (names,) = dialog.findChildren(NameList)
    shown = names.text().splitlines()
    assert len(shown) == 6 and shown[-1] == "…"  # the first five, and there are more
    for n, line in enumerate(shown[:5]):
        assert line != name(n) and "…" in line  # shortened in the middle,
        assert line.startswith("photos/2025/05/") and line.endswith(".jpg")  # both ends kept
    assert names.toolTip().splitlines() == [name(n) for n in range(8)]  # every one in full
    names.copy_all()
    assert QApplication.clipboard().text().splitlines() == [name(n) for n in range(8)]
    dialog.reject()
