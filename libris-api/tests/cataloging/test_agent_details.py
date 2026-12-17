"""Testes do DTO de consulta individual de agentes."""
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi import Response

from api.cataloging.authorities.router import get_agent_endpoint
from api.cataloging.authorities.serialization import agent_detail


class AgentDetailTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.id = uuid4()
        self.label_ids = [uuid4(), uuid4()]
        self.authority = SimpleNamespace(
            id=self.id, type="agent", preferred_label="Silva, Maria", status="inactive",
            current_revision=4, created_at=self.now, updated_at=self.now,
            agent=SimpleNamespace(class_uri="urn:Person", profile_id=None, profile_version=None,
                                  sort_label="Silva, Maria", content={"given_name": "Maria"}),
            labels=[
                SimpleNamespace(id=self.label_ids[1], label="Maria Silva", label_type="variant", language="pt-BR", normalized_label="hidden"),
                SimpleNamespace(id=self.label_ids[0], label="M. Silva", label_type="abbreviated", language=None, normalized_label="hidden"),
            ],
            identifiers=[SimpleNamespace(id=uuid4(), scheme="local", value="ID-1", uri=None, normalized_value="hidden")],
        )

    def test_serialization_is_explicit_deterministic_and_uses_persisted_values(self):
        result = agent_detail(self.authority)
        payload = result.model_dump(mode="json")
        self.assertEqual(payload["status"], "inactive")
        self.assertIsNone(payload["profile_id"])
        self.assertEqual([item.label for item in result.data.labels], ["M. Silva", "Maria Silva"])
        self.assertEqual(result.data.identifiers[0].value, "ID-1")
        serialized = str(payload)
        for excluded in ("normalized_label", "normalized_value", "normalized_preferred_label", str(self.label_ids[0])):
            self.assertNotIn(excluded, serialized)

    def test_endpoint_sets_matching_etag_and_requests_inactive_records(self):
        response = Response()
        with patch("api.cataloging.authorities.router.service.get_agent", return_value=self.authority) as get_agent:
            result = get_agent_endpoint(self.id, response, SimpleNamespace(), SimpleNamespace())
        self.assertEqual(response.headers["ETag"], '"4"')
        self.assertEqual(result.current_revision, 4)
        self.assertEqual(get_agent.call_args.kwargs, {"include_inactive": True})


if __name__ == "__main__":
    unittest.main()
