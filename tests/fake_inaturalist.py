"""A pretend iNaturalist, for the tests of downloading photos and recordings."""

from __future__ import annotations

import io
import json
import re

from PIL import Image

from helpers import inat_csv, wav
from wildlife.domain.errors import OnlineServiceError
from wildlife.services.online import is_allowed

SITE = "https://static.inaturalist.org"


class FakeInternet:
    """Answers as iNaturalist would, and remembers what was asked for. By default,
    observation 1001 has photos 10011 and 10012, and no recordings."""

    def __init__(self, tmp_path):
        self.asked: list[str] = []
        self.api_works = True
        self.photos: dict[int, list] = {}  # observation -> photo numbers (or whole entries)
        self.sounds: dict[int, list] = {}
        self.contents: dict[str, bytes] = {}  # address, up to any "?" -> what's there
        self.broken: set[str] = set()  # addresses that fail
        self._wav = tmp_path / "served.wav"

    @property
    def downloads(self) -> list[str]:
        """The numbers of the files asked for."""
        return [m[1] for u in self.asked if (m := re.search(r"/(?:photos|sounds)/(\d+)", u))]

    def __call__(self, url: str) -> bytes:
        assert is_allowed(url), url
        self.asked.append(url)
        if url.startswith("https://api.inaturalist.org/"):
            return self._api(url)
        plain = url.split("?")[0]
        if plain in self.broken:
            raise OnlineServiceError("The website said no (404).")
        if plain in self.contents:
            return self.contents[plain]
        number = int(re.search(r"/(\d+)", plain)[1])
        if "/sounds/" in plain:
            return wav(self._wav, number.to_bytes(4, "little") * 200).read_bytes()
        out = io.BytesIO()
        Image.new("RGB", (40, 30), "green").save(out, "JPEG", comment=str(number))
        return out.getvalue()

    def _api(self, url: str) -> bytes:
        if not self.api_works:
            raise OnlineServiceError("Couldn't connect.")
        ids = [int(i) for i in url.split("id=")[1].split("&")[0].split(",")]
        assert len(ids) <= 100
        results = []
        for i in ids:
            photos = self.photos.get(i, [i * 10 + 1, i * 10 + 2])
            sounds = self.sounds.get(i, [])
            results.append(
                {
                    "id": i,
                    "photos": [
                        {"id": p, "url": f"{SITE}/photos/{p}/square.jpg"}
                        if isinstance(p, int)
                        else p
                        for p in photos
                    ],
                    "sounds": [
                        {"id": n, "file_url": f"{SITE}/sounds/{n}.wav?1798304958", "hidden": False}
                        if isinstance(n, int)
                        else n
                        for n in sounds
                    ],
                }
            )
        return json.dumps({"results": results}).encode()


def connect_to(ctx, internet) -> None:
    ctx.inaturalist._fetch = internet
    ctx.inaturalist._pause = lambda seconds: None
    ctx.sounds._length_of = lambda _path: 1234  # the real reader has tests of its own
    ctx.sounds.check_ready = lambda: None


def import_rows(ctx, tmp_path, *rows):
    path = tmp_path / "observations-1.csv"
    path.write_text(inat_csv(list(rows)), encoding="utf-8")
    return ctx.inaturalist.run(ctx.inaturalist.preview(path))


def photos(ctx, sighting_id) -> list[str]:
    return [p.original_name for p in ctx.photos.for_sighting(sighting_id)]


def sounds(ctx, sighting_id) -> list[str]:
    return [s.original_name for s in ctx.sounds.for_sighting(sighting_id)]


def stop_after(n: int):
    """A `cancelled` that says yes from the (n + 1)th time it's asked."""
    asked = iter(range(n))
    return lambda: next(asked, None) is None
