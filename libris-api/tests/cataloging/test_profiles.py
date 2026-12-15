"""Integração: defina LIBRIS_TEST_DATABASE=1 e use um banco de teste migrado."""
import os
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from api.database import engine, get_session
from api.main import app
from sqlalchemy.orm import Session


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class ProfileListTest(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection)
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)
        self.connection.execute(text("""
            INSERT INTO cataloging_profiles (id, entity_type) VALUES
              ('bibframe-work-default', 'work'), ('work-unrecommended', 'work'),
              ('instance-a', 'instance'), ('item-a', 'item')
        """))
        self.connection.execute(text("""
            INSERT INTO cataloging_profile_versions (profile_id, version, definition) VALUES
              ('bibframe-work-default', '1.0.0', '{"label":"Obra — monografia"}'),
              ('bibframe-work-default', '2.0.0', '{"label":"Nova obra"}'),
              ('instance-a', '1.0.0', '{"label":"Instância"}'),
              ('item-a', '1.0.0', '{"label":"Exemplar"}'),
              ('work-unrecommended', '1.0.0', '{"label":"Sem recomendação"}')
        """))
        self.connection.execute(text("""
            UPDATE cataloging_profiles SET recommended_version = '1.0.0'
            WHERE id != 'work-unrecommended'
        """))

    def tearDown(self):
        app.dependency_overrides.clear()
        self.session.close()
        self.transaction.rollback()
        self.connection.close()

    def test_work_and_recommended_version(self):
        response = self.client.get('/cataloging-profiles?entity_type=work')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"items": [{"id": "bibframe-work-default", "entity_type": "work", "label": "Obra — monografia", "recommended_version": "1.0.0"}]})

    def test_all_sorted_and_invalid(self):
        response = self.client.get('/cataloging-profiles')
        self.assertEqual([item['id'] for item in response.json()['items']], ['instance-a', 'item-a', 'bibframe-work-default'])
        self.assertEqual(self.client.get('/cataloging-profiles?entity_type=bad').status_code, 422)
        self.connection.execute(text("UPDATE cataloging_profiles SET recommended_version = NULL WHERE entity_type = 'item'"))
        self.assertEqual(self.client.get('/cataloging-profiles?entity_type=item').json(), {'items': []})

    def test_invalid_labels_and_cross_profile_reference(self):
        for definition in ('{}', '{"label": 42}', '{"label": "  "}'):
            with self.subTest(definition=definition):
                with self.assertRaises(DBAPIError):
                    with self.connection.begin_nested():
                        self.connection.execute(text("INSERT INTO cataloging_profile_versions VALUES ('work-unrecommended', 'bad', CAST(:definition AS jsonb))"), {'definition': definition})
                        self.connection.execute(text("UPDATE cataloging_profiles SET recommended_version='bad' WHERE id='work-unrecommended'"))
        with self.assertRaises(DBAPIError):
            with self.connection.begin_nested():
                self.connection.execute(text("UPDATE cataloging_profiles SET recommended_version='2.0.0' WHERE id='instance-a'"))


class ProfileOpenAPITest(unittest.TestCase):
    def test_query_enum_and_response(self):
        operation = app.openapi()['paths']['/cataloging-profiles']['get']
        self.assertIn('200', operation['responses'])
        self.assertEqual(operation['parameters'][0]['name'], 'entity_type')
        self.assertEqual(operation['parameters'][0]['schema']['anyOf'][0]['enum'], ['work', 'instance', 'item'])


class ProfileVersionOpenAPITest(unittest.TestCase):
    def test_responses(self):
        operation = app.openapi()['paths']['/cataloging-profiles/{profile_id}/versions/{version}']['get']
        self.assertIn('200', operation['responses'])
        self.assertIn('404', operation['responses'])


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class ProfileVersionTest(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        self.definition = json.loads((Path(__file__).parents[2] / 'cataloging_profiles/bibframe-work-default/1.0.0.json').read_text())
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection)
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.session.close()
        self.transaction.rollback()
        self.connection.close()

    def test_import_and_exact_versions(self):
        from copy import deepcopy
        from api.cataloging.profiles.import_profile import import_profile
        from api.cataloging.profiles.models import CatalogingProfile
        import_profile(self.session, self.definition)
        import_profile(self.session, deepcopy(self.definition))
        second = deepcopy(self.definition)
        second['version'] = '2.0.0'
        second['label'] = 'Nova versão'
        import_profile(self.session, second)
        profile = self.session.get(CatalogingProfile, self.definition['id'])
        profile.recommended_version = '2.0.0'
        self.session.flush()
        path = '/cataloging-profiles/bibframe-work-default/versions/'
        first_response = self.client.get(path + '1.0.0')
        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(first_response.json(), self.definition)
        self.assertTrue(first_response.json()['sections'][0]['fields'][0]['fields'])
        self.assertEqual(first_response.json()['sections'][2]['fields'][0]['lookup']['id'], 'loc-languages')
        self.assertEqual(self.client.get(path + '2.0.0').json(), second)
        self.assertEqual(self.client.get(path + 'missing').status_code, 404)
        self.assertEqual(self.client.get('/cataloging-profiles/missing/versions/1.0.0').status_code, 404)
        modified = deepcopy(self.definition)
        modified['label'] = 'Alterada'
        with self.assertRaises(ValueError):
            import_profile(self.session, modified)
        self.assertEqual(self.client.get(path + '1.0.0').json(), self.definition)
        modified['entity_type'] = 'item'
        with self.assertRaises(ValueError):
            import_profile(self.session, modified)
