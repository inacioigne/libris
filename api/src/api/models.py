"""Modelos de catalogação para PostgreSQL."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Integer, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class CatalogingProfile(Base):
    __tablename__ = "cataloging_profiles"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)
    __table_args__ = (
        CheckConstraint("entity_type IN ('work', 'instance', 'item')", name="ck_profile_entity_type"),
    )


class CatalogingProfileVersion(Base):
    __tablename__ = "cataloging_profile_versions"

    profile_id: Mapped[str] = mapped_column(ForeignKey("cataloging_profiles.id"), primary_key=True)
    version: Mapped[str] = mapped_column(String, primary_key=True)
    definition: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class Draft(Base):
    __tablename__ = "drafts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    # Identificadores de usuários são opacos até a definição da autenticação.
    owner_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    state: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'open'"))
    current_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    __table_args__ = (
        CheckConstraint("state IN ('open', 'published')", name="ck_draft_state"),
        CheckConstraint("current_revision > 0", name="ck_draft_current_revision"),
        ForeignKeyConstraint(
            ["id", "current_revision"], ["draft_revisions.draft_id", "draft_revisions.revision_no"],
            name="fk_draft_current_revision", deferrable=True, initially="DEFERRED", use_alter=True,
        ),
    )


class DraftRevision(Base):
    __tablename__ = "draft_revisions"

    draft_id: Mapped[UUID] = mapped_column(ForeignKey("drafts.id"), primary_key=True)
    revision_no: Mapped[int] = mapped_column(Integer, primary_key=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    author_id: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (CheckConstraint("revision_no > 0", name="ck_draft_revision_no"),)


class DraftRevisionProfile(Base):
    __tablename__ = "draft_revision_profiles"

    draft_id: Mapped[UUID] = mapped_column(primary_key=True)
    revision_no: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Identificador da entidade dentro do conteúdo, definido pelo contrato futuro.
    entity_key: Mapped[str] = mapped_column(String, primary_key=True)
    profile_id: Mapped[str] = mapped_column(String, nullable=False)
    profile_version: Mapped[str] = mapped_column(String, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(["draft_id", "revision_no"], ["draft_revisions.draft_id", "draft_revisions.revision_no"]),
        ForeignKeyConstraint(["profile_id", "profile_version"], ["cataloging_profile_versions.profile_id", "cataloging_profile_versions.version"]),
    )


from sqlalchemy import event


@event.listens_for(CatalogingProfileVersion, "before_update")
@event.listens_for(CatalogingProfileVersion, "before_delete")
def _prevent_profile_version_changes(mapper: Any, connection: Any, target: CatalogingProfileVersion) -> None:
    raise ValueError("As versões de perfil são imutáveis")
