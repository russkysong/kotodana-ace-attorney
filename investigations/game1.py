"""Reads the scripts of 逆転検事."""
from __future__ import annotations

import json
import re
import struct
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from investigations.autoplay import load_autoplay
from investigations.files import script_files
from investigations.game1_folds import NOBODY, fold_lines, reference_names, scene_number, voice_at
from investigations.placements import Placement, load_placements
from investigations.scenes import is_story_file
from investigations.speakers import Speakers
from reader.script_line import ScriptLine

PREFIX = "gk1"
TABLES = Path(__file__).with_name("tables")
SPEAKERS = Speakers(TABLES / "game1_speakers.json")
COMMAND = 0xFFFFFF
RECORD_SIZE = 16
LINE_BREAKS = frozenset({1, 0x0A, 0x0D})
PLAYER = "MI"
# Place and date cards, testimony titles and notebook notices belong to nobody.
NARRATION = re.compile(
    r"^(?:～.+～$|《.+》.*(?:記録した|書きかえた|書き換えた|書き直した)。?$|\d+月|同日|某月)"
)


def read_scripts(install: Path) -> Iterator[tuple[str, list[ScriptLine]]]:
    names = reference_names(load_autoplay(install, PREFIX, ("select", "inquiry")))
    segments = json.loads((TABLES / "game1_segments.json").read_text(encoding="utf-8"))
    # Per file, [row, speaker code] at every change of speaker. Worked out by reading, as the files name nobody.
    voices = json.loads((TABLES / "game1_voices.json").read_text(encoding="utf-8"))
    placements = load_placements(TABLES / "game1_placements.json")
    files = script_files(install, PREFIX)
    for file_name in sorted(files):
        if is_story_file(file_name, PREFIX):
            name = file_name.removeprefix(f"{PREFIX}_")
            yield file_name, fold_lines(
                _voiced_rows(files[file_name], voices.get(name, [])),
                segments.get(name, []),
                names.get(scene_number(name), {}),
                _placed_lines(placements.get(name, []), files, voices),
            )


def _is_script(code: int) -> bool:
    return (
        0x2000 <= code <= 0x206F
        or code == 0x2103
        or 0x3000 <= code <= 0x30FF
        or 0x4E00 <= code <= 0x9FFF
        or 0xFF00 <= code <= 0xFFEF
    )


def decode_box(codes: tuple[int, ...]) -> str:
    text = ""
    in_command = False
    for code in codes:
        if code == COMMAND:
            in_command = True
        elif _is_script(code):
            in_command = False
            text += chr(code)
        elif not in_command:
            text += "\n" if code in LINE_BREAKS else chr(code) if 32 <= code < 127 else ""
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def message_rows(blob: bytes) -> list[tuple[int, str]]:
    """(row in the makers' script sheet, text) of every box."""
    if not blob:
        return []
    count = struct.unpack_from("<I", blob)[0]
    offset = 4 + count * RECORD_SIZE
    rows = []
    for index in range(count):
        row, length = struct.unpack_from("<8xII", blob, 4 + index * RECORD_SIZE)
        text = decode_box(struct.unpack_from(f"<{length}I", blob, offset))
        offset += 4 * length
        if text:
            rows.append((row, text))
    return rows


def _voiced_rows(blob: bytes, voices: list[list]) -> list[tuple[int, ScriptLine]]:
    return [(row, _line(text, voice_at(voices, row))) for row, text in message_rows(blob)]


def _line(text: str, voice: str | None) -> ScriptLine:
    if voice == NOBODY or NARRATION.match(re.sub(r"\s+", "", text)):
        return ScriptLine(None, text)
    if text.startswith(("（", "(")):
        voice = PLAYER
    if voice is None:
        return ScriptLine(None, text, kind="speech")
    speaker, author_id, kind = SPEAKERS.find(voice)
    return ScriptLine(speaker, text, kind=kind, author_id=author_id)


def _placed_lines(
    placements: list[Placement], files: dict[str, bytes], voices: dict[str, list[list]]
) -> dict[int | None, list[ScriptLine]]:
    """The lines of the files a scene calls, by the row they follow."""
    inserts: dict[int | None, list[ScriptLine]] = {}
    for placement in placements:
        for source in placement.sources:
            rows = dict(_voiced_rows(files[f"{PREFIX}_{source.name}"], voices.get(source.name, [])))
            inserts.setdefault(placement.position, []).extend(
                replace(rows[row], topic=placement.title, topic_open=bool(placement.title) and placement.required)
                for row in source.pick(list(rows))
            )
    return inserts
