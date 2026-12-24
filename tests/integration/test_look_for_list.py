"""The To look for list, from a data file (docs/38): the region's numbers, its names, and
your sightings. The species are the test list's; the numbers are made up."""

from datetime import date

import pytest

from helpers import MINI_CATALOGUE, TODAY, taxon_id
from wildlife.data.repositories import taxa as taxa_repo
from wildlife.domain.look_for import GROUPS, group_of
from wildlife.domain.models import Identification, SightingDraft
from wildlife.services import stats
from wildlife.services.species_catalogue import bundled_catalogue, read_records

ROBIN, GULL, FOX = "Erithacus rubecula", "Larus argentatus", "Vulpes vulpes"
WAGTAIL, YARRELLII = "Motacilla alba", "Motacilla alba yarrellii"
UK_NUMBERS = {"R1": 900, "W1": 500, "B1": 700, "M1": 50, "X1": 800, "L1": 40, "GONE": 9999}
_BIRD = ["Animalia", "Chordata", "Aves", "Passeriformes", "Muscicapidae"]
_FISH = ["Animalia", "Chordata", "Actinopterygii", "Perciformes", "Percidae"]
FRANCE = [
    {"k": "gbif:1", "r": "species", "s": ROBIN, "c": "European Robin", "l": _BIRD, "pr": 50}
    | {"lp": {"fr": "Rougegorge familier"}},
    {"k": "gbif:2", "r": "species", "s": "Luscinia fictiva", "c": "Made-up Bird", "l": _BIRD}
    | {"pr": 40},
    {"k": "gbif:3", "r": "species", "s": "Perca fictiva", "c": "Perch", "l": _FISH, "pr": 9}
    | {"lp": {"fr": "Perche"}},
    # No records: the only mammal, so there's nothing to compare it with
    {"k": "gbif:4", "r": "species", "s": "Mus nullus", "c": "Never Recorded"}
    | {"l": ["Animalia", "Chordata", "Mammalia", "Rodentia", "Muridae"]},
]


@pytest.fixture(autouse=True)
def uk_numbers(monkeypatch):
    monkeypatch.setattr(stats, "uk_records", lambda: UK_NUMBERS)


def add(ctx, name, day=TODAY, **details):
    draft = SightingDraft(taxon_id=taxon_id(ctx, name), observed_date=day, **details)
    return ctx.sightings.save(draft)


def lists(ctx):
    return [(s.name, s.place) for s in ctx.stats.look_for()]


def unseen(ctx, year=None):
    return [s.name for s in ctx.stats.look_for() if not s.seen(year)]


def line(ctx, name):
    return next(s for s in ctx.stats.look_for() if s.name == name)


def in_france(ctx, language=None):
    ctx.catalogue.install_pack(FRANCE, region="fr", name="France", version="test")
    ctx.catalogue.set_region("fr")
    if language:
        ctx.catalogue.set_names_language(language)


def test_an_empty_library_has_everything_to_look_for(ctx):
    """In the groups' order. The beetle has no English name, so it isn't there."""
    assert lists(ctx) == [
        ("Robin", 1),
        ("Herring Gull", 2),
        ("Pied Wagtail", 3),
        ("Red Fox", 1),
        ("Common Lizard", 1),
    ]
    assert unseen(ctx) == [name for name, _ in lists(ctx)]


def test_with_no_species_list_yet_there_is_nothing(ctx):
    with ctx.db.transaction() as conn:
        conn.execute("DELETE FROM taxon_key")
    assert ctx.stats.look_for() == []


def test_recording_a_species_takes_it_off_and_deleting_it_brings_it_back(ctx):
    saved = add(ctx, ROBIN)
    assert "Robin" not in unseen(ctx)
    ctx.sightings.delete([saved.sighting.id])
    assert "Robin" in unseen(ctx)


def test_a_subspecies_counts_as_its_species(ctx):
    add(ctx, YARRELLII)
    assert "Pied Wagtail" not in unseen(ctx)


def test_seen_is_the_life_lists_rule(ctx):
    add(ctx, ROBIN, identification=Identification.PROBABLE)
    add(ctx, FOX, is_not_wild=True)
    assert line(ctx, "Robin").doubt() == "not certain" and "Robin" in unseen(ctx)
    assert line(ctx, "Red Fox").doubt() == "not wild" and "Red Fox" in unseen(ctx)
    assert line(ctx, "Herring Gull").doubt() == ""
    # The setting that counts "probable" sightings on the life list counts them here
    ctx.settings.update(count_probable_ids=True)
    assert "Robin" not in unseen(ctx) and "Red Fox" in unseen(ctx)
    on_life_list = {row.taxon_id for row in ctx.stats.life_list()}
    assert on_life_list == {s.taxon_id for s in ctx.stats.look_for() if s.seen()}


def test_a_new_year_starts_the_years_list_again(ctx):
    add(ctx, ROBIN, date(2025, 12, 31))
    add(ctx, FOX, date(2026, 1, 1))
    assert "Robin" in unseen(ctx, 2026) and "Red Fox" not in unseen(ctx, 2026)
    assert "Red Fox" in unseen(ctx, 2027)
    assert line(ctx, "Robin").last_seen == date(2025, 12, 31)


def test_a_species_you_hide_is_left_out(ctx):
    with ctx.db.transaction() as conn:
        conn.execute("UPDATE taxon SET is_hidden = 1 WHERE scientific_name = ?", (ROBIN,))
    assert lists(ctx)[0] == ("Herring Gull", 1)


def test_another_region_has_its_own_numbers_and_seen_anywhere_counts(ctx):
    add(ctx, ROBIN)
    in_france(ctx)
    assert lists(ctx) == [("European Robin", 1), ("Made-up Bird", 2), ("Perch", 1)]
    assert unseen(ctx) == ["Made-up Bird", "Perch"]
    ctx.catalogue.set_region("uk")
    assert lists(ctx)[0] == ("Robin", 1) and "Perch" not in unseen(ctx)


def test_only_species_with_a_name_in_the_language_chosen(ctx):
    in_france(ctx, "fr")
    assert lists(ctx) == [("Rougegorge familier", 1), ("Perche", 1)]
    ctx.catalogue.set_names_language(None)
    assert len(lists(ctx)) == 3


def test_a_uk_species_under_another_name_in_the_region_counts_as_seen(ctx):
    """Seen in the UK as Speyeria aglaja; this pack has it as a second species."""
    other = FRANCE[1] | {"k": "gbif:9", "s": "Speyeria fictiva", "c": "Dark Green Fritillary"}
    other["l"] = ["Animalia", "Arthropoda", "Insecta", "Lepidoptera", "Nymphalidae"]
    other["lp"] = {"fr": "Grand Nacré"}
    ctx.catalogue.install_pack([*FRANCE, other], region="fr", name="France", version="test")
    ctx.catalogue.set_region("fr")
    ctx.catalogue.set_names_language("fr")
    assert "Grand Nacré" in unseen(ctx)
    add(ctx, "Speyeria aglaja")
    assert "Grand Nacré" not in unseen(ctx)


def test_another_species_of_that_name_in_another_region_is_not_the_one(ctx):
    """The UK's Herring Gull isn't France's (made-up) thrush of the same name."""
    thrush = FRANCE[1] | {"k": "gbif:8", "s": "Turdus fictivus", "c": "Herring Gull"}
    ctx.catalogue.install_pack([*FRANCE, thrush], region="fr", name="France", version="test")
    ctx.catalogue.set_region("fr")
    add(ctx, GULL)
    assert "Herring Gull" in unseen(ctx)


def test_the_search_groups_species_as_the_rules_do(ctx):
    """The groups are worked out twice: in Python, and in the search. They must agree."""
    lineages = [
        ["Animalia", "Arthropoda", "Insecta", "Lepidoptera", None],
        ["Animalia", "Arthropoda", "Insecta", "Odonata", None],
        ["Animalia", "Chordata", "Elasmobranchii", None, None],
        ["Animalia", "Chordata", "Aves", None, None],
        ["Animalia", "Chordata", "Mammalia", None, None],
        ["Animalia", "Chordata", "Squamata", None, None],
        ["Animalia", "Chordata", "Ascidiacea", None, None],
        ["Animalia", "Mollusca", None, None, None],
        ["Plantae", None, None, None, None],
        ["Fungi", None, None, None, None],
        ["Bacteria", None, None, None, None],
    ]
    pack = [
        {"k": f"gbif:{n}", "r": "species", "s": f"Aus b{n}", "c": f"Name {n}", "l": lin, "pr": 1}
        for n, lin in enumerate(lineages)
    ]
    ctx.catalogue.install_pack(pack, region="fr", name="France", version="test")
    ctx.catalogue.set_region("fr")
    found = {s.name: s.group for s in ctx.stats.look_for()}
    wanted = {f"Name {n}": group_of(lin) for n, lin in enumerate(lineages)}
    assert found == {name: group for name, group in wanted.items() if group}
    assert set(found.values()) == set(GROUPS)
    assert "Name 6" not in found and "Name 10" not in found  # a sea squirt and a microbe


# ---- the Redpoll -------------------------------------------------------------------------
_FINCH = ["Animalia", "Chordata", "Aves", "Passeriformes", "Fringillidae"]


def redpolls(rank):
    """The UK list's Redpoll as it was (a "subspecies") and as it is now, with the Lesser."""
    return [
        {"k": "RP", "r": rank, "s": "Acanthis flammea", "c": "Redpoll", "l": _FINCH},
        {"k": "LR", "p": "RP", "r": "subspecies", "s": "Acanthis flammea cabaret"}
        | {"c": "Lesser Redpoll", "l": _FINCH},
    ]


def install_uk(ctx, extra):
    with ctx.db.transaction() as conn:
        taxa_repo.install_catalogue(conn, MINI_CATALOGUE + extra)


def test_updating_the_uk_list_puts_the_redpoll_on_the_life_list(ctx):
    install_uk(ctx, redpolls("subspecies"))
    pack = {"k": "gbif:7", "r": "species", "s": "Acanthis flammea", "c": "Common Redpoll"}
    ctx.catalogue.install_pack(
        [pack | {"l": _FINCH, "pr": 80}], region="fr", name="France", version="test"
    )
    with ctx.db.connection() as conn:  # the pack added its own: the UK's wasn't a species
        ids = dict(
            conn.execute("SELECT rank, id FROM taxon WHERE scientific_name = 'Acanthis flammea'")
        )
    assert set(ids) == {"subspecies", "species"}
    for tid in ids.values():
        ctx.sightings.save(SightingDraft(taxon_id=tid, observed_date=TODAY))
    add(ctx, "Acanthis flammea cabaret")
    ctx.species_notes.set(ids["species"], "By the birches")

    install_uk(ctx, redpolls("species"))
    [redpoll] = [r for r in ctx.stats.life_list() if r.scientific_name == "Acanthis flammea"]
    assert (redpoll.taxon_id, redpoll.sightings) == (ids["subspecies"], 3)  # one, with them all
    assert redpoll.common_name == "Redpoll"
    assert ctx.species_notes.get(redpoll.taxon_id) == "By the birches"
    assert ctx.catalogue.get(ids["species"]) is None  # the pack's copy has gone
    ctx.catalogue.set_region("fr")
    assert lists(ctx) == [("Common Redpoll", 1)] and unseen(ctx) == []


def test_the_bundled_uk_list_has_the_redpoll_as_a_species():
    path, info = bundled_catalogue()
    records = {r["k"]: r for r in read_records(path)}
    assert records["NHMSYS0021933614"]["r"] == "species"
    assert info["species"] == sum(r["r"] == "species" for r in records.values())
    # No other species' name is filed as a subspecies
    assert not [r for r in records.values() if r["r"] == "subspecies" and r["s"].count(" ") < 2]


def test_every_uk_number_is_for_a_species_in_the_uk_list(monkeypatch):
    monkeypatch.undo()  # the real numbers
    species = {r["k"]: r for r in read_records(bundled_catalogue()[0]) if r["r"] == "species"}
    for key in stats.uk_records():
        assert species[key]["c"] and group_of(species[key]["l"]), key
