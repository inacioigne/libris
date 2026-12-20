"""Importa uma definição de perfil imutável após as migrações."""
import argparse
import json
import re
from pathlib import Path

from sqlalchemy.orm import Session

from api.cataloging.schema.models import CatalogingProfile, CatalogingProfileVersion
from api.cataloging.schema.schemas import Profile
from api.database import SessionLocal
from api.cataloging.schema.entities import EntityType
from api.cataloging.schema.files import CATALOGING_ROOT, version_key


def validate_definition(definition: object) -> dict:
    if not isinstance(definition, dict):
        raise ValueError("A definição deve ser um objeto JSON")
    for key in ("id", "version", "label"):
        if not isinstance(definition.get(key), str) or not definition[key].strip():
            raise ValueError(f"{key} deve ser texto não vazio")
    if definition.get("entity_type") not in {entity.value for entity in EntityType}:
        raise ValueError("entity_type inválido")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", definition["id"]):
        raise ValueError("id inválido")
    version_key(definition["version"])
    if type(definition.get("schema_version")) is not int or definition["schema_version"] < 1:
        raise ValueError("schema_version inválida")
    if not isinstance(definition.get("fields"), dict):
        raise ValueError("fields deve ser um objeto indexado pelo identificador do campo")

    def field_tree(items: object) -> None:
        if not isinstance(items, dict):
            raise ValueError("fields deve ser um objeto indexado pelo identificador do campo")
        for field_id, field in items.items():
            if not isinstance(field_id, str) or not field_id.strip() or not isinstance(field, dict):
                raise ValueError("Campo deve ter identificador e definição válidos")
            if field.get("value_type") not in ("literal", "reference", "resource"):
                raise ValueError("value_type inválido")
            if "fields" in field:
                field_tree(field["fields"])
            if "lookup" in field and not isinstance(field["lookup"], dict):
                raise ValueError("lookup deve ser um objeto")
            if "max_occurs" in field and field["max_occurs"] is not None and (type(field["max_occurs"]) is not int or field["max_occurs"] < 1):
                raise ValueError("max_occurs deve ser null ou inteiro positivo")
            if "min_occurs_on_publish" in field and (type(field["min_occurs_on_publish"]) is not int or field["min_occurs_on_publish"] < 0):
                raise ValueError("min_occurs_on_publish deve ser inteiro não negativo")

    field_tree(definition["fields"])
    Profile.model_validate(definition)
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
        if definition.get("status") != "draft" and (profile.recommended_version is None or version_key(version) > version_key(profile.recommended_version)):
            profile.recommended_version = version
        return
    session.add(CatalogingProfileVersion(profile_id=profile_id, version=version, definition=definition))
    session.flush()
    if definition.get("status") != "draft" and (profile.recommended_version is None or version_key(version) > version_key(profile.recommended_version)):
        profile.recommended_version = version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", help="Arquivo/diretório de profiles ou raiz cataloging_profiles")
    parser.add_argument("--entity-type", choices=[entity.value for entity in EntityType])
    parser.add_argument("--all", action="store_true", help="Importa profiles de todas as entidades suportadas")
    args = parser.parse_args()
    try:
        if args.all and (args.entity_type or args.path):
            raise ValueError("--all não pode ser combinado com path ou --entity-type")
        if args.path is None:
            if not args.all and not args.entity_type:
                parser.error("informe path, --entity-type ou --all")
            entities = list(EntityType) if args.all else [EntityType(args.entity_type)]
            files = sorted(path for entity in entities
                           for path in (CATALOGING_ROOT / entity.value / "profiles").glob("*/*.json"))
        elif args.path.is_file():
            files = [args.path]
        elif args.path.is_dir():
            base = args.path.resolve()
            if base == CATALOGING_ROOT.resolve():
                entities = [EntityType(args.entity_type)] if args.entity_type else list(EntityType)
                files = sorted(path for entity in entities
                               for path in (base / entity.value / "profiles").glob("*/*.json"))
            elif base.name in {entity.value for entity in EntityType} and (base / "profiles").exists():
                if args.entity_type and base.name != args.entity_type:
                    raise ValueError("entity_type não corresponde ao diretório informado")
                files = sorted((base / "profiles").glob("*/*.json"))
            elif base.name == "profiles":
                files = sorted(base.glob("*/*.json"))
            else:
                files = sorted(base.glob("*.json"))
        else:
            raise ValueError("Caminho informado não existe")
        if args.entity_type:
            for file in files:
                value = json.loads(file.read_text(encoding="utf-8"))
                if not isinstance(value, dict) or value.get("entity_type") != args.entity_type:
                    raise ValueError(f"{file}: entity_type não corresponde a {args.entity_type}")
        if not files:
            raise ValueError("Nenhuma definição JSON encontrada")
        with SessionLocal.begin() as session:
            for file in files:
                try:
                    definition = json.loads(file.read_text(encoding="utf-8"))
                    if (not isinstance(definition, dict) or file.suffix != ".json" or
                            file.stem != definition.get("version") or file.parent.name != definition.get("id")):
                        raise ValueError("id e version devem corresponder ao diretório e nome do arquivo")
                    import_profile(session, definition)
                except (ValueError, OSError) as exc:
                    raise ValueError(f"{file}: {exc}") from exc
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Erro ao importar perfil: {exc}\n")
    print(f"{len(files)} definição(ões) de perfil importada(s).")


if __name__ == "__main__":
    main()
