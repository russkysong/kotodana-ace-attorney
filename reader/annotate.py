"""Turns a line of script into HTML whose words can be tapped."""
from __future__ import annotations

import html
import json
from collections.abc import Iterator
from dataclasses import dataclass, field, replace

from reader.analyzer import Analyzer, select_spans
from reader.glossary import Glossary, word_key
from reader.hanja import hanja_reading
from reader.kana import KANJI, SMALL_VOWELS, hiragana, normalized
from reader.names import Names
from reader.neighbors import counted_people, neighbor_entry
from reader.pronunciation import spoken_kana
from reader.readings import override_readings, reading_in_context
from reader.vocal_sounds import is_vocal_sound
from reader.word_senses import find_sense
from reader.words import CHARACTER, STORY_TERM, Entry, Span, Token, overlaps

LINE_CONTEXT = 24
PERSON_POS = "인명"
PROPER_NOUN = "固有名詞"
STUDY, TERM, PERSON, NAME = "study", "term", "person", "name"
CLASSES = {
    STUDY: "study-word",
    TERM: "reference-word",
    PERSON: "reference-word character-name",
    NAME: "reference-word character-name",
}
BASIC_WORDS = frozenset("""
    ある 有る 在る そう よう あの あれ ああ いつ いや これ それ どれ ここ そこ あそこ
    どこ この その どの こう どう こんな そんな あんな どんな わたし わたくし あたし ぼく
    おれ おまえ あなた あんた あたくし わし わたしたち おれたち ぼくら だれ はい いいえ うん
    ううん ええ ええと えっと あのう おお あら おや ほら ねえ ねー はあ はぁ うぅ あー
    あっ うっ えっ おっ ふっ ふう ふぅ です ます だ じゃ じゃあ けど けれど けれども でも
    だから そして それで それでは では それじゃ って という ている てる である んです のです
    ありがとう ありがとうございます こんにちは こんばんは おはよう さようなら さよなら ごめん
    ごめんなさい すみません こと もの ため ところ とこ わけ はず まま する なる いる くる
    いく みる できる ない いい なに なん なぜ
""".split())
# Kana that could be several words. The kanji spellings stay marked.
AMBIGUOUS_KANA = frozenset({"つく", "つける", "かん", "つる", "しょう"})


@dataclass
class Annotated:
    html: str = ""
    spoken: str = ""
    """The text with every word that has kanji written as its reading."""
    meanings: list[str] = field(default_factory=list)
    terms: list[dict] = field(default_factory=list)
    spoken_rows: list[str] = field(default_factory=list)
    """Each row's text with every word that has kanji written as its reading — read-aloud's units."""

    def add_text(self, text: str) -> None:
        self.html += html.escape(text)
        self.spoken += text


def _is_basic(span: Span, entry: Entry) -> bool:
    if KANJI.search(span.surface):
        return False
    forms = {
        hiragana(normalized(word)).translate(SMALL_VOWELS) for word in (span.surface, span.lemma, entry.lemma)
    }
    return bool(forms & (BASIC_WORDS | AMBIGUOUS_KANA))


def _moved(item: Span | Token, offset: int):
    return replace(item, start=item.start + offset, end=item.end + offset)


def _category(span: Span, entry: Entry) -> str:
    if entry.source == STORY_TERM:
        return PERSON if entry.pos_ko == PERSON_POS else TERM
    return NAME if PROPER_NOUN in span.pos and not entry.meanings_ko else STUDY


class Annotator:
    def __init__(self, game_id: str, analyzer: Analyzer):
        self._analyzer = analyzer
        self._glossary = Glossary(game_id)
        self._names = Names(game_id)

    def annotate(self, text: str) -> Annotated:
        """Each row of a text box is analysed by itself, but read in the light of the rows around it."""
        result = Annotated()
        rows = text.split("\n")
        for number, row in enumerate(rows):
            if number:
                result.html += "<br>"
            result.spoken_rows.append("")
            lead, tail = "".join(rows[:number])[-LINE_CONTEXT:], "".join(rows[number + 1:])[:LINE_CONTEXT]
            self._annotate_row(result, row, lead, tail)
        return result

    def annotate_line(self, text: str) -> Annotated:
        """One text box's rows, each kept apart so read-aloud can replay them one by one."""
        return self.annotate(text)

    def _annotate_row(self, result: Annotated, text: str, lead: str, tail: str) -> None:
        cursor = 0
        for span, entry, category in self._words(text, lead, tail):
            result.add_text(text[cursor:span.start])
            self._add_word(result, span, entry, category)
            cursor = span.end
        result.add_text(text[cursor:])
        result.spoken_rows[-1] = result.spoken

    def _words(self, text: str, lead: str, tail: str) -> Iterator[tuple[Span, Entry, str]]:
        tokens = self._analyzer.tokenize(text)
        names, spans = self._select(text, tokens)
        context, offset = lead + text + tail, len(lead)
        context_tokens = tuple(_moved(token, offset) for token in tokens)
        for span in sorted([*names, *spans], key=lambda span: span.start):
            if span in names:
                entry = Entry(span.surface, span.reading, "고유명사", source=CHARACTER)
                yield span, self._with_spelling(entry), PERSON
                continue
            found = self._look_up(context, _moved(span, offset), context_tokens)
            if found is None:
                continue
            span, entry, category = _moved(found[0], -offset), found[1], found[2]
            if _is_basic(span, entry) or is_vocal_sound(span.surface, span.pos[0], text[span.end:span.end + 1]):
                continue
            yield span, entry if category == STUDY else self._with_spelling(entry), category

    def _select(self, text: str, tokens: tuple[Token, ...]) -> tuple[list[Span], list[Span]]:
        spans = select_spans(text, tokens, self._glossary.phrases, self._glossary.compounds)
        # A longer story term keeps the name inside it.
        names = [
            name for name in self._names.find(text, tokens)
            if not any(
                span.start <= name.start and name.end <= span.end
                and span.end - span.start > name.end - name.start
                and self._glossary.resolve(span).source == STORY_TERM
                for span in spans
            )
        ]
        claimed = [(name.start, name.end) for name in names]
        spans = [span for span in spans if not overlaps(span.start, span.end, claimed)]
        spans += counted_people(text, tokens, [(span.start, span.end) for span in spans])
        return names, override_readings(text, spans, tokens, claimed)

    def _look_up(self, text: str, span: Span, tokens: tuple[Token, ...]) -> tuple[Span, Entry, str] | None:
        """None when the letters turn out not to be a word."""
        read = reading_in_context(text, span)
        entry = self._glossary.resolve(read)
        if not entry.meanings_ko and read != span:
            entry = self._glossary.resolve(span)
            read = replace(span, reading=read.reading)
        if neighbor := neighbor_entry(text, read, tokens):
            entry = entry if entry.meanings_ko else neighbor
        elif entry.source != STORY_TERM and (sense := find_sense(text, read, entry)):
            if sense.entry is None:
                return None
            return read, sense.entry, NAME if sense.is_name else _category(read, sense.entry)
        return read, entry, _category(read, entry)

    def _with_spelling(self, entry: Entry) -> Entry:
        return entry if entry.meanings_ko else replace(
            entry, meanings_ko=(self._names.spelling(entry.lemma, entry.reading),)
        )

    def _add_word(self, result: Annotated, span: Span, entry: Entry, category: str) -> None:
        # The analyzer gives back the kanji itself for a word it cannot read.
        reading = "" if KANJI.search(span.reading) else span.reading
        key = word_key(entry.lemma, entry.reading)
        attributes = {
            "class": CLASSES[category],
            "data-category": category,
            "tabindex": "0",
            "data-word": span.surface,
            "data-lemma": entry.lemma,
            "data-key": key,
            "data-reading": reading,
            "data-pos": entry.pos_ko,
            "data-meanings-ko": json.dumps(entry.meanings_ko, ensure_ascii=False, separators=(",", ":")),
            "data-say": spoken_kana(span.surface, reading),
            "data-hanja-ko": hanja_reading(entry.lemma),
            "data-about-ko": entry.about_ko,
            "data-kana-for": entry.kana_spelling_of,
        }
        tag = " ".join(f'{name}="{html.escape(value)}"' for name, value in attributes.items() if value)
        surface = html.escape(span.surface)
        has_ruby = bool(reading and KANJI.search(span.surface))
        content = f"<ruby>{surface}<rt>{html.escape(reading)}</rt></ruby>" if has_ruby else surface
        result.html += f"<span {tag}>{content}</span>"
        result.spoken += reading if has_ruby else span.surface
        result.meanings += entry.meanings_ko
        if category == TERM:
            result.terms.append({
                "key": key, "lemma": entry.lemma, "reading": reading,
                "meaningsKo": entry.meanings_ko, "aboutKo": entry.about_ko,
            })
