"""Check built species packs the way Thicket will use them, before they're published.

    uv run python scripts/check_species_packs.py build/packs [--complete] [--published FILE]

Each pack is checked against manifest-3.json (size, SHA-256), then installed into a fresh
Thicket database with the app's own code (on top of the UK list, as for a UK user who
adds a region). manifest-2.json and manifest.json must list exactly the packs the older
versions know (see build_species_packs.write_manifests), and
with --complete (the workflow) every region Thicket knows must have a pack. Reports, per pack, how many species Thicket couldn't sort into one of
its categories ("Other"), how many have no English name, how many were linked to a UK
species instead of being added, and how long installing took. Exits 1 if anything is
wrong, so the workflow publishes nothing.

With --published (the workflow passes the manifest-3.json Thicket uses now), a pack with
far fewer species than its published version is a problem too: a change at GBIF once
quietly cut every big pack to 1,000 species (docs/29 step 1).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_species_packs import CREDITS, in_1_6_0  # noqa: E402
from ci_report import note, report_failures  # noqa: E402

from wildlife.data.migrate import migrate  # noqa: E402
from wildlife.data.repositories import taxa  # noqa: E402
from wildlife.domain.names import name_languages  # noqa: E402
from wildlife.domain.regions import REGIONS, UK  # noqa: E402
from wildlife.services.species_catalogue import bundled_catalogue, read_records  # noqa: E402
from wildlife.services.species_packs import read_credits  # noqa: E402

# "Other" is expected for algae, protists and bacteria (Thicket has no category for them,
# in the UK list too). An animal, plant or fungus there means a sorting rule is missing.
SORTABLE = ("Animalia", "Plantae", "Fungi")
MAX_UNSORTED = 0.02  # at most 2% of a pack's species
MIN_SPECIES = 500  # a region with fewer is suspicious (an API or boundary problem)
# ...except the tiny countries, a town or a few square miles each, and the smallest islands
# (Anguilla: 421 species in Nov 2026, Bahrain 490; Sint Maarten 711, Djibouti 720 and Qatar
# 682 get some headroom; Dec 2026, docs/29: Nauru 206, Tokelau 324, the Pitcairn Islands
# 471, Tuvalu 568 and Heard Island 582)
TINY = {
    "va": 20,
    "mc": 50,
    "sm": 100,
    "gi": 100,
    "li": 300,
    "ad": 300,
    "ai": 250,
    "sx": 400,
    "dj": 400,
    "bh": 300,
    "qa": 400,
    "nr": 100,
    "tk": 200,
    "pn": 300,
    "tv": 400,
    "hm": 400,
}
SHRINK_LIMIT = 0.8  # a pack with under 80% of its published species is suspicious


def shrunk(packs: list[dict], published: list[dict]) -> list[str]:
    """Packs with far fewer species than their published version (new regions: none)."""
    before = {p["region"]: p["species"] for p in published}
    return [
        f"{p['file']}: {p['species']:,} species, but the published pack has {before[p['region']]:,}"
        for p in packs
        if p["region"] in before and p["species"] < SHRINK_LIMIT * before[p["region"]]
    ]


def credit_problems(manifest: dict) -> list[str]:
    """The pack list's credits (docs/36, section 7) must be ones Thicket shows, GBIF's
    first: Thicket leaves out credits it can't show, and credits the packs to GBIF alone.
    Packs with names from newer sources credit those too."""
    listed = manifest.get("credits")
    if (
        not isinstance(listed, list)
        or len(read_credits(listed)) != len(listed)
        or listed[: len(CREDITS)] != list(CREDITS)
    ):
        return [f"the credits aren't ones Thicket shows, GBIF's first: {listed!r}"]
    if "extra_names_sha256" in manifest and len(listed) == len(CREDITS):
        return ["names from newer sources, but only GBIF is credited"]
    return []


def check(folder: Path, complete: bool = False, published: Path | None = None) -> list[str]:
    """Problems found (none: all good)."""
    manifest = json.loads((folder / "manifest-3.json").read_text(encoding="utf-8"))
    v2 = json.loads((folder / "manifest-2.json").read_text(encoding="utf-8"))
    older = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    problems = credit_problems(manifest)
    us = [p for p in manifest["packs"] if p["region"].startswith("us-")]
    if older["packs"] != us:
        problems.append("manifest.json isn't manifest-3.json's US states")
    known_to_1_6_0 = [p for p in manifest["packs"] if in_1_6_0(p["region"])]
    if v2["packs"] != known_to_1_6_0:
        problems.append("manifest-2.json isn't the packs Thicket 1.6.0 knows")
    if published is not None:
        before = json.loads(published.read_text(encoding="utf-8"))
        problems += shrunk(manifest["packs"], before["packs"])
    if complete:
        missing = sorted(set(REGIONS) - {UK} - {p["region"] for p in manifest["packs"]})
        if missing:
            problems.append(f"no pack for: {', '.join(missing)}")
    work = Path(tempfile.mkdtemp(prefix="wildlife-pack-check-"))
    template = work / "uk.db"
    _uk_library(template)  # once; each pack is installed into a copy of it
    for pack in manifest["packs"]:
        data = (folder / pack["file"]).read_bytes()
        if len(data) != pack["bytes"] or hashlib.sha256(data).hexdigest() != pack["sha256"]:
            problems.append(f"{pack['file']}: doesn't match manifest.json")
            continue
        records = [json.loads(line) for line in gzip.decompress(data).decode("utf-8").splitlines()]
        if len(records) != pack["species"] or len(records) < TINY.get(pack["region"], MIN_SPECIES):
            problems.append(f"{pack['file']}: {len(records)} species")
        library = work / f"{pack['region']}.db"
        shutil.copy(template, library)
        conn = sqlite3.connect(library, autocommit=True)
        try:
            conn.execute("BEGIN")
            before = conn.execute("SELECT COUNT(*) FROM taxon").fetchone()[0]
            started = time.perf_counter()
            taxa.install_pack(
                conn, records, pack["region"], pack["name"], "gbif", manifest["created"]
            )
            seconds = time.perf_counter() - started
            conn.execute("COMMIT")
            added = conn.execute("SELECT COUNT(*) FROM taxon").fetchone()[0] - before
            other, unsorted = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(t.tax_kingdom IN (?, ?, ?)), 0) FROM taxon_region r "
                "JOIN taxon t ON t.id = r.taxon_id JOIN category c ON c.id = t.category_id "
                "WHERE r.region = ? AND c.is_fallback = 1",
                (*SORTABLE, pack["region"]),
            ).fetchone()
            stored = conn.execute(
                "SELECT COUNT(*) FROM taxon_local WHERE region = ?", (pack["region"],)
            ).fetchone()[0]
        finally:
            conn.close()
        library.unlink()
        unnamed = sum(1 for r in records if not r.get("c"))
        local = sum(1 for r in records if r.get("ln"))
        n = len(records)
        problems += _shown_names(pack, records, stored)
        shown = Counter(code for r in records for code in r.get("lp", {}))
        print(
            f"{pack['name']:<22} {n:>7,} species  {added:>7,} new, {n - added:>6,} linked to UK ones  "
            f"other {other / n:5.1%} (animals, plants, fungi {unsorted / n:4.1%})  "
            f"no English name {unnamed / n:5.1%}  local names {local / n:5.1%}  "
            f"installed in {seconds:4.1f} s"
            + "".join(f"  names in {code} {k / n:5.1%}" for code, k in sorted(shown.items()))
        )
        if unsorted / n > MAX_UNSORTED:
            problems.append(
                f"{pack['file']}: {unsorted / n:.1%} of its animals, plants and fungi in 'Other'"
            )
    shutil.rmtree(work, ignore_errors=True)
    return problems


def _shown_names(pack: dict, records: list[dict], stored: int) -> list[str]:
    """Problems with the names to show in the region's languages ("lp", docs/31): only
    its own languages, never an empty name, and Thicket must have kept them."""
    problems = []
    languages = set(name_languages(pack["region"]))
    shown = [(code, name) for r in records for code, name in r.get("lp", {}).items()]
    if stray := sorted({code for code, _ in shown} - languages):
        problems.append(f"{pack['file']}: names to show in {', '.join(stray)}, not its languages")
    if any(not isinstance(name, str) or not name.strip() for _, name in shown):
        problems.append(f"{pack['file']}: an empty name to show")
    if shown and not stored:
        problems.append(f"{pack['file']}: Thicket kept none of its names to show")
    return problems


def _uk_library(path: Path) -> None:
    """A Thicket database with the UK list installed, as a UK user has."""
    uk_path, uk_info = bundled_catalogue()
    conn = sqlite3.connect(path, autocommit=True)
    try:
        migrate(conn)
        conn.execute("BEGIN")
        taxa.install_catalogue(conn, read_records(uk_path), version=uk_info["version"])
        conn.execute("COMMIT")
    finally:
        conn.close()


def main() -> int:
    args = sys.argv[2:]
    published = Path(args[args.index("--published") + 1]) if "--published" in args else None
    problems = check(Path(sys.argv[1]), complete="--complete" in args, published=published)
    for p in problems:
        print(f"PROBLEM: {p}")
        note("Species pack check", f"E {p}")  # a public note on GitHub's run page
    print("Species packs: " + ("FAILED" if problems else "OK"))
    return 1 if problems else 0


if __name__ == "__main__":
    report_failures(lambda: sys.exit(main()), "Checking the species packs failed")
