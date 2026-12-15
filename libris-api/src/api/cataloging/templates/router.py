import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse


router = APIRouter(prefix="/cataloging-templates", tags=["cataloging templates"])

TEMPLATES_DIR = Path(__file__).resolve().parents[4] / "templates" / "work"


@router.get("", response_model=list[str])
def list_templates() -> list[str]:
    """List all available cataloging templates."""
    return ["Monograph", "Serial", "AudioVisual", "Map", "Music", "MixedMaterial", "Software", "ThesisDissertation"]

@router.get(
    "/{template_name}", 
    response_model=dict[str, str], 
    responses={404: {"description": "Template not found"}})
def get_template(template_name: str) -> dict[str, str]:
    """Get the definition of a cataloging template by name."""
    file_path = TEMPLATES_DIR / f"{template_name.lower()}.json"
    
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Template not found")
    
    try:
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        return JSONResponse(
            content=data,
            status_code=200
        )

    except FileNotFoundError:
        return JSONResponse(
            content={"detail": "Template comrrompido"},
            status_code=404
        )