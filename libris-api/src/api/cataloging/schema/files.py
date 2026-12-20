"""Descoberta e leitura segura das definições JSON versionadas."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from api.cataloging.schema.entities import EntityType

_DEFAULT_ROOT = Path(__file__).resolve().parents[4] / "cataloging_profiles"
_VERSION = re.compile(r"^(0|[1-9]\d*)(\.(0|[1-9]\d*)){1,3}$")
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _configured_root() -> tuple[Path, bool]:
    explicit = os.environ.get("LIBRIS_CATALOGING_ROOT")
    if explicit:
        path = Path(explicit).expanduser()
        return (path if path.is_absolute() else _DEFAULT_ROOT.parent / path).resolve(), False
    legacy = os.environ.get("LIBRIS_CATALOGING_DIR")
    if legacy:
        path = Path(legacy).expanduser()
        path = (path if path.is_absolute() else _DEFAULT_ROOT.parent / path).resolve()
        if path.name == "work" and (path / "profiles").exists():
            return path.parent, True
        if path.name == "cataloging_profiles":
            return path, False
        if path.name == "profiles" and path.parent.name == "work":
            return path.parent.parent, True
        return path, True
    return _DEFAULT_ROOT, False


CATALOGING_ROOT, _LEGACY_ROOT = _configured_root()
# Compatibility constants retained for existing imports.
CATALOGING_DIR = CATALOGING_ROOT / "work"
PROFILES_DIR = CATALOGING_DIR / "profiles"
TEMPLATES_DIR = Path(os.environ.get("LIBRIS_TEMPLATES_DIR", CATALOGING_DIR / "templates")).expanduser().resolve()


class DefinitionNotFound(FileNotFoundError):
    """Definition or explicitly requested version does not exist."""


class InvalidDefinitionError(ValueError):
    """A discovered definition is malformed or inconsistent with its path."""


class DefinitionConflictError(InvalidDefinitionError):
    """Two files claim the same globally unique definition/version key."""


def version_key(version: str) -> tuple[int, ...]:
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise InvalidDefinitionError(f"Versão inválida: {version!r}")
    return tuple(int(part) for part in version.split("."))


def _kind(kind: str) -> str:
    if kind not in ("profiles", "templates"):
        raise ValueError(f"kind inválido: {kind!r}")
    return kind


def _entity(value: EntityType | str | None) -> EntityType | None:
    if value is None:
        return None
    try:
        return EntityType(value)
    except ValueError as exc:
        raise ValueError(f"entity_type inválido: {value!r}") from exc


def _entity_roots(kind: str, entity_type: EntityType | None) -> list[tuple[Path, EntityType | None]]:
    kind = _kind(kind)
    if entity_type is not None:
        root = CATALOGING_ROOT / entity_type.value / kind
        if entity_type is EntityType.WORK and (_LEGACY_ROOT or os.environ.get("LIBRIS_TEMPLATES_DIR")):
            root = PROFILES_DIR if kind == "profiles" else TEMPLATES_DIR
        return [(root, entity_type)]
    result = []
    for entity in EntityType:
        root = CATALOGING_ROOT / entity.value / kind
        if entity is EntityType.WORK and (_LEGACY_ROOT or os.environ.get("LIBRIS_TEMPLATES_DIR")):
            root = PROFILES_DIR if kind == "profiles" else TEMPLATES_DIR
        result.append((root, entity))
    return result


def _safe_child(root: Path, child: Path) -> bool:
    try:
        resolved_root, resolved_child = root.resolve(), child.resolve()
        if not resolved_child.is_relative_to(resolved_root):
            return False
        template_legacy = bool(os.environ.get("LIBRIS_TEMPLATES_DIR")) and resolved_root == TEMPLATES_DIR.resolve()
        if not _LEGACY_ROOT and not template_legacy and not resolved_root.is_relative_to(CATALOGING_ROOT.resolve()):
            return False
        return True
    except (OSError, RuntimeError):
        return False


def _validate(value: Any, path: Path, kind: str, directory_entity: EntityType | None) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InvalidDefinitionError(f"{path.name}: definição deve ser um objeto JSON")
    identifier, version = value.get("id"), value.get("version")
    if not isinstance(identifier, str) or not _IDENTIFIER.fullmatch(identifier):
        raise InvalidDefinitionError(f"{path.name}: id ausente ou inválido")
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise InvalidDefinitionError(f"{path.name}: version ausente ou inválida")
    if path.stem != version:
        raise InvalidDefinitionError(f"{path}: version não corresponde ao nome do arquivo")
    if path.parent.name != identifier:
        # Explicit legacy alias: historical workspaces and URLs use monograph.
        if not (kind == "templates" and directory_entity is EntityType.WORK and
                path.parent.name == "monograph" and identifier == "work-monograph"):
            raise InvalidDefinitionError(f"{path}: id não corresponde ao diretório")
    try:
        declared = EntityType(value["entity_type"])
    except (KeyError, ValueError, TypeError) as exc:
        # Only the historic monograph file omitted some modern metadata.
        if kind == "templates" and directory_entity is EntityType.WORK and path.parent.name == "monograph":
            declared = EntityType.WORK
            value = {**value, "entity_type": "work"}
        else:
            raise InvalidDefinitionError(f"{path}: entity_type ausente ou inválido") from exc
    if directory_entity is not None and declared is not directory_entity:
        raise InvalidDefinitionError(f"{path}: entity_type não corresponde ao diretório")
    try:
        from api.cataloging.schema.schemas import Profile, Template
        (Profile if kind == "profiles" else Template).model_validate(value)
    except Exception as exc:
        raise InvalidDefinitionError(f"{path}: definição estruturalmente inválida ({exc})") from exc
    return value


def _read(path: Path, kind: str, entity: EntityType | None) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InvalidDefinitionError(f"{path}: JSON inválido") from exc
    result = _validate(value, path, kind, entity)
    # The old directory name is an explicit alias; preserve the historical JSON on disk.
    if kind == "templates" and entity is EntityType.WORK and path.parent.name == "monograph":
        return {**result, "id": "monograph"}
    return result


def definitions(kind: str, identifier: str, *, entity_type: EntityType | str | None = None) -> list[dict[str, Any]]:
    _kind(kind)
    if not isinstance(identifier, str) or not _IDENTIFIER.fullmatch(identifier):
        raise ValueError("identifier inválido")
    entity = _entity(entity_type)
    result: list[dict[str, Any]] = []
    for root, root_entity in _entity_roots(kind, entity):
        if not root.is_dir():
            continue
        direct = root / identifier
        if direct.is_dir() and _safe_child(root, direct):
            candidates = [direct]
        else:
            candidates = sorted(p for p in root.iterdir() if p.is_dir() and _safe_child(root, p))
        for folder in candidates:
            for path in sorted(folder.glob("*.json")):
                if path.is_file() and _safe_child(folder, path):
                    definition = _read(path, kind, root_entity)
                    if definition["id"] == identifier:
                        result.append(definition)
    return sorted(result, key=lambda d: version_key(d["version"]))


def load_definition(kind: str, identifier: str, version: str | None = None, *,
                    entity_type: EntityType | str | None = None) -> dict[str, Any]:
    _kind(kind)
    if version is not None:
        version_key(version)
    found = definitions(kind, identifier, entity_type=entity_type)
    keys: dict[str, dict[str, Any]] = {}
    owner: EntityType | None = None
    for definition in found:
        current_entity = EntityType(definition["entity_type"])
        if owner is not None and current_entity is not owner:
            raise DefinitionConflictError(f"O identificador global {identifier!r} pertence a mais de uma entidade")
        owner = current_entity
        previous = keys.get(definition["version"])
        if previous is not None and previous != definition:
            raise DefinitionConflictError(f"Conflito em {kind} {identifier}@{definition['version']}")
        keys[definition["version"]] = definition
    if version is not None:
        if version not in keys:
            raise DefinitionNotFound(f"{identifier}@{version}")
        return keys[version]
    if not keys:
        raise DefinitionNotFound(identifier)
    eligible = [value for value in keys.values() if value.get("status") != "draft"]
    if not eligible:
        raise DefinitionNotFound(identifier)
    return max(eligible, key=lambda d: version_key(d["version"]))


def list_definitions(kind: str, *, entity_type: EntityType | str | None = None) -> list[dict[str, Any]]:
    _kind(kind)
    entity = _entity(entity_type)
    latest: dict[str, dict[str, Any]] = {}
    owners: dict[str, EntityType] = {}
    for root, root_entity in _entity_roots(kind, entity):
        if not root.is_dir():
            continue
        for folder in sorted(root.iterdir()):
            if not folder.is_dir() or not _safe_child(root, folder):
                continue
            for path in sorted(folder.glob("*.json")):
                if not path.is_file() or not _safe_child(folder, path):
                    continue
                definition = _read(path, kind, root_entity)
                if definition.get("status") == "draft":
                    continue
                key = definition["id"]
                current_entity = EntityType(definition["entity_type"])
                if key in owners and owners[key] is not current_entity:
                    raise DefinitionConflictError(f"O identificador global {key!r} pertence a mais de uma entidade")
                owners[key] = current_entity
                previous = latest.get(key)
                if previous and previous["version"] == definition["version"] and previous != definition:
                    raise DefinitionConflictError(f"Conflito em {kind} {key}@{definition['version']}")
                if previous is None or version_key(definition["version"]) > version_key(previous["version"]):
                    latest[key] = definition
    return [latest[key] for key in sorted(latest)]
