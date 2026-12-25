"""The dashboard's "On this day" card, and buttons that wrap (docs/40-on-this-day-plan.md)."""

from datetime import date, timedelta
from itertools import combinations

import pytest
from PIL import Image
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtWidgets import QComboBox, QFrame, QLabel, QPushButton, QScrollArea

from helpers import TODAY, taxon_id
from wildlife.domain.filters import SightingFilter
from wildlife.domain.models import PlaceDraft, SightingDraft
from wildlife.ui.components.common import ElidedLabel
from wildlife.ui.components.rows import RowButton

ROBIN, FOX, DARTER = "Erithacus rubecula", "Vulpes vulpes", "Sympetrum striolatum"


def add(ctx, sci, day, **kw):
    return ctx.sightings.save(
        SightingDraft(taxon_id=taxon_id(ctx, sci), observed_date=day, **kw)
    ).sighting


def years_ago(n):
    return TODAY.replace(year=TODAY.year - n)


def card(window) -> QFrame | None:
    """The card, on the page as drawn now."""
    page = window.dashboard._page
    return next(
        (f for f in page.findChildren(QFrame, "Card") if f.accessibleName() == "On this day"), None
    )


def rows(window) -> list[tuple[str, str]]:
    return [
        (r.findChild(QLabel, "RowTitle").text(), r.findChild(ElidedLabel, "RowMeta").full_text())
        for r in card(window).findChildren(RowButton)
    ]


def test_no_card_when_there_is_nothing(window):
    add(window.ctx, ROBIN, TODAY)
    window.go("dashboard")
    window.dashboard.refresh()
    assert card(window) is None


def test_a_row_for_each_year_opens_that_day(window, qtbot):
    ctx = window.ctx
    marsh = ctx.places.save(PlaceDraft(name="Marsh", latitude=51.5, longitude=0.2)).id
    add(ctx, ROBIN, years_ago(4), place_id=marsh)
    for sci in (ROBIN, FOX, DARTER, "Larus", "Motacilla alba"):
        add(ctx, sci, years_ago(1), place_id=marsh)
    window.go("dashboard")
    window.dashboard.refresh()
    assert card(window).findChild(QLabel).text() == "On this day"
    assert rows(window) == [
        (
            "2025 · 1 year ago",
            "5 sightings, 5 species: Red Fox ★, Common Darter ★, Pied Wagtail ★ and 2 more · Marsh",
        ),
        ("2022 · 4 years ago", "1 sighting: Robin ★ · Marsh"),
    ]
    row = card(window).findChildren(RowButton)[1]
    row.setFocus()
    qtbot.keyClick(row, Qt.Key.Key_Return)
    assert window.current_page() == "calendar"
    assert (window.calendar_page.view, window.calendar_page.anchor) == ("day", years_ago(4))


def test_the_closest_days_say_so_and_give_their_dates(window):
    add(window.ctx, ROBIN, years_ago(2) - timedelta(days=2))
    add(window.ctx, FOX, years_ago(2) - timedelta(days=2))
    window.go("dashboard")
    window.dashboard.refresh()
    texts = [label.text() for label in card(window).findChildren(QLabel)]
    assert texts[0] == "Around this day"
    assert texts[1] == "Nothing on 11 October in earlier years, so here are the closest days."
    assert rows(window) == [
        ("9 Oct 2024 · 2 years ago", "2 sightings, 2 species: Robin ★ and Red Fox ★")
    ]


def test_show_all_adds_the_older_years_in_place(window, qtbot):
    for n in range(1, 9):
        add(window.ctx, ROBIN, years_ago(n))
    window.go("dashboard")
    window.dashboard.refresh()
    assert len(rows(window)) == 5
    page = window.dashboard._page
    more = next(b for b in card(window).findChildren(QPushButton) if "Show all" in b.text())
    assert more.text() == "Show all 8 years"
    more.click()
    assert window.dashboard._page is page  # not redrawn: the page would jump to the top
    assert [title[:4] for title, _ in rows(window)] == [str(2026 - n) for n in range(1, 9)]
    window.dashboard.refresh()  # e.g. after adding a sighting: still all of them
    assert len(rows(window)) == 8
    window.ctx.set_today(TODAY + timedelta(days=1))
    window._new_day()  # midnight: the day after, so "around this day", and the first five
    assert card(window).findChild(QLabel).text() == "Around this day" and len(rows(window)) == 5


def test_the_days_photo_is_shown(window, qtbot, tmp_path):
    ctx = window.ctx
    picture = tmp_path / "fox.jpg"
    Image.new("RGB", (400, 300), "#c03020").save(picture)
    s = add(ctx, FOX, years_ago(1))
    ctx.photos.import_files([picture])
    ctx.photos.attach(s.id, [ctx.photos.inbox()[0].id])
    window.go("dashboard")
    window.dashboard.refresh()

    def is_photo():
        image = card(window).findChild(RowButton).picture.pixmap().toImage()
        colour = image.pixelColor(image.width() // 2, image.height() // 2)
        return colour.red() > 150 and colour.blue() < 90 and colour.green() < 90

    qtbot.waitUntil(is_photo, timeout=5000)


def test_a_long_row_is_cut_to_fit(window, qtbot):
    long = "The far end of the long marsh by the old railway bridge " * 3
    add(window.ctx, ROBIN, years_ago(1), location_text=long[:200].strip())
    window.go("dashboard")
    window.dashboard.refresh()
    window.resize(window.minimumSize())
    label = card(window).findChild(ElidedLabel, "RowMeta")
    qtbot.waitUntil(lambda: label.text().endswith("…"), timeout=2000)
    assert label.toolTip() == label.full_text() == label.accessibleName()
    assert label.fontMetrics().horizontalAdvance(label.text()) <= label.width()
    scroll = window.dashboard._page.findChild(QScrollArea)
    assert card(window).width() <= scroll.widget().width()
    assert card(window).minimumSizeHint().width() < 400  # it never widens the page


# ---- buttons that wrap ----------------------------------------------------------------


def cut(page) -> list[str]:
    """Buttons and boxes narrower than their words need."""
    return [
        w.currentText() if isinstance(w, QComboBox) else w.text()
        for kind in (QPushButton, QComboBox)
        for w in page.findChildren(kind)
        if w.isVisible() and w.width() < w.sizeHint().width()
    ]


def overlapping(page) -> list[str]:
    """Controls drawn over each other, or past the page's right-hand edge."""
    controls = [page.modes, page.weight_box, page.places_box, page.basemap_box, page.fit_button]
    controls += [*page.filter_bar.findChildren(QPushButton), page.status, page.missing]
    boxes = [(w, QRect(w.mapTo(page, QPoint(0, 0)), w.size())) for w in controls if w.isVisible()]
    bad = [f"{a} over {b}" for (a, x), (b, y) in combinations(boxes, 2) if x.intersects(y)]
    return bad + [f"{w} past the edge" for w, box in boxes if box.right() > page.width()]


@pytest.mark.parametrize("panel", [False, True])
def test_map_buttons_can_be_read_at_every_width(window, qtbot, panel):
    ctx, page = window.ctx, window.map_page
    page.failed = True  # only the buttons matter here: don't start the browser engine
    window.setMaximumSize(4000, 4000)  # else no wider than GitHub's screen
    window.go("map")
    if panel:
        window.open_species(taxon_id(ctx, ROBIN))
    place = ctx.places.save(
        PlaceDraft(name="Old Railway Marsh Nature Reserve", latitude=51.5, longitude=0.2)
    ).id
    filters = SightingFilter(
        category_ids=frozenset({1}),
        date_from=date(2020, 1, 1),
        date_to=date(2025, 12, 31),
        place_ids=frozenset({place}),
        taxon_ids=frozenset({taxon_id(ctx, ROBIN)}),
    )
    page.status.setText("12,345 sightings on the map")
    page.missing.setText("1,234 without a location")
    page.missing.show()
    for flt in (SightingFilter(), filters):
        page.set_filter(flt)
        for mode in ("pins", "heat", "squares"):
            page.set_mode(mode)
            for width in range(1500, 1023, -28):
                window.resize(width, 640)
                assert window.width() == width
                qtbot.waitUntil(lambda: not cut(page), timeout=1000)
                assert overlapping(page) == [], (mode, width)


def test_map_buttons_stay_on_one_line_when_there_is_room(window, qtbot):
    page = window.map_page
    page.failed = True
    window.setMaximumSize(4000, 4000)
    window.resize(1360, 860)
    window.go("map")

    def middle(w):
        return w.mapTo(page, w.rect().center()).y()

    for mode in ("pins", "heat"):
        page.set_mode(mode)
        controls = [page.modes, page.places_box, page.basemap_box, page.fit_button]
        qtbot.waitUntil(lambda c=controls: max(map(middle, c)) - min(map(middle, c)) <= 1)
        right_edge = page.fit_button.mapTo(page, page.fit_button.rect().topRight()).x()
        assert page.width() - right_edge == 29  # the page's margin: at the right-hand edge
