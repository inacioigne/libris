from typing import Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

class ProfileBinding(BaseModel):
    model_config = ConfigDict(extra='forbid')
    entity_key: Literal['$']
    profile_id: str = Field(min_length=1)
    profile_version: str = Field(min_length=1)

class WorkspaceCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    content: dict[str, Any]
    profiles: list[ProfileBinding] = Field(min_length=1, max_length=1)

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


class PublicationRecord(BaseModel):
    entity_key: str
    entity_type: str
    id: UUID

class WorkspacePublication(BaseModel):
    model_config = ConfigDict(json_schema_extra={'examples': [{
        'workspace_id': '00000000-0000-0000-0000-000000000001', 'revision': 2,
        'state': 'published', 'records': [{'entity_key': '$', 'entity_type': 'work',
        'id': '00000000-0000-0000-0000-000000000002'}]}]})
    workspace_id: UUID
    revision: int
    state: Literal['published'] = 'published'
    records: list[PublicationRecord]

class PublicationValidationError(BaseModel):
    detail: WorkspaceValidation
