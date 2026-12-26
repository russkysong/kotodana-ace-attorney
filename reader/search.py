"""How the search box compares text, whatever the spelling."""
from __future__ import annotations

import unicodedata

from reader.kana import hiragana

LONG_VOWEL_OF = {
    char: long
    for row, long in (
        ("あかさたなはまやらわがざだばぱぁゃゎ", "あ"),
        ("いきしちにひみりぎじぢびぴぃ", "い"),
        ("うくすつぬふむゆるぐずづぶぷぅゅゔ", "う"),
        ("えけせてねへめれげぜでべぺぇ", "い"),
        ("おこそとのほもよろをごぞどぼぽぉょ", "う"),
    )
    for char in row
}


def search_key(text: str) -> str:
    """The same key as searchKey() in reader.js: no blanks or marks, katakana as hiragana, long vowels folded,
    so キンチョー, きんちょう and kinchou meet."""
    text = unicodedata.normalize("NFKC", text)
    kept = hiragana("".join(char for char in text if not char.isspace() and unicodedata.category(char)[0] not in "PS"))
    folded = []
    for index, char in enumerate(kept):
        long = LONG_VOWEL_OF.get(kept[index - 1], "") if index else ""
        if (char == "ー" and long) or (char, long) in {("お", "う"), ("え", "い")}:
            char = long
        folded.append(char)
    return "".join(folded)
