"""Protocolo HTTP de criação de autoridades do tipo agente."""
import logging
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from api.cataloging.authorities import service
from api.cataloging.authorities.creation import ProfileResolutionError, build_agent_command, resolve_agent_profile
from api.cataloging.authorities.exceptions import AuthorityIdentifierConflictError, AuthorityIntegrityError, AuthorityValidationError
from api.cataloging.authorities.schemas import AgentCreateRequest, AgentCreated, AgentErrorResponse, AgentSearchResult
from api.cataloging.authorities.search import search_agents
from api.database import get_session
from api.users.dependencies import get_current_user
from api.users.models import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/authorities/agents", tags=["authorities"])


@router.get("", response_model=AgentSearchResult, summary="Pesquisar agentes bibliográficos",
    description=("Pesquisa autoridades compartilhadas para autocomplete e administração. Busca nomes autorizados e "
      "formas variantes sem diferenciar acentos/caixa; todos os termos devem ocorrer no mesmo nome. Identificadores "
      "são exatos. Filtros são combinados com AND. Relevância: identificador, nome autorizado exato, variante exata, "
      "prefixos, depois trecho/termos. matched_label contém o nome original correspondente; matched_identifier "
      "contém scheme e value originais. Requer Bearer autenticado."),
    responses={401: {"description": "Credencial ausente, inválida ou expirada"},
      403: {"description": "Usuário sem acesso"}, 422: {"description": "Parâmetros inválidos"},
      500: {"description": "Falha interna inesperada"},
      503: {"description": "Serviço de autenticação indisponível"}})
def search_agents_endpoint(
    q: str | None = Query(None, max_length=300, description="Nome, forma variante, sigla ou identificador"),
    class_uri: str | None = Query(None, description="URI exata da classe BIBFRAME"),
    profile_id: str | None = Query(None, description="ID exato do profile"),
    scheme: str | None = Query(None, description="Esquema para busca exata de identificador"),
    identifier: str | None = Query(None, description="Valor exato de identificador; exige scheme"),
    status_filter: str = Query("active", alias="status", pattern="^(active|inactive|all)$"),
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
    session: Session = Depends(get_session), current_user: User = Depends(get_current_user),
) -> AgentSearchResult:
    del current_user  # autoridades são compartilhadas, não filtradas por catalogador
    if q is not None:
        q = " ".join(q.split())
        if not q:
            raise HTTPException(status_code=422, detail="q não pode conter apenas espaços")
    if (scheme is None) != (identifier is None):
        raise HTTPException(status_code=422, detail="scheme e identifier devem ser informados juntos")
    if scheme is not None:
        scheme = scheme.strip().casefold()
        if not scheme or not identifier or not identifier.strip():
            raise HTTPException(status_code=422, detail="scheme e identifier devem ser não vazios")
    if class_uri is not None:
        try:
            parts = urlsplit(class_uri.strip())
            valid_uri = bool(parts.scheme and (parts.netloc or parts.scheme.lower() in {"urn", "mailto"}))
        except ValueError:
            valid_uri = False
        if not valid_uri:
            raise HTTPException(status_code=422, detail="class_uri deve ser uma URI absoluta válida")
        class_uri = class_uri.strip()
    if profile_id is not None:
        profile_id = profile_id.strip()
        if not profile_id:
            raise HTTPException(status_code=422, detail="profile_id não pode ser vazio")
    return search_agents(session, q=q, class_uri=class_uri, profile_id=profile_id,
        status=status_filter, scheme=scheme, identifier=identifier, limit=limit, offset=offset)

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
