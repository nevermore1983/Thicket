"""The map's bundled files and network rules (no browser needed)."""

import gzip
import hashlib
import json
import sqlite3
from contextlib import closing
from importlib import resources

import pytest

from tile_reader import read_tile
from wildlife.domain import geo
from wildlife.ui.web.scheme import WORLD_TILE, is_allowed, world_tiles_file
from wildlife.ui.web.world import WorldTiles, world_tiles

VENDOR = resources.files("wildlife.ui.web") / "assets" / "vendor" / "maplibre"


def test_bundled_maplibre_is_byte_for_byte_the_verified_release():
    info = json.loads((VENDOR / "VENDOR.json").read_text(encoding="utf-8"))
    assert info["version"] == "6.11.2"
    for name, expected in info["sha256"].items():
        assert hashlib.sha256((VENDOR / name).read_bytes()).hexdigest() == expected, name
    shipped = {f.name for f in VENDOR.iterdir()} - {"VENDOR.json"}
    assert shipped == set(info["sha256"]), "every bundled file must be listed with its hash"


@pytest.mark.parametrize(
    ("scheme", "host", "online", "allowed"),
    [
        ("wildlife", "app", False, True),
        ("data", "", False, True),
        ("https", "tiles.openfreemap.org", True, True),
        ("https", "tiles.openfreemap.org", False, False),  # online features switched off
        ("http", "tiles.openfreemap.org", True, False),  # never unencrypted
        ("https", "example.com", True, False),  # nowhere else, ever
        ("https", "tile.openstreetmap.org", True, False),  # bulk use is against its policy
        ("file", "", True, False),
    ],
)
def test_network_gate(scheme, host, online, allowed):
    assert is_allowed(scheme, host, online) is allowed


def test_page_files_exist():
    assets = resources.files("wildlife.ui.web") / "assets"
    for name in ("map.html", "map.js", "map.css", "world/world.mbtiles"):
        assert (assets / name).is_file(), name


def test_world_tiles_are_read_with_rows_from_the_bottom_and_sea_empty(tmp_path):
    """A made-up MBTiles file with one tile, in the north-east quarter at level 1: its
    row is 1, as MBTiles counts rows from the bottom of the map."""
    path = tmp_path / "made-up.mbtiles"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE tiles (zoom_level, tile_column, tile_row, tile_data)")
        db.execute("INSERT INTO tiles VALUES (1, 1, 1, ?)", (gzip.compress(b"north-east"),))
        db.commit()
    tiles = WorldTiles(path)

    assert tiles.tile(1, 1, 0) == b"north-east"  # unzipped
    assert tiles.tile(1, 1, 1) == b""  # nothing stored: open sea
    assert tiles.tile(8, 0, 0) is None  # deeper than the map has: not a tile at all
    assert tiles.tile(1, 2, 0) is None


def test_the_bundled_world_tiles_have_the_whole_world_at_level_0():
    level_0 = read_tile(world_tiles(world_tiles_file()).tile(0, 0, 0))
    assert list(level_0) == ["land", "lake", "coast", "border"]


@pytest.mark.parametrize(
    ("path", "tile"),
    [
        ("world/0/0/0.pbf", True),
        ("world/7/127/127.pbf", True),
        ("world/7/1/2.png", False),
        ("world/x/1/2.pbf", False),
        ("world/1/2/3.pbf/../map.js", False),
        ("world/world.mbtiles", False),  # the file itself, which the page never needs
    ],
)
def test_which_addresses_ask_for_a_world_tile(path, tile):
    assert bool(WORLD_TILE.fullmatch(path)) is tile


@pytest.mark.parametrize(
    ("zoom", "metres"), [(6, 10_000), (9, 2_500), (12, 250), (15, 25), (19, 5)]
)
def test_click_uncertainty_follows_zoom(zoom, metres):
    assert geo.click_uncertainty(51.5, zoom) == metres
