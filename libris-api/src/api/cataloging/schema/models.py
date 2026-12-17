"""Modelos de catalogação para PostgreSQL."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Integer, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from api.database import Base
from api.cataloging.schema.entities import EntityType


class CatalogingProfile(Base):
    __tablename__ = "cataloging_profiles"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    entity_type: Mapped[EntityType] = mapped_column(String, nullable=False)
    recommended_version: Mapped[str | None] = mapped_column(String, nullable=True)
    __table_args__ = (
        ForeignKeyConstraint(["id", "recommended_version"],
                             ["cataloging_profile_versions.profile_id", "cataloging_profile_versions.version"],
                             name="fk_profile_recommended_version"),
        CheckConstraint("entity_type IN ('work', 'instance', 'item', 'agent')", name="ck_profile_entity_type"),
    )


class CatalogingProfileVersion(Base):
    __tablename__ = "cataloging_profile_versions"

    profile_id: Mapped[str] = mapped_column(ForeignKey("cataloging_profiles.id"), primary_key=True)
    version: Mapped[str] = mapped_column(String, primary_key=True)
    definition: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)




from sqlalchemy import event


@event.listens_for(CatalogingProfileVersion, "before_update")
@event.listens_for(CatalogingProfileVersion, "before_delete")
def _prevent_profile_version_changes(mapper: Any, connection: Any, target: CatalogingProfileVersion) -> None:
    raise ValueError("As versões de perfil são imutáveis")

