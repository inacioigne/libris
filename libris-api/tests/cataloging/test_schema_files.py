import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from api.cataloging.schema.entities import EntityType
from api.cataloging.schema import files


class SchemaFilesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.patch = patch.object(files, "CATALOGING_ROOT", self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.legacy = patch.object(files, "_LEGACY_ROOT", False)
        self.legacy.start()
        self.addCleanup(self.legacy.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, entity, kind, identifier, version):
        folder = self.root / entity / kind / identifier
        folder.mkdir(parents=True, exist_ok=True)
        if kind == "profiles":
            value = {"schema_version": 1, "id": identifier, "version": version,
                     "label": identifier, "entity_type": entity, "class_uri": "urn:test:C",
                     "status": "published", "namespaces": {}, "fields": {}}
        else:
            value = {"id": identifier, "version": version, "entity_type": entity,
                     "label": identifier, "sections": []}
        (folder / f"{version}.json").write_text(json.dumps(value), encoding="utf-8")

    def test_global_listing_filter_and_numeric_latest(self):
        self.write("work", "profiles", "shared-work", "1.9.0")
        self.write("work", "profiles", "shared-work", "1.10.0")
        self.write("agent", "profiles", "agent-person", "1.0.0")
        self.write("agent", "templates", "person-default", "1.0.0")
        self.assertEqual(files.load_definition("profiles", "shared-work")["version"], "1.10.0")
        self.assertEqual(len(files.list_definitions("profiles")), 2)
        self.assertEqual([x["id"] for x in files.list_definitions("templates", entity_type=EntityType.AGENT)],
                         ["person-default"])

    def test_draft_requires_explicit_version(self):
        self.write("work", "templates", "example", "1.0.0")
        self.write("work", "templates", "example", "2.0.0")
        path = self.root / "work/templates/example/2.0.0.json"
        value = json.loads(path.read_text())
        value["status"] = "draft"
        path.write_text(json.dumps(value))
        self.assertEqual(files.load_definition("templates", "example")["version"], "1.0.0")
        self.assertEqual(files.list_definitions("templates")[0]["version"], "1.0.0")
        self.assertEqual(files.load_definition("templates", "example", "2.0.0")["status"], "draft")

    def test_unknown_identifier_and_invalid_kind(self):
        with self.assertRaises(files.DefinitionNotFound):
            files.load_definition("profiles", "missing")
        with self.assertRaises(ValueError):
            files.list_definitions("unknown")


if __name__ == "__main__":
    unittest.main()
