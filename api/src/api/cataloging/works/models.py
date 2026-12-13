from datetime import datetime
from typing import Any
from uuid import UUID, uuid4
from sqlalchemy import DateTime, ForeignKey, Index, String, Integer, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB
from api.database import Base


class Work(Base):
    __tablename__ = "works"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    preferred_title: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (Index("ix_works_created_at_id", created_at.desc(), id.desc()),)


class Authority(Base):
    __tablename__ = "authorities"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    type: Mapped[str] = mapped_column(String, nullable=False)
    preferred_label: Mapped[str] = mapped_column(String, nullable=False)


class WorkContribution(Base):
    __tablename__ = "work_contributions"
    work_id: Mapped[UUID] = mapped_column(ForeignKey("works.id"), primary_key=True)
    authority_id: Mapped[UUID] = mapped_column(ForeignKey("authorities.id"), primary_key=True)
    role_uri: Mapped[str] = mapped_column(String, primary_key=True, default="")
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Instance(Base):
    __tablename__ = "instances"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    work_id: Mapped[UUID] = mapped_column(ForeignKey("works.id"), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String)
    edition: Mapped[str | None] = mapped_column(String)
    publisher: Mapped[str | None] = mapped_column(String)
    date: Mapped[str | None] = mapped_column(String)
    year: Mapped[int | None] = mapped_column(Integer)
    carrier_uri: Mapped[str | None] = mapped_column(String)


class InstanceIdentifier(Base):
    __tablename__ = "instance_identifiers"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    instance_id: Mapped[UUID] = mapped_column(ForeignKey("instances.id"), nullable=False, index=True)
    scheme: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[str] = mapped_column(String, nullable=False)
    value_normalized: Mapped[str | None] = mapped_column(String)
    qualifier: Mapped[str | None] = mapped_column(String)


class WorkBibliographicContent(Base):
    __tablename__ = "work_bibliographic_content"
    work_id: Mapped[UUID] = mapped_column(ForeignKey("works.id"), primary_key=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
