"""Persistência dos profiles; os contratos HTTP do schema estão em test_schema_router."""
import os
import unittest
from copy import deepcopy

from sqlalchemy.orm import Session

from api.cataloging.schema.import_profile import import_profile
from api.cataloging.schema.models import CatalogingProfile, CatalogingProfileVersion
from api.database import engine


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class ProfileImportTest(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection)
        self.definition = {
            "schema_version": 1, "id": "agent-test-person", "version": "1.0.0",
            "label": "Pessoa de teste", "entity_type": "agent", "class_uri": "urn:Person",
            "status": "published", "namespaces": {},
            "fields": {"name": {"label": "Nome", "property_uri": "urn:name", "value_type": "literal"}},
        }

    def tearDown(self):
        self.session.close()
        self.transaction.rollback()
        self.connection.close()

    def test_draft_import_does_not_promote(self):
        import_profile(self.session, self.definition)
        draft = deepcopy(self.definition)
        draft.update(version="3.0.0", status="draft")
        import_profile(self.session, draft)
        import_profile(self.session, draft)
        self.assertEqual(self.session.get(CatalogingProfile, draft["id"]).recommended_version, "1.0.0")
        self.assertIsNotNone(self.session.get(CatalogingProfileVersion, (draft["id"], "3.0.0")))

    def test_import_is_idempotent_versions_immutable_and_recommended_numeric(self):
        import_profile(self.session, self.definition)
        import_profile(self.session, deepcopy(self.definition))
        newer = deepcopy(self.definition)
        newer.update(version="1.10.0", label="Pessoa de teste v1.10")
        import_profile(self.session, newer)
        profile = self.session.get(CatalogingProfile, "agent-test-person")
        self.assertEqual(profile.entity_type, "agent")
        self.assertEqual(profile.recommended_version, "1.10.0")
        self.assertIsNotNone(self.session.get(CatalogingProfileVersion, ("agent-test-person", "1.0.0")))
        changed = deepcopy(self.definition)
        changed["label"] = "Alterada"
        with self.assertRaises(ValueError):
            import_profile(self.session, changed)
        changed = deepcopy(self.definition)
        changed["entity_type"] = "work"
        with self.assertRaises(ValueError):
            import_profile(self.session, changed)


if __name__ == "__main__":
    unittest.main()
