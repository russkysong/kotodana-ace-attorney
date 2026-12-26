"""Meanings for words a dictionary cannot settle alone: kana that could be several words, and clipped spellings."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from reader.kana import KANJI
from reader.words import Entry, Span, load_words

SOURCE = "word-senses"
CONDITIONS = ("before", "after", "surface", "spoken")


@dataclass(frozen=True)
class Sense:
    entry: Entry | None
    """None: these letters are not a word at all."""
    is_name: bool = False


@lru_cache(maxsize=1)
def _senses() -> dict[str, list[dict]]:
    return load_words("ours/word_senses_ko.json")


def _covers(text: str, cue: str, span: Span) -> bool:
    return 0 <= text.find(cue, max(0, span.end - len(cue))) <= span.start


def _fits(option: dict, text: str, span: Span) -> bool:
    before, after, surface = option.get("before"), option.get("after"), option.get("surface")
    return (
        (not before or re.search(f"(?:{before})$", text[:span.start]) is not None)
        and (not after or re.match(after, text[span.end:]) is not None)
        and (not surface or re.fullmatch(surface, span.surface) is not None)
        and option.get("spoken", span.reading) == span.reading
    )


def _weight(option: dict, text: str, span: Span) -> float | None:
    """How closely an option fits this place: the length of its cue, less for a condition alone, 0 for neither."""
    if not _fits(option, text, span):
        return None
    if "cues" not in option:
        return 0.5 * any(field in option for field in CONDITIONS)
    return max((len(cue) for cue in option["cues"] if _covers(text, cue, span)), default=None)


def find_sense(text: str, span: Span, entry: Entry) -> Sense | None:
    options = [*_senses().get(f"{entry.lemma}\u241f*", ()), *_senses().get(f"{span.lemma}\u241f{entry.pos_ko}", ())]
    weighed = [(weight, option) for option in options if (weight := _weight(option, text, span)) is not None]
    if not weighed:
        return None
    option = max(weighed, key=lambda found: found[0])[1]
    kind = option.get("kind", "word")
    if kind == "skip":
        return Sense(None)
    word, reading = option["word"], option["reading"]
    if kind == "name":
        return Sense(Entry(word, reading, "고유명사", source=SOURCE), is_name=True)
    in_kana = word != span.surface and KANJI.search(word) and not KANJI.search(span.surface)
    return Sense(Entry(
        word, reading, option.get("pos_ko", entry.pos_ko), tuple(option["meanings_ko"]), SOURCE,
        kana_spelling_of=word if in_kana else "",
    ))
