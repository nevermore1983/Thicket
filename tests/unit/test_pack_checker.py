"""The species pack checker's shrink check (scripts/check_species_packs.py, docs/29 step 1)
and its check of the names to show (docs/31), on made-up lists: no packs or internet needed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from build_species_packs import CREDITS
from check_species_packs import _shown_names, credit_problems, shrunk


def pack(region: str, species: int) -> dict:
    return {"region": region, "file": f"{region}.jsonl.gz", "species": species}


def test_a_pack_with_far_fewer_species_than_its_published_one_is_a_problem():
    published = [pack("cn", 59_592), pack("fr", 61_500), pack("bh", 488)]
    built = [pack("cn", 1_000), pack("fr", 55_000), pack("bh", 470), pack("fj", 7_699)]
    # China cut to 1,000 is caught; France's 89% is fine; a new region (Fiji) isn't compared
    assert shrunk(built, published) == [
        "cn.jsonl.gz: 1,000 species, but the published pack has 59,592"
    ]


def test_growing_or_holding_steady_is_fine():
    published = [pack("ke", 30_000)]
    assert shrunk([pack("ke", 24_000)], published) == []  # exactly 80%
    assert shrunk([pack("ke", 31_000)], published) == []
    assert shrunk([pack("ke", 23_999)], published) != []


def test_names_to_show_must_be_in_the_regions_languages():
    belgium = pack("be", 2)
    records = [{"lp": {"nl": "Roodborst", "fr": "Rougegorge familier"}}, {"c": "Wren"}]
    assert _shown_names(belgium, records, stored=2) == []
    records[1]["lp"] = {"es": "Chochín común", "de": " "}  # not Belgium's; empty
    assert _shown_names(belgium, records, stored=4) == [
        "be.jsonl.gz: names to show in es, not its languages",
        "be.jsonl.gz: an empty name to show",
    ]


def test_names_thicket_didnt_keep_are_a_problem():
    records = [{"lp": {"fr": "Rougegorge familier"}}]
    assert _shown_names(pack("fr", 1), records, stored=0) == [
        "fr.jsonl.gz: Thicket kept none of its names to show"
    ]
    assert _shown_names(pack("uk", 1), [{"c": "Robin"}], stored=0) == []  # none to keep


def test_the_pack_lists_credits_must_be_ones_thicket_shows_gbifs_first():
    (gbif,) = CREDITS
    assert credit_problems({"credits": [gbif]}) == []
    assert credit_problems({"credits": [gbif, "Catalogue of Life, CC BY 4.0"]}) == []
    for wrong in (
        None,  # no credits: Thicket would credit GBIF alone
        [],
        ["Catalogue of Life, CC BY 4.0", gbif],  # GBIF's not first
        [gbif, "<b>Catalogue of Life</b>"],  # markup: Thicket leaves all of them out
        [gbif, "x" * 201],  # too long
        gbif,  # not a list
        ["GBIF.org and the GBIF Backbone Taxonomy, CC BY 4.0"],  # as before docs/39
    ):
        assert credit_problems({"credits": wrong}) != [], wrong
    # Packs with names from newer sources (docs/36) credit them as well as GBIF
    newer = {"extra_names_sha256": "0" * 64}
    assert credit_problems(newer | {"credits": [gbif, "Wikidata, CC0"]}) == []
    assert credit_problems(newer | {"credits": [gbif]}) != []
