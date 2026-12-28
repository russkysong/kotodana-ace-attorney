"""Lays out one scene as a web page."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field, replace
from itertools import groupby
import json
from pathlib import Path
from string import Template

from reader.annotate import Annotator
from reader.colors import Series, page_css, speaker_css
from reader.panels import WRONG, Panel, Row, Testimony, plan
from reader.script_line import ScriptLine
from reader.search import search_key

ASSETS = Path(__file__).with_name("assets")
PAGE = Template((ASSETS / "page.html").read_text(encoding="utf-8"))
HOLD_IT = "待った"
SCENE_HEADER_MARK = re.compile(r"午前|午後|同日|\d+\s*階|検察局")
SCENE_HEADER_LENGTH = 28
TESTIMONY_HEADER = re.compile(r"[～~].+[～~]")
SNIPPET_LENGTH = 48


@dataclass(frozen=True)
class Game:
    id: str
    title: str
    series: Series
    press_label: str
    object_names: dict[str, str] | None = field(default=None, hash=False)
    """What can be picked in an investigation, by a digest of the reply; None leaves those replies in the story."""


@dataclass(frozen=True)
class Scene:
    id: str
    label: str
    case: str
    """The case the scene belongs to, such as sc1; search and terms work within it."""
    heading: str
    lines: list[ScriptLine] = field(repr=False)
    speaker_colors: dict[str, str] = field(repr=False)
    chapter: str = ""
    kind: str = ""

    def file(self, game: Game) -> str:
        return f"{game.id}-{self.id}.html"


@dataclass(frozen=True)
class Page:
    html: str
    search_lines: list[list[str]]
    terms: list[dict]


def narration_class(text: str) -> str:
    stripped = text.strip()
    compact = re.sub(r"\s+", "", stripped)
    if stripped.startswith("（") and stripped.endswith("）"):
        return "narration stage-dir"
    if TESTIMONY_HEADER.fullmatch(compact):
        return "narration scene-header"
    if len(compact) <= SCENE_HEADER_LENGTH and SCENE_HEADER_MARK.search(stripped):
        return "narration scene-header"
    return "narration"


def _panel_head(title: str, can_open_all: bool) -> str:
    button = '<button class="open-all" type="button">すべて開く</button>' if can_open_all else ""
    return f'<div class="scene-panel-head">{title}{button}</div>'


def _on_main_route(lines: list[ScriptLine]) -> list[ScriptLine]:
    return [replace(line, route="main") for line in lines]


def _fold_title(line: ScriptLine) -> str:
    """The title of the fold for a line outside the main route."""
    if line.route == "press":
        return HOLD_IT
    if line.route == "wrong" and line.choice_label:
        return f"{WRONG}：{line.choice_label}"
    return line.choice_label or WRONG


class BodyWriter:
    def __init__(self, annotator: Annotator, press_label: str):
        self._annotator = annotator
        self._press_label = press_label
        self.search_lines: list[list[str]] = []
        self.terms: dict[str, dict] = {}

    def write(self, lines: list[ScriptLine], object_names: dict[str, str] | None) -> str:
        blocks = []
        for section in plan(lines, object_names):
            if isinstance(section, Panel):
                blocks.append(self._panel(section))
            elif isinstance(section, Testimony):
                blocks.append(self._testimony(section))
            else:
                blocks.append(self._story(section))
        return "\n".join(blocks)

    def _panel(self, panel: Panel) -> str:
        can_open_all = sum(len(rows) for _, rows in panel.groups) > 1
        content = [
            _panel_head(f"<h2>{html.escape(title)}</h2>", number == 0 and can_open_all) + self._rows(rows)
            for number, (title, rows) in enumerate(panel.groups)
        ]
        return f'<section class="scene-panel">{"\n".join(content)}</section>'

    def _testimony(self, testimony: Testimony) -> str:
        content = [_panel_head(self._story([testimony.title]), True)]
        for statement in testimony.statements:
            content.append(
                f'<div class="statement"><div class="statement-pin">{self._story(statement.lines)}'
                f'<button class="press-button" type="button" aria-expanded="false">{self._press_label}</button></div>'
                f'<details class="press"><summary tabindex="-1">{self._press_label}</summary>'
                f'<div class="scene-lines">{self._press_replies(statement.replies)}</div></details></div>'
            )
        if testimony.rows:
            content.append(self._rows([
                Row(row.name, [_on_main_route(lines) for lines in row.variants]) for row in testimony.rows
            ]))
        return f'<section class="scene-panel">{"\n".join(content)}</section>'

    def _press_replies(self, lines: list[ScriptLine]) -> str:
        return self._story([replace(line, route="main") if line.route == "press" else line for line in lines])

    def _rows(self, rows: list[Row]) -> str:
        folds = [
            f"<details><summary>{html.escape(row.name)}</summary>"
            + "".join(f'<div class="scene-lines">{self._story(lines)}</div>' for lines in row.variants)
            + "</details>"
            for row in rows
        ]
        return f'<div class="scene-rows">{"\n".join(folds)}</div>'

    def _story(self, lines: list[ScriptLine]) -> str:
        def block(line: ScriptLine):
            if line.topic:
                return "topic", line.topic, line.topic_open
            if line.kind == "choice":
                return ("choice",)
            return "line", line.route, line.choice_label if line.route != "main" else None

        blocks = []
        for (kind, *_), group in groupby(lines, key=block):
            members = list(group)
            first = members[0]
            if kind == "topic":
                body = self._story([replace(line, topic="", topic_open=False) for line in members])
                opened = " open" if first.topic_open else ""
                blocks.append(
                    f'<details class="fold"{opened}><summary>{html.escape(first.topic)}</summary>{body}</details>'
                )
            elif kind == "choice":
                chips = "".join(self._line(line, '<p class="choice-chip" id="{id}">{text}</p>') for line in members)
                blocks.append(f'<div class="choice-row">{chips}</div>')
            elif first.route != "main":
                body = "\n".join(map(self._card, members))
                blocks.append(
                    f'<details class="fold"><summary>{html.escape(_fold_title(first))}</summary>{body}</details>'
                )
            else:
                blocks += [self._card(line) if line.kind == "speech" else self._narration(line) for line in members]
        return "\n".join(blocks)

    def _narration(self, line: ScriptLine) -> str:
        return self._line(line, f'<p class="{narration_class(line.text)}" id="{{id}}">{{text}}</p>')

    def _card(self, line: ScriptLine) -> str:
        speaker = html.escape(line.speaker or "")
        caption = f'<figcaption title="{speaker}"><span class="speaker-name">{speaker}</span></figcaption>'
        return self._line(
            line,
            f'<figure class="vn-line" data-author="{html.escape(line.author_id)}" id="{{id}}">'
            f"{caption if speaker else ''}<p>{{text}}</p></figure>",
        )

    def _line(self, line: ScriptLine, markup: str) -> str:
        line_id = f"L{len(self.search_lines) + 1}"
        annotated = self._annotator.annotate_line(line.text)
        written, spoken = search_key(line.text), search_key(annotated.spoken)
        self.search_lines.append([
            line_id, written, spoken if spoken != written else "",
            " ".join(line.text.replace("\n", "").split())[:SNIPPET_LENGTH],
            line.speaker or "", " ".join(annotated.meanings),
        ])
        for term in annotated.terms:
            self.terms.setdefault(term["key"], term)
        markup = markup.replace("{id}", line_id).replace("{text}", annotated.html)
        if line.kind == "speech" and annotated.spoken_rows:
            # Read-aloud speaks the furigana reading, row by row, so the voice never meets a kanji.
            spoken_rows = json.dumps(annotated.spoken_rows, ensure_ascii=False)
            markup = markup.replace('id="' + line_id + '"', f'id="{line_id}" data-read=\'{spoken_rows}\'')
        return markup


@dataclass(frozen=True)
class Position:
    """Where a scene stands among its game's scenes."""

    previous: Scene | None
    next: Scene | None
    number: int
    scenes_in_case: int


PREVIOUS_ICON, NEXT_ICON = "m12 4.5-5.5 5.5 5.5 5.5", "m8 4.5 5.5 5.5L8 15.5"


def _step(game: Game, scene: Scene | None, label: str, icon: str) -> str:
    link = f'href="{scene.file(game)}"' if scene else 'aria-disabled="true"'
    return (
        f'<a class="bar-button" {link} aria-label="{label}">'
        f'<svg class="bar-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="{icon}"/></svg></a>'
    )


def render_page(game: Game, scene: Scene, position: Position, annotator: Annotator) -> Page:
    writer = BodyWriter(annotator, game.press_label)
    body = writer.write(scene.lines, game.object_names)
    page = PAGE.substitute(
        title=html.escape(scene.label),
        game_title=html.escape(game.title),
        game=game.id,
        case=f"{game.id}-{scene.case}",
        file=scene.file(game),
        heading=html.escape(scene.heading),
        colors=page_css(game.series) + "\n" + speaker_css(game.series, scene.speaker_colors),
        previous=_step(game, position.previous, "前の場面", PREVIOUS_ICON),
        place=f"{position.number} / {position.scenes_in_case}" if position.scenes_in_case > 1 else "",
        next=_step(game, position.next, "次の場面", NEXT_ICON),
        continue_link=(
            f'<nav class="scene-end"><a class="scene-next" href="{position.next.file(game)}">'
            f"次へ · {html.escape(position.next.label)}</a></nav>" if position.next else ""
        ),
        body=body,
    )
    return Page(page, writer.search_lines, list(writer.terms.values()))
