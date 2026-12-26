"""逆転検事: folds the optional parts of a script by its row numbers.

The menus and jumps sit in the packed program, so the message files alone do not say which box answers what.
tables/game1_segments.json records it as numbers: each segment is [first row, last row, kind, required, reference, extra],
where the reference points at a name in the game's own autoplay data and extra is the pressed statement's row
or the number of the wrong option.
"""
from __future__ import annotations

import re
from bisect import bisect_right
from collections import defaultdict
from dataclasses import replace

from reader.script_line import ScriptLine

UNCERTAIN = "XX"
NOBODY = "NN"
VERBS = {"talk": "話す", "look": "調べる"}
SHOWN = "証拠品を見せる"
CIRCLED = "①②③④⑤⑥"
SNIPPET = 15
REFERENCE_KINDS = {"select": "s", "inquiry": "i"}
# The autoplay names carry the maker's own notes, such as a leading step word.
MAKER_NOTE = re.compile(r"^(?:推理|つきつけ)[、,]|[（(].*[）)]$|既読$")


def voice_at(voices: list[list], row: int) -> str | None:
    index = bisect_right(voices, row, key=lambda change: change[0]) - 1
    code = voices[index][1] if index >= 0 else UNCERTAIN
    return None if code == UNCERTAIN else code


def scene_number(asset_name: str) -> int:
    return int(re.search(r"(?:sce|partner)(\d+)", asset_name).group(1))


def reference_names(tables: dict[tuple[str, int], list[tuple]]) -> dict[int, dict[str, str]]:
    names: dict[int, dict[str, str]] = defaultdict(dict)
    for (kind, scene), records in tables.items():
        for number, record in enumerate(records):
            names[scene][f"{REFERENCE_KINDS[kind]}{number}"] = MAKER_NOTE.sub("", record[0]).strip()
    return dict(names)


def _title(kind: str, text: str, name: str) -> str:
    if kind == "show":
        return SHOWN
    compact = re.sub(r"\s+", "", text)
    snippet = compact[:SNIPPET] + ("…" if len(compact) > SNIPPET else "")
    return f"{VERBS[kind]}：{name or snippet}"


def _place(line: ScriptLine, kind: str, extra: int) -> ScriptLine:
    if kind == "press":
        return replace(line, route="press")
    if kind == "wrong":
        return replace(line, route="wrong", choice_label=f"選択肢{CIRCLED[extra - 1]}" if extra else None)
    return replace(line, route="aside", choice_label="その他")


def fold_lines(
    rows: list[tuple[int, ScriptLine]],
    segments: list[list],
    names: dict[str, str],
    inserts: dict[int | None, list[ScriptLine]] | None = None,
) -> list[ScriptLine]:
    """Every box stays; only a reply to 待った！ moves, up under the statement it answers.

    `inserts` are lines from other files, by the row they follow; None is the end of the scene.
    """
    inserts = dict(inserts or {})
    segment_of = {
        row: segment for segment in segments for row, _ in rows if segment[0] <= row <= segment[1]
    }
    text_at = {row: line.text for row, line in rows}
    pressed: dict[int, list[ScriptLine]] = defaultdict(list)
    placed: list[tuple[int, ScriptLine]] = []
    for row, line in rows:
        segment = segment_of.get(row)
        if segment is None:
            placed.append((row, line))
            continue
        first, _, kind, required, reference, extra = segment
        if kind in VERBS or kind == "show":
            title = _title(kind, text_at[first], names.get(reference or "", ""))
            placed.append((row, replace(line, topic=title, topic_open=bool(required))))
        elif kind == "press":
            if extra not in text_at:
                raise ValueError(f"no statement at row {extra}")
            pressed[extra].append(_place(line, kind, extra))
        else:
            placed.append((row, _place(line, kind, extra)))
    lines: list[ScriptLine] = []
    order = [row for row, _ in placed]
    for (row, line), following in zip(placed, [*order[1:], None]):
        lines.append(line)
        lines.extend(pressed.pop(row, []))
        if row in inserts:
            if row in segment_of and segment_of[row] is segment_of.get(following):
                raise ValueError(f"row {row} is inside a fold")
            lines.extend(inserts.pop(row))
    lines.extend(inserts.pop(None, []))
    if inserts:
        raise ValueError(f"no row to insert after: {sorted(inserts)}")
    if pressed:
        raise ValueError(f"replies left without a statement: {sorted(pressed)}")
    return lines
