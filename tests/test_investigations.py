"""Every line here is invented; none is from a game."""
import struct
import unittest

from investigations import game1, game2
from investigations.build import drop_repeats
from investigations.game1_folds import fold_lines
from investigations.game2_blocks import parse_blocks
from investigations.game2_walkthrough import lines_from_parts, walkthrough
from investigations.placements import parse_source
from investigations.scenes import is_story_file, scene_chapter, scene_id, scene_order, scene_title
from reader.script_line import ScriptLine

CLICK, STATEMENT, STOP = 0xE102, 0xE11F, 0xE121
MASK = 0x1234


def rows(*boxes: tuple[int, str]) -> bytes:
    table = b"".join(struct.pack("<IIII", number, number, row, len(text)) for number, (row, text) in enumerate(boxes))
    return struct.pack("<I", len(boxes)) + table + b"".join(text.encode("utf-32-le") for _, text in boxes)


def blocks(*contents: list) -> bytes:
    table, body = b"", b""
    start = 12 + 10 * (len(contents) + 1)
    for number, content in enumerate(contents):
        codes = [code for part in content for code in (map(ord, part) if isinstance(part, str) else [part])]
        table += struct.pack("<IHHH", start + len(body), len(codes), number, 0x0100)
        body += b"".join(struct.pack("<H", code ^ MASK) for code in codes)
    table += struct.pack("<IHHH", start + len(body), 0, 0xFFFF, 0xFFFF)
    return b" TPS" + struct.pack("<HHHH", 0x0100, len(contents) + 1, 0, MASK) + table + body


class FirstGame(unittest.TestCase):
    def test_boxes_keep_their_row(self):
        self.assertEqual(game1.message_rows(rows((3, "雨だ。"), (7, "傘は？"))), [(3, "雨だ。"), (7, "傘は？")])

    def test_command_arguments_are_not_text(self):
        self.assertEqual(game1.decode_box((0xFFFFFF, 65, 66, ord("雨"), 1, ord("雪"))), "雨\n雪")

    def test_reply_moves_under_its_statement(self):
        lines = [(row, ScriptLine(None, text)) for row, text in ((1, "一。"), (2, "二。"), (9, "返事。"))]
        folded = fold_lines(lines, [[9, 9, "press", False, None, 1]], {})
        self.assertEqual([(line.text, line.route) for line in folded], [("一。", "main"), ("返事。", "press"), ("二。", "main")])

    def test_row_that_does_not_exist_is_an_error(self):
        with self.assertRaises(ValueError):
            fold_lines([(1, ScriptLine(None, "一。"))], [], {}, {5: [ScriptLine(None, "絵。")]})


class SecondGame(unittest.TestCase):
    def lines(self, blob: bytes) -> list[tuple[str, str]]:
        found = parse_blocks(blob)
        return [(line.text, line.route) for line in lines_from_parts(found, walkthrough(found), game2.SPEAKERS.find)]

    def test_blocks_read_in_order(self):
        self.assertEqual(self.lines(blocks(["雨だ。", CLICK], ["傘は？", CLICK])), [("雨だ。", "main"), ("傘は？", "main")])

    def test_replies_to_a_statement(self):
        blob = blocks([STATEMENT, 0, 1, 2, 3], ["証言。", CLICK, STOP], ["返事。", CLICK, STOP], ["ちがう。", CLICK, STOP])
        self.assertEqual(dict(self.lines(blob)), {"証言。": "main", "返事。": "press", "ちがう。": "wrong"})


class Scenes(unittest.TestCase):
    def test_names_of_files(self):
        self.assertEqual(scene_id("gk1_sce2_c1_04_ED"), "sce2-c1-04-ed")
        self.assertEqual(scene_chapter("gk1_sce2_c1_04"), "第２章")
        self.assertTrue(is_story_file("logic01_02", "gk2"))
        self.assertFalse(is_story_file("logic01_02", "gk1"))
        self.assertFalse(is_story_file("gk1_sce0_debug", "gk1"))
        names = ["gk1_partner01_01", "gk1_sce1_c0_00", "gk1_sce1_opening"]
        self.assertEqual(sorted(names, key=scene_order), names[::-1])

    def test_title_is_the_place_when_there_is_one(self):
        self.assertEqual(scene_title([ScriptLine(None, "５月１日　午後３時０５分\n見本の部屋")]), "見本の部屋 · 午後3:05")
        self.assertEqual(scene_title([ScriptLine(None, "今日は雨が降っている。")]), "「今日は雨が降っている」")

    def test_passage_stored_twice_is_shown_once(self):
        rain, silence = ScriptLine(None, "今日は雨だった。"), ScriptLine(None, "‥‥")
        self.assertEqual(drop_repeats([rain, silence, rain, silence]), [rain, silence])
        self.assertEqual(drop_repeats([silence, silence]), [silence, silence])

    def test_source_picks_rows_in_its_own_order(self):
        self.assertEqual(parse_source("item:4,0-1").pick([0, 1, 2, 4]), [4, 0, 1])


if __name__ == "__main__":
    unittest.main()
