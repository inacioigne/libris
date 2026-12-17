import unittest

from api.cataloging.authorities.commands import AuthorityIdentifierInput, AuthorityLabelInput, CreateAgentCommand
from api.cataloging.authorities.exceptions import AuthorityValidationError
from api.cataloging.authorities.validation import validate_agent_command


class AuthorityValidationTest(unittest.TestCase):
    def command(self, **kwargs):
        return CreateAgentCommand("  José Silva ", "http://example.org/Person", **kwargs)

    def test_validates_and_trims_preferred_label(self):
        self.assertEqual(validate_agent_command(self.command())[0], "José Silva")

    def test_empty_content_is_valid(self):
        self.assertEqual(validate_agent_command(self.command())[2], {})

    def test_duplicate_labels_after_normalization(self):
        with self.assertRaises(AuthorityValidationError) as error:
            validate_agent_command(self.command(labels=(AuthorityLabelInput("José"), AuthorityLabelInput("JOSE"))))
        self.assertEqual(error.exception.issues[0].code, "duplicate_label")

    def test_orcid_duplicate_after_normalization(self):
        with self.assertRaises(AuthorityValidationError):
            validate_agent_command(self.command(identifiers=(AuthorityIdentifierInput("ORCID", "0000-0002-1825-0097"),
                                                               AuthorityIdentifierInput("orcid", "0000000218250097"))))

    def test_rejects_non_json_content(self):
        with self.assertRaises(AuthorityValidationError):
            validate_agent_command(self.command(content={"bad": float("nan")}))
