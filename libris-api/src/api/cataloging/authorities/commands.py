"""Comandos internos para manutenção de agentes bibliográficos."""
from dataclasses import dataclass, field
from copy import deepcopy
from typing import Any


@dataclass(frozen=True, slots=True)
class AuthorityLabelInput:
    label: str
    label_type: str = "variant"
    language: str | None = None


@dataclass(frozen=True, slots=True)
class AuthorityIdentifierInput:
    scheme: str
    value: str
    uri: str | None = None


@dataclass(frozen=True, slots=True)
class CreateAgentCommand:
    preferred_label: str
    class_uri: str
    sort_label: str | None = None
    content: dict[str, Any] = field(default_factory=dict)
    labels: tuple[AuthorityLabelInput, ...] = ()
    identifiers: tuple[AuthorityIdentifierInput, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "content", deepcopy(self.content))
        object.__setattr__(self, "labels", tuple(self.labels))
        object.__setattr__(self, "identifiers", tuple(self.identifiers))


@dataclass(frozen=True, slots=True)
class UpdateAgentCommand:
    preferred_label: str
    class_uri: str
    sort_label: str | None
    content: dict[str, Any]
    labels: tuple[AuthorityLabelInput, ...]
    identifiers: tuple[AuthorityIdentifierInput, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "content", deepcopy(self.content))
        object.__setattr__(self, "labels", tuple(self.labels))
        object.__setattr__(self, "identifiers", tuple(self.identifiers))
