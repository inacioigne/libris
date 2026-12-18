"""Contratos HTTP para criação de agentes."""
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from api.cataloging.schema.files import version_key


class AgentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [
        {"profile_id": "agent-person", "profile_version": "1.0.0", "data": {"preferred_label": "Silva, Maria da"}},
        {"profile_id": "agent-person", "profile_version": "1.0.0", "data": {"preferred_label": "Silva, Maria da", "sort_label": "Silva, Maria", "content": {"given_name": "Maria", "family_name": "Silva", "birth_date": "1839-06"}, "labels": [{"label": "Maria da Silva", "label_type": "variant", "language": "pt-BR"}], "identifiers": [{"scheme": "local", "value": "AGENT-0001"}]}},
        {"profile_id": "agent-organization", "profile_version": "1.0.0", "data": {"preferred_label": "Instituto Nacional de Pesquisas da Amazônia"}},
        {"profile_id": "agent-organization", "profile_version": "1.0.0", "data": {"preferred_label": "Instituto Nacional de Pesquisas da Amazônia", "labels": [{"label": "INPA", "label_type": "abbreviated"}]}}
    ]})
    profile_id: str = Field(min_length=1)
    profile_version: str = Field(min_length=1)
    data: dict[str, Any]

    @field_validator("profile_id", "profile_version")
    @classmethod
    def non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("deve ser texto não vazio")
        return value

    @field_validator("profile_version")
    @classmethod
    def valid_version(cls, value: str) -> str:
        try:
            version_key(value)
        except ValueError:
            raise ValueError("versão inválida")
        return value


class AgentUpdateRequest(AgentCreateRequest):
    """Envelope de substituição integral; ao contrário de criação não há defaults em data."""

    @field_validator("data")
    @classmethod
    def require_complete_envelope(cls, value: dict[str, Any]) -> dict[str, Any]:
        missing = {"preferred_label", "sort_label", "content", "labels", "identifiers"} - value.keys()
        if missing:
            raise ValueError("data deve informar preferred_label, sort_label, content, labels e identifiers")
        return value


class AgentMatchRequest(AgentCreateRequest):
    model_config = ConfigDict(extra="forbid")
    exclude_id: UUID | None = None
    limit: int = Field(default=10, ge=1, le=50)

class AgentLabelDetail(BaseModel):
    label: str
    label_type: str
    language: str | None


class AgentIdentifierDetail(BaseModel):
    scheme: str
    value: str
    uri: str | None


class AgentDocument(BaseModel):
    preferred_label: str
    sort_label: str | None
    content: dict[str, Any]
    labels: list[AgentLabelDetail]
    identifiers: list[AgentIdentifierDetail]


class AgentDetail(BaseModel):
    id: UUID
    type: Literal["agent"] = "agent"
    class_uri: str
    profile_id: str | None
    profile_version: str | None
    status: str
    current_revision: int
    data: AgentDocument
    created_at: datetime
    updated_at: datetime


class AgentResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[UUID] = Field(max_length=100)


class AgentReferenceResponse(BaseModel):
    id: UUID
    preferred_label: str
    class_uri: str
    status: str


class AgentResolveResponse(BaseModel):
    items: list[AgentReferenceResponse]
    missing_ids: list[UUID]


class AgentMatchedIdentifier(BaseModel):
    scheme: str
    value: str


class AgentSearchItem(BaseModel):
    id: UUID
    type: Literal["agent"] = "agent"
    preferred_label: str
    class_uri: str
    profile_id: str | None
    profile_version: str | None
    status: str
    current_revision: int
    matched_label: str | None
    match_type: Literal["preferred_label", "alternative_label", "identifier"] | None
    matched_identifier: AgentMatchedIdentifier | None


class AgentSearchResult(BaseModel):
    items: list[AgentSearchItem]
    total: int
    limit: int
    offset: int


class AgentMatchReason(BaseModel):
    code: str
    message: str


class AgentMatchItem(BaseModel):
    id: UUID
    preferred_label: str
    class_uri: str
    status: str
    level: Literal["conflict", "high", "possible"]
    blocking: bool
    reasons: list[AgentMatchReason]


class AgentMatchResult(BaseModel):
    items: list[AgentMatchItem]
    has_conflicts: bool
    has_matches: bool
    has_more: bool

class AgentCreated(BaseModel):
    id: UUID
    type: Literal["agent"] = "agent"
    preferred_label: str
    class_uri: str
    status: str
    current_revision: int


class ErrorIssue(BaseModel):
    code: str
    field: str
    message: str


class AgentError(BaseModel):
    code: str
    message: str
    issues: list[ErrorIssue] | None = None


class AgentErrorResponse(BaseModel):
    detail: AgentError
