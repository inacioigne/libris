"""Tipos de entidade catalográfica suportados pelo módulo schema."""
from enum import StrEnum


class EntityType(StrEnum):
    WORK = "work"
    INSTANCE = "instance"
    ITEM = "item"
    AGENT = "agent"
