from typing import Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel

class WorkspaceCreated(BaseModel):
    id: UUID

class WorkspaceSummary(BaseModel):
    id: UUID
    state: str
    revision: int
    created_at: datetime
    updated_at: datetime

class WorkspaceList(BaseModel):
    items: list[WorkspaceSummary]
    total: int
    limit: int
    offset: int

class WorkspaceContent(BaseModel):
    id: UUID
    revision: int
    content: dict[str, Any]
    profiles: list[dict[str, str]]

class ValidationIssue(BaseModel):
    code: str
    message: str
    field: str

class ValidationProfile(BaseModel):
    entity_key: str
    profile_id: str
    profile_version: str

class WorkspaceValidation(BaseModel):
    workspace_id: UUID
    revision: int
    profiles: list[ValidationProfile]
    valid: bool
    errors: list[ValidationIssue]
    warnings: list[ValidationIssue]
