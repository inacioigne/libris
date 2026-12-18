"""Validação pura e recursiva de documentos segundo uma definição de profile."""
from collections.abc import Mapping
from urllib.parse import urlsplit
from typing import Any

from api.cataloging.authorities.exceptions import ValidationIssue


def _pointer(base: str, part: str | int) -> str:
    return base + "/" + str(part).replace("~", "~0").replace("/", "~1")


def _uri(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        return bool(parsed.scheme and (parsed.netloc or parsed.scheme.lower() in {"urn", "mailto"}))
    except ValueError:
        return False


def validate_document(profile: Mapping[str, Any], document: object, *, base_path: str = "/data") -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    protected = {"id", "authority_id", "type", "entity_type", "class_uri", "status", "current_revision", "created_by_id", "updated_by_id", "created_at", "updated_at", "normalized_preferred_label", "normalized_label", "normalized_value"}

    def fields(definitions: Mapping[str, Any], value: object, path: str) -> None:
        if not isinstance(value, Mapping):
            issues.append(ValidationIssue("type", path, "Esperado um objeto."))
            return
        for key in value:
            if key in protected:
                issues.append(ValidationIssue("protected_field", _pointer(path, key), "Campo protegido não pode ser informado."))
            elif key not in definitions:
                issues.append(ValidationIssue("unknown_field", _pointer(path, key), "Campo não declarado no profile."))
        for key, field in definitions.items():
            field_path = _pointer(path, key)
            supplied = key in value
            item = value.get(key)
            maximum = field.get("max_occurs", 1)
            minimum = field.get("min_occurs_on_publish", 0)
            repeating = maximum is None or maximum > 1
            if supplied and isinstance(item, str) and not item.strip() and minimum == 0:
                # Frontends may initialize optional scalar controls (including
                # repeatable literals) with an empty string.
                continue
            if not supplied or item is None:
                if minimum:
                    issues.append(ValidationIssue("required", field_path, "Campo obrigatório."))
                continue
            if repeating:
                if not isinstance(item, list):
                    issues.append(ValidationIssue("cardinality", field_path, "Esperada uma coleção."))
                    continue
                values = item
                if len(values) < minimum:
                    issues.append(ValidationIssue("min_occurs", field_path, f"Mínimo de {minimum} ocorrência(s)."))
                if maximum is not None and len(values) > maximum:
                    issues.append(ValidationIssue("max_occurs", field_path, f"Máximo de {maximum} ocorrência(s)."))
            else:
                if isinstance(item, list):
                    issues.append(ValidationIssue("cardinality", field_path, "Esperado um único valor."))
                    continue
                values = [item]
            for index, child in enumerate(values):
                child_path = _pointer(field_path, index) if repeating else field_path
                if child is None or (isinstance(child, str) and not child.strip()):
                    if minimum:
                        issues.append(ValidationIssue("required", child_path, "Campo obrigatório."))
                    continue
                kind = field.get("value_type")
                if kind == "resource":
                    fields(field.get("fields", {}), child, child_path)
                elif kind == "literal":
                    datatype = field.get("datatype")
                    if datatype == "http://www.w3.org/2001/XMLSchema#string" and not isinstance(child, str):
                        issues.append(ValidationIssue("type", child_path, "Esperado um texto."))
                        continue
                    if datatype == "http://www.w3.org/2001/XMLSchema#anyURI" and (not isinstance(child, str) or not _uri(child)):
                        issues.append(ValidationIssue("invalid_uri", child_path, "URI inválida."))
                        continue
                    if datatype not in {None, "http://www.w3.org/2001/XMLSchema#string", "http://www.w3.org/2001/XMLSchema#anyURI"}:
                        issues.append(ValidationIssue("unsupported_datatype", child_path, "Datatype não suportado para criação."))
                        continue
                    constraints = field.get("constraints") or {}
                    if isinstance(child, str):
                        if constraints.get("non_blank") and not child.strip():
                            issues.append(ValidationIssue("non_blank", child_path, "O valor não pode ficar vazio."))
                        if constraints.get("min_length") is not None and len(child) < constraints["min_length"]:
                            issues.append(ValidationIssue("min_length", child_path, "O valor é menor que o mínimo permitido."))
                        if constraints.get("max_length") is not None and len(child) > constraints["max_length"]:
                            issues.append(ValidationIssue("max_length", child_path, "O valor excede o máximo permitido."))
                elif kind == "reference" and not isinstance(child, (str, Mapping)):
                    issues.append(ValidationIssue("type", child_path, "Representação de referência inválida."))

    if not isinstance(profile.get("fields"), Mapping):
        return [ValidationIssue("invalid_profile", "/profile_version", "Definição de profile inválida.")]
    fields(profile["fields"], document, base_path)
    return issues


def prepare_document(document: Mapping[str, Any], profile: Mapping[str, Any]) -> dict[str, Any]:
    """Remove apenas strings vazias de campos opcionais; nunca muta a entrada."""
    result = dict(document)
    definitions = profile["fields"]
    for key, field in definitions.items():
        if key not in result:
            continue
        value = result[key]
        if field.get("value_type") == "resource" and isinstance(value, dict):
            result[key] = prepare_document(value, {"fields": field.get("fields", {})})
        elif isinstance(value, list) and field.get("value_type") == "resource":
            result[key] = [prepare_document(item, {"fields": field.get("fields", {})}) if isinstance(item, dict) else item for item in value]
        elif isinstance(value, str) and not value.strip() and field.get("min_occurs_on_publish", 0) == 0:
            result.pop(key)
    return result
