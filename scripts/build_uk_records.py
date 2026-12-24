"""Build the UK's "most recorded" numbers for the To look for list (docs/38).

A region you download already says how many GBIF records each species has there. The UK
list, from the UK Species Inventory (UKSI), doesn't: this makes a small file of numbers for
its most recorded species.

Input:  GBIF's species counts download (the zip the packs are built from), which counts the
        UK too; and GBIF's Backbone (backbone.zip), for species' older scientific names
Output: src/wildlife/resources/species/uk_records.json.gz

Run:    uv run python scripts/build_uk_records.py COUNTS.zip BACKBONE.zip [--out FILE]

**Only records with an open licence are counted** (CC0 or CC BY). Nearly half of the UK's
records on GBIF are "non-commercial" (CC BY-NC), which doesn't fit a program anyone may use
for anything (the GPL). So the download, which counts every record, only says which species to
ask about. GBIF's search then gives each one's openly licensed records, and those are the
numbers in the file. A species can't have more open records than records, so main() can check
that nothing was missed: see `enough`.

The file: {"source", "licence", "retrieved", "groups": {group: {UKSI key: records}}}, with the
most recorded first. Only species with an English name are in it.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_species_packs import COUNTED, _rows, download_rows  # noqa: E402

SPECIES = ROOT / "src" / "wildlife" / "resources" / "species"
OUT = SPECIES / "uk_records.json.gz"
KEEP = 150  # species in each group: the list shows 100, and some may be ones you've hidden
ASK = 100  # species in one question to GBIF
SEARCH = "https://api.gbif.org/v1/occurrence/search"
OPEN_LICENCES = ("CC0_1_0", "CC_BY_4_0")
SOURCE = "GBIF.org ({date}) UK occurrence records published under CC0 or CC BY 4.0"
KINGDOMS = ("Animalia", "Plantae", "Fungi")
FISH = {
    "Actinopterygii",
    "Actinopteri",
    "Chondrichthyes",
    "Elasmobranchii",
    "Holocephali",
    "Cephalaspidomorphi",
    "Petromyzonti",
    "Myxini",
    "Pisces",
}
# GBIF gives reptiles' orders as classes; the UK list has the class Reptilia
REPTILES_AMPHIBIANS = {
    "Reptilia",
    "Amphibia",
    "Squamata",
    "Testudines",
    "Crocodylia",
    "Rhynchocephalia",
}
# People and farm animals and pets. (Their wild relatives, such as Wild Boar, are other species.)
NOT_WILDLIFE = {
    "Homo sapiens",
    "Bos taurus",
    "Canis familiaris",
    "Capra hircus",
    "Equus asinus",
    "Equus caballus",
    "Equus ferus",
    "Felis catus",
    "Ovis aries",
    "Sus domesticus",
}
GONE = {"Canis lupus"}  # the Wolf: its UK records are old bones and captive animals
# GBIF's name -> the UK list's, checked by hand: species the two divide differently, or name
# too differently for the rules in `match`.
BY_HAND = {
    "Beta maritima": "Beta vulgaris",  # Sea Beet
    "Cerastium holosteoides": "Cerastium fontanum",  # Common Mouse-ear
    "Cottus gobio": "Cottus perifretum",  # Bullhead: Britain's fish got its own name in 2005
    # GBIF counts both spotted-orchids as one species. Most are the Common.
    "Dactylorhiza maculata": "Dactylorhiza fuchsii",
    "Ficaria ambigua": "Ficaria verna",  # Lesser Celandine
    "Gemmabryum dichotomum": "Bryum dichotomum",
    "Propylaea quatuordecimpunctata": "Propylea quattuordecimpunctata",  # 14-spot Ladybird
    "Salix atrocinerea": "Salix cinerea",  # Common Sallow
    "Thymus praecox": "Thymus drucei",  # Wild Thyme
    "Veronica sublobata": "Veronica hederifolia",  # Ivy-leaved Speedwell
    "Argentina anserina": "Potentilla anserina",  # Silverweed
    "Eulithis pyraliata": "Gandaritis pyraliata",  # Barred Straw
}


def group_of(lineage: list[str | None]) -> str | None:
    """The list a species goes in, from [kingdom, phylum, class, order, family], or None for
    the few that Thicket files under "Other". As Thicket's own groups (category_rule), except
    that fish have a list to themselves."""
    kingdom, phylum, class_, order, _ = lineage
    if order == "Lepidoptera":
        return "butterfly_moth"
    if order == "Odonata":
        return "dragonfly"
    if class_ in FISH:
        return "fish"
    if class_ in ("Aves", "Mammalia"):
        return {"Aves": "bird", "Mammalia": "mammal"}[class_]
    if class_ in REPTILES_AMPHIBIANS:
        return "reptile_amphibian"
    if phylum == "Chordata":
        return None
    return {"Animalia": "invertebrate", "Plantae": "plant", "Fungi": "fungus"}.get(kingdom)


def plain(name: str) -> str:
    """A name without its subgenus: "Cepaea (Cepaea) nemoralis" is GBIF's "Cepaea nemoralis"."""
    return re.sub(r" \([^)]*\)", "", name)


def spelling(name: str) -> str:
    """A name with the differences between lists ironed out: the ending, which follows the
    genus's gender (tristellus, tristella), and doubled letters (sibillatrix, sibilatrix)."""
    genus, _, species = plain(name).partition(" ")
    species = re.sub(r"(.)\1", r"\1", species.replace("-", ""))
    return f"{genus} {re.sub(r'(us|um|is|a|e|os|on|er|i)$', '', species)}"


def only(found: Iterable[str]) -> str | None:
    """The one key found, or None if there are none or several: a guess could be wrong."""
    found = set(found)
    return found.pop() if len(found) == 1 else None


def match(
    uk: dict[str, dict], gbif: dict[int, tuple[str, str]], older: dict[int, set[str]]
) -> dict[int, str]:
    """GBIF key -> UK list key. `uk`: the UK list's species; `gbif`: key -> (kingdom, name);
    `older`: GBIF's older names for each. Tried in turn: the same name; a name the UK list has
    as an older one; one of GBIF's older names; then small differences in how it's written."""
    current: dict[tuple[str, str], set[str]] = defaultdict(set)
    synonyms: dict[tuple[str, str], set[str]] = defaultdict(set)
    spelt: dict[tuple[str, str], set[str]] = defaultdict(set)
    for key, species in uk.items():
        kingdom = species["l"][0]
        current[kingdom, plain(species["s"])].add(key)
        spelt[kingdom, spelling(species["s"])].add(key)
        for name in species.get("sy", ()):
            synonyms[kingdom, plain(name)].add(key)

    def named(found: set[str]) -> set[str]:  # two UK species share a name: the one people know
        return {k for k in found if uk[k].get("c")} if len(found) > 1 else found

    matched: dict[int, str] = {}
    for key, (kingdom, name) in gbif.items():
        name = BY_HAND.get(name, name)
        hit = (
            only(named(current[kingdom, name]))
            or only(named(synonyms[kingdom, name]))
            or only({k for n in older.get(key, ()) for k in current[kingdom, n]})
        )
        if hit:
            matched[key] = hit
    taken = set(matched.values())
    for key, (kingdom, name) in gbif.items():
        if key not in matched and (hit := only(spelt[kingdom, spelling(name)] - taken)):
            matched[key] = hit
    return matched


def open_records(keys: list[int]) -> dict[int, int]:
    """How many openly licensed UK records GBIF has of each species, asked in one go."""
    query = [
        ("country", "GB"),
        ("occurrenceStatus", "PRESENT"),
        *(("basisOfRecord", kind) for kind in COUNTED),
        *(("license", licence) for licence in OPEN_LICENCES),
        *(("taxonKey", key) for key in keys),
        ("facet", "speciesKey"),
        ("facetLimit", len(keys) + 50),
        ("limit", 0),
    ]
    request = urllib.request.Request(
        f"{SEARCH}?{urllib.parse.urlencode(query)}",
        headers={"User-Agent": "species-list-builder/1.0"},
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                answer = json.loads(response.read())
            break
        except OSError:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    [facet] = answer["facets"]
    counts = {int(c["name"]): c["count"] for c in facet["counts"]}
    return {key: counts.get(key, 0) for key in keys}


def most_recorded(
    totals: dict[str, int],
    gbif_keys: dict[str, list[int]],
    ask: Callable[[list[int]], dict[int, int]],
    keep: int = KEEP,
) -> dict[str, int]:
    """A group's `keep` species with the most open records. `totals`: UK key -> all its
    records. Species are asked about from the most recorded down, until none that's left
    could get in: not even if all its records were open."""
    waiting = sorted(totals, key=lambda key: (-totals[key], key))
    found: dict[str, int] = {}

    def enough() -> bool:
        best = sorted(found.values(), reverse=True)
        return not waiting or (len(best) >= keep and best[keep - 1] >= totals[waiting[0]])

    while not enough():
        batch, keys = [], []
        while waiting and len(keys) < ASK:
            batch.append(waiting.pop(0))
            keys += gbif_keys[batch[-1]]
        counts = ask(keys)
        found |= {key: sum(counts[g] for g in gbif_keys[key]) for key in batch}
    order = sorted((k for k in found if found[k]), key=lambda key: (-found[key], key))
    return {key: found[key] for key in order[:keep]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("counts", type=Path)
    parser.add_argument("backbone", type=Path)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    with gzip.open(SPECIES / "uksi_taxa.jsonl.gz", "rt", encoding="utf-8") as f:
        records = (json.loads(line) for line in f)
        uk = {r["k"]: r for r in records if r["r"] == "species" and r["l"][0] in KINGDOMS}
    totals = {key: n for area, key, n in download_rows(args.counts) if area == "GB"}
    print(f"{len(totals):,} species in GBIF's UK records", flush=True)

    gbif: dict[int, tuple[str, str]] = {}
    older: dict[int, set[str]] = defaultdict(set)
    wanted = {str(key) for key in totals}
    with zipfile.ZipFile(args.backbone) as archive:
        for row in _rows(archive, "Taxon.tsv"):
            if row["taxonID"] in wanted:
                if row["kingdom"] in KINGDOMS:
                    gbif[int(row["taxonID"])] = (row["kingdom"], row["canonicalName"] or "")
            elif (
                row["acceptedNameUsageID"] in wanted
                and row["taxonRank"] == "species"
                and row["taxonomicStatus"] != "proparte synonym"  # shared with another species
            ):
                older[int(row["acceptedNameUsageID"])].add(row["canonicalName"] or "")
    matched = match(uk, gbif, older)
    print(f"{len(matched):,} of {len(gbif):,} animals, plants and fungi matched", flush=True)
    missed = sorted((-totals[k], gbif[k][1]) for k in gbif if k not in matched)
    print("  most recorded without a match:", "; ".join(f"{n} {-t:,}" for t, n in missed[:25]))

    of_species: dict[str, list[int]] = defaultdict(list)
    for gbif_key, key in matched.items():
        of_species[key].append(gbif_key)
    groups: dict[str, dict[str, int]] = defaultdict(dict)
    for key, gbif_keys in of_species.items():
        group = group_of(uk[key]["l"])
        if group and uk[key].get("c") and plain(uk[key]["s"]) not in NOT_WILDLIFE | GONE:
            groups[group][key] = sum(totals[g] for g in gbif_keys)

    result = {}
    for group, species in sorted(groups.items()):
        asked = 0

        def ask(keys: list[int]) -> dict[int, int]:
            nonlocal asked
            asked += len(keys)
            time.sleep(0.5)  # gently: it's a free public service
            return open_records(keys)

        result[group] = most_recorded(species, of_species, ask)
        top = ", ".join(uk[key]["c"] for key in list(result[group])[:5])
        print(f"{group}: {len(result[group])} kept, {asked:,} asked about: {top}", flush=True)

    today = datetime.now(UTC).date().isoformat()
    content = {
        "source": SOURCE.format(date=today),
        "licence": "CC BY 4.0",
        "retrieved": today,
        "groups": result,
    }
    data = gzip.compress(json.dumps(content, separators=(",", ":")).encode(), 9, mtime=0)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print(f"{args.out.name}: {sum(map(len, result.values())):,} species, {len(data) / 1000:.0f} KB")


if __name__ == "__main__":
    main()
