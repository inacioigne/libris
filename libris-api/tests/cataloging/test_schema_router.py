import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import app
from api.cataloging.schema import files


class SchemaRouterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.root_patch = patch.object(files, "CATALOGING_ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.legacy_patch = patch.object(files, "_LEGACY_ROOT", False)
        self.legacy_patch.start()
        self.addCleanup(self.legacy_patch.stop)
        self.client = TestClient(app)
        profile_dir = self.root / "agent/profiles/agent-person"
        profile_dir.mkdir(parents=True)
        self.profile = {"schema_version": 1, "id": "agent-person", "version": "1.0.0",
                        "label": "Person", "entity_type": "agent", "class_uri": "urn:Person",
                        "status": "published", "namespaces": {}, "fields": {}}
        (profile_dir / "1.0.0.json").write_text(json.dumps(self.profile), encoding="utf-8")
        template_dir = self.root / "agent/templates/person-default"
        template_dir.mkdir(parents=True)
        self.template = {"id": "person-default", "version": "1.0.0", "entity_type": "agent",
                         "profile": {"id": "agent-person", "version": "1.0.0"}, "sections": []}
        (template_dir / "1.0.0.json").write_text(json.dumps(self.template), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_global_filtered_and_exact_routes(self):
        self.assertEqual(self.client.get("/schema/profiles?entity_type=agent").json()["items"][0]["id"],
                         "agent-person")
        self.assertEqual(self.client.get("/schema/profiles?entity_type=item").json(), {"items": []})
        self.assertEqual(self.client.get("/schema/templates?entity_type=agent").json(), [self.template])
        self.assertEqual(self.client.get("/schema/templates/person-default/versions/1.0.0").status_code, 200)
        self.assertEqual(self.client.get("/schema/profiles/missing").status_code, 404)
        self.assertEqual(self.client.get("/schema/profiles?entity_type=bad").status_code, 422)

    def test_openapi_entity_enum_contains_agent(self):
        schema = app.openapi()
        enums = [item.get("enum", []) for item in schema["components"]["schemas"].values()]
        self.assertTrue(any("agent" in values for values in enums))


if __name__ == "__main__":
    unittest.main()
