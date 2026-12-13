"""Resolução e provisionamento JIT de identidades já autenticadas."""

from dataclasses import replace
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, contains_eager

from api.auth import Identity, normalize_email, normalize_picture_url, normalize_text
from api.users.models import User, UserIdentity


class ProvisioningConflictError(RuntimeError):
    """A identidade vencedora não está visível; o chamador pode repetir a transação."""


def _find_identity(session: Session, identity: Identity) -> tuple[UserIdentity, bool] | None:
    other = aliased(UserIdentity)
    has_other_identity = select(other.id).where(
        other.user_id == UserIdentity.user_id,
        other.id != UserIdentity.id,
    ).exists()
    # Serializa sincronizações das identidades vinculadas ao mesmo usuário.
    query = (
        select(UserIdentity, has_other_identity)
        .join(UserIdentity.user)
        .options(contains_eager(UserIdentity.user))
        .where(UserIdentity.issuer == identity.issuer, UserIdentity.subject == identity.subject)
        .with_for_update(of=(User, UserIdentity), key_share=True)
        .execution_options(populate_existing=True)
    )
    row = session.execute(query).one_or_none()
    return (row[0], row[1]) if row is not None else None


def _synchronize(session: Session, external: UserIdentity, identity: Identity, shared: bool) -> None:
    user = external.user
    if user.status != "active":
        return

    changed = False
    for field in ("display_name", "email", "picture_url"):
        current = getattr(user, field)
        incoming = getattr(identity, field)
        if incoming is not None and incoming != current and (not shared or current is None):
            setattr(user, field, incoming)
            changed = True

    if identity.username is not None and identity.username != external.username:
        external.username = identity.username
        changed = True

    if changed:
        external.last_synced_at = datetime.now(UTC)
        session.flush()


def resolve_or_provision_user(session: Session, identity: Identity) -> User:
    """Resolve uma identidade autenticada; commit e rollback cabem ao chamador."""
    if not normalize_text(identity.issuer) or not normalize_text(identity.subject):
        raise ValueError("Issuer e subject devem ser strings não vazias")
    identity = replace(
        identity,
        username=normalize_text(identity.username, 255),
        display_name=normalize_text(identity.display_name, 255),
        email=normalize_email(identity.email),
        picture_url=normalize_picture_url(identity.picture_url),
    )

    # O flush incondicional anterior ao SAVEPOINT pertence à transação do
    # chamador. Não confunda um erro ali com a disputa pela nova identidade.
    session.flush()
    existing = _find_identity(session, identity)
    if existing is not None:
        external, shared = existing
        _synchronize(session, external, identity, shared)
        return external.user

    try:
        with session.begin_nested():
            user = User(
                display_name=identity.display_name or identity.username or "Usuário Libris",
                email=identity.email,
                picture_url=identity.picture_url,
            )
            session.add(UserIdentity(
                user=user,
                issuer=identity.issuer,
                subject=identity.subject,
                username=identity.username,
                last_synced_at=datetime.now(UTC),
            ))
            session.flush()
    except IntegrityError as error:
        driver_error = error.orig
        if (
            getattr(driver_error, "sqlstate", None) != "23505"
            or getattr(getattr(driver_error, "diag", None), "constraint_name", None)
            != "uq_user_identities_issuer_subject"
        ):
            raise
        # Em READ COMMITTED a nova consulta enxerga o commit vencedor.
        existing = _find_identity(session, identity)
        if existing is None:
            raise ProvisioningConflictError("Identidade vencedora não visível na transação") from error
        return existing[0].user

    return user
