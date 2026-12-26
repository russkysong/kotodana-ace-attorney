"""Kana words with several meanings, settled by the words right beside them."""
from __future__ import annotations

import re

from reader.kana import hiragana
from reader.words import Entry, Span, Token, overlaps

BLANKS_AND_BRACKETS = " \t\n\r\u3000「」『』（）()【】〈〉《》［］[]\"'"
PERSON_COUNT = re.compile(r"(?:[0-9０-９]+|[一二三四五六七八九十百千両数何]+)人$")
TEAR_WORDS = frozenset({"泣く", "こぼれる", "あふれる"})
STOP_IT = ("にしろ", "にしなさい", "にしないと")
COMMAND_ENDINGS = ("ろ", "よ", "なさい", "くれ")
AT_LINE_START = {"いえ": ("감탄사", "아니요"), "よし": ("감탄사", "좋아!"), "もっとも": ("접속사", "하긴")}
AFTER_VERB = {
    "おく": (("て", "で"), "(…해) 두다"),
    "ゆく": (("て", "で"), "(…해) 가다"),
    "すむ": (("ないで", "ずに"), "(…하지 않고) 면하다"),
}


def counted_people(text: str, tokens: tuple[Token, ...], covered: list[tuple[int, int]]) -> list[Span]:
    """とも after a number of people: a suffix, which the ordinary word selection leaves out."""
    return [
        Span(token.surface, token.lemma, token.reading, token.pos, token.start, token.end,
             token.lemma_reading or token.reading, token.normalized)
        for token in tokens
        if token.lemma == "とも" and token.pos[0] == "接尾辞"
        and PERSON_COUNT.search(text[:token.start])
        and not overlaps(token.start, token.end, covered)
    ]


def neighbor_entry(text: str, span: Span, tokens: tuple[Token, ...]) -> Entry | None:
    forms = {span.surface, span.lemma, hiragana(span.surface), hiragana(span.lemma)}
    before, after = text[:span.start], text[span.end:]
    if found := _pick(forms, before, after, span, tokens):
        pos_ko, meaning = found
        return Entry(span.lemma, span.lemma_reading or span.reading, pos_ko, (meaning,))
    if "いい加減" in forms and (found := _iikagen(after)):
        pos_ko, meaning = found
        return Entry("いい加減", "いいかげん", pos_ko, (meaning,))
    return None


def _pick(forms: set[str], before: str, after: str, span: Span, tokens: tuple[Token, ...]) -> tuple[str, str] | None:
    for form, (endings, meaning) in AFTER_VERB.items():
        if form in forms and before.endswith(endings):
            return "동사", meaning
    if "とも" in forms and PERSON_COUNT.search(before):
        return "접미사", "…모두"
    if after.startswith("、") and not before.strip(BLANKS_AND_BRACKETS):
        for form, found in AT_LINE_START.items():
            if form in forms:
                return found
    if "たとえ" in forms and _concessive(after):
        return "부사", "설령"
    if "あう" in forms and any(token.end == span.start and token.pos[0] == "動詞" for token in tokens):
        return "동사", "서로 …하다"
    if "ぼろぼろ" in forms and any(token.start == span.end and token.lemma in TEAR_WORDS for token in tokens):
        return "부사", "뚝뚝 떨어지는 모양"
    return None


def _concessive(after: str) -> bool:
    clause = re.split("[、。]", after, maxsplit=1)[0]
    return not after.startswith("話") and ("ても" in clause or "でも" in clause)


def _iikagen(after: str) -> tuple[str, str] | None:
    if after.startswith("、"):
        return "부사", "정말이지"
    clause = re.split("[、。！？!?」』）)]", after, maxsplit=1)[0]
    if after.startswith(STOP_IT) or (after.startswith("に") and clause.endswith(COMMAND_ENDINGS)):
        return "부사", "그만 좀"
    if after.startswith("な") and not after.startswith(("など", "なら")):
        return "연체사", "되는대로인"
    return None
