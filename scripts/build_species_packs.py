"""Build species packs from GBIF: one per European country, US state, Canadian province or
territory, Australian state or territory, and country or territory of Latin America, the
Caribbean, Africa, the Middle East, Asia and the Pacific, one for Antarctica, one for Heard
Island and one for New Zealand (docs/16-regions-plan.md, docs/23-europe-packs-plan.md,
docs/24-canada-australia-nz-plan.md, docs/25-latin-america-caribbean-plan.md,
docs/26-africa-plan.md, docs/28-asia-plan.md, docs/29-pacific-antarctica-plan.md).

    uv run python scripts/build_species_packs.py --backbone local_data/gbif/backbone.zip
    uv run python scripts/build_species_packs.py --backbone ... --regions fr,es,ie,us-oh

For each region:
1. One GBIF SQL download counts every species recorded there (a US state, Canadian
   province or Australian state by GADM's boundaries, a country by GBIF's country code) with its number of records; species
   with fewer than --min-records (5) are left out (mostly misidentifications and garden
   escapes). Zoo animals, garden plants (living specimens) and fossils don't count.
2. Names, authors and family tree come from the GBIF Backbone Taxonomy file (read once,
   only the species needed are kept). The English name is chosen by choose_names():
   for the US and Canada as North American birders and naturalists use them; for
   Europe the UK list's name first (Thicket is in British English), then names used in
   Britain or Ireland; for Australia and New Zealand, IOC bird names and their own; for
   Latin America, the Caribbean, Africa, the Middle East, Asia, the Pacific and
   Antarctica, IOC bird names spelt the British way.
   Packs also carry names in the region's other languages ("ln"), for search: French in
   Europe, Québec and New Brunswick, Māori in New Zealand, Spanish and Portuguese in
   Latin America, Arabic, Swahili, Afrikaans and more in Africa, Chinese, Japanese,
   Hebrew, Malay and more in Asia and the Middle East, Fijian, Samoan, Tahitian and more
   in the Pacific... Each language's one name to show, if you choose it, is in "lp"
   (docs/31-local-names-plan.md). With --extra-names, names from newer sources fill the
   gaps, and birds take the IOC list's current names (docs/36-more-local-names-plan.md):
   the file scripts/build_extra_names.py makes, pinned by its SHA-256 in the packs run.
Output (in --out, default build/packs): fr.jsonl.gz, us-ca.jsonl.gz ... in the same
record format as the UK list (so Thicket installs them with the same code), and lists
of them with each pack's species count, size and SHA-256, which Thicket checks before
installing: manifest-3.json (every pack), manifest-2.json (those Thicket 1.6.0 knows)
and manifest.json (the US states only, for older versions): see write_manifests().
"""

from __future__ import annotations

import argparse
import base64
import csv
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wildlife.data.repositories.taxa import binomial_of, same_species_word  # noqa: E402
from wildlife.domain.names import TRADITIONAL_CHINESE  # noqa: E402
from wildlife.domain.regions import (  # noqa: E402  (one list of regions, shared with the app)
    AFRICA,
    ANTARCTICA,
    ASIA,
    AU_STATE_CODES,
    AUSTRALIA,
    CANADA,
    EUROPE,
    LATIN_AMERICA,
    MIDDLE_EAST,
    NEW_ZEALAND,
    NZ,
    PACIFIC,
    POSTAL_CODES,
    PROVINCE_CODES,
    REGIONS,
    US,
)

DOWNLOADS = "https://github.com/nevermore1983/Thicket/releases/download"
API = "https://api.gbif.org/v1"
USER_AGENT = "Thicket species pack builder (https://github.com/nevermore1983/Thicket)"
COUNTED = (  # kinds of record that show a species lives there
    "HUMAN_OBSERVATION",
    "OBSERVATION",
    "MACHINE_OBSERVATION",
    "PRESERVED_SPECIMEN",
    "MATERIAL_SAMPLE",
    "OCCURRENCE",
)
# Every region's species are counted in one GBIF SQL download (docs/29 step 1). GBIF's
# search lists at most 1,000 species per answer since late Nov 2026, and longer lists
# aren't reliable across pages. The download counts records per area and species: a
# country, a US, Canadian or Australian state (its GADM id), and Russia west of 60°E
# ("RU-EU") apart from the rest of Russia ("RU"), so that each pack is a sum of areas.
SQL_AREA = (
    "CASE WHEN countrycode IN ('US', 'CA', 'AU') THEN level1gid "
    "WHEN countrycode = 'RU' AND decimallongitude >= 19 AND decimallongitude <= 60 "
    "THEN 'RU-EU' ELSE countrycode END"
)
# Two differences from GBIF's search API (found 4 Dec 2026, when a download came back
# empty): the table stores the status "present" as 'DETECTED', and its plain specieskey
# is from Catalogue of Life. The GBIF Backbone keys, which the names come from, are
# under gbif_classification.
SQL_SPECIES = "occurrence.gbif_classification.specieskey"
# Only records anyone may use for anything are counted: CC0 and CC BY, not CC BY-NC
# (docs/39). As GBIF's search writes the licences, and as its downloads' own records do: its
# guide doesn't say which the table has.
OPEN_LICENCES = ("CC0_1_0", "CC_BY_4_0")
OPEN_LICENCE_LINKS = (
    "http://creativecommons.org/publicdomain/zero/1.0/legalcode",
    "http://creativecommons.org/licenses/by/4.0/legalcode",
)
SQL_OPEN = "license IN (" + ", ".join(f"'{x}'" for x in (*OPEN_LICENCES, *OPEN_LICENCE_LINKS)) + ")"
COUNTS_SQL = (
    f"SELECT {SQL_AREA} AS area, {SQL_SPECIES} AS specieskey, COUNT(*) AS records "
    "FROM occurrence WHERE occurrencestatus = 'DETECTED' AND basisofrecord IN ("
    + ", ".join(f"'{b}'" for b in COUNTED)
    + f") AND {SQL_OPEN} AND {SQL_SPECIES} IS NOT NULL GROUP BY {SQL_AREA}, {SQL_SPECIES}"
)
DOWNLOAD_WAIT = 4 * 3600  # seconds to wait for GBIF to make the download, at most
DOWNLOAD_POLL = 60
# Species pages (one species each) answer in well under a second: a stalled one is
# retried after 30 s, not the 3 minutes a big search may need. They're asked 4 at a time,
# which is gentle on GBIF's public API and makes the ~24,000 a full run needs take about
# half as long (docs/26-africa-plan.md, step 3).
SPECIES_PAGE_TIMEOUT = 30
LOOKUPS_AT_ONCE = 4
FORMAT = 1  # manifest format; Thicket refuses a newer one
CITATION = (
    "Species and record counts: GBIF.org ({date}) GBIF Occurrence Download, "
    "https://doi.org/{doi} (records published under CC0 or CC BY 4.0). Names: GBIF Secretariat (2023), GBIF Backbone Taxonomy, "
    "checklist dataset, https://doi.org/10.15468/39omei, CC BY 4.0."
)
# Whose data the packs hold, as Thicket 1.17.0 and later show it in Settings, word for
# word: GBIF's, then the newer names' sources (docs/36, section 7). The citation above, and
# the website, give the details. Packs made before docs/39 counted every record, and have
# another credit: GBIF_CREDIT in taxa.py.
CREDITS = (
    "GBIF.org (records published under CC0 or CC BY 4.0) and the GBIF Backbone Taxonomy, CC BY 4.0",
)

# English names: which source to trust first. Birders in the US use the Clements
# Checklist (eBird's); in Europe, the IOC list is closer to British names. Then general
# and North American lists; then anything.
BIRD_SOURCES = ("The Clements Checklist", "IOC World Bird List", "Multilingual IOC World Bird List")
EUROPE_BIRD_SOURCES = (
    "IOC World Bird List",
    "Multilingual IOC World Bird List",
    "The Clements Checklist",
)
SOURCES = (
    "Catalogue of Life Checklist",
    "Database of Vascular Plants of Canada (VASCAN)",
    "Checklist of the Butterflies",
    "Mammal Species of the World",
    "GRIN Taxonomy",
    "The IUCN Red List of Threatened Species",
    "Global Register of Introduced and Invasive Species - United States",
    "Checklist of Vermont Species",
)
UNTRUSTED = ("Martha's Vineyard species checklist",)  # many combined names ("Herring/Iceland Gull")
BRACKETED = re.compile(r"\s*\([^()]*\)\s*$")  # a note at the end of a name: "(Domestic type)"
NAMED_CLASSES = {
    "Aves",
    "Mammalia",
    "Amphibia",
    "Squamata",
    "Testudines",
    "Crocodylia",
    "Actinopterygii",
    "Elasmobranchii",
}
HYBRID_CROSS = re.compile(r"^\S+ \S+ [x×] ")  # "Genus species x species"


# ---- English names ----------------------------------------------------------------------
@dataclass(frozen=True)
class Candidate:
    name: str
    source: str
    country: str = ""


# GBIF's lists named after a mammal family ("Bovidae", "Pteropodidae"...) give each species
# its English, French, German and Spanish names, in that order, then more English ones, and
# call them all English: "Buntbock", "Ecureuil de Smith" (docs/36, section 13). The one list
# of the kind that isn't a mammal one, "Alpheidae" (snapping shrimps), gives one or two
# English names a species.
FAMILY_LIST = re.compile(r"[A-Z][a-z]+idae")
OTHER_LANGUAGES = (2, 3, 4)  # a family list's 2nd, 3rd and 4th names for a species


def only_english(candidates: list[Candidate]) -> list[Candidate]:
    """One species' English name candidates, all of them, in the Backbone file's order,
    without the French, German and Spanish names GBIF's family lists give: a species' 2nd
    to 4th names there, unless another source gives the same name. The lists' English names
    stay: they agree with other sources' and so help choose the name to show (the Llama's).
    (Only once: on what it gave, the 5th name would be the 2nd.)"""
    elsewhere = {c.name.casefold() for c in candidates if not FAMILY_LIST.fullmatch(c.source)}
    place: Counter[str] = Counter()
    kept = []
    for c in candidates:
        if FAMILY_LIST.fullmatch(c.source):
            place[c.source] += 1
            if place[c.source] in OTHER_LANGUAGES and c.name.casefold() not in elsewhere:
                continue
        kept.append(c)
    return kept


@dataclass(frozen=True)
class NameStyle:
    """Which English names a region's people use."""

    bird_sources: tuple[str, ...]
    home: tuple[str, ...]  # countries whose names are preferred
    home_first: bool  # before the source order (Europe) or only to break ties (the US)
    # The UK list's name for a species it has: shown first for "all" (Europe), for
    # everything but birds (Australia and New Zealand: IOC names for birds, and British
    # names for the weeds and pests that came from Britain), or "none" (North America)
    uk_names: str = "none"
    british: bool = False  # "Grey", not "Gray"


US_NAMES = NameStyle(BIRD_SOURCES, ("US",), home_first=False)
EUROPE_NAMES = NameStyle(
    EUROPE_BIRD_SOURCES, ("GB", "IE"), home_first=True, uk_names="all", british=True
)
# Canadian birders use the same (eBird, AOS) names as the US
CANADA_NAMES = NameStyle(BIRD_SOURCES, ("CA", "US"), home_first=False)
# BirdLife Australia and Birds New Zealand follow the IOC list closely
AUSTRALIA_NAMES = NameStyle(
    EUROPE_BIRD_SOURCES, ("AU",), home_first=True, uk_names="not birds", british=True
)
NEW_ZEALAND_NAMES = NameStyle(
    EUROPE_BIRD_SOURCES, ("NZ", "AU"), home_first=True, uk_names="not birds", british=True
)
# Latin America and the Caribbean: the IOC list for birds, spelt the British way (docs/25;
# eBird's names stay searchable). British names only break ties: few species there have
# one, and the bird list comes first.
LATIN_AMERICA_NAMES = NameStyle(
    EUROPE_BIRD_SOURCES, ("GB",), home_first=False, uk_names="not birds", british=True
)
# Africa: the same (docs/26). Most African field guides use the IOC names, and South
# Africa's own (Roberts) names are very close to them.
AFRICA_NAMES = NameStyle(
    EUROPE_BIRD_SOURCES, ("GB",), home_first=False, uk_names="not birds", british=True
)
# The Middle East and Asia: the same again (docs/28). Asia's field guides mostly use the
# IOC names, and so do Israel's and the Gulf's bird lists in English.
ASIA_NAMES = NameStyle(
    EUROPE_BIRD_SOURCES, ("GB",), home_first=False, uk_names="not birds", british=True
)
# Where GBIF's Backbone keeps one species that the IOC list (and eBird, iNaturalist and the
# UK list) splits, the region's birds go under the species they belong to: Australia's
# Rainbow Lorikeet is Trichoglossus moluccanus, not GBIF's T. haematodus (the Coconut
# Lorikeet of New Guinea, its own species in the UK list). GBIF's key for that name, so
# the two never become one: {group: {GBIF's name: (key, the species' name, authority)}}
SPLITS = {
    group: {"Trichoglossus haematodus": (2479694, "Trichoglossus moluccanus", "(Gmelin, 1788)")}
    for group in (AUSTRALIA, NEW_ZEALAND)
}
# Names that people in the region use, by scientific name: where GBIF's name is the one
# for another bird, or older than the region's list (the AOS renamed the Gray Jay and
# McCown's Longspur in 2018 and 2020, and split the Mew Gull in 2021; Larus canus is the
# Common Gull of Europe and Asia).
NORTH_AMERICA = {
    "Perisoreus canadensis": "Canada Jay",
    "Rhynchophanes mccownii": "Thick-billed Longspur",
    "Larus canus": "Common Gull",
}
PREFERRED = {
    US: NORTH_AMERICA,
    CANADA: NORTH_AMERICA,
    AUSTRALIA: {
        "Trichoglossus moluccanus": "Rainbow Lorikeet",
        "Chenonetta jubata": "Australian Wood Duck",
    },
    NEW_ZEALAND: {"Trichoglossus moluccanus": "Rainbow Lorikeet"},
}


def as_known_there(
    key: int, taxon: dict, synonyms: list[str], group: str
) -> tuple[int, dict, list[str]]:
    """The species as the region's birders know it (SPLITS); else unchanged."""
    canonical = taxon.get("canonicalName") or taxon["scientificName"]
    split = SPLITS.get(group, {}).get(canonical)
    if split is None:
        return key, taxon, synonyms
    new_key, name, authority = split
    taxon = {
        **taxon,
        "canonicalName": name,
        "scientificName": f"{name} {authority}",
        "scientificNameAuthorship": authority,
    }
    return new_key, taxon, []  # GBIF's synonyms are the other species'


GRAY = re.compile(r"\b(G|g)ray\b(?!')")  # not "Gray's Beaked Whale", named after Mr Gray
MACRON = re.compile("[āēīōūĀĒĪŌŪ]")  # Māori: GBIF often files "Tūī", "Kererū" as English

STYLES = {
    EUROPE: EUROPE_NAMES,
    US: US_NAMES,
    CANADA: CANADA_NAMES,
    AUSTRALIA: AUSTRALIA_NAMES,
    NEW_ZEALAND: NEW_ZEALAND_NAMES,
    LATIN_AMERICA: LATIN_AMERICA_NAMES,
    AFRICA: AFRICA_NAMES,
    MIDDLE_EAST: ASIA_NAMES,
    ASIA: ASIA_NAMES,
    PACIFIC: ASIA_NAMES,  # the IOC names too (docs/29)
    ANTARCTICA: ASIA_NAMES,
}


# A capital I scanned as a small l ("Fiji Crested lguana", "Round lsland Day Gecko"): no
# English word starts with a small l and then one of these letters (docs/29 step 2)
MISREAD_I = re.compile(r"(?<!\w)l(?=[bcdfghjkmnpqrstvwxz])")
# A capital after an apostrophe ("Dryad'S Saddle", "Swan'S-Neck Leafy Moss"): only an S on
# its own, never "O'Shea's" (docs/39)
CAPITAL_S = re.compile(r"(?<=\w['’`])S(?!\w)")


def tidy(name: str) -> str | None:
    """A usable common name, or None: no lists or combinations ("House/Italian Sparrow",
    "Fox, Red Fox", "Northern Cardinal (Common)"), all-lowercase names capitalised, and a
    capital I that was scanned as a small l, or a capital S after an apostrophe, put right."""
    name = " ".join(name.split())
    if not name or any(ch in name for ch in "/(),;[]") or len(name) > 60:
        return None
    all_lowercase = name == name.lower()
    name = MISREAD_I.sub("I", name)
    if name != name.upper():
        name = CAPITAL_S.sub("s", name)
    if all_lowercase:
        name = " ".join(w[:1].upper() + w[1:] for w in name.split(" "))
    return name


def _rank(candidate: Candidate, is_bird: bool, style: NameStyle) -> tuple[int, int]:
    order = (*style.bird_sources, *SOURCES) if is_bird else (*SOURCES, *style.bird_sources)
    position = next((i for i, s in enumerate(order) if candidate.source.startswith(s)), len(order))
    if candidate.source.startswith(UNTRUSTED):
        position = len(order) + 1
    home = 0 if candidate.country in style.home else 1
    return (home, position) if style.home_first else (position, home)


def choose_names(
    candidates: list[Candidate],
    is_bird: bool,
    style: NameStyle = US_NAMES,
    uk_name: str | None = None,
) -> tuple[str | None, list[str]]:
    """(the common name to show, up to 3 other English names for search). `uk_name`, the
    UK list's name for the species, comes first when given (European packs)."""
    # How many sources give each name. When the most trusted source gives several, in no
    # particular order (the Catalogue of Life gives the Giant Panda six, "Bamboo Bear"
    # first), the one most sources agree on comes first (docs/28-asia-plan.md, step 2).
    agree: dict[str, set[str]] = {}
    for c in candidates:
        if name := tidy(c.name):
            agree.setdefault(name.lower(), set()).add(c.source)

    def votes(c: Candidate) -> int:
        return len(agree.get((tidy(c.name) or "").lower(), ()))

    ranked = sorted(candidates, key=lambda c: (*_rank(c, is_bird, style), -votes(c)))
    names: list[str] = [uk_name] if uk_name else []
    for c in ranked:
        name = tidy(c.name)
        if name and style.british:
            name = GRAY.sub(lambda m: m[1] + "rey", name)
        if name and name.lower() not in {n.lower() for n in names}:
            names.append(name)
    if not names:  # only bracketed ones: "Muscovy Duck (Domestic type)" -> "Muscovy Duck"
        for c in ranked:
            if name := tidy(BRACKETED.sub("", c.name)):
                return name, []
    others = names[1:4]
    # The name packs showed before agreement counted (the top source's first) stays
    # searchable, so the name you learned still finds the species
    before = next(
        (
            n
            for c in sorted(candidates, key=lambda c: _rank(c, is_bird, style))
            if (n := tidy(c.name))
        ),
        None,
    )
    if before and style.british:
        before = GRAY.sub(lambda m: m[1] + "rey", before)
    if before and before.lower() not in {n.lower() for n in names[:4]}:
        others = [before, *names[1:3]]
    return (names[0] if names else None), others


def local_names(
    by_language: dict[str, list[str]], languages: tuple[str, ...], english: set[str]
) -> list[str]:
    """Up to 3 names in each of a country's languages, for search: tidied ("Rougequeue
    noir", only the first letter capitalised), none repeated, none the same as an English
    one."""
    out: list[str] = []
    seen = {e.lower() for e in english}
    for language in languages:
        kept = 0
        for raw in by_language.get(language, ()):
            name = " ".join(raw.split())
            if not name or any(ch in name for ch in "/(),;[]") or len(name) > 60:
                continue
            if not showable(name):
                continue
            name = name[:1].upper() + name[1:]
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            out.append(name)
            kept += 1
            if kept == 3:
                break
    return out


# ---- the name shown in a region's own language (docs/31-local-names-plan.md) -------------
# Ties between names go to these first: each country's own list of its species' names
NATIONAL_LISTS = (
    "Dyntaxa",  # Sweden
    "The Swedish Red List",
    "Checklist Dutch Species Register",
    "Belgian Species List",
    "Taxon list of animals with German names",
    "Taxon list of vascular plants from Bavaria",
    "National checklist of all species occurring in Denmark",
    "Brazilian Flora 2020",
)
IOC_MULTILINGUAL = "Multilingual IOC World Bird List"
# Birds take the IOC list's name in each language first, as their English names do,
# except where it isn't the one people use: its Spanish names are Spain's ("Aura
# gallipavo"), so Latin America's birds take the name most sources agree on ("Zopilote
# aura"). Chosen in docs/31 step 1.
AGREED_FIRST = {LATIN_AMERICA: frozenset({"es"})}
# With newer names (--extra-names), birds take the IOC list's current names, except here,
# where the 2021 list's (the Backbone's) stay and the current list only fills gaps: its
# Portuguese names outside Portugal are now longer ones Brazil doesn't use ("Pardal" ->
# "Pardal-de-telhado"), and its traditional Chinese ones mostly Taiwan's, not Hong Kong's
# ("白胸翡翠" -> "蒼翡翠"). Chosen in docs/36: Brazil, Hong Kong and Macao in step 1; the
# other Portuguese-speaking regions, in Africa and Timor-Leste, after step 2 (section 12.8).
IOC_2021_KEPT = frozenset({"br", "hk", "mo", "ao", "mz", "gw", "cv", "st", "tl"})
# Languages not written in Latin letters: a "name" in Latin letters there is a
# transcription ("Da xióngmāo" as Chinese for the Giant Panda), left out
NOT_LATIN = frozenset(
    {
        *("zh", "ja", "ko", "ru", "uk", "be", "bg", "mk", "kk", "ky", "mn", "ar", "fa"),
        *("ur", "ps", "he", "yi", "el", "hi", "bn", "ta", "te", "ml", "kn", "mr", "gu"),
        *("pa", "ne", "si", "th", "lo", "km", "my", "ka", "hy", "am", "ti", "dv"),
    }
)
NO_SPACES = frozenset({"zh", "ja"})  # written without spaces: one is a mistake ("美 丽沙鳅")
# Written in Latin letters only, so a pack doesn't mix two alphabets: Serbian, as the IOC
# list and most of GBIF's and Catalogue of Life's names write it (docs/36 step 1)
LATIN_ONLY = frozenset({"sr"})
NORWEGIAN = ("no", "nb", "nn")  # GBIF's three codes for Norwegian: one choice, "no"
# Another name in brackets after a Chinese or Japanese one: Taiwan's give the mainland's
# (白頭翁〔白頭鵯〕), Japanese fish names an older one (ヒナハゼ（イチマツハゼ）)
CJK_NOTE = re.compile(r"\s*(〔[^〕]*〕|（[^）]*）)$")
# Capitals kept as written: these write every noun with one ("Großer Brachvogel")
CAPITALS_KEPT = frozenset({"de", "lb"})
# French bird names are CINFO's (through the IOC list), which capitalises a noun after
# an adjective: "Grand Cormoran", "Petit Pingouin". Their ordinary words are kept.
CINFO = "fr"


def tidy_local(name: str) -> str | None:
    """A local name as it can be shown: no lists ("pombo-doméstico / pombo-das-rochas")
    or notes in brackets, and a capital first letter ("rougegorge familier" ->
    "Rougegorge familier"). Chinese and Japanese names lose another name in brackets
    after them (CJK_NOTE): 白頭翁〔白頭鵯〕 -> 白頭翁. Unlike English names, no other
    changes: a small l before a consonant is a real word in Polish or Welsh."""
    name = CJK_NOTE.sub("", " ".join(name.split()))
    if not name or any(ch in name for ch in "/(),;[]（）〔〕") or len(name) > 60:
        return None
    if not showable(name):
        return None
    return name[:1].upper() + name[1:]


def showable(name: str) -> bool:
    """Whether every character in a name can be shown: not a private one some Chinese
    sources use for a rare character (橙翅噪鶥\ue00e, a box on screen), nor none at all."""
    return not any(unicodedata.category(ch) in ("Co", "Cn") for ch in name)


def _encodes(text: str, charset: str) -> bool:
    try:
        text.encode(charset)
    except UnicodeEncodeError:
        return False
    return True


def fits_script(name: str, language: str, region: str) -> bool:
    """Whether the name is written the way the region writes the language: without Latin
    letters for Chinese, Japanese, Russian..., in Latin letters for Serbian (LATIN_ONLY),
    and for Chinese, in simplified characters
    (China, Singapore, Malaysia) or traditional ones (Taiwan, Hong Kong, Macao). A
    traditional name fits Taiwan's character set (Big5); a simplified one has no character
    that only traditional Chinese uses (in Big5 but not the mainland's GB2312: 鴿, not 鸽).
    Names written the same in both (家麻雀) fit both."""
    if language in NOT_LATIN and any("LATIN" in unicodedata.name(ch, "") for ch in name):
        return False
    if language in NO_SPACES and " " in name:
        return False
    if language in LATIN_ONLY and any("CYRILLIC" in unicodedata.name(ch, "") for ch in name):
        return False
    if language == "zh":
        if region in TRADITIONAL_CHINESE:
            return _encodes(name, "big5")
        return not any(_encodes(ch, "big5") and not _encodes(ch, "gb2312") for ch in name)
    return True


def _trust(source: str) -> int:
    if source.startswith(NATIONAL_LISTS):
        return 0
    return 1 if source.startswith(IOC_MULTILINGUAL) else 2


def preferred_local(
    candidates: list[Candidate],
    language: str,
    region: str,
    is_bird: bool,
    ioc_first: bool = True,
) -> str | None:
    """The one name to show in this language: for birds the IOC list's (if ioc_first),
    else the name most sources agree on (capitals don't count), ties to a national list,
    then the IOC list, then the name listed most often ("Vairon", listed six times among
    eighteen local names for the Minnow). Of its spellings, the most common."""
    spellings: dict[str, Counter] = defaultdict(Counter)  # folded name -> spelling -> count
    sources: dict[str, set[str]] = defaultdict(set)
    mentions: Counter = Counter()
    first: dict[str, int] = {}
    for i, c in enumerate(candidates):
        name = tidy_local(c.name)
        if name is None or not fits_script(name, language, region):
            continue
        key = name.casefold()
        spellings[key][name] += 1
        sources[key].add(c.source)
        mentions[key] += 1
        first.setdefault(key, i)
    if not spellings:
        return None

    def rank(key: str) -> tuple:
        ioc = is_bird and ioc_first and any(s.startswith(IOC_MULTILINGUAL) for s in sources[key])
        return (
            not ioc,
            -len(sources[key]),
            min(map(_trust, sources[key])),
            -mentions[key],
            first[key],
        )

    return spellings[min(spellings, key=rank)].most_common(1)[0][0]


def _zones(words: list[str]) -> tuple[list[str], list[str]]:
    """A name's words after the first, split at the first short joining word ("de",
    "du", "van"...): its ordinary words ("Azul" in "Pinzón Azul de Gran Canaria"), and
    what follows, usually a place or a person ("Gran Canaria")."""
    for i, word in enumerate(words):
        if len(word) <= 3:
            return words[:i], words[i + 1 :]
    return words, []


@dataclass
class CaseVotes:
    """How a language's names write each word after the first (folded), as counts."""

    small: Counter = field(default_factory=Counter)  # ordinary words in small letters
    capital: Counter = field(default_factory=Counter)  # ... with a capital
    small_after: Counter = field(default_factory=Counter)  # after "de", "du"...
    capital_after: Counter = field(default_factory=Counter)
    starts: Counter = field(default_factory=Counter)  # first words: "Sapin pectiné"
    small_habit: bool = False  # ordinary words nearly always small (90%): Spanish, Dutch...


def case_votes(names_by_species) -> dict[str, CaseVotes]:
    """For each language, how its names write each word, from names with a capital first
    letter ("bernache du canada" says nothing). Ordinary words count only from names that
    write one of them small: "Gorrión casero" says "casero" is small, "Grote Canadese
    gans" that "Canadese" isn't, and "Mirlo Común" nothing, as it capitalises every word.
    Also which words start names: those are never a place or a person."""
    votes: dict[str, CaseVotes] = defaultdict(CaseVotes)
    for by_language in names_by_species:
        for language, candidates in by_language.items():
            v = votes["no" if language in NORWEGIAN else language]
            for c in candidates:
                words = c.name.split()
                if words:
                    v.starts[words[0].casefold()] += 1
                if not c.name[:1].isupper():
                    continue
                ordinary, after = _zones(words[1:])
                ordinary = [w for w in ordinary if len(w) > 3 and w[:1].isalpha()]
                if any(w[:1].islower() for w in ordinary):
                    for w in ordinary:
                        (v.small if w[:1].islower() else v.capital)[w.casefold()] += 1
                for w in after:
                    if w[:1].isalpha():
                        (v.small_after if w[:1].islower() else v.capital_after)[w.casefold()] += 1
    for v in votes.values():
        small, capital = v.small.total(), v.capital.total()
        v.small_habit = small > 0 and small >= 9 * capital
    return dict(votes)


def fix_capitals(
    name: str, language: str, votes: dict[str, CaseVotes], is_bird: bool = False
) -> str:
    """Capitals as the language's names mostly write them:
    - ordinary words small if most names write them so, or no name shows them and the
      language nearly always does: "Mirlo Común" (as the IOC list writes Spanish) ->
      "Mirlo común", but "Grote Canadese gans" stays;
    - places and people after "de", "du"... with a capital if names clearly write them
      so (twice as often, at least twice) and no name starts with them: "Bernache du
      canada" -> "Bernache du Canada", but "Buis de sapin" stays, as "Sapin pectiné"
      starts with it.
    Left as written: German nouns (CAPITALS_KEPT), French bird names' ordinary words
    (CINFO), names starting with an article ("La Grande Sauterelle verte") and words with
    a capital inside ("Saint-Martin", "IJsvogel")."""
    v = votes.get(language)
    first, *rest = name.split(" ")
    if v is None or language in CAPITALS_KEPT or len(first) <= 3:
        return name
    ordinary, after = _zones(rest)
    keep = is_bird and language == CINFO
    out = []
    for i, word in enumerate(rest):
        key = word.casefold()
        if any(ch.isupper() for ch in word[1:]):  # "Saint-Martin", "IJsvogel"
            pass
        elif i < len(ordinary) and word[:1].isupper() and not keep and _small(key, v):
            word = word[:1].lower() + word[1:]
        elif i >= len(rest) - len(after) and word[:1].islower() and _a_place(key, v):
            word = word[:1].upper() + word[1:]
        out.append(word)
    return " ".join([first, *out])


def _small(key: str, v: CaseVotes) -> bool:
    small, capital = v.small[key], v.capital[key]
    return small > capital or (small == capital and v.small_habit)


def _a_place(key: str, v: CaseVotes) -> bool:
    capital, small = v.capital_after[key], v.small_after[key]
    return capital >= 2 and capital > 2 * small and not v.starts[key]


def local_preferred(
    by_language: dict[str, list[Candidate]],
    languages: tuple[str, ...],
    region: str,
    is_bird: bool,
    older: dict[str, list[Candidate]] | None = None,
    agreed_first: frozenset[str] = frozenset(),
    votes: dict[str, CaseVotes] | None = None,
) -> dict[str, str]:
    """A pack's `lp` field: the name to show in each of the region's languages that has
    one (docs/31). Birds take the IOC list's name, except in `agreed_first` languages
    (AGREED_FIRST). A language with no name for the species takes one GBIF has under its
    older scientific names (`older`, its synonyms'): Wigeon's French name is under Anas
    penelope. Norwegian's three codes give one name, under "no"."""
    shown: dict[str, str] = {}
    for language in languages:
        code = "no" if language in NORWEGIAN else language
        if code in shown:
            continue
        group = NORWEGIAN if code == "no" else (language,)
        for names in (by_language, older or {}):
            candidates = [c for lang in group for c in names.get(lang, ())]
            ioc_first = code not in agreed_first
            if name := preferred_local(candidates, code, region, is_bird, ioc_first):
                shown[code] = fix_capitals(name, code, votes or {}, is_bird)
                break
    return shown


# ---- names from newer sources (scripts/build_extra_names.py, docs/36) -------------------
WIKIPEDIA = "Wikipedia"  # its titles: the last names to fall back on
IOC_COLUMNS_OF_ITS_OWN = ("zh-Hant", "pt-PT")  # its traditional Chinese, Portugal's Portuguese


@dataclass
class ExtraNames:
    """A species' names from sources newer than the Backbone, by language: the IOC list's
    current ones (also under "zh-Hant" and "pt-PT"), Catalogue of Life's and Wikidata's
    ("more"), and Wikipedia titles."""

    ioc: dict[str, list[Candidate]] = field(default_factory=dict)
    more: dict[str, list[Candidate]] = field(default_factory=dict)
    titles: dict[str, list[Candidate]] = field(default_factory=dict)


def read_extra_names(
    path: Path, wanted: set[int], languages: set[str]
) -> tuple[dict, dict[int, ExtraNames]]:
    """(what the file says about itself: its "citation" and its sources' "credits", the
    wanted species' names in these languages) from the file scripts/build_extra_names.py
    writes."""
    extra: dict[int, ExtraNames] = {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        about = json.loads(next(f))["about"]
        for line in f:
            species = json.loads(line)
            if species["k"] not in wanted:
                continue
            names = extra.setdefault(species["k"], ExtraNames())
            for language, name, source in species["n"]:
                if language.split("-")[0] not in languages:
                    continue
                if source.startswith(IOC_MULTILINGUAL):
                    kind = names.ioc
                else:
                    kind = names.titles if source == WIKIPEDIA else names.more
                kind.setdefault(language, []).append(Candidate(name, source))
    return about, extra


def ioc_columns(ioc: dict[str, list[Candidate]], region: str) -> dict[str, list[Candidate]]:
    """The IOC list's names a region uses: its traditional Chinese in Taiwan, Hong Kong and
    Macao (a name written the same in both, like 蛇雕, would otherwise be the mainland's),
    simplified elsewhere; Portugal's Portuguese in Portugal."""
    out = {lang: cs for lang, cs in ioc.items() if lang not in IOC_COLUMNS_OF_ITS_OWN}
    if region in TRADITIONAL_CHINESE:
        out.pop("zh", None)
        if "zh-Hant" in ioc:
            out["zh"] = ioc["zh-Hant"]
    if region == "pt" and "pt-PT" in ioc:
        out["pt"] = ioc["pt-PT"]
    return out


def with_current_ioc(
    by_language: dict[str, list[Candidate]],
    ioc: dict[str, list[Candidate]],
    region: str,
    agreed_first: frozenset[str] = frozenset(),
) -> dict[str, list[Candidate]]:
    """A bird's names with the IOC list's current ones in place of the 2021 list's, in each
    language the current list names it in (not `agreed_first` ones). Replaced, not added:
    added, the old name would usually still win, more sources agreeing with it. Only if
    one of the current names can be shown in the region: not "wróbel (zwyczajny)", nor
    爪哇红翅鵙鹛 in China (鵙 is traditional), so the old name isn't lost for nothing."""
    out = dict(by_language)
    for language, candidates in ioc.items():
        if language in agreed_first:
            continue
        if not any(_fits(c.name, language, region) for c in candidates):
            continue
        for lang in NORWEGIAN if language in NORWEGIAN else (language,):
            if lang in out:
                out[lang] = [c for c in out[lang] if not c.source.startswith(IOC_MULTILINGUAL)]
        out[language] = [*out.get(language, []), *candidates]
    return out


def _fits(name: str, language: str, region: str) -> bool:
    return bool(tidied := tidy_local(name)) and fits_script(tidied, language, region)


def _code(language: str) -> str:
    return "no" if language in NORWEGIAN else language


def names_in_languages(
    by_language: dict[str, list[Candidate]],
    area: Area,
    is_bird: bool,
    english: set[str],
    older: dict[str, list[Candidate]] | None = None,
    extra: ExtraNames | None = None,
    votes: dict[str, CaseVotes] | None = None,
) -> tuple[list[str] | None, dict[str, str] | None]:
    """A species' names in the region's languages: `ln`, for search, and `lp`, the one to
    show in each (docs/31). The Backbone's names decide, as before, except that a bird
    takes the IOC list's current name, unless the region keeps the 2021 list's
    (IOC_2021_KEPT). Newer sources only fill gaps (docs/36): the IOC list's, then Catalogue
    of Life's and Wikidata's together, then Wikipedia titles. In `agreed_first` languages
    the IOC list's names join the second, where the name most sources agree on wins.
    Search gets names from all of them, if written the region's way (not 蘇 in China)."""
    agreed = AGREED_FIRST.get(area.group, frozenset())
    ioc = ioc_columns(extra.ioc, area.region) if extra else {}
    today = by_language
    if is_bird and ioc and area.region not in IOC_2021_KEPT:
        today = with_current_ioc(by_language, ioc, area.region, agreed)
    shown = local_preferred(today, area.languages, area.region, is_bird, older, agreed, votes)
    texts = {lang: [c.name for c in cs] for lang, cs in by_language.items()}
    if extra:
        first = {lang: cs for lang, cs in ioc.items() if lang not in agreed}
        second = dict(extra.more)
        for lang, cs in ioc.items():
            if lang in agreed:
                second[lang] = [*cs, *second.get(lang, [])]
        for tier in (first, second, extra.titles):
            missing = tuple(lang for lang in area.languages if _code(lang) not in shown)
            if not missing:
                break
            shown |= local_preferred(tier, missing, area.region, is_bird, None, agreed, votes)
        for source in (ioc, extra.more, extra.titles):  # written the region's way only
            for lang, cs in source.items():
                fit = [c.name for c in cs if _fits(c.name, lang, area.region)]
                texts.setdefault(lang, []).extend(fit)
    return local_names(texts, area.languages, english) or None, shown or None


def uk_names(path: Path | None = None) -> dict:
    """The UK list's common names (the one built into Thicket), by (scientific name,
    kingdom): a species in it keeps its UK name in a European pack."""
    path = path or ROOT / "src" / "wildlife" / "resources" / "species" / "uksi_taxa.jsonl.gz"
    names: dict = {}  # (name, kingdom) -> its UK name; (SYNONYM, name, kingdom) -> {names}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("r") == "species" and rec.get("c"):
                kingdom = ((rec.get("l") or [None])[0] or "").lower()
                names.setdefault((rec["s"].lower(), kingdom), rec["c"])
                for synonym in rec.get("sy", ()):
                    if (binomial := binomial_of(synonym)) and same_species_word(synonym, rec["s"]):
                        names.setdefault((SYNONYM, binomial, kingdom), set()).add(rec["c"])
    return names


SYNONYM = "synonym"  # uk_names()'s keys for the UK list's older names: (SYNONYM, name, kingdom)


def uk_name_for(uk: dict, canonical: str, kingdom: str, synonyms: list[str]) -> str | None:
    """The UK list's name for a species, also when the two disagree on its genus (GBIF's
    Sylvia curruca is the UK list's Curruca curruca, Lesser Whitethroat): by the GBIF
    species' synonyms, or the UK list's. The same rule Thicket links them by
    (taxa.link_renamed): only one fits, and the species' own word is the same."""
    kingdom = kingdom.lower()
    if found := uk.get((canonical.lower(), kingdom)):
        return found
    fits = {
        uk[(b, kingdom)]
        for s in synonyms
        if (b := binomial_of(s)) and (b, kingdom) in uk and same_species_word(s, canonical)
    }
    if not fits and (b := binomial_of(canonical)):
        fits = set(uk.get((SYNONYM, b, kingdom), ()))
    return fits.pop() if len(fits) == 1 else None


def wants_a_name(taxon: dict) -> bool:
    """Groups where people expect a common name: vertebrates, dragonflies and damselflies.
    (Most insects, fungi and the like have none anywhere, so they aren't looked up.)"""
    ranks = lineage(taxon)
    return ranks[2] in NAMED_CLASSES or ranks[3] == "Odonata"


def is_hybrid_cross(scientific_name: str) -> bool:
    """A cross between two species ("Anas rubripes x platyrhynchos"): not a species, so not
    in a pack. A named hybrid species ("Mentha × piperita", peppermint) is kept."""
    return bool(HYBRID_CROSS.match(scientific_name))


# ---- GBIF's API -------------------------------------------------------------------------
SLOW_DOWNS = 20  # "too many requests" answers a question may get before the run stops


def get_json(path: str, params: dict | list | None = None, timeout: float = 180) -> dict:
    """GBIF's answer. A failure is tried again 4 times. GBIF asking us to slow down (429)
    isn't a failure: we wait as long as it says, or a little longer each time."""
    query = urllib.parse.urlencode(params or {}, doseq=True)
    url = f"{API}/{path}" + (f"?{query}" if query else "")
    failures = slow_downs = 0
    while True:
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except (OSError, ValueError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
                slow_downs += 1
                if slow_downs > SLOW_DOWNS:
                    raise
                wait = min(_seconds(exc.headers.get("Retry-After")) or 5 * slow_downs, 60)
            else:
                failures += 1
                if failures == 5:
                    raise
                wait = 5 * failures
                print(f"  GBIF didn't answer ({exc}); trying again in {wait} s", flush=True)
            time.sleep(wait)


def _seconds(retry_after: str | None) -> int | None:
    """A Retry-After header's wait, when it's a number of seconds."""
    return int(retry_after) if retry_after and retry_after.strip().isdigit() else None


def species_pages(keys) -> dict[int, dict]:
    """GBIF's species page for each key, a few at a time (any that still fails after
    get_json's retries stops the run, as before)."""
    keys = list(keys)

    def page(key: int) -> dict:
        return get_json(f"species/{key}", timeout=SPECIES_PAGE_TIMEOUT)

    with ThreadPoolExecutor(LOOKUPS_AT_ONCE) as pool:
        return dict(zip(keys, pool.map(page, keys), strict=True))


@dataclass(frozen=True)
class Area:
    """A region a pack is built for: a European country, a US state..."""

    region: str  # 'us-ca', 'fr'
    name: str  # 'California', 'France'
    filters: tuple[tuple[str, str], ...]  # GBIF's occurrence search, for this region
    group: str  # one of regions.GROUPS
    languages: tuple[str, ...] = ()

    @property
    def style(self) -> NameStyle:
        return STYLES[self.group]


def us_states() -> list[Area]:
    """The 50 states and DC, as GBIF knows them (GADM boundaries)."""
    facets = get_json(
        "occurrence/search",
        {"country": "US", "facet": "gadmLevel1Gid", "facetLimit": 100, "limit": 0},
    )["facets"][0]["counts"]
    states = []
    for gid in sorted({f["name"] for f in facets if f["name"].startswith("USA.")}):
        name = get_json(f"geocode/gadm/{gid}")["name"]
        if name not in POSTAL_CODES:
            raise SystemExit(f"GBIF knows a US area Thicket doesn't: {name} ({gid})")
        code = POSTAL_CODES[name].lower()
        states.append(Area(f"us-{code}", name, (("country", "US"), ("gadmLevel1Gid", gid)), US))
    if len(states) != len(POSTAL_CODES):
        missing = sorted(set(POSTAL_CODES) - {s.name for s in states})
        raise SystemExit(
            f"Expected {len(POSTAL_CODES)} states, GBIF gave {len(states)}; missing {missing}"
        )
    return states


def _plain(name: str) -> str:
    """'Québec' -> 'quebec': GADM's names, compared with Thicket's."""
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()


# GADM areas that go into a neighbour's pack: Jervis Bay Territory, surrounded by New
# South Wales. Ashmore and Cartier and the Coral Sea Islands (remote reefs, nobody lives
# there) are left out.
JOINS = {"Jervis Bay Territory": "New South Wales"}
LEFT_OUT = {"Ashmore and Cartier Islands", "Coral Sea Islands Territory"}


def gadm_areas(
    country: str, gadm: str, codes: dict[str, str], prefix: str, group: str
) -> list[Area]:
    """A country's first-level areas (Canada's provinces, Australia's states) as GBIF
    knows them (GADM boundaries), each with Thicket's code."""
    facets = get_json(
        "occurrence/search",
        {"country": country, "facet": "gadmLevel1Gid", "facetLimit": 100, "limit": 0},
    )["facets"][0]["counts"]
    gids: dict[str, list[str]] = defaultdict(list)  # Thicket's name -> GADM ids
    by_plain = {_plain(name): name for name in codes}
    for gid in sorted({f["name"] for f in facets if f["name"].startswith(f"{gadm}.")}):
        name = get_json(f"geocode/gadm/{gid}")["name"]
        if name in LEFT_OUT:
            continue
        name = JOINS.get(name, name)
        if _plain(name) not in by_plain:
            raise SystemExit(f"GBIF knows an area of {country} Thicket doesn't: {name} ({gid})")
        gids[by_plain[_plain(name)]].append(gid)
    if set(gids) != set(codes):
        raise SystemExit(
            f"Missing from GBIF's areas of {country}: {sorted(set(codes) - set(gids))}"
        )
    areas = []
    for name, ids in sorted(gids.items()):
        code = f"{prefix}-{codes[name].lower()}"
        filters = (("country", country), *(("gadmLevel1Gid", g) for g in ids))
        areas.append(Area(code, name, filters, group, REGIONS[code].languages))
    return areas


def canadian_provinces() -> list[Area]:
    return gadm_areas("CA", "CAN", PROVINCE_CODES, "ca", CANADA)


def australian_states() -> list[Area]:
    return gadm_areas("AU", "AUS", AU_STATE_CODES, "au", AUSTRALIA)


def new_zealand() -> list[Area]:
    """One pack for the whole country, its outlying islands too."""
    nz = REGIONS[NZ]
    return [Area(NZ, nz.name, (("country", "NZ"),), NEW_ZEALAND, nz.languages)]


# Regions that aren't a whole country: GBIF's search filters for them
SPECIAL_FILTERS = {
    # Russia west of the Urals (about 60°E): Moscow, St Petersburg, the Volga, Kaliningrad
    "ru-eu": (("country", "RU"), ("decimalLongitude", "19,60")),
}
# European packs Thicket 1.6.0 doesn't know (it reads manifest-2.json: see in_1_6_0)
AFTER_1_6_0 = {"ru", "ru-eu", "tr", "ge", "am", "az"} | {  # 1.12.0 (docs/29)
    "gl", "sj", "ax", "im", "je", "gg", "pm"
}  # fmt: skip


def in_1_6_0(region: str) -> bool:
    """Whether Thicket 1.6.0 knows this region: the US states and Europe as it was. It
    would show another with the UK's map and grid squares, so manifest-2.json leaves it
    out. (1.6.1 and later read manifest-3.json and skip what they don't know.)"""
    if region.startswith("us-"):
        return True
    known = REGIONS.get(region)
    return known is not None and known.group == EUROPE and region not in AFTER_1_6_0


def countries(group: str) -> list[Area]:
    """A group's countries Thicket offers (domain/regions.py), by GBIF's country code."""
    return [
        Area(
            r.code,
            r.name,
            SPECIAL_FILTERS.get(r.code, (("country", r.code.upper()),)),
            group,
            r.languages,
        )
        for r in REGIONS.values()
        if r.group == group
    ]


def european_countries() -> list[Area]:
    return countries(EUROPE)


def latin_american_countries() -> list[Area]:
    return countries(LATIN_AMERICA)


def african_countries() -> list[Area]:
    return countries(AFRICA)


def middle_eastern_countries() -> list[Area]:
    return countries(MIDDLE_EAST)


def asian_countries() -> list[Area]:
    return countries(ASIA)


def pacific_islands() -> list[Area]:
    return countries(PACIFIC)


def antarctica() -> list[Area]:
    return countries(ANTARCTICA)


# Each group's name for --regions, its group in domain/regions.py, and its areas
SOURCES_OF_AREAS = (
    ("us", US, us_states),
    ("canada", CANADA, canadian_provinces),
    ("australia", AUSTRALIA, australian_states),
    ("nz", NEW_ZEALAND, new_zealand),
    ("europe", EUROPE, european_countries),
    ("latin-america", LATIN_AMERICA, latin_american_countries),
    ("africa", AFRICA, african_countries),
    ("middle-east", MIDDLE_EAST, middle_eastern_countries),
    ("asia", ASIA, asian_countries),
    ("pacific", PACIFIC, pacific_islands),
    ("antarctica", ANTARCTICA, antarctica),
)


# ---- species counts: one GBIF SQL download ---------------------------------------------
def sql_areas(area: Area) -> tuple[str, ...]:
    """The download's areas a region is made of (see SQL_AREA)."""
    filters = dict(area.filters)
    gids = tuple(v for k, v in area.filters if k == "gadmLevel1Gid")
    if gids:  # a state or province, Jervis Bay joined to New South Wales
        return gids
    country = filters["country"]
    if "decimalLongitude" in filters:
        if (country, filters["decimalLongitude"]) != ("RU", "19,60"):
            raise SystemExit(f"{area.name}: SQL_AREA has no such part of {country}")
        return ("RU-EU",)
    return ("RU", "RU-EU") if country == "RU" else (country,)


def area_counts(rows, areas: list[Area], min_records: int) -> dict[str, dict[int, int]]:
    """Region -> GBIF species key -> records there (at least min_records), from the
    download's rows: (area, species key, records)."""
    parts = {a.region: sql_areas(a) for a in areas}
    regions_of: dict[str, list[str]] = defaultdict(list)
    for region, areas_in_it in parts.items():
        for part in areas_in_it:
            regions_of[part].append(region)
    summed: dict[str, dict[int, int]] = {region: defaultdict(int) for region in parts}
    for part, key, n in rows:
        for region in regions_of.get(part, ()):
            if n >= min_records or len(parts[region]) > 1:  # a part's few may add up
                summed[region][key] += n
    return {
        region: {k: n for k, n in c.items() if n >= min_records} for region, c in summed.items()
    }


def download_rows(path: Path):
    """(area, species key, records) for each row of a SQL download's table."""
    with zipfile.ZipFile(path) as archive:
        for member in archive.namelist():
            if member.endswith("/"):
                continue
            with archive.open(member) as f:
                reader = csv.reader(
                    io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE
                )
                header = [h.lower() for h in next(reader)]
                area, key, records = (header.index(h) for h in ("area", "specieskey", "records"))
                for row in reader:
                    if row[area] and row[key]:
                        yield row[area], int(row[key]), int(row[records])


def request_download(user: str, password: str) -> str:
    """Ask GBIF for the counts (COUNTS_SQL); returns the download's key. Asked once: a
    failure stops the run, rather than risk asking twice."""
    body = json.dumps({"format": "SQL_TSV_ZIP", "sendNotification": False, "sql": COUNTS_SQL})
    login = base64.b64encode(f"{user}:{password}".encode()).decode()
    request = urllib.request.Request(
        f"{API}/occurrence/download/request",
        data=body.encode(),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "Authorization": f"Basic {login}",
        },
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read().decode().strip()


def wait_for_download(key: str) -> dict:
    """GBIF's record of the download once it's ready (status, DOI, size, link)."""
    waited = 0
    while True:
        info = get_json(f"occurrence/download/{key}")
        status = info.get("status")
        if status == "SUCCEEDED":
            if not info.get("totalRecords"):
                raise SystemExit(f"GBIF's download {key} has no rows: is COUNTS_SQL right?")
            return info
        if status in ("FAILED", "KILLED", "CANCELLED", "FILE_ERASED"):
            raise SystemExit(f"GBIF's download {key} didn't work: {status}")
        if waited >= DOWNLOAD_WAIT:
            raise SystemExit(f"GBIF's download {key} wasn't ready after {waited // 60} min")
        if waited % 600 == 0:
            print(f"  GBIF is making download {key}: {status} ({waited // 60} min)", flush=True)
        time.sleep(DOWNLOAD_POLL)
        waited += DOWNLOAD_POLL


def fetch_download(info: dict, folder: Path) -> Path:
    """The download's zip, fetched once into folder (downloads are public)."""
    path = folder / f"{info['key']}.zip"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        partial_path = path.with_suffix(".part")
        request = urllib.request.Request(info["downloadLink"], headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=600) as response, partial_path.open("wb") as f:
            shutil.copyfileobj(response, f)
        partial_path.replace(path)
    return path


def counts_download(key: str | None) -> dict:
    """The record of the counts download to use: the one given, or a new one asked for
    with the GBIF account in GBIF_USER and GBIF_PASSWORD."""
    if key is None:
        user, password = os.environ.get("GBIF_USER"), os.environ.get("GBIF_PASSWORD")
        if not user or not password:
            raise SystemExit(
                "Species are counted with a GBIF download: set GBIF_USER and GBIF_PASSWORD "
                "(a GBIF account), or give --counts with an existing download's key"
            )
        key = request_download(user, password)
        print(f"Asked GBIF for the counts: download {key}", flush=True)
    info = wait_for_download(key)
    if SQL_OPEN not in info.get("request", {}).get("sql", ""):
        raise SystemExit(
            f"GBIF's download {key} doesn't count only the openly licensed records, as the "
            "packs' credit says (docs/39)"
        )
    return info


# ---- the Backbone file ------------------------------------------------------------------
def _rows(archive: zipfile.ZipFile, member: str):
    with archive.open(member) as f:
        reader = csv.reader(
            io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE
        )
        header = next(reader)
        for row in reader:
            yield dict(zip(header, row, strict=False))


def read_backbone(
    path: Path, wanted: set[int], languages: set[str] = frozenset()
) -> tuple[
    dict[int, dict],
    dict[int, list[str]],
    dict[int, list[Candidate]],
    dict[int, dict[str, list[Candidate]]],
    dict[int, dict[str, list[Candidate]]],
]:
    """(species details, synonyms, English name candidates (only_english's), names in
    other languages: key -> language -> candidates, with their sources, and the same for
    names GBIF has under the species' older scientific names) for the wanted keys. Older
    names count only if the species kept its own word (Anas penelope -> Mareca penelope):
    a synonym that changes it is too often another species' name (Rana esculenta, the
    Edible Frog, under the Pool Frog)."""
    taxa: dict[int, dict] = {}
    synonyms: dict[int, list[str]] = defaultdict(list)
    keys = {str(k) for k in wanted}
    older_of: dict[str, int] = {}  # a synonym's key -> its species' key
    older_names: dict[str, str] = {}
    with zipfile.ZipFile(path) as archive:
        for row in _rows(archive, "Taxon.tsv"):
            if row["taxonID"] in keys and row["taxonomicStatus"] == "accepted":
                taxa[int(row["taxonID"])] = row
            elif row["acceptedNameUsageID"] in keys and row["taxonomicStatus"] != "accepted":
                accepted = int(row["acceptedNameUsageID"])
                if row["canonicalName"] and len(synonyms[accepted]) < 5:
                    synonyms[accepted].append(row["canonicalName"])
                # not a name shared with another species ("proparte")
                if row["taxonRank"] == "species" and row["taxonomicStatus"] != "proparte synonym":
                    older_of[row["taxonID"]] = accepted
                    older_names[row["taxonID"]] = row["canonicalName"] or ""
        older_of = {
            key: accepted
            for key, accepted in older_of.items()
            if accepted in taxa
            and older_names[key]
            and same_species_word(older_names[key], taxa[accepted]["canonicalName"] or "x")
        }
        names: dict[int, list[Candidate]] = defaultdict(list)
        local: dict[int, dict[str, list[Candidate]]] = defaultdict(lambda: defaultdict(list))
        older: dict[int, dict[str, list[Candidate]]] = defaultdict(lambda: defaultdict(list))
        for row in _rows(archive, "VernacularName.tsv"):
            if row["taxonID"] not in keys and row["taxonID"] not in older_of:
                continue
            candidate = Candidate(
                row["vernacularName"], row.get("source", ""), row.get("countryCode", "")
            )
            if row["taxonID"] in older_of:
                if row["language"] in languages:
                    older[older_of[row["taxonID"]]][row["language"]].append(candidate)
            elif row["language"] == "en":
                names[int(row["taxonID"])].append(candidate)
            elif row["language"] in languages:
                local[int(row["taxonID"])][row["language"]].append(candidate)
    names = defaultdict(list, {key: only_english(found) for key, found in names.items()})
    return taxa, synonyms, names, local, older


def lineage(taxon: dict) -> list[str | None]:
    """[kingdom, phylum, class, order, family]. GBIF's Backbone gives ray-finned fish no
    class (their orders sit straight under Chordata): it's filled in, so Thicket sorts
    them with the fish. (Bird and mammal orders always come with their class.)"""
    ranks = [taxon.get(r) or None for r in ("kingdom", "phylum", "class", "order", "family")]
    if ranks[1] == "Chordata" and ranks[2] is None and (ranks[3] or "").endswith("iformes"):
        ranks[2] = "Actinopterygii"
    return ranks


def record(
    key: int,
    count: int,
    taxon: dict,
    synonyms: list[str],
    names: list[Candidate],
    style: NameStyle = US_NAMES,
    uk_name: str | None = None,
    local: list[str] | None = None,
    shown_local: dict[str, str] | None = None,
) -> dict:
    """One species in Thicket's pack format (the same as the UK list's). `local`: names
    in the region's languages for search (`ln`); `shown_local`: the one to show in each
    language, if you choose it (`lp`, docs/31)."""
    common, others = choose_names(names, taxon.get("class") == "Aves", style, uk_name)
    canonical = taxon.get("canonicalName") or taxon["scientificName"]
    rec = {
        "k": f"gbif:{key}",
        "r": "species",
        "s": canonical,
        "a": taxon.get("scientificNameAuthorship") or None,
        "c": common,
        "l": lineage(taxon),
        "pr": count,
    }
    if others:
        rec["en"] = others
    if local:
        rec["ln"] = local
    if shown_local:
        rec["lp"] = shown_local
    if synonyms := [s for s in synonyms if s != canonical]:
        rec["sy"] = synonyms
    return {k: v for k, v in rec.items() if v is not None}


def write_pack(path: Path, records: list[dict]) -> tuple[int, str]:
    """Write a pack (most recorded first); returns (bytes, SHA-256)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=9) as f:
        for rec in sorted(records, key=lambda r: -r["pr"]):
            f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def chosen_areas(wanted: str | None) -> list[Area]:
    """Every region, or those asked for: region codes ('fr,ca-on,nz') or whole groups
    ('europe', 'us', 'canada', 'australia', 'nz', 'latin-america', 'africa',
    'middle-east', 'asia', 'pacific', 'antarctica'). Only the groups needed are asked GBIF
    for their areas."""
    if not wanted:
        return [a for _, _, areas in SOURCES_OF_AREAS for a in areas()]
    asked = {w.strip().lower() for w in wanted.split(",") if w.strip()}

    def group_of_code(code: str) -> str | None:
        known = REGIONS.get(code)
        return next((g for g, group, _ in SOURCES_OF_AREAS if known and known.group == group), None)

    groups = {a for a in asked if a in {g for g, _, _ in SOURCES_OF_AREAS}}
    codes = asked - groups
    areas = [
        a
        for g, _, make in SOURCES_OF_AREAS
        if g in groups or any(group_of_code(c) == g for c in codes)
        for a in make()
        if g in groups or a.region in codes
    ]
    unknown = codes - {a.region for a in areas}
    if unknown:
        raise SystemExit(f"Not a region Thicket knows: {', '.join(sorted(unknown))}")
    return areas


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backbone", type=Path, help="GBIF backbone.zip")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "packs")
    parser.add_argument(
        "--regions",
        help="only these: region codes (fr,ca-on,nz) or europe, us, canada, australia, nz, "
        "latin-america, africa, middle-east, asia, pacific, antarctica (default: all)",
    )
    parser.add_argument("--min-records", type=int, default=5)
    parser.add_argument(
        "--release",
        help="the GitHub release the packs go in (e.g. packs-2026-11): sets each pack's url",
    )
    parser.add_argument(
        "--counts",
        metavar="KEY",
        help="use this GBIF download's counts (default: ask GBIF for a new one, with the "
        "account in GBIF_USER and GBIF_PASSWORD)",
    )
    parser.add_argument(
        "--extra-names",
        type=Path,
        help="names in the regions' languages from newer sources (scripts/build_extra_names.py)",
    )
    parser.add_argument(
        "--counts-only",
        action="store_true",
        help="just get the counts download ready and say its key and DOI",
    )
    args = parser.parse_args()
    download = counts_download(args.counts)
    print(f"Counts: GBIF download {download['key']}, https://doi.org/{download['doi']}", flush=True)
    if args.counts_only:
        return
    if args.backbone is None:
        parser.error("--backbone is needed to build packs")
    table = fetch_download(download, ROOT / "build" / "gbif-counts")

    backbone_sha = sha_of(args.backbone)
    areas = chosen_areas(args.regions)
    print(f"{len(areas)} regions", flush=True)
    run_started = time.perf_counter()

    def elapsed() -> str:
        return f"[{(time.perf_counter() - run_started) / 60:.0f} min in]"

    by_region = area_counts(download_rows(table), areas, args.min_records)
    counts: dict[Area, dict[int, int]] = {area: by_region[area.region] for area in areas}
    for area in areas:
        print(f"  {area.name}: {len(counts[area]):,} species", flush=True)

    wanted = set().union(*(c.keys() for c in counts.values())) if counts else set()
    languages = {lang for a in areas for lang in a.languages}
    print(f"{elapsed()} Reading the Backbone for {len(wanted):,} species…", flush=True)
    taxa, synonyms, names, local, older = read_backbone(args.backbone, wanted, languages)
    votes = case_votes(local.values())
    extra_citation, extra_credits, extra = "", [], {}
    if args.extra_names:
        about, extra = read_extra_names(args.extra_names, wanted, languages)
        extra_citation, extra_credits = about["citation"], about["credits"]
        print(f"{elapsed()}   newer names for {len(extra):,} of them", flush=True)
    missing = wanted - taxa.keys()
    pages = species_pages(sorted(missing))  # newer than the Backbone file: ask GBIF
    for key, info in pages.items():
        if info.get("taxonomicStatus") == "ACCEPTED" and info.get("rank") == "SPECIES":
            taxa[key] = {
                "canonicalName": info.get("canonicalName"),
                "scientificName": info.get("scientificName"),
                "scientificNameAuthorship": info.get("authorship"),
                **{r: info.get(r) for r in ("kingdom", "phylum", "class", "order", "family")},
            }
            if info.get("vernacularName"):
                names[key].append(Candidate(info["vernacularName"], "GBIF species page"))
    print(f"{elapsed()}   {len(missing):,} looked up through the API", flush=True)
    unnamed = [
        k
        for k, t in taxa.items()
        if wants_a_name(t) and not choose_names(names.get(k, []), False)[0]
    ]
    # The Backbone file has no English name: GBIF's live page may (each page asked once)
    pages |= species_pages(k for k in unnamed if k not in pages)
    for key in unnamed:
        if name := pages[key].get("vernacularName"):
            names[key].append(Candidate(name, "GBIF species page"))
    print(
        f"{elapsed()}   {len(unnamed):,} vertebrates and dragonflies without a name: "
        "asked GBIF's species pages",
        flush=True,
    )
    uk = uk_names() if any(a.style.uk_names != "none" for a in areas) else {}

    today = datetime.now(UTC).date().isoformat()
    manifest = {
        "format": FORMAT,
        "created": today,
        "source": "GBIF",
        "citation": " ".join(
            filter(
                None,
                [
                    CITATION.format(date=download["created"][:10], doi=download["doi"]),
                    extra_citation,
                ],
            )
        ),
        "credits": [*CREDITS, *extra_credits],
        "backbone_sha256": backbone_sha,
        **({"extra_names_sha256": sha_of(args.extra_names)} if args.extra_names else {}),
        "min_records": args.min_records,
        "packs": [],
    }
    for area in areas:
        records = []
        for k, n in counts[area].items():
            taxon = taxa.get(k)
            canonical = taxon and (taxon.get("canonicalName") or taxon["scientificName"])
            if taxon is None or is_hybrid_cross(canonical):
                continue
            key, taxon, syns = as_known_there(k, taxon, synonyms.get(k, []), area.group)
            canonical = taxon.get("canonicalName") or taxon["scientificName"]
            # The name to show first: one the region's people use, else the UK list's
            uk_name = PREFERRED.get(area.group, {}).get(canonical)
            uk_rule = area.style.uk_names
            if not uk_name and (
                uk_rule == "all" or (uk_rule == "not birds" and taxon.get("class") != "Aves")
            ):
                uk_name = uk_name_for(uk, canonical, taxon.get("kingdom") or "", syns)
            english = {c.name for c in names.get(k, [])} | ({uk_name} if uk_name else set())
            by_language = local.get(k, {})
            if "mi" in area.languages:  # Māori names GBIF has as English ones
                maori = [c for c in names.get(k, []) if MACRON.search(c.name)]
                by_language = {**by_language, "mi": [*by_language.get("mi", []), *maori]}
                english -= {c.name for c in maori}
            is_bird = taxon.get("class") == "Aves"
            ln, lp = names_in_languages(
                by_language, area, is_bird, english, older.get(k), extra.get(k), votes
            )
            records.append(
                record(key, n, taxon, syns, names.get(k, []), area.style, uk_name, ln, lp)
            )
        file = f"{area.region}.jsonl.gz"
        size, sha = write_pack(args.out / file, records)
        manifest["packs"].append(
            {
                "region": area.region,
                "name": area.name,
                "file": file,
                "species": len(records),
                "bytes": size,
                "sha256": sha,
                "url": f"{DOWNLOADS}/{args.release}/{file}" if args.release else None,
            }
        )
        named = sum(1 for r in records if r.get("c"))
        with_local = sum(1 for r in records if r.get("ln"))
        print(
            f"  {file}: {len(records):,} species, {named / max(1, len(records)):.0%} with an "
            f"English name, {with_local / max(1, len(records)):.0%} with local names, "
            f"{size / 1e6:.1f} MB",
            flush=True,
        )
    write_manifests(args.out, manifest)
    print(f"Done: {args.out}", flush=True)


def sha_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 24):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifests(out: Path, manifest: dict) -> None:
    """Three lists, each for the versions that know its regions:
    manifest-3.json every pack (Thicket 1.6.1+, which skips regions it doesn't know);
    manifest-2.json those 1.6.0 knows (it would take an unknown region for the UK:
    in_1_6_0);
    manifest.json the US states only (1.1 to 1.5)."""
    out.mkdir(parents=True, exist_ok=True)

    def write(name: str, keep) -> None:
        packs = [p for p in manifest["packs"] if keep(p["region"])]
        (out / name).write_text(
            json.dumps({**manifest, "packs": packs}, indent=1), encoding="utf-8"
        )

    write("manifest-3.json", lambda region: True)
    write("manifest-2.json", in_1_6_0)
    write("manifest.json", lambda region: region.startswith("us-"))


if __name__ == "__main__":
    from ci_report import report_failures

    report_failures(main, "Building the species packs failed")
