"""A small reader for Mapbox vector tiles, written from the specification (version 2.1).

The tests read the offline map's tiles with this rather than with the tile maker's own
code (scripts/build_world_map.py), so a mistake there can't hide itself. Import it with
`from tile_reader import read_tile`.
"""

from __future__ import annotations

from itertools import pairwise

MOVE_TO, LINE_TO, CLOSE_PATH = 1, 2, 7


def _varint(data: bytes, i: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[i]
        i += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            return value, i


def _fields(data: bytes):
    """A message's fields: (number, value), the value a number or bytes."""
    i = 0
    while i < len(data):
        key, i = _varint(data, i)
        number, wire = key >> 3, key & 7
        if wire == 0:
            value, i = _varint(data, i)
        elif wire == 2:
            length, i = _varint(data, i)
            value, i = data[i : i + length], i + length
        else:
            raise ValueError(f"wire type {wire} isn't used in vector tiles")
        yield number, value


def _packed(data: bytes) -> list[int]:
    out, i = [], 0
    while i < len(data):
        value, i = _varint(data, i)
        out.append(value)
    return out


def _signed(n: int) -> int:
    return (n >> 1) ^ -(n & 1)


def _geometry(commands: list[int]) -> list[list[tuple[int, int]]]:
    """Lines or rings: a ring ends with its first point again."""
    parts: list[list[tuple[int, int]]] = []
    x = y = i = 0
    while i < len(commands):
        command, count = commands[i] & 7, commands[i] >> 3
        i += 1
        if command == CLOSE_PATH:
            parts[-1].append(parts[-1][0])
            continue
        for _ in range(count):
            x += _signed(commands[i])
            y += _signed(commands[i + 1])
            i += 2
            if command == MOVE_TO:
                parts.append([])
            parts[-1].append((x, y))
    return parts


def _value(data: bytes):
    for number, value in _fields(data):
        if number == 1:
            return value.decode()
        if number in (4, 5):
            return value
        if number == 6:
            return _signed(value)
        if number == 7:
            return bool(value)
    raise ValueError("a value of a kind the map doesn't use")


def read_tile(data: bytes) -> dict[str, dict]:
    """{layer name: {"version", "extent", "features": [{"type", "tags", "parts"}]}}.
    A feature's type is 1 for points, 2 for lines and 3 for polygons."""
    layers = {}
    for number, layer_data in _fields(data):
        if number != 3:
            continue
        name, version, extent, keys, values, raw = None, None, 4096, [], [], []
        for field, value in _fields(layer_data):
            if field == 1:
                name = value.decode()
            elif field == 2:
                raw.append(value)
            elif field == 3:
                keys.append(value.decode())
            elif field == 4:
                values.append(_value(value))
            elif field == 5:
                extent = value
            elif field == 15:
                version = value
        features = []
        for feature_data in raw:
            feature = {"type": 0, "tags": {}, "parts": []}
            for field, value in _fields(feature_data):
                if field == 2:
                    tags = _packed(value)
                    feature["tags"] = {
                        keys[k]: values[v] for k, v in zip(tags[::2], tags[1::2], strict=True)
                    }
                elif field == 3:
                    feature["type"] = value
                elif field == 4:
                    feature["parts"] = _geometry(_packed(value))
            features.append(feature)
        layers[name] = {"version": version, "extent": extent, "features": features}
    return layers


def signed_area(ring: list[tuple[int, int]]) -> int:
    """Twice the ring's area by the surveyor's formula, in tile units: positive round the
    outside of a polygon, negative round a hole (the specification's rule)."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in pairwise(ring))
