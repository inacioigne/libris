from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.auth import Identity, authenticated_identity
from api.database import get_session
from api.users.dependencies import get_current_user
from api.users.models import User, UserIdentity
from api.users.schemas import UserMe

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/me", response_model=UserMe, summary="Consultar o perfil do usuário autenticado",
    responses={
        401: {"description": "Credencial Bearer ausente, inválida ou expirada"},
        403: {"description": "Acesso negado"},
        503: {"description": "Serviço de autenticação indisponível"},
    },
)
def read_current_user(
    response: Response,
    current_user: User = Depends(get_current_user),
    identity: Identity = Depends(authenticated_identity),
    session: Session = Depends(get_session),
) -> UserMe:
    """O token Bearer validado determina a identidade. O usuário é provisionado
    automaticamente quando necessário. Somente contas locais ativas têm acesso;
    o identificador retornado é o UUID interno do Libris.
    """
    username = session.scalar(select(UserIdentity.username).where(
        UserIdentity.user_id == current_user.id,
        UserIdentity.issuer == identity.issuer,
        UserIdentity.subject == identity.subject,
    ))
    response.headers["Cache-Control"] = "private, no-store"
    return UserMe(
        id=current_user.id, display_name=current_user.display_name, username=username,
        email=current_user.email, picture_url=current_user.picture_url, status=current_user.status,
        created_at=current_user.created_at, updated_at=current_user.updated_at,
        last_login_at=current_user.last_login_at,
    )
