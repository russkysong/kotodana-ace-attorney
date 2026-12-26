"""Reads the scripts of 逆転検事2."""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from investigations.autoplay import load_autoplay
from investigations.files import script_files
from investigations.game2_blocks import parse_blocks
from investigations.game2_walkthrough import block_lines, lines_from_parts, scene_answers, walkthrough
from investigations.placements import Placement, load_placements
from investigations.scenes import episode_number, is_story_file
from investigations.speakers import Speakers
from reader.kana import JAPANESE
from reader.script_line import ScriptLine

PREFIX = "gk2"
TABLES = Path(__file__).with_name("tables")
SPEAKERS = Speakers(TABLES / "game2_speakers.json")
# The chess wording still holds the makers' empty entries and their notes on the right answer.
PLACEHOLDER = re.compile("きつもん|しつもん")
ANSWER_NOTE = re.compile(r"[（(](?:正解|様子を見るが正解)[）)]")


def read_scripts(install: Path) -> Iterator[tuple[str, list[ScriptLine]]]:
    autoplay = load_autoplay(install, PREFIX, ("select", "inquiry", "exam"))
    files = script_files(install, PREFIX)
    wording = {
        "moves": _option_texts(files["exam"]),
        "asks": _option_texts(files["exam_ask"]),
        "goals": _option_texts(files["exam_ask_title"]),
    }
    placements = load_placements(TABLES / "game2_placements.json")
    for name in sorted(files):
        if not is_story_file(name, PREFIX):
            continue
        answers = replace(scene_answers(autoplay, episode_number(name)), **wording)
        blocks = parse_blocks(files[name])
        inserts = _placed_lines(placements.get(name, []), files)
        lines = lines_from_parts(blocks, walkthrough(blocks, name, answers), SPEAKERS.find, answers, inserts)
        yield name, [replace(line, text=_blanks(line.text)) for line in lines if JAPANESE.search(line.text)]


def _option_texts(blob: bytes) -> dict[int, str]:
    texts = {number: block.boxes[0][1] for number, block in enumerate(parse_blocks(blob)) if block.boxes}
    return {
        number: ANSWER_NOTE.sub("", text).strip() for number, text in texts.items() if not PLACEHOLDER.search(text)
    }


def _placed_lines(
    placements: list[Placement], files: dict[str, bytes]
) -> dict[tuple[int, int] | None, list[ScriptLine]]:
    """The lines of the files a scene calls, by the box they follow."""
    inserts: dict[tuple[int, int] | None, list[ScriptLine]] = {}
    for placement in placements:
        for source in placement.sources:
            blocks = parse_blocks(files[source.name])
            inserts.setdefault(placement.position, []).extend(
                replace(line, topic=placement.title, topic_open=bool(placement.title) and placement.required)
                for line in block_lines(blocks, source.pick(list(range(len(blocks)))), SPEAKERS.find)
            )
    return inserts


def _blanks(text: str) -> str:
    """The oldest files write a blank as ＿."""
    return "\n".join(part.strip("＿").replace("＿", "　") for part in text.split("\n"))
