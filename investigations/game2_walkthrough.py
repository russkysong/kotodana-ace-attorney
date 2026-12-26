"""Puts the blocks of a 逆転検事2 script in the order a player reads them.

A wrong answer comes back to its question. Everything stays in script order; only what the story does not need
is folded.
"""
from __future__ import annotations

import re
import struct
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace

from investigations.game2_blocks import (
    ANSWER,
    BACK_TO_MENU,
    BREAKS_TESTIMONY,
    CALL,
    CHESS_ASK,
    CHESS_GOAL,
    CHESS_LOST,
    CHESS_QUIET,
    CHESS_REPLY,
    CONTRADICTION_ITEM,
    CONTRADICTION_OTHER,
    CUT_SHOWN,
    FLAG_JUMPS,
    FLAG_ON,
    GAME_OVER_AT,
    ITEM_GET,
    JUMP,
    NO_SPOT,
    PROMPT_ITEM,
    SHOWN,
    SHOWN_OTHER,
    SPOT,
    STATEMENT,
    TOPIC,
    Block,
    Script,
)
from reader.script_line import ScriptLine

SNIPPET = 14
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫"
# Where each command keeps the block it leads to.
REACHES = (
    (0, (JUMP, CALL, *BACK_TO_MENU, CHESS_QUIET, CHESS_LOST)),
    (1, (ANSWER, PROMPT_ITEM)),
    (2, (CHESS_ASK, CHESS_REPLY)),
)
MAP_KINDS = frozenset({"check", "npc", "partner"})
KEEP_QUIET = "まだ様子を見る"
PLAYER_AUTHORS = frozenset({"mitsurugi", "shin"})
COMPANION_AUTHORS = frozenset({"mikumo", "itonoko", "shigaraki"})
DEV_NOTE = re.compile(r"[（(](?:ID|ＩＤ)違い[）)]|[（(]つきつけ後[）)]|既読$")


@dataclass(frozen=True)
class Place:
    route: str = "main"
    label: str | None = None


@dataclass(frozen=True)
class Answers:
    """What the autoplay data says for one scene. `chess` maps (file, block) to the position of the right move."""

    topics: dict[int, tuple[str, bool]] = field(default_factory=dict)
    names: dict[int, str] = field(default_factory=dict)
    answers: frozenset[int] = frozenset()
    spots: dict[tuple[int, int], tuple[str, bool]] = field(default_factory=dict)
    chess: dict[tuple[int, int], frozenset[int]] = field(default_factory=dict)
    moves: dict[int, str] = field(default_factory=dict)
    asks: dict[int, str] = field(default_factory=dict)
    goals: dict[int, str] = field(default_factory=dict)


def _snippet(block: Block) -> str:
    text = re.sub(r"\s+", "", block.boxes[0][1]) if block.boxes else ""
    return text[:SNIPPET] + ("…" if len(text) > SNIPPET else "")


def _needed(block: Block) -> bool:
    return bool(block.find(ITEM_GET, FLAG_ON, CHESS_ASK))


def scene_answers(tables: dict[tuple[str, int], list[tuple]], scene: int) -> Answers:
    names: dict[int, str] = {}
    topics: dict[int, tuple[str, bool]] = {}
    answers: set[int] = set()
    for record in tables.get(("select", scene), []):
        name = DEV_NOTE.sub("", record[0]).strip()
        options = struct.pack("<i", record[6])
        position, text_id = record[11], record[13]
        if not text_id and 0 <= position < 4:
            text_id = options[position]
            answers.add(text_id)
        if text_id and name:
            names[text_id] = name
            topics[text_id] = (name, bool(record[1]) or topics.get(text_id, ("", False))[1])
    spots: dict[tuple[int, int], tuple[str, bool]] = {}
    for record in tables.get(("inquiry", scene), []):
        key = (record[5], record[9])
        spots[key] = (DEV_NOTE.sub("", record[0]).strip(), bool(record[1]) or spots.get(key, ("", False))[1])
    chess: dict[tuple[int, int], set[int]] = defaultdict(set)
    for record in tables.get(("exam", scene), []):
        chess[record[4], record[5]].add(record[9])
    return Answers(topics, names, frozenset(answers), spots, {key: frozenset(value) for key, value in chess.items()})


FILE_NAME = re.compile(r"^sce(\d+)_c([0-9a-f]+)_(?:m[0-9a-f]+_)?(.+)$", re.IGNORECASE)


def chess_moves(chess: dict[tuple[int, int], frozenset[int]], name: str) -> dict[int, frozenset[int]]:
    """Block -> right moves. The table numbers a file chapter * 256 + file, and a map file by the story file it runs in."""
    match = FILE_NAME.match(name)
    if not match:
        return {}
    chapter, rest = int(match.group(2), 16), match.group(3)
    if re.fullmatch(r"[0-9a-fA-F]{2}", rest):
        number = chapter * 256 + int(rest, 16)
        return {block: moves for (file, block), moves in chess.items() if file == number}
    return {block: moves for (file, block), moves in chess.items() if file >> 8 == chapter}


@dataclass
class Part:
    """Boxes of one block that share a place on the page."""

    block: int
    start: int
    stop: int
    place: Place
    topic: str = ""
    topic_open: bool = False
    group: int | None = None


def walkthrough(blocks: list[Block], name: str = "", answers: Answers | None = None) -> list[Part]:
    answers = answers or Answers()
    place: dict[int, Place] = {}
    after: dict[int, list[int]] = defaultdict(list)
    topic: dict[int, tuple[int, str, bool]] = {}
    kind = name.rsplit("_", 1)[-1]
    script = Script(blocks, runs_on=kind not in MAP_KINDS)

    def claim(members: list[int], spot: Place, owner: int) -> None:
        for member in members:
            if script.valid(member) and member not in place and blocks[member].boxes and member != owner:
                place[member] = spot
                after[owner].append(member)

    right: set[int] = set()
    for block in blocks:
        right.update(args[1] for args in block.find(PROMPT_ITEM, BREAKS_TESTIMONY) if len(args) > 1)
        right.update(args[2] for args in block.find(CONTRADICTION_ITEM) if len(args) > 2)

    for index, block in enumerate(blocks):
        for _, line, press, wrong, *_ in (args for args in block.find(STATEMENT) if len(args) > 3):
            claim(script.chain(press, right | {index, wrong}), Place("press"), line)
            claim(script.chain(wrong, right | {index}), Place("wrong", "証拠品"), index)
        for args in block.find(CONTRADICTION_OTHER):
            claim(script.chain(args[0], right | {index}), Place("wrong", "証拠品"), index)
        for args in block.find(GAME_OVER_AT):
            claim(script.chain(args[0], right), Place("aside", "ゲームオーバー"), index)

    for index, block in enumerate(blocks):
        options = [args for args in block.find(ANSWER) if len(args) > 1 and script.valid(args[1])]
        if not options:
            continue
        # The question itself waits in the block after the menu; a wrong answer returns there.
        question = max([index, *script.exit(index)])
        looped = [script.returns_to(target, question) for _, target in options]
        known = [text in answers.answers for text, _ in options]
        if any(looped) and not all(looped):
            wrong = looped
        elif sum(known) == 1:
            wrong = [not value for value in known]
        else:
            wrong = None
        chains = [script.chain(target, {index, question}) for _, target in options]
        shared = set.intersection(*map(set, chains)) if len(chains) > 1 else set()
        good = {member for members, bad in zip(chains, wrong or []) if not bad for member in members}
        for number, ((text, _), members) in enumerate(zip(options, chains)):
            title = answers.names.get(text) or f"選択肢{CIRCLED[number]}"
            own = [member for member in members if member not in shared and member not in good]
            if wrong is None:
                claim(own, Place("aside", title), question)
            elif wrong[number]:
                claim(own, Place("wrong", title), question)

    def loses_time(target: int, question: int) -> bool:
        """A wrong move calls the opponent's taunt and goes back to the topics."""
        return any(blocks[member].find(CALL) for member in script.chain(target, {question}))

    right_moves = chess_moves(answers.chess, name)
    for index, block in enumerate(blocks):
        moves = [
            (args[2], answers.moves.get(args[1]) or f"選択肢{CIRCLED[number]}")
            for number, args in enumerate(block.find(CHESS_REPLY))
            if len(args) > 2
        ]
        moves += [(args[0], KEEP_QUIET) for args in block.find(CHESS_QUIET) if args]
        correct = right_moves.get(index) or frozenset(
            number for number, (target, _) in enumerate(moves) if not loses_time(target, index)
        )
        for number, (target, title) in enumerate(moves):
            if correct and number not in correct and script.valid(target):
                members = script.chain(target, {index})
                called = [call[0] for member in members for call in blocks[member].find(CALL) if call]
                claim([*members, *called], Place("wrong", title), index)
        for args in block.find(CHESS_LOST):
            if args and script.valid(args[0]):
                claim(script.chain(args[0], {index}), Place("aside", "ゲームオーバー"), index)

    starts: dict[int, tuple[str, bool]] = {}
    cut = None
    for index, block in enumerate(blocks):
        for code, args, _ in block.flow:
            if code == CUT_SHOWN and args:
                cut = args[0]
            elif code == TOPIC and len(args) > 1 and script.valid(args[1]):
                title, needed = answers.topics.get(args[0], ("", False))
                starts.setdefault(args[1], (title or f"話す：{_snippet(blocks[args[1]])}", needed or _needed(blocks[args[1]])))
            elif code == SPOT and len(args) > 1 and script.valid(args[1]):
                title, needed = answers.spots.get((cut, args[0]), ("", False))
                label = f"調べる：{title}" if title else f"調べる：{_snippet(blocks[args[1]])}"
                starts.setdefault(args[1], (label, needed or _needed(blocks[args[1]])))
            elif code == NO_SPOT and args and script.valid(args[0]):
                starts.setdefault(args[0], ("調べる：その他", False))
            elif code in {SHOWN, SHOWN_OTHER} and args and script.valid(args[-1]):
                target = args[-1]
                starts.setdefault(target, ("証拠品を見せる", _needed(blocks[target])))
    if kind in {"check", "npc"}:
        reached = {args[at] for block in blocks for at, codes in REACHES for args in block.find(*codes) if len(args) > at}
        verb = "調べる" if kind == "check" else "話す"
        for index, block in enumerate(blocks):
            if block.boxes and index not in starts and index not in reached:
                starts[index] = (f"{verb}：{_snippet(block)}", _needed(block))
    for start in sorted(starts):
        title, opened = starts[start]
        members = [member for member in script.chain(start, set(starts) - {start}) if member not in topic and member not in place]
        opened = opened or any(_needed(blocks[member]) for member in members)
        for member in members:
            topic[member] = (start, title, opened)

    for index, block in enumerate(blocks):
        for args in (args for args in block.find(*FLAG_JUMPS) if args):
            target = args[-1] if args[-1] > index else None
            if target is None or not script.valid(target) or target in topic or target in place or target in right:
                continue
            if target in script.chain(index) or not blocks[target].boxes or index not in topic:
                continue
            start, title, opened = topic[index]
            for member in script.chain(target, set(starts)):
                if member not in topic and member not in place:
                    topic[member] = (start, title, opened)
                    place[member] = Place("aside", "分岐")

    parts: list[Part] = []
    done: set[int] = set()

    def emit(index: int) -> None:
        if index in done:
            return
        done.add(index)
        block = blocks[index]
        spot = place.get(index, Place())
        group, title, opened = topic.get(index, (None, "", False))
        prompts = [shown for code, _, shown in block.flow if code == PROMPT_ITEM]
        split = prompts[-1] if prompts and spot.route == "main" else len(block.boxes)
        if split:
            parts.append(Part(index, 0, split, spot, title, opened, group))
        if split < len(block.boxes):
            parts.append(Part(index, split, len(block.boxes), Place("wrong", "証拠品"), title, opened, group))
        for follower in after.get(index, []):
            emit(follower)

    in_story = [index for index in range(len(blocks)) if index not in place]
    groups: dict[int, list[int]] = defaultdict(list)
    for index in sorted(topic):
        groups[topic[index][0]].append(index)
    for index in in_story:
        if index in topic:
            for member in groups[topic[index][0]]:
                emit(member)
        else:
            emit(index)
    for index in range(len(blocks)):
        emit(index)
    return parts


def talk_partner(voices: Counter[str]) -> str:
    """Whom a topic is with: the main voice besides the player's own, a companion only when nobody else speaks."""
    for own in (PLAYER_AUTHORS | COMPANION_AUTHORS, PLAYER_AUTHORS):
        others = Counter({author: count for author, count in voices.items() if author and author not in own})
        if others:
            return others.most_common(1)[0][0]
    return ""


def chess_options(block: Block, answers: Answers) -> list[str]:
    """The replies the player can choose here, in the game's own words."""
    moves = [answers.moves.get(args[1]) for args in block.find(CHESS_REPLY) if len(args) > 1]
    options = [option for option in moves if option]
    return [*options, KEEP_QUIET] if options and block.find(CHESS_QUIET) else options


def chess_goals(blocks: list[Block], answers: Answers) -> dict[tuple[int, int], str]:
    """Goals by (block, boxes shown before them); a menu without text shows its goal over the first answer."""
    goals: dict[tuple[int, int], str] = {}
    for index, block in enumerate(blocks):
        for code, args, shown in block.flow:
            goal = answers.goals.get(args[0] - 1) if code == CHESS_GOAL and args else None
            if goal:
                asks = [ask[2] for ask in block.find(CHESS_ASK) if len(ask) > 2]
                goals[(index, shown) if block.boxes or not asks else (asks[0], 0)] = goal
    return goals


def block_lines(blocks: list[Block], order: list[int], resolve) -> list[ScriptLine]:
    """Whole blocks in the given order; a block called on the way is shown where it is called, once."""
    lines: list[ScriptLine] = []
    called = {args[0] for index in order for args in blocks[index].find(CALL) if args and args[0] < len(blocks)}
    shown: set[int] = set()

    def show(index: int) -> None:
        block = blocks[index]
        shown.add(index)
        calls = [(at, args[0]) for code, args, at in block.flow if code == CALL and args and args[0] < len(blocks)]
        for number in range(len(block.boxes) + 1):
            for at, target in calls:
                if at == number and target not in shown:
                    show(target)
            if number < len(block.boxes):
                speaker_id, text = block.boxes[number]
                speaker, author_id, kind = resolve(speaker_id)
                lines.append(ScriptLine(speaker, text, kind=kind, author_id=author_id))

    for index in order:
        if index not in shown and index not in called:
            show(index)
    return lines


def lines_from_parts(
    blocks: list[Block],
    parts: list[Part],
    resolve,
    answers: Answers | None = None,
    inserts: dict[tuple[int, int] | None, list[ScriptLine]] | None = None,
) -> list[ScriptLine]:
    """`inserts` are lines from other files by (block, boxes shown before them); None is the end of the scene."""
    answers = answers or Answers()
    inserts = dict(inserts or {})
    lines: list[ScriptLine] = []
    asked = {args[2]: answers.asks.get(args[1]) for block in blocks for args in block.find(CHESS_ASK) if len(args) > 2}
    goals = chess_goals(blocks, answers)
    voices: dict[int, Counter[str]] = defaultdict(Counter)
    for part in parts:
        if part.group is not None:
            for speaker_id, _ in blocks[part.block].boxes[part.start : part.stop]:
                voices[part.group][resolve(speaker_id)[1]] += 1
    targets = {group: talk_partner(count) for group, count in voices.items()}

    def insert(part: Part, shown: int) -> None:
        spot = {"topic": part.topic, "topic_open": part.topic_open, "talk_target": targets.get(part.group, "")}
        if (part.block, shown) in goals:
            lines.append(ScriptLine(None, goals.pop((part.block, shown)), **spot))
        lines.extend(
            line if line.topic else replace(line, **spot) for line in inserts.pop((part.block, shown), [])
        )

    def choices(part: Part, options: list[str]) -> None:
        if part.place.route == "main":
            target = targets.get(part.group, "")
            lines.extend(
                ScriptLine(None, option, kind="choice", topic=part.topic, topic_open=part.topic_open, talk_target=target)
                for option in options
            )

    for part in parts:
        for number in range(part.start, part.stop):
            insert(part, number)
            if number == 0 and asked.get(part.block):
                choices(part, [asked[part.block]])
            speaker_id, text = blocks[part.block].boxes[number]
            speaker, author_id, kind = resolve(speaker_id)
            lines.append(
                ScriptLine(
                    speaker,
                    text,
                    kind=kind,
                    author_id=author_id,
                    route=part.place.route,
                    choice_label=part.place.label,
                    topic=part.topic,
                    topic_open=part.topic_open,
                    talk_target=targets.get(part.group, ""),
                )
            )
        if part.stop == len(blocks[part.block].boxes):
            insert(part, part.stop)
            choices(part, chess_options(blocks[part.block], answers))
    lines.extend(inserts.pop(None, []))
    if inserts:
        raise ValueError(f"no box to insert at: {sorted(inserts)}")
    return lines
