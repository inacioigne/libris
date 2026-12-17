"""Models e normalização da persistência de autoridades bibliográficas."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String, Text, Uuid,
    UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import event
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship, validates

from api.database import Base
from api.users.models import User


def normalize_label(value: str) -> str:
    """Normaliza nome para pesquisa, preservando o original no campo label."""
    value = unicodedata.normalize("NFKD", " ".join(value.split()).strip()).casefold()
    return "".join(char for char in value if not unicodedata.combining(char))


def normalize_identifier(scheme: str, value: str) -> str:
    """Normaliza apenas conforme a semântica do esquema conhecido."""
    canonical_scheme = scheme.strip().casefold()
    cleaned = value.strip()
    if canonical_scheme == "orcid":
        cleaned = re.sub(r"^(?:https?://orcid\.org/)", "", cleaned, flags=re.IGNORECASE)
        return re.sub(r"[-\s]", "", cleaned).upper()
    return cleaned


class Authority(Base):
    __tablename__ = "authorities"
    __table_args__ = (
        CheckConstraint("btrim(preferred_label) <> ''", name="ck_authorities_preferred_label"),
        CheckConstraint("status IN ('active', 'inactive')", name="ck_authorities_status"),
        CheckConstraint("current_revision >= 1", name="ck_authorities_current_revision"),
        Index("ix_authorities_type_status", "type", "status"),
        Index("ix_authorities_preferred_label", "preferred_label"),
        CheckConstraint("btrim(normalized_preferred_label) <> ''", name="ck_authorities_normalized_preferred_label"),
        Index("ix_authorities_normalized_preferred_label", "normalized_preferred_label", "id"),
        Index("ix_authorities_normalized_label_trgm", "normalized_preferred_label", postgresql_using="gin",
              postgresql_ops={"normalized_preferred_label": "gin_trgm_ops"}),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    type: Mapped[str] = mapped_column(String, nullable=False)
    preferred_label: Mapped[str] = mapped_column(String, nullable=False)
    normalized_preferred_label: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'active'"))
    current_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    created_by_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", name="fk_authorities_created_by_id_users", ondelete="SET NULL"))
    updated_by_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", name="fk_authorities_updated_by_id_users", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    agent: Mapped[Agent | None] = relationship(back_populates="authority", uselist=False, cascade="all, delete-orphan", passive_deletes=True, lazy="raise")
    labels: Mapped[list[AuthorityLabel]] = relationship(back_populates="authority", cascade="all, delete-orphan", passive_deletes=True, lazy="raise")
    identifiers: Mapped[list[AuthorityIdentifier]] = relationship(back_populates="authority", cascade="all, delete-orphan", passive_deletes=True, lazy="raise")
    created_by: Mapped[User | None] = relationship(foreign_keys=[created_by_id], lazy="raise")
    updated_by: Mapped[User | None] = relationship(foreign_keys=[updated_by_id], lazy="raise")

    @validates("preferred_label")
    def _normalize_preferred_label(self, _key: str, value: str) -> str:
        self.normalized_preferred_label = normalize_label(value)
        return value


class Agent(Base):
    # A associação authority.type == "agent" é regra de domínio nesta etapa:
    # não há coluna discriminadora adicional nem trigger para duplicar o tipo;
    # gravações ORM devem associar Agent somente a Authority(type="agent").
    __tablename__ = "agents"
    __table_args__ = (
        CheckConstraint("btrim(class_uri) <> ''", name="ck_agents_class_uri"),
        CheckConstraint("jsonb_typeof(content) = 'object'", name="ck_agents_content_object"),
        Index("ix_agents_class_uri", "class_uri"),
        ForeignKeyConstraint(["profile_id", "profile_version"], ["cataloging_profile_versions.profile_id", "cataloging_profile_versions.version"], name="fk_agents_profile_version", ondelete="RESTRICT"),
        CheckConstraint("(profile_id IS NULL AND profile_version IS NULL) OR (profile_id IS NOT NULL AND profile_version IS NOT NULL)", name="ck_agents_profile_binding_pair"),
    )

    authority_id: Mapped[UUID] = mapped_column(ForeignKey("authorities.id", name="fk_agents_authority_id_authorities", ondelete="CASCADE"), primary_key=True)
    class_uri: Mapped[str] = mapped_column(Text, nullable=False)
    sort_label: Mapped[str | None] = mapped_column(Text)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    profile_id: Mapped[str | None] = mapped_column(String)
    profile_version: Mapped[str | None] = mapped_column(String)
    authority: Mapped[Authority] = relationship(back_populates="agent")


class AuthorityLabel(Base):
    __tablename__ = "authority_labels"
    __table_args__ = (
        CheckConstraint("btrim(label) <> ''", name="ck_authority_labels_label"),
        CheckConstraint("btrim(normalized_label) <> ''", name="ck_authority_labels_normalized_label"),
        CheckConstraint("label_type IN ('variant', 'alternative', 'abbreviated')", name="ck_authority_labels_type"),
        CheckConstraint("language IS NULL OR btrim(language) <> ''", name="ck_authority_labels_language"),
        Index("ix_authority_labels_authority_id", "authority_id"),
        Index("ix_authority_labels_normalized_label", "normalized_label"),
        Index("ix_authority_labels_normalized_label_trgm", "normalized_label", postgresql_using="gin",
              postgresql_ops={"normalized_label": "gin_trgm_ops"}),
        Index("uq_authority_labels_identity", "authority_id", "label_type", "normalized_label", text("coalesce(language, '')"), unique=True),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4, server_default=text("gen_random_uuid()"))
    authority_id: Mapped[UUID] = mapped_column(ForeignKey("authorities.id", name="fk_authority_labels_authority_id_authorities", ondelete="CASCADE"), nullable=False)
    label: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_label: Mapped[str] = mapped_column(Text, nullable=False)
    label_type: Mapped[str] = mapped_column(String, nullable=False, default="variant", server_default=text("'variant'"))
    language: Mapped[str | None] = mapped_column(String)
    authority: Mapped[Authority] = relationship(back_populates="labels")

    @validates("label")
    def _normalize_label(self, _key: str, value: str) -> str:
        self.normalized_label = normalize_label(value)
        return value


class AuthorityIdentifier(Base):
    __tablename__ = "authority_identifiers"
    __table_args__ = (
        CheckConstraint("btrim(scheme) <> ''", name="ck_authority_identifiers_scheme"),
        CheckConstraint("btrim(value) <> ''", name="ck_authority_identifiers_value"),
        CheckConstraint("btrim(normalized_value) <> ''", name="ck_authority_identifiers_normalized_value"),
        UniqueConstraint("authority_id", "scheme", "normalized_value", name="uq_authority_identifiers_authority_scheme_value"),
        Index("ix_authority_identifiers_authority_id", "authority_id"),
        Index("ix_authority_identifiers_scheme_normalized", "scheme", "normalized_value"),
        Index("uq_authority_identifiers_known_global", "scheme", "normalized_value", unique=True,
              postgresql_where=text("scheme IN ('orcid','viaf','isni','lccn','wikidata','lattes','ror')")),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4, server_default=text("gen_random_uuid()"))
    authority_id: Mapped[UUID] = mapped_column(ForeignKey("authorities.id", name="fk_authority_identifiers_authority_id_authorities", ondelete="CASCADE"), nullable=False)
    scheme: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_value: Mapped[str] = mapped_column(Text, nullable=False)
    uri: Mapped[str | None] = mapped_column(Text)
    authority: Mapped[Authority] = relationship(back_populates="identifiers")

    @validates("scheme")
    def _canonicalize_scheme(self, _key: str, value: str) -> str:
        canonical = value.strip().casefold()
        self.normalized_value = normalize_identifier(canonical, getattr(self, "value", ""))
        return canonical

    @validates("value")
    def _normalize_value(self, _key: str, value: str) -> str:
        self.normalized_value = normalize_identifier(getattr(self, "scheme", ""), value)
        return value


@event.listens_for(Session, "before_flush")
def _enforce_authority_derived_values(session: Session, _flush_context: Any, _instances: Any) -> None:
    """Recalcula campos derivados e aplica a regra de classe nas gravações ORM."""
    for obj in session.new.union(session.dirty):
        if isinstance(obj, AuthorityLabel):
            obj.normalized_label = normalize_label(obj.label)
        elif isinstance(obj, AuthorityIdentifier):
            obj.scheme = obj.scheme.strip().casefold()
            obj.normalized_value = normalize_identifier(obj.scheme, obj.value)
        elif isinstance(obj, Authority):
            obj.normalized_preferred_label = normalize_label(obj.preferred_label)
        elif isinstance(obj, Agent):
            authority = obj.authority
            if authority is None and obj.authority_id is not None:
                authority = session.get(Authority, obj.authority_id)
            if authority is not None and authority.type != "agent":
                raise ValueError("Agentes devem estar associados a autoridades do tipo 'agent'.")
