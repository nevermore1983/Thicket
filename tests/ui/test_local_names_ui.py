"""Species names in a region's own languages, on screen (docs/31-local-names-plan.md,
step 2): Settings › Region › Names, the other name in the profile and the picker, and
lists sorted as the language sorts. Invented packs, real names."""

from PySide6.QtWidgets import QComboBox, QLabel, QPushButton

from helpers import FRANCE_PACK, TODAY, serve_packs, taxon_id
from wildlife.domain.models import SightingDraft
from wildlife.ui.regions import AddPackDialog

STARLING = {
    "k": "gbif:9809229",
    "r": "species",
    "s": "Sturnus vulgaris",
    "c": "Starling",
    "lp": {"fr": "Étourneau sansonnet"},
    "l": ["Animalia", "Chordata", "Aves", "Passeriformes", "Sturnidae"],
    "pr": 8000,
}
FRANCE = [*FRANCE_PACK, STARLING]


def add_france(ctx, records=FRANCE):
    ctx.catalogue.install_pack(list(records), region="fr", name="France", version="test")
    ctx.catalogue.set_region("fr")


def names_row(page) -> QComboBox | None:
    """The newest Names menu: refreshing replaces the page, and Qt deletes the old one later."""
    menus = [c for c in page.findChildren(QComboBox) if c.accessibleName() == "Names"]
    return menus[-1] if menus else None


def texts(page) -> str:
    return " ".join(label.text() for label in page.findChildren(QLabel))


def test_settings_offers_the_regions_languages_and_shows_the_choice(window):
    ctx = window.ctx
    add_france(ctx)
    page = window.settings_page
    page.refresh()
    menu = names_row(page)
    assert [menu.itemText(i) for i in range(menu.count())] == ["English", "French (4 species)"]
    assert menu.currentText() == "English"  # nothing changes until you choose
    menu.activated.emit(1)
    assert ctx.catalogue.names_language() == "fr"
    assert ctx.catalogue.get(taxon_id(ctx, "Erithacus rubecula")).common_name == (
        "Rougegorge familier"
    )
    assert names_row(page).currentText() == "French (4 species)"
    names_row(page).activated.emit(0)
    assert ctx.catalogue.names_language() is None


def test_the_uk_has_no_names_choice(window):
    window.settings_page.refresh()
    assert names_row(window.settings_page) is None
    assert "Names" not in texts(window.settings_page)


def test_a_pack_from_before_1_13_is_to_be_updated(window, qtbot):
    ctx = window.ctx
    add_france(ctx)
    with ctx.db.transaction() as conn:  # as 1.12 left it, from the pack on offer now
        conn.execute("DELETE FROM taxon_local")
        conn.execute("UPDATE species_pack SET local_names = 0, version = '2026-10-18'")
    page = window.settings_page
    page.refresh()
    assert names_row(page) is None
    assert "To show France's species in French, update its species pack" in texts(page)
    buttons = [b for b in page.findChildren(QPushButton) if b.text() == "Update…"]
    assert buttons and buttons[-1].accessibleName() == "Update France's species pack"
    # ... which opens Add a region with France chosen
    serve_packs(ctx, [("fr", "France", FRANCE), ("be", "Belgium", FRANCE)])
    dialog = AddPackDialog(ctx, window, "fr")
    qtbot.waitUntil(lambda: dialog.picker.chosen() is not None, timeout=10_000)
    assert dialog.picker.chosen().region == "fr" and dialog.add_btn.isEnabled()
    # the same version 1.12 added, but 1.12 left out its names: so it's an update
    assert france_row(dialog).endswith("added: update available")
    dialog.reject()
    with ctx.db.transaction() as conn:  # once updated, it's just added
        conn.execute("UPDATE species_pack SET local_names = 1")
    dialog = AddPackDialog(ctx, window)
    qtbot.waitUntil(lambda: france_row(dialog) is not None, timeout=10_000)
    assert france_row(dialog).endswith("·  added")
    dialog.reject()


def france_row(dialog) -> str | None:
    """France's line in Add a region's list (None until the list has come)."""
    rows = (dialog.picker.list.item(i).text() for i in range(dialog.picker.list.count()))
    return next((text for text in rows if "France" in text), None)


def test_a_region_without_names_in_its_language_says_so(window):
    ctx = window.ctx
    kenya = [{k: v for k, v in r.items() if k not in ("ln", "lp")} for r in FRANCE_PACK]
    ctx.catalogue.install_pack(kenya, region="ke", name="Kenya", version="test")
    ctx.catalogue.set_region("ke")
    window.settings_page.refresh()
    assert names_row(window.settings_page) is None
    assert "Kenya's species pack has no names in Swahili yet" in texts(window.settings_page)


def test_the_profile_and_picker_show_the_other_name(window, qtbot):
    ctx = window.ctx
    add_france(ctx)
    ctx.catalogue.set_names_language("fr")
    robin = taxon_id(ctx, "Erithacus rubecula")
    window.open_species(robin)
    profile = window.panel.current()
    (other,) = [w for w in profile.findChildren(QLabel) if w.objectName() == "OtherName"]
    assert other.text() == "Robin"
    window.panel.back()
    # the picker: typing the English name finds it, shown in French with "Robin" beside
    window.add_sighting()
    editor = window.panel.current()
    qtbot.keyClicks(editor.picker.edit, "robin")
    listed = editor.picker.list

    def shown() -> str:
        """The first suggestion. (One with no widget is a message, such as "No species...")"""
        first = listed.itemWidget(listed.item(0)) if listed.count() else None
        return " ".join(label.text() for label in first.findChildren(QLabel)) if first else ""

    def found():
        assert listed.isVisible() and "Rougegorge familier" in shown(), (
            editor.picker.edit.text(),
            [listed.item(i).text() for i in range(listed.count())],
        )

    qtbot.waitUntil(found, timeout=10_000)
    assert "Robin" in shown()
    assert "also" not in shown()  # the other name says it already


def test_my_species_sorts_names_without_accents(window):
    ctx = window.ctx
    add_france(ctx)
    ctx.catalogue.set_names_language("fr")
    for name in ("Erithacus rubecula", "Sturnus vulgaris", "Vulpes vulpes"):
        ctx.sightings.save(SightingDraft(taxon_id(ctx, name), TODAY))
    page = window.species_page
    page.refresh()
    names = [page.table.item(r, 0).text() for r in range(page.table.rowCount())]
    assert names == ["Étourneau sansonnet", "Renard roux", "Rougegorge familier"]


def drawn_in(text: str, font) -> list[tuple[str, bool]]:
    """The fonts Qt really draws `text` in (its fallbacks included), and whether bold."""
    from PySide6.QtGui import QFont, QTextLayout

    layout = QTextLayout(text, font)
    layout.beginLayout()
    layout.createLine()
    layout.endLayout()
    return [
        (run.rawFont().familyName(), run.rawFont().weight() >= QFont.Weight.Bold)
        for run in layout.glyphRuns()
    ]


def test_chinese_and_japanese_names_are_drawn_in_their_own_fonts_in_bold(window, qtbot):
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication

    ctx, app = window.ctx, QApplication.instance()
    installed = set(QFontDatabase.families())  # Windows has these fonts; elsewhere, not

    def shows(region, language, name, font):
        sika = {
            "k": "gbif:2440954",
            "r": "species",
            "s": "Cervus nippon",
            "c": "Sika Deer",
            "lp": {language: name},
            "l": ["Animalia", "Chordata", "Mammalia", "Artiodactyla", "Cervidae"],
            "pr": 900,
        }
        ctx.catalogue.install_pack([*FRANCE, sika], region=region, name=region, version="test")
        ctx.catalogue.set_region(region)
        ctx.catalogue.set_names_language(language)
        qtbot.waitUntil(lambda: app.font().families()[2] == font, timeout=2000)
        assert f'"{font}"' in app.styleSheet()
        assert app.font().hintingPreference() == QFont.HintingPreference.PreferNoHinting
        if font in installed:
            bold = QFont(app.font())
            bold.setBold(True)
            # its name, and 鹿 ("deer"), which Chinese and Japanese both write
            assert drawn_in(name, bold) == drawn_in("鹿", bold) == [(font, True)]

    shows("jp", "ja", "ニホンジカ", "Yu Gothic UI")
    families = app.font().families()
    assert families.index("Yu Gothic UI") < families.index("Microsoft YaHei UI")
    # Taiwan next: 鹿 now in the traditional Chinese font, not the Japanese one Qt had
    # already chosen for it
    shows("tw", "zh", "梅花鹿", "Microsoft JhengHei UI")
    # Back to France: the interface font as it always was
    add_france(ctx)
    qtbot.waitUntil(lambda: "Yu Gothic UI" not in app.font().families(), timeout=2000)
    assert app.font().hintingPreference() == QFont.HintingPreference.PreferDefaultHinting
    assert "Yu Gothic UI" not in app.styleSheet()
