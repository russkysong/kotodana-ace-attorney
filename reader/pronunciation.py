"""Kana the pronounce button speaks where a computer voice misreads the furigana. The furigana itself never changes."""
from __future__ import annotations

from functools import lru_cache

from reader.kana import is_kana
from reader.words import load_words


@lru_cache(maxsize=1)
def _pronunciations() -> dict[tuple[str, str], str]:
    """(word, reading) to the kana to speak; the reading "" stands for any reading."""
    spoken: dict[tuple[str, str], str] = {}
    for item in load_words("ours/pronunciation_overrides.json")["words"]:
        key = (item["word"], item.get("reading", ""))
        if not is_kana(item["say"]) or key in spoken:
            raise ValueError(f"not kana, or listed twice: {item!r}")
        spoken[key] = item["say"]
    return spoken


def spoken_kana(word: str, reading: str) -> str:
    """The kana to speak, or "" when the reading already sounds right."""
    return _pronunciations().get((word, reading)) or _pronunciations().get((word, ""), "")
