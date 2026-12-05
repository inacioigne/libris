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
