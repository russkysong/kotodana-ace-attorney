"""Every line here is invented; none is from a game."""
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import build
from trilogy.scripts import entry_sections, parse_sections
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



class DecryptedFiles(unittest.TestCase):
    def test_unlocked_files_are_found_per_trilogy_game(self):
        games = build.trilogy.build.GAMES
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(build, "DECRYPTED", Path(folder)):
            self.assertIsNone(build.decrypted_folder(games[0]))
            game_folder = Path(folder) / "GS1"
            game_folder.mkdir()
            self.assertIsNone(build.decrypted_folder(games[0]))
            (game_folder / "sc0_text.mdt").write_bytes(b"x")
            self.assertEqual(build.decrypted_folder(games[0]), game_folder)
            nested = Path(folder) / "GS2" / "scenario"
            nested.mkdir(parents=True)
            (nested / "sc0_text.mdt").write_bytes(b"x")
            self.assertEqual(build.decrypted_folder(games[1]), nested)
            self.assertIsNone(build.decrypted_folder(games[2]))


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
