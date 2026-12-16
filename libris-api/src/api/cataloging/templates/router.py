from os import environ, listdir
from pathlib import Path

from api.cataloging.templates.schemas import Template
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel


router = APIRouter(prefix="/cataloging-templates", tags=["cataloging templates"])
TEMPLATES_DIR = Path(environ.get("LIBRIS_TEMPLATES_DIR", Path(__file__).resolve().parents[4] / "cataloging_profiles" / "work" / "templates"))
# TEMPLATES_DIR = Path('libris-api/cataloging_profiles/work/templates')

@router.get("", response_model=list[str])
def list_templates() -> list[str]:
    print(f"[DEBUG LIST] {TEMPLATES_DIR}")
    return sorted(path.stem for path in TEMPLATES_DIR.glob("*.json") if path.is_file())


@router.get("/{template_name}", responses={404: {"description": "Template não encontrado"}})
def get_template(template_name: str) -> Template:
    template_id = template_name.lower()
    
    if template_id not in list_templates():
        print(f"[DEBUG] {template_id}")
        raise HTTPException(status_code=404, detail="template_not_found")
    try:
        definition = (TEMPLATES_DIR / f"{template_id}.json").read_text(encoding="utf-8")
        
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="template_not_found")
    return Template.model_validate_json(definition)
