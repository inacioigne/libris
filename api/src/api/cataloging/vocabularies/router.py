from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.cataloging.vocabularies.models import Vocabulary
from api.cataloging.vocabularies.schemas import VocabularyList, VocabularySummary
from api.database import get_session

router = APIRouter(prefix="/vocabularies", tags=["vocabularies"])


@router.get("", response_model=VocabularyList)
def list_vocabularies(session: Session = Depends(get_session)) -> VocabularyList:
    statement = select(Vocabulary.id, Vocabulary.label, Vocabulary.scheme_uri).order_by(Vocabulary.id)
    return VocabularyList(items=[VocabularySummary.model_validate(row._mapping) for row in session.execute(statement)])
