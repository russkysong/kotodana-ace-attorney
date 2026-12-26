"""Lays a game scene out the way it is played: lists to pick from, and testimony one statement at a time."""
from __future__ import annotations

import hashlib
import re
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from itertools import groupby

from reader.script_line import ScriptLine

TESTIMONY_HEADER = re.compile(r"[～~].+[～~]")
STATEMENT_BOXES = 2
LOOK, TALK, LOGIC, EVIDENCE, OTHER = "調べる", "話す", "ロジック", "証拠品を調べる", "その他"
GROUP_ORDER = (LOOK, TALK, LOGIC, EVIDENCE, OTHER)
SHOWN, SHOWN_ROW = "証拠品を見せる", "証拠品をつきつける"
WRONG = "誤答"
OTHER_TOPICS = re.compile(r"ゲームオーバー|ロジックの失敗|ムジュンの見つけ方|金属探知機の捜索")
NOTHING_THERE = "何もない場所"


@dataclass
class Row:
    name: str
    variants: list[list[ScriptLine]] = field(default_factory=list)


@dataclass
class Panel:
    groups: list[tuple[str, list[Row]]]


@dataclass
class Statement:
    lines: list[ScriptLine]
    replies: list[ScriptLine]


@dataclass
class Testimony:
    title: ScriptLine
    statements: list[Statement]
    rows: list[Row]


@dataclass
class Item:
    group: str
    name: str
    lines: list[ScriptLine]
    person: str = ""


def _said(lines: list[ScriptLine]) -> list[str]:
    return [f"{line.speaker or ''}:{re.sub(r'\s+', '', line.text)}" for line in lines]


def digest(lines: list[ScriptLine]) -> str:
    return hashlib.sha256("\n".join(_said(lines)).encode()).hexdigest()[:10]


def _folded(line: ScriptLine) -> bool:
    return bool(line.topic) or line.route in {"wrong", "aside"}


def _item(lines: list[ScriptLine], names: dict[str, str]) -> Item:
    first = lines[0]
    prefix, _, rest = first.topic.partition("：")
    if not first.topic:
        label = first.choice_label
        group, name = OTHER, label or WRONG
        if first.route == "wrong" and label:
            name = f"{WRONG}：{label}"
    elif prefix in {LOOK, TALK, EVIDENCE} and rest:
        group, name = prefix, rest
    elif first.topic == LOGIC:
        group, name = LOGIC, LOGIC
    elif OTHER_TOPICS.match(first.topic):
        group, name = OTHER, first.topic
    else:
        group, name = TALK, SHOWN_ROW if first.topic == SHOWN else first.topic
    name = names.get(digest(lines), name)
    if name == NOTHING_THERE:
        group = OTHER
    person = first.talk_target if group == TALK else ""
    shown = [replace(line, topic="", topic_open=False, talk_target="") for line in lines]
    if not first.topic:
        shown = [replace(line, route="main", choice_label=None) for line in shown]
    return Item(group, name, shown, person)


def _items(lines: list[ScriptLine], names: dict[str, str]) -> list[Item]:
    def fold(line: ScriptLine):
        return (line.topic, line.talk_target) if line.topic else ("", line.route, line.choice_label)

    return [_item(list(group), names) for _, group in groupby(lines, key=fold)]


def _within(part: list[str], whole: list[str]) -> bool:
    return any(whole[at : at + len(part)] == part for at in range(len(whole) - len(part) + 1))


def _without_repeats(items: list[Item]) -> list[Item]:
    """The files give a spot once per state of the scene; a reply that another already holds is left out."""
    said = [_said(item.lines) for item in items]
    return [
        item
        for at, item in enumerate(items)
        if not any(
            _within(said[at], other) and (len(other) > len(said[at]) or before < at)
            for before, other in enumerate(said)
            if before != at and items[before].person == item.person
        )
    ]


def _people(items: list[Item]) -> dict[str, str]:
    labels: dict[str, str] = {}
    for item in items:
        for line in item.lines:
            if item.person and line.speaker and line.author_id == item.person:
                labels.setdefault(item.person, line.speaker)
    return labels


def panel_from(lines: list[ScriptLine], names: dict[str, str]) -> Panel:
    items = _without_repeats(_items(lines, names))
    labels = _people(items)
    groups: OrderedDict[tuple[int, str], OrderedDict[str, Row]] = OrderedDict()
    for item in items:
        title = f"{TALK}：{labels.get(item.person, item.person)}" if item.person else item.group
        name = item.name
        rows = groups.setdefault((GROUP_ORDER.index(item.group), title), OrderedDict())
        if name == LOGIC:
            name = f"{LOGIC} {len(rows) + 1}"
        rows.setdefault(name, Row(name)).variants.append(item.lines)
    ordered = sorted(groups.items(), key=lambda entry: entry[0][0])
    return Panel([(title, list(rows.values())) for (_, title), rows in ordered])


def _testimony(lines: list[ScriptLine], start: int) -> tuple[Testimony, int] | None:
    """A header, then each statement with its replies to 待った！; wrong answers wait in the same menu."""
    statements: list[Statement] = []
    wrong: list[ScriptLine] = []
    at = end = start + 1
    pending: list[ScriptLine] = []
    while at < len(lines):
        line = lines[at]
        if line.topic or line.kind == "choice" or line.route == "aside":
            break
        if line.route == "wrong":
            pending.append(line)
            at += 1
            continue
        said: list[ScriptLine] = []
        while at < len(lines) and lines[at].route == "main" and lines[at].speaker and not lines[at].topic:
            said.append(lines[at])
            at += 1
        replies: list[ScriptLine] = []
        while at < len(lines) and lines[at].route == "press":
            until = _reply_end(lines, at)
            replies.extend(lines[at:until])
            at = until
        if not said or not replies or len(said) > STATEMENT_BOXES:
            break
        statements.append(Statement(said, replies))
        wrong.extend(pending)
        pending = []
        end = at
    if len(statements) < 2:
        return None
    rows = [Row(f"つきつける：{WRONG}", [wrong])] if wrong else []
    return Testimony(lines[start], statements, rows), end


def _reply_end(lines: list[ScriptLine], at: int) -> int:
    """A wrong pick in the middle of a reply is part of it; one after the reply belongs to the next menu."""
    end = at
    while at < len(lines) and lines[at].route in {"press", "wrong"} and not lines[at].topic:
        at += 1
        if lines[at - 1].route == "press":
            end = at
    return end


def _is_header(line: ScriptLine) -> bool:
    return line.speaker is None and bool(TESTIMONY_HEADER.fullmatch(re.sub(r"\s+", "", line.text)))


def _fold_sections(run: list[ScriptLine], names: dict[str, str]) -> list[list[ScriptLine] | Panel]:
    """Wrong answers at either end belong to the story beside them, and logic alone in the story stays open."""
    first = next((at for at, line in enumerate(run) if line.topic), None)
    if first is None:
        return [run]
    last = max(at for at, line in enumerate(run) if line.topic) + 1
    middle = run[first:last]
    to_pick = any(line.topic and _item([line], {}).group in {LOOK, TALK} for line in middle)
    sections: list[list[ScriptLine] | Panel] = [run[:first]]
    if to_pick:
        sections.append(panel_from(middle, names))
    else:
        for opened, group in groupby(middle, key=lambda line: line.topic_open):
            sections.append(list(group) if opened else panel_from(list(group), names))
    return [section for section in [*sections, run[last:]] if section]


def plan(lines: list[ScriptLine], names: dict[str, str] | None) -> list[list[ScriptLine] | Panel | Testimony]:
    """Without names only the cross-examinations are laid out; every other fold stays in the story."""
    sections: list[list[ScriptLine] | Panel | Testimony] = []
    story: list[ScriptLine] = []

    def close() -> None:
        if story:
            sections.append(list(story))
            story.clear()

    at = 0
    while at < len(lines):
        if _is_header(lines[at]) and (found := _testimony(lines, at)):
            testimony, end = found
            _drop_first_reading(story, testimony)
            close()
            sections.append(testimony)
            at = end
        elif names is not None and _folded(lines[at]):
            end = at
            while end < len(lines) and _folded(lines[end]):
                end += 1
            close()
            sections.extend(_fold_sections(lines[at:end], names))
            at = end
        else:
            story.append(lines[at])
            at += 1
    close()
    return sections


def _drop_first_reading(story: list[ScriptLine], testimony: Testimony) -> None:
    """A testimony is given once before it can be questioned; it is left out when it says exactly the same."""
    said = _said([testimony.title, *(line for statement in testimony.statements for line in statement.lines)])
    if _said(story[-len(said) :]) == said:
        del story[-len(said) :]
