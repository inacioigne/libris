from typing import Any
from uuid import UUID
from pydantic import BaseModel

class WorkspaceCreated(BaseModel):
    id: UUID

class WorkspaceContent(BaseModel):
    id: UUID
    revision: int
    content: dict[str, Any]
    profiles: list[dict[str, str]]
