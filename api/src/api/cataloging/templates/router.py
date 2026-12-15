from fastapi import APIRouter


router = APIRouter(prefix="/cataloging-templates", tags=["cataloging templates"])

@router.get("", response_model=list[str])
def list_templates() -> list[str]:
    """List all available cataloging templates."""
    return ["Monograph", "Serial", "AudioVisual", "Map", "Music", "MixedMaterial", "Software", "ThesisDissertation"]