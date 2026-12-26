"""Puts the sections of a Trilogy script in the order a player reads them.

A script is a list of sections joined by jump commands: menus (8, 9) list one target per option, 10 jumps,
44 ends a press reply, 54 and 120 jump by raw entry number (out of range: leave the file), 53 does so once a flag
is set (the other text of a spot or topic already seen), 105 98 357 asks for evidence when no menu follows it, and
15 marks a testimony statement whose target is its press (待った) reply. A wrong answer is a branch that jumps back
to an earlier section so the player can try again; the right one runs on. Sections that nothing in the file jumps to,
and that the previous section does not fall into, are replies to shown evidence that the game looks up by itself.
In investigations the game's own tables (tables/investigation.json) name the sections that start each talk topic,
examined spot and evidence reply; each of those runs until the next one starts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from trilogy.scripts import Section

MENU = frozenset({8, 9})
EXITS = frozenset({8, 9, 10, 44, 54, 105, 120})
RAW_JUMPS = frozenset({54, 120})
WINDOW = 28
BACK_TO_MENU = 3
FLAG_JUMP = 53
PROMPT = 105
STATEMENT = 15
MAX_CHAIN = 60
CIRCLED = "①②③④⑤⑥⑦⑧⑨"
GAME_OVER = "審議の必要性を"
SCENE_HEADER = re.compile(r"^\d+月\s*\d+日")
OPTIONAL_TEXT_BOXES = 12


@dataclass(frozen=True)
class Placement:
    route: str = "main"
    label: str | None = None


@dataclass(frozen=True)
class Topic:
    label: str
    open: bool


@dataclass(frozen=True)
class Step:
    section: int
    placement: Placement
    topic: Topic | None = None


class ScenarioGraph:
    def __init__(
        self,
        sections: list[Section],
        entries: list[int] | None = None,
        starts: frozenset[int] = frozenset(),
        menu_returns: bool = False,
    ) -> None:
        """menu_returns: in an investigation, closing the window back to the menu ends a section."""
        self.sections = sections
        self.menu_returns = menu_returns
        self.count = len(sections)
        self.entries = entries if entries is not None else list(range(self.count))
        self.starts = starts

    def targets(self, args: list[int]) -> list[int]:
        found = []
        for value in args:
            index = value - 128
            if 0 <= index < len(self.entries) and self.entries[index] < self.count:
                found.append(self.entries[index])
        return found

    def exit(self, index: int) -> tuple[str, list[int]]:
        """How a section ends: ("menu", targets), ("goto", [t]), ("end", []) or ("fall", [next])."""
        exits = [(op, args) for op, args in self.sections[index].flow if op in EXITS]
        if exits:
            op, args = exits[-1]
            targets = self.targets(args)
            if op in MENU and targets:
                return "menu", targets
            if op in RAW_JUMPS:
                raw = self.targets([value + 128 for value in args[:1]])
                return ("goto", raw) if raw else ("end", [])
            if op in {10, 44} and targets:
                return "goto", targets[:1]
            if op == PROMPT:
                if args[:2] == [98, 357]:
                    return "end", []
            else:
                return "end", []
        flow = self.sections[index].flow
        if self.menu_returns and flow and flow[-1] == (WINDOW, [BACK_TO_MENU]):
            return "end", []
        if index + 1 < self.count and index + 1 not in self.starts:
            return "fall", [index + 1]
        return "end", []

    def branches(self, index: int) -> list[int]:
        return [
            target
            for op, args in self.sections[index].flow
            if op == FLAG_JUMP and len(args) > 1
            for target in self.targets([args[1] + 128])
        ]

    def press_target(self, index: int) -> int | None:
        for op, args in self.sections[index].flow:
            if op == STATEMENT:
                targets = self.targets(args[:1])
                return targets[0] if targets else None
        return None

    def is_statement(self, index: int) -> bool:
        return any(op == STATEMENT for op, _ in self.sections[index].flow)

    def text(self, index: int) -> str:
        return re.sub(r"\s+", "", "".join(text for _, text in self.sections[index].boxes))

    def chain(self, start: int, *, origin: int) -> tuple[list[int], bool]:
        """Sections run from start until a menu, a statement or the end; True if it jumps back to origin or earlier."""
        visited: list[int] = []
        current = start
        while len(visited) < MAX_CHAIN and current not in visited:
            if visited and self.is_statement(current):
                break
            visited.append(current)
            kind, targets = self.exit(current)
            if kind in {"menu", "end"}:
                break
            target = targets[0]
            if kind == "goto" and target <= origin:
                return visited, True
            current = target
        return visited, False

    def referenced(self) -> set[int]:
        seen: set[int] = set()
        for section in self.sections:
            for op, args in section.flow:
                if op in RAW_JUMPS:
                    seen.update(self.targets([value + 128 for value in args[:1]]))
                elif op == FLAG_JUMP:
                    seen.update(self.targets([value + 128 for value in args[1:2]]))
                elif op != 105:
                    seen.update(self.targets(args))
        return seen


def walkthrough(
    sections: list[Section],
    entries: list[int] | None = None,
    topics: dict[int, Topic] | None = None,
    answers: dict[int, int] | None = None,
    events: set[int] | None = None,
) -> list[Step]:
    """`answers` maps a section to the right option of the first menu reached from it (the autoplay data).
    `events` are the sections an investigation's setup code starts; any other section nothing reaches is an optional text."""
    topics = dict(topics or {})
    graph = ScenarioGraph(sections, entries, frozenset(topics), menu_returns=events is not None)
    count = graph.count
    placement: dict[int, Placement] = {}
    groups: dict[int, list[int]] = {}

    options_of: dict[int, list[int]] = {}

    def claim(members: list[int], place: Placement, menu: int | None = None) -> None:
        members = [member for member in members if member not in placement]
        if not members:
            return
        for member in members:
            placement[member] = place
        groups[members[0]] = members
        if menu is not None:
            options_of.setdefault(menu, []).append(members[0])

    press_of: dict[int, list[int]] = {}
    for index in range(count):
        target = graph.press_target(index)
        if target is None or target in placement:
            continue
        members = [target]
        while graph.exit(members[-1])[0] == "fall" and not graph.is_statement(members[-1] + 1):
            members.append(members[-1] + 1)
        members = [member for member in members if member not in placement]
        for member in members:
            placement[member] = Placement("press")
        if members:
            press_of[index] = members

    right_option: dict[int, int] = {}
    for start, option in (answers or {}).items():
        current = start
        while 0 <= current < count and graph.exit(current)[0] == "fall":
            current += 1
        if 0 <= current < count and graph.exit(current)[0] == "menu":
            right_option.setdefault(current, option)

    for index in range(count):
        kind, targets = graph.exit(index)
        if kind != "menu":
            continue
        chains = [graph.chain(target, origin=index) for target in targets]
        known = right_option.get(index)
        if known is not None and 0 <= known < len(chains):
            kept = set(chains[known][0])
            for number, (members, looped) in enumerate(chains):
                if number != known:
                    own = [member for member in members if member not in kept]
                    claim(own, Placement("wrong" if looped else "aside", f"選択肢{CIRCLED[number]}"), index)
            continue
        wrong = [looped for _, looped in chains]
        if any(wrong) and not all(wrong):
            right = [members for (members, looped) in chains if not looped]
            shared = set.intersection(*(set(members) for members in right)) if len(right) > 1 else set()
            for number, (members, looped) in enumerate(chains):
                if looped:
                    claim(members, Placement("wrong", f"選択肢{CIRCLED[number]}"), index)
                elif len(right) > 1:
                    own = [member for member in members if member not in shared]
                    claim(own, Placement("aside", f"選択肢{CIRCLED[number]}"), index)
            continue
        sets = [set(members) for members, _ in chains]
        shared = set.intersection(*sets) if sets else set()
        for number, (members, _) in enumerate(chains):
            own = [member for member in members if member not in shared]
            claim(own, Placement("aside", f"選択肢{CIRCLED[number]}"), index)

    is_court = any(graph.is_statement(index) for index in range(count))
    referenced = graph.referenced()
    for index in range(1, count):
        if index in placement or index in referenced:
            continue
        if graph.exit(index - 1)[0] == "fall":
            continue
        members, looped = graph.chain(index, origin=index - 1)
        if GAME_OVER in graph.text(index):
            claim(members, Placement("aside", "ゲームオーバー"))
        elif is_court and looped:
            claim(members, Placement("wrong", "証拠品"))
        elif events is not None and index not in events and index not in topics:
            own = []
            for member in members:
                if member != index and (member in events or member in topics or member in referenced):
                    break
                own.append(member)
            boxes = [box for member in own for box in sections[member].boxes]
            if len(boxes) <= OPTIONAL_TEXT_BOXES and not (boxes and SCENE_HEADER.match(boxes[0][1])):
                claim(own, Placement("aside", "その他"))

    for index in range(count):
        if index not in placement and GAME_OVER in graph.text(index) and "無罪" not in graph.text(index):
            claim([index], Placement("aside", "ゲームオーバー"))

    owner: dict[int, int] = {}
    for start in sorted(topics):
        queue = [start]
        while queue:
            current = queue.pop(0)
            if current in owner or (current != start and current in topics):
                continue
            owner[current] = start
            kind, targets = graph.exit(current)
            if kind != "fall":
                queue.extend(targets)
            for press in press_of.get(current, []):
                queue.append(press)
            queue.extend(graph.branches(current))
    for source in sorted(owner):
        usual = set(graph.chain(source, origin=source)[0])
        for target in graph.branches(source):
            members = []
            for member in graph.chain(target, origin=source)[0]:
                if member in usual or member in topics:
                    break
                members.append(member)
            claim([member for member in members if owner.get(member) == owner[source]], Placement("aside", "分岐"), source)
    members_of: dict[int, list[int]] = {}
    for member, start in sorted(owner.items()):
        members_of.setdefault(start, []).append(member)

    steps: list[Step] = []
    emitted: set[int] = set()

    def emit(member: int) -> None:
        if member in emitted:
            return
        emitted.add(member)
        start = owner.get(member)
        steps.append(Step(member, placement.get(member, Placement()), topics.get(start) if start is not None else None))
        for press in press_of.get(member, []):
            emit(press)
        for option in options_of.get(member, []):
            for option_member in groups[option]:
                emit(option_member)
        if member in topics:
            for topic_member in members_of.get(member, []):
                emit(topic_member)

    for index in range(count):
        place = placement.get(index, Placement())
        if index in owner and owner[index] != index:
            continue
        if place.route == "press" or (place.route != "main" and index not in groups):
            continue
        for member in groups.get(index, [index]) if place.route != "main" else [index]:
            emit(member)
    for index in range(count):
        emit(index)
    return steps
