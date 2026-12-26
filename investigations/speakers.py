"""Who speaks in a script file, and the colour of each name."""
from __future__ import annotations

import json
from pathlib import Path

UNKNOWN = "？？？"


class Speakers:
    def __init__(self, table: Path):
        payload = json.loads(table.read_text(encoding="utf-8"))
        self._speakers = payload["ids"]
        self._narration = payload.get("narration", [])
        self._colors = payload["colors"]

    def find(self, number: int | str | None) -> tuple[str | None, str, str]:
        """(name, author id, kind of line)"""
        if number is None or number in self._narration:
            return None, "", "narration"
        entry = self._speakers.get(str(number), {})
        return entry.get("speaker") or UNKNOWN, entry.get("author_id") or f"id{number}", "speech"

    def colors(self, authors: set[str]) -> dict[str, str]:
        return {author: self._colors.get(author, self._colors["unknown"]) for author in sorted(authors)}
