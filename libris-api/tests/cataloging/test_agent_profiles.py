import unittest

from api.cataloging.schema.files import load_definition, list_definitions
from api.cataloging.schema.schemas import Profile
from api.cataloging.schema.import_profile import validate_definition
from api.cataloging.authorities.commands import CreateAgentCommand, AuthorityLabelInput, AuthorityIdentifierInput
from api.cataloging.authorities.validation import validate_agent_command


class AgentProfilesTests(unittest.TestCase):
    def test_profiles_validate_and_match_agent_domain(self):
        expected = {
            "agent-person": "http://id.loc.gov/ontologies/bibframe/Person",
            "agent-organization": "http://id.loc.gov/ontologies/bibframe/Organization",
        }
        for identifier, class_uri in expected.items():
            raw = load_definition("profiles", identifier, "1.0.0", entity_type="agent")
            validate_definition(raw)
            profile = Profile.model_validate(raw)
            self.assertEqual(profile.entity_type, "agent")
            self.assertEqual(profile.class_uri, class_uri)
            self.assertEqual(profile.fields["preferred_label"].min_occurs_on_publish, 1)
            self.assertEqual(profile.fields["preferred_label"].max_occurs, 1)
            self.assertEqual(profile.fields["content"].max_occurs, 1)
            self.assertIsNone(profile.fields["labels"].max_occurs)
            self.assertIsNone(profile.fields["identifiers"].max_occurs)
            self.assertEqual(profile.fields["labels"].fields["label"].min_occurs_on_publish, 1)
            self.assertEqual(profile.fields["identifiers"].fields["scheme"].min_occurs_on_publish, 1)
        self.assertEqual({p["id"] for p in list_definitions("profiles", entity_type="agent")}, set(expected))

    def test_minimal_person_and_organization_commands_validate(self):
        for class_uri in ("http://id.loc.gov/ontologies/bibframe/Person", "http://id.loc.gov/ontologies/bibframe/Organization"):
            command = CreateAgentCommand(preferred_label="Nome fictício", class_uri=class_uri)
            label, resolved_class, content = validate_agent_command(command)
            self.assertEqual(label, "Nome fictício")
            self.assertEqual(resolved_class, class_uri)
            self.assertEqual(content, {})

    def test_agent_payload_shape_accepts_variants_identifiers_and_partial_dates(self):
        command = CreateAgentCommand(
            preferred_label="Pessoa Exemplo", class_uri="http://id.loc.gov/ontologies/bibframe/Person",
            content={"birth_date": "1839", "nationality": ["brasileira"]},
            labels=(AuthorityLabelInput("P. Exemplo", "variant", "pt-BR"),),
            identifiers=(AuthorityIdentifierInput("ORCID", "0000-0002-1825-0097", "https://orcid.org/0000-0002-1825-0097"), AuthorityIdentifierInput("viaf", "123")),
        )
        _, _, content = validate_agent_command(command)
        self.assertEqual(content["birth_date"], "1839")
        self.assertEqual(command.identifiers[0].scheme, "ORCID")
        self.assertNotIn("preferred_label", content)


if __name__ == "__main__":
    unittest.main()
