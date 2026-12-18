"""Testes de contrato para a consulta consultiva de correspondências."""
import unittest
from pydantic import ValidationError

from api.cataloging.authorities.schemas import AgentMatchRequest


class AgentMatchContractTest(unittest.TestCase):
    def test_partial_document_and_limit_defaults(self):
        request = AgentMatchRequest(profile_id="agent-person", profile_version="1.0.0", data={"preferred_label": "Maria"})
        self.assertEqual(request.limit, 10)
        self.assertIsNone(request.exclude_id)

    def test_limit_is_bounded(self):
        for limit in (0, 51):
            with self.subTest(limit=limit), self.assertRaises(ValidationError):
                AgentMatchRequest(profile_id="agent-person", profile_version="1.0.0", data={"preferred_label": "Maria"}, limit=limit)

    def test_unknown_envelope_properties_are_rejected(self):
        with self.assertRaises(ValidationError):
            AgentMatchRequest(profile_id="agent-person", profile_version="1.0.0", data={"preferred_label": "Maria"}, force=True)


if __name__ == "__main__":
    unittest.main()
