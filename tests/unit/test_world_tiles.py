"""The offline map's tiles as built: src/wildlife/ui/web/assets/world/world.mbtiles.

scripts/build_world_map.py makes the file from Natural Earth's maps (docs/33, section 7; docs/37),
and tests/unit/test_build_world_map.py tests how. These tests read the file itself, with
the tests' own tile reader.
"""

import gzip
import json
import math
import sqlite3
from contextlib import closing
from itertools import pairwise
from pathlib import Path

import pytest

from tile_reader import read_tile
from wildlife.domain.regions import REGIONS

TILES = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "wildlife"
    / "ui"
    / "web"
    / "assets"
    / "world"
    / "world.mbtiles"
)
EXTENT, MAX_ZOOM = 4096, 7
VIEW = (700, 440)  # pixels: a little less than the map in Thicket's smallest window


@pytest.fixture(scope="module")
def db():
    with closing(sqlite3.connect(f"{TILES.as_uri()}?mode=ro", uri=True)) as connection:
        yield connection


def stored(db, z, x, y):
    """Tile (z, x, y) read back, or None for open sea. MBTiles rows count from the bottom."""
    row = db.execute(
        "SELECT tile_data FROM tiles WHERE zoom_level = ? AND tile_column = ? AND tile_row = ?",
        (z, x, (1 << z) - 1 - y),
    ).fetchone()
    return None if row is None else read_tile(gzip.decompress(row[0]))


def world(lon, lat):
    """Longitude and latitude as world units, 0 to 1 across and down (Web Mercator)."""
    lat = math.radians(lat)
    return (lon + 180) / 360, (1 - math.log(math.tan(lat) + 1 / math.cos(lat)) / math.pi) / 2


def meets(a, b, x0, y0, x1, y1):
    """Whether the edge from a to b touches the rectangle (Liang-Barsky)."""
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    start, end = 0.0, 1.0
    for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
        if p == 0:
            if q < 0:
                return False
        elif p < 0:
            start = max(start, q / p)
        else:
            end = min(end, q / p)
    return start <= end


def land_in(layer, x0, y0, x1, y1):
    """Whether any land is in the rectangle, in tile units."""
    rings = [ring for feature in layer["features"] for ring in feature["parts"]]
    if any(meets(a, b, x0, y0, x1, y1) for ring in rings for a, b in pairwise(ring)):
        return True
    # No coast crosses it, so it's all land or all sea: is its middle inside the land?
    # (Counting the outlines crossed going east: an odd number means inside. A hole's
    # outline counts too, so a lake's hole in the land is sea.)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    crossed = sum(
        1
        for ring in rings
        for (ax, ay), (bx, by) in pairwise(ring)
        if (ay > my) != (by > my) and mx < ax + (my - ay) * (bx - ax) / (by - ay)
    )
    return crossed % 2 == 1


def shows_land(db, lat, lon, zoom):
    """Whether the map, opened on (lat, lon) at this zoom, shows any land.

    MapLibre draws a zoom between levels with the level below's tiles, and enlarges level 7's
    beyond it. The view can reach past the 180° line, where the map's other edge carries on."""
    z = min(math.floor(zoom), MAX_ZOOM)
    n = 2**z
    cx, cy = world(lon, lat)
    half_width, half_height = (side / 2 / (512 * 2**zoom) for side in VIEW)
    left, right = (cx - half_width) * n, (cx + half_width) * n  # in tiles
    top, bottom = max(0.0, cy - half_height) * n, min(1.0, cy + half_height) * n
    for tx in range(math.floor(left), math.floor(right) + 1):
        for ty in range(math.floor(top), min(n - 1, math.floor(bottom)) + 1):
            tile = stored(db, z, tx % n, ty)
            if tile is None or "land" not in tile:
                continue
            # the view, in this tile's units, and only where it's over this tile
            x0, x1 = max(0.0, (left - tx) * EXTENT), min(EXTENT, (right - tx) * EXTENT)
            y0, y1 = max(0.0, (top - ty) * EXTENT), min(EXTENT, (bottom - ty) * EXTENT)
            if land_in(tile["land"], x0, y0, x1, y1):
                return True
    return False


def test_the_tiles_cover_every_level_with_all_five_layers(db):
    metadata = dict(db.execute("SELECT name, value FROM metadata"))
    levels = dict(db.execute("SELECT zoom_level, COUNT(*) FROM tiles GROUP BY zoom_level"))

    assert metadata["format"] == "pbf"
    assert metadata["attribution"] == "Made with Natural Earth"
    assert [layer["id"] for layer in json.loads(metadata["json"])["vector_layers"]] == [
        "land",
        "river",
        "lake",
        "coast",
        "border",
    ]
    assert list(levels) == list(range(MAX_ZOOM + 1))
    assert levels[MAX_ZOOM] > 4000  # land is under about a third of the map's level-7 tiles
    # The whole world is too far out for rivers; the greatest show from level 1
    assert list(stored(db, 0, 0, 0)) == ["land", "lake", "coast", "border"]
    assert list(stored(db, 1, 0, 0)) == ["land", "river", "lake", "coast", "border"]


def river_km(db, lon, lat, z):
    """How far the nearest river in the place's own tile is from it, in km (inf: none there)."""
    wx, wy = world(lon, lat)
    x, y = int(wx * 2**z), int(wy * 2**z)
    px, py = (wx * 2**z - x) * EXTENT, (wy * 2**z - y) * EXTENT
    nearest = math.inf
    for feature in (stored(db, z, x, y) or {}).get("river", {"features": []})["features"]:
        for (ax, ay), (bx, by) in (edge for part in feature["parts"] for edge in pairwise(part)):
            dx, dy = bx - ax, by - ay
            along = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / ((dx * dx + dy * dy) or 1)))
            nearest = min(nearest, math.dist((px, py), (ax + along * dx, ay + along * dy)))
    return nearest / EXTENT / 2**z * 40_075 * math.cos(math.radians(lat))


@pytest.mark.parametrize(
    ("place", "lon", "lat", "first"),
    [
        ("Luxor, on the Nile", 32.64, 25.70, 1),
        ("Santarem, on the Amazon", -54.71, -2.42, 1),
        ("Memphis, on the Mississippi", -90.07, 35.15, 1),
        ("Wuhan, on the Yangtze", 114.29, 30.56, 1),
        ("Budapest, on the Danube", 19.05, 47.50, 2),
        ("Oxford, on the Thames", -1.26, 51.75, 4),
        ("Worcester, on the Severn", -2.22, 52.19, 5),
        ("Perth, on the Tay", -3.43, 56.39, 5),
        ("Hereford, on the Wye: too small a river", -2.72, 52.05, None),
    ],
)
def test_known_rivers_pass_the_towns_on_them(db, place, lon, lat, first):
    near = [z for z in range(MAX_ZOOM + 1) if river_km(db, lon, lat, z) < 10]

    assert near == ([] if first is None else list(range(first, MAX_ZOOM + 1))), place


def test_the_test_finds_sea_and_land(db):
    # The South Pacific far from any island, and the middle of Spain
    assert not shows_land(db, -45.0, -120.0, 6.0)
    assert shows_land(db, 40.0, -4.0, 6.0)
    # A view of nothing but land: no coast crosses it, so the middle decides
    assert shows_land(db, 55.0, 90.0, 9.0)


def test_every_region_shows_land_when_the_map_opens_on_it(db):
    blue = [
        f"{r.code} {r.name} (zoom {r.zoom})"
        for r in REGIONS.values()
        if not shows_land(db, r.lat, r.lon, r.zoom)
    ]

    assert not blue, f"These regions open on empty sea: {blue}"
