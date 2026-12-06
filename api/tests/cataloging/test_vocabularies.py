"""Integração: defina LIBRIS_TEST_DATABASE=1 e use um banco de teste migrado."""
import os
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.database import engine, get_session
from api.main import app


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class VocabularyListTest(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection)
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)
        self.connection.execute(text("DELETE FROM vocabulary_version_concepts"))
        self.connection.execute(text("DELETE FROM vocabulary_concepts"))
        self.connection.execute(text("DELETE FROM vocabulary_versions"))
        self.connection.execute(text("DELETE FROM vocabularies"))

    def tearDown(self):
        app.dependency_overrides.clear()
        self.session.close()
        self.transaction.rollback()
        self.connection.close()

    def test_empty(self):
        response = self.client.get('/vocabularies')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'items': []})

    def test_sorted_with_multiple_versions_and_no_versions(self):
        self.connection.execute(text("""
            INSERT INTO vocabularies (id, label, scheme_uri, source_uri) VALUES
              ('loc-relators', 'Funções', 'http://id.loc.gov/vocabulary/relators', 'https://example.org/relators'),
              ('loc-languages', 'Idiomas', 'http://id.loc.gov/vocabulary/languages', 'https://example.org/languages')
        """))
        self.connection.execute(text("""
            INSERT INTO vocabulary_versions (vocabulary_id, version, source_uri, checksum) VALUES
              ('loc-relators', '1', 'https://example.org/relators', 'one'),
              ('loc-relators', '2', 'https://example.org/relators', 'two')
        """))
        response = self.client.get('/vocabularies')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'items': [
            {'id': 'loc-languages', 'label': 'Idiomas', 'scheme_uri': 'http://id.loc.gov/vocabulary/languages'},
            {'id': 'loc-relators', 'label': 'Funções', 'scheme_uri': 'http://id.loc.gov/vocabulary/relators'},
        ]})


class VocabularyOpenAPITest(unittest.TestCase):
    def test_path_and_response_schema(self):
        schema = app.openapi()
        operation = schema['paths']['/vocabularies']['get']
        self.assertNotIn('/vocabularies/', schema['paths'])
        self.assertEqual(operation['responses']['200']['content']['application/json']['schema']['$ref'],
                         '#/components/schemas/VocabularyList')
