"""Splits a line into words with Sudachi, and repairs the spellings Sudachi stumbles over."""
from __future__ import annotations

import re
import warnings
from collections.abc import Mapping
from dataclasses import replace
from functools import lru_cache

from sudachipy import dictionary
from sudachipy.tokenizer import Tokenizer

from reader.kana import JAPANESE, KANJI, hiragana
from reader.words import Span, Token, overlaps

EXCLUDED_MAJOR_POS = {"助詞", "助動詞", "補助記号", "空白", "記号", "接尾辞"}
EXCLUDED_SUBPOS = {"接尾辞"}
AUXILIARY_LEMMAS = {"いる", "おる", "れる", "られる", "せる", "させる"}
READING_IN_BRACKETS = re.compile(r"[一-龥々]+[(（]([ぁ-んァ-ヶー]+)[)）]([一-龥々]?)")
HONORIFIC_READINGS = {"氏": "し"}
DRAWN_OUT = re.compile(r"(?<=[\u3400-\u9fff々])[ァィゥェォャュョぁぃぅぇぉゃゅょー]+")
DRAWN_ENDINGS = {
    "ェ": ("い", "形容詞"), "ぇ": ("い", "形容詞"),
    "ォ": ("う", "動詞"), "ぉ": ("う", "動詞"),
}
E_ROW = str.maketrans(
    "あかがさざただなはばぱまらわやうくぐすずつづぬふぶぷむるゆおこごそぞとどのほぼぽもろよ",
    "えけげせぜてでねへべぺめれえええけげせぜてでねへべぺめれええけげせぜてでねへべぺめれえ",
)
KATAKANA_WORD = re.compile(r"[ァ-ヶー]+")
# コトッス, キサマッ, アンタァッ: a clipped です or a shout stuck to the end of a katakana word.
KATAKANA_TAIL = re.compile(r"(?<=[ァ-ヶー]{2})(?:ッスゥ*[ッー]*|[ァィゥェォ]*ッ|[ァィゥェォ]+)$")
VERBAL_NOUN = ("名詞", "普通名詞", "サ変可能")
PHRASE_POS = ("句",)
COMPOUND_MAX_TOKENS = 4
SPLIT_WORD_POS = {"動詞", "形容詞", "形状詞", "名詞"}


def drawn_reading(reading: str, ending: str) -> str:
    """こわい as said in 怖ェ → こえぇ; おもう as said in 思ォて → おもぉ."""
    stem = reading[:-1]
    return stem + "ぉ" if ending == "う" else stem[:-1] + stem[-1:].translate(E_ROW) + "ぇ"


class Analyzer:
    def __init__(self):
        self._dictionary = dictionary.Dictionary(dict="core")
        self._tokenizer = self._dictionary.create(Tokenizer.SplitMode.B)

    @lru_cache(maxsize=8192)
    def tokenize(self, text: str) -> tuple[Token, ...]:
        text_as_read = self._join_split_words(text)
        if text_as_read != text:
            return tuple(
                replace(token, surface=text[token.start:token.end]) for token in self.tokenize(text_as_read)
            )
        tokens = self._tokenize(text)
        unread = {token.end for token in tokens if KANJI.search(token.reading)}
        runs = [run for run in DRAWN_OUT.finditer(text) if run.start() in unread]
        if runs:
            return self._tokenize_drawn_out(text, runs)
        tails = [
            (token.start + tail.start(), token.end)
            for token in tokens
            if KATAKANA_WORD.fullmatch(token.surface)
            and (tail := KATAKANA_TAIL.search(token.surface))
            and not self._dictionary.lookup(token.surface)
        ]
        return self._tokenize_without(text, tails) if tails else tokens

    def _join_split_words(self, text: str) -> str:
        """ムズカしい, ウタガう: Sudachi stops at the change of script, so spell the katakana half in hiragana."""
        for token in self._tokenize(text):
            if token.pos[0] != "名詞" or not KATAKANA_WORD.fullmatch(token.surface):
                continue
            if not "ぁ" <= text[token.end:token.end + 1] <= "ん":
                continue
            attempt = text[:token.start] + hiragana(token.surface) + text[token.end:]
            if any(
                word.start == token.start and word.end > token.end
                and word.pos[0] in SPLIT_WORD_POS
                and (word.pos[0] != "名詞" or KANJI.search(word.normalized))
                for word in self._tokenize(attempt)
            ):
                return self._join_split_words(attempt)
        return text

    def _tokenize_without(self, text: str, tails: list[tuple[int, int]]) -> tuple[Token, ...]:
        plain = text
        for start, end in tails:
            plain = plain[:start] + "、" * (end - start) + plain[end:]
        return tuple(replace(token, surface=text[token.start:token.end]) for token in self._tokenize(plain))

    def _tokenize_drawn_out(self, text: str, runs: list[re.Match[str]]) -> tuple[Token, ...]:
        """怖ェ, お前ェェ, 検事ィィ: the drawl hides the word from Sudachi, so analyse the text without it."""
        plain = text
        for run in runs:
            plain = plain[:run.start()] + "、" * len(run.group()) + plain[run.end():]
        endings: dict[int, str] = {}
        for run in runs:
            written = DRAWN_ENDINGS.get(run.group()[0])
            if written is None:
                continue
            ending, pos = written
            attempt = plain[:run.start()] + ending + plain[run.start() + 1:]
            if any(
                token.end == run.start() + 1 and token.start < run.start()
                and (token.pos[0] == pos or token.surface == "違い")
                for token in self._tokenize(attempt)
            ):
                plain = attempt
                endings[run.start() + 1] = ending
        result: list[Token] = []
        for token in self._tokenize(plain):
            surface = text[token.start:token.end]
            if token.end in endings:
                token = replace(token, surface=surface, reading=drawn_reading(token.reading, endings[token.end]))
            elif surface != token.surface:
                kana = hiragana(surface)
                token = replace(
                    token, surface=surface, lemma=surface, normalized=surface, reading=kana, lemma_reading=kana
                )
            result.append(token)
        return tuple(result)

    def _tokenize(self, text: str) -> tuple[Token, ...]:
        result: list[Token] = []
        cursor = 0
        for morpheme in self._tokenizer.tokenize(text):
            surface = morpheme.surface()
            start = text.find(surface, cursor)
            if start < 0:
                raise ValueError(f"Sudachi surface not found: {surface!r}")
            end = start + len(surface)
            lemma = morpheme.dictionary_form() or surface
            reading = hiragana(morpheme.reading_form() or surface)
            lemma_reading = self._lemma_reading(morpheme, lemma, reading)
            # Sudachi folds 供子(きょうこ) into one word but still guesses the reading.
            if spelled := READING_IN_BRACKETS.fullmatch(surface):
                reading = hiragana(spelled[1]) + HONORIFIC_READINGS.get(spelled[2], spelled[2])
                # 刑事(デカ) is still the dictionary word けいじ; a name has no other reading to look up.
                if "固有名詞" in morpheme.part_of_speech():
                    lemma_reading = reading
            result.append(Token(
                surface=surface,
                lemma=lemma,
                normalized=morpheme.normalized_form() or surface,
                reading=reading,
                pos=tuple(morpheme.part_of_speech()),
                start=start,
                end=end,
                lemma_reading=lemma_reading,
            ))
            cursor = end
        return tuple(result)

    def _lemma_reading(self, morpheme, lemma: str, fallback: str) -> str:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            canonical_word_id = morpheme.get_word_info().dictionary_form_word_id

        for candidate in self._dictionary.lookup(lemma):
            if (
                candidate.dictionary_id() == morpheme.dictionary_id()
                and candidate.word_id() == canonical_word_id
            ):
                return hiragana(candidate.reading_form() or lemma)
        return fallback


def is_eligible(token: Token) -> bool:
    if token.pos[0] in EXCLUDED_MAJOR_POS or any(part in EXCLUDED_SUBPOS for part in token.pos[1:3]):
        return False
    if token.lemma in AUXILIARY_LEMMAS or (len(token.surface) == 1 and not KANJI.search(token.surface)):
        return False
    return bool(JAPANESE.search(token.surface))


def select_spans(
    text: str, tokens: tuple[Token, ...],
    phrases: Mapping[str, Mapping[str, str]], compounds: Mapping[str, Mapping[str, str]],
) -> list[Span]:
    """Known phrases first, then dictionary compounds, then single words."""
    spans = _phrase_spans(text, tokens, phrases)
    taken = [(span.start, span.end) for span in spans]
    spans += _compound_spans(text, tokens, taken, compounds)
    taken = [(span.start, span.end) for span in spans]
    index = 0
    while index < len(tokens):
        token = tokens[index]
        following = tokens[index + 1] if index + 1 < len(tokens) else None
        index += 1
        eligible = is_eligible(token)
        end = token.end
        if token.pos[:3] == VERBAL_NOUN and following and following.lemma == "する":
            index += 1
            end = following.end
            token = replace(
                token,
                lemma=f"{token.lemma}する",
                reading=token.reading + following.reading,
                lemma_reading=token.lemma_reading + following.lemma_reading,
                normalized=f"{token.normalized}する",
                pos=following.pos,
            )
        if eligible and not overlaps(token.start, end, taken):
            spans.append(Span(
                text[token.start:end], token.lemma, token.reading, token.pos, token.start, end,
                token.lemma_reading, token.normalized,
            ))
    return sorted(spans, key=lambda span: span.start)


def _phrase_spans(text: str, tokens: tuple[Token, ...], phrases: Mapping[str, Mapping[str, str]]) -> list[Span]:
    boundaries = {offset for token in tokens for offset in (token.start, token.end)}
    found: list[Span] = []
    for phrase, entry in phrases.items():
        end = 0
        while (start := text.find(phrase, end)) >= 0:
            end = start + len(phrase)
            # って inside 救って is not a phrase of its own.
            if start in boundaries and end in boundaries:
                found.append(_listed_span(phrase, entry, tuple(entry.get("pos", PHRASE_POS)), start, end))
    spans: list[Span] = []
    for span in sorted(found, key=lambda span: (span.start - span.end, span.start)):
        if not overlaps(span.start, span.end, [(taken.start, taken.end) for taken in spans]):
            spans.append(span)
    return spans


def _compound_spans(
    text: str, tokens: tuple[Token, ...], taken: list[tuple[int, int]], compounds: Mapping[str, Mapping[str, str]]
) -> list[Span]:
    spans: list[Span] = []
    index = 0
    while index < len(tokens):
        for size in range(min(COMPOUND_MAX_TOKENS, len(tokens) - index), 1, -1):
            start, last = tokens[index].start, tokens[index + size - 1]
            surface = text[start:last.end]
            if surface in compounds and not overlaps(start, last.end, taken):
                spans.append(_listed_span(surface, compounds[surface], last.pos, start, last.end))
                index += size
                break
        else:
            index += 1
    return spans


def _listed_span(surface: str, entry: Mapping[str, str], pos: tuple[str, ...], start: int, end: int) -> Span:
    lemma, reading = entry["lemma"], entry["reading"]
    return Span(surface, lemma, reading, pos, start, end, entry.get("lemma_reading", reading), lemma)
