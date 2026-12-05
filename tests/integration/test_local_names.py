"""Species names in a region's own languages (docs/31-local-names-plan.md, step 2): a
pack's one name per language (`lp`) is kept, each region chooses English or one of its
languages, and every screen shows the choice. Invented packs, real names."""

import sqlite3

from helpers import FRANCE_PACK, MINI_CATALOGUE, TODAY, taxon_id
from wildlife.data.migrate import available_migrations, migrate
from wildlife.data.repositories import taxa as taxa_repo
from wildlife.domain.filters import SightingFilter
from wildlife.domain.models import SightingDraft

_BIRD = ["Animalia", "Chordata", "Aves", "Passeriformes"]
STARLING = {
    "k": "gbif:9809229",
    "r": "species",
    "s": "Sturnus vulgaris",
    "c": "Starling",
    "lp": {"fr": "Étourneau sansonnet"},
    "l": [*_BIRD, "Sturnidae"],
    "pr": 8000,
}
CHIFFCHAFF = {  # no French name in this pack
    "k": "gbif:2493100",
    "r": "species",
    "s": "Phylloscopus collybita",
    "c": "Chiffchaff",
    "l": [*_BIRD, "Phylloscopidae"],
    "pr": 5000,
}
BEETLE = {  # no name at all
    "k": "gbif:4470001",
    "r": "species",
    "s": "Carabus auratus",
    "l": ["Animalia", "Arthropoda", "Insecta", "Coleoptera", "Carabidae"],
    "pr": 10,
}
FRANCE = [*FRANCE_PACK, STARLING, CHIFFCHAFF, BEETLE]
# Belgium: three languages, and not every species named in each
BELGIUM = [
    {
        "k": "gbif:2492462",
        "r": "species",
        "s": "Erithacus rubecula",
        "c": "Robin",
        "lp": {"fr": "Rougegorge familier", "nl": "Roodborst", "de": "Rotkehlchen"},
        "l": [*_BIRD, "Muscicapidae"],
        "pr": 9000,
    },
    {
        "k": "gbif:5219243",
        "r": "species",
        "s": "Vulpes vulpes",
        "c": "Red Fox",
        "lp": {"nl": "Vos"},
        "l": ["Animalia", "Chordata", "Mammalia", "Carnivora", "Canidae"],
        "pr": 700,
    },
]


def install(ctx, region="fr", name="France", records=FRANCE, version="test"):
    ctx.catalogue.install_pack(list(records), region=region, name=name, version=version)


def shown(ctx, scientific_name):
    return ctx.catalogue.get(taxon_id(ctx, scientific_name)).display_name


def in_french(ctx):
    install(ctx)
    ctx.catalogue.set_region("fr")
    ctx.catalogue.set_names_language("fr")


def test_a_packs_local_names_are_kept_and_counted(ctx):
    install(ctx)
    assert ctx.catalogue.local_name_counts("fr") == {"fr": 4}
    assert ctx.catalogue.has_local_names("fr")
    (france,) = [p for p in ctx.catalogue.packs() if p["region"] == "fr"]
    assert france["name"] == "France"  # not a species' name
    assert ctx.catalogue.local_name_counts("uk") == {}
    # English stays the default: nothing changes until you choose
    ctx.catalogue.set_region("fr")
    assert ctx.catalogue.names_language() is None
    assert shown(ctx, "Erithacus rubecula") == "Robin"
    # and the shown names are searchable, though the pack doesn't list them in "ln"
    assert [m.taxon.scientific_name for m in ctx.catalogue.search("étourneau")] == [
        "Sturnus vulgaris"
    ]


def test_choosing_a_language_shows_its_names_everywhere(ctx):
    install(ctx)
    ctx.catalogue.set_region("fr")
    robin = taxon_id(ctx, "Erithacus rubecula")
    ctx.sightings.save(SightingDraft(robin, TODAY))
    ctx.catalogue.set_names_language("fr")
    assert ctx.catalogue.names_language() == "fr"
    assert shown(ctx, "Erithacus rubecula") == "Rougegorge familier"
    assert shown(ctx, "Vulpes vulpes") == "Renard roux"  # a UK list species too
    # a species with no French name keeps its English one, or its scientific one
    assert shown(ctx, "Phylloscopus collybita") == "Chiffchaff"
    assert shown(ctx, "Carabus auratus") == "Carabus auratus"
    # lists and statistics read the same names
    (sighting,) = ctx.sightings.page(SightingFilter())
    assert sighting.common_name == "Rougegorge familier"
    assert [r.common_name for r in ctx.stats.life_list()] == ["Rougegorge familier"]
    # and back to English
    ctx.catalogue.set_names_language(None)
    assert shown(ctx, "Erithacus rubecula") == "Robin"
    assert shown(ctx, "Vulpes vulpes") == "Red Fox"
    assert ctx.sightings.page(SightingFilter())[0].common_name == "Robin"


def test_a_species_with_only_a_local_name_loses_it_with_english_again(ctx):
    nameless = {**BEETLE, "lp": {"fr": "Carabe doré"}}
    install(ctx, records=[nameless])
    ctx.catalogue.set_region("fr")
    ctx.catalogue.set_names_language("fr")
    assert shown(ctx, "Carabus auratus") == "Carabe doré"
    ctx.catalogue.set_names_language(None)
    assert shown(ctx, "Carabus auratus") == "Carabus auratus"  # not stuck in French


def test_each_region_remembers_its_own_choice(ctx):
    install(ctx)
    install(ctx, "be", "Belgium", BELGIUM)
    ctx.catalogue.set_region("be")
    ctx.catalogue.set_names_language("nl")
    assert shown(ctx, "Erithacus rubecula") == "Roodborst"
    ctx.catalogue.set_region("fr")  # France still shows English
    assert ctx.catalogue.names_language() is None
    assert shown(ctx, "Erithacus rubecula") == "Robin"
    ctx.catalogue.set_region("uk")  # the UK always shows the UK list's names
    assert shown(ctx, "Erithacus rubecula") == "Robin"
    ctx.catalogue.set_region("be")
    assert ctx.catalogue.names_language() == "nl"
    assert shown(ctx, "Vulpes vulpes") == "Vos"
    assert ctx.catalogue.local_name_counts("be") == {"fr": 1, "nl": 2, "de": 1}


def test_updating_a_pack_keeps_the_choice_and_takes_its_new_names(ctx):
    in_french(ctx)
    renamed = [{**FRANCE[0], "lp": {"fr": "Rouge-gorge"}}, *FRANCE[1:]]
    install(ctx, records=renamed, version="newer")
    assert ctx.catalogue.names_language() == "fr"
    assert shown(ctx, "Erithacus rubecula") == "Rouge-gorge"
    assert ctx.catalogue.local_name_counts("fr") == {"fr": 4}  # replaced, not added


def test_the_other_name_is_english_or_the_regions_language(ctx):
    install(ctx)
    install(ctx, "be", "Belgium", BELGIUM)
    robin = taxon_id(ctx, "Erithacus rubecula")
    ctx.catalogue.set_region("fr")
    assert ctx.catalogue.other_name(robin) == "Rougegorge familier"  # English shown
    ctx.catalogue.set_names_language("fr")
    assert ctx.catalogue.other_name(robin) == "Robin"  # French shown
    chiffchaff = taxon_id(ctx, "Phylloscopus collybita")
    assert ctx.catalogue.other_name(chiffchaff) is None  # no French name
    (match,) = ctx.catalogue.search("rougegorge")
    assert match.other_name == "Robin"
    # Belgium in English: its first language with a name (French, then Dutch...)
    ctx.catalogue.set_region("be")
    assert ctx.catalogue.other_name(robin) == "Rougegorge familier"
    assert ctx.catalogue.other_name(taxon_id(ctx, "Vulpes vulpes")) == "Vos"
    # the UK has only English names
    ctx.catalogue.set_region("uk")
    assert ctx.catalogue.other_name(robin) is None


def test_your_own_species_keeps_its_name_after_a_pack_names_it(ctx):
    own = ctx.catalogue.add_species("Carabus auratus", "Golden ground beetle")
    install(ctx, records=[{**BEETLE, "lp": {"fr": "Carabe doré"}}])  # linked to yours
    ctx.catalogue.set_region("fr")
    ctx.catalogue.set_names_language("fr")
    assert ctx.catalogue.get(own.id).common_name == "Carabe doré"
    ctx.catalogue.set_names_language(None)
    assert ctx.catalogue.get(own.id).common_name == "Golden ground beetle"


def test_a_merged_species_takes_its_local_names_with_it(ctx):
    """link_renamed (docs/23 addendum): a pack's Sylvia curruca is the UK's Curruca curruca."""
    uk_extra = {
        "k": "UKW1",
        "r": "species",
        "s": "Curruca curruca",
        "c": "Lesser Whitethroat",
        "l": [*_BIRD, "Sylviidae"],
    }
    with ctx.db.transaction() as conn:
        taxa_repo.install_catalogue(conn, [*MINI_CATALOGUE, uk_extra])
    copy = {
        "k": "gbif:1",
        "r": "species",
        "s": "Sylvia curruca",
        "c": "Lesser Whitethroat",
        "sy": ["Curruca curruca curruca"],
        "lp": {"fr": "Fauvette babillarde"},
        "l": [*_BIRD, "Sylviidae"],
    }
    install(ctx, records=[copy])
    ctx.catalogue.set_region("fr")
    ctx.catalogue.set_names_language("fr")
    assert shown(ctx, "Curruca curruca") == "Fauvette babillarde"


def test_names_sort_without_accents_or_capitals(ctx):
    in_french(ctx)
    for name in ("Sturnus vulgaris", "Erithacus rubecula", "Vulpes vulpes", "Carabus auratus"):
        ctx.sightings.save(SightingDraft(taxon_id(ctx, name), TODAY))
    by_name = [s.display_name for s in ctx.sightings.page(SightingFilter(), "species", False)]
    expected = ["Carabus auratus", "Étourneau sansonnet", "Renard roux", "Rougegorge familier"]
    assert by_name == expected  # not Étourneau after Rougegorge
    assert [r.common_name or r.scientific_name for r in ctx.stats.life_list()] == expected
    reverse = ctx.sightings.page(SightingFilter(), "species", True)
    assert [s.display_name for s in reverse] == expected[::-1]


def test_a_library_from_before_1_13_upgrades(paths):
    """Upgrading a version 9 library: its packs have no local names until updated."""
    conn = sqlite3.connect(paths.database)
    try:
        migrate(conn, migrations=available_migrations()[:9])
        conn.execute(
            "INSERT INTO species_pack (region, name, source, version, taxa) "
            "VALUES ('fr', 'France', 'gbif', 'packs-2026-12', 3)"
        )
        conn.commit()
        migrate(conn)
        assert not taxa_repo.has_local_names(conn, "fr")
        assert taxa_repo.names_language(conn, "fr") is None
        assert conn.execute("SELECT COUNT(*) FROM taxon_local").fetchone()[0] == 0
    finally:
        conn.close()
