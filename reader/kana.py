from __future__ import annotations

import re
import unicodedata

JAPANESE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]")
KANJI = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
KANA_ONLY = re.compile(r"[\u3041-\u3096\u30a1-\u30faー]*")
SMALL_VOWELS = str.maketrans("ぁぃぅぇぉゎ", "あいうえおわ")


def hiragana(value: str) -> str:
    return "".join(chr(ord(char) - 0x60) if "ァ" <= char <= "ヶ" else char for char in value)


def is_kana(value: str) -> bool:
    return KANA_ONLY.fullmatch(value) is not None


def normalized(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip()
