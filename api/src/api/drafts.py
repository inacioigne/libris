from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

router = APIRouter(prefix="/bibliographic/drafts", tags=["bibliographic drafts"])


class DraftCreated(BaseModel):
    id: UUID


# Temporary storage: records are lost when the process stops or restarts.
drafts: dict[UUID, dict[str, Any]] = {}


@router.post("", status_code=status.HTTP_201_CREATED, response_model=DraftCreated)
def create_draft(data: dict[str, Any], response: Response) -> DraftCreated:
    draft_id = uuid4()
    drafts[draft_id] = data
    response.headers["Location"] = f"/bibliographic/drafts/{draft_id}"
    response.headers["ETag"] = '"1"'
    return DraftCreated(id=draft_id)
