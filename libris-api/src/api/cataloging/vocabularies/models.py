"""Modelos de vocabulários controlados para PostgreSQL."""

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from api.database import Base


class Vocabulary(Base):
    __tablename__ = "vocabularies"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    label: Mapped[str] = mapped_column(String, nullable=False)
    scheme_uri: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    source_uri: Mapped[str] = mapped_column(String, nullable=False)


class VocabularyVersion(Base):
    __tablename__ = "vocabulary_versions"

    vocabulary_id: Mapped[str] = mapped_column(ForeignKey("vocabularies.id"), primary_key=True)
    version: Mapped[str] = mapped_column(String, primary_key=True)
    source_uri: Mapped[str] = mapped_column(String, nullable=False)
    checksum: Mapped[str] = mapped_column(String, nullable=False)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class VocabularyConcept(Base):
    __tablename__ = "vocabulary_concepts"

    vocabulary_id: Mapped[str] = mapped_column(ForeignKey("vocabularies.id"), primary_key=True)
    uri: Mapped[str] = mapped_column(String, primary_key=True)


class VocabularyVersionConcept(Base):
    __tablename__ = "vocabulary_version_concepts"

    vocabulary_id: Mapped[str] = mapped_column(String, primary_key=True)
    version: Mapped[str] = mapped_column(String, primary_key=True)
    concept_uri: Mapped[str] = mapped_column(String, primary_key=True)
    code: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    # Por idioma: {"preferred": str, "alternative": list[str] (opcional)}.
    labels: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(["vocabulary_id", "version"], ["vocabulary_versions.vocabulary_id", "vocabulary_versions.version"]),
        ForeignKeyConstraint(["vocabulary_id", "concept_uri"], ["vocabulary_concepts.vocabulary_id", "vocabulary_concepts.uri"]),
        CheckConstraint("status IN ('active', 'deprecated')", name="ck_vocabulary_version_concept_status"),
    )
