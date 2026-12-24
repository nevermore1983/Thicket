"""The To look for list: the most recorded species in your region, and which of them you've
seen (docs/38-species-to-look-for-plan.md). Here: its groups and its rules. The numbers
come from data/repositories/look_for.py."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

MOST = 100  # species on each group's list, at most
# ...and only those with at least this share of the group's most recorded species' records.
# A small group (the UK's dragonflies) would otherwise fill up with rare visitors.
LEAST = 0.005

GROUPS = {  # in the order shown
    "bird": "Birds",
    "mammal": "Mammals",
    "butterfly_moth": "Butterflies and moths",
    "dragonfly": "Dragonflies and damselflies",
    "reptile_amphibian": "Reptiles and amphibians",
    "plant": "Plants",
    "fungus": "Fungi and lichens",
    "invertebrate": "Insects and other invertebrates",
    "fish": "Fish",
}
FISH = (
    "Actinopterygii",
    "Actinopteri",
    "Chondrichthyes",
    "Elasmobranchii",
    "Holocephali",
    "Cephalaspidomorphi",
    "Petromyzonti",
    "Myxini",
    "Pisces",
)
# GBIF gives reptiles' orders as classes; the UK list has the class Reptilia
REPTILES_AMPHIBIANS = (
    "Reptilia",
    "Amphibia",
    "Squamata",
    "Testudines",
    "Crocodylia",
    "Rhynchocephalia",
)
LINEAGE = ("kingdom", "phylum", "class", "order", "family")
# (rank, its names, the group), tried in turn. As Thicket's own groups (category_rule),
# except that fish have a list to themselves, and what's filed under "Other" has none:
# elsewhere in the world, that's mostly microbes.
GROUP_RULES: tuple[tuple[str, tuple[str, ...], str | None], ...] = (
    ("order", ("Lepidoptera",), "butterfly_moth"),
    ("order", ("Odonata",), "dragonfly"),
    ("class", FISH, "fish"),
    ("class", ("Aves",), "bird"),
    ("class", ("Mammalia",), "mammal"),
    ("class", REPTILES_AMPHIBIANS, "reptile_amphibian"),
    ("phylum", ("Chordata",), None),
    ("kingdom", ("Animalia",), "invertebrate"),
    ("kingdom", ("Plantae",), "plant"),
    ("kingdom", ("Fungi",), "fungus"),
)
# People and farm animals and pets. (Their wild relatives, such as Wild Boar, are other species.)
NOT_WILDLIFE = frozenset(
    {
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
)


def group_of(lineage: list[str | None]) -> str | None:
    """The list a species goes in, from [kingdom, phylum, class, order, family], or None."""
    ranks = dict(zip(LINEAGE, lineage, strict=False))
    return next((group for rank, names, group in GROUP_RULES if ranks.get(rank) in names), None)


def plain(name: str) -> str:
    """A name without its subgenus: "Cepaea (Cepaea) nemoralis" is GBIF's "Cepaea nemoralis"."""
    return re.sub(r" \([^)]*\)", "", name)


@dataclass(frozen=True, slots=True)
class Candidate:
    """A species recorded in the region, with a name in the language shown."""

    taxon_id: int
    name: str
    english: str | None
    scientific_name: str
    category_id: int
    group: str
    records: int


@dataclass(frozen=True, slots=True)
class Recorded:
    """A species you have sightings of."""

    taxon_id: int
    name: str | None
    english: str | None
    scientific_name: str
    group: str | None  # None: not a species of this region
    last_seen: date | None  # by the life list's rule; None: only sightings it doesn't count
    unsure: date | None = None  # the last sighting you weren't certain of
    captive: date | None = None  # the last that wasn't wild


@dataclass(frozen=True, slots=True)
class LookForSpecies:
    taxon_id: int
    name: str
    scientific_name: str
    category_id: int
    group: str
    place: int  # 1: the most recorded in its group
    last_seen: date | None  # None: not on your life list
    unsure: date | None = None  # as in Recorded
    captive: date | None = None

    def seen(self, year: int | None = None) -> bool:
        """Whether you've seen it: ever, or in a year."""
        return self.last_seen is not None and (year is None or self.last_seen.year == year)

    def doubt(self, year: int | None = None) -> str:
        """Why a sighting (ever, or in a year) doesn't count: "not certain", "not wild", or
        "" if there's none, or one that does count."""
        if self.seen(year):
            return ""
        for day, why in ((self.unsure, "not certain"), (self.captive, "not wild")):
            if day is not None and (year is None or day.year == year):
                return why
        return ""


def most_recorded(species: Iterable[Candidate]) -> list[Candidate]:
    """Each group's list. `species` come most recorded first. One line for each name: the
    most recorded species that has it (Brazil has five "Orb Weavers")."""
    lists: dict[str, list[Candidate]] = defaultdict(list)
    names: set[tuple[str, str]] = set()
    for s in species:
        chosen, name = lists[s.group], (s.group, s.name.casefold())
        if plain(s.scientific_name) in NOT_WILDLIFE or name in names or len(chosen) == MOST:
            continue
        if chosen and s.records < chosen[0].records * LEAST:
            continue
        names.add(name)
        chosen.append(s)
    return [s for group in GROUPS for s in lists[group]]


def look_for(species: Iterable[Candidate], recorded: Iterable[Recorded]) -> list[LookForSpecies]:
    """The lists, with when you last saw each species. You've seen one if you've seen:
    - the species;
    - another of the region's with the same name in the same group, as they share a line;
    - or one with the same English name in the same genus. Some species have two scientific
      names: France's Large Skipper is Ochlodes venata, the UK's Ochlodes sylvanus. (The
      name alone isn't enough: Brazil's Common Blue is another butterfly.)"""
    yours: dict[tuple, list[Recorded]] = defaultdict(list)
    for r in recorded:
        yours["id", r.taxon_id].append(r)
        if r.name:
            yours["name", r.group, r.name.casefold()].append(r)
        if r.english:
            yours["genus", _genus(r.scientific_name), r.english.casefold()].append(r)
    places: dict[str, int] = defaultdict(int)
    found = []
    for s in most_recorded(species):
        places[s.group] += 1
        same = [*yours["id", s.taxon_id], *yours["name", s.group, s.name.casefold()]]
        if s.english:
            same += yours["genus", _genus(s.scientific_name), s.english.casefold()]
        found.append(
            LookForSpecies(
                s.taxon_id,
                s.name,
                s.scientific_name,
                s.category_id,
                s.group,
                places[s.group],
                *(_latest(same, which) for which in ("last_seen", "unsure", "captive")),
            )
        )
    return found


def _latest(sightings: list[Recorded], which: str) -> date | None:
    return max((day for r in sightings if (day := getattr(r, which))), default=None)


def _genus(scientific_name: str) -> str:
    return scientific_name.partition(" ")[0].casefold()
