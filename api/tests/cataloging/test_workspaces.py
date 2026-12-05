import unittest
from unittest.mock import Mock
from datetime import datetime, timedelta, timezone

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from api.auth import get_jwks_client, Identity
from jwt.exceptions import PyJWKClientConnectionError
from uuid import UUID

from fastapi.testclient import TestClient

from api.database import get_session
from api.main import app
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision


class CreateWorkspaceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.session = Mock()
        app.dependency_overrides[get_session] = lambda: self.session
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        jwks = Mock()
        jwks.get_signing_key_from_jwt.return_value.key = self.key.public_key()
        app.dependency_overrides[get_jwks_client] = lambda: jwks
        self.token = self.make_token()
        self.client = TestClient(app, headers={"Authorization": f"Bearer {self.token}"})
        self.addCleanup(app.dependency_overrides.clear)

    def make_token(self, **overrides):
        claims = {"iss": "http://localhost:8080/realms/libris", "sub": "user-123",
                  "aud": "libris-api", "typ": "Bearer", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}
        claims.update(overrides)
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "test"})

    def test_rejected_tokens_do_not_create_workspaces(self):
        tokens = [None, "invalid", self.make_token(exp=datetime.now(timezone.utc) - timedelta(seconds=1)),
                  self.make_token(aud="other"), self.make_token(iss="http://other"),
                  self.make_token(typ="ID"), self.make_token(sub="")]
        for token in tokens:
            with self.subTest(token=token):
                headers = {"Authorization": f"Bearer {token}"} if token else {"Authorization": ""}
                response = self.client.post("/bibliographic/workspaces", json={}, headers=headers)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.session.add.assert_not_called()
        self.session.commit.assert_not_called()

    def test_unavailable_provider_fails_closed(self):
        jwks = Mock()
        jwks.get_signing_key_from_jwt.side_effect = PyJWKClientConnectionError("internal detail")
        app.dependency_overrides[get_jwks_client] = lambda: jwks
        response = self.client.post("/bibliographic/workspaces", json={})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("internal detail", response.text)
        self.session.add.assert_not_called()
        self.session.commit.assert_not_called()

    def test_creates_incomplete_workspace(self) -> None:
        data = {"title": "Uma obra", "language": None}
        response = self.client.post("/bibliographic/workspaces", json=data)
        self.assertEqual(response.status_code, 201)
        workspace_id = UUID(response.json()["id"])
        self.assertEqual(response.headers["location"], f"/bibliographic/workspaces/{workspace_id}")
        self.assertEqual(response.headers["etag"], '"1"')
        workspace, revision = (call.args[0] for call in self.session.add.call_args_list)
        self.assertIsInstance(workspace, Workspace)
        self.assertIsInstance(revision, WorkspaceRevision)
        self.assertEqual(workspace.id, workspace_id)
        self.assertEqual(revision.workspace_id, workspace_id)
        self.assertEqual(revision.content, data)
        expected = Identity("http://localhost:8080/realms/libris", "user-123").id
        self.assertEqual(workspace.owner_id, expected)
        self.assertEqual(revision.author_id, expected)
        self.session.commit.assert_called_once()

    def test_empty_workspaces_get_distinct_ids(self) -> None:
        first = self.client.post("/bibliographic/workspaces", json={})
        second = self.client.post("/bibliographic/workspaces", json={})
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(first.json()["id"], second.json()["id"])

    def test_rejects_non_object_body(self) -> None:
        response = self.client.post("/bibliographic/workspaces", json=["invalid"])
        self.assertEqual(response.status_code, 422)
        self.session.add.assert_not_called()

    def test_update_uses_authenticated_author(self) -> None:
        from uuid import uuid4
        workspace_id = uuid4()
        self.session.scalar.return_value = Workspace(id=workspace_id, owner_id="old", state="open", current_revision=1)
        self.session.scalars.return_value.all.return_value = []
        response = self.client.put(f"/bibliographic/workspaces/{workspace_id}", json={}, headers={"If-Match": '"1"'})
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.session.add.call_args.args[0].author_id,
                         Identity("http://localhost:8080/realms/libris", "user-123").id)
        self.session.reset_mock()
        response = self.client.put(f"/bibliographic/workspaces/{workspace_id}", json={},
                                   headers={"If-Match": '"1"', "Authorization": ""})
        self.assertEqual(response.status_code, 401)
        self.session.add.assert_not_called()


class WorkspaceServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        from uuid import uuid4
        self.id = uuid4()
        self.session = Mock()
        self.workspace = Workspace(id=self.id, owner_id="anonymous", state="open", current_revision=1)
        self.session.scalar.return_value = self.workspace
        self.session.scalars.return_value.all.return_value = []

    def test_update_creates_new_revision(self) -> None:
        from api.cataloging.workspaces import service
        revision = service.update(self.session, self.id, {"title": "Novo"}, '"1"', "oidc:test")
        self.assertEqual(revision, 2)
        saved = self.session.add.call_args.args[0]
        self.assertEqual((saved.revision_no, saved.content), (2, {"title": "Novo"}))
        self.assertEqual(saved.author_id, "oidc:test")
        self.session.commit.assert_called_once()

    def test_stale_update_is_rejected(self) -> None:
        from fastapi import HTTPException
        from api.cataloging.workspaces import service
        with self.assertRaises(HTTPException) as error:
            service.update(self.session, self.id, {}, '"2"', "oidc:test")
        self.assertEqual(error.exception.status_code, 412)
        self.session.commit.assert_not_called()

    def test_missing_precondition_is_rejected(self) -> None:
        from fastapi import HTTPException
        from api.cataloging.workspaces import service
        with self.assertRaises(HTTPException) as error:
            service.update(self.session, self.id, {}, None, "oidc:test")
        self.assertEqual(error.exception.status_code, 428)
        self.session.scalar.assert_not_called()


class WorkspaceContractTest(unittest.TestCase):
    def test_openapi_exposes_workspace_routes(self) -> None:
        paths = app.openapi()["paths"]
        self.assertIn("security", paths["/bibliographic/workspaces"]["post"])
        self.assertIn("security", paths["/bibliographic/workspaces/{workspace_id}"]["put"])
        self.assertIn("/bibliographic/workspaces", paths)
        self.assertIn("/bibliographic/workspaces/{workspace_id}", paths)
        self.assertNotIn("/bibliographic/drafts", paths)

    def test_legacy_storage_mapping_preserves_existing_data(self) -> None:
        from api.cataloging.workspaces.models import Workspace, WorkspaceRevision, WorkspaceRevisionProfile
        self.assertEqual(Workspace.__tablename__, "workspaces")
        self.assertEqual(WorkspaceRevision.__table__.c.draft_id.name, "draft_id")
        self.assertEqual(WorkspaceRevisionProfile.__table__.c.draft_id.name, "draft_id")
