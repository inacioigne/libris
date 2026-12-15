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


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class VocabularyConceptTest(unittest.TestCase):
    def setUp(self):
        VocabularyListTest.setUp(self)
        for statement in [
            "INSERT INTO vocabularies VALUES ('loc-languages', 'Idiomas', 'scheme', 'source')",
            "INSERT INTO vocabulary_versions (vocabulary_id, version, source_uri, checksum) VALUES ('loc-languages', 'old', 'source', 'old'), ('loc-languages', 'new', 'source', 'new')",
            "INSERT INTO vocabulary_concepts VALUES ('loc-languages', 'uri:a'), ('loc-languages', 'uri:b'), ('loc-languages', 'uri:c'), ('loc-languages', 'uri:d')",
            """INSERT INTO vocabulary_version_concepts VALUES
                ('loc-languages', 'old', 'uri:a', 'por', 'active', '{"pt":{"preferred":"Português","alternative":["Lusitano", "Portuguese"]},"en":{"preferred":"Portuguese"}}'),
                ('loc-languages', 'old', 'uri:b', 'other', 'active', '{"en":{"preferred":"Portuguese"}}'),
                ('loc-languages', 'old', 'uri:c', NULL, 'active', '{}'),
                ('loc-languages', 'old', 'uri:d', 'gone', 'deprecated', '{"pt":{"preferred":"Lusitano"}}'),
                ('loc-languages', 'new', 'uri:a', 'changed', 'active', '{"pt":{"preferred":"Novo"}}')""",
        ]:
            self.connection.execute(text(statement))

    tearDown = VocabularyListTest.tearDown

    def test_version_search_and_fallback(self):
        url = '/vocabularies/loc-languages/concepts'
        response = self.client.get(url, params={'version': 'old', 'q': ' POR ', 'lang': 'pt-BR'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['items'][0], {'uri': 'uri:a', 'code': 'por', 'label': 'Português',
                                                       'label_lang': 'pt', 'status': 'active'})
        self.assertEqual(self.client.get(url, params={'version': 'old', 'q': 'Lusitano'}).json()['items'][0]['uri'], 'uri:a')
        self.assertEqual(self.client.get(url, params={'version': 'new', 'q': 'por'}).json()['items'], [])
        for term in ('%', '_'):
            self.assertEqual(self.client.get(url, params={'version': 'old', 'q': term}).json()['items'], [])
        self.assertEqual(self.client.get(url, params={'version': 'missing'}).status_code, 404)
        self.assertEqual(self.client.get('/vocabularies/missing/concepts', params={'version': 'old'}).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 422)
        self.assertEqual(self.client.get(url, params={'version': 'old', 'limit': 0}).status_code, 422)

    def test_resolve_exact_version_and_uri(self):
        url = '/vocabularies/loc-languages/concepts/resolve'
        self.connection.execute(text("UPDATE vocabulary_version_concepts SET status = 'deprecated' WHERE version = 'new' AND concept_uri = 'uri:a'"))
        uri = 'http://example.org/path/to#fragment'
        self.connection.execute(text("INSERT INTO vocabulary_concepts VALUES ('loc-languages', :uri)"), {'uri': uri})
        self.connection.execute(text("INSERT INTO vocabulary_version_concepts VALUES ('loc-languages', 'old', :uri, NULL, 'active', '{}')"), {'uri': uri})
        old = self.client.get(url, params={'version': 'old', 'uri': 'uri:a', 'lang': 'pt-BR'})
        self.assertEqual(old.json(), {'uri': 'uri:a', 'code': 'por', 'label': 'Português', 'label_lang': 'pt', 'status': 'active'})
        new = self.client.get(url, params={'version': 'new', 'uri': 'uri:a', 'lang': 'pt-BR'})
        self.assertEqual(new.json(), {'uri': 'uri:a', 'code': 'changed', 'label': 'Novo', 'label_lang': 'pt', 'status': 'deprecated'})
        response = self.client.get(url, params={'version': 'old', 'uri': uri})
        self.assertEqual(response.json(), {'uri': uri, 'code': None, 'label': uri, 'label_lang': None, 'status': 'active'})
        self.assertEqual(self.client.get(url, params={'version': 'new', 'uri': uri}).status_code, 404)
        self.assertEqual(self.client.get(url, params={'version': 'old', 'uri': uri.replace('http:', 'https:')}).status_code, 404)
        for params in ({}, {'version': 'old'}, {'uri': 'uri:a'}, {'version': ' ', 'uri': 'uri:a'}, {'version': 'old', 'uri': ' '}):
            self.assertEqual(self.client.get(url, params=params).status_code, 422)

    def test_pagination_and_exact_label(self):
        url = '/vocabularies/loc-languages/concepts'
        first = self.client.get(url, params={'version': 'old', 'q': 'Portuguese', 'limit': 1}).json()
        second = self.client.get(url, params={'version': 'old', 'q': 'Portuguese', 'limit': 1, 'offset': 1}).json()
        self.assertTrue(first['has_more'])
        self.assertFalse(second['has_more'])
        self.assertEqual([first['items'][0]['uri'], second['items'][0]['uri']], ['uri:a', 'uri:b'])
        all_items = self.client.get(url, params={'version': 'old'}).json()['items']
        self.assertEqual([item['uri'] for item in all_items], ['uri:a', 'uri:b', 'uri:c'])
        self.assertEqual(all_items[-1]['label'], 'uri:c')
        self.assertIsNone(all_items[-1]['label_lang'])


class VocabularyConceptOpenAPITest(unittest.TestCase):
    def test_contract(self):
        operation = app.openapi()['paths']['/vocabularies/{vocabulary_id}/concepts']['get']
        self.assertEqual(operation['responses']['200']['content']['application/json']['schema']['$ref'],
                         '#/components/schemas/VocabularyConceptList')
        self.assertIn('404', operation['responses'])
        self.assertIn('422', operation['responses'])

    def test_resolve_contract(self):
        operation = app.openapi()['paths']['/vocabularies/{vocabulary_id}/concepts/resolve']['get']
        self.assertEqual(operation['responses']['200']['content']['application/json']['schema']['$ref'],
                         '#/components/schemas/VocabularyConceptOption')
        self.assertIn('404', operation['responses'])
        self.assertIn('422', operation['responses'])
