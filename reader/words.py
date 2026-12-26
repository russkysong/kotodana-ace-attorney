"""The word data in data/, and the records the reader passes around."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
STORY_TERM = "worldview"
CHARACTER = "character-name"


def load_words(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Token:
    surface: str
    lemma: str
    normalized: str
    reading: str
    pos: tuple[str, ...]
    start: int
    end: int
    lemma_reading: str = ""


@dataclass(frozen=True)
class Span:
    """A word the reader can tap."""

    surface: str
    lemma: str
    reading: str
    pos: tuple[str, ...]
    start: int
    end: int
    lemma_reading: str = ""
    normalized: str = ""


@dataclass(frozen=True)
class Entry:
    lemma: str
    reading: str
    pos_ko: str
    meanings_ko: tuple[str, ...] = ()
    source: str = "ours"
    about_ko: str = ""
    # The kanji word a kana spelling stands for (エンリョ → 遠慮).
    kana_spelling_of: str = ""


def overlaps(start: int, end: int, taken: list[tuple[int, int]]) -> bool:
    return any(start < taken_end and taken_start < end for taken_start, taken_end in taken)
