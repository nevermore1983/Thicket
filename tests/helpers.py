"""Test data and helpers shared by the test files: import them with `from helpers import ...`."""

from __future__ import annotations

import os
import struct
from datetime import date
from pathlib import Path

from wildlife.context import AppContext

TODAY = date(2026, 10, 11)


def time_limit(seconds: float) -> float:
    """The most a timed step may take: as given on your PC, four times that on GitHub, whose
    shared machines are sometimes half as fast (that stopped 1.21.0's first release run)."""
    return seconds * 4 if os.environ.get("CI") else seconds


# A miniature catalogue in the same format as the bundled UKSI file.
_L_BIRD = ["Animalia", "Chordata", "Aves", "Passeriformes"]
MINI_CATALOGUE = [
    {"k": "K1", "r": "kingdom", "s": "Animalia", "l": ["Animalia"]},
    {
        "k": "B0",
        "p": "K1",
        "r": "genus",
        "s": "Larus",
        "c": "Gull",
        "en": ["Seagull"],
        "l": ["Animalia", "Chordata", "Aves", "Charadriiformes", "Laridae"],
        "pr": 3,
    },
    {
        "k": "B1",
        "p": "B0",
        "r": "species",
        "s": "Larus argentatus",
        "c": "Herring Gull",
        "l": ["Animalia", "Chordata", "Aves", "Charadriiformes", "Laridae"],
        "pr": 9,
    },
    {
        "k": "R1",
        "p": "K1",
        "r": "species",
        "s": "Erithacus rubecula",
        "c": "Robin",
        "en": ["Redbreast", "European Robin"],
        "l": [*_L_BIRD, "Muscicapidae"],
        "pr": 10,
    },
    {
        "k": "R2",
        "p": "K1",
        "r": "species",
        "s": "Turdus migratorius",
        "c": "American Robin",
        "l": [*_L_BIRD, "Turdidae"],
        "pr": 6,
    },
    {
        "k": "W1",
        "p": "K1",
        "r": "species",
        "s": "Motacilla alba",
        "c": "Pied Wagtail",
        "l": [*_L_BIRD, "Motacillidae"],
        "pr": 10,
    },
    {
        "k": "W2",
        "p": "W1",
        "r": "subspecies",
        "s": "Motacilla alba yarrellii",
        "c": "Pied Wagtail (yarrellii)",
        "l": [*_L_BIRD, "Motacillidae"],
        "pr": 5,
    },
    {
        "k": "D1",
        "p": "K1",
        "r": "species",
        "s": "Sympetrum striolatum",
        "c": "Common Darter",
        "l": ["Animalia", "Arthropoda", "Insecta", "Odonata", "Libellulidae"],
        "pr": 10,
    },
    {
        "k": "P1",
        "p": "K1",
        "r": "species",
        "s": "Aglais io",
        "c": "Peacock",
        "l": ["Animalia", "Arthropoda", "Insecta", "Lepidoptera", "Nymphalidae"],
        "pr": 10,
    },
    {
        "k": "M1",
        "p": "K1",
        "r": "species",
        "s": "Vulpes vulpes",
        "c": "Red Fox",
        "l": ["Animalia", "Chordata", "Mammalia", "Carnivora", "Canidae"],
        "pr": 10,
    },
    {
        "k": "X1",
        "p": "K1",
        "r": "species",
        "s": "Beetlus obscurus",
        "l": ["Animalia", "Arthropoda", "Insecta", "Coleoptera", "Carabidae"],
        "pr": 0,
    },
    # Names that test matching: a subgenus, a renamed butterfly, a reptile
    {
        "k": "H1",
        "p": "K1",
        "r": "species",
        "s": "Deraeocoris (Deraeocoris) flavilinea",
        "l": ["Animalia", "Arthropoda", "Insecta", "Hemiptera", "Miridae"],
    },
    {
        "k": "F1",
        "p": "K1",
        "r": "species",
        "s": "Speyeria aglaja",
        "c": "Dark Green Fritillary",
        "l": ["Animalia", "Arthropoda", "Insecta", "Lepidoptera", "Nymphalidae"],
        "pr": 8,
    },
    {
        "k": "L1",
        "p": "K1",
        "r": "species",
        "s": "Zootoca vivipara",
        "c": "Common Lizard",
        "l": ["Animalia", "Chordata", "Reptilia", "Squamata", "Lacertidae"],
        "pr": 8,
    },
    {  # Prunella is a bird genus (Dunnock) and a plant genus (Selfheal)
        "k": "U0",
        "p": "K1",
        "r": "genus",
        "s": "Prunella",
        "l": ["Animalia", "Chordata", "Aves", "Passeriformes", "Prunellidae"],
    },
    # The species in the spec's scenarios (S1 Goldfinch, S2 Grey Heron, S4 Kingfisher,
    # S7 Ruddy Darter mistaken for Common Darter)
    {
        "k": "S1",
        "p": "K1",
        "r": "species",
        "s": "Carduelis carduelis",
        "c": "Goldfinch",
        "l": [*_L_BIRD, "Fringillidae"],
        "pr": 10,
    },
    {
        "k": "S2",
        "p": "K1",
        "r": "species",
        "s": "Ardea cinerea",
        "c": "Grey Heron",
        "l": ["Animalia", "Chordata", "Aves", "Pelecaniformes", "Ardeidae"],
        "pr": 10,
    },
    {
        "k": "S4",
        "p": "K1",
        "r": "species",
        "s": "Alcedo atthis",
        "c": "Kingfisher",
        "l": ["Animalia", "Chordata", "Aves", "Coraciiformes", "Alcedinidae"],
        "pr": 10,
    },
    {
        "k": "S7",
        "p": "K1",
        "r": "species",
        "s": "Sympetrum sanguineum",
        "c": "Ruddy Darter",
        "l": ["Animalia", "Arthropoda", "Insecta", "Odonata", "Libellulidae"],
        "pr": 9,
    },
    # Plants and fungi
    {"k": "K2", "r": "kingdom", "s": "Plantae", "l": ["Plantae"]},
    {"k": "K3", "r": "kingdom", "s": "Fungi", "l": ["Fungi"]},
    {
        "k": "V0",
        "p": "K2",
        "r": "genus",
        "s": "Prunella",
        "l": ["Plantae", None, "Magnoliopsida", "Lamiales", "Lamiaceae"],
    },
    {
        "k": "V1",
        "p": "V0",
        "r": "species",
        "s": "Prunella vulgaris",
        "c": "Selfheal",
        "l": ["Plantae", None, "Magnoliopsida", "Lamiales", "Lamiaceae"],
        "pr": 9,
    },
    {
        "k": "V2",
        "p": "K2",
        "r": "species",
        "s": "Rubus fruticosus",
        "c": "Bramble",
        "l": ["Plantae", None, "Magnoliopsida", "Rosales", "Rosaceae"],
        "pr": 9,
    },
    {
        "k": "V3",
        "p": "K2",
        "r": "species",
        "s": "Potentilla anserina",
        "c": "Silverweed",
        "sy": ["Argentina anserina"],
        "l": ["Plantae", None, "Magnoliopsida", "Rosales", "Rosaceae"],
        "pr": 5,
    },
    {
        "k": "G1",
        "p": "K3",
        "r": "species",
        "s": "Amanita muscaria",
        "c": "Fly Agaric",
        "l": ["Fungi", "Basidiomycota", "Agaricomycetes", "Agaricales", "Amanitaceae"],
        "pr": 7,
    },
    {
        "k": "G2",
        "p": "K3",
        "r": "species",
        "s": "Xanthoria parietina",
        "c": "Common Orange Lichen",
        "l": ["Fungi", "Ascomycota", "Lecanoromycetes", "Teloschistales", "Teloschistaceae"],
        "pr": 7,
    },
]


def taxon_id(ctx: AppContext, scientific_name: str) -> int:
    with ctx.db.connection() as conn:
        return conn.execute(
            "SELECT id FROM taxon WHERE scientific_name = ?", (scientific_name,)
        ).fetchone()[0]


# iNaturalist's export columns, in its order. Test rows are invented: never real records.
INAT_COLUMNS = [
    "id",
    "uuid",
    "observed_on_string",
    "observed_on",
    "time_observed_at",
    "time_zone",
    "user_id",
    "user_login",
    "user_name",
    "created_at",
    "updated_at",
    "quality_grade",
    "license",
    "url",
    "image_url",
    "sound_url",
    "tag_list",
    "description",
    "num_identification_agreements",
    "num_identification_disagreements",
    "captive_cultivated",
    "oauth_application_id",
    "place_guess",
    "latitude",
    "longitude",
    "positional_accuracy",
    "private_place_guess",
    "private_latitude",
    "private_longitude",
    "public_positional_accuracy",
    "geoprivacy",
    "taxon_geoprivacy",
    "coordinates_obscured",
    "positioning_method",
    "positioning_device",
    "species_guess",
    "scientific_name",
    "common_name",
    "iconic_taxon_name",
    "taxon_id",
]


def inat_row(n: int, scientific: str = "Erithacus rubecula", **kw) -> dict[str, str]:
    """An invented iNaturalist row (observation id 1000 + n) seen at a park in May 2026."""
    row = dict.fromkeys(INAT_COLUMNS, "")
    row.update(
        id=str(1000 + n),
        observed_on_string="2026-05-03 07:40:12",
        observed_on="2026-05-03",
        time_observed_at="2026-05-03 06:40:12 UTC",
        time_zone="London",
        updated_at="2026-05-04 10:00:00 UTC",
        quality_grade="research",
        url=f"https://www.inaturalist.org/observations/{1000 + n}",
        image_url=f"https://inaturalist-open-data.s3.amazonaws.com/photos/{5000 + n}/medium.jpg",
        captive_cultivated="false",
        place_guess="Test Park, Testshire, UK",
        latitude="51.5",
        longitude="-0.12",
        positional_accuracy="12",
        coordinates_obscured="false",
        scientific_name=scientific,
        iconic_taxon_name="Aves",
    )
    row.update({k: str(v) for k, v in kw.items()})
    return row


def inat_csv(rows: list[dict[str, str]]) -> str:
    import csv
    import io

    out = io.StringIO()
    writer = csv.DictWriter(out, INAT_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def jpeg_with_gps(path, colour=(30, 120, 60), lat=(51, 30, 0), lon=(0, 7, 0), taken=None):
    """A small JPEG whose EXIF says where (north and west) and, optionally, when it was
    taken ('2026:10:10 09:00:00')."""
    from PIL import Image

    exif = Image.Exif()
    exif[0x010F] = "TestCam"
    if taken:
        exif.get_ifd(0x8769)[0x9003] = taken  # DateTimeOriginal
    gps = exif.get_ifd(0x8825)
    gps.update({1: "N", 2: tuple(float(x) for x in lat), 3: "W", 4: tuple(float(x) for x in lon)})
    Image.new("RGB", (64, 48), colour).save(path, "JPEG", exif=exif, quality=90)
    return path


# A made-up species pack for California, in GBIF pack format (tests of regions and packs).
# Some species are in MINI_CATALOGUE too (linked, not copied); some only here.
_BIRD = ["Animalia", "Chordata", "Aves", "Passeriformes"]
US_PACK = [
    # In the UK list too, under another key: linked, not copied
    {
        "k": "gbif:5219243",
        "r": "species",
        "s": "Vulpes vulpes",
        "c": "Red Fox",
        "l": ["Animalia", "Chordata", "Mammalia", "Carnivora", "Canidae"],
        "pr": 500,
    },
    {
        "k": "gbif:9504470",
        "r": "species",
        "s": "Turdus migratorius",
        "c": "American Robin",
        "l": [*_BIRD, "Turdidae"],
        "pr": 9000,
    },
    {
        "k": "gbif:2481139",
        "r": "species",
        "s": "Larus argentatus",
        "c": "American Herring Gull",
        "l": ["Animalia", "Chordata", "Aves", "Charadriiformes", "Laridae"],
        "pr": 300,
    },
    # Only in the US
    {
        "k": "gbif:2490384",
        "r": "species",
        "s": "Cardinalis cardinalis",
        "c": "Northern Cardinal",
        "en": ["Redbird"],
        "l": [*_BIRD, "Cardinalidae"],
        "pr": 8000,
    },
    {
        "k": "gbif:5133088",
        "r": "species",
        "s": "Danaus plexippus",
        "c": "Monarch",
        "l": ["Animalia", "Arthropoda", "Insecta", "Lepidoptera", "Nymphalidae"],
        "pr": 4000,
    },
]


# A made-up pack for France: English names shown (the UK's where it has the species),
# French names searchable ("ln", docs/23-europe-packs-plan.md) and shown if chosen ("lp",
# docs/31-local-names-plan.md)
FRANCE_PACK = [
    {
        "k": "gbif:2492462",
        "r": "species",
        "s": "Erithacus rubecula",
        "c": "Robin",
        "ln": ["Rougegorge familier"],
        "lp": {"fr": "Rougegorge familier"},
        "l": [*_BIRD, "Muscicapidae"],
        "pr": 9000,
    },
    {
        "k": "gbif:2492546",
        "r": "species",
        "s": "Phoenicurus ochruros",
        "c": "Black Redstart",
        "ln": ["Rougequeue noir"],
        "lp": {"fr": "Rougequeue noir"},
        "l": [*_BIRD, "Muscicapidae"],
        "pr": 6000,
    },
    {
        "k": "gbif:5219243",
        "r": "species",
        "s": "Vulpes vulpes",
        "c": "Red Fox",
        "ln": ["Renard roux"],
        "lp": {"fr": "Renard roux"},
        "l": ["Animalia", "Chordata", "Mammalia", "Carnivora", "Canidae"],
        "pr": 700,
    },
]


def serve_packs(ctx, packs: list[tuple[str, str, list[dict]]]) -> list[str]:
    """Make ctx.species_packs fetch from a pretend internet offering these packs, each
    (region, name, records) (never the real internet). Returns the urls asked for."""
    import gzip
    import hashlib
    import json

    from wildlife.services.species_packs import MANIFEST_URL

    base = "https://github.com/nevermore1983/Thicket/releases/download/packs-test/"
    served: dict[str, bytes] = {}
    listed = []
    for region, name, records in packs:
        data = gzip.compress("".join(json.dumps(r) + "\n" for r in records).encode("utf-8"))
        url = f"{base}{region}.jsonl.gz"
        served[url] = data
        listed.append(
            {
                "region": region,
                "name": name,
                "file": f"{region}.jsonl.gz",
                "species": len(records),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "url": url,
            }
        )
    manifest = {"format": 1, "created": "2026-10-18", "packs": listed}
    served[MANIFEST_URL] = json.dumps(manifest).encode("utf-8")
    asked: list[str] = []

    def fetch(url: str) -> bytes:
        asked.append(url)
        return served[url]

    ctx.species_packs._fetch = fetch
    return asked


def serve_us_pack(ctx, records=None) -> list[str]:
    """One pack on offer, California, built from US_PACK (see serve_packs)."""
    return serve_packs(ctx, [("us-ca", "California", records or US_PACK)])


# ---- eBird: invented rows of its two exports (Download My Data, a life list) ----------
EBIRD_FULL = [
    "Submission ID", "Common Name", "Scientific Name", "Taxonomic Order", "Count",
    "State/Province", "County", "Location ID", "Location", "Latitude", "Longitude", "Date",
    "Time", "Protocol", "Duration (Min)", "All Obs Reported", "Distance Traveled (km)",
    "Area Covered (ha)", "Number of Observers", "Breeding Code", "Observation Details",
    "Checklist Comments", "ML Catalog Numbers",
]  # fmt: skip
EBIRD_LIFE = [
    "Row #", "Taxon Order", "Category", "Common Name", "Scientific Name", "Count", "Location",
    "S/P", "Date", "LocID", "SubID", "Exotic", "Countable",
]  # fmt: skip


def ebird_table(columns: list[str], rows: list[dict]) -> str:
    """An eBird CSV with these columns: EBIRD_FULL or EBIRD_LIFE."""
    import csv
    import io

    out = io.StringIO()
    writer = csv.DictWriter(out, columns, lineterminator="\n", restval="")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def ebird_full_row(**kw) -> dict:
    """An invented checklist row from Download My Data: a Robin at a made-up park."""
    row = {
        "Submission ID": "S100",
        "Common Name": "European Robin",
        "Scientific Name": "Erithacus rubecula",
        "Count": "2",
        "Location": "Invented Park",
        "Latitude": "52.1234567",
        "Longitude": "-1.7654321",
        "Date": "2026-05-03",
        "Time": "07:45 AM",
        "Protocol": "eBird - Stationary Count",
    }
    row.update(kw)
    return row


def ebird_life_row(**kw) -> dict:
    """An invented life-list row: the first Robin, at a made-up personal location."""
    row = {
        "Row #": "1",
        "Category": "species",
        "Common Name": "European Robin",
        "Scientific Name": "Erithacus rubecula",
        "Count": "1",
        "Location": "Somewhere, England, GB (52.123, -1.765)",
        "Date": "03 May 2026",
        "SubID": "S100",
        "Countable": "1",
    }
    row.update(kw)
    return row


def wav(path: Path, contents: bytes = b"\1\0" * 800, note: str = "") -> Path:
    """A small WAV file, with an AudioMoth-style note inside if given."""
    info = note.encode() + b"\0"
    info += b"\0" * (len(info) % 2)
    listed = b"INFOICMT" + struct.pack("<I", len(info)) + info if note else b""
    parts = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16)
    if listed:
        parts += b"LIST" + struct.pack("<I", len(listed)) + listed
    parts += b"data" + struct.pack("<I", len(contents)) + contents
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(parts)) + b"WAVE" + parts)
    return path
