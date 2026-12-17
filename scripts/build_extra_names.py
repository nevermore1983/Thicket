"""Names in the regions' languages from sources newer than GBIF's 2023 Backbone
(docs/36-more-local-names-plan.md): the IOC World Bird List's multilingual list, Catalogue
of Life's Extended Release and Wikidata. Writes one file: each Backbone species' extra
names, by language and source. The packs run downloads it, checks its SHA-256 (as it does
the Backbone's) and gives it to the pack builder (--extra-names), so a rebuild gives the
same names. Updating them means running this again and publishing the new file, on purpose.

    uv run python scripts/build_extra_names.py \\
        --ioc "local_data/names/ioc/Multiling IOC 15.2.xlsx" \\
        --col local_data/names/col/col-xr-2026-11-20-coldp.zip \\
        --wikidata local_data/names/wikidata --backbone local_data/gbif/backbone.zip \\
        [--fetch-wikidata] [--out build/extra-names.jsonl.gz]

The inputs are downloaded by hand and never put on GitHub:
- the IOC list's "Multiling IOC 15.2.xlsx", from worldbirdnames.org (CC BY 3.0);
- Catalogue of Life's Extended Release as ColDP, from ChecklistBank (CC BY 4.0);
- Wikidata's names for entries with a GBIF number (CC0): --fetch-wikidata asks QLever, a
  public copy of Wikidata at the University of Freiburg, one query at a time with pauses.

Names are matched to Backbone species:
- the IOC list's and Catalogue of Life's by scientific name, or a synonym the Backbone
  knows, in the same kingdom, and only where exactly one species matches: never a guess
  between two. Where the IOC list has split a Backbone species (two of its species match
  one), its names would name only part of it, so they're left out.
- Wikidata's by the GBIF number its entries carry: its common names ("taxon common name"),
  and in each language the Wikipedia title, unless it only spells out the scientific or
  English name in another alphabet (spells_out()).

Output, JSON lines: first {"about": ...} (the sources, their citations and the inputs'
SHA-256), then one line per species: {"k": GBIF key, "n": [[language, name, source]...]}.
Languages are the regions' codes, and two of the IOC list's own: "zh-Hant" (its traditional
Chinese names, for Taiwan, Hong Kong and Macao) and "pt-PT" (Portugal's Portuguese).
"""

from __future__ import annotations

import argparse
import csv
import difflib
import gzip
import hashlib
import io
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))  # also when run with -I

from build_species_packs import FAMILY_LIST  # noqa: E402

from wildlife.domain.regions import REGIONS  # noqa: E402

csv.field_size_limit(10**9)  # Catalogue of Life has some very long remarks

IOC_SOURCE = "Multilingual IOC World Bird List, v{version}"
COL_SOURCE = "Catalogue of Life"
WIKIDATA_SOURCE = "Wikidata"
WIKIPEDIA_SOURCE = "Wikipedia"
TIERS = {WIKIDATA_SOURCE: 2, WIKIPEDIA_SOURCE: 3}  # the order names are written in
# The sources as Thicket shows them in Settings, after GBIF's, word for word (docs/36,
# section 7): short, as the file's citation gives the details
CREDITS = (
    "IOC World Bird List, multilingual version, CC BY 3.0",
    "Catalogue of Life, CC BY 4.0",
    "Wikidata, CC0",
)
APOSTROPHE = str.maketrans({"’": "'"})  # "Verdier d’Europe": typed with ', so found
INVISIBLE = str.maketrans({"\ufeff": None, "\u00ad": None})  # a byte-order mark, a soft hyphen
# Characters no font shows: private ones some Chinese sources use for rare characters
# (苏里南石\ue321鲶, shown as a box), and none at all (garbled text)
UNSHOWABLE = frozenset({"Co", "Cn"})


def clean(text: str) -> str | None:
    """A name as sources write it, with spaces tidied and typed apostrophes; None if a
    character in it can't be shown (taking it out would leave another name)."""
    text = " ".join(text.split()).translate(APOSTROPHE).translate(INVISIBLE)
    if any(unicodedata.category(ch) in UNSHOWABLE for ch in text):
        return None
    return text or None


def region_languages() -> set[str]:
    """Every language a region shows names in."""
    return {lang for region in REGIONS.values() for lang in region.languages}


# ---- the IOC list's multilingual spreadsheet ---------------------------------------------
# Its columns, by the regions' language codes. Left out: English (the packs choose English
# names their own way), Esperanto, Malayalam and Northern Sami (no region shows them), and
# "French (Gaudin)", another list of French names beside the usual one.
IOC_COLUMNS = {
    **{"Afrikaans": "af", "Arabic": "ar", "Belarusian": "be", "Bulgarian": "bg"},
    **{"Catalan": "ca", "Chinese": "zh", "Chinese (Traditional)": "zh-Hant", "Croatian": "hr"},
    **{"Czech": "cs", "Danish": "da", "Dutch": "nl", "Estonian": "et", "Finnish": "fi"},
    **{"French": "fr", "German": "de", "Greek": "el", "Hebrew": "he", "Hungarian": "hu"},
    **{"Icelandic": "is", "Indonesian": "id", "Italian": "it", "Japanese": "ja", "Korean": "ko"},
    **{"Latvian": "lv", "Lithuanian": "lt", "Macedonian": "mk", "Norwegian": "no"},
    **{"Persian": "fa", "Polish": "pl", "Portuguese (Lusophone)": "pt"},
    **{"Portuguese (Portuguese)": "pt-PT", "Romanian": "ro", "Russian": "ru", "Serbian": "sr"},
    **{"Slovak": "sk", "Slovenian": "sl", "Spanish": "es", "Swedish": "sv", "Thai": "th"},
    **{"Turkish": "tr", "Ukrainian": "uk"},
}
# Cells known to be wrong, left out: (species, column)
IOC_WRONG = {
    # Capped Heron's name (藍嘴黑頂鷺), not Medium Egret's: found in docs/36 step 1
    ("Ardea intermedia", "Chinese (Traditional)"),
}
XLSX = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def xlsx_rows(path: Path, sheet: int = 1) -> Iterator[list[str]]:
    """A spreadsheet's rows (its first sheet by default) as lists of text, with the
    standard library only."""
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.parse(z.open("xl/sharedStrings.xml")).getroot()
            shared = ["".join(t.text or "" for t in si.iter(f"{XLSX}t")) for si in root]
        for _, row in ET.iterparse(z.open(f"xl/worksheets/sheet{sheet}.xml")):
            if row.tag != f"{XLSX}row":
                continue
            out: list[str] = []
            for cell in row.iter(f"{XLSX}c"):
                letters = re.match(r"[A-Z]+", cell.get("r", "A"))
                column = 0
                for ch in letters.group() if letters else "A":
                    column = column * 26 + ord(ch) - 64
                value, inline = cell.find(f"{XLSX}v"), cell.find(f"{XLSX}is")
                if cell.get("t") == "s" and value is not None:
                    text = shared[int(value.text or 0)]
                elif inline is not None:
                    text = "".join(t.text or "" for t in inline.iter(f"{XLSX}t"))
                else:
                    text = (value.text or "") if value is not None else ""
                out += [""] * (column - 1 - len(out))
                out.append(text)
            row.clear()
            yield out


def ioc_names(rows: Iterable[list[str]]) -> tuple[str, dict[str, dict[str, list[str]]]]:
    """(the list's version, scientific name -> language -> names) from the spreadsheet's
    rows. The first is its header: seq, Order, Family, IOC_15.2, English, Catalan..."""
    rows = iter(rows)
    header = next(rows)
    sci = next(i for i, column in enumerate(header) if column.startswith("IOC_"))
    version = header[sci].removeprefix("IOC_")
    names: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        species = " ".join(row[sci].split()) if len(row) > sci else ""
        if not species:
            continue
        for i, column in enumerate(header):
            code = IOC_COLUMNS.get(column)
            wrong = (species, column) in IOC_WRONG
            if code and i < len(row) and not wrong and (name := clean(row[i])):
                names[species][code].append(name)
    return version, names


def ioc_citation(rows: Iterable[list[str]], version: str) -> str:
    """The list's citation, with the year its "Sources" sheet gives."""
    year = next(
        (
            m.group(1)
            for row in rows
            for cell in row
            if (m := re.match(r"Gill F.*?(\d{4})\.", cell))
        ),
        None,
    )
    return (
        f"Gill F, D Donsker & P Rasmussen (Eds). {year + '. ' if year else ''}"
        f"IOC World Bird List (v{version}), multilingual version, "
        f"https://doi.org/10.14344/IOC.ML.{version}, CC BY 3.0"
    )


# ---- Catalogue of Life -------------------------------------------------------------------
# Its languages are ISO 639-3 codes, some for one variety of a language ("cmn", Mandarin;
# "nob", Norwegian Bokmål): each to the regions' code.
ISO3 = {
    **{"afr": "af", "ara": "ar", "arb": "ar", "aze": "az", "azj": "az", "bel": "be"},
    **{"bul": "bg", "bis": "bi", "ben": "bn", "bos": "bs", "cat": "ca", "cha": "ch"},
    **{"ces": "cs", "dan": "da", "deu": "de", "dzo": "dz", "ell": "el", "spa": "es"},
    **{"est": "et", "ekk": "et", "eus": "eu", "fas": "fa", "pes": "fa", "fin": "fi"},
    **{"fij": "fj", "fao": "fo", "fra": "fr", "gle": "ga", "glg": "gl", "glv": "gv"},
    **{"hau": "ha", "heb": "he", "hin": "hi", "hrv": "hr", "hun": "hu", "hye": "hy"},
    **{"ind": "id", "isl": "is", "ita": "it", "jpn": "ja", "kat": "ka", "kaz": "kk"},
    **{"kal": "kl", "khm": "km", "kor": "ko", "ltz": "lb", "lin": "ln", "lao": "lo"},
    **{"lit": "lt", "lav": "lv", "lvs": "lv", "mlg": "mg", "plt": "mg", "mah": "mh"},
    **{"mri": "mi", "mkd": "mk", "mon": "mn", "khk": "mn", "msa": "ms", "zsm": "ms"},
    **{"mlt": "mt", "mya": "my", "nob": "nb", "nep": "ne", "npi": "ne", "nld": "nl"},
    **{"nno": "nn", "nor": "no", "nya": "ny", "pol": "pl", "por": "pt", "ron": "ro"},
    **{"rus": "ru", "kin": "rw", "sin": "si", "slk": "sk", "slv": "sl", "smo": "sm"},
    **{"som": "so", "sqi": "sq", "als": "sq", "srp": "sr", "swe": "sv", "swa": "sw"},
    **{"swh": "sw", "tam": "ta", "tha": "th", "tgl": "tl", "fil": "tl", "ton": "to"},
    **{"tur": "tr", "tah": "ty", "ukr": "uk", "urd": "ur", "uzb": "uz", "uzn": "uz"},
    **{"vie": "vi", "wol": "wo", "zho": "zh", "cmn": "zh"},
}
ACCEPTED = ("accepted", "provisionally accepted")


@dataclass
class ColNames:
    """Catalogue of Life's names in the regions' languages, by its own species ids."""

    version: str = ""
    doi: str = ""
    # its id -> (language, name, source)
    names: dict[str, list[tuple[str, str, str]]] = field(default_factory=dict)
    # its id -> (scientific name, kingdom), for its species with names
    species: dict[str, tuple[str, str]] = field(default_factory=dict)
    # (species id, older name, kingdom)
    synonyms: list[tuple[str, str, str]] = field(default_factory=list)

    @property
    def citation(self) -> str:
        return f"Catalogue of Life ({self.version}), https://doi.org/{self.doi}, CC BY 4.0"


def _tsv(archive: zipfile.ZipFile, member: str) -> Iterator[dict[str, str]]:
    with archive.open(member) as f:
        reader = csv.reader(
            io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE
        )
        header = [h.removeprefix("col:") for h in next(reader)]
        for row in reader:
            yield dict(zip(header, row, strict=False))


def col_names(path: Path, languages: set[str]) -> ColNames:
    """A ColDP file's names in these languages, and its species that have them (and their
    synonyms, in case the Backbone knows a species by another name)."""
    col = ColNames()
    with zipfile.ZipFile(path) as archive:
        about = archive.read("metadata.yaml").decode("utf-8")
        for key in ("version", "doi"):
            if m := re.search(rf"^{key}: *(.+)$", about, re.MULTILINE):
                setattr(col, key, m.group(1).strip().strip("'\""))
        names: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
        for row in _tsv(archive, "VernacularName.tsv"):
            code = ISO3.get(row.get("language", ""))
            if code in languages and (name := clean(row.get("name", ""))):
                source = f"{COL_SOURCE}: {row['sourceID']}" if row.get("sourceID") else COL_SOURCE
                names[row["taxonID"]].append((code, name, source))
        col.names = dict(names)
        for row in _tsv(archive, "NameUsage.tsv"):
            if row.get("rank") != "species":
                continue
            entry = (" ".join(row.get("scientificName", "").split()), row.get("kingdom", ""))
            if row["ID"] in col.names and row.get("status") in ACCEPTED:
                col.species[row["ID"]] = entry
            elif row.get("status") == "synonym" and row.get("parentID") in col.names:
                col.synonyms.append((row["parentID"], *entry))
    return col


# ---- Wikidata ----------------------------------------------------------------------------
QLEVER = "https://qlever.cs.uni-freiburg.de/api/wikidata"
AGENT = "species-names-builder/1.0"
QUERY_PAUSE = 30  # seconds between queries: QLever is a shared, public service
PREFIXES = (
    "PREFIX wdt: <http://www.wikidata.org/prop/direct/> "
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
)
LABEL_TAGS = {  # Wikidata's tags for a language's titles, where there are several
    "zh": ("zh", "zh-hans", "zh-hant", "zh-cn", "zh-tw", "zh-hk", "zh-sg", "zh-my", "zh-mo"),
    "sr": ("sr", "sr-el"),  # Serbian in Cyrillic and in Latin letters
}


def wikidata_queries(languages: Iterable[str]) -> dict[str, str]:
    """File name -> query: every entry's common names, then each language's titles that
    aren't the scientific name."""
    queries = {"common-names": "SELECT ?g ?name WHERE { ?t wdt:P846 ?g . ?t wdt:P1843 ?name }"}
    for code in sorted(languages):
        tags = ", ".join(f'"{t}"' for t in LABEL_TAGS.get(code, (code,)))
        queries[f"labels-{code}"] = (
            "SELECT ?g ?label WHERE { ?t wdt:P846 ?g . ?t rdfs:label ?label . "
            f"FILTER(LANG(?label) IN ({tags})) ?t wdt:P225 ?s . FILTER(STR(?label) != STR(?s)) }}"
        )
    return queries


def fetch_wikidata(folder: Path, languages: Iterable[str], attempts: int = 6) -> list[str]:
    """Ask QLever each query whose answer isn't in the folder yet, one at a time with a
    pause between, waiting as long as it asks when it says to slow down. Returns the
    queries that failed."""
    folder.mkdir(parents=True, exist_ok=True)
    failed, asked = [], False
    for name, query in wikidata_queries(languages).items():
        path = folder / f"{name}.tsv"
        if path.exists() and path.stat().st_size:
            continue
        if asked:
            time.sleep(QUERY_PAUSE)
        asked = True
        url = QLEVER + "?" + urllib.parse.urlencode({"query": PREFIXES + query})
        request = urllib.request.Request(
            url, headers={"Accept": "text/tab-separated-values", "User-Agent": AGENT}
        )
        for attempt in range(1, attempts + 1):
            part = path.with_suffix(".part")
            try:
                with urllib.request.urlopen(request, timeout=900) as answer, open(part, "wb") as f:
                    while chunk := answer.read(1 << 20):
                        f.write(chunk)
                part.replace(path)
                print(f"  {name}: {path.stat().st_size / 1e6:.1f} MB", flush=True)
                break
            except urllib.error.HTTPError as e:
                wait = _seconds(e.headers.get("Retry-After")) or 60 * attempt
                print(f"  {name}: HTTP {e.code}, waiting {wait} s", flush=True)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                wait = 60 * attempt
                print(f"  {name}: {e}, waiting {wait} s", flush=True)
            part.unlink(missing_ok=True)
            if attempt < attempts:
                time.sleep(wait)
        else:
            failed.append(name)
    return failed


def _seconds(retry_after: str | None) -> int | None:
    return int(retry_after) if retry_after and retry_after.strip().isdigit() else None


def wikidata_language(tag: str, languages: set[str]) -> str | None:
    """The region code for one of Wikidata's language tags: its Chinese variants are
    Chinese (each region's characters are chosen later), "sr-el" Serbian."""
    tag = tag.lower()
    code = "zh" if tag.startswith("zh") else "sr" if tag == "sr-el" else tag
    return code if code in languages else None


def read_wikidata(path: Path, languages: set[str]) -> Iterator[tuple[int, str, str]]:
    """(GBIF key, language, name) from one of QLever's answers: a header, then rows like
    "4238"<tab>"Langkäfer"@de. A name may have quotes in it."""
    with open(path, encoding="utf-8") as f:
        next(f, None)
        for line in f:
            key, _, literal = line.rstrip("\n").partition("\t")
            text, _, tag = literal.rpartition("@")
            try:
                gbif_key = int(key.strip('"'))
            except ValueError:
                continue
            if len(text) >= 2 and text[0] == text[-1] == '"':
                code = wikidata_language(tag, languages)
                if code and (name := clean(text[1:-1])):
                    yield gbif_key, code, name


# ---- names that only spell out a Latin one -----------------------------------------------
# Each letter's Unicode name says how it sounds ("DEVANAGARI LETTER MA", "KATAKANA LETTER
# KI", "HANGUL SYLLABLE HI"); for these alphabets, the letter's own name: "LAMDA", "EL"
NAMED_LETTERS = ("GREEK", "CYRILLIC", "HEBREW", "ARABIC")
SILENT = frozenset(
    {
        *("ALEF", "AYIN", "ALEF MAKSURA", "HAMZA", "HARD SIGN", "SOFT SIGN", "YERU", "YOD"),
        *("ALPHA", "EPSILON", "ETA", "IOTA", "OMICRON", "UPSILON", "OMEGA", "WAW", "YEH"),
    }
)
QUALIFIERS = frozenset(
    {
        *("SMALL", "CAPITAL", "FINAL", "SHORT", "UKRAINIAN", "BYELORUSSIAN-UKRAINIAN"),
        "CANDRA",
        "VOCALIC",
    }
)
MARKS = frozenset({"VIRAMA", "ANUSVARA", "NUKTA", "CANDRABINDU", "VISARGA", "AVAGRAHA"})
VOWELS = frozenset("aeiouy")
SAME_SOUND = (
    *(("ph", "f"), ("th", "t"), ("ch", "k"), ("kh", "k"), ("sh", "s"), ("c", "k")),
    *(("q", "k"), ("z", "s"), ("w", "v"), ("x", "ks"), ("j", "g")),
)
SPELT_OUT = 0.75  # how alike two names' consonants must be
SHORTEST = 5  # consonants: shorter names (サザンカ, বেগুন) are often where the Latin came from


def _consonants(word: str) -> str:
    return "".join(ch for ch in word.lower() if ch.isalpha() and ch not in VOWELS)


def _tidy(skeleton: str) -> str:
    for a, b in SAME_SOUND:
        skeleton = skeleton.replace(a, b)
    out: list[str] = []
    for ch in skeleton:  # a doubled consonant counts once
        if not out or out[-1] != ch:
            out.append(ch)
    return "".join(out)


def latin_skeleton(text: str) -> str:
    """A name's consonants in Latin letters, roughly: "हिमेंटोपस" -> "hmtps"."""
    out = []
    for ch in text:
        if ch.isascii():
            out.append(_consonants(ch))
            continue
        words = unicodedata.name(ch, "").split()
        key = next((k for k in ("LETTER", "SYLLABLE", "SIGN") if k in words), None)
        if key is None or words[0] == "COMBINING" or MARKS & set(words):
            continue
        part = [w for w in words[words.index(key) + 1 :] if w not in QUALIFIERS]
        if "WITH" in part:  # "OMICRON WITH TONOS", "L WITH STROKE"
            part = part[: part.index("WITH")]
        if not part:
            continue
        token = " ".join(part)
        if words[0] == "LATIN":  # "é", "ł", "ß" (SHARP S)
            out.append(_consonants(part[-1]))
        elif words[0] in NAMED_LETTERS:
            letters = _consonants(token)
            if token in SILENT or not letters:
                continue
            two = token.startswith(("TH", "PH", "CH", "SH", "KH", "PS", "TS"))
            out.append(letters[:2] if two else letters[:1])
        else:
            out.append(_consonants(token))
    return _tidy("".join(out))


def _letters(text: str) -> str:
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def _in_latin_letters(text: str) -> bool:
    return all("LATIN" in unicodedata.name(ch, "") for ch in text if ch.isalpha())


def spells_out(name: str, scientific: str, english: Iterable[str] = ()) -> bool:
    """Whether a name only spells out the scientific or an English name in another
    alphabet: "हिमेंटोपस हिमेंटोपस" is Himantopus himantopus, "लिटिल कॉर्मोरेंट" Little
    Cormorant. A name in Latin letters is compared with the scientific name ("Ematurga
    atomaria" in Italian), and with English ones only if it is one: many languages' names
    sound like English ones ("Weißstorch", the White Stork). Chinese characters' Unicode
    names say nothing of their sound, so Chinese never matches."""
    others = [scientific]
    if _in_latin_letters(name):
        if any(_letters(name) == _letters(e) for e in english):
            return True
    else:
        others += english
    mine = latin_skeleton(name)
    if len(mine) < SHORTEST:
        return False
    for other in others:
        theirs = _tidy(_consonants(other))
        if len(theirs) >= 3 and difflib.SequenceMatcher(None, mine, theirs).ratio() >= SPELT_OUT:
            return True
    return False


# ---- the Backbone ------------------------------------------------------------------------
@dataclass
class Backbone:
    """What matching needs from GBIF's Backbone: every accepted species' kingdom, and the
    species with each scientific name or synonym asked about."""

    kingdom: dict[int, str] = field(default_factory=dict)
    canonical: dict[int, str] = field(default_factory=dict)  # of the species asked about
    by_name: dict[str, set[int]] = field(default_factory=dict)  # lower case
    by_synonym: dict[str, set[int]] = field(default_factory=dict)

    def match(self, name: str, kingdom: str = "") -> int | None:
        """The one species with this name, else the one it's a synonym of, in the same
        kingdom; None if there's none, or more than one."""
        for table in (self.by_name, self.by_synonym):
            found = {
                k
                for k in table.get(name.lower(), ())
                if not kingdom or self.kingdom.get(k) in (kingdom, "")
            }
            if found:
                return next(iter(found)) if len(found) == 1 else None
        return None


def _backbone_rows(path: Path, member: str) -> Iterator[list[str]]:
    with zipfile.ZipFile(path) as archive, archive.open(member) as f:
        reader = csv.reader(
            io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE
        )
        yield from reader


def read_backbone(path: Path, names: set[str], keys: set[int]) -> Backbone:
    """The Backbone's accepted species, and the names asked about (lower case)."""
    backbone = Backbone()
    rows = _backbone_rows(path, "Taxon.tsv")
    header = next(rows)
    columns = ("taxonID", "acceptedNameUsageID", "taxonomicStatus", "taxonRank", "canonicalName")
    key_i, accepted_i, status_i, rank_i, name_i, kingdom_i = (
        header.index(c) for c in (*columns, "kingdom")
    )
    by_name: dict[str, set[int]] = defaultdict(set)
    synonym_of: dict[str, set[int]] = defaultdict(set)
    for row in rows:
        if len(row) <= kingdom_i:
            continue
        lower = row[name_i].lower()
        if row[status_i] == "accepted":
            if row[rank_i] != "species":
                continue
            key = int(row[key_i])
            backbone.kingdom[key] = sys.intern(row[kingdom_i])
            if lower in names:
                by_name[lower].add(key)
            if lower in names or key in keys:
                backbone.canonical[key] = row[name_i]
        elif lower in names and row[accepted_i].isdigit():
            synonym_of[lower].add(int(row[accepted_i]))
    backbone.by_name = dict(by_name)
    backbone.by_synonym = {
        name: found
        for name, species in synonym_of.items()
        if (found := {k for k in species if k in backbone.kingdom})
    }
    return backbone


def english_names(path: Path, keys: set[int]) -> dict[int, list[str]]:
    """The Backbone's English names for these species, but none from GBIF's lists named
    after a mammal family (the pack builder's FAMILY_LIST). Besides each species' French,
    German and Spanish names, their other names include local ones English books use too
    ("Harimau", the tiger in Malay): a title the same as one of those is a real local name
    (docs/36, section 13)."""
    rows = _backbone_rows(path, "VernacularName.tsv")
    header = next(rows)
    columns = ("taxonID", "vernacularName", "language", "source")
    key_i, name_i, language_i, source_i = (header.index(c) for c in columns)
    out: dict[int, list[str]] = defaultdict(list)
    for row in rows:
        english = len(row) > source_i and row[language_i] == "en" and row[key_i].isdigit()
        english = english and not FAMILY_LIST.fullmatch(row[source_i])
        if english and (key := int(row[key_i])) in keys:
            out[key].append(row[name_i])
    return dict(out)


# ---- putting them together ----------------------------------------------------------------
Name = tuple[str, str, str]  # (language, name, source)


def match_ioc(
    names: dict[str, dict[str, list[str]]], backbone: Backbone, source: str
) -> dict[int, list[Name]]:
    """The IOC list's names by Backbone species, but none for a species it has split."""
    species_of: dict[int, list[str]] = defaultdict(list)
    for species in names:
        if (key := backbone.match(species, "Animalia")) is not None:
            species_of[key].append(species)
    return {
        key: [(code, n, source) for code, ns in names[found[0]].items() for n in ns]
        for key, found in species_of.items()
        if len(found) == 1
    }


def match_col(col: ColNames, backbone: Backbone) -> dict[int, list[Name]]:
    """Catalogue of Life's names by Backbone species: its species by their scientific
    name, else by one of their synonyms."""
    key_of: dict[str, int] = {}
    for col_id, (species, kingdom) in col.species.items():
        if (key := backbone.match(species, kingdom)) is not None:
            key_of[col_id] = key
    by_synonym: dict[str, set[int]] = defaultdict(set)
    for col_id, older, kingdom in col.synonyms:
        unmatched = col_id in col.species and col_id not in key_of
        if unmatched and (key := backbone.match(older, kingdom)) is not None:
            by_synonym[col_id].add(key)
    key_of |= {col_id: next(iter(keys)) for col_id, keys in by_synonym.items() if len(keys) == 1}
    out: dict[int, list[Name]] = defaultdict(list)
    for col_id, key in key_of.items():
        out[key].extend(col.names[col_id])
    return dict(out)


def wikipedia_titles(
    titles: Iterable[tuple[int, str, str]], backbone: Backbone, english: dict[int, list[str]]
) -> tuple[dict[int, list[Name]], dict[str, int]]:
    """Wikipedia titles by species, and how many were left out in each language as only
    spelling out the scientific or an English name."""
    out: dict[int, list[Name]] = defaultdict(list)
    left_out: dict[str, int] = defaultdict(int)
    for key, code, title in titles:
        if key not in backbone.kingdom:
            continue
        if spells_out(title, backbone.canonical.get(key, ""), english.get(key, [])[:30]):
            left_out[code] += 1
        else:
            out[key].append((code, title, WIKIPEDIA_SOURCE))
    return dict(out), dict(left_out)


def _tier(source: str) -> int:
    if source.startswith("Multilingual IOC"):
        return 0
    return TIERS.get(source, 1)


def write_names(path: Path, about: dict, *sources: dict[int, list[Name]]) -> tuple[int, str]:
    """Write the names file: returns (bytes, SHA-256). The same names give the same bytes:
    no date, and no file name, in the gzip header."""
    merged: dict[int, set[Name]] = defaultdict(set)
    for source in sources:
        for key, names in source.items():
            merged[key].update(names)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as raw, gzip.GzipFile("", "wb", fileobj=raw, mtime=0) as gz:
        gz.write((json.dumps({"about": about}, ensure_ascii=False) + "\n").encode("utf-8"))
        for key in sorted(merged):
            names = sorted(merged[key], key=lambda n: (_tier(n[2]), n[0], n[2], n[1]))
            line = json.dumps({"k": key, "n": [list(n) for n in names]}, ensure_ascii=False)
            gz.write((line + "\n").encode("utf-8"))
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 24):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ioc", type=Path, required=True, help="the IOC list's multilingual .xlsx")
    parser.add_argument("--col", type=Path, required=True, help="Catalogue of Life as ColDP (.zip)")
    parser.add_argument("--wikidata", type=Path, required=True, help="folder of Wikidata's answers")
    parser.add_argument("--backbone", type=Path, required=True, help="GBIF backbone.zip")
    parser.add_argument(
        "--fetch-wikidata", action="store_true", help="ask QLever for missing answers"
    )
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "extra-names.jsonl.gz")
    args = parser.parse_args()
    started = time.perf_counter()

    def say(text: str) -> None:
        print(f"[{(time.perf_counter() - started) / 60:4.1f} min] {text}", flush=True)

    languages = region_languages()
    queries = wikidata_queries(languages)
    if args.fetch_wikidata:
        say(f"Asking Wikidata (QLever) what isn't in {args.wikidata} yet…")
        if failed := fetch_wikidata(args.wikidata, languages):
            raise SystemExit(f"QLever didn't answer: {', '.join(failed)}. Try again later.")
    if missing := [q for q in queries if not (args.wikidata / f"{q}.tsv").exists()]:
        raise SystemExit(f"No answer yet for {', '.join(missing)}: run with --fetch-wikidata")

    version, ioc = ioc_names(xlsx_rows(args.ioc))
    citation = ioc_citation(xlsx_rows(args.ioc, sheet=2), version)
    say(f"IOC list v{version}: {len(ioc):,} species")
    col = col_names(args.col, languages)
    say(f"Catalogue of Life {col.version}: {sum(map(len, col.names.values())):,} names")
    common = list(read_wikidata(args.wikidata / "common-names.tsv", languages))
    titles = [
        row for q in queries if q.startswith("labels-")
        for row in read_wikidata(args.wikidata / f"{q}.tsv", languages)
    ]  # fmt: skip
    say(f"Wikidata: {len(common):,} common names, {len(titles):,} titles")

    asked = {n.lower() for n in ioc} | {s.lower() for s, _ in col.species.values()}
    asked |= {older.lower() for _, older, _ in col.synonyms}
    keys = {k for k, _, _ in common} | {k for k, _, _ in titles}
    backbone = read_backbone(args.backbone, asked, keys)
    say(f"Backbone: {len(backbone.kingdom):,} species")
    from_ioc = match_ioc(ioc, backbone, IOC_SOURCE.format(version=version))
    from_col = match_col(col, backbone)
    from_wikidata: dict[int, list[Name]] = defaultdict(list)
    for key, code, name in common:
        if key in backbone.kingdom:
            from_wikidata[key].append((code, name, WIKIDATA_SOURCE))
    english = english_names(args.backbone, {k for k, _, _ in titles})
    from_titles, left_out = wikipedia_titles(titles, backbone, english)
    say(
        f"Matched: IOC {len(from_ioc):,} species, Catalogue of Life {len(from_col):,}, "
        f"Wikidata {len(from_wikidata):,}, Wikipedia titles {len(from_titles):,} "
        f"({sum(left_out.values()):,} titles left out as spelt-out names)"
    )
    citations = [citation, col.citation, "Wikidata, CC0"]
    about = {
        "what": "Species names in the regions' languages from sources newer than GBIF's "
        "Backbone, for the species packs (scripts/build_extra_names.py, docs/36)",
        "citation": "Names in more languages: " + "; ".join(citations) + ".",
        "credits": list(CREDITS),
        "inputs": {
            args.ioc.name: sha256(args.ioc),
            args.col.name: sha256(args.col),
            **{f"wikidata/{q}.tsv": sha256(args.wikidata / f"{q}.tsv") for q in queries},
        },
        "titles_left_out": dict(sorted(left_out.items())),
    }
    size, digest = write_names(args.out, about, from_ioc, from_col, from_wikidata, from_titles)
    say(f"Wrote {args.out}: {size / 1e6:.1f} MB, SHA-256 {digest}")


if __name__ == "__main__":
    main()
