"""Testa protocolo de sucesso do endpoint sem Keycloak ou PostgreSQL externo."""
import unittest
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import patch

from fastapi import HTTPException, Response
from pydantic import ValidationError

from api.cataloging.authorities.router import create_agent_endpoint, search_agents_endpoint
from api.cataloging.authorities.schemas import AgentCreateRequest, AgentSearchResult


class AgentRouterTest(unittest.TestCase):
    def setUp(self):
        self.user = SimpleNamespace(id=uuid4())
        self.authority_id = uuid4()
        self.agent = SimpleNamespace(class_uri="http://id.loc.gov/ontologies/bibframe/Person", profile_id=None, profile_version=None)
        self.authority = SimpleNamespace(id=self.authority_id, preferred_label="Maria", status="active", current_revision=1, agent=self.agent)
        self.session = SimpleNamespace(flush=lambda: None, commit=lambda: None, rollback=lambda: None)

    def test_created_response_and_profile_binding(self):
        with patch("api.cataloging.authorities.router.resolve_agent_profile", return_value=(None, {"class_uri": self.agent.class_uri})), \
             patch("api.cataloging.authorities.router.build_agent_command", return_value=object()), \
             patch("api.cataloging.authorities.router.service.create_agent", return_value=self.authority) as create:
            response = Response()
            result = create_agent_endpoint(AgentCreateRequest(profile_id="agent-person", profile_version="1.0.0", data={"preferred_label": "Maria"}), response, self.session, self.user)
        self.assertEqual(result.id, self.authority_id)
        self.assertEqual(response.headers["location"], f"/authorities/agents/{self.authority_id}")
        self.assertEqual(response.headers["etag"], '"1"')
        self.assertEqual(result.class_uri, self.agent.class_uri)
        self.assertEqual((self.agent.profile_id, self.agent.profile_version), ("agent-person", "1.0.0"))
        self.assertEqual(create.call_args.kwargs["user_id"], self.user.id)

    def test_request_envelope_rejects_unspecified_profile_version(self):
        with self.assertRaises(ValidationError):
            AgentCreateRequest(profile_id="agent-person", data={"preferred_label": "Maria"})

    def test_search_rejects_blank_query_and_unpaired_identifier_parameters(self):
        for values in (
            {"q": "   "}, {"scheme": "orcid"}, {"identifier": "123"},
        ):
            with self.subTest(values=values), self.assertRaises(HTTPException) as error:
                search_agents_endpoint(
                    q=values.get("q"), class_uri=None, profile_id=None,
                    scheme=values.get("scheme"), identifier=values.get("identifier"),
                    status_filter="active", limit=20, offset=0, session=self.session, current_user=self.user,
                )
            self.assertEqual(error.exception.status_code, 422)

    def test_search_uses_shared_search_service_and_auth_user_is_not_a_filter(self):
        result = AgentSearchResult(items=[], total=0, limit=20, offset=0)
        with patch("api.cataloging.authorities.router.search_agents", return_value=result) as search:
            response = search_agents_endpoint(
                q="  José   Silva ", class_uri=None, profile_id=None, scheme=None,
                identifier=None, status_filter="active", limit=20, offset=0,
                session=self.session, current_user=self.user,
            )
        self.assertIs(response, result)
        self.assertEqual(search.call_args.kwargs["q"], "José Silva")
        self.assertNotIn("user_id", search.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
