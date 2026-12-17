"""Modelos de catalogação para PostgreSQL."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Integer, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.database import Base
from api.users.models import User


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_by_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_workspaces_created_by_id_users", ondelete="RESTRICT"), index=True,
    )
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_workspaces_owner_id_users", ondelete="RESTRICT"), index=True,
    )
    owner: Mapped[User] = relationship(foreign_keys=[owner_id])
    legacy_owner_id: Mapped[str | None] = mapped_column(String)
    state: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'open'"))
    current_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    __table_args__ = (
        CheckConstraint("state IN ('open', 'published')", name="ck_workspace_state"),
        CheckConstraint("current_revision > 0", name="ck_workspace_current_revision"),
        ForeignKeyConstraint(
            ["id", "current_revision"], ["workspace_revisions.workspace_id", "workspace_revisions.revision_no"],
            name="fk_workspace_current_revision", deferrable=True, initially="DEFERRED", use_alter=True,
        ),
    )


class WorkspaceRevision(Base):
    __tablename__ = "workspace_revisions"

    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    revision_no: Mapped[int] = mapped_column(Integer, primary_key=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    valid: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=text("false"))
    author_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_workspace_revisions_author_id_users", ondelete="RESTRICT"), index=True,
    )
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    legacy_author_id: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (CheckConstraint("revision_no > 0", name="ck_workspace_revision_no"),)


class WorkspaceRevisionProfile(Base):
    __tablename__ = "workspace_revision_profiles"

    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    revision_no: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Identificador da entidade dentro do conteúdo, definido pelo contrato futuro.
    entity_key: Mapped[str] = mapped_column(String, primary_key=True)
    profile_id: Mapped[str] = mapped_column(String, nullable=False)
    profile_version: Mapped[str] = mapped_column(String, nullable=False)
    template_id: Mapped[str | None] = mapped_column(String, nullable=True)
    template_version: Mapped[str | None] = mapped_column(String, nullable=True)
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "revision_no"], ["workspace_revisions.workspace_id", "workspace_revisions.revision_no"]),
        ForeignKeyConstraint(["profile_id", "profile_version"], ["cataloging_profile_versions.profile_id", "cataloging_profile_versions.version"]),
    )



class WorkspacePublicationRecord(Base):
    __tablename__ = "workspace_publication_records"

    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    entity_key: Mapped[str] = mapped_column(String, primary_key=True)
    revision_no: Mapped[int] = mapped_column(Integer, nullable=False)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)
    published_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", name="fk_workspace_publication_records_published_by_id_users", ondelete="RESTRICT"),
        index=True,
    )
    published_by: Mapped[User | None] = relationship(foreign_keys=[published_by_id])
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    work_id: Mapped[UUID] = mapped_column(ForeignKey("works.id"), nullable=False, unique=True)
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "revision_no"], ["workspace_revisions.workspace_id", "workspace_revisions.revision_no"]),
        CheckConstraint("(published_by_id IS NULL) = (published_at IS NULL)", name="ck_publication_record_publication_metadata"),
        CheckConstraint("entity_type = 'work'", name="ck_publication_record_entity_type"),
    )
