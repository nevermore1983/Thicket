"""The To look for lists on My species (docs/38), in a real window. The species are the
test list's; how often each is recorded is made up."""

from datetime import date

import pytest
from PySide6.QtCore import Qt

from helpers import TODAY, taxon_id
from wildlife.domain.models import Identification, SightingDraft
from wildlife.services import stats
from wildlife.ui.pages.list_pages import NEVER, THIS_YEAR
from wildlife.ui.panels.sighting_editor import SightingEditor
from wildlife.ui.panels.species_profile import SpeciesProfile

ROBIN, FOX = "Erithacus rubecula", "Vulpes vulpes"


@pytest.fixture(autouse=True)
def uk_numbers(monkeypatch):
    numbers = {"R1": 900, "B1": 700, "W1": 500, "M1": 50, "L1": 40}
    monkeypatch.setattr(stats, "uk_records", lambda: numbers)


def add(ctx, name, day=TODAY, **details):
    draft = SightingDraft(taxon_id=taxon_id(ctx, name), observed_date=day, **details)
    return ctx.sightings.save(draft).sighting


def open_list(window, which=NEVER):
    window.go("species")
    page = window.species_page
    page.which.setCurrentIndex(page.which.findData(which))
    page.which.activated.emit(page.which.currentIndex())
    return page, page.look_for


def names(view):
    return [view.table.item(r, 0).text() for r in range(view.table.rowCount())]


def column(view, col):
    return [view.table.item(r, col).text() for r in range(view.table.rowCount())]


def test_the_most_recorded_you_have_not_seen(window):
    add(window.ctx, ROBIN)
    page, view = open_list(window)
    assert view.isVisible() and page.which.currentText() == "To look for: never seen"
    # Group by group, the most recorded first. Robin, the birds' #1, has been seen
    assert names(view) == ["Herring Gull", "Pied Wagtail", "Red Fox", "Common Lizard"]
    assert column(view, 2) == ["#2", "#3", "#1", "#1"]
    assert "United Kingdom" in page.subtitle.text()
    assert page.footer.text().startswith("4 species to look for")
    assert view.chips["bird"].text() == "Birds  1/3"
    assert view.chips["mammal"].isVisible() and not view.chips["fish"].isVisible()


def test_one_group_at_a_time(window):
    page, view = open_list(window)
    view.chips["bird"].click()
    assert names(view) == ["Robin", "Herring Gull", "Pied Wagtail"]
    assert page.footer.text().startswith("Birds: you've seen 0 of the 3 most recorded · click")
    assert view.table.isColumnHidden(1)  # every row would say the same
    view.chips["all"].click()
    assert len(names(view)) == 5 and page.footer.text().startswith("5 species")


def test_not_seen_this_year(window):
    add(window.ctx, ROBIN, date(2025, 4, 1))
    add(window.ctx, FOX)
    page, view = open_list(window, THIS_YEAR)
    assert names(view)[0:2] == ["Robin", "Herring Gull"] and "Red Fox" not in names(view)
    assert column(view, 3)[0:2] == ["Last seen 1 Apr 2025", "None yet"]
    assert "this year" in page.subtitle.text()
    assert view.progress("bird") == "Birds: you've seen 0 of the 3 most recorded in 2026"


def test_a_doubtful_sighting_is_mentioned(window):
    add(window.ctx, FOX, is_not_wild=True)
    _, view = open_list(window)
    assert column(view, 3)[names(view).index("Red Fox")] == "Recorded, but not wild"


def test_a_doubtful_sighting_this_year_is_mentioned_on_the_years_list(window):
    add(window.ctx, ROBIN, date(2025, 7, 5))
    add(window.ctx, ROBIN, identification=Identification.PROBABLE)
    _, view = open_list(window, THIS_YEAR)
    assert column(view, 3)[names(view).index("Robin")] == "Recorded, but not certain"


def test_a_species_you_have_not_seen_can_be_added_from_its_profile(window, qtbot):
    _, view = open_list(window)
    view.table.selectRow(names(view).index("Red Fox"))
    profile = window.panel.current()
    assert isinstance(profile, SpeciesProfile) and profile.taxon_id == taxon_id(window.ctx, FOX)
    assert profile.add_button.isVisible() and not profile.sightings_button.isVisible()
    assert not profile.map_button.isVisible()
    qtbot.mouseClick(profile.add_button, Qt.MouseButton.LeftButton)
    editor = window.panel.current()
    assert isinstance(editor, SightingEditor) and editor.picker.taxon.scientific_name == FOX
    assert editor.count.text() == "1" and editor.time.text()  # as Add sighting starts
    # The species is chosen, so the count is next. (hasFocus() needs the window in front)
    qtbot.waitUntil(lambda: window.focusWidget() is editor.count, timeout=5000)
    assert editor.can_close()  # nothing typed yet: closing asks nothing
    editor.save()
    qtbot.waitUntil(lambda: "Red Fox" not in names(view), timeout=5000)
    assert [r.scientific_name for r in window.ctx.stats.life_list()] == [FOX]


def test_double_click_adds_a_sighting(window):
    _, view = open_list(window)
    view.table.doubleClicked.emit(view.table.model().index(0, 0))
    editor = window.panel.current()
    assert isinstance(editor, SightingEditor) and editor.picker.taxon.common_name == "Robin"


def test_a_species_you_have_seen_keeps_its_buttons(window):
    add(window.ctx, ROBIN)
    window.open_species(taxon_id(window.ctx, ROBIN))
    profile = window.panel.current()
    assert profile.sightings_button.isVisible() and profile.map_button.isVisible()
    assert not profile.add_button.isVisible()


def test_refreshing_the_list_does_not_open_a_profile(window, qtbot):
    _, view = open_list(window)
    view.table.selectRow(0)
    window.panel.close_panel()
    add(window.ctx, FOX)
    qtbot.waitUntil(lambda: "Red Fox" not in names(view), timeout=5000)
    assert window.panel.current() is None
    assert not view.table.selectionModel().hasSelection()  # that row is another species now


def test_when_everything_has_been_seen(window):
    for name in (ROBIN, "Larus argentatus", "Motacilla alba"):
        add(window.ctx, name)
    _, view = open_list(window)
    view.chips["bird"].click()
    assert view.nothing.isVisible() and "all 3 species" in view.nothing.text()
    view.chips["mammal"].click()
    assert view.table.isVisible()


def test_with_no_numbers_the_page_says_so(window, monkeypatch):
    monkeypatch.setattr(stats, "uk_records", dict)
    _, view = open_list(window)
    assert view.nothing.isVisible() and "no list for your region" in view.nothing.text()
    assert not view.chips["all"].isVisible()


def test_with_little_room_the_groups_are_a_menu(window, qtbot):
    _, view = open_list(window)
    assert view.chips["bird"].isVisible() and not view.groups.isVisible()
    window.resize(1024, 700)
    view.table.selectRow(0)  # opens the side panel
    qtbot.waitUntil(lambda: view.groups.isVisible(), timeout=3000)
    assert not view.chips["bird"].isVisible() and view.table.isColumnHidden(1)
    assert [view.groups.itemText(i) for i in range(view.groups.count())][:2] == [
        "All groups",
        "Birds  0/3",
    ]
    view.groups.setCurrentIndex(2)
    view.groups.activated.emit(2)
    assert names(view) == ["Red Fox"] and view.chips["mammal"].isChecked()
    window.panel.close_panel()
    window.resize(1360, 860)
    qtbot.waitUntil(lambda: view.chips["mammal"].isVisible(), timeout=3000)


def test_going_back_to_the_life_list(window):
    add(window.ctx, ROBIN)
    page, view = open_list(window)
    page._choose(None)
    assert page.table.isVisible() and not view.isVisible()
    assert "life list" in page.subtitle.text() and page.footer.text().startswith("1 species on")


def test_a_group_the_next_region_lacks_goes_back_to_all(window):
    _, view = open_list(window)
    view.chips["mammal"].click()
    bird = {"k": "gbif:1", "r": "species", "s": "Aus bus", "c": "Made-up Bird", "pr": 5}
    bird["l"] = ["Animalia", "Chordata", "Aves", None, None]
    window.ctx.catalogue.install_pack([bird], region="fr", name="France", version="test")
    window.ctx.catalogue.set_region("fr")
    window.species_page.refresh()
    assert view.group == "all" and names(view) == ["Made-up Bird"]
    assert "France" in window.species_page.subtitle.text()
