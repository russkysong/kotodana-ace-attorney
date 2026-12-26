"""Reads 逆転裁判, 逆転裁判2 and 逆転裁判3 from the Ace Attorney Trilogy."""
from __future__ import annotations

import colorsys
import hashlib
import json
import re
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from reader.colors import SAIBAN
from reader.library import Case
from reader.page import Game, Scene
from reader.script_line import ScriptLine
from trilogy.investigation import Investigation, Labels
from trilogy.scripts import ScriptKey, entry_sections, parse_sections
from trilogy.walkthrough import walkthrough

PRESS_LABEL = "待った！"
GAMES = [
    Game("aa1", "逆転裁判", SAIBAN, PRESS_LABEL),
    Game("aa2", "逆転裁判2", SAIBAN, PRESS_LABEL),
    Game("aa3", "逆転裁判3", SAIBAN, PRESS_LABEL),
]
TABLES = Path(__file__).with_name("tables")
# Numbers of the name plates. "15@1" holds in case 1 only, because some numbers are used for different people.
SPEAKERS = json.loads((TABLES / "speakers.json").read_text(encoding="utf-8"))
NOBODY = 0
UNKNOWN = "？？？"
SCRIPT_FILE = re.compile(r"(?P<stem>sc(?P<case>\d+)(?:_(?P<scene>\d+(?:_\d+)*)(?P<branch>[a-z]?))?)_text\.mdt")
SCENE_NAME = re.compile(r"(?P<case>.+)\n(?P<scene>第.回.+)")


def scenario_folder(install: Path, game: Game) -> Path:
    return install / "PWAAT_Data/StreamingAssets" / f"GS{GAMES.index(game) + 1}" / "scenario"


def used_files(install: Path, game: Game) -> list[Path]:
    folder, number = scenario_folder(install, game), GAMES.index(game) + 1
    if not folder.is_dir():
        return []
    others = [folder / name for name in ("sys_mes.mdt", f"gs{number}_ba.bin", f"gs{number}_sel.bin")]
    return [*(path for _, path in _script_files(folder)), *(path for path in others if path.is_file())]


def read_cases(install: Path, game: Game, key: ScriptKey) -> list[Case]:
    folder = scenario_folder(install, game)
    labels = Labels(folder, GAMES.index(game) + 1, key)
    named = _first_game_cases(folder) if game.id == "aa1" else _named_cases(folder, key)
    cases = []
    for number, (title, files) in named:
        scenes = []
        for scene_id, label, path in files:
            lines = read_lines(game.id, path, labels, key)
            if lines:
                scenes.append(Scene(scene_id, label, f"sc{number}", title, lines, speaker_colors(lines)))
        cases.append(Case(title, scenes))
    return cases


def _script_files(folder: Path) -> list[tuple[re.Match, Path]]:
    found = [(match, path) for path in folder.iterdir() if (match := SCRIPT_FILE.fullmatch(path.name))]

    def order(item: tuple[re.Match, Path]):
        match = item[0]
        return int(match["case"]), [int(part) for part in (match["scene"] or "0").split("_")], match["branch"] or ""

    return sorted(found, key=order)


def _first_game_cases(folder: Path):
    """The first game keeps no names of its scenes, so these are written by hand."""
    names = json.loads((TABLES / "first_game_cases.json").read_text(encoding="utf-8"))
    files = defaultdict(list)
    for match, path in _script_files(folder):
        number, scene = int(match["case"]), (match["scene"] or "0") + (match["branch"] or "")
        files[number].append((f"sc{number}-{scene}", names[number]["scenes"][scene], path))
    return [(number, (names[number]["title"], found)) for number, found in files.items()]


def _named_cases(folder: Path, key: ScriptKey):
    """Case and scene names from the game's own list, matched to the script files in order."""
    listed: dict[str, list[str]] = defaultdict(list)
    for section in parse_sections(key.open(folder / "sys_mes.mdt")):
        if match := SCENE_NAME.fullmatch("\n".join(text for _, text in section.boxes)):
            scene = re.sub(r"\s+", "", match["scene"])
            listed[re.sub(r"\s+", "", match["case"])].append(f"{scene[:3]} {scene[3:]}")
    files = defaultdict(list)
    for match, path in _script_files(folder):
        if match["scene"]:
            files[int(match["case"])].append((match, path))
    cases = []
    for (number, found), (title, names) in zip(files.items(), listed.items(), strict=True):
        remaining = iter(names)
        scenes, name = [], ""
        for match, path in found:
            if not match["branch"]:
                name = next(remaining)
            label = f"{name} · 分岐{match['branch']}" if match["branch"] else name
            scenes.append((f"sc{number}-{match['scene'].replace('_', '-')}{match['branch']}", label, path))
        if next(remaining, None):
            raise ValueError(f"more scene names than script files in case {number}")
        cases.append((number, (title, scenes)))
    return cases


def read_lines(game_id: str, path: Path, labels: Labels, key: ScriptKey) -> list[ScriptLine]:
    match = SCRIPT_FILE.fullmatch(path.name)
    blob = key.open(path)
    sections, entries = parse_sections(blob), entry_sections(blob)
    found = Investigation(game_id, match["stem"], entries)
    lines: list[ScriptLine] = []
    for step in walkthrough(sections, entries, found.topics(sections, labels), found.answers(), found.events()):
        place = {
            "route": step.placement.route,
            "choice_label": step.placement.label,
            "topic": step.topic.label if step.topic else "",
            "topic_open": bool(step.topic and step.topic.open),
        }
        for number, text in sections[step.section].boxes:
            if number == NOBODY:
                line = ScriptLine(None, text, **place)
            else:
                name = _speaker(game_id, number, match["case"])
                line = ScriptLine(name, text, kind="speech", author_id=_author_id(name), **place)
            if line.speaker and lines and replace(lines[-1], text=text) == line:
                lines[-1] = replace(line, text=f"{lines[-1].text}\n{text}")
            else:
                lines.append(line)
    return lines


def _speaker(game_id: str, number: int, case: str) -> str:
    names = SPEAKERS[game_id]
    return names.get(f"{number}@{case}") or names.get(str(number)) or UNKNOWN


def _author_id(name: str) -> str:
    return "s" + hashlib.md5(name.encode(), usedforsecurity=False).hexdigest()[:8]


def speaker_colors(lines: list[ScriptLine]) -> dict[str, str]:
    """The main cast has fixed colours; everyone else gets one that follows from the name."""
    return {
        line.author_id: SPEAKERS["colors"].get(line.speaker) or _color_of(line.author_id)
        for line in lines if line.speaker
    }


def _color_of(author_id: str) -> str:
    hue = int(author_id[1:3], 16) / 255
    return "#" + "".join(f"{int(value * 255):02x}" for value in colorsys.hls_to_rgb(hue, 0.6, 0.45))
