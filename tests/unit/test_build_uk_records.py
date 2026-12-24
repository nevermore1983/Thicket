"""The maker of the UK's "most recorded" numbers (scripts/build_uk_records.py; docs/38).

GBIF is never asked here: the species, their names and their records are made up.
"""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_uk_records as maker  # noqa: E402

ANIMAL = ["Animalia", "Chordata", "Aves", None, None]
PLANT = ["Plantae", None, None, None, None]


def uk(name, english=None, older=(), lineage=ANIMAL):
    return {"s": name, "c": english, "sy": list(older), "l": lineage}


def matched(uk_list, gbif_name, older=(), kingdom="Animalia"):
    """The UK species a GBIF species is matched to, or None."""
    return maker.match(uk_list, {1: (kingdom, gbif_name)}, {1: set(older)}).get(1)


@pytest.mark.parametrize(
    ("species", "gbif_name", "gbif_older"),
    [
        (uk("Erithacus rubecula"), "Erithacus rubecula", ()),
        (uk("Curruca curruca", older=["Sylvia curruca"]), "Sylvia curruca", ()),
        (uk("Curruca curruca"), "Sylvia curruca", ("Curruca curruca",)),
        (uk("Cepaea (Cepaea) nemoralis"), "Cepaea nemoralis", ()),
        (uk("Agriphila tristella"), "Agriphila tristellus", ()),  # the ending
        (uk("Phylloscopus sibilatrix"), "Phylloscopus sibillatrix", ()),  # a doubled letter
        (uk("Cottus perifretum"), "Cottus gobio", ()),  # by hand
    ],
)
def test_a_species_is_matched_however_its_name_is_written(species, gbif_name, gbif_older):
    assert matched({"A": species, "B": uk("Turdus merula")}, gbif_name, gbif_older) == "A"


def test_a_doubtful_match_is_left_out():
    # Two UK species fit equally well
    two = {
        "A": uk("Aus bus", "Red One", older=["Cus dus"]),
        "B": uk("Aus eus", "Blue One", older=["Cus dus"]),
    }
    assert matched(two, "Cus dus") is None
    # An animal and a plant can have the same scientific name
    assert matched({"A": uk("Oenanthe oenanthe", lineage=PLANT)}, "Oenanthe oenanthe") is None
    # The same species' word in another genus is another species
    assert matched({"A": uk("Eragrostis elongata")}, "Lolium elongatum") is None


def test_of_two_uk_species_with_one_name_the_one_with_an_english_name_is_matched():
    two = {"A": uk("Solanum nigrum"), "B": uk("Solanum nigrum", "Black Nightshade")}
    assert matched(two, "Solanum nigrum") == "B"


def test_a_spelling_match_never_takes_a_species_that_has_its_own():
    uk_list = {"A": uk("Aus tristella")}
    gbif = {1: ("Animalia", "Aus tristellus"), 2: ("Animalia", "Aus tristella")}
    assert maker.match(uk_list, gbif, {}) == {2: "A"}


def test_the_groups_are_thickets_own_except_for_fish():
    """Thicket's groups come from category_rule: migration 0004's, and 0007's for reptiles."""
    migrations = ROOT / "src/wildlife/data/migrations"
    sql = "".join(
        (migrations / name).read_text("utf-8")
        for name in ("0004_import_and_plants.sql", "0007_regions_and_species_packs.sql")
    )
    rules = {name: int(n) for n, name in re.findall(r"\((\d), '(\w+)'\)", sql)}
    category = {
        "bird": 1,
        "mammal": 2,
        "reptile_amphibian": 3,
        "fish": 3,
        "butterfly_moth": 4,
        "dragonfly": 5,
        "plant": 6,
        "invertebrate": 7,
        "fungus": 8,
        None: 9,
    }
    # Each rule's name, in a species' lineage
    places = {
        "Animalia": [["Animalia", "Mollusca", "Gastropoda", None, None]],
        "Plantae": [PLANT],
        "Fungi": [["Fungi", None, None, None, None]],
        "Chordata": [["Animalia", "Chordata", "Ascidiacea", None, None]],
        "Lepidoptera": [["Animalia", "Arthropoda", "Insecta", "Lepidoptera", None]],
        "Odonata": [["Animalia", "Arthropoda", "Insecta", "Odonata", None]],
    }
    assert len(rules) == 23
    for name, number in rules.items():
        for lineage in places.get(name, [["Animalia", "Chordata", name, None, None]]):
            assert category[maker.group_of(lineage)] == number, name
    # Reptiles and fish, which share a group in Thicket, are told apart
    assert maker.group_of(["Animalia", "Chordata", "Squamata", None, None]) == "reptile_amphibian"
    assert maker.group_of(["Animalia", "Chordata", "Elasmobranchii", None, None]) == "fish"
    assert maker.group_of(["Animalia", "Chordata", "Amphibia", None, None]) == "reptile_amphibian"


def test_the_most_open_records_win_and_no_species_that_could_win_is_missed(monkeypatch):
    monkeypatch.setattr(maker, "ASK", 2)  # ask about two species at a time
    totals = {"A": 1000, "B": 900, "C": 800, "D": 300, "E": 40}
    opened = {1: 10, 2: 200, 3: 5, 4: 290, 5: 40}  # A's and C's are nearly all non-commercial
    asked = []

    def ask(keys):
        asked.extend(keys)
        return {key: opened[key] for key in keys}

    keys = {"A": [1], "B": [2], "C": [3], "D": [4], "E": [5]}
    assert maker.most_recorded(totals, keys, ask, keep=2) == {"D": 290, "B": 200}
    assert asked == [1, 2, 3, 4]  # E has 40 records at most, so it couldn't get in


def test_a_species_gbif_divides_has_its_records_added_up():
    found = maker.most_recorded(
        {"A": 50, "B": 45}, {"A": [1, 2], "B": [3]}, lambda keys: {1: 20, 2: 25, 3: 44}, keep=5
    )
    assert found == {"A": 45, "B": 44}
