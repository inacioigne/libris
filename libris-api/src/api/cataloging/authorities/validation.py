"""Validação estrutural independente de HTTP e banco de dados."""
import json
import math
from collections.abc import Mapping
from urllib.parse import urlsplit
from typing import Any

from api.cataloging.authorities.commands import CreateAgentCommand, UpdateAgentCommand
from api.cataloging.authorities.exceptions import AuthorityValidationError, ValidationIssue
from api.cataloging.authorities.models import normalize_identifier, normalize_label

LABEL_TYPES = {"variant", "alternative", "abbreviated"}


def _pointer(base: str, part: str | int) -> str:
    return base + "/" + str(part).replace("~", "~0").replace("/", "~1")


def _issue(issues: list[ValidationIssue], code: str, field: str, message: str) -> None:
    issues.append(ValidationIssue(code, field or "/", message))


def _valid_uri(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parts = urlsplit(value.strip())
        return bool(parts.scheme and (parts.netloc or parts.scheme.lower() in {"urn", "mailto"}))
    except ValueError:
        return False


def validate_agent_command(data: CreateAgentCommand | UpdateAgentCommand) -> tuple[str, str, dict[str, Any]]:
    issues: list[ValidationIssue] = []
    label = data.preferred_label
    if not isinstance(label, str) or not label.strip():
        _issue(issues, "invalid_preferred_label", "/preferred_label", "Nome preferencial obrigatório.")
    class_uri = data.class_uri
    if not _valid_uri(class_uri):
        _issue(issues, "invalid_class_uri", "/class_uri", "A classe deve ser uma URI absoluta válida.")
    if not isinstance(data.content, Mapping):
        _issue(issues, "invalid_agent_content", "/content", "O conteúdo deve ser um objeto JSON.")
        content: dict[str, Any] = {}
    else:
        content = dict(data.content)
        try:
            json.dumps(content, allow_nan=False)
        except (TypeError, ValueError, OverflowError):
            _issue(issues, "invalid_agent_content", "/content", "O conteúdo deve ser serializável como JSON.")
    seen_labels: set[tuple[str, str, str | None]] = set()
    for i, item in enumerate(data.labels):
        path = _pointer("/labels", i)
        if not isinstance(item.label, str) or not item.label.strip():
            _issue(issues, "invalid_label", path + "/label", "Forma variante obrigatória.")
        if item.label_type not in LABEL_TYPES:
            _issue(issues, "invalid_label_type", path + "/label_type", "Tipo de forma variante inválido.")
        if item.language is not None and (not isinstance(item.language, str) or not item.language.strip()):
            _issue(issues, "invalid_language", path + "/language", "Idioma não pode ser vazio.")
        identity = (item.label_type, normalize_label(item.label) if isinstance(item.label, str) else "", item.language)
        if identity in seen_labels:
            _issue(issues, "duplicate_label", path, "Forma variante repetida no registro.")
        seen_labels.add(identity)
    seen_ids: set[tuple[str, str]] = set()
    for i, item in enumerate(data.identifiers):
        path = _pointer("/identifiers", i)
        scheme = item.scheme.strip().casefold() if isinstance(item.scheme, str) else ""
        if not scheme:
            _issue(issues, "invalid_identifier_scheme", path + "/scheme", "Esquema obrigatório.")
        if not isinstance(item.value, str) or not item.value.strip():
            _issue(issues, "invalid_identifier", path + "/value", "Identificador obrigatório.")
        if item.uri is not None and not _valid_uri(item.uri):
            _issue(issues, "invalid_identifier_uri", path + "/uri", "URI do identificador inválida.")
        normalized = normalize_identifier(scheme, item.value) if isinstance(item.value, str) else ""
        if not normalized:
            _issue(issues, "invalid_identifier", path + "/value", "Identificador normalizado não pode ser vazio.")
        identity = (scheme, normalized)
        if identity in seen_ids:
            _issue(issues, "duplicate_identifier", path + "/value", "Identificador repetido no registro.")
        seen_ids.add(identity)
    if issues:
        raise AuthorityValidationError(issues)
    return label.strip(), class_uri.strip(), content
