"""The species pack checker's shrink check (scripts/check_species_packs.py, docs/29 step 1),
on made-up lists: no packs or internet needed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from check_species_packs import shrunk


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
