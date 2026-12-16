"""Importa uma definição de perfil imutável após as migrações."""
import argparse
import json
from pathlib import Path

from sqlalchemy.orm import Session

from api.cataloging.schema.models import CatalogingProfile, CatalogingProfileVersion
from api.database import SessionLocal
from api.cataloging.schema.files import PROFILES_DIR, version_key


def validate_definition(definition: object) -> dict:
    if not isinstance(definition, dict):
        raise ValueError("A definição deve ser um objeto JSON")
    for key in ("id", "version", "label"):
        if not isinstance(definition.get(key), str) or not definition[key].strip():
            raise ValueError(f"{key} deve ser texto não vazio")
    if definition.get("entity_type") not in ("work", "instance", "item"):
        raise ValueError("entity_type inválido")
    if type(definition.get("schema_version")) is not int or definition["schema_version"] < 1:
        raise ValueError("schema_version inválida")
    # O contrato atual representa os campos como uma árvore indexada por ID;
    # versões antigas usavam sections/fields como listas.
    if not isinstance(definition.get("fields"), dict) and not isinstance(definition.get("sections"), list):
        raise ValueError("fields deve ser um objeto ou sections deve ser uma lista")

    def fields(items: object) -> None:
        if not isinstance(items, list):
            raise ValueError("fields deve ser uma lista")
        for field in items:
            if not isinstance(field, dict) or not isinstance(field.get("id"), str) or not field["id"].strip():
                raise ValueError("Campo deve ter id textual não vazio")
            if "fields" in field:
                fields(field["fields"])
            if "lookup" in field and not isinstance(field["lookup"], dict):
                raise ValueError("lookup deve ser um objeto")
            if "max_occurs" in field and field["max_occurs"] is not None and (type(field["max_occurs"]) is not int or field["max_occurs"] < 1):
                raise ValueError("max_occurs deve ser null ou inteiro positivo")
            if "required_on_publish" in field and type(field["required_on_publish"]) is not bool:
                raise ValueError("required_on_publish deve ser booleano")

    if isinstance(definition.get("sections"), list):
        for section in definition["sections"]:
            if not isinstance(section, dict) or not isinstance(section.get("id"), str) or not section["id"].strip():
                raise ValueError("Seção deve ter id textual não vazio")
            fields(section.get("fields"))
    else:
        def field_tree(items: object) -> None:
            if not isinstance(items, dict):
                raise ValueError("fields deve ser um objeto")
            for field_id, field in items.items():
                if not isinstance(field_id, str) or not field_id.strip() or not isinstance(field, dict):
                    raise ValueError("Campo deve ter identificador e definição válidos")
                if "fields" in field:
                    field_tree(field["fields"])
        field_tree(definition["fields"])
    return definition


def import_profile(session: Session, definition: object) -> None:
    definition = validate_definition(definition)
    profile_id, version = definition["id"], definition["version"]
    profile = session.get(CatalogingProfile, profile_id)
    if profile is None:
        profile = CatalogingProfile(id=profile_id, entity_type=definition["entity_type"])
        session.add(profile)
        session.flush()
    elif profile.entity_type != definition["entity_type"]:
        raise ValueError("entity_type não corresponde ao perfil existente")
    existing = session.get(CatalogingProfileVersion, (profile_id, version))
    if existing is not None:
        if existing.definition != definition:
            raise ValueError("A versão existente possui uma definição diferente")
        if profile.recommended_version is None or version_key(version) > version_key(profile.recommended_version):
            profile.recommended_version = version
        return
    session.add(CatalogingProfileVersion(profile_id=profile_id, version=version, definition=definition))
    session.flush()
    if profile.recommended_version is None or version_key(version) > version_key(profile.recommended_version):
        profile.recommended_version = version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="Arquivo JSON ou diretório de profiles versionados")
    args = parser.parse_args()
    try:
        files = sorted(args.path.rglob("*.json")) if args.path.is_dir() else [args.path]
        if args.path.is_dir() and not files and args.path.name == "profiles":
            files = sorted(PROFILES_DIR.rglob("*.json"))
        if not files:
            raise ValueError("Nenhuma definição JSON encontrada")
        with SessionLocal.begin() as session:
            for file in files:
                import_profile(session, json.loads(file.read_text(encoding="utf-8")))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Erro ao importar perfil: {exc}\n")
    print(f"{len(files)} definição(ões) de perfil importada(s).")


if __name__ == "__main__":
    main()
