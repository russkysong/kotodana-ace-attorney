"""Character names: where they stand in a line, and how to spell them in Korean."""
from __future__ import annotations

from reader.kana import hiragana
from reader.words import Span, Token, load_words, overlaps

EARLIER_GAMES = {"aa2": ("aa1",), "aa3": ("aa1", "aa2"), "aai2": ("aai1",)}
HANGUL_ROWS = {
    "": "아이우에오", "か": "카키쿠케코", "が": "가기구게고", "さ": "사시스세소", "ざ": "자지즈제조",
    "た": "타치츠테토", "だ": "다지즈데도", "な": "나니누네노", "は": "하히후헤호", "ば": "바비부베보",
    "ぱ": "파피푸페포", "ま": "마미무메모", "ら": "라리루레로",
}
KANA_ROWS = {
    "": "あいうえお", "か": "かきくけこ", "が": "がぎぐげご", "さ": "さしすせそ", "ざ": "ざじずぜぞ",
    "た": "たちつてと", "だ": "だぢづでど", "な": "なにぬねの", "は": "はひふへほ", "ば": "ばびぶべぼ",
    "ぱ": "ぱぴぷぺぽ", "ま": "まみむめも", "ら": "らりるれろ",
}
SYLLABLES = {kana: hangul for row in KANA_ROWS for kana, hangul in zip(KANA_ROWS[row], HANGUL_ROWS[row], strict=True)}
SYLLABLES |= {"や": "야", "ゆ": "유", "よ": "요", "わ": "와", "を": "오", "ゔ": "브"}
SYLLABLES |= dict(zip("ぁぃぅぇぉゃゅょ", "아이우에오야유요", strict=True))
for _kana, _hangul in {
    "き": "캬큐쿄", "ぎ": "갸규교", "し": "샤슈쇼", "じ": "자주조", "ち": "차추초", "に": "냐뉴뇨",
    "ひ": "햐휴효", "び": "뱌뷰뵤", "ぴ": "퍄퓨표", "み": "먀뮤묘", "り": "랴류료",
}.items():
    SYLLABLES |= {_kana + small: hangul for small, hangul in zip("ゃゅょ", _hangul, strict=True)}
SYLLABLES |= {
    "しぇ": "셰", "じぇ": "제", "ちぇ": "체", "てぃ": "티", "でぃ": "디", "とぅ": "투", "どぅ": "두", "でゅ": "듀",
    "ふぁ": "파", "ふぃ": "피", "ふぇ": "페", "ふぉ": "포", "うぃ": "위", "うぇ": "웨", "うぉ": "워",
    "つぁ": "차", "つぉ": "초", "ゔぁ": "바", "ゔぃ": "비", "ゔぇ": "베", "ゔぉ": "보",
}
FINAL = {"ん": 4, "っ": 19}
LONG_BEFORE_U = frozenset(kana for row in KANA_ROWS.values() for kana in (row[2], row[4])) | set("ゅょゆよ")


def hangul(reading: str) -> str:
    """A Japanese name in Korean letters: ツ is 츠, a first カ is 카, long vowels are left out."""
    kana = hiragana(reading)
    out: list[str] = []
    index = 0
    while index < len(kana):
        char = kana[index]
        previous = kana[index - 1] if index else ""
        if char == "ー" or (char == "う" and previous in LONG_BEFORE_U):
            index += 1
            continue
        if char in FINAL:
            if out and "가" <= out[-1] <= "힣" and (ord(out[-1]) - 0xAC00) % 28 == 0:
                out[-1] = chr(ord(out[-1]) + FINAL[char])
            index += 1
            continue
        size = 2 if kana[index : index + 2] in SYLLABLES else 1
        piece = kana[index : index + size]
        out.append(SYLLABLES.get(piece, " " if piece in " 　・|" else piece))
        index += size
    return "".join(out)


class Names:
    def __init__(self, game_id: str):
        listed = load_words("ours/character_names.json")
        self._readings: dict[str, str] = {}
        for game in (*EARLIER_GAMES.get(game_id, ()), game_id):
            for name in listed.get(game, []):
                if self._readings.setdefault(name["surface"], name["reading"]) != name["reading"]:
                    raise ValueError(f"two readings for {name['surface']}")
        self._spellings = load_words("ours/name_spelling_ko.json")["spelling"]

    def find(self, text: str, tokens: tuple[Token, ...]) -> list[Span]:
        boundaries = {offset for token in tokens for offset in (token.start, token.end)}
        found: list[Span] = []
        for name, reading in self._readings.items():
            end = 0
            while (start := text.find(name, end)) >= 0:
                end = start + len(name)
                if start in boundaries and end in boundaries:
                    found.append(Span(name, name, reading, ("名詞", "固有名詞"), start, end))
        spans: list[Span] = []
        for span in sorted(found, key=lambda span: (span.start - span.end, span.start)):
            if not overlaps(span.start, span.end, [(taken.start, taken.end) for taken in spans]):
                spans.append(span)
        return spans

    def spelling(self, name: str, reading: str) -> str:
        return self._spellings.get(name) or hangul(reading or name)
