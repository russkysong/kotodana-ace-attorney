"""Reads 逆転検事 and 逆転検事2 from the Ace Attorney Investigations Collection."""
from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from investigations import files, game1, game2
from investigations.scenes import (
    FULL_WIDTH,
    episode_number,
    has_people_to_talk_to,
    scene_chapter,
    scene_id,
    scene_kind,
    scene_order,
    scene_title,
)
from reader.colors import KENJI
from reader.library import Case, number_repeats
from reader.page import Game, Scene
from reader.script_line import ScriptLine

TABLES = Path(__file__).with_name("tables")
OBJECT_NAMES = json.loads((TABLES / "object_names.json").read_text(encoding="utf-8"))
CASE_TITLES = json.loads((TABLES / "cases.json").read_text(encoding="utf-8"))
PRESS_LABEL = "ゆさぶる"
GAMES = [
    Game("aai1", "逆転検事", KENJI, PRESS_LABEL, OBJECT_NAMES),
    Game("aai2", "逆転検事2", KENJI, PRESS_LABEL, OBJECT_NAMES),
]
READERS = {"aai1": game1, "aai2": game2}
LONGEST_REPEAT = 30
WORD_CHARACTERS = 4
# Pieces of the makers' own notes, which the game never shows.
MAKER_NOTE = re.compile(
    r"カット予定）$|^（仮）|会話（仮）$|^イベント開始$|^削除(?:願います。)?$|^当たりの削除を|^でられない。$|現場推理できなくなり"
)


def used_files(install: Path, game: Game) -> list[Path]:
    return files.used_files(install, READERS[game.id].PREFIX)


def read_cases(install: Path, game: Game) -> list[Case]:
    scripts = {name: lines for name, lines in READERS[game.id].read_scripts(install) if lines}
    cases = []
    for number, title in enumerate(CASE_TITLES[game.id]):
        names = sorted((name for name in scripts if episode_number(name) == number), key=scene_order)
        scenes = [_scene(game, number, title, name, scripts[name]) for name in names]
        cases.append(Case(title, number_repeats(scenes)))
    return cases


def _scene(game: Game, number: int, case_title: str, name: str, lines: list[ScriptLine]) -> Scene:
    kind, chapter = scene_kind(name, lines), scene_chapter(name)
    kept = prepare_lines(lines, has_people_to_talk_to(name))
    return Scene(
        id=scene_id(name),
        label=scene_title(lines) or kind,
        case=f"sce{number}",
        heading=f"第{number + 1}話　{case_title} · {chapter}".translate(FULL_WIDTH),
        lines=kept,
        speaker_colors=READERS[game.id].SPEAKERS.colors({line.author_id for line in kept if line.author_id}),
        chapter=chapter,
        kind=kind,
    )


def prepare_lines(lines: list[ScriptLine], group_by_person: bool) -> list[ScriptLine]:
    """Without the makers' notes and repeats. Only files of talks keep whom a topic is with."""
    return drop_repeats([
        line if group_by_person else replace(line, talk_target="")
        for line in lines if not MAKER_NOTE.search(_compact(line.text))
    ])


def drop_repeats(lines: list[ScriptLine]) -> list[ScriptLine]:
    """The files store some passages twice in a row, once per state of the scene. Silences and cries do repeat."""
    keys = [replace(line, text=_compact(line.text)) for line in lines]
    kept: list[int] = []
    index = 0
    while index < len(lines):
        for size in range(1, min(LONGEST_REPEAT, len(kept)) + 1):
            if keys[index] != keys[kept[-size]]:
                continue
            passage = keys[index : index + size]
            if passage == [keys[number] for number in kept[-size:]] and any(map(_has_words, passage)):
                index += size
                break
        else:
            kept.append(index)
            index += 1
    return [lines[number] for number in kept]


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _has_words(line: ScriptLine) -> bool:
    return line.kind != "choice" and len(set(re.findall(r"[ぁ-ゖァ-ヺ一-鿿々]", line.text))) >= WORD_CHARACTERS
