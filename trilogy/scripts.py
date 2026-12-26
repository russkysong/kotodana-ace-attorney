"""Opens the Trilogy's script files (.mdt) and splits them into text boxes and jump commands."""
from __future__ import annotations

import hashlib
import struct
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

KEY_ROUNDS = 1000
# Characters are stored as code point + 128, commands as the numbers below that.
FIRST_CHARACTER = 128
LINE_BREAK = 1
SPEAKER = 14
BOX_ENDS = frozenset({2, 13})
WINDOW = 28
JUMPS = frozenset({8, 9, 10, 15, 44, 53, 54, 105, 111, 120})
ARGUMENT_COUNTS = (
    0, 0, 0, 1, 1, 2, 2, 0, 2, 3, 1, 1, 1, 0, 1, 2,
    1, 0, 3, 1, 0, 0, 0, 1, 1, 2, 4, 1, 1, 1, 3, 0,
    1, 0, 2, 2, 0, 1, 1, 2, 1, 1, 3, 0, 1, 0, 0, 2,
    1, 2, 2, 5, 1, 2, 1, 2, 1, 1, 3, 2, 1, 1, 1, 0,
    0, 0, 1, 1, 1, 0, 1, 2, 2, 0, 1, 1, 0, 2, 1, 7,
    1, 2, 1, 0, 2, 2, 2, 1, 0, 1, 1, 2, 3, 0, 0, 3,
    4, 3, 0, 0, 1, 2, 3, 0, 0, 2, 1, 3, 0, 1, 1, 1,
    3, 3, 0, 0, 2, 4, 2, 2, 1, 0, 1, 2, 0, 1, 1, 1,
)
# Leftovers of commands decode as Greek or accented Latin letters, which the script never uses.
SCRIPT_CHARACTERS = (
    (0x20, 0x7E), (0xA5, 0xA5), (0xB7, 0xB7), (0x2000, 0x206F), (0x25A0, 0x26FF),
    (0x3000, 0x30FF), (0x4E00, 0x9FFF), (0xFF00, 0xFFEF),
)


class WrongKey(Exception):
    pass


class ScriptKey:
    def __init__(self, password: str, salt: str):
        derived = hashlib.pbkdf2_hmac("sha1", password.encode(), salt.encode(), KEY_ROUNDS, 32)
        self._key, self._iv = derived[:16], derived[16:]

    def open(self, path: Path) -> bytes:
        locked = path.read_bytes()
        try:
            return unpad(AES.new(self._key, AES.MODE_CBC, self._iv).decrypt(locked), AES.block_size)
        except ValueError:
            raise WrongKey(path.name) from None


@dataclass(frozen=True)
class Section:
    boxes: list[tuple[int, str]]
    """(speaker number, text); a box ends at a click or when the speaker changes."""
    flow: list[tuple[int, list[int]]]
    """(command, arguments); a jump's target is a section number + 128."""


def _offsets(blob: bytes) -> tuple[list[int], list[int]]:
    """Where each section starts, which rises, then labels as section << 16 | byte offset."""
    count = struct.unpack_from("<H", blob)[0]
    table = [struct.unpack_from("<I", blob, 4 + 4 * index)[0] for index in range(count)]
    previous = -1
    for index, offset in enumerate(table):
        if offset >= len(blob) or offset <= previous:
            return table[:index], table[index:]
        previous = offset
    return table, []


def entry_sections(blob: bytes) -> list[int]:
    """The section reached by each jump number."""
    sections, labels = _offsets(blob)
    return [*range(len(sections)), *(label >> 16 for label in labels)]


def parse_sections(blob: bytes) -> list[Section]:
    starts, _ = _offsets(blob)
    return [_parse_section(blob, start, end) for start, end in zip(starts, [*starts[1:], len(blob)])]


def _characters(code: int) -> str:
    return "".join(
        char
        for char in unicodedata.normalize("NFKC", chr(code))
        if unicodedata.category(char)[0] not in "CM" and any(first <= ord(char) <= last for first, last in SCRIPT_CHARACTERS)
    )


def _parse_section(blob: bytes, start: int, end: int) -> Section:
    words = struct.unpack_from(f"<{(end - start) // 2}H", blob, start)
    section = Section([], [])
    text = ""
    speaker = 0

    def end_box() -> None:
        nonlocal text
        cleaned = "\n".join(line.strip() for line in text.splitlines()).strip()
        if cleaned:
            section.boxes.append((speaker, cleaned))
        text = ""

    index = 0
    while index < len(words):
        word = words[index]
        index += 1
        if word >= FIRST_CHARACTER:
            text += _characters(word - FIRST_CHARACTER)
            continue
        arguments = list(words[index : index + ARGUMENT_COUNTS[word]])
        index += ARGUMENT_COUNTS[word]
        if word == SPEAKER and arguments:
            if arguments[0] >> 8 != speaker:
                end_box()
            speaker = arguments[0] >> 8
        elif word == LINE_BREAK:
            text += "\n"
        elif word in BOX_ENDS:
            end_box()
        elif word in JUMPS:
            end_box()
            section.flow.append((word, arguments))
        elif word == WINDOW:
            section.flow.append((word, arguments))
    end_box()
    return section
