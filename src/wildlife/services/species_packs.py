"""Species packs to download: which regions are offered, and getting one safely.

docs/16-regions-plan.md, step 3. The packs are built and published by GitHub
(.github/workflows/species-packs.yml). manifest.json, in Thicket's "species-packs"
release, lists each pack with its address, size and SHA-256, and whose data the packs
hold (docs/36, section 7). A pack is offered only if its address is a release file of
Thicket's GitHub account, and installed only if it matches, and only while "Allow online
features" is on. Everything goes through services/online.py, which only connects to its
approved hosts.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass

from wildlife.domain.errors import OnlineServiceError, WildlifeError
from wildlife.domain.regions import REGIONS
from wildlife.services import online
from wildlife.services.settings import SettingsService
from wildlife.services.species_catalogue import SpeciesCatalogue

log = logging.getLogger(__name__)
# manifest-3.json lists every pack (from 1.6.1, which skips any region it doesn't know,
# so later packs can join it); manifest-2.json the ones 1.6.0 knows (Europe without
# Russia, Turkey and the Caucasus, and the US); manifest.json only the US states, for
# older versions still.
MANIFEST_URL = (
    "https://github.com/nevermore1983/Thicket/releases/download/species-packs/manifest-3.json"
)
FORMAT = 1  # the newest manifest format this version understands
# Where packs may come from: a release file of Thicket's GitHub account (docs/35-tidy-up-
# plan.md, section 3). Any of its repositories, so that older versions still get packs if
# the repository is renamed again (GitHub forwards the old addresses). No "." or ".."
# parts, no %-escapes, no ?query or #part.
_PART = r"[A-Za-z0-9_-][A-Za-z0-9._-]*"
RELEASE_FILE = re.compile(
    rf"https://github\.com/nevermore1983/{_PART}/releases/download/{_PART}/{_PART}"
)
MAX_PACK = 30 * 1024 * 1024  # the biggest pack, Brazil's, is ~5 MB (Dec 2026)
# The pack list's credits (docs/36, section 7): at most this many, each this long at most
MAX_CREDITS = 10
MAX_CREDIT = 200
Progress = Callable[[str, float], None]


class PackError(WildlifeError):
    """A species pack couldn't be fetched or installed. Nothing was changed."""


@dataclass(frozen=True, slots=True)
class Pack:
    region: str  # 'fr', 'us-ca'
    name: str  # 'California'
    species: int
    bytes: int
    sha256: str
    url: str
    version: str  # the manifest's date
    credits: tuple[str, ...] = ()  # whose data it holds: none for GBIF's alone, as before


class SpeciesPacks:
    def __init__(
        self,
        catalogue: SpeciesCatalogue,
        settings: SettingsService,
        fetch: online.Fetch = online.fetch,
    ) -> None:
        self._catalogue, self._settings, self._fetch = catalogue, settings, fetch
        self._offered: list[Pack] | None = None

    def offered(self, refresh: bool = False) -> list[Pack]:
        """The packs Thicket can download, by name. Needs online features."""
        if self._offered is not None and not refresh:
            return self._offered
        self._need_online()
        try:
            manifest = json.loads(self._fetch(MANIFEST_URL).decode("utf-8"))
        except OnlineServiceError as exc:
            raise PackError(
                f"Couldn't get the list of species packs. {exc.user_message}", detail=str(exc)
            ) from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PackError("The list of species packs couldn't be read.", detail=str(exc)) from exc
        if not isinstance(manifest, dict) or not isinstance(manifest.get("format"), int):
            raise PackError("The list of species packs couldn't be read.")
        if manifest["format"] > FORMAT:
            raise PackError(
                "These species packs need a newer version of Thicket. Please update Thicket."
            )
        credits = read_credits(manifest.get("credits"))
        packs = []
        for p in manifest.get("packs", []):
            try:
                packs.append(
                    Pack(
                        p["region"],
                        p["name"],
                        int(p["species"]),
                        int(p["bytes"]),
                        p["sha256"],
                        p["url"],
                        manifest.get("created", ""),
                        credits,
                    )
                )
            except (KeyError, TypeError, ValueError):
                log.warning("Skipped a species pack the list describes badly: %r", p)
                continue
            if packs[-1].region not in REGIONS:  # added after this version: it needs an update
                log.info(
                    "Skipped the %s pack: a region this version doesn't know", packs.pop().name
                )
            elif not RELEASE_FILE.fullmatch(packs[-1].url):
                pack = packs.pop()
                log.warning(
                    "Skipped the %s pack: its address isn't a Thicket release file: %s",
                    pack.name,
                    pack.url,
                )
        self._offered = sorted(packs, key=lambda p: p.name)
        return self._offered

    def install(self, pack: Pack, progress: Progress = lambda s, f: None) -> int:
        """Download, check and install a pack. Safe to run on a worker thread. Returns
        the number of species in it. Raises PackError (nothing changed) if anything's
        wrong: no internet, a different file than the list says, or a damaged one."""
        self._need_online()
        progress(f"Downloading the {pack.name} species pack", 0.0)
        try:
            data = self._fetch(pack.url) if pack.bytes <= MAX_PACK else b""
        except OnlineServiceError as exc:
            raise PackError(
                f"Couldn't download the {pack.name} species pack. {exc.user_message}",
                detail=str(exc),
            ) from exc
        if len(data) != pack.bytes or hashlib.sha256(data).hexdigest() != pack.sha256:
            raise PackError(
                f"The {pack.name} species pack didn't match its checksum, so it wasn't "
                "installed. Try again later.",
                detail=f"{len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()}",
            )
        records = _records(data, pack)
        progress(f"Installing {pack.species:,} species", 0.1)
        n = self._catalogue.install_pack(
            records,
            pack.region,
            pack.name,
            pack.version,
            lambda step, f: progress(step, 0.1 + 0.9 * f),
            pack.credits,
        )
        log.info("Species pack %s (%s) installed: %s species", pack.name, pack.version, f"{n:,}")
        return n

    def _need_online(self) -> None:
        if not self._settings.current.allow_online:
            raise PackError(
                "Species packs are downloaded from the internet. Turn on "
                "“Allow online features” in Settings first."
            )


def read_credits(listed: object) -> tuple[str, ...]:
    """The pack list's credits: short plain texts, shown in Settings as they are ("GBIF.org
    and the GBIF Backbone Taxonomy, CC BY 4.0", ...). Anything else, none: the packs are
    then credited to GBIF, as before 1.17.0."""
    if listed is None:
        return ()
    if (
        isinstance(listed, list)
        and 0 < len(listed) <= MAX_CREDITS
        and all(
            isinstance(c, str)
            and c.strip()
            and len(c) <= MAX_CREDIT
            and c.isprintable()
            and not {"<", ">"} & set(c)  # never markup
            for c in listed
        )
    ):
        return tuple(c.strip() for c in listed)
    log.warning("Left out the pack list's credits, which aren't short plain texts: %r", listed)
    return ()


def _records(data: bytes, pack: Pack) -> list[dict]:
    """The pack's species, each checked before anything is installed."""
    try:
        records = [json.loads(line) for line in gzip.decompress(data).decode("utf-8").splitlines()]
    except (OSError, EOFError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PackError(f"The {pack.name} species pack is damaged.", detail=str(exc)) from exc
    for rec in records:
        if not (
            isinstance(rec, dict)
            and str(rec.get("k", "")).startswith("gbif:")
            and isinstance(rec.get("s"), str)
            and rec.get("r") in ("species", "subspecies")
        ):
            raise PackError(f"The {pack.name} species pack is damaged.", detail=repr(rec)[:200])
    return records
