from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.database import get_session
from api.models import Draft, DraftRevision

router = APIRouter(prefix="/bibliographic/drafts", tags=["bibliographic drafts"])


class DraftCreated(BaseModel):
    id: UUID


@router.post("", status_code=status.HTTP_201_CREATED, response_model=DraftCreated)
def create_draft(data: dict[str, Any], response: Response, session: Session = Depends(get_session)) -> DraftCreated:
    draft_id = uuid4()
    # Autenticação e identidade de usuários ainda não foram definidas.
    session.add(Draft(id=draft_id, owner_id="anonymous", current_revision=1))
    session.add(DraftRevision(draft_id=draft_id, revision_no=1, content=data, author_id="anonymous"))
    session.commit()
    response.headers["Location"] = f"/bibliographic/drafts/{draft_id}"
    response.headers["ETag"] = '"1"'
    return DraftCreated(id=draft_id)
