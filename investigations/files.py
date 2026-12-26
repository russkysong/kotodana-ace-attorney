"""Finds and opens the Investigations Collection's Unity bundles."""
from __future__ import annotations

import struct
from pathlib import Path

import UnityPy

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.17f1"
BUNDLES = "GK12_Data/StreamingAssets/aa/StandaloneWindows64"
AUTOPLAY = "gk_tuning_assets_all_*.bundle"


def script_bundles(install: Path, prefix: str) -> list[Path]:
    """The full game's bundle, then the one with the scenes it shares with its demo."""
    found = sorted((install / BUNDLES).glob(f"{prefix}_scriptmessage_jpn*_assets_all_*.bundle"))
    return sorted(found, key=lambda path: "_trial_" in path.name)


def used_files(install: Path, prefix: str) -> list[Path]:
    return [*script_bundles(install, prefix), *sorted((install / BUNDLES).glob(AUTOPLAY))]


def script_files(install: Path, prefix: str) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for bundle in script_bundles(install, prefix):
        for item in UnityPy.load(str(bundle)).objects:
            if item.type.name == "TextAsset":
                files.setdefault(item.peek_name(), _text_asset(item.get_raw_data()))
    return files


def _text_asset(raw: bytes) -> bytes:
    """Read by hand, because the scripts are not text and UnityPy would decode them as such."""
    name_length = struct.unpack_from("<I", raw)[0]
    offset = (4 + name_length + 3) & ~3
    length = struct.unpack_from("<I", raw, offset)[0]
    return bytes(raw[offset + 4 : offset + 4 + length])


def autoplay_tables(install: Path, prefix: str) -> dict[str, bytes]:
    """The game stores each table twice; the longer one is the full game's, the other the demo's."""
    tables: dict[str, bytes] = {}
    for bundle in (install / BUNDLES).glob(AUTOPLAY):
        for item in UnityPy.load(str(bundle)).objects:
            if item.type.name != "MonoBehaviour":
                continue
            name = item.peek_name() or ""
            if name.startswith(f"{prefix}_s"):
                raw = bytes(item.get_raw_data())
                if len(raw) > len(tables.get(name, b"")):
                    tables[name] = raw
    return tables
