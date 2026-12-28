"""Every line here is invented; none is from a game."""
import json
import unittest

from reader.analyzer import Analyzer
from reader.annotate import Annotator
from reader.colors import KENJI, MIN_CONTRAST, contrast, readable
from reader.library import number_repeats
from reader.page import Game, Position, Scene, render_page
from reader.panels import Testimony, plan
from reader.script_line import ScriptLine
from reader.search import search_key

GAME = Game("aai1", "見本", KENJI, "ゆさぶる", {})


def scene(*lines: ScriptLine, scene_id: str = "sce0-c0-00", label: str = "見本の場面") -> Scene:
    return Scene(scene_id, label, "sce0", "第１話", list(lines), {"a": "#800000"})


def speech(text: str, **place) -> ScriptLine:
    return ScriptLine("見本", text, kind="speech", author_id="a", **place)


class Annotating(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.annotator = Annotator("aai1", Analyzer())

    def test_word_has_reading_and_meaning(self):
        result = self.annotator.annotate("机の上に鉛筆がある。")
        self.assertIn("<rt>えんぴつ</rt>", result.html)
        self.assertIn("책상", " ".join(result.meanings))
        self.assertEqual(result.spoken, "つくえのうえにえんぴつがある。")

    def test_note_on_a_word_wins_over_the_shared_meanings(self):
        self.assertIn("石ころ", self.annotator.annotate("石コロを拾う。").html)

    def test_markup_in_a_line_is_escaped(self):
        self.assertIn("&lt;b&gt;", self.annotator.annotate("<b>猫").html)

    def test_rows_of_a_box_stay_apart(self):
        self.assertEqual(self.annotator.annotate("猫\n犬").html.count("<br>"), 1)

    def test_page_holds_lines_folds_and_neighbors(self):
        first = scene(speech("猫がいる。"), speech("犬がいる。", route="wrong", choice_label="犬"))
        after = scene(speech("鳥がいる。"), scene_id="sce0-c0-01", label="次の見本")
        page = render_page(GAME, first, Position(None, after, 1, 2), self.annotator)
        self.assertIn("<summary>誤答：犬</summary>", page.html)
        self.assertIn('href="aai1-sce0-c0-01.html"', page.html)
        self.assertEqual([line[0] for line in page.search_lines], ["L1", "L2"])
        json.dumps(page.terms)

    def test_speech_lines_carry_the_readings_to_read_aloud(self):
        line = speech("机の上に猫がいる。")
        page = render_page(GAME, scene(line), Position(None, None, 1, 1), self.annotator)
        self.assertIn("data-read=", page.html)
        rows = json.loads(page.html.split("data-read='", 1)[1].split("'", 1)[0])
        self.assertEqual(rows, ["つくえのうえにねこがいる。"])
        narration = render_page(
            GAME, scene(ScriptLine(None, "机の上に猫がいる。")), Position(None, None, 1, 1), self.annotator
        )
        self.assertNotIn("data-read=", narration.html)


class Layout(unittest.TestCase):
    def test_pressed_reply_goes_under_its_statement(self):
        lines = [
            ScriptLine(None, "～見本の証言～"),
            speech("窓は閉まっていた。"), speech("本当だろうか。", route="press"),
            speech("鍵もかけた。"), speech("いつかけた。", route="press"),
        ]
        testimony = next(part for part in plan(lines, {}) if isinstance(part, Testimony))
        self.assertEqual(
            [[line.text for line in statement.replies] for statement in testimony.statements],
            [["本当だろうか。"], ["いつかけた。"]],
        )

    def test_repeated_titles_are_numbered(self):
        found = number_repeats([scene(label="廊下"), scene(label="庭"), scene(label="廊下")])
        self.assertEqual([item.label for item in found], ["廊下 ①", "庭", "廊下 ②"])


class Searching(unittest.TestCase):
    def test_spellings_of_one_sound_meet(self):
        self.assertEqual(search_key("コーヒー！"), search_key("こおひい"))
        self.assertEqual(search_key("ＡＢＣ 猫"), "ABC猫")


class Colors(unittest.TestCase):
    def test_names_can_be_read_on_every_background(self):
        for background in ("#000000", "#24161a", "#ffffff"):
            for color in ("#800000", "#6ec8ff", "#000000", "#ffffff"):
                self.assertGreaterEqual(contrast(readable(color, background), background), MIN_CONTRAST)


if __name__ == "__main__":
    unittest.main()
