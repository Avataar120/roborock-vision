"""Reads the detected objects from a raw Roborock map, without Home Assistant.

The map parser used by Home Assistant only reads the photo name of 28-byte records.
Recent vacuums send longer ones (36 bytes on a Saros 20 Flow) with the same beginning.
Record: x, y, type, confidence (numerator, denominator) as 16-bit integers, 2 bytes,
then the photo name as 16 ASCII characters.
"""

import struct
from typing import Any

# Map blocks with obstacles, and whether they are ignored in the Roborock app.
_BLOCKS = {13: False, 14: True, 15: False, 16: True}


def read_obstacles(raw: bytes) -> list[dict[str, Any]]:
    """Return the objects of a map, in vacuum coordinates."""
    found: list[dict[str, Any]] = []
    if len(raw) < 4:
        return found
    position = struct.unpack_from("<H", raw, 2)[0]
    while position + 8 <= len(raw):
        block, header, size = struct.unpack_from("<HHI", raw, position)
        start = position + header
        if header < 8 or start + size > len(raw):
            break
        if block in _BLOCKS and header >= 10 and size:
            count = struct.unpack_from("<H", raw, position + 8)[0]
            length = size // count if count else 0
            if length >= 6:
                for index in range(count):
                    record = raw[start + index * length : start + (index + 1) * length]
                    found.append(_read_record(record, _BLOCKS[block]))
        position = start + size
    return found


def _read_record(record: bytes, ignored: bool) -> dict[str, Any]:
    x, y, kind = struct.unpack_from("<HHH", record, 0)
    confidence = None
    if len(record) >= 10:
        numerator, denominator = struct.unpack_from("<HH", record, 6)
        if denominator:
            confidence = min(100, round(numerator * 10 / denominator))
    photo = None
    if len(record) >= 28 and record[12]:
        try:
            photo = record[12:28].split(b"\0")[0].decode("ascii")
        except UnicodeDecodeError:
            photo = None
    return {
        "x": x,
        "y": y,
        "type": kind,
        "confidence": confidence,
        "photo": photo,
        "ignored": ignored,
    }
