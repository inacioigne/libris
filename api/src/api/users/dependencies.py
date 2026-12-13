"""Controle de acesso por conta local para identidades autenticadas."""

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from api.auth import Identity, authenticated_identity
from api.database import get_session
from api.users.models import User
from api.users import service


def get_current_user(
    identity: Identity = Depends(authenticated_identity),
    session: Session = Depends(get_session),
) -> User:
    try:
        user = service.resolve_or_provision_user(session, identity)
        if user.status != "active":
            raise HTTPException(status_code=403, detail="Acesso negado")
        session.commit()
    except Exception:
        session.rollback()
        raise
    return user
