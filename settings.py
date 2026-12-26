"""Where the games are, and the Trilogy key. Both are kept in local/settings.toml, which git ignores."""
from __future__ import annotations

import json
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

PATH = Path(__file__).resolve().parent / "local" / "settings.toml"
MAC_STEAM = Path.home() / "Library/Application Support/Steam"
STEAM_LIBRARIES = {
    "win32": [Path("C:/Program Files (x86)/Steam"), Path("C:/Program Files/Steam")],
    "darwin": [MAC_STEAM],
    "linux": [Path.home() / ".steam/steam", Path.home() / ".local/share/Steam"],
}


@dataclass(frozen=True)
class Collection:
    id: str
    title: str
    program: str
    folder: str
    depot: str
    """Where Steam's console puts the files on a Mac."""

    def is_in(self, folder: Path) -> bool:
        return (folder / self.program).is_file()

    def usual_folders(self) -> list[Path]:
        folders = [library / "steamapps/common" / self.folder for library in _steam_libraries()]
        if sys.platform == "darwin":
            folders.append(MAC_STEAM / "Steam.AppBundle/Steam/Contents/MacOS/steamapps/content" / self.depot)
        return folders


INVESTIGATIONS = Collection(
    "investigations", "Ace Attorney Investigations Collection", "GK12.exe",
    "Ace Attorney Investigations Collection", "app_2401970/depot_2401971",
)
TRILOGY = Collection(
    "trilogy", "Phoenix Wright: Ace Attorney Trilogy", "PWAAT.exe",
    "Phoenix Wright Ace Attorney Trilogy", "app_787480/depot_787481",
)


@dataclass
class Settings:
    folders: dict[str, str] = field(default_factory=dict)
    key: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls) -> Settings:
        if not PATH.is_file():
            return cls()
        payload = tomllib.loads(PATH.read_text(encoding="utf-8"))
        return cls(payload.get("folders", {}), payload.get("trilogy_key", {}))

    def save(self) -> None:
        PATH.parent.mkdir(exist_ok=True)
        key = {"password": "", "salt": "", **self.key}
        PATH.write_text(
            "# The folders that hold GK12.exe and PWAAT.exe.\n[folders]\n" + _lines(self.folders)
            + "\n# The Trilogy's script files are locked. Their key is not included.\n[trilogy_key]\n" + _lines(key),
            encoding="utf-8",
        )

    def folder(self, collection: Collection) -> Path | None:
        """The folder written in the settings, else the first usual one, that has the game."""
        written = self.folders.get(collection.id)
        folders = [Path(written).expanduser()] if written else []
        return next(filter(collection.is_in, folders + collection.usual_folders()), None)


def _lines(values: dict[str, str]) -> str:
    # A JSON string is also a TOML string.
    return "".join(f"{name} = {json.dumps(value, ensure_ascii=False)}\n" for name, value in values.items())


def _steam_libraries() -> list[Path]:
    """Steam's own folder and the other library folders it lists, such as on a second drive."""
    libraries = []
    for steam in STEAM_LIBRARIES.get(sys.platform, []):
        libraries.append(steam)
        listed = steam / "steamapps/libraryfolders.vdf"
        if listed.is_file():
            quoted = [line.split('"') for line in listed.read_text(encoding="utf-8").splitlines()]
            libraries += [Path(parts[3].replace("\\\\", "\\")) for parts in quoted if len(parts) > 3 and parts[1] == "path"]
    return libraries
