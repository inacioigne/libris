"""Importa uma edição local de um vocabulário MADS/RDF para PostgreSQL."""
import argparse
import hashlib
from collections import defaultdict
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from api.cataloging.vocabularies.models import Vocabulary, VocabularyConcept, VocabularyVersion, VocabularyVersionConcept
from api.database import SessionLocal

MADS = Namespace('http://www.loc.gov/mads/rdf/v1#')


def read_vocabulary(data: bytes, scheme_uri: str) -> tuple[list[dict], list[str]]:
    graph = Graph().parse(data=data, format='turtle')
    scheme = URIRef(scheme_uri)
    members = set(graph.subjects(MADS.isMemberOfMADSScheme, scheme))
    authorities = {s for s in members if (s, RDF.type, MADS.Authority) in graph}
    if not authorities:
        raise ValueError('Esquema incompatível ou sem autoridades')
    collections = {c for s in authorities for c in graph.objects(s, MADS.isMemberOfMADSCollection)}
    deprecated = {s for s in members if (s, RDF.type, MADS.DeprecatedAuthority) in graph}
    deprecated |= {s for c in collections for s in graph.subjects(MADS.isMemberOfMADSCollection, c)
                  if (s, RDF.type, MADS.DeprecatedAuthority) in graph
                  and not (set(graph.objects(s, MADS.isMemberOfMADSScheme)) - {scheme})}
    concepts, warnings = [], []
    for subject in sorted(authorities | deprecated, key=str):
        if not isinstance(subject, URIRef):
            raise ValueError('Conceito sem URI')
        is_deprecated = (subject, RDF.type, MADS.DeprecatedAuthority) in graph
        codes = sorted({str(v) for v in graph.objects(subject, MADS.code) if isinstance(v, Literal)})
        if len(codes) > 1:
            raise ValueError(f'Códigos conflitantes para {subject}')
        labels = defaultdict(lambda: {'preferred': set(), 'alternative': set()})
        predicate = MADS.deprecatedLabel if is_deprecated else MADS.authoritativeLabel
        for value in graph.objects(subject, predicate):
            if isinstance(value, Literal):
                labels[value.language or 'und']['preferred'].add(str(value))
        for variant in graph.objects(subject, MADS.hasVariant):
            for value in graph.objects(variant, MADS.variantLabel):
                if isinstance(value, Literal):
                    labels[value.language or 'und']['alternative'].add(str(value))
        result = {}
        for language, values in sorted(labels.items()):
            preferred = sorted(values['preferred'])
            if len(preferred) > 1:
                raise ValueError(f'Rótulos preferidos conflitantes para {subject} ({language})')
            if not preferred:
                warnings.append(f'{subject}: variante sem rótulo preferido em {language}')
                # A rota requer um rótulo preferido; mantenha a variante pesquisável.
                preferred = sorted(values['alternative'])[:1]
            if preferred:
                entry = {'preferred': preferred[0]}
                alternatives = sorted(values['alternative'] - set(preferred))
                if alternatives:
                    entry['alternative'] = alternatives
                result[language] = entry
        concepts.append({'uri': str(subject), 'code': codes[0] if codes else None,
                         'status': 'deprecated' if is_deprecated else 'active', 'labels': result})
    return concepts, warnings


def import_vocabulary(session: Session, vocabulary_id: str, version: str, label: str, scheme_uri: str,
                      source_uri: str, checksum: str, concepts: list[dict]) -> bool:
    # Lock global transacional evita corridas tanto por ID quanto por esquema, inclusive na primeira inserção.
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext('libris vocabulary import'))"))
    vocabulary = session.get(Vocabulary, vocabulary_id)
    other = session.scalar(select(Vocabulary).where(Vocabulary.scheme_uri == scheme_uri))
    if vocabulary and vocabulary.scheme_uri != scheme_uri:
        raise ValueError('ID já associado a outro esquema')
    if other and other.id != vocabulary_id:
        raise ValueError('Esquema já associado a outro ID')
    existing = session.get(VocabularyVersion, (vocabulary_id, version))
    if existing:
        if existing.checksum != checksum:
            raise ValueError('A versão existente possui checksum diferente')
        return False
    if not vocabulary:
        session.add(Vocabulary(id=vocabulary_id, label=label, scheme_uri=scheme_uri, source_uri=source_uri))
        session.flush()
    session.add(VocabularyVersion(vocabulary_id=vocabulary_id, version=version, source_uri=source_uri, checksum=checksum))
    session.flush()
    for concept in concepts:
        session.execute(insert(VocabularyConcept).values(vocabulary_id=vocabulary_id, uri=concept['uri']).on_conflict_do_nothing())
        session.add(VocabularyVersionConcept(vocabulary_id=vocabulary_id, version=version, concept_uri=concept['uri'],
                                             code=concept['code'], status=concept['status'], labels=concept['labels']))
    session.flush()
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    for arg in ('vocabulary-id', 'version', 'label', 'scheme-uri', 'source-uri'):
        parser.add_argument('--' + arg, required=True)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    try:
        if any(not getattr(args, key).strip() for key in ('vocabulary_id', 'version', 'label', 'scheme_uri', 'source_uri')):
            raise ValueError('Os argumentos textuais não podem estar vazios')
        data = args.file.read_bytes()
        checksum = hashlib.sha256(data).hexdigest()
        concepts, warnings = read_vocabulary(data, args.scheme_uri)
        print(f'SHA-256: {checksum}\nConceitos: {len(concepts)}')
        for status in ('active', 'deprecated'):
            print(f'{status}: {sum(c["status"] == status for c in concepts)}')
        for warning in warnings:
            print(f'Aviso: {warning}')
        if not args.dry_run:
            with SessionLocal.begin() as session:
                created = import_vocabulary(session, args.vocabulary_id, args.version, args.label, args.scheme_uri,
                                            args.source_uri, checksum, concepts)
            print('Versão criada.' if created else 'Versão já importada.')
    except Exception as exc:
        parser.exit(1, f'Erro ao importar vocabulário: {exc}\n')


if __name__ == '__main__':
    main()
