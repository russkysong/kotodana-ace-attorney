"""Builds the reader from your own copy of the games and opens it in the browser.

    python build.py                 build what has not been built yet, then open the reader
    python build.py --rebuild       build everything again
    python build.py --rebuild aa1   build one game again
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import traceback
import webbrowser
from pathlib import Path

import investigations.build
import trilogy.build
from reader.analyzer import Analyzer
from reader.library import library_file, write_game, write_index
from reader.page import Game
from settings import DECRYPTED, INVESTIGATIONS, PATH, TRILOGY, Collection, Settings

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
ERROR_LOG = PATH.with_name("error.log")
# The hand-made tables point at line numbers, so each belongs to one exact set of script files.
VERSIONS = json.loads((ROOT / "game_versions.json").read_text(encoding="utf-8"))
GAMES: dict[Game, Collection] = {
    **dict.fromkeys(investigations.build.GAMES, INVESTIGATIONS),
    **dict.fromkeys(trilogy.build.GAMES, TRILOGY),
}


class Problem(Exception):
    """Something the reader can put right, in words for them."""


def checksum(files: list[Path]) -> str:
    total = hashlib.sha256()
    for path in files:
        total.update(path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return total.hexdigest()


def decrypted_folder(game: Game) -> Path | None:
    """Your own unlocked copies of one Trilogy game's script files: local/decrypted/GS1, GS2 or GS3."""
    base = DECRYPTED / f"GS{trilogy.build.GAMES.index(game) + 1}"
    for folder in (base / "scenario", base):
        if folder.is_dir() and any(folder.glob("sc*_text.mdt")):
            return folder
    return None


def build(game: Game, install: Path, analyzer: Analyzer) -> int:
    trilogy_game = GAMES[game] is TRILOGY
    files = (trilogy if trilogy_game else investigations).build.used_files(install, game)
    if not files:
        raise Problem(f"the Japanese script is missing from {install}. Check the game's files in Steam.")
    if checksum(files) != VERSIONS[game.id]:
        raise Problem("this version of the game is not supported. Look for a newer release of this project.")
    if trilogy_game:
        folder = decrypted_folder(game)
        if folder is None:
            raise Problem(
                f"its script files are locked and this project does not unlock them. Unlock them yourself and put the "
                f"files in {DECRYPTED / f'GS{trilogy.build.GAMES.index(game) + 1}'} (see the README)."
            )
        cases = trilogy.build.read_cases(folder, game)
    else:
        cases = investigations.build.read_cases(install, game)
    return write_game(OUTPUT, game, cases, analyzer)


def ask_for_folder(collection: Collection) -> Path | None:
    print(f"\n{collection.title} was not found in Steam's usual folders.")
    if not sys.stdin.isatty():
        return None
    while answer := input(f"Paste the folder that holds {collection.program}, or press Enter to skip: ").strip(" \"'"):
        folder = Path(answer).expanduser()
        if collection.is_in(folder):
            return folder
        print(f"{collection.program} is not in {folder}.")
    return None


def find_folder(collection: Collection, settings: Settings) -> Path | None:
    folder = settings.folder(collection) or ask_for_folder(collection)
    if folder:
        settings.folders[collection.id] = str(folder)
        print(f"{collection.title}: {folder}")
    return folder


def build_all(games: list[Game]) -> None:
    settings = Settings.load()
    folders = {collection: find_folder(collection, settings) for collection in dict.fromkeys(GAMES[game] for game in games)}
    settings.save()
    analyzer = Analyzer()
    for game in games:
        folder = folders[GAMES[game]]
        if not folder:
            continue
        print(f"{game.title} ({game.id}): ", end="", flush=True)
        started = time.monotonic()
        try:
            scenes = build(game, folder, analyzer)
        except Problem as problem:
            print(f"not built: {problem}")
        except Exception:
            ERROR_LOG.write_text(traceback.format_exc(), encoding="utf-8")
            print(f"not built because of an error in this project. Details: {ERROR_LOG}")
        else:
            print(f"{scenes} scenes in {time.monotonic() - started:.0f} seconds")


def main() -> int:
    ids = [game.id for game in GAMES]
    parser = argparse.ArgumentParser(description="Builds the reader from your own copy of the games.")
    parser.add_argument("--rebuild", nargs="*", metavar="GAME", choices=ids, help=f"build again: {', '.join(ids)}")
    parser.add_argument("--no-open", action="store_true", help="do not open the browser")
    options = parser.parse_args()
    # A Windows console may not be able to show Japanese otherwise.
    sys.stdout.reconfigure(encoding="utf-8")

    if options.rebuild is None:
        wanted = [game for game in GAMES if not (OUTPUT / library_file(game)).is_file()]
    else:
        wanted = [game for game in GAMES if game.id in (options.rebuild or ids)]
    if wanted:
        build_all(wanted)
    if not any((OUTPUT / library_file(game)).is_file() for game in GAMES):
        print("\nNothing was built.")
        return 1
    index = write_index(OUTPUT, list(GAMES))
    print(f"\nReader: {index}")
    if not options.no_open:
        webbrowser.open(index.as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
