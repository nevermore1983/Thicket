"""The offline world map's tiles (docs/33-offline-world-map-plan.md, section 7).

scripts/build_world_map.py makes them from Natural Earth's maps, into one MBTiles file in
assets/world/: SQLite, one row per tile, each a gzipped Mapbox vector tile. The map page
asks for them as wildlife://app/world/{z}/{x}/{y}.pbf, and the scheme handler (scheme.py)
answers with WorldTiles.tile().
"""

from __future__ import annotations

import functools
import gzip
import sqlite3
import threading
from pathlib import Path

MAX_ZOOM = 7  # the deepest level in the file: the map enlarges it beyond


class WorldTiles:
    """Reads tiles from one MBTiles file, opened read-only the first time it's needed."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._db: sqlite3.Connection | None = None
        self._lock = threading.Lock()  # one connection, so one question at a time

    def tile(self, z: int, x: int, y: int) -> bytes | None:
        """Tile (z, x, y), unzipped: b"" for open sea (a tile that isn't stored), None
        for one the map can't have. MBTiles counts rows from the bottom of the map."""
        if not (0 <= z <= MAX_ZOOM and 0 <= x < 2**z and 0 <= y < 2**z):
            return None
        with self._lock:
            if self._db is None:
                # immutable: the file never changes while Thicket runs, so SQLite needn't lock it
                uri = f"{self.path.as_uri()}?mode=ro&immutable=1"
                self._db = sqlite3.connect(uri, uri=True, check_same_thread=False)
            row = self._db.execute(
                "SELECT tile_data FROM tiles WHERE zoom_level = ? AND tile_column = ? AND tile_row = ?",
                (z, x, (1 << z) - 1 - y),
            ).fetchone()
        return gzip.decompress(row[0]) if row else b""


@functools.cache
def world_tiles(path: Path) -> WorldTiles:
    """The tiles in the file at `path`: one reader per file, kept while Thicket runs."""
    return WorldTiles(path)
