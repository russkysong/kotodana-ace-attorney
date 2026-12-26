"""The tracked-file check, the settings and the command, tried with made-up files."""
import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import build
import check
import settings
from reader.glossary import POS_KO
from reader.words import load_words


class TrackedFiles(unittest.TestCase):
    def problems(self, name: str, content: bytes | str, key: tuple[str, ...] = ()) -> list[str]:
        return check.check_file(name, content.encode() if isinstance(content, str) else content, key)

    def test_ordinary_files_pass(self):
        self.assertEqual(self.problems("reader/words.py", "x = 1\n"), [])
        self.assertEqual(self.problems("docs/reader.png", check.PNG + b"\0\1"), [])

    def test_game_files_fail_whatever_their_name(self):
        for name, content in {
            "sc0_text.mdt": bytes(range(256)),
            "data/ours/a.json": b"UnityFS\0\0\0",
            "reader/a.py": bytes(range(128, 256)),
            "docs/a.png": b"UnityFS\0\0\0",
            "script.txt": "雨だ。",
            "reader/assets/deep/a.html": "雨だ。",
        }.items():
            with self.subTest(name):
                self.assertTrue(self.problems(name, content))

    def test_keys_fail(self):
        self.assertTrue(self.problems("build.py", "pass" + "word = 'made-up-value'"))
        self.assertTrue(self.problems("data/ours/a.json", '{"aa_trilogy_sa' + 'lt": "made-up-value"}'))
        self.assertTrue(self.problems("NOTICE", "somewhere made-up-value here", ("made-up-value",)))
        self.assertEqual(self.problems("settings.py", 'key = {"password": "", "salt": ""}'), [])

    def test_built_pages_fail(self):
        self.assertTrue(self.problems("reader/assets/page.html", '<p id="' + 'L1">雨だ。</p>'))
        self.assertTrue(self.problems("reader/assets/reader.js", "window.case" + "Search = [];"))

    def test_folders_of_a_person_fail(self):
        self.assertTrue(self.problems("README.md", "/Use" + "rs/someone/game"))

    def test_nothing_found_is_quoted(self):
        self.assertNotIn("made-up-value", " ".join(self.problems("NOTICE", "made-up-value", ("made-up-value",))))


class WholeProject(unittest.TestCase):
    def test_forced_file_is_found_now_and_in_history(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(check, "ROOT", Path(folder)):
            def git(*arguments: str) -> None:
                identity = ("-c", "user.name=Example", "-c", "user.email=example@example.com")
                subprocess.run(["git", "-C", folder, *identity, *arguments], check=True, capture_output=True)

            git("init")
            (Path(folder) / ".gitignore").write_text("*.mdt\n")
            (Path(folder) / "sc0_text.mdt").write_bytes(b"\0\1")
            self.assertEqual([name for name, _ in check.project_files()], [".gitignore"])
            git("add", "-f", ".gitignore", "sc0_text.mdt")
            self.assertIn("sc0_text.mdt", [name for name, _ in check.project_files()])
            git("commit", "-m", "Add")
            git("rm", "sc0_text.mdt")
            git("commit", "-m", "Remove")
            self.assertNotIn("sc0_text.mdt", [name for name, _ in check.project_files()])
            self.assertIn("sc0_text.mdt", [name for name, _ in check.earlier_files()])

    def test_word_types_are_the_ones_cards_and_notes_use(self):
        types = set(POS_KO.values()) | {"대명사", "표현", "접두사", "접미사", "수사", "조수사", "조사"}
        for name in ("common_words_ko", "glossary_auto_ko"):
            words = load_words(f"cc-by-sa/{name}.json").values()
            self.assertLessEqual({part for word in words for part in word["pos_ko"].split("·")}, types)

    def test_word_data_is_in_order(self):
        self.assertEqual(check.check_words(Path(check.__file__).with_name("data"), None), [])


class Command(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        patched = mock.patch.object(settings, "PATH", self.folder / "local" / "settings.toml")
        patched.start()
        self.addCleanup(patched.stop)

    def test_settings_survive_being_saved(self):
        written = settings.Settings({"trilogy": r"D:\Games\逆転 \"1\""}, {"password": "\\", "salt": "c"})
        written.save()
        self.assertEqual(settings.Settings.load(), written)

    def test_folder_must_hold_the_game(self):
        chosen = settings.Settings({"trilogy": str(self.folder)})
        with mock.patch.object(settings.Collection, "usual_folders", return_value=[]):
            self.assertIsNone(chosen.folder(settings.TRILOGY))
            (self.folder / "PWAAT.exe").touch()
            self.assertEqual(chosen.folder(settings.TRILOGY), self.folder)

    def test_one_failing_game_does_not_stop_the_others(self):
        output = io.StringIO()
        with (
            mock.patch.object(build, "ERROR_LOG", self.folder / "local" / "error.log"),
            mock.patch.object(build, "find_folder", return_value=self.folder),
            mock.patch.object(build, "Analyzer"),
            mock.patch.object(build, "build", side_effect=[RuntimeError("x"), build.Problem("no key"), 3, 4, 5]) as built,
            contextlib.redirect_stdout(output),
        ):
            build.build_all(list(build.GAMES))
        self.assertEqual(built.call_count, 5)
        self.assertIn("not built: no key", output.getvalue())
        self.assertIn("RuntimeError", (self.folder / "local" / "error.log").read_text())


if __name__ == "__main__":
    unittest.main()
