from dataclasses import dataclass


@dataclass(frozen=True)
class ScriptLine:
    speaker: str | None
    text: str
    kind: str = "narration"
    author_id: str = ""
    route: str = "main"
    choice_label: str | None = None
    talk_target: str = ""
    topic: str = ""
    topic_open: bool = False
