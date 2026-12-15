"""Amostra sintética MADS/RDF e integração opcional com PostgreSQL de teste."""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from api.cataloging.vocabularies.import_vocabulary import import_vocabulary, read_vocabulary
from api.database import engine, get_session
from api.main import app

SAMPLE = b'''@prefix m: <http://www.loc.gov/mads/rdf/v1#> .
@prefix ex: <http://example.org/> .
ex:a a m:Authority; m:isMemberOfMADSScheme ex:scheme; m:isMemberOfMADSCollection ex:collection;
 m:code "por"; m:authoritativeLabel "Portuguese"@en, "Portugues"@pt;
 m:hasVariant [ a m:Variant; m:variantLabel "Lusitanian"@en ] .
ex:old a m:DeprecatedAuthority; m:isMemberOfMADSCollection ex:collection;
 m:code "old"; m:deprecatedLabel "Old"@en .
ex:other a m:Authority; m:isMemberOfMADSScheme ex:otherScheme; m:authoritativeLabel "Other"@en .
'''
SCHEME = 'http://example.org/scheme'


class ReaderTest(unittest.TestCase):
    def test_mapping(self):
        concepts, warnings = read_vocabulary(SAMPLE, SCHEME)
        self.assertEqual(warnings, [])
        self.assertEqual(len(concepts), 2)
        self.assertEqual(concepts[0]['labels']['en'], {'preferred': 'Portuguese', 'alternative': ['Lusitanian']})
        self.assertEqual(concepts[0]['labels']['pt']['preferred'], 'Portugues')
        self.assertEqual(concepts[1]['status'], 'deprecated')
        with self.assertRaises(ValueError):
            read_vocabulary(SAMPLE, 'http://example.org/missing')

    def test_dry_run(self):
        with tempfile.NamedTemporaryFile(suffix='.ttl') as f:
            f.write(SAMPLE)
            f.flush()
            result = subprocess.run([sys.executable, '-m', 'api.cataloging.vocabularies.import_vocabulary', f.name,
                '--vocabulary-id', 'test', '--version', '1', '--label', 'Test', '--scheme-uri', SCHEME,
                '--source-uri', 'http://example.org/source', '--dry-run'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(hashlib.sha256(SAMPLE).hexdigest(), result.stdout)
        self.assertIn('active: 1\ndeprecated: 1', result.stdout)


@unittest.skipUnless(os.getenv('LIBRIS_TEST_DATABASE') == '1', 'requer PostgreSQL de teste migrado')
class ImportIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection)
        self.concepts, _ = read_vocabulary(SAMPLE, SCHEME)
        self.args = ('synthetic-import-test', '1', 'Teste', SCHEME, 'source', 'checksum', self.concepts)
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.session.close()
        self.transaction.rollback()
        self.connection.close()

    def test_import_idempotence_conflict_and_routes(self):
        self.assertTrue(import_vocabulary(self.session, *self.args))
        self.assertFalse(import_vocabulary(self.session, *self.args))
        with self.assertRaisesRegex(ValueError, 'checksum'):
            import_vocabulary(self.session, *self.args[:5], 'different', self.concepts)
        url = '/vocabularies/synthetic-import-test/concepts'
        self.assertEqual(self.client.get(url, params={'version': '1', 'q': 'old'}).json()['items'], [])
        resolved = self.client.get(url + '/resolve', params={'version': '1', 'uri': 'http://example.org/old'})
        self.assertEqual(resolved.json()['status'], 'deprecated')
        self.assertEqual(self.client.get(url, params={'version': '1', 'q': 'por'}).json()['items'][0]['code'], 'por')

    def test_failure_rolls_back(self):
        with self.assertRaises(Exception):
            with self.session.begin_nested():
                invalid = [*self.concepts, {**self.concepts[0], 'uri': 'http://example.org/bad', 'status': 'invalid'}]
                import_vocabulary(self.session, *self.args[:6], invalid)
        self.assertEqual(self.session.execute(text("SELECT count(*) FROM vocabularies WHERE id = 'synthetic-import-test'")).scalar(), 0)
