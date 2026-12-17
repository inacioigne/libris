import unittest

from api.cataloging.schema.compatibility import (
    TemplateProfileCompatibilityError,
    validate_template_profile_compatibility,
)
from api.cataloging.schema.schemas import Profile, Template


def profile(entity_type="agent"):
    return Profile.model_validate({
        "schema_version": 1, "id": "agent-person", "version": "1.0.0",
        "label": "Person", "entity_type": entity_type, "class_uri": "urn:Person",
        "status": "published", "namespaces": {},
        "fields": {"name": {"label": "Name", "property_uri": "urn:name", "value_type": "literal"}},
    })


def template(entity_type="agent", bind="/name"):
    return Template.model_validate({
        "id": "person-default", "version": "1.0.0", "entity_type": entity_type,
        "profile": {"id": "agent-person", "version": "1.0.0"},
        "sections": [{"id": "main", "label": "Main", "order": 1,
                      "fields": [{"bind": bind, "label": "Name", "component": "text"}]}],
    })


class SchemaCompatibilityTests(unittest.TestCase):
    def test_matching_agent_profile_and_template(self):
        validate_template_profile_compatibility(template(), profile())

    def test_rejects_entity_type_mismatch_even_when_bind_exists(self):
        with self.assertRaises(TemplateProfileCompatibilityError):
            validate_template_profile_compatibility(template("work"), profile("agent"))

    def test_rejects_missing_bind_and_contradictory_reference(self):
        with self.assertRaises(TemplateProfileCompatibilityError):
            validate_template_profile_compatibility(template(bind="/missing"), profile())
        contradictory = template().model_copy(update={"profile_id": "different"})
        with self.assertRaises(TemplateProfileCompatibilityError):
            validate_template_profile_compatibility(contradictory, profile())


if __name__ == "__main__":
    unittest.main()
