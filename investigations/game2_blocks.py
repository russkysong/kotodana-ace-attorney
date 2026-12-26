"""The numbered blocks of a 逆転検事2 script file, and the commands that lead from one to the next.

A file is a table of numbered blocks. Commands (0xE000 and up, with small numbers as
arguments) name the block to run next:
  081 [b] jump, 184/183 [b] back to a talk menu, 185 [b] back to the question,
  11F [i, line, press, wrong] one testimony statement and its replies,
  11B [item, b] the evidence that breaks the testimony, 120 [_, b] the hint after it,
  187 [text, b] one answer of a question, 17E [text, b, ...] one talk topic,
  17F [item, b] / 180 [b] a reply to shown evidence, 163 + 164 [item, b] an evidence prompt,
  117 [cut] with 168 [spot, b] / 169 [b] an examined picture,
  0B0 [_, b, _, b, ...] one of several blocks at random,
  16C [item, _, b] / 16D [b] the contradiction in a picture,
  1FD [_, text, b, kind] a logic chess topic, 200 [_, text, b, kind] a move, 201 [b] keeping quiet,
  1FB [b] the match lost,
  1F3 [number] the goal of a logic chess topic, counted from 1,
  1A3 [scene, flag] a wait until the item file that sets the flag has been examined,
  12E, 15E, 217-21B [..., b] a block chosen by a flag, 1C1 [b] the game over.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

MAGIC = b" TPS"
COMMAND_MIN, COMMAND_MAX = 0xE000, 0xF8FF
ARGUMENT_MAX = 0x2000
NEWLINE = 0x0A
SPEAKER = 0xE101
BOX_ENDS = frozenset(range(0xE102, 0xE107))
JUMP = 0xE081
CALL = 0xE080
BACK_TO_MENU = frozenset({0xE183, 0xE184, 0xE185})
STATEMENT, BREAKS_TESTIMONY = 0xE11F, 0xE11B
ANSWER, TOPIC, SHOWN, SHOWN_OTHER = 0xE187, 0xE17E, 0xE17F, 0xE180
PROMPT, PROMPT_ITEM = 0xE163, 0xE164
CUT_SHOWN = 0xE117
RANDOM = 0xE0B0
SPOT, NO_SPOT = 0xE168, 0xE169
CONTRADICTION_ITEM, CONTRADICTION_OTHER = 0xE16C, 0xE16D
CHESS_ASK, CHESS_REPLY, CHESS_QUIET, CHESS_LOST = 0xE1FD, 0xE200, 0xE201, 0xE1FB
CHESS_GOAL = 0xE1F3
FLAG_ON, ITEM_GET = 0xE12D, 0xE158
GAME_OVER_AT = 0xE1C1
FLAG_JUMPS = frozenset({0xE12E, 0xE15E, 0xE217, 0xE218, 0xE219, 0xE21A, 0xE21B})
MAP_END = 0xE242
STOPS = frozenset({0xE121, 0xE162, 0xE166, 0xE16E, 0xE181, 0xE191, 0xE192, 0xE193, 0xE1C3, 0xE1FE, 0xE202, 0xE243, MAP_END})
# Commands that sit inside a sentence take a fixed number of arguments; a following 10 is a line break.
INLINE_ARGS = {
    0xE040: 0, 0xE041: 0, 0xE042: 0, 0xE043: 0, 0xE101: 2, 0xE107: 1, 0xE108: 1, 0xE12F: 2, 0xE150: 2,
    0xE172: 2, 0xE173: 1, 0xE174: 2, 0xE175: 3, 0xE176: 2, 0xE17A: 3, 0xE188: 2, 0xE1CB: 3, 0xE1CC: 1,
    0xE1CD: 0, 0xE1D1: 0, 0xE1D2: 0, 0xE1D5: 0, 0xE280: 0, 0xE281: 0, 0xE282: 0, 0xE283: 0, 0xE284: 0, 0xE285: 0,
}
END_ID = 0xFFFF
MAX_CHAIN = 40


@dataclass
class Block:
    boxes: list[tuple[int | None, str]] = field(default_factory=list)
    flow: list[tuple[int, list[int], int]] = field(default_factory=list)
    """(command, arguments, boxes shown before it)"""

    def find(self, *codes: int) -> list[list[int]]:
        return [args for code, args, _ in self.flow if code in codes]


def block_table(blob: bytes) -> list[tuple[int, int]]:
    """(offset, length in characters) per block; older files use 8-byte rows, newer ones 10."""
    count = struct.unpack_from("<H", blob, 6)[0]
    old = [struct.unpack_from("<HHI", blob, 12 + 8 * index) for index in range(count)]
    if old and old[0][0] == 12 + 8 * count:
        return [(offset, length) for offset, length, _ in old]
    return [struct.unpack_from("<IH", blob, 12 + 10 * index) for index in range(count)]


def _is_text(code: int) -> bool:
    return 0x2010 <= code <= 0x2103 or 0x3000 <= code <= 0x9FFF or 0xFF01 <= code <= 0xFF5E


def parse_blocks(blob: bytes) -> list[Block]:
    if not blob.startswith(MAGIC) or len(blob) < 22:
        return []
    mask = struct.unpack_from("<H", blob, 10)[0]
    return [_parse_block(blob, offset, length, mask) for offset, length in block_table(blob)]


def _parse_block(blob: bytes, offset: int, length: int, mask: int) -> Block:
    end = min(offset + 2 * length, len(blob) - 1)
    codes = [struct.unpack_from("<H", blob, pos)[0] ^ mask for pos in range(offset, end, 2)]
    block = Block()
    chars: list[str] = []
    speaker: int | None = None

    def flush() -> None:
        text = "\n".join(part.strip() for part in "".join(chars).splitlines()).strip()
        chars.clear()
        if text:
            block.boxes.append((speaker, text))

    index = 0
    while index < len(codes):
        code = codes[index]
        index += 1
        if not COMMAND_MIN <= code <= COMMAND_MAX:
            if code == NEWLINE:
                chars.append("\n")
            elif _is_text(code):
                chars.append(chr(code))
            continue
        limit = INLINE_ARGS.get(code)
        args: list[int] = []
        while index < len(codes) and (limit is None or len(args) < limit):
            value = codes[index]
            if value >= ARGUMENT_MAX and not (code == SPEAKER and value == END_ID):
                break
            args.append(value)
            index += 1
        if code == SPEAKER:
            flush()
            speaker = args[1] if len(args) > 1 else None
        elif code in BOX_ENDS:
            flush()
        else:
            block.flow.append((code, args, len(block.boxes) + bool("".join(chars).strip())))
    flush()
    return block


class Script:
    def __init__(self, blocks: list[Block], runs_on: bool = True) -> None:
        """In talk and examine files the map starts every block by itself, so none runs on into the next."""
        self.runs_on = runs_on
        self.blocks = blocks
        self.count = len(blocks)

    def valid(self, target: int) -> bool:
        return 0 <= target < self.count

    def exit(self, index: int) -> list[int]:
        """The blocks that follow this one: a jump, the next block, or nothing at a menu or the end."""
        for code, args, _ in reversed(self.blocks[index].flow):
            if code in BACK_TO_MENU or code == JUMP:
                return [args[0]] if args and self.valid(args[0]) else []
            if code == RANDOM:
                return [target for target in args[1::2] if self.valid(target)]
            if code in STOPS:
                return []
        return [index + 1] if self.runs_on and index + 1 < self.count else []

    def asks(self, index: int) -> bool:
        return bool(self.blocks[index].find(
            ANSWER, PROMPT_ITEM, STATEMENT, TOPIC, SPOT, CHESS_ASK, CHESS_REPLY, CONTRADICTION_ITEM
        ))

    def chain(self, start: int, stop: frozenset[int] | set[int] = frozenset()) -> list[int]:
        """Blocks run from start until a question, the end, or a block in `stop`."""
        found: list[int] = []
        current = start
        while current not in found and current not in stop and len(found) < MAX_CHAIN:
            found.append(current)
            following = self.exit(current)
            if self.asks(current) or not following:
                break
            if len(following) > 1:
                for option in following:
                    found.extend(block for block in self.chain(option, {*stop, *found}) if block not in found)
                break
            current = following[0]
        return found

    def returns_to(self, start: int, question: int) -> bool:
        """A wrong answer leads back to its question or something before it."""
        seen: set[int] = set()
        current = start
        while current not in seen and len(seen) < MAX_CHAIN:
            seen.add(current)
            following = self.exit(current)
            if not following:
                return False
            if following[0] <= question:
                return True
            if self.asks(current):
                return False
            current = following[0]
        return False
