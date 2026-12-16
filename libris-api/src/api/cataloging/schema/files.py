"""Localização e leitura das definições versionadas de catalogação."""
import json
import os
from pathlib import Path
from typing import Any


CATALOGING_DIR = Path(os.environ.get(
    "LIBRIS_CATALOGING_DIR",
    Path(__file__).resolve().parents[4] / "cataloging_profiles" / "work",
))
PROFILES_DIR = CATALOGING_DIR / "profiles"
TEMPLATES_DIR = Path(os.environ.get("LIBRIS_TEMPLATES_DIR", CATALOGING_DIR / "templates"))


class DefinitionNotFound(FileNotFoundError):
    pass


def version_key(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in version.split("."))
    except ValueError:
        return (0,)


def definitions(kind: str, identifier: str) -> list[dict[str, Any]]:
    root = PROFILES_DIR if kind == "profiles" else TEMPLATES_DIR
    folder = root / identifier
    if not folder.is_dir() or folder.resolve().parent != root.resolve():
        folder = next((candidate for candidate in root.iterdir() if candidate.is_dir() and
                       candidate.resolve().parent == root.resolve() and
                       any(isinstance(value, dict) and value.get("id") == identifier
                           for path in candidate.glob("*.json")
                           for value in [_read_json(path)])), None) if root.is_dir() else None
    if folder is None:
        return []
    result = []
    for path in folder.glob("*.json"):
        if path.is_file():
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(value, dict) and value.get("version", path.stem) == path.stem:
                result.append(value)
    return sorted(result, key=lambda value: version_key(value.get("version", "0")))


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def load_definition(kind: str, identifier: str, version: str | None = None) -> dict[str, Any]:
    available = definitions(kind, identifier)
    if version is None:
        if not available:
            raise DefinitionNotFound(identifier)
        return available[-1]
    for definition in available:
        if definition.get("version") == version:
            return definition
    raise DefinitionNotFound(f"{identifier}@{version}")


def list_definitions(kind: str) -> list[dict[str, Any]]:
    root = PROFILES_DIR if kind == "profiles" else TEMPLATES_DIR
    if not root.is_dir():
        return []
    result: dict[str, dict[str, Any]] = {}
    for folder in sorted(root.iterdir()):
        if folder.is_dir():
            versions = definitions(kind, folder.name)
            if versions:
                result[versions[-1].get("id", folder.name)] = versions[-1]
    return [result[key] for key in sorted(result)]
