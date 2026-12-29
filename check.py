"""Fails if the project holds something that may not be published. Run it before every commit.

    python check.py                  every file git tracks or would add, and the word data
    python check.py --history        also every file in earlier commits
    python check.py --pages output   also look for script text, using the pages built from your own games
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Iterator
from fnmatch import fnmatchcase
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Every kind of file this project has. Anything else fails, so a new kind needs a line here.
KNOWN_FILES = (
    ".gitignore", "LICENSE", "LEGAL.md", "NOTICE", "README.md", "requirements.txt", "game_versions.json",
    "build.py", "check.py", "settings.py", "start-mac.command", "start-windows.bat",
    "reader/*.py", "trilogy/*.py", "investigations/*.py", "tests/*.py",
    "reader/assets/index.html", "reader/assets/library.*", "reader/assets/page.html", "reader/assets/reader.*",
    "trilogy/tables/*.json", "investigations/tables/*.json",
    "data/SOURCES.json", "data/ours/*.json", "data/cc-by-sa/*.json", "licenses/*.html", "docs/*.png",
)
# In earlier commits only.
FORMER_FILES = ("check_data.py",)
PNG = b"\x89PNG\r\n\x1a\n"
BUILT_PAGE = re.compile(r'<[^>]+\bdata-lemma="|\bid="L\d+"|window\.case(?:Search|Terms) = [\[{]')
SECRET = re.compile(r"""["']?\w*(?:password|salt|secret|api_?key|token)["']?\s*[:=]\s*(["'])[^"'\s]{4,}\1""", re.IGNORECASE)
HOME_FOLDER = re.compile(r"/Users/\w|/home/\w|[A-Z]:[\\/]+Users[\\/]+\w")
SETTINGS = ROOT / "local" / "settings.toml"

LICENCES = {"CC-BY-SA-4.0"}
GAMES = {"aa1", "aa2", "aa3", "aai1", "aai2"}
WORD_SOURCES = {"ours", "worldview", "jmdict"}
BARRED_FIELDS = {"official", "official_ko", "official_note_ko", "source_id", "jlpt_level"}
# Names and dictionary words are not script lines, so a piece of one is not reported.
WORD_FIELDS = {"lemma", "reading", "lemma_reading", "word", "surface", "say", "to", "from"}
LONGEST_WORD = 14
LONG = 8
JAPANESE = re.compile(r"[ぁ-ヿ一-鿿々]{%d,}" % LONG)
KANA = re.compile("[ぁ-ヿ]")


def git(*arguments: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *arguments], check=True, capture_output=True).stdout


def project_files() -> Iterator[tuple[str, bytes]]:
    """What git tracks, as staged, and new files it does not ignore."""
    for name in git("ls-files", "-z").decode().split("\0")[:-1]:
        yield name, git("show", f":{name}")
    for name in git("ls-files", "-z", "--others", "--exclude-standard").decode().split("\0")[:-1]:
        yield name, (ROOT / name).read_bytes()


def earlier_files() -> Iterator[tuple[str, bytes]]:
    for line in git("rev-list", "--all", "--objects").decode().splitlines():
        item, _, name = line.partition(" ")
        if name and git("cat-file", "-t", item).strip() == b"blob":
            yield name, git("cat-file", "blob", item)


def own_key() -> list[str]:
    if not SETTINGS.is_file():
        return []
    return [value for value in tomllib.loads(SETTINGS.read_text(encoding="utf-8")).get("trilogy_key", {}).values() if value]


def check_file(name: str, content: bytes, key: Iterable[str]) -> list[str]:
    """Problems, never quoting what was found."""
    problems = []
    if not any(fnmatchcase(name, known) and name.count("/") == known.count("/") for known in KNOWN_FILES):
        problems.append("not a kind of file this project has")
    if name.endswith(".png") and content.startswith(PNG):
        return problems
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        return [*problems, "not text: a game file, a picture or an archive"]
    if any(value in text for value in key):
        problems.append("holds your Trilogy key")
    elif SECRET.search(text):
        problems.append("looks like it holds a key or password")
    if BUILT_PAGE.search(text):
        problems.append("a built page, with the game's script")
    if HOME_FOLDER.search(text):
        problems.append("names a folder on someone's computer")
    return problems


def walk(value, path=""):
    if isinstance(value, dict):
        for name, child in value.items():
            yield path, name, child
            yield from walk(child, f"{path}/{name}")
    elif isinstance(value, list):
        for child in value:
            yield path, None, child
            yield from walk(child, path)


def check_sources(data: Path) -> list[str]:
    recorded = json.loads((data / "SOURCES.json").read_text(encoding="utf-8"))
    files = {path.relative_to(data).as_posix() for path in data.glob("*/*.json")}
    problems = [f"data/{name}: no entry in SOURCES.json" for name in sorted(files - recorded.keys())]
    problems += [f"data/{name}: listed in SOURCES.json but missing" for name in sorted(recorded.keys() - files)]
    for name, entry in recorded.items():
        if not entry.get("source") or not entry.get("licence_link") or entry.get("licence") not in LICENCES:
            problems.append(f"data/{name}: source or licence missing or not allowed")
        if name.startswith("cc-by-sa/") and not (entry.get("link") and entry.get("changes")):
            problems.append(f"data/{name}: link or changes missing")
    return problems


def check_entries(name: str, payload) -> list[str]:
    problems = []
    for path, field, value in walk(payload):
        if field in BARRED_FIELDS:
            problems.append(f"{name}{path}: field {field}")
        elif field == "source" and isinstance(value, str) and value not in WORD_SOURCES:
            problems.append(f"{name}{path}: source {value}")
        elif field == "works" and not set(value) <= GAMES:
            problems.append(f"{name}{path}: other games")
    if name.endswith("character_names.json") and not set(payload) <= GAMES:
        problems.append(f"{name}: other games")
    return problems


class PageText(HTMLParser):
    """The script of a built page, without furigana."""

    HIDDEN = {"script", "style", "rt"}

    def __init__(self, page: str):
        super().__init__()
        self.text = ""
        self._hidden = 0
        self.feed(page)

    def handle_starttag(self, tag, attributes):
        self._hidden += tag in self.HIDDEN

    def handle_endtag(self, tag):
        self._hidden -= tag in self.HIDDEN

    def handle_data(self, data):
        if not self._hidden:
            self.text += "".join(data.split())


def script_pieces(payload, script: str) -> list[str]:
    words, texts = set(), set()
    for _, field, value in walk(payload):
        for text in (field, value):
            if isinstance(text, str):
                is_word = field in WORD_FIELDS or text is field
                (words if is_word and len(text.split("\u241f")[0]) <= LONGEST_WORD else texts).add(text)
    known = "\n".join(words)
    runs = {run for text in texts for run in JAPANESE.findall(text) if KANA.search(run)}
    pieces = {run[at:at + LONG] for run in runs for at in range(len(run) - LONG + 1)}
    return sorted(piece for piece in pieces if KANA.search(piece) and piece in script and piece not in known)


def check_words(data: Path, pages: Path | None) -> list[str]:
    problems = check_sources(data)
    script = ""
    if pages:
        built = sorted(pages.glob("aa*-sc*.html"))
        if not built:
            return [f"no built pages in {pages}"]
        script = "\n".join(PageText(page.read_text(encoding="utf-8")).text for page in built)
    for file in sorted(data.glob("*/*.json")):
        name = file.relative_to(data.parent).as_posix()
        payload = json.loads(file.read_text(encoding="utf-8"))
        problems += check_entries(name, payload)
        if script and "/ours/" in name:
            problems += [f"{name}: script text {piece}" for piece in script_pieces(payload, script)]
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Fails if the project holds something that may not be published.")
    parser.add_argument("--history", action="store_true", help="also check every file in earlier commits")
    parser.add_argument("--pages", type=Path, help="folder of built pages, to look for script text in the word data")
    options = parser.parse_args()
    key = own_key()
    problems = [f"{name}: {problem}" for name, content in project_files() for problem in check_file(name, content, key)]
    if options.history:
        problems += [
            f"{name} (in an earlier commit): {problem}"
            for name, content in earlier_files() if name not in FORMER_FILES
            for problem in check_file(name, content, key)
        ]
    problems += check_words(ROOT / "data", options.pages)
    print("\n".join(dict.fromkeys(problems)) or "No problems found")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
