"""Testes do contrato e ordenação da resolução em lote."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from pydantic import ValidationError

from api.cataloging.authorities.router import resolve_agents_endpoint
from api.cataloging.authorities.schemas import AgentResolveRequest


class AgentResolutionTests(unittest.TestCase):
    def test_request_validation_and_limit(self):
        self.assertEqual(AgentResolveRequest(ids=[]).ids, [])
        self.assertEqual(len(AgentResolveRequest(ids=[uuid4() for _ in range(100)]).ids), 100)
        for body in ({}, {"ids": None}, {"ids": [None]}, {"ids": [], "extra": True},
                     {"ids": [str(uuid4()) for _ in range(101)]}):
            with self.subTest(body=body), self.assertRaises(ValidationError):
                AgentResolveRequest.model_validate(body)

    def test_preserves_first_occurrence_order_deduplicates_and_includes_inactive(self):
        a, b, missing = uuid4(), uuid4(), uuid4()
        refs = {
            a: SimpleNamespace(id=a, preferred_label="Pessoa", class_uri="urn:Person", status="active"),
            b: SimpleNamespace(id=b, preferred_label="Org", class_uri="urn:Organization", status="inactive"),
        }
        data = AgentResolveRequest(ids=[b, a, missing, b, a])
        session = SimpleNamespace()
        with patch("api.cataloging.authorities.router.service.resolve_agents", return_value=refs) as resolve:
            response = resolve_agents_endpoint(data, session, SimpleNamespace())
        self.assertEqual([item.id for item in response.items], [b, a])
        self.assertEqual(response.missing_ids, [missing])
        self.assertEqual([item.status for item in response.items], ["inactive", "active"])
        resolve.assert_called_once_with(session, [b, a, missing], include_inactive=True)

    def test_empty_request_skips_domain_query(self):
        with patch("api.cataloging.authorities.router.service.resolve_agents") as resolve:
            response = resolve_agents_endpoint(AgentResolveRequest(ids=[]), SimpleNamespace(), SimpleNamespace())
        self.assertEqual(response.items, [])
        self.assertEqual(response.missing_ids, [])
        resolve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
