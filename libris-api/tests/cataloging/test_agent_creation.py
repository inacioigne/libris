"""Testes unitários da validação dinâmica usando os profiles publicados reais."""
import json
import unittest
from pathlib import Path

from api.cataloging.authorities.creation import build_agent_command
from api.cataloging.authorities.exceptions import AuthorityValidationError
from api.cataloging.schema.document_validation import validate_document

ROOT = Path(__file__).parents[2] / "cataloging_profiles" / "agent" / "profiles"


class AgentCreationValidationTest(unittest.TestCase):
    def profile(self, name):
        return json.loads((ROOT / name / "1.0.0.json").read_text())

    def test_minimal_person_and_organization(self):
        for name, label in (("agent-person", "Maria Silva"), ("agent-organization", "Instituto")):
            profile = self.profile(name)
            command = build_agent_command(profile, {"preferred_label": label})
            self.assertEqual(command.preferred_label, label)
            self.assertEqual(command.content, {})
            self.assertEqual(command.class_uri, profile["class_uri"])

    def test_recursively_rejects_unknown_fields_and_protected_values(self):
        profile = self.profile("agent-person")
        issues = validate_document(profile, {"preferred_label": "Maria", "content": {"foundation_date": "1952"}})
        self.assertEqual([(item.code, item.field) for item in issues], [("unknown_field", "/data/content/foundation_date")])
        issues = validate_document(profile, {"preferred_label": "Maria", "labels": [{"label": "M", "id": "x"}]})
        self.assertEqual(issues[0].field, "/data/labels/0/id")

    def test_cardinality_and_nested_required_fields(self):
        profile = self.profile("agent-person")
        issues = validate_document(profile, {"preferred_label": ["Maria"], "identifiers": [{"scheme": "orcid"}]})
        fields = {issue.field for issue in issues}
        self.assertIn("/data/preferred_label", fields)
        self.assertIn("/data/identifiers/0/value", fields)

    def test_optional_empty_fields_are_removed_but_incomplete_records_fail(self):
        profile = self.profile("agent-person")
        command = build_agent_command(profile, {"preferred_label": "Maria", "sort_label": "", "content": {"given_name": ""}})
        self.assertIsNone(command.sort_label)
        self.assertEqual(command.content, {})
        command = build_agent_command(profile, {"preferred_label": "Maria", "content": {"occupation": ""}})
        self.assertEqual(command.content, {})
        with self.assertRaises(AuthorityValidationError):
            build_agent_command(profile, {"preferred_label": "Maria", "identifiers": [{"scheme": "", "value": ""}]})

    def test_cataloging_precision_for_partial_dates(self):
        profile = self.profile("agent-person")
        command = build_agent_command(profile, {"preferred_label": "Maria", "content": {"birth_date": "1839-06"}})
        self.assertEqual(command.content["birth_date"], "1839-06")


if __name__ == "__main__":
    unittest.main()
