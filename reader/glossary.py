"""Finds the Korean meaning of a word: our own entries first, then the ones translated from JMdict."""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import replace

from reader.kana import KANJI, hiragana, normalized
from reader.words import STORY_TERM, Entry, Span, load_words

POS_KO = {
    "動詞": "동사",
    "形容詞": "형용사",
    "形状詞": "형용동사",
    "名詞": "명사",
    "副詞": "부사",
    "連体詞": "관형사",
    "接続詞": "접속사",
    "感動詞": "감탄사",
}
NOUN_POS = ("명사", "형용동사")
KATAKANA_LETTER = re.compile(r"[\u30a1-\u30fa]")
HIRAGANA_ONLY = re.compile(r"[\u3041-\u309f]+")
# Sudachi's normalized forms for function words; nobody spells these in kanji.
KANJI_FOR_GRAMMAR = {"為る", "居る", "有る", "成る", "出来る"}
EXISTENCE_LEMMA, EXISTENCE_SPELLINGS = "在る", {"ある", "有る"}
VOWEL_ROWS = {
    "a": "あかさたなはまやらわがざだばぱぁゃゎ",
    "i": "いきしちにひみりぎじぢびぴぃ",
    "u": "うくすつぬふむゆるぐずづぶぷぅゅ",
    "e": "えけせてねへめれげぜでべぺぇ",
    "o": "おこそとのほもよろをごぞどぼぽぉょ",
}
LONG_VOWEL_SPELLINGS = {"a": "あ", "i": "い", "u": "う", "e": "いえ", "o": "うお"}
MAX_SPELLINGS = 8
POTENTIAL_TO_BASE = dict(zip("えけげせてねべめれ", "うくぐすつぬぶむる"))


def word_key(lemma: str, reading: str) -> str:
    """The identity a word keeps in the notebook."""
    return f"{normalized(lemma)}\u241f{normalized(reading)}"


def same_word_class(expected: str, found: str) -> bool:
    """Sudachi calls every unknown katakana word a noun, so ケッテイテキ must still find 決定的 (형용동사)."""
    if expected in NOUN_POS:
        return any(pos in found for pos in NOUN_POS)
    return bool(expected) and expected in found


def long_vowel_readings(kana: str) -> list[str]:
    """Hiragana spellings of a katakana word: キンチョー → きんちょう, きんちょお."""
    readings = [""]
    for char in hiragana(kana):
        if char != "ー":
            readings = [reading + char for reading in readings]
            continue
        vowel = next((name for name, row in VOWEL_ROWS.items() if readings[0][-1:] in row), "")
        spellings = LONG_VOWEL_SPELLINGS.get(vowel, "ー")
        readings = [reading + spelling for reading in readings for spelling in spellings][:MAX_SPELLINGS]
    return readings


def _is_katakana_spelling(span: Span) -> bool:
    """A word that starts in katakana and has no kanji: either a loanword or a native word spelled for effect."""
    surface = normalized(span.surface)
    return bool(KATAKANA_LETTER.match(surface)) and not KANJI.search(surface) and "固有名詞" not in span.pos


def _identities(span: Span, reading: str) -> list[str]:
    forms = list(dict.fromkeys(form for form in (normalized(span.lemma), normalized(span.normalized)) if form))
    identities = [word_key(form, reading) for form in forms]
    if EXISTENCE_SPELLINGS.intersection(forms):
        identities.append(word_key(EXISTENCE_LEMMA, reading))
    if span.pos[0] == "動詞" and forms[0].endswith("する") and reading.endswith("する"):
        identities += [word_key(form[:-2], reading[:-2]) for form in forms if form.endswith("する")]
    return identities


def _potential_base(lemma: str, reading: str) -> str | None:
    """殺せる → 殺す: a godan verb's potential form ends in e-row + る."""
    if not (lemma.endswith("る") and reading.endswith("る") and len(lemma) > 2):
        return None
    tail = lemma[-2]
    if tail not in POTENTIAL_TO_BASE or reading[-2] != tail:
        return None
    return word_key(lemma[:-2] + POTENTIAL_TO_BASE[tail], reading[:-2] + POTENTIAL_TO_BASE[tail])


def _entries(records: dict[str, dict]) -> dict[str, Entry]:
    entries = {}
    for key, record in records.items():
        if not record["meanings_ko"]:
            raise ValueError(f"no Korean meaning: {key}")
        entries[key] = Entry(
            record["lemma"], record["reading"], record["pos_ko"], tuple(record["meanings_ko"]), record["source"],
            record.get("about_ko") or "",
        )
    return entries


def _only_entries(grouped: dict[str, dict[str, Entry]]) -> dict[str, Entry]:
    return {reading: next(iter(entries.values())) for reading, entries in grouped.items() if len(entries) == 1}


class Glossary:
    def __init__(self, game_id: str):
        ours = load_words("ours/glossary_verified_ko.json")
        story = {
            section: {key: record for key, record in records.items() if game_id in record["works"]}
            for section, records in load_words("ours/glossary_worldview_ko.json").items()
        }
        self.phrases = {**story["phrase_entries"], **ours["phrase_entries"]}
        self.compounds = load_words("cc-by-sa/jmdict_compound_allowlist.json")
        self._by_surface = _entries({**ours["surface_overrides"], **story["surface_overrides"]})
        self._ours = _entries({**ours["entries"], **story["entries"]})
        self._translated = _entries({
            **load_words("cc-by-sa/glossary_auto_ko.json"), **load_words("cc-by-sa/common_words_ko.json"),
        })
        # Kana finds a word only when one word has that reading; homophones must not borrow each other's meaning.
        by_reading: dict[str, dict[str, Entry]] = defaultdict(dict)
        kanji_by_reading: dict[str, dict[str, Entry]] = defaultdict(dict)
        for entry in {**self._translated, **self._ours}.values():
            if entry.source == STORY_TERM:
                continue
            by_reading[entry.reading][entry.lemma] = entry
            if KANJI.search(entry.lemma):
                kanji_by_reading[entry.reading][entry.lemma] = entry
        self._only_word = _only_entries(by_reading)
        self._only_kanji_word = _only_entries(kanji_by_reading)

    def resolve(self, span: Span) -> Entry:
        """The entry for a word; without meanings when none is known."""
        entry = self._resolve(span)
        if not _is_katakana_spelling(span):
            return entry
        written = normalized(span.normalized)
        # Loanwords keep katakana in their normal form; a hiragana headword for them is only a lookup key.
        loanword = bool(KATAKANA_LETTER.match(written))
        if KANJI.search(entry.lemma) or (HIRAGANA_ONLY.fullmatch(entry.lemma) and not loanword):
            return replace(entry, kana_spelling_of=entry.lemma)
        if entry.meanings_ko:
            if KANJI.search(written) and written not in KANJI_FOR_GRAMMAR:
                return replace(entry, kana_spelling_of=written)
            return entry
        lemma = normalized(span.lemma)
        suru = span.pos[0] == "動詞" and lemma.endswith("する")
        expected_pos = "명사" if suru else POS_KO.get(span.pos[0], "")
        for reading in long_vowel_readings(lemma[:-2] if suru else lemma):
            found = self._only_kanji_word.get(reading)
            if found and same_word_class(expected_pos, found.pos_ko):
                return replace(found, kana_spelling_of=found.lemma)
        return entry

    def _resolve(self, span: Span) -> Entry:
        if entry := self._by_surface.get(span.surface):
            return entry
        reading = span.lemma_reading or span.reading
        identities = _identities(span, reading)
        for entries in (self._ours, self._translated):
            for identity in identities:
                if entry := entries.get(identity):
                    return entry
        lemma = normalized(span.lemma)
        pos_ko = POS_KO.get(span.pos[0], span.pos[0])
        if not KANJI.search(span.lemma) and "固有名詞" not in span.pos and hiragana(lemma) == reading:
            entry = self._only_word.get(reading)
            if entry and span.pos[0] in POS_KO and pos_ko in entry.pos_ko:
                return entry
        if span.pos[0] == "動詞" and (base := _potential_base(lemma, reading)):
            if entry := self._ours.get(base) or self._translated.get(base):
                return entry
        return Entry(span.lemma, reading, pos_ko, source="dictionary-lookup")
