"""Consultas de atribuição dos resultados persistidos da publicação."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from api.cataloging.workspaces.models import WorkspacePublicationRecord
from api.cataloging.workspaces.schemas import PublicationRecord
from api.users.models import User
from api.users.schemas import UserSummary


def records_for_workspace(session: Session, workspace_id: UUID) -> list[PublicationRecord]:
    publisher = aliased(User, name="publisher")
    rows = session.execute(
        select(
            WorkspacePublicationRecord.entity_key,
            WorkspacePublicationRecord.entity_type,
            WorkspacePublicationRecord.work_id,
            WorkspacePublicationRecord.published_at,
            publisher.id,
            publisher.display_name,
            publisher.picture_url,
        )
        .outerjoin(publisher, publisher.id == WorkspacePublicationRecord.published_by_id)
        .where(WorkspacePublicationRecord.workspace_id == workspace_id)
        .order_by(WorkspacePublicationRecord.entity_key)
    ).all()
    return [
        PublicationRecord(
            entity_key=row.entity_key,
            entity_type=row.entity_type,
            id=row.work_id,
            published_by=(UserSummary(id=row.id, display_name=row.display_name, picture_url=row.picture_url)
                          if row.id is not None else None),
            published_at=row.published_at,
        )
        for row in rows
    ]
