"""Erros estáveis do domínio de autoridades."""
from dataclasses import dataclass


class AuthorityError(Exception):
    code = "authority_error"

    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.message, self.details = message, details or {}


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    field: str
    message: str


class AuthorityValidationError(AuthorityError):
    code = "authority_validation_error"

    def __init__(self, issues: list[ValidationIssue]):
        self.issues = tuple(issues)
        super().__init__("Dados do agente inválidos.", details={"issues": self.issues})


class AuthorityNotFoundError(AuthorityError):
    code = "authority_not_found"


class AuthorityIdentifierConflictError(AuthorityError):
    code = "identifier_already_in_use"


class AuthorityRevisionConflictError(AuthorityError):
    code = "authority_revision_conflict"


class AuthorityInactiveError(AuthorityError):
    code = "authority_inactive"


class AuthorityIntegrityError(AuthorityError):
    code = "authority_integrity_error"
