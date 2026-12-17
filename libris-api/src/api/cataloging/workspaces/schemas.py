from typing import Any
from datetime import datetime
from uuid import UUID
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from typing import Literal
from api.users.schemas import UserSummary

class ProfileBinding(BaseModel):
    model_config = ConfigDict(extra='forbid')
    entity_key: Literal['$']
    profile_id: str = Field(min_length=1)
    profile_version: str = Field(min_length=1)

class WorkspaceCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    content: dict[str, Any]
    profiles: list[ProfileBinding] = Field(min_length=1, max_length=1)
    template_id: str | None = Field(default=None, min_length=1)
    template_version: str | None = Field(default=None, min_length=1)

class WorkspaceFromTemplate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    template_id: str = Field(min_length=1)

class WorkspaceCreated(BaseModel):
    id: UUID

class WorkspaceSummary(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "id": "00000000-0000-0000-0000-000000000010", "state": "open", "revision": 2, "valid": False,
        "title": "Dom Casmurro",
        "authors": ["00000000-0000-0000-0000-000000000030"],
        "created_at": "2026-12-12T12:00:00Z", "updated_at": "2026-12-13T12:00:00Z",
        "created_by": {"id": "00000000-0000-0000-0000-000000000001", "display_name": "Ana Silva", "picture_url": None},
        "owner": {"id": "00000000-0000-0000-0000-000000000002", "display_name": "Bruno Costa", "picture_url": "https://example.org/bruno.jpg"},
        "last_modified_by": {"id": "00000000-0000-0000-0000-000000000003", "display_name": "Caio Lima", "picture_url": None}
    }]})
    id: UUID
    state: str
    revision: int
    valid: bool
    title: str | None
    authors: list[str]
    created_at: datetime
    updated_at: datetime
    created_by: UserSummary
    owner: UserSummary
    last_modified_by: UserSummary
    template: dict[str, str] | None = None

class WorkspaceList(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "items": [{
            "id": "00000000-0000-0000-0000-000000000010", "state": "open", "revision": 1,
            "title": None,
            "authors": [],
            "created_at": "2026-12-12T12:00:00Z", "updated_at": "2026-12-12T12:00:00Z",
            "created_by": {"id": "00000000-0000-0000-0000-000000000001", "display_name": "Ana Silva", "picture_url": None},
            "owner": {"id": "00000000-0000-0000-0000-000000000001", "display_name": "Ana Silva", "picture_url": None},
            "last_modified_by": {"id": "00000000-0000-0000-0000-000000000001", "display_name": "Ana Silva", "picture_url": None},
        }], "total": 1, "limit": 20, "offset": 0,
    }]})
    items: list[WorkspaceSummary]
    total: int
    limit: int
    offset: int

class WorkspaceContent(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "id": "00000000-0000-0000-0000-000000000010", "state": "open", "revision": 2, "valid": False,
        "created_at": "2026-12-12T12:00:00Z", "updated_at": "2026-12-13T12:00:00Z",
        "created_by": {"id": "00000000-0000-0000-0000-000000000001", "display_name": "Ana Silva", "picture_url": None},
        "owner": {"id": "00000000-0000-0000-0000-000000000002", "display_name": "Bruno Costa", "picture_url": None},
        "last_modified_by": {"id": "00000000-0000-0000-0000-000000000003", "display_name": "Caio Lima", "picture_url": None},
        "content": {"title": {"main_title": "Dom Casmurro"}},
        "profiles": [{"entity_key": "$", "profile_id": "bibframe-work-default", "profile_version": "1.0.0"}],
        "publication_records": []
    }]})
    id: UUID
    state: str
    revision: int
    valid: bool
    created_at: datetime
    updated_at: datetime
    created_by: UserSummary
    owner: UserSummary
    last_modified_by: UserSummary
    content: dict[str, Any]
    profiles: list[dict[str, str]]
    template: dict[str, str] | None = None
    publication_records: list["PublicationRecord"]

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
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "entity_key": "$", "entity_type": "work", "id": "00000000-0000-0000-0000-000000000020",
        "published_by": {"id": "00000000-0000-0000-0000-000000000003", "display_name": "Caio Lima", "picture_url": None},
        "published_at": "2026-12-13T12:00:00Z"
    }, {"entity_key": "$", "entity_type": "work", "id": "00000000-0000-0000-0000-000000000021", "published_by": None, "published_at": None}]})
    entity_key: str
    entity_type: str
    id: UUID
    published_by: UserSummary | None
    published_at: AwareDatetime | None

class WorkspacePublication(BaseModel):
    model_config = ConfigDict(json_schema_extra={'examples': [{
        'workspace_id': '00000000-0000-0000-0000-000000000001', 'revision': 2,
        'state': 'published', 'records': [{'entity_key': '$', 'entity_type': 'work',
        'id': '00000000-0000-0000-0000-000000000002', 'published_by': {'id': '00000000-0000-0000-0000-000000000003', 'display_name': 'Ana Silva', 'picture_url': None}, 'published_at': '2026-12-13T12:00:00Z'}]}]})
    workspace_id: UUID
    revision: int
    state: Literal['published'] = 'published'
    records: list[PublicationRecord]

class PublicationValidationError(BaseModel):
    detail: WorkspaceValidation


WorkspaceContent.model_rebuild()
