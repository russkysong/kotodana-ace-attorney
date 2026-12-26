"""Writes a finished game: its pages, its contents page, and the search and term lists its pages load."""
from __future__ import annotations

import html
import json
import shutil
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from itertools import groupby
from pathlib import Path
from string import Template

from reader.analyzer import Analyzer
from reader.annotate import Annotator
from reader.colors import page_css
from reader.page import ASSETS, Game, Position, Scene, render_page

LIBRARY = Template((ASSETS / "library.html").read_text(encoding="utf-8"))
INDEX = Template((ASSETS / "index.html").read_text(encoding="utf-8"))
SHARED_ASSETS = ("reader.css", "reader.js", "library.css", "library.js")
CHEVRON = '<svg class="chevron" viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4"/></svg>'
FULL_WIDTH = str.maketrans("0123456789", "０１２３４５６７８９")
REPEAT_MARKS = "①②③④⑤⑥⑦⑧⑨"


@dataclass(frozen=True)
class Case:
    title: str
    scenes: list[Scene]


def number_repeats(scenes: list[Scene]) -> list[Scene]:
    """Scenes that would read the same in one case get ①②③."""
    totals = Counter(scene.label for scene in scenes)
    seen: Counter[str] = Counter()
    numbered = []
    for scene in scenes:
        if 1 < totals[scene.label] <= len(REPEAT_MARKS):
            mark = REPEAT_MARKS[seen[scene.label]]
            seen[scene.label] += 1
            scene = replace(scene, label=f"{scene.label} {mark}")
        numbered.append(scene)
    return numbered


def library_file(game: Game) -> str:
    return f"{game.id}.html"


def write_game(output: Path, game: Game, cases: list[Case], analyzer: Analyzer) -> int:
    """Replaces everything built for this game before; returns the number of scenes."""
    annotator = Annotator(game.id, analyzer)
    in_order = [(scene, number, len(case.scenes)) for case in cases for number, scene in enumerate(case.scenes, start=1)]
    neighbors = [None, *(scene for scene, _, _ in in_order), None]
    pages = {
        scene.id: render_page(game, scene, Position(neighbors[index], neighbors[index + 2], number, total), annotator)
        for index, (scene, number, total) in enumerate(in_order)
    }
    for folder in ("assets", "search", "terms"):
        (output / folder).mkdir(parents=True, exist_ok=True)
    for old in [output / library_file(game), *output.glob(f"{game.id}-*.html"), *output.glob(f"*/{game.id}-*.js")]:
        old.unlink(missing_ok=True)
    for name in SHARED_ASSETS:
        shutil.copyfile(ASSETS / name, output / "assets" / name)
    for case in cases:
        terms: dict[str, dict[str, dict]] = defaultdict(dict)
        for scene in case.scenes:
            (output / scene.file(game)).write_text(pages[scene.id].html, encoding="utf-8")
            for term in pages[scene.id].terms:
                terms[scene.heading].setdefault(term["key"], term)
        name = f"{game.id}-{case.scenes[0].case}.js"
        _write_script(output / "search" / name, "caseSearch", [
            {"file": scene.file(game), "title": scene.label, "lines": pages[scene.id].search_lines}
            for scene in case.scenes
        ])
        _write_script(output / "terms" / name, "caseTerms", {
            heading: list(found.values()) for heading, found in terms.items()
        })
    (output / library_file(game)).write_text(render_library(game, cases), encoding="utf-8")
    return len(pages)


def _write_script(path: Path, name: str, payload) -> None:
    """A script instead of plain JSON, because a page opened from disk may not fetch files."""
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    path.write_text(f"window.{name} = {data};\n", encoding="utf-8")


def render_library(game: Game, cases: list[Case]) -> str:
    first = cases[0].scenes[0]
    groups = [
        f"<li>{_case(game, number, case, first)}</li>" for number, case in enumerate(cases, start=1)
    ]
    return LIBRARY.substitute(
        title=html.escape(game.title),
        game=game.id,
        colors=page_css(game.series),
        cases="\n".join(groups),
        first=first.file(game),
    )


def _case(game: Game, number: int, case: Case, current: Scene) -> str:
    is_open = current in case.scenes
    rows = []
    for chapter, scenes in groupby(case.scenes, key=lambda scene: scene.chapter):
        if chapter:
            rows.append(f'<li class="scene-chapter">{html.escape(chapter)}</li>')
        rows += [f"<li>{_scene_link(game, scene, scene is current)}</li>" for scene in scenes]
    return (
        f'<section class="case{"" if is_open else " is-collapsed"}">'
        f'<button type="button" class="case-toggle" aria-expanded="{str(is_open).lower()}">'
        f'<span class="case-number">第{str(number).translate(FULL_WIDTH)}話</span>'
        f'<span class="case-title">{html.escape(case.title)}</span>{CHEVRON}</button>'
        f"<ol>{''.join(rows)}</ol></section>"
    )


def _scene_link(game: Game, scene: Scene, is_current: bool) -> str:
    current = ' aria-current="page"' if is_current else ""
    kind = f'<span class="scene-kind">{html.escape(scene.kind)}</span>' if scene.kind else ""
    return (
        f'<a class="scene-link" href="{scene.file(game)}" target="reader-frame"{current}>{kind}'
        f'<span class="scene-title">{html.escape(scene.label)}</span></a>'
    )


def write_index(output: Path, games: list[Game]) -> Path:
    """The first page: every game built so far."""
    links = [
        f'<li><a href="{library_file(game)}">{html.escape(game.title)}</a></li>'
        for game in games if (output / library_file(game)).is_file()
    ]
    path = output / "index.html"
    path.write_text(INDEX.substitute(games="\n".join(links)), encoding="utf-8")
    return path
