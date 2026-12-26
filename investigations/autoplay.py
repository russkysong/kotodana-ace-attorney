"""The games' autoplay data: which options, spots and statements the story needs.

Read from the game at build time, because the option names in it are game text.
"""
from __future__ import annotations

import struct
from collections.abc import Iterable
from pathlib import Path

from investigations.files import autoplay_tables

STRING = "s"
# Each record is a name followed by whole numbers; some name the script file in between.
LAYOUTS: dict[tuple[str, str], tuple] = {
    ("gk1", "select"): (STRING, 4, STRING, 13),
    ("gk2", "select"): (STRING, 4, STRING, 13),
    ("gk1", "jinmon"): (STRING, 2, STRING, 9),
    ("gk2", "jinmon"): (STRING, 2, STRING, 9),
    ("gk1", "inquiry"): (STRING, 18),
    ("gk2", "inquiry"): (STRING, 18),
    ("gk1", "thrust"): (STRING, 12),
    ("gk2", "exam"): (STRING, 10),
}


def _read_string(raw: bytes, pos: int) -> tuple[str, int]:
    length = struct.unpack_from("<i", raw, pos)[0]
    if not 0 <= length <= len(raw) - pos - 4:
        raise ValueError(f"bad string length {length} at {pos}")
    text = raw[pos + 4 : pos + 4 + length].decode("utf-8")
    return text, (pos + 4 + length + 3) & ~3


def parse_records(raw: bytes, name: str, layout: tuple) -> list[tuple]:
    """Records of one table; the whole asset has to be used up, or the layout is wrong."""
    key = name.encode()
    pos = (raw.index(key) + len(key) + 3) & ~3
    count = struct.unpack_from("<3i", raw, pos)[2]
    pos += 12
    records = []
    for _ in range(count):
        record: list = []
        for part in layout:
            if part == STRING:
                text, pos = _read_string(raw, pos)
                record.append(text)
            else:
                record.extend(struct.unpack_from(f"<{part}i", raw, pos))
                pos += 4 * part
        records.append(tuple(record))
    if pos != len(raw):
        raise ValueError(f"{name}: {len(raw) - pos} bytes left over")
    return records


def load_autoplay(install: Path, prefix: str, kinds: Iterable[str]) -> dict[tuple[str, int], list[tuple]]:
    """(kind, episode) -> records."""
    records = {}
    for name, raw in autoplay_tables(install, prefix).items():
        _, scene, kind = name.split("_", 2)
        if kind in kinds:
            records[kind, int(scene[1:])] = parse_records(raw, name, LAYOUTS[prefix, kind])
    return records
