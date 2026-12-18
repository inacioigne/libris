"""Protocolo HTTP de criação de autoridades do tipo agente."""
import logging
import re
from urllib.parse import urlsplit
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from api.cataloging.authorities import service
from api.cataloging.authorities.creation import ProfileResolutionError, build_agent_command, build_agent_update_command, resolve_agent_profile
from api.cataloging.authorities.exceptions import AuthorityError, AuthorityIdentifierConflictError, AuthorityInactiveError, AuthorityIntegrityError, AuthorityNotFoundError, AuthorityRevisionConflictError, AuthorityValidationError
from api.cataloging.authorities.schemas import (
    AgentCreateRequest, AgentCreated, AgentDetail, AgentErrorResponse, AgentMatchRequest, AgentMatchResult,
    AgentUpdateRequest,
    AgentReferenceResponse, AgentResolveRequest, AgentResolveResponse, AgentSearchResult,
)
from api.cataloging.authorities.serialization import agent_detail
from api.cataloging.authorities.search import search_agents
from api.cataloging.authorities.matching import find_agent_matches
from api.cataloging.schema.document_validation import validate_document
from api.database import get_session
from api.users.dependencies import get_current_user
from api.users.models import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/authorities/agents", tags=["authorities"])


@router.post("/matches", response_model=AgentMatchResult, summary="Identificar possíveis correspondências de agentes",
    description="Pesquisa consultiva por identificadores globais e nomes/variantes exatos; nomes aproximados usam pg_trgm (limiar 0.75) quando disponível. Conflitos são bloqueantes apenas nas operações efetivas de escrita; nomes homônimos não bloqueiam.",
    responses={401: {"description": "Credencial ausente ou inválida"}, 403: {"description": "Acesso negado"}, 422: {"description": "Documento parcial inválido ou sem critério utilizável"}, 500: {"description": "Falha interna"}, 503: {"description": "Autenticação indisponível"}})
def match_agents_endpoint(data: AgentMatchRequest, session: Session = Depends(get_session), current_user: User = Depends(get_current_user)) -> AgentMatchResult:
    del current_user
    try:
        _profile, definition = resolve_agent_profile(session, data.profile_id, data.profile_version)
        issues = [i for i in validate_document(definition, data.data) if i.code != "required"]
        if issues:
            raise AuthorityValidationError(issues)
        doc = data.data
        usable = bool(isinstance(doc.get("preferred_label"), str) and doc["preferred_label"].strip())
        usable = usable or any(isinstance(x, dict) and isinstance(x.get("label"), str) and x["label"].strip() for x in doc.get("labels", []))
        usable = usable or any(isinstance(x, dict) and isinstance(x.get("scheme"), str) and x["scheme"].strip() and isinstance(x.get("value"), str) and x["value"].strip() for x in doc.get("identifiers", []))
        if not usable:
            raise AuthorityValidationError([])
        return find_agent_matches(session, class_uri=definition["class_uri"], document=doc, exclude_id=data.exclude_id, limit=data.limit)
    except ProfileResolutionError as error:
        raise HTTPException(status_code=422, detail={"code": error.code, "message": "Profile ou versão incompatível.", "issues": [{"code": error.code, "field": error.field, "message": "Profile ou versão incompatível."}]}) from None
    except AuthorityValidationError as error:
        issues = [{"code": i.code, "field": _http_pointer(i.field), "message": i.message} for i in error.issues]
        if not issues:
            issues = [{"code": "match_criteria_required", "field": "/data", "message": "Informe ao menos um nome, forma variante ou identificador utilizável."}]
        raise HTTPException(status_code=422, detail={"code": error.code, "message": error.message, "issues": issues}) from None


def _parse_if_match(value: str | None) -> int:
    if value is None:
        raise HTTPException(status_code=428, detail={"code": "if_match_required", "message": "O header If-Match é obrigatório."})
    if value.startswith("W/"):
        raise HTTPException(status_code=412, detail={"code": "authority_revision_conflict", "message": "A revisão do agente foi alterada. Recarregue o registro."})
    if value == "*" or "," in value:
        raise HTTPException(status_code=400, detail={"code": "invalid_if_match", "message": "Informe uma única revisão forte entre aspas."})
    if not re.fullmatch(r'"[1-9][0-9]{0,18}"', value):
        raise HTTPException(status_code=400, detail={"code": "invalid_if_match", "message": "If-Match deve conter uma revisão numérica positiva entre aspas."})
    try:
        number = int(value[1:-1])
    except ValueError:
        number = 0
    if number > 2**63 - 1:
        raise HTTPException(status_code=400, detail={"code": "invalid_if_match", "message": "Revisão inválida."})
    return number


@router.post(
    "/resolve", response_model=AgentResolveResponse,
    summary="Resolver referências de agentes em lote",
    description=("Operação exclusivamente de leitura. Aceita até 100 UUIDs locais, elimina duplicatas mantendo "
                 "a primeira ocorrência e preserva essa ordem em items e missing_ids. Agentes inativos também "
                 "são resolvidos; UUIDs inexistentes ou de outra classe ficam em missing_ids. Divida lotes maiores."),
    responses={200: {"description": "Referências resolvidas e UUIDs ausentes", "content": {"application/json": {"examples": {
                   "partial": {"summary": "Resolução parcial", "value": {"items": [{"id": "550e8400-e29b-41d4-a716-446655440000", "preferred_label": "Silva, Maria da", "class_uri": "http://id.loc.gov/ontologies/bibframe/Person", "status": "active"}], "missing_ids": ["550e8400-e29b-41d4-a716-446655440001"]}},
                   "empty": {"summary": "Lista vazia", "value": {"items": [], "missing_ids": []}}
               }}}},
               401: {"description": "Credencial ausente, inválida ou expirada"},
               403: {"description": "Acesso negado"}, 422: {"description": "Request inválido ou com mais de 100 UUIDs"},
               500: {"description": "Falha interna inesperada"},
               503: {"description": "Serviço de autenticação indisponível"}},
)
def resolve_agents_endpoint(
    data: AgentResolveRequest,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AgentResolveResponse:
    del current_user
    unique_ids = list(dict.fromkeys(data.ids))
    if not unique_ids:
        return AgentResolveResponse(items=[], missing_ids=[])
    try:
        resolved = service.resolve_agents(session, unique_ids, include_inactive=True)
        return AgentResolveResponse(
            items=[
                AgentReferenceResponse(
                    id=resolved[agent_id].id,
                    preferred_label=resolved[agent_id].preferred_label,
                    class_uri=resolved[agent_id].class_uri,
                    status=resolved[agent_id].status,
                )
                for agent_id in unique_ids if agent_id in resolved
            ],
            missing_ids=[agent_id for agent_id in unique_ids if agent_id not in resolved],
        )
    except Exception:
        logger.exception("Falha inesperada ao resolver agentes")
        raise HTTPException(status_code=500, detail={"code": "internal_error", "message": "Não foi possível resolver os agentes."}) from None


@router.get(
    "/{agent_id}", response_model=AgentDetail,
    summary="Consultar agente bibliográfico",
    description=("Retorna o documento catalográfico persistido, vínculo histórico com profile, status e coleções "
                 "explícitas. Agentes ativos e inativos são consultáveis; a resposta inclui ETag com a revisão atual. "
                 "Registros legados sem profile são retornados sem inferência."),
    responses={
        200: {"description": "Agente encontrado", "headers": {"ETag": {"schema": {"type": "string"}, "example": '"3"'}},
              "content": {"application/json": {"examples": {
                  "person": {"summary": "Pessoa", "value": {"id": "550e8400-e29b-41d4-a716-446655440000", "type": "agent", "class_uri": "http://id.loc.gov/ontologies/bibframe/Person", "profile_id": "agent-person", "profile_version": "1.0.0", "status": "active", "current_revision": 3, "data": {"preferred_label": "Silva, Maria da", "sort_label": "Silva, Maria", "content": {"given_name": "Maria"}, "labels": [{"label": "Maria da Silva", "label_type": "variant", "language": "pt-BR"}], "identifiers": []}, "created_at": "2026-12-17T18:00:00Z", "updated_at": "2026-12-17T18:00:00Z"}},
                  "organization": {"summary": "Organização com sigla", "value": {"id": "550e8400-e29b-41d4-a716-446655440001", "type": "agent", "class_uri": "http://id.loc.gov/ontologies/bibframe/Organization", "profile_id": "agent-organization", "profile_version": "1.0.0", "status": "active", "current_revision": 1, "data": {"preferred_label": "Instituto Nacional de Pesquisas da Amazônia", "sort_label": None, "content": {}, "labels": [{"label": "INPA", "label_type": "abbreviated", "language": None}], "identifiers": []}, "created_at": "2026-12-17T18:00:00Z", "updated_at": "2026-12-17T18:00:00Z"}},
                  "legacy_inactive_minimal": {"summary": "Legado inativo sem profile", "value": {"id": "550e8400-e29b-41d4-a716-446655440002", "type": "agent", "class_uri": "http://id.loc.gov/ontologies/bibframe/Person", "profile_id": None, "profile_version": None, "status": "inactive", "current_revision": 1, "data": {"preferred_label": "Pessoa histórica", "sort_label": None, "content": {}, "labels": [], "identifiers": []}, "created_at": "2026-12-17T18:00:00Z", "updated_at": "2026-12-17T18:00:00Z"}}
              }}}},
        401: {"description": "Credencial ausente, inválida ou expirada"},
        403: {"description": "Acesso negado"},
        404: {"model": AgentErrorResponse, "description": "Agente inexistente ou autoridade de outro tipo"},
        422: {"description": "UUID inválido"}, 500: {"description": "Falha interna inesperada"},
        503: {"description": "Serviço de autenticação indisponível"},
    },
)
def get_agent_endpoint(
    agent_id: UUID,
    response: Response,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AgentDetail:
    del current_user
    try:
        authority = service.get_agent(session, agent_id, include_inactive=True)
        result = agent_detail(authority)
        response.headers["ETag"] = f'"{authority.current_revision}"'
        return result
    except AuthorityNotFoundError as error:
        raise HTTPException(status_code=404, detail={"code": error.code, "message": error.message}) from None
    except Exception:
        logger.exception("Falha inesperada ao consultar agente")
        raise HTTPException(status_code=500, detail={"code": "internal_error", "message": "Não foi possível consultar o agente."}) from None


@router.put("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT,
    summary="Atualizar integralmente um agente bibliográfico",
    description="Substitui todo o documento data. preferred_label, sort_label, content, labels e identifiers devem estar presentes; listas vazias limpam coleções. Exige If-Match forte copiado do GET. Após 204, consulte GET para receber o novo ETag.",
    responses={204: {"description": "Atualização confirmada; sem ETag porque a representação recebida é transformada"},
        400: {"description": "If-Match inválido"}, 401: {"description": "Não autenticado"}, 403: {"description": "Acesso negado"},
        404: {"model": AgentErrorResponse}, 409: {"model": AgentErrorResponse}, 412: {"model": AgentErrorResponse},
        422: {"description": "Envelope ou documento inválido"}, 428: {"description": "If-Match ausente"},
        500: {"description": "Falha interna"}, 503: {"description": "Autenticação indisponível"}})
def update_agent_endpoint(agent_id: UUID, data: AgentUpdateRequest, response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    session: Session = Depends(get_session), current_user: User = Depends(get_current_user)) -> Response:
    del response
    expected_revision = _parse_if_match(if_match)
    try:
        authority = service.get_agent(session, agent_id)
        agent = authority.agent
        if agent.profile_id is None or agent.profile_version is None:
            raise HTTPException(status_code=409, detail={"code": "agent_profile_binding_required", "message": "O agente precisa de um perfil vinculado antes da edição."})
        if (data.profile_id, data.profile_version) != (agent.profile_id, agent.profile_version):
            raise HTTPException(status_code=409, detail={"code": "agent_profile_mismatch", "message": "O perfil informado não corresponde ao registro."})
        _profile, definition = resolve_agent_profile(session, agent.profile_id, agent.profile_version)
        if definition["class_uri"] != agent.class_uri:
            raise RuntimeError("Persisted agent profile binding is inconsistent")
        command = build_agent_update_command(definition, data.data)
        service.update_agent(session=session, agent_id=agent_id, data=command, user_id=current_user.id, expected_revision=expected_revision)
        session.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except HTTPException:
        session.rollback()
        raise
    except ProfileResolutionError as error:
        session.rollback()
        raise HTTPException(status_code=500, detail={"code": "invalid_persisted_profile", "message": "A definição vinculada ao agente está inválida."}) from None
    except AuthorityNotFoundError as error:
        session.rollback()
        raise HTTPException(status_code=404, detail={"code": error.code, "message": error.message}) from None
    except AuthorityInactiveError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail={"code": error.code, "message": error.message}) from None
    except AuthorityRevisionConflictError:
        session.rollback()
        raise HTTPException(status_code=412, detail={"code": "authority_revision_conflict", "message": "O registro foi alterado por outro usuário. Recarregue o agente antes de salvar novamente."}) from None
    except AuthorityIdentifierConflictError:
        session.rollback()
        raise HTTPException(status_code=409, detail={"code": "identifier_already_in_use", "message": "Identificador já associado a outra autoridade."}) from None
    except AuthorityValidationError as error:
        session.rollback()
        issues = [{"code": i.code, "field": _http_pointer(i.field), "message": i.message} for i in error.issues]
        raise HTTPException(status_code=422, detail={"code": error.code, "message": error.message, "issues": issues}) from None
    except AuthorityIntegrityError:
        session.rollback()
        logger.exception("Falha de integridade na atualização de agente")
        raise HTTPException(status_code=500, detail={"code": "internal_error", "message": "Não foi possível atualizar o agente."}) from None
    except Exception:
        session.rollback()
        logger.exception("Falha inesperada na atualização de agente")
        raise HTTPException(status_code=500, detail={"code": "internal_error", "message": "Não foi possível atualizar o agente."}) from None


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
