import json
import unittest
from pathlib import Path

from api.cataloging.schema.compatibility import validate_template_profile_compatibility
from api.cataloging.schema.files import load_definition
from api.cataloging.schema.schemas import Profile, Template, TemplateField


ROOT = Path(__file__).resolve().parents[2] / "cataloging_profiles" / "agent"
COMPONENTS = {"text", "textarea", "select", "group"}


def fields(template):
    for section in template["sections"]:
        yield from section["fields"]


class AgentTemplatesTests(unittest.TestCase):
    def test_work_monograph_initial_rows_is_presentation_metadata(self):
        from api.cataloging.schema.files import CATALOGING_ROOT

        path = CATALOGING_ROOT / "work" / "templates" / "work-monograph" / "1.1.0.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        template = Template.model_validate(raw)
        group = next(field for field in fields(raw) if field["component"] == "group")
        self.assertEqual(group["initialRows"], 1)
        self.assertEqual(template.version, "1.1.0")
        self.assertEqual(TemplateField(label="Grupo", component="group", initialRows=0).initialRows, 0)
        for invalid in (-1, 1.5, True):
            with self.assertRaises(ValueError):
                TemplateField(label="Grupo", component="group", initialRows=invalid)

    def test_templates_validate_compatibility_and_bind_to_exact_profile(self):
        expected = {"person-default": "agent-person", "person-quick": "agent-person", "organization-default": "agent-organization", "organization-quick": "agent-organization"}
        for identifier, profile_id in expected.items():
            raw = load_definition("templates", identifier, "1.0.0", entity_type="agent")
            template = Template.model_validate(raw)
            profile = Profile.model_validate(load_definition("profiles", profile_id, "1.0.0", entity_type="agent"))
            validate_template_profile_compatibility(template, profile)
            self.assertEqual(template.profile.id, profile_id)
            self.assertEqual(template.profile.version, "1.0.0")
            self.assertEqual(template.entity_type, "agent")
            all_fields = list(fields(raw))
            self.assertTrue(all(field["component"] in COMPONENTS for field in all_fields))
            self.assertTrue(all(field["bind"] != "/content" for field in all_fields))
            self.assertTrue(any(field["bind"] == "/preferred_label" for field in all_fields))
        self.assertEqual(len(list(ROOT.glob("templates/*/1.0.0.json"))), 4)

    def test_lists_and_profile_classes_are_not_interchangeable(self):
        self.assertEqual({x["id"] for x in __import__("api.cataloging.schema.files", fromlist=["list_definitions"]).list_definitions("templates", entity_type="agent")}, {"person-default", "person-quick", "organization-default", "organization-quick"})
        profile = Profile.model_validate(load_definition("profiles", "agent-person", entity_type="agent"))
        wrong = Template.model_validate(load_definition("templates", "organization-default", entity_type="agent"))
        with self.assertRaises(ValueError):
            validate_template_profile_compatibility(wrong, profile)

    def test_definitions_are_valid_json_and_versions_match_paths(self):
        for path in ROOT.glob("**/*.json"):
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(path.stem, raw["version"])
            self.assertEqual(path.parent.name, raw["id"])


if __name__ == "__main__":
    unittest.main()
