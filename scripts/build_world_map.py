"""Make the offline world map's tiles from Natural Earth (docs/33-offline-world-map-plan.md,
and docs/37-rivers-plan.md for its rivers).

    uv run python scripts/build_world_map.py                 # downloads Natural Earth's files
    uv run python scripts/build_world_map.py --from FOLDER   # uses files already there

Natural Earth 5.1.2's GeoJSON files come from its GitHub repository, and the build stops
unless each one matches its checksum below. The result is one file of map tiles,
src/wildlife/ui/web/assets/world/world.mbtiles, which the map page shows when it's offline.
Section 7 of the plan explains the whole idea; in brief:

- At zoom level z the world is a grid of 2^z x 2^z square tiles, in the Web Mercator
  projection the map uses. Levels 0-3 come from Natural Earth's lighter map (1:50 million),
  levels 4-7 from its finer one (1:10 million). Closer in, the map enlarges level 7.
- Each tile holds the land, rivers, lakes, coasts and country borders inside it, cut at its edges
  with a small overlap so neighbours meet without a seam. Far out, each line is simplified
  to what can be seen; at level 7 every point is kept.
- Land and lakes are only filled. Their outlines come as separate coast lines, so tile
  edges never look like coast. Edges Natural Earth made by cutting land at the 180° line,
  or Antarctica along the South Pole, aren't coast either, and are left out.
- Rivers are lines. The bigger ones show from further out (see river_level). Natural Earth
  carries them on through lakes, and the map draws the lake on top.
- A tile is a Mapbox vector tile: a small Protocol Buffers message, the format MapLibre
  reads natively. The tiles are gzipped and kept in an MBTiles file: SQLite, in the
  standard layout that map tools such as QGIS can open.

A tile of open sea holds nothing, so it isn't stored. The layers are "land", "river",
"lake", "coast" and "border"; borders that aren't settled international ones (disputed, a line of
control, indefinite...) have d = 1, and are drawn dashed. Natural Earth is public domain;
Thicket credits it on the map.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sqlite3
import sys
import time
import urllib.request
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "wildlife" / "ui" / "web" / "assets" / "world"
NATURAL_EARTH = "5.1.2"  # the version of Natural Earth's maps; Thicket's notices name it
SOURCE = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v{NATURAL_EARTH}/geojson/"
SETTLED = "International boundary (verify)"  # every other kind of border is drawn dashed

# name: (map level, kind, SHA-256 of the file at tag v5.1.2)
FILES = {
    "ne_50m_land": (
        "50m",
        "land",
        "e874b27a51d146452be360cafb3cc50c86001074a67d534113e6534682f9826b",
    ),
    "ne_50m_lakes": (
        "50m",
        "lake",
        "d350b75978b26fe839b797c2c529b2fb8f47fb3983c03f4964e36d5df9378a52",
    ),
    "ne_50m_admin_0_boundary_lines_land": (
        "50m",
        "border",
        "2faac4f6b34386f3d21b6e018cf151f241f00e5c936d44dd17d7d9bfb147fa48",
    ),
    "ne_10m_land": (
        "10m",
        "land",
        "1ac90796408bc6ad6911d69448485d3c4dbf2190370080368a09976e1c9f7416",
    ),
    "ne_10m_minor_islands": (
        "10m",
        "land",
        "8c933ca7a4760256bdc46408355706e39764b0fa01c160c28888b90b4faec29f",
    ),
    "ne_10m_lakes": (
        "10m",
        "lake",
        "2d036f53dedec578001c5c30c2959ee7d4eebc1306900fa4367c49929ec8f2d9",
    ),
    "ne_10m_admin_0_boundary_lines_land": (
        "10m",
        "border",
        "74d9c16229c095fde65943a9919e337682f044bcebccb120764f38edf3b70f4a",
    ),
    "ne_50m_rivers_lake_centerlines": (
        "50m",
        "river",
        "f286e0ce978fde999ca2d7a78c764be08542e19b63cded52b05c12d5173ccc51",
    ),
    "ne_10m_rivers_lake_centerlines": (
        "10m",
        "river",
        "bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a",
    ),
    "ne_10m_rivers_europe": (
        "10m",
        "river",
        "90712202ac46985812e90840df9acd5101599a9c649868d5bc55ee96c2fedd4c",
    ),
    "ne_10m_rivers_north_america": (
        "10m",
        "river",
        "dcd2348655a5f3d0ea7be35024073ab24f09115d2e4efb77e7bc0a33567db682",
    ),
    "ne_10m_rivers_australia": (
        "10m",
        "river",
        "2ea77b867b1ff0440e996f5fab369af6a74fc2da6ebf4006654a96430c171ea7",
    ),
}

LEVELS = {"50m": range(0, 4), "10m": range(4, 8)}  # which zoom levels each map makes
SMALLEST_RIVER = 10  # Natural Earth ranks rivers from 0, the biggest; ones past this are left out
MAX_ZOOM = 7  # the deepest level: it keeps every point, and the map enlarges it beyond
EXTENT = 4096  # a tile's width in its own units, as vector tiles usually have
BUFFER = 64  # how far a tile's shapes reach past its edges, in those units
TOLERANCE = 4  # far out, bends smaller than this (in those units: half a pixel) are left out
MAX_LAT = 85.0511287798066  # Web Mercator's edge: the map shows nothing nearer the poles
POLYGONS = ("land", "lake")  # the other layers are lines
LAYERS = ("land", "river", "lake", "coast", "border")  # bottom to top in each tile

# Vector tile geometry commands and types (the Mapbox Vector Tile specification, version 2.1)
MOVE_TO, LINE_TO, CLOSE_PATH = 1, 2, 7
LINE, POLYGON = 2, 3

METADATA = {
    "name": "Thicket world map",
    "description": f"Land, rivers, lakes, coasts and country borders from Natural Earth {NATURAL_EARTH}",
    "natural_earth": NATURAL_EARTH,
    "attribution": "Made with Natural Earth",
    "format": "pbf",
    "type": "baselayer",
    "version": "1",
    "minzoom": "0",
    "maxzoom": str(MAX_ZOOM),
    "bounds": f"-180,{-MAX_LAT:.6f},180,{MAX_LAT:.6f}",
    "json": json.dumps(
        {
            "vector_layers": [
                {
                    "id": name,
                    "fields": {"d": "Number"} if name == "border" else {},
                    "minzoom": 0,
                    "maxzoom": MAX_ZOOM,
                }
                for name in LAYERS
            ]
        }
    ),
}


def read(name: str, folder: Path | None) -> dict:
    """One Natural Earth file, from the folder or downloaded, after checking its checksum."""
    if folder is not None:
        data = (folder / f"{name}.geojson").read_bytes()
    else:
        with urllib.request.urlopen(f"{SOURCE}{name}.geojson", timeout=120) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != FILES[name][2]:
        raise SystemExit(f"{name}.geojson isn't the expected file (its checksum differs)")
    return json.loads(data)


# -- Shapes ------------------------------------------------------------------------------

# A point is (x, y, importance). x and y are "world units": 0 to 1 from the 180° line
# eastwards, and 0 to 1 from the map's top edge (85°N) to its bottom (85°S). Importance
# says how far (squared) the point bends its line; a level keeps the points that bend it
# more than that level can show.
Point = tuple[float, float, float]


@dataclass(slots=True)
class Shape:
    """One polygon (its outline, then any holes) or one line, in world units."""

    layer: str  # one of LAYERS
    disputed: bool  # only borders: drawn dashed
    parts: list[list[Point]]
    size: float  # the whole polygon's area, or the whole line's length: tiny ones are left out far out
    box: tuple[float, float, float, float]  # the smallest x and y, then the largest
    first: int = 0  # the first zoom level that shows it: only rivers have one


def project(lon: float, lat: float) -> tuple[float, float]:
    """A longitude and latitude as world units (Web Mercator)."""
    lat = max(-MAX_LAT, min(MAX_LAT, lat))
    y = 0.5 - math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / (2 * math.pi)
    return lon / 360 + 0.5, max(0.0, min(1.0, y))


def importance(line: list[tuple[float, float]]) -> list[Point]:
    """The line's points, each with how far (squared) it bends the line (Douglas-Peucker).

    The point furthest from the straight line between the ends bends it most; then each
    half is done the same way. A point never scores more than the one that split its half,
    so any level's choice of points is itself a proper simplification. The ends score 1,
    more than any level leaves out: a world unit, squared."""
    score = [0.0] * len(line)
    score[0] = score[-1] = 1.0
    stack = [(0, len(line) - 1, 1.0)]
    while stack:
        first, last, limit = stack.pop()
        if last - first < 2:
            continue
        (ax, ay), (bx, by) = line[first], line[last]
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        best, at = -1.0, first + 1
        for i in range(first + 1, last):
            px, py = line[i]
            t = (
                0.0
                if length == 0
                else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
            )
            ex, ey = ax + t * dx - px, ay + t * dy - py
            if ex * ex + ey * ey > best:
                best, at = ex * ex + ey * ey, i
        score[at] = min(best, limit)
        stack += [(first, at, score[at]), (at, last, score[at])]
    return [(x, y, s) for (x, y), s in zip(line, score, strict=True)]


def box(parts: list[list[Point]]) -> tuple[float, float, float, float]:
    xs = [p[0] for part in parts for p in part]
    ys = [p[1] for part in parts for p in part]
    return min(xs), min(ys), max(xs), max(ys)


def polygon_shape(layer: str, rings: list[list[tuple[float, float]]]) -> Shape:
    parts = [importance([project(lon, lat) for lon, lat in ring]) for ring in rings]
    outline = parts[0]
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in pairwise(outline))) / 2
    return Shape(layer, False, parts, area, box(parts[:1]))


def line_shape(
    layer: str, disputed: bool, line: list[tuple[float, float]], first: int = 0
) -> Shape:
    points = [project(lon, lat) for lon, lat in line]
    length = sum(math.dist(a, b) for a, b in pairwise(points))
    parts = [importance(points)]
    return Shape(layer, disputed, parts, length, box(parts), first)


def cut_edge(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """An edge Natural Earth made by cutting land at the 180° line, or one off the map's
    southern edge (Antarctica is cut along the South Pole). Drawn as coast, the first would
    be a straight line through Fiji or Russia, the second a line along the map's bottom."""
    on_180 = abs(abs(a[0]) - 180) < 0.001 and abs(abs(b[0]) - 180) < 0.001
    return on_180 or (a[1] < -MAX_LAT and b[1] < -MAX_LAT)


def coasts(rings: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    """A polygon's rings as coast lines, broken where they have cut edges."""
    out = []
    for ring in rings:
        line = [ring[0]]
        for a, b in pairwise(ring):
            if cut_edge(a, b):
                if len(line) >= 2:
                    out.append(line)
                line = [b]
            else:
                line.append(b)
        if len(line) >= 2:
            out.append(line)
    return out


def river_level(properties: dict) -> int | None:
    """The first zoom level that shows a river, or None for one too small to include. Natural Earth suggests one for each river, big
    ones first, counting zooms as maps of 256-pixel tiles do. This map's tiles are twice as
    wide, so its levels are one lower.

    The files for single continents put their small rivers ahead of bigger ones in the main
    file (the Tay before the Severn), so all of the main file's show by level 5. They're
    ranked 0 to 9, and the others from 10."""
    if properties["scalerank"] > SMALLEST_RIVER:
        return None
    level = max(0, math.ceil(properties["min_zoom"] - 1))
    return level if properties["scalerank"] >= 10 else min(level, 5)


def shapes_of(collection: dict, kind: str) -> list[Shape]:
    """The shapes the map draws from one Natural Earth file: borders, or land or lakes with
    their coasts."""
    out = []
    for feature in collection["features"]:
        geometry = feature["geometry"]
        if not geometry:
            continue
        multi = geometry["type"].startswith("Multi")
        parts = geometry["coordinates"] if multi else [geometry["coordinates"]]
        if kind == "river":
            first = river_level(feature["properties"])
            if first is None:
                continue
            out += [
                line_shape("river", False, [(p[0], p[1]) for p in line], first)
                for line in parts
                if len(line) >= 2
            ]
            continue
        if kind == "border":
            disputed = feature["properties"].get("FEATURECLA") != SETTLED
            out += [
                line_shape("border", disputed, [(p[0], p[1]) for p in line])
                for line in parts
                if len(line) >= 2
            ]
            continue
        for polygon in parts:
            rings = [[(p[0], p[1]) for p in ring] for ring in polygon if len(ring) >= 4]
            if rings and len(polygon[0]) >= 4:  # no polygon without its outline
                out.append(polygon_shape(kind, rings))
                out += [line_shape("coast", False, line) for line in coasts(rings)]
    return out


# -- Cutting -----------------------------------------------------------------------------


def crossing(a: Point, b: Point, k: float, axis: int) -> Point:
    """Where the edge from a to b crosses k on the axis (0: x, 1: y). A point made by cutting
    is always kept, so the cut edge stays where it is."""
    t = (k - a[axis]) / (b[axis] - a[axis])
    if axis == 0:
        return (k, a[1] + (b[1] - a[1]) * t, 1.0)
    return (a[0] + (b[0] - a[0]) * t, k, 1.0)


def cut(points: list[Point], k1: float, k2: float, axis: int, ring: bool) -> list[list[Point]]:
    """The parts of a line or ring between k1 and k2 on one axis.

    A line is split where it leaves, so it can come back as several pieces. A ring stays
    one ring (Sutherland-Hodgman): where it goes outside, it runs along the edge instead.
    That edge is in a tile's overlap, outside what the map shows of the tile.

    The points cutting makes are always kept, and so is a point exactly on k1 or k2: the
    cut shape may turn there, even where the whole shape ran straight on."""
    pieces: list[list[Point]] = []
    piece: list[Point] = []
    a_point = points[0]
    a = a_point[axis]
    for b_point in points[1:]:
        b = b_point[axis]
        left = False
        if a < k1:
            if b > k1:
                piece.append(crossing(a_point, b_point, k1, axis))  # coming in over k1
        elif a > k2:
            if b < k2:
                piece.append(crossing(a_point, b_point, k2, axis))  # coming in over k2
        else:
            piece.append(a_point if k1 < a < k2 else (a_point[0], a_point[1], 1.0))
        if b < k1 <= a:
            piece.append(crossing(a_point, b_point, k1, axis))  # leaving over k1
            left = True
        if a <= k2 < b:
            piece.append(crossing(a_point, b_point, k2, axis))  # leaving over k2
            left = True
        if left and not ring:
            pieces.append(piece)
            piece = []
        a_point, a = b_point, b
    if k1 <= a <= k2:
        piece.append(a_point if k1 < a < k2 else (a_point[0], a_point[1], 1.0))
    if ring and piece and (piece[-1][0] != piece[0][0] or piece[-1][1] != piece[0][1]):
        piece.append(piece[0])
    pieces.append(piece)
    return [p for p in pieces if len(p) >= (4 if ring else 2)]


def clip(shapes: list[Shape], k1: float, k2: float, axis: int) -> list[Shape]:
    """The parts of the shapes between k1 and k2 on one axis (0: x, 1: y)."""
    out = []
    for shape in shapes:
        low, high = shape.box[axis], shape.box[axis + 2]
        if low >= k1 and high < k2:
            out.append(shape)  # all inside: nothing to cut
            continue
        if high < k1 or low >= k2:
            continue  # all outside
        if shape.layer in POLYGONS:
            outline = cut(shape.parts[0], k1, k2, axis, ring=True)
            if not outline:
                continue
            holes = [
                piece for hole in shape.parts[1:] for piece in cut(hole, k1, k2, axis, ring=True)
            ]
            out.append(
                Shape(shape.layer, shape.disputed, outline + holes, shape.size, box(outline))
            )
        else:
            pieces = [
                piece for line in shape.parts for piece in cut(line, k1, k2, axis, ring=False)
            ]
            if pieces:
                out.append(
                    Shape(shape.layer, shape.disputed, pieces, shape.size, box(pieces), shape.first)
                )
    return out


def shifted(shapes: list[Shape], dx: float) -> list[Shape]:
    """The shapes moved dx world units east."""
    return [
        Shape(
            s.layer,
            s.disputed,
            [[(x + dx, y, i) for x, y, i in part] for part in s.parts],
            s.size,
            (s.box[0] + dx, s.box[1], s.box[2] + dx, s.box[3]),
            s.first,
        )
        for s in shapes
    ]


def wrapped(shapes: list[Shape]) -> list[Shape]:
    """The shapes, plus copies of those beside the 180° line moved a world's width, so the
    tiles at the map's left and right edges overlap each other as other neighbours do."""
    pad = BUFFER / EXTENT  # a level-0 tile's overlap: the whole world is one tile
    return (
        shapes
        + shifted(clip(shapes, 0, pad, axis=0), 1)
        + shifted(clip(shapes, 1 - pad, 1, axis=0), -1)
    )


# -- Tiles -------------------------------------------------------------------------------


def walk(shapes: list[Shape], zooms: range) -> Iterator[tuple[int, int, int, bytes]]:
    """Every tile at the given zoom levels that holds something: (z, x, y, gzipped tile).

    The shapes start in the one tile at level 0, and are cut into its four quarters, then
    each quarter into its quarters, down to the deepest level wanted. So each point is
    handled a few times per level, however many tiles a big coast like Eurasia's crosses."""
    stack = [(0, 0, 0, wrapped(shapes))]
    while stack:
        z, x, y, inside = stack.pop()
        if z in zooms:
            data = tile(inside, z, x, y)
            if data is not None:
                yield z, x, y, data
        if z == zooms[-1]:
            continue
        size = 1 / 2 ** (z + 1)  # a quarter's width, in world units
        pad = size * BUFFER / EXTENT
        for cx in (2 * x, 2 * x + 1):
            column = clip(inside, cx * size - pad, (cx + 1) * size + pad, axis=0)
            for cy in (2 * y, 2 * y + 1) if column else ():
                quarter = clip(column, cy * size - pad, (cy + 1) * size + pad, axis=1)
                if quarter:
                    stack.append((z + 1, cx, cy, quarter))


def tile(shapes: list[Shape], z: int, x: int, y: int) -> bytes | None:
    """The shapes in tile (z, x, y) as a gzipped vector tile, or None if none show there.

    Each shape is simplified to what shows at this level, its points rounded to the tile's
    grid, and every outline turned the way the specification asks: clockwise round the
    outside of a polygon, anticlockwise round a hole (with y pointing down)."""
    scale = 2**z
    tolerance = 0.0 if z == MAX_ZOOM else TOLERANCE / (scale * EXTENT)  # in world units
    keep_above = tolerance * tolerance if tolerance else -1.0  # importance is squared
    found: dict[tuple[str, bool], list[list[tuple[int, int]]]] = {}
    for shape in shapes:
        polygon = shape.layer in POLYGONS
        if shape.first > z:
            continue  # a river too minor for this level
        if tolerance and shape.size < (tolerance * tolerance if polygon else tolerance):
            continue  # too small to see at this level
        kept = []
        for n, part in enumerate(shape.parts):
            grid: list[tuple[int, int]] = []
            for px, py, score in part:
                if score > keep_above:
                    point = (round((px * scale - x) * EXTENT), round((py * scale - y) * EXTENT))
                    if not grid or point != grid[-1]:
                        grid.append(point)
            if polygon:
                if grid and grid[0] != grid[-1]:
                    grid.append(grid[0])
                area = sum(a[0] * b[1] - b[0] * a[1] for a, b in pairwise(grid))
                if len(grid) < 4 or area == 0:
                    if n == 0:
                        break  # the outline vanished, and its holes with it
                    continue
                if (area > 0) != (n == 0):
                    grid.reverse()
            elif len(grid) < 2:
                continue
            kept.append(grid)
        if kept:
            found.setdefault((shape.layer, shape.disputed), []).extend(kept)
    if not found:
        return None
    layers = b"".join(
        encode_layer(
            name,
            [
                (disputed, found[name, disputed])
                for disputed in (False, True)
                if (name, disputed) in found
            ],
        )
        for name in LAYERS
        if (name, False) in found or (name, True) in found
    )
    return gzip.compress(layers, mtime=0)


# -- Writing vector tiles (Protocol Buffers by hand) ------------------------------------
#
# A Protocol Buffers message is a list of fields. Each field starts with its number and
# wire type (0: a number, 2: bytes with their length first), packed into one varint. A
# varint is a whole number written 7 bits a byte, lowest first, with the top bit set on
# every byte but the last. A tile is a list of layers; each layer has a name, features,
# the keys and values of their tags, and the tile's extent; each feature has its tags,
# its type and its geometry, written as packed varints.


def varint(n: int) -> bytes:
    out = bytearray()
    while n > 0x7F:
        out.append(n & 0x7F | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out)


def number_field(number: int, value: int) -> bytes:
    return varint(number << 3) + varint(value)


def bytes_field(number: int, data: bytes) -> bytes:
    return varint(number << 3 | 2) + varint(len(data)) + data


def packed(numbers: list[int]) -> bytes:
    return b"".join(varint(n) for n in numbers)


def zigzag(n: int) -> int:
    """A signed whole number as an unsigned one: 0, -1, 1, -2, 2... become 0, 1, 2, 3, 4..."""
    return n << 1 if n >= 0 else (-n << 1) - 1


def geometry(parts: list[list[tuple[int, int]]], polygon: bool) -> list[int]:
    """Lines or rings as drawing commands: move to a point, draw lines to the next ones,
    and close a ring. Each point is a step from the one before, so the numbers stay small."""
    commands: list[int] = []
    cx = cy = 0
    for part in parts:
        points = (
            part[:-1] if polygon else part
        )  # closing a ring stands for its repeated first point
        for n, (px, py) in enumerate(points):
            if n == 0:
                commands.append(MOVE_TO | 1 << 3)
            elif n == 1:
                commands.append(LINE_TO | (len(points) - 1) << 3)
            commands += [zigzag(px - cx), zigzag(py - cy)]
            cx, cy = px, py
        if polygon:
            commands.append(CLOSE_PATH | 1 << 3)
    return commands


def encode_layer(name: str, features: list[tuple[bool, list[list[tuple[int, int]]]]]) -> bytes:
    """One layer of a tile, with a feature for each group of shapes. A disputed border's
    feature has the tag d = 1: key 0 ("d") and value 0 (the number 1)."""
    kind = POLYGON if name in POLYGONS else LINE
    body = bytes_field(1, name.encode())
    for disputed, parts in features:
        tags = bytes_field(2, packed([0, 0])) if disputed else b""
        body += bytes_field(
            2,
            tags + number_field(3, kind) + bytes_field(4, packed(geometry(parts, kind == POLYGON))),
        )
    if any(disputed for disputed, _ in features):
        body += bytes_field(3, b"d") + bytes_field(4, number_field(5, 1))
    body += number_field(5, EXTENT) + number_field(15, 2)  # version 2 of the specification
    return bytes_field(3, body)


# -- The MBTiles file -------------------------------------------------------------------


def write_mbtiles(path: Path, tiles: list[tuple[int, int, int, bytes]]) -> None:
    """The tiles as an MBTiles file. Its rows count from the bottom of the map, as the
    MBTiles standard says, so row = 2^z - 1 - y."""
    partial = path.with_name(path.name + ".partial")
    partial.unlink(missing_ok=True)
    with closing(sqlite3.connect(partial)) as db:
        db.executescript(
            "CREATE TABLE metadata (name TEXT, value TEXT);"
            "CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB);"
            "CREATE UNIQUE INDEX tile_index ON tiles (zoom_level, tile_column, tile_row);"
        )
        db.executemany("INSERT INTO metadata VALUES (?, ?)", sorted(METADATA.items()))
        db.executemany(
            "INSERT INTO tiles VALUES (?, ?, ?, ?)",
            ((z, x, (1 << z) - 1 - y, data) for z, x, y, data in sorted(tiles)),
        )
        db.commit()
        db.execute("VACUUM")
    partial.replace(path)


def build(folder: Path | None, out: Path = OUT) -> dict[int, tuple[int, int]]:
    """Write world.mbtiles. Returns, for each zoom level, its number of tiles and their bytes."""
    tiles: list[tuple[int, int, int, bytes]] = []
    for level, zooms in LEVELS.items():
        shapes = []
        for name, (file_level, kind, _sha) in FILES.items():
            if file_level == level:
                shapes += shapes_of(read(name, folder), kind)
        tiles += walk(shapes, zooms)
    out.mkdir(parents=True, exist_ok=True)
    write_mbtiles(out / "world.mbtiles", tiles)
    counts: dict[int, tuple[int, int]] = {}
    for z, _x, _y, data in tiles:
        number, size = counts.get(z, (0, 0))
        counts[z] = (number + 1, size + len(data))
    return dict(sorted(counts.items()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--from", dest="folder", type=Path, help="folder with the files already downloaded"
    )
    args = parser.parse_args()
    start = time.perf_counter()
    for z, (number, size) in build(args.folder).items():
        print(f"level {z}: {number:,} tiles, {size / 1e6:.2f} MB")
    file = OUT / "world.mbtiles"
    print(
        f"{file.name}: {file.stat().st_size / 1e6:.2f} MB, made in {time.perf_counter() - start:.0f} s"
    )


if __name__ == "__main__":
    sys.exit(main())
