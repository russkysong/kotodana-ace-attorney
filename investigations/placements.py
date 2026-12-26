"""Where the texts kept in their own files belong in the scenes of 逆転検事 1 and 2.

Examined evidence, logic and game overs sit apart from the scene that calls them. Each entry is
[position, title, required, [source, ...]]: the position is the row (1) or [block, boxes shown] (2) it follows,
null for the end of the scene; without a title the text continues the story; a source is a file name,
optionally with the rows or blocks to take from it, as in "itm04_027:0,4,6,2" or "item4015:21-29".
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Source:
    name: str
    spans: tuple[tuple[int, int], ...] = ()

    def pick(self, numbers: list[int]) -> list[int]:
        """The numbers this source takes, in its own order."""
        if not self.spans:
            return list(numbers)
        return [number for first, last in self.spans for number in numbers if first <= number <= last]


@dataclass(frozen=True)
class Placement:
    position: int | tuple[int, int] | None
    title: str
    required: bool
    sources: tuple[Source, ...]


def parse_source(text: str) -> Source:
    name, _, spans = text.partition(":")
    pairs = [span.partition("-") for span in spans.split(",") if span]
    return Source(name, tuple((int(first), int(last or first)) for first, _, last in pairs))


def load_placements(path: Path) -> dict[str, list[Placement]]:
    return {
        scene: [
            Placement(
                tuple(position) if isinstance(position, list) else position,
                title or "",
                bool(required),
                tuple(map(parse_source, sources)),
            )
            for position, title, required, sources in entries
        ]
        for scene, entries in json.loads(path.read_text(encoding="utf-8")).items()
    }
