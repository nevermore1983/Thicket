"""The dashboard rearranges to fit, and no page scrolls sideways (docs/41)."""

from datetime import date, timedelta

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QScrollArea

from helpers import TODAY, taxon_id
from wildlife.domain.models import PlaceDraft, SightingDraft
from wildlife.ui.components.activity import ActivityStrip
from wildlife.ui.components.common import ElidedLabel
from wildlife.ui.components.rows import RowButton
from wildlife.ui.main_window import NAV, SETTINGS

ROBIN, FOX = "Erithacus rubecula", "Vulpes vulpes"
LONG = "The far reedbed beside the old railway bridge at Great Marshes Nature Reserve"


@pytest.fixture
def dash(window):
    """The dashboard of a library with something on every card, and very long names."""
    ctx = window.ctx
    place = ctx.places.save(PlaceDraft(name=LONG, latitude=51.5, longitude=0.2)).id
    for sci in (ROBIN, FOX, "Sympetrum striolatum", "Motacilla alba"):
        for day in (TODAY, TODAY - timedelta(days=1), TODAY.replace(year=TODAY.year - 1)):
            ctx.sightings.save(SightingDraft(taxon_id(ctx, sci), day, place_id=place))
    ctx.sightings.save(SightingDraft(taxon_id(ctx, FOX), TODAY))  # one without a location
    moth = ctx.catalogue.add_species("Tinea imaginaria", f"Small brown moth of {LONG[4:]}", 4)
    ctx.sightings.save(SightingDraft(moth.id, TODAY, place_id=place))
    window.setMaximumSize(4000, 4000)  # else no wider than GitHub's screen
    window.map_page.failed = True  # don't start the browser engine
    window.go("dashboard")
    window.dashboard.refresh()
    return window.dashboard


def card(dash, title) -> QFrame:
    return next(
        f for f in dash._page.findChildren(QFrame, "Card") if f.findChild(QLabel).text() == title
    )


def place_of(dash, widget):
    return widget.mapTo(dash, widget.rect().topLeft())


def settle():
    """Let the page finish rearranging (moved cards are measured again a moment later), and
    redrawn pages' old copies go."""
    for _ in range(4):
        QApplication.processEvents()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)


def sideways(page) -> list[tuple[int, int]]:
    return [
        (a.widget().width(), a.viewport().width())
        for a in page.findChildren(QScrollArea)
        if a.isVisible() and a.horizontalScrollBar().maximum() > 0
    ]


@pytest.mark.parametrize("panel", [False, True])
def test_no_page_scrolls_sideways(window, dash, panel):
    for entry in (*NAV, SETTINGS):
        window.panel.close_panel()
        window.go(entry.key)
        page = window.pages.currentWidget()
        if panel:
            window.open_species(taxon_id(window.ctx, ROBIN))
        for width in (*range(1700, 1200, -50), *range(1200, 1023, -11), 1024):
            window.resize(width, 640)
            assert window.width() == width
            settle()
            assert not sideways(page), (entry.key, width)


def test_the_dashboard_rearranges(window, dash, qtbot):
    attention, recent = card(dash, "Needs attention"), card(dash, "Recent sightings")
    tiles = dash._tile_list

    window.resize(1280, 800)
    qtbot.waitUntil(lambda: place_of(dash, attention).y() == place_of(dash, recent).y())
    assert place_of(dash, attention).x() > place_of(dash, recent).x()
    assert len({place_of(dash, t).y() for t in tiles}) == 1

    window.open_species(taxon_id(window.ctx, ROBIN))
    window.resize(window.minimumSize())
    qtbot.waitUntil(lambda: place_of(dash, attention).x() == place_of(dash, recent).x())
    assert place_of(dash, attention).y() < place_of(dash, recent).y()  # it comes first
    assert len({place_of(dash, t).y() for t in tiles}) == 2
    assert [place_of(dash, t).x() for t in tiles[:2]] == [place_of(dash, t).x() for t in tiles[2:]]
    order = [card(dash, name) for name in ("New in 2026", "Most seen in 2026")]
    assert place_of(dash, recent).y() < place_of(dash, order[0]).y() < place_of(dash, order[1]).y()

    window.resize(1700, 800)  # and back
    qtbot.waitUntil(lambda: place_of(dash, attention).y() == place_of(dash, recent).y())


def test_rearranging_keeps_your_place_and_the_focus(window, dash, qtbot):
    window.resize(1280, 640)
    page, scroll = dash._page, dash._page.findChild(QScrollArea).verticalScrollBar()
    row = card(dash, "Recent sightings").findChildren(RowButton)[1]
    window.activateWindow()
    row.setFocus()
    qtbot.waitUntil(lambda: scroll.maximum() > 200)
    scroll.setValue(200)
    window.open_species(taxon_id(window.ctx, ROBIN))
    row.setFocus()
    window.resize(1024, 640)
    qtbot.waitUntil(lambda: dash._arranged == (False, False))
    assert dash._page is page and window.focusWidget() is row
    assert scroll.value() == 200


def test_tab_follows_the_order_on_screen(window, dash):
    def next_row(widget):
        while True:
            widget = widget.nextInFocusChain()
            if isinstance(widget, RowButton) and widget.focusPolicy() & Qt.FocusPolicy.TabFocus:
                return widget

    def rows(title):
        found = card(dash, title).findChildren(RowButton)
        return [r for r in found if r.focusPolicy() & Qt.FocusPolicy.TabFocus]

    for width, first, second in (
        (1280, "Recent sightings", "Needs attention"),
        (1024, "Needs attention", "Recent sightings"),
        (1280, "Recent sightings", "Needs attention"),
    ):
        if width == 1024:
            window.open_species(taxon_id(window.ctx, ROBIN))
        else:
            window.panel.close_panel()
        window.resize(width, 640)
        assert next_row(rows(first)[-1]) is rows(second)[0], width
        assert next_row(rows(second)[-1]) is rows("New in 2026")[0], width


def test_names_are_shortened_but_advice_is_not(window, dash, qtbot):
    window.open_species(taxon_id(window.ctx, ROBIN))
    window.resize(window.minimumSize())
    labels = card(dash, "Recent sightings").findChildren(ElidedLabel)
    where = next(label for label in labels if LONG in label.full_text())
    qtbot.waitUntil(lambda: where.text().endswith("…"))
    assert where.toolTip() == where.full_text()
    for label in card(dash, "Needs attention").findChildren(QLabel):
        if label.text() and label.objectName() != "RowSide":
            assert not isinstance(label, ElidedLabel) and "…" not in label.text()
            assert label.height() >= label.heightForWidth(label.width()), label.text()
            assert label.width() >= label.minimumSizeHint().width(), label.text()


def test_the_whole_year_fits_the_smallest_window(window, dash):
    strip = dash._page.findChild(ActivityStrip)
    window.open_species(taxon_id(window.ctx, ROBIN))
    last = date(TODAY.year, 12, 31)
    for width in (1700, 1280, 1190, 1024):
        window.resize(width, 640)
        settle()
        assert strip._rect(last).right() <= strip.width(), width
        for day in (date(TODAY.year, 1, 1), TODAY, last):
            square = strip._rect(day)
            assert square.width() >= 4 and square.bottom() <= strip.height()
            assert strip.day_at(QPointF(square.center())) == day  # each can be clicked
