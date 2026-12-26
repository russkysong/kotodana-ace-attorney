"""Every line here is invented; none is from a game."""
import struct
import tempfile
import unittest
from pathlib import Path

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

from trilogy.scripts import ScriptKey, WrongKey, entry_sections, parse_sections
from trilogy.walkthrough import walkthrough

SPEAKER, LINE_BREAK, CLICK, JUMP, MENU, STATEMENT, LEAVE = 14, 1, 2, 10, 8, 15, 120


def to(section: int) -> int:
    return section + 128


def script(*sections: list) -> bytes:
    """A script file: text, and commands as numbers."""
    bodies = []
    for section in sections:
        words = []
        for part in section:
            words += [ord(char) + 128 for char in part] if isinstance(part, str) else [part]
        bodies.append(struct.pack(f"<{len(words)}H", *words))
    offset = 4 + 4 * len(bodies)
    table = b""
    for body in bodies:
        table += struct.pack("<I", offset)
        offset += len(body)
    return struct.pack("<HH", len(bodies), 0) + table + b"".join(bodies)


class Scripts(unittest.TestCase):
    def test_box_ends_at_a_click_and_at_a_new_speaker(self):
        blob = script([SPEAKER, 2 << 8, "雨だ。", LINE_BREAK, "寒い。", CLICK, "傘は。", SPEAKER, 3 << 8, "ない。"])
        self.assertEqual(parse_sections(blob)[0].boxes, [(2, "雨だ。\n寒い。"), (2, "傘は。"), (3, "ない。")])
        self.assertEqual(entry_sections(blob), [0])

    def test_key_opens_only_its_own_files(self):
        right, wrong = ScriptKey("example", "example"), ScriptKey("example", "other")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sc0_text.mdt"
            path.write_bytes(AES.new(right._key, AES.MODE_CBC, right._iv).encrypt(pad(b"plain" * 40, AES.block_size)))
            self.assertEqual(right.open(path), b"plain" * 40)
            with self.assertRaises(WrongKey):
                wrong.open(path)


class Walkthrough(unittest.TestCase):
    def routes(self, blob: bytes) -> list[tuple[int, str]]:
        return [(step.section, step.placement.route) for step in walkthrough(parse_sections(blob), entry_sections(blob))]

    def test_option_that_returns_to_the_question_is_wrong(self):
        blob = script(
            ["質問。", CLICK],
            ["どちら？", CLICK, MENU, to(2), to(3)],
            ["ちがう。", CLICK, JUMP, to(1)],
            ["そうだ。", CLICK, LEAVE, 999],
        )
        self.assertEqual(self.routes(blob), [(0, "main"), (1, "main"), (2, "wrong"), (3, "main")])

    def test_reply_follows_the_statement_it_answers(self):
        blob = script(
            ["証言一。", CLICK, STATEMENT, to(2), 0],
            ["証言二。", CLICK, LEAVE, 999],
            ["待った。", CLICK, JUMP, to(1)],
        )
        self.assertEqual(self.routes(blob), [(0, "main"), (2, "press"), (1, "main")])


if __name__ == "__main__":
    unittest.main()
