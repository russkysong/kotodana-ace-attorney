"""Names the talk topics, examined spots and shown evidence of an investigation.

tables/investigation.json holds the entry numbers from the game's own tables. `required` lists the entries the
story needs: those blocks start open, the rest folded.
"""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from trilogy.scripts import ScriptKey, Section
from trilogy.walkthrough import Topic

TABLES = json.loads((Path(__file__).with_name("tables") / "investigation.json").read_text(encoding="utf-8"))
# A long scene is split into files a, b, c that share one table.
SPLIT_FILE = re.compile(r"(sc\d+(?:_\d+)*)[a-z]?")


class Labels:
    """The game's own names of topics and rooms."""

    def __init__(self, scenario: Path, number: int, key: ScriptKey):
        self.topics = _read_labels(scenario / f"gs{number}_sel.bin", key)
        self.rooms = _read_labels(scenario / f"gs{number}_ba.bin", key)


def _read_labels(path: Path, key: ScriptKey) -> list[str]:
    """Each label is a number, then text that ends in a zero."""
    if not path.is_file():
        return []
    blob = key.open(path)
    words = struct.unpack_from(f"<{len(blob) // 2}H", blob)
    labels: list[str] = []
    index = 1
    while index <= len(words):
        end = words.index(0, index) if 0 in words[index:] else len(words)
        labels.append("".join(map(chr, words[index:end])).replace("\u3000", " "))
        index = end + 2
    return labels


class Investigation:
    def __init__(self, game_id: str, stem: str, entries: list[int]):
        tables = TABLES[game_id]
        split = SPLIT_FILE.fullmatch(stem)
        self._table = tables["scenarios"].get(split.group(1)) if split else None
        self._choices = tables["choices"].get(stem, {})
        self._entries = entries

    def _section(self, entry: int) -> int | None:
        return self._entries[entry] if 0 <= entry < len(self._entries) else None

    def events(self) -> set[int] | None:
        """Sections the game starts by itself; None in court."""
        if not self._table:
            return None
        return {section for entry in self._table["events"] if (section := self._section(entry)) is not None}

    def answers(self) -> dict[int, int]:
        """The right option of a question, by a section that leads to it."""
        answers: dict[int, int] = {}
        for entry, option in self._choices.items():
            section = self._section(int(entry))
            if section is not None:
                answers.setdefault(section, option)
        return answers

    def topics(self, sections: list[Section], labels: Labels) -> dict[int, Topic]:
        if not self._table:
            return {}
        required = self._table.get("required")
        topics: dict[int, Topic] = {}

        def add(entry: int, label: str, open_by_default: bool) -> None:
            section = self._section(entry)
            if section is not None and section < len(sections) and sections[section].boxes:
                topics[section] = Topic(label, open_by_default if required is None else entry in required)

        def named(verb: str, names: list[str], number: int) -> str:
            name = names[number] if 0 <= number < len(names) else ""
            return f"{verb}：{name}" if name else verb

        for item in self._table["examine"]:
            add(item["entry"], named("調べる", labels.rooms, item["room"]), False)
        for item in self._table["show"]:
            add(item["entry"], "つきつける：ほかの証拠品" if item["generic"] else "つきつける", False)
        for item in self._table["talk"]:
            add(item["entry"], named("話す", labels.topics, item["topic"]), True)
        return topics
