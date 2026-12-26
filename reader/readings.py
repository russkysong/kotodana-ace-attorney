"""Readings the analyzer gets wrong, chosen by the text around the word."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import lru_cache

from reader.words import Span, Token, load_words, overlaps

CONTEXT = 16
DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")
KANJI_DIGITS = dict(zip("一二三四五六七八九十", "1234567890", strict=True))
NUMBER_BEFORE = re.compile(r"(?:([0-9０-９]+)|([一二三四五六七八九十]+))$")
HARD = "1680"
COUNTERS = {
    "分": {digit: "ぷん" for digit in HARD + "34"},
    "分間": {digit: "ぷんかん" for digit in HARD + "34"},
    "杯": {**{digit: "ぱい" for digit in HARD}, "3": "ばい", "": "はい"},
    "歩": {digit: "ぽ" for digit in HARD + "3"},
    "票": {**{digit: "ぴょう" for digit in HARD}, "3": "びょう"},
    "階": {"3": "がい"},
}
# ふつか to とおか, じゅうよっか, はつか, にじゅうよっか
DAYS_IN_KA = frozenset({2, 3, 4, 5, 6, 7, 8, 9, 10, 14, 20, 24})


@dataclass(frozen=True)
class ReadingRule:
    to: str
    source: str | None
    before: re.Pattern[str] | None
    after: re.Pattern[str] | None
    lemma: str | None
    lemma_reading: str | None

    def fits(self, reading: str, before: str, after: str) -> bool:
        return (
            (self.source is None or self.source == reading)
            and (self.before is None or self.before.search(before) is not None)
            and (self.after is None or self.after.match(after) is not None)
        )


@lru_cache(maxsize=1)
def _reading_rules() -> dict[str, tuple[ReadingRule, ...]]:
    rules: dict[str, list[ReadingRule]] = {}
    for row in load_words("ours/game_readings.json"):
        before, after = row.get("before"), row.get("after")
        rules.setdefault(row["word"], []).append(ReadingRule(
            row["to"], row.get("from"),
            re.compile(f"(?:{before})$") if before else None, re.compile(after) if after else None,
            row.get("lemma"), row.get("lemma_reading"),
        ))
    return {word: tuple(found) for word, found in rules.items()}


def _counter_reading(word: str, before: str) -> str | None:
    if word not in COUNTERS and word not in {"日", "日間"}:
        return None
    number = NUMBER_BEFORE.search(before)
    if number is None:
        return "ぷん" if word == "分" and before.endswith("何") else None
    if number[1]:
        digits = number[1].translate(DIGITS)
    else:
        digits = "10" if number[2] == "十" else KANJI_DIGITS[number[2][-1]]
    if word in COUNTERS:
        return COUNTERS[word].get(digits[-1], COUNTERS[word].get(""))
    return "か" + word[1:].replace("間", "かん") if int(digits) in DAYS_IN_KA else None


def reading_in_context(text: str, span: Span) -> Span:
    before, after = text[max(0, span.start - CONTEXT):span.start], text[span.end:span.end + CONTEXT]
    if counted := _counter_reading(span.surface, before):
        return replace(span, reading=counted)
    for rule in _reading_rules().get(span.surface, ()):
        if rule.fits(span.reading, before, after):
            same_word = span.surface == span.lemma and rule.lemma is None
            return replace(
                span, reading=rule.to, lemma=rule.lemma or span.lemma,
                lemma_reading=rule.lemma_reading or (rule.to if same_word else span.lemma_reading),
            )
    return span


@lru_cache(maxsize=1)
def _overrides() -> list[dict]:
    return load_words("ours/reading_overrides.json")["rules"]


def _overridden(text: str, start: int, end: int, rule: dict, spans: list[Span], tokens: tuple[Token, ...]) -> Span:
    surface, reading = text[start:end], rule["reading"]
    if "lemma" not in rule:
        for span in spans:
            if (span.start, span.end) == (start, end):
                default = reading if span.lemma == span.surface else span.lemma_reading
                return replace(span, reading=reading, lemma_reading=rule.get("lemma_reading", default))
    pos = tuple(rule["pos"]) if "pos" in rule else next(token.pos for token in tokens if token.start == start)
    lemma = rule.get("lemma", surface)
    return Span(surface, lemma, reading, pos, start, end, rule.get("lemma_reading", reading), lemma)


def override_readings(
    text: str, spans: list[Span], tokens: tuple[Token, ...], names: list[tuple[int, int]]
) -> list[Span]:
    """Spans with the context rules applied; a rule may also join or split words, but never touches a name."""
    boundaries = {offset for token in tokens for offset in (token.start, token.end)}
    for rule in _overrides():
        match, end = rule["match"], 0
        while (start := text.find(match, end)) >= 0:
            end = start + len(match)
            if (
                start in boundaries and end in boundaries
                and text.startswith(tuple(rule.get("after", ("",))), end)
                and text[:start].endswith(tuple(rule.get("before", ("",))))
                and not overlaps(start, end, names)
            ):
                changed = _overridden(text, start, end, rule, spans, tokens)
                spans = [span for span in spans if not overlaps(span.start, span.end, [(start, end)])] + [changed]
    return sorted(spans, key=lambda span: span.start)
