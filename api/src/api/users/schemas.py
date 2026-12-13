from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict


class UserMe(BaseModel):
    """Perfil local e username da identidade autenticada."""

    model_config = ConfigDict(from_attributes=True, json_schema_extra={"examples": [{
        "id": "a44d2cc7-e875-4fda-9902-b41f36735ad4", "display_name": "Ana Silva",
        "username": "ana", "email": "ana@example.org", "picture_url": None,
        "status": "active", "created_at": "2026-12-12T12:00:00Z",
        "updated_at": "2026-12-12T12:00:00Z", "last_login_at": None,
    }]})

    id: UUID
    display_name: str
    username: str | None
    email: str | None
    picture_url: str | None
    status: Literal["active", "inactive", "blocked"]
    created_at: AwareDatetime
    updated_at: AwareDatetime
    last_login_at: AwareDatetime | None


class UserSummary(BaseModel):
    """Dados cadastrais mínimos para atribuição em respostas administrativas."""

    model_config = ConfigDict(from_attributes=True, json_schema_extra={"examples": [{
        "id": "00000000-0000-0000-0000-000000000001",
        "display_name": "Ana Silva",
        "picture_url": None,
    }]})

    id: UUID
    display_name: str
    picture_url: str | None
