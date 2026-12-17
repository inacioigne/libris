"""Protocolo HTTP de criação de autoridades do tipo agente."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from api.cataloging.authorities import service
from api.cataloging.authorities.creation import ProfileResolutionError, build_agent_command, resolve_agent_profile
from api.cataloging.authorities.exceptions import AuthorityIdentifierConflictError, AuthorityIntegrityError, AuthorityValidationError
from api.cataloging.authorities.schemas import AgentCreateRequest, AgentCreated, AgentErrorResponse
from api.database import get_session
from api.users.dependencies import get_current_user
from api.users.models import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/authorities/agents", tags=["authorities"])

RESPONSES = {
    401: {"description": "Credencial ausente, inválida ou expirada", "headers": {"WWW-Authenticate": {"schema": {"type": "string"}, "example": "Bearer"}}},
    403: {"description": "Acesso negado"},
    409: {"model": AgentErrorResponse, "description": "Identificador global já utilizado", "content": {"application/json": {"example": {"detail": {"code": "identifier_already_in_use", "message": "Identificador já associado a outra autoridade."}}}}},
    422: {"description": "Envelope inválido (validação padrão FastAPI), profile incompatível ou documento inválido", "content": {"application/json": {"schema": {"oneOf": [{"$ref": "#/components/schemas/AgentErrorResponse"}, {"$ref": "#/components/schemas/HTTPValidationError"}]}, "examples": {
        "fieldError": {"summary": "Erro de validação por campo", "value": {"detail": {"code": "authority_validation_error", "message": "Dados do agente inválidos.", "issues": [{"code": "required", "field": "/data/preferred_label", "message": "Campo obrigatório."}]}}},
        "profileMismatch": {"summary": "Profile incompatível", "value": {"detail": {"code": "invalid_profile_entity_type", "message": "Profile ou versão indisponível ou incompatível.", "issues": [{"code": "invalid_profile_entity_type", "field": "/profile_id", "message": "Profile ou versão indisponível ou incompatível."}]}}},
        "invalidEnvelope": {"summary": "Envelope inválido", "value": {"detail": [{"type": "missing", "loc": ["body", "profile_version"], "msg": "Field required"}]}}
    }}}},
    503: {"description": "Serviço de autenticação indisponível"},
}


def _http_pointer(field: str) -> str:
    if field == "/" or not field:
        return "/data"
    return field if field == "/data" or field.startswith("/data/") else "/data" + field


@router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=AgentCreated,
    responses=RESPONSES,
    summary="Criar agente bibliográfico",
    description=("Cria pessoa ou organização usando a versão exata de um profile publicado e previamente importado. "
                 "profile_id identifica o profile, profile_version fixa a versão e data contém o documento dinâmico. "
                 "class_uri é determinado pelo servidor. O mesmo endpoint atende cadastros rápidos e completos; "
                 "templates são apenas apresentação e não são necessários para a API."),
)
def create_agent_endpoint(
    data: AgentCreateRequest, response: Response,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AgentCreated:
    try:
        _profile, definition = resolve_agent_profile(session, data.profile_id, data.profile_version)
        command = build_agent_command(definition, data.data)
        authority = service.create_agent(session=session, data=command, user_id=current_user.id)
        authority.agent.profile_id = data.profile_id
        authority.agent.profile_version = data.profile_version
        session.flush()
        result = AgentCreated(id=authority.id, preferred_label=authority.preferred_label,
                              class_uri=authority.agent.class_uri, status=authority.status,
                              current_revision=authority.current_revision)
        location = f"/authorities/agents/{authority.id}"
        etag = f'"{authority.current_revision}"'
        session.commit()
        response.headers["Location"] = location
        response.headers["ETag"] = etag
        return result
    except ProfileResolutionError as error:
        session.rollback()
        raise HTTPException(status_code=422, detail={"code": error.code, "message": "Profile ou versão indisponível ou incompatível.", "issues": [{"code": error.code, "field": error.field, "message": "Profile ou versão indisponível ou incompatível."}]}) from None
    except AuthorityIdentifierConflictError:
        session.rollback()
        raise HTTPException(status_code=409, detail={"code": "identifier_already_in_use", "message": "Identificador já associado a outra autoridade."}) from None
    except AuthorityValidationError as error:
        session.rollback()
        issues = [{"code": issue.code, "field": _http_pointer(issue.field), "message": issue.message} for issue in error.issues]
        raise HTTPException(status_code=422, detail={"code": error.code, "message": "Dados do agente inválidos.", "issues": issues}) from None
    except AuthorityIntegrityError:
        session.rollback()
        logger.exception("Falha de integridade na criação de agente")
        raise HTTPException(status_code=500, detail={"code": "internal_error", "message": "Não foi possível criar o agente."}) from None
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception("Falha inesperada na criação de agente")
        raise HTTPException(status_code=500, detail={"code": "internal_error", "message": "Não foi possível criar o agente."}) from None
