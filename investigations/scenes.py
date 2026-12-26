"""What a script file's name says about its scene, and the title a reader knows the scene by."""
from __future__ import annotations

import re
import unicodedata

from reader.script_line import ScriptLine

SCENE_FILE = re.compile(r"(?:gk[12]_)?sce(\d+)_(.+)")
LOGIC_FILE = re.compile(r"logic(\d+)_.+")
PARTNER_FILE = re.compile(r"gk1_partner(\d+)_(\d+)")
# sce0_c2 and sce0_c3 are the demo's own cut of the first chapter; the full game tells it in sce0_c0.
NOT_STORY = re.compile(r"_unused|debug|_dl$|_tridl|^sce0_c[23]_", re.IGNORECASE)
TESTIMONY_TITLE = re.compile(r"～.+～")
PLACE_CARD = re.compile(
    r"^\s*(?:[０-９\s]+月[０-９\s]+日|同日)\s*(?P<time>[^\n]*(?:時|分|時刻)[^\n時分]{0,8}(?:時間[）)]?)?)\s*\n(?P<place>.+)$",
    re.S,
)
PLACE_CARD_LINES = 3
CLOCK = re.compile(r"(午[前後])\s*(\d+)時(?:\s*(\d+)分)?")
QUOTE_LENGTH = 24
SHORT_QUOTE = 5
FULL_WIDTH = str.maketrans("0123456789", "０１２３４５６７８９")
OPENING, STORY, PARTNER, LOGIC = range(4)


def is_story_file(name: str, prefix: str) -> bool:
    if NOT_STORY.search(name):
        return False
    if prefix == "gk1":
        return bool(re.match(r"gk1_sce\d+_", name) or PARTNER_FILE.fullmatch(name))
    return bool(SCENE_FILE.fullmatch(name) or LOGIC_FILE.fullmatch(name))


def _split(name: str) -> tuple[int, str]:
    """Episode number and the rest of the name."""
    if match := SCENE_FILE.fullmatch(name):
        return int(match[1]), match[2].lower()
    if match := LOGIC_FILE.fullmatch(name):
        return int(match[1]), name.lower()
    match = PARTNER_FILE.fullmatch(name)
    return int(match[1]), f"partner_{match[2]}"


def episode_number(name: str) -> int:
    return _split(name)[0]


def scene_id(name: str) -> str:
    episode, rest = _split(name)
    return f"sce{episode}-{rest.replace('_', '-')}"


def _group(rest: str) -> int:
    if rest == "opening":
        return OPENING
    return PARTNER if rest.startswith("partner_") else LOGIC if rest.startswith("logic") else STORY


def scene_order(name: str) -> tuple[int, int, str]:
    """An episode's opening, its story, then talks with the partner and logic."""
    episode, rest = _split(name)
    return episode, _group(rest), rest


def has_people_to_talk_to(name: str) -> bool:
    return any(part in _split(name)[1] for part in ("_free", "_npc", "_partner"))


def scene_kind(name: str, lines: list[ScriptLine]) -> str:
    rest = _split(name)[1]
    for is_kind, kind in (
        (rest.endswith("_op") or "opening" in rest, "導入"),
        (rest.endswith("_ed"), "結末"),
        ("_sr" in rest, "後日談"),
        (rest.startswith("logic"), "ロジック"),
        ("partner" in rest, "相棒"),
        ("_npc" in rest, "聞き込み"),
        ("_check" in rest, "調べる"),
        ("_free" not in rest and any(map(_testimony_title, lines)), "対決"),
    ):
        if is_kind:
            return kind
    return "捜査"


def scene_chapter(name: str) -> str:
    rest = _split(name)[1]
    if "_sr" in rest:
        return "後日談"
    if _group(rest) in (PARTNER, LOGIC):
        return "相棒との会話" if _group(rest) == PARTNER else "ロジック"
    chapter = re.match(r"c(\d+)_", rest)
    return f"第{int(chapter[1]) + 1 if chapter else 1}章".translate(FULL_WIDTH)


def _testimony_title(line: ScriptLine) -> str:
    return line.text if TESTIMONY_TITLE.fullmatch(re.sub(r"\s+", "", line.text)) else ""


def _one_line(text: str) -> str:
    return " ".join(text.replace("＿", " ").split())


def scene_title(lines: list[ScriptLine]) -> str:
    """What a reader can recognise a scene by: its testimony, else its place, else its first real line."""
    testimony = dict.fromkeys(_one_line(title).strip("～") for title in map(_testimony_title, lines) if title)
    if testimony:
        return "／".join(testimony)
    for line in lines[:PLACE_CARD_LINES]:
        card = PLACE_CARD.search(line.text)
        if card and "？" not in card["place"]:
            return _place(card)
    quotes = [quote for line in lines if not PLACE_CARD.search(line.text) and (quote := _quote(line.text))]
    if not quotes:
        return ""
    return f"「{next((quote for quote in quotes if len(quote) >= SHORT_QUOTE), quotes[0])}」"


def _place(card: re.Match) -> str:
    """The place with its time, which tells visits to the same place apart."""
    place = _one_line(card["place"])
    clock = CLOCK.search(unicodedata.normalize("NFKC", card["time"]))
    return f"{place} · {clock[1]}{clock[2]}:{int(clock[3] or 0):02d}" if clock else place


def _quote(text: str) -> str:
    """The start of a line, cut at a sentence end when one falls inside the limit."""
    spoken = re.sub(r"^[‥…―・\s]+", "", re.sub(r"[（）《》「」\s]", "", text))
    if len(spoken) > QUOTE_LENGTH:
        ends = [match.end() for match in re.finditer(r"[。！？]+", spoken[:QUOTE_LENGTH])]
        if ends and ends[-1] >= QUOTE_LENGTH // 2:
            spoken = spoken[: ends[-1]]
        else:
            spoken = spoken[: QUOTE_LENGTH - 1].rstrip("‥…、") + "…"
    return spoken.rstrip("。")
