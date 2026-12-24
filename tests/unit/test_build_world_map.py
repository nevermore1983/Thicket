"""The offline map's tile maker (scripts/build_world_map.py; docs/33, section 7).

Every tile is read back with the tests' own reader (tests/tile_reader.py), and every
position is worked out here with the usual Web Mercator formula, not the maker's code.
The shapes are made up; build() is tested with invented files in place of Natural Earth's.
"""

import gzip
import hashlib
import json
import math
import sqlite3
import sys
from contextlib import closing
from itertools import pairwise
from pathlib import Path

import pytest

from tile_reader import read_tile, signed_area

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_world_map as maker  # noqa: E402

EXTENT, BUFFER = 4096, 64


def world(lon, lat):
    """Longitude and latitude as world units, 0 to 1 across and down (Web Mercator)."""
    lat = math.radians(lat)
    return (lon + 180) / 360, (1 - math.log(math.tan(lat) + 1 / math.cos(lat)) / math.pi) / 2


def in_tile(lon, lat, z, x, y):
    """A position in tile (z, x, y)'s own units."""
    wx, wy = world(lon, lat)
    return round((wx * 2**z - x) * EXTENT), round((wy * 2**z - y) * EXTENT)


def tile_at(lon, lat, z):
    wx, wy = world(lon, lat)
    return int(wx * 2**z), int(wy * 2**z)


def ring(*corners):
    return [list(c) for c in (*corners, corners[0])]


def land(*rings):
    return {
        "type": "Feature",
        "properties": {},
        "geometry": {"type": "Polygon", "coordinates": list(rings)},
    }


def border(*points, kind=maker.SETTLED):
    geometry = {"type": "LineString", "coordinates": [list(p) for p in points]}
    return {"type": "Feature", "properties": {"FEATURECLA": kind}, "geometry": geometry}


def river(*points, zoom, rank):
    """A river as Natural Earth has them: when to show it first, and its rank (0: the biggest)."""
    geometry = {"type": "LineString", "coordinates": [list(p) for p in points]}
    properties = {"featurecla": "River", "min_zoom": zoom, "scalerank": rank}
    return {"type": "Feature", "properties": properties, "geometry": geometry}


def collection(*features):
    return {"type": "FeatureCollection", "features": list(features)}


def tiles(zooms, lands=(), borders=(), rivers=()):
    """{(z, x, y): the tile read back} for made-up land, borders and rivers."""
    shapes = (
        maker.shapes_of(collection(*lands), "land")
        + maker.shapes_of(collection(*borders), "border")
        + maker.shapes_of(collection(*rivers), "river")
    )
    return {
        (z, x, y): read_tile(gzip.decompress(data)) for z, x, y, data in maker.walk(shapes, zooms)
    }


def points(layer):
    return [p for feature in layer["features"] for part in feature["parts"] for p in part]


def segments(layer):
    return [
        (a, b)
        for feature in layer["features"]
        for part in feature["parts"]
        for a, b in pairwise(part)
    ]


def test_a_tile_reads_back_as_written():
    # As GeoJSON's standard has them, the outline goes round anticlockwise as drawn on the
    # map, and the hole clockwise: the opposite of a vector tile's, so both must be turned.
    outline = ring((-90, -60), (90, -60), (90, 60), (-90, 60))
    hole = ring((-30, -20), (-30, 20), (30, 20), (30, -20))
    found = tiles(
        range(0, 1),
        lands=[land(outline, hole)],
        borders=[border((-100, 70), (100, 70)), border((-100, -70), (100, -70), kind="Disputed")],
    )

    layers = found[0, 0, 0]
    assert list(found) == [(0, 0, 0)]
    assert list(layers) == ["land", "coast", "border"]  # drawn bottom to top; no lakes here
    assert all(layer["version"] == 2 and layer["extent"] == EXTENT for layer in layers.values())
    [polygon] = layers["land"]["features"]
    assert polygon["type"] == 3
    outside, inside = polygon["parts"]
    assert set(outside) == {in_tile(lon, lat, 0, 0, 0) for lon, lat in outline}
    assert set(inside) == {in_tile(lon, lat, 0, 0, 0) for lon, lat in hole}
    assert signed_area(outside) > 0 > signed_area(inside)  # the specification's directions
    assert [f["type"] for f in layers["coast"]["features"]] == [2]
    assert len(layers["coast"]["features"][0]["parts"]) == 2  # round the outline and the hole
    settled, disputed = layers["border"]["features"]
    assert settled["tags"] == {} and disputed["tags"] == {"d": 1}
    assert disputed["parts"] == [[in_tile(-100, -70, 0, 0, 0), in_tile(100, -70, 0, 0, 0)]]


def test_shapes_are_cut_at_tile_edges_with_an_overlap():
    found = tiles(range(1, 2), lands=[land(ring((-10, -10), (10, -10), (10, 10), (-10, 10)))])

    assert sorted(found) == [(1, 0, 0), (1, 0, 1), (1, 1, 0), (1, 1, 1)]  # it crosses the middle
    top_left = points(found[1, 0, 0]["land"])
    assert max(x for x, _ in top_left) == max(y for _, y in top_left) == EXTENT + BUFFER
    assert min(x for x, _ in top_left) == in_tile(-10, 10, 1, 0, 0)[0]
    bottom_right = points(found[1, 1, 1]["land"])
    assert min(x for x, _ in bottom_right) == min(y for _, y in bottom_right) == -BUFFER


def test_a_point_exactly_on_a_cut_is_kept_far_out():
    # The bottom edge has a point in the middle of its straight run, so simplifying would
    # leave it out. But it's exactly on the western tile's overlap edge at level 1 (2.8125°E),
    # and the outline comes back into that tile there, so the cut shape turns at it: without
    # it, the tile's land has a diagonal edge. Natural Earth's lighter Antarctica has such
    # points; that's how this was found.
    edge_lon = 2.8125  # the overlap is 64/4096 of a tile: 1/128 of the world
    found = tiles(
        range(1, 2),
        lands=[land(ring((-10, -60), (10, -60), (10, -80), (edge_lon, -80), (-10, -80)))],
    )

    corner = (EXTENT + BUFFER, in_tile(edge_lon, -80, 1, 0, 1)[1])
    assert corner in points(found[1, 0, 1]["land"])


def test_a_line_is_split_where_it_leaves_a_tile():
    # East from 20°W, north, then back west: it leaves the western tile and comes back.
    found = tiles(range(1, 2), borders=[border((-20, 10), (20, 10), (20, 20), (-20, 20))])

    pieces = found[1, 0, 0]["border"]["features"][0]["parts"]
    assert len(pieces) == 2
    assert all(EXTENT + BUFFER in (piece[0][0], piece[-1][0]) for piece in pieces)


def test_cuts_at_the_180_line_and_the_south_pole_are_not_coast():
    # Like Natural Earth's: Fiji cut at the 180° line, and Antarctica cut along it and
    # along the South Pole (90°S, off the map's bottom edge)
    fiji = ring((170, -20), (180, -20), (180, -10), (170, -10))
    antarctica = ring((-180, -70), (0, -65), (180, -70), (180, -90), (-180, -90))
    found = tiles(range(0, 1), lands=[land(fiji), land(antarctica)])

    coast = segments(found[0, 0, 0]["coast"])
    assert coast
    for a, b in coast:
        assert not (a[0] == b[0] and a[0] in (0, EXTENT)), "a 180° cut drawn as coast"
        assert not (a[1] == b[1] == EXTENT), "the South Pole cut drawn along the map's bottom"
    # Fiji's land carries on past the 180° line into the overlap on the map's other side
    assert min(x for x, _ in points(found[0, 0, 0]["land"])) == -BUFFER


def test_far_out_tiles_are_simplified_and_level_7_keeps_every_point():
    # A border wiggling 0.05° (about 5 km) north and south: too small to see at level 0
    wiggles = [(lon / 10, 0.5 if lon % 2 else 0.55) for lon in range(1, 22)]
    found = tiles(range(0, 8), borders=[border(*wiggles)])

    assert points(found[0, 0, 0]["border"]) == [
        in_tile(*wiggles[0], 0, 0, 0),
        in_tile(*wiggles[-1], 0, 0, 0),
    ]
    x, y = tile_at(*wiggles[0], 7)
    assert points(found[7, x, y]["border"]) == [in_tile(lon, lat, 7, x, y) for lon, lat in wiggles]


def test_tiny_islands_are_left_out_far_out():
    island = land(ring((5, 5), (5.01, 5), (5.01, 5.01), (5, 5.01)))  # about 1 km across
    found = tiles(range(0, 8), lands=[island])

    assert (0, 0, 0) not in found
    assert "land" in found[(7, *tile_at(5, 5, 7))]


@pytest.mark.parametrize(
    ("zoom", "rank", "first"),
    [
        (2.0, 1, 1),  # a great river. Natural Earth's zooms are one more than this map's levels
        (2.1, 2, 2),  # not before its zoom
        (4.7, 5, 4),
        (7.0, 8, 5),  # the Severn: the main file's rivers all show by level 5,
        (6.0, 10, 5),  # so none comes after the Tay, from the file of smaller ones for Europe
        (6.7, 10, 6),
        (6.0, 11, None),  # too small to include, whenever Natural Earth would show it
    ],
)
def test_big_rivers_show_from_further_out(zoom, rank, first):
    # From 50°W to 50°E, so it's cut into many tiles
    found = tiles(range(0, 8), rivers=[river((-50, 10), (0, 12), (50, 10), zoom=zoom, rank=rank)])

    levels = sorted({z for z, _, _ in found})
    assert levels == ([] if first is None else list(range(first, 8)))
    assert all(list(layers) == ["river"] for layers in found.values())


def test_a_river_carries_on_into_the_next_tile():
    found = tiles(range(1, 2), rivers=[river((-20, 10), (20, 10), zoom=2.0, rank=1)])

    assert sorted(found) == [(1, 0, 0), (1, 1, 0)]
    assert max(x for x, _ in points(found[1, 0, 0]["river"])) == EXTENT + BUFFER
    assert min(x for x, _ in points(found[1, 1, 0]["river"])) == -BUFFER


def test_a_river_by_the_180_line_keeps_its_level_on_the_maps_other_side():
    # Its copy, for the overlap across the 180° line, mustn't show sooner than the river
    found = tiles(range(0, 5), rivers=[river((179, 65), (180, 66), zoom=5.0, rank=6)])

    assert {z for z, _, _ in found} == {4}
    assert {x for _, x, _ in found} == {0, 15}


def test_a_file_that_isnt_natural_earths_is_refused(tmp_path):
    (tmp_path / "ne_50m_land.geojson").write_bytes(b'{"type": "FeatureCollection", "features": []}')

    with pytest.raises(SystemExit, match="checksum"):
        maker.read("ne_50m_land", tmp_path)


def test_build_makes_an_mbtiles_file_from_both_maps(tmp_path, monkeypatch):
    # Invented stand-ins for Natural Earth's files: the lighter map's land is in Europe,
    # the finer map's in South America
    made_up = {
        "50m": {
            "land": collection(land(ring((10, 40), (20, 40), (20, 50), (10, 50)))),
            "lake": collection(land(ring((14, 44), (15, 44), (15, 45), (14, 45)))),
            "border": collection(border((15, 40), (15, 50))),
            "river": collection(),
        },
        "10m": {
            "land": collection(land(ring((-80, -10), (-70, -10), (-70, 0), (-80, 0)))),
            "lake": collection(),
            "border": collection(border((-75, -10), (-75, 0), kind="Disputed")),
            "river": collection(),
        },
    }
    files = {}
    for name, (level, kind, _sha) in maker.FILES.items():
        data = json.dumps(
            made_up[level][kind] if name != "ne_10m_minor_islands" else collection()
        ).encode()
        (tmp_path / f"{name}.geojson").write_bytes(data)
        files[name] = (level, kind, hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(maker, "FILES", files)

    counts = maker.build(tmp_path, tmp_path / "out")

    with closing(sqlite3.connect(tmp_path / "out" / "world.mbtiles")) as db:
        metadata = dict(db.execute("SELECT name, value FROM metadata"))
        stored = {
            (z, x, (1 << z) - 1 - row): data
            for z, x, row, data in db.execute("SELECT * FROM tiles")
        }
    assert list(counts) == list(range(8))
    assert metadata["format"] == "pbf"
    assert metadata["attribution"] == "Made with Natural Earth"
    assert (metadata["minzoom"], metadata["maxzoom"]) == ("0", "7")
    assert [layer["id"] for layer in json.loads(metadata["json"])["vector_layers"]] == [
        "land",
        "river",
        "lake",
        "coast",
        "border",
    ]
    # MBTiles rows count from the bottom: the one tile at level 1 is north-east, row 1
    assert [key for key in stored if key[0] == 1] == [(1, 1, 0)]
    # Levels 0-3 come from the lighter map, 4-7 from the finer one
    europe, south_america = (15, 45), (-75, -5)
    for z in range(1, 8):  # at level 0 the whole world is one tile
        assert ((z, *tile_at(*europe, z)) in stored) == (z <= 3)
        assert ((z, *tile_at(*south_america, z)) in stored) == (z >= 4)
    level_0 = read_tile(gzip.decompress(stored[0, 0, 0]))
    assert (
        min(x for x, _ in points(level_0["land"])) == in_tile(10, 45, 0, 0, 0)[0]
    )  # Europe's only
    level_3 = read_tile(gzip.decompress(stored[(3, *tile_at(*europe, 3))]))
    assert list(level_3) == ["land", "lake", "coast", "border"]
    level_5 = read_tile(gzip.decompress(stored[(5, *tile_at(*south_america, 5))]))
    assert level_5["border"]["features"][0]["tags"] == {"d": 1}
    assert all(data[:2] == b"\x1f\x8b" for data in stored.values())  # gzipped, as MBTiles has them
