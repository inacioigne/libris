import re
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from api.cataloging.works.models import Authority, Instance, InstanceIdentifier, Work, WorkContribution
from api.database import get_session

class InstanceSummary(BaseModel):
    id: UUID
    title: str | None
    edition: str | None
    publisher: str | None
    date: str | None
    year: int | None
    carrier_uri: str | None
    isbn: list[str]

class WorkSummary(BaseModel):
    id: UUID
    title: str
    authors: list[str]
    instances: list[InstanceSummary] | None = None

class WorkList(BaseModel):
    items: list[WorkSummary]
    total: int
    limit: int
    offset: int

def normalize_isbn(value: str) -> str:
    if not re.fullmatch(r'[0-9xX\s-]+', value):
        raise ValueError
    value = re.sub(r'[\s-]', '', value).upper()
    if re.fullmatch(r'[0-9]{9}[0-9X]', value):
        if sum((10-i)*(10 if c == 'X' else int(c)) for i, c in enumerate(value)) % 11 == 0:
            return value
    elif re.fullmatch(r'[0-9]{13}', value):
        if sum(int(c)*(1 if i % 2 == 0 else 3) for i, c in enumerate(value)) % 10 == 0:
            return value
    raise ValueError

router = APIRouter(prefix='/works', tags=['works'])
instances_router = APIRouter(prefix='/instances', tags=['instances'])

class InstanceDetail(InstanceSummary):
    work_id: UUID

class InstanceList(BaseModel):
    items: list[InstanceDetail]
    total: int
    limit: int
    offset: int

def instance_details(session: Session, instances: list[Instance]) -> list[InstanceDetail]:
    ids = [instance.id for instance in instances]
    isbns = {instance_id: [] for instance_id in ids}
    if ids:
        rows = session.execute(
            select(InstanceIdentifier.instance_id, InstanceIdentifier.value)
            .where(InstanceIdentifier.instance_id.in_(ids), func.lower(InstanceIdentifier.scheme) == 'isbn')
            .order_by(InstanceIdentifier.instance_id, InstanceIdentifier.value, InstanceIdentifier.id)
        ).all()
        for instance_id, value in rows:
            if value not in isbns[instance_id]:
                isbns[instance_id].append(value)
    return [InstanceDetail(id=i.id, work_id=i.work_id, title=i.title, edition=i.edition,
                           publisher=i.publisher, date=i.date, year=i.year,
                           carrier_uri=i.carrier_uri, isbn=isbns[i.id]) for i in instances]


@router.get('', response_model=WorkList, response_model_exclude_none=True, responses={200: {'description': 'Obras do catálogo', 'content': {'application/json': {'examples': {
    'q': {'summary': 'Título ou autoria', 'value': {'items': [{'id': '00000000-0000-0000-0000-000000000001', 'title': 'Dom Casmurro', 'authors': ['Machado de Assis']}], 'total': 1, 'limit': 20, 'offset': 0}},
    'isbn': {'summary': 'ISBN', 'value': {'items': [{'id': '00000000-0000-0000-0000-000000000001', 'title': 'Dom Casmurro', 'authors': ['Machado de Assis'], 'instances': [{'id': '00000000-0000-0000-0000-000000000002', 'edition': '1ª edição', 'isbn': ['9788535914849']}]}], 'total': 1, 'limit': 20, 'offset': 0}}
}}}}})
def search_works(q: str | None = Query(None, description='Trecho de título ou autoria'), isbn: str | None = Query(None, description='ISBN-10 ou ISBN-13 válido'), limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), session: Session = Depends(get_session)) -> WorkList:
    if q is not None and isbn is not None:
        raise HTTPException(422, detail='Informe apenas um dos parâmetros q ou isbn')
    normalized = None
    if q is not None:
        q = q.strip()
        if not q:
            raise HTTPException(422, detail='q não pode estar vazio')
        pattern = '%' + q.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        author_match = select(WorkContribution.work_id).join(Authority, Authority.id == WorkContribution.authority_id).where(Authority.type == 'agent', Authority.preferred_label.ilike(pattern, escape='\\'))
        condition = or_(Work.preferred_title.ilike(pattern, escape='\\'), Work.id.in_(author_match))
    elif isbn is not None:
        try:
            normalized = normalize_isbn(isbn)
        except ValueError:
            raise HTTPException(422, detail='ISBN inválido') from None
        normalized_value = func.upper(func.regexp_replace(InstanceIdentifier.value, r'[\s-]', '', 'g'))
        matching = select(Instance.work_id).join(InstanceIdentifier, InstanceIdentifier.instance_id == Instance.id).where(func.lower(InstanceIdentifier.scheme) == 'isbn', normalized_value == normalized)
        condition = Work.id.in_(matching)
    else:
        condition = True
    total = session.scalar(select(func.count()).select_from(Work).where(condition))
    ordering = (Work.created_at.desc(), Work.id.desc()) if q is None and isbn is None else (Work.preferred_title, Work.id)
    works = session.scalars(select(Work).where(condition).order_by(*ordering).limit(limit).offset(offset)).all()
    ids = [w.id for w in works]
    authors = {i: [] for i in ids}
    if ids:
        rows = session.execute(select(WorkContribution.work_id, Authority.preferred_label).join(Authority, Authority.id == WorkContribution.authority_id).where(WorkContribution.work_id.in_(ids), Authority.type == 'agent').order_by(WorkContribution.position, Authority.preferred_label, Authority.id)).all()
        for work_id, label in rows:
            if label not in authors[work_id]:
                authors[work_id].append(label)
    instances = {i: {} for i in ids}
    if ids and normalized is not None:
        rows = session.execute(select(Instance, InstanceIdentifier.value).join(InstanceIdentifier, InstanceIdentifier.instance_id == Instance.id).where(Instance.work_id.in_(ids), func.lower(InstanceIdentifier.scheme) == 'isbn', normalized_value == normalized).order_by(Instance.id, InstanceIdentifier.value)).all()
        for instance, value in rows:
            group = instances[instance.work_id]
            if instance.id not in group:
                group[instance.id] = InstanceSummary(id=instance.id, title=instance.title, edition=instance.edition, publisher=instance.publisher, date=instance.date, year=instance.year, carrier_uri=instance.carrier_uri, isbn=[])
            if value not in group[instance.id].isbn:
                group[instance.id].isbn.append(value)
    return WorkList(items=[WorkSummary(id=w.id, title=w.preferred_title, authors=authors[w.id], instances=list(instances[w.id].values()) if normalized is not None else None) for w in works], total=total, limit=limit, offset=offset)


@router.get('/{work_id}', response_model=WorkSummary, response_model_exclude_none=True,
            responses={404: {'description': 'Obra não encontrada'}})
def get_work(work_id: UUID, session: Session = Depends(get_session)) -> WorkSummary:
    work = session.get(Work, work_id)
    if work is None:
        raise HTTPException(404, detail='Obra não encontrada')
    labels = session.scalars(
        select(Authority.preferred_label).join(WorkContribution, Authority.id == WorkContribution.authority_id)
        .where(WorkContribution.work_id == work_id, Authority.type == 'agent')
        .order_by(WorkContribution.position, Authority.preferred_label, Authority.id)
    ).all()
    return WorkSummary(id=work.id, title=work.preferred_title, authors=list(dict.fromkeys(labels)))


@router.get('/{work_id}/instances', response_model=InstanceList,
            responses={404: {'description': 'Obra não encontrada'}})
def list_instances(work_id: UUID, limit: int = Query(20, ge=1, le=100),
                   offset: int = Query(0, ge=0), session: Session = Depends(get_session)) -> InstanceList:
    if session.get(Work, work_id) is None:
        raise HTTPException(404, detail='Obra não encontrada')
    condition = Instance.work_id == work_id
    total = session.scalar(select(func.count()).select_from(Instance).where(condition))
    instances = session.scalars(select(Instance).where(condition).order_by(Instance.id)
                                .limit(limit).offset(offset)).all()
    return InstanceList(items=instance_details(session, instances), total=total, limit=limit, offset=offset)


@instances_router.get('/{instance_id}', response_model=InstanceDetail,
                      responses={404: {'description': 'Instância não encontrada'}})
def get_instance(instance_id: UUID, session: Session = Depends(get_session)) -> InstanceDetail:
    instance = session.get(Instance, instance_id)
    if instance is None:
        raise HTTPException(404, detail='Instância não encontrada')
    return instance_details(session, [instance])[0]
