from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from api.cataloging.vocabularies.models import Vocabulary, VocabularyVersion
from api.cataloging.vocabularies.schemas import VocabularyConceptList, VocabularyConceptOption, VocabularyList, VocabularySummary
from api.database import get_session

router = APIRouter(prefix="/vocabularies", tags=["vocabularies"])

LABEL_JOIN = r"""
LEFT JOIN LATERAL (
            SELECT entry.key AS language, entry.value->>'preferred' AS label
            FROM jsonb_each(c.labels) AS entry
            WHERE jsonb_typeof(entry.value->'preferred') = 'string'
              AND btrim(entry.value->>'preferred') <> ''
            ORDER BY CASE WHEN lower(entry.key) = :language AND :language <> '' THEN 0
                          WHEN lower(entry.key) = :base_language AND :base_language <> '' THEN 1
                          ELSE 2 END, entry.key COLLATE "C"
            LIMIT 1
        ) AS chosen ON true
"""


@router.get("", response_model=VocabularyList)
def list_vocabularies(session: Session = Depends(get_session)) -> VocabularyList:
    statement = select(Vocabulary.id, Vocabulary.label, Vocabulary.scheme_uri).order_by(Vocabulary.id)
    return VocabularyList(items=[VocabularySummary.model_validate(row._mapping) for row in session.execute(statement)])


@router.get("/{vocabulary_id}/concepts", response_model=VocabularyConceptList,
            responses={404: {"description": "Vocabulário ou versão não encontrada"}})
def list_concepts(vocabulary_id: str, version: str, q: str | None = None, lang: str | None = None,
                  limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0),
                  session: Session = Depends(get_session)) -> VocabularyConceptList:
    exists = session.scalar(select(VocabularyVersion.version).where(
        VocabularyVersion.vocabulary_id == vocabulary_id, VocabularyVersion.version == version))
    if exists is None:
        raise HTTPException(status_code=404, detail="Vocabulário ou versão não encontrada")

    term = (q or "").strip()
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    language = (lang or "").strip().lower()
    rows = session.execute(text(rf"""
        SELECT c.concept_uri AS uri, c.code, COALESCE(chosen.label, c.code, c.concept_uri) AS label,
               chosen.language AS label_lang, c.status
        FROM vocabulary_version_concepts AS c
        {LABEL_JOIN}
        WHERE c.vocabulary_id = :vocabulary_id AND c.version = :version AND c.status = 'active'
          AND (:term = '' OR c.code ILIKE :pattern ESCAPE '\' OR EXISTS (
              SELECT 1 FROM jsonb_each(c.labels) AS entry
              WHERE entry.value->>'preferred' ILIKE :pattern ESCAPE '\'
                 OR EXISTS (SELECT 1 FROM jsonb_array_elements_text(
                     CASE WHEN jsonb_typeof(entry.value->'alternative') = 'array'
                          THEN entry.value->'alternative' ELSE '[]'::jsonb END
                 ) AS alt(value) WHERE alt.value ILIKE :pattern ESCAPE '\')
          ))
        ORDER BY CASE WHEN :term <> '' AND lower(c.code) = lower(:term) THEN 0
                      WHEN :term <> '' AND EXISTS (
                          SELECT 1 FROM jsonb_each(c.labels) AS entry
                          WHERE lower(entry.value->>'preferred') = lower(:term)
                             OR EXISTS (SELECT 1 FROM jsonb_array_elements_text(
                                 CASE WHEN jsonb_typeof(entry.value->'alternative') = 'array'
                                      THEN entry.value->'alternative' ELSE '[]'::jsonb END
                             ) AS alt(value) WHERE lower(alt.value) = lower(:term))
                      ) THEN 1 ELSE 2 END, c.concept_uri COLLATE "C"
        LIMIT :fetch_limit OFFSET :offset
    """), {"vocabulary_id": vocabulary_id, "version": version, "term": term,
            "pattern": f"%{escaped}%", "language": language,
            "base_language": language.split('-', 1)[0], "fetch_limit": limit + 1, "offset": offset}).all()
    return VocabularyConceptList(items=[VocabularyConceptOption.model_validate(row._mapping) for row in rows[:limit]],
                                 limit=limit, offset=offset, has_more=len(rows) > limit)


@router.get("/{vocabulary_id}/concepts/resolve", response_model=VocabularyConceptOption,
            responses={404: {"description": "Conceito não encontrado"}})
def resolve_concept(vocabulary_id: str, version: str = Query(min_length=1),
                    uri: str = Query(min_length=1), lang: str | None = None,
                    session: Session = Depends(get_session)) -> VocabularyConceptOption:
    if not version.strip() or not uri.strip():
        raise HTTPException(status_code=422, detail="version e uri não podem estar em branco")
    language = (lang or "").strip().lower()
    row = session.execute(text(rf"""
        SELECT c.concept_uri AS uri, c.code, COALESCE(chosen.label, c.code, c.concept_uri) AS label,
               chosen.language AS label_lang, c.status
        FROM vocabulary_version_concepts AS c
        {LABEL_JOIN}
        WHERE c.vocabulary_id = :vocabulary_id AND c.version = :version AND c.concept_uri = :uri
    """), {"vocabulary_id": vocabulary_id, "version": version, "uri": uri,
            "language": language, "base_language": language.split('-', 1)[0]}).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Conceito não encontrado")
    return VocabularyConceptOption.model_validate(row._mapping)
