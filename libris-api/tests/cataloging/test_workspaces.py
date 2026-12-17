import unittest
import os
from unittest.mock import Mock
from datetime import datetime, timedelta, timezone

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from api.auth import get_jwks_client, authenticated_identity
from jwt.exceptions import PyJWKClientConnectionError
from uuid import UUID, uuid4
from fastapi import Depends
from api.users.models import User

from fastapi.testclient import TestClient

from api.database import get_session
from api.users.dependencies import get_current_user
from api.main import app
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision, WorkspaceRevisionProfile


BINDING = {"entity_key": "$", "profile_id": "bibframe-work-default", "profile_version": "1.0.0"}

def payload(content):
    return {"content": content, "profiles": [BINDING]}


class CreateWorkspaceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.session = Mock()
        self.user = User(id=uuid4(), display_name="Teste")
        app.dependency_overrides[get_current_user] = lambda identity=Depends(authenticated_identity): self.user
        from types import SimpleNamespace
        self.session.get.side_effect = lambda model, key: SimpleNamespace(entity_type="work")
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

    def test_list_requires_valid_token_and_valid_pagination(self):
        for token in ("", "Bearer invalid"):
            response = self.client.get("/bibliographic/workspaces", headers={"Authorization": token})
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.headers["www-authenticate"], "Bearer")
        for query in ("limit=0", "limit=101", "limit=bad", "offset=-1", "offset=bad"):
            self.assertEqual(self.client.get(f"/bibliographic/workspaces?{query}").status_code, 422)
        self.session.execute.assert_not_called()

    def test_unavailable_provider_fails_closed(self):
        jwks = Mock()
        jwks.get_signing_key_from_jwt.side_effect = PyJWKClientConnectionError("internal detail")
        app.dependency_overrides[get_jwks_client] = lambda: jwks
        response = self.client.post("/bibliographic/workspaces", json=payload({}))
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("internal detail", response.text)
        self.session.add.assert_not_called()
        self.session.commit.assert_not_called()

    def test_create_from_template(self):
        missing = self.client.post("/bibliographic/workspaces", json={
            "content": {}, "profiles": [{**BINDING}],
            "template_id": "absent", "template_version": "1.0.0",
        })
        self.assertEqual(missing.status_code, 422)
        self.session.add.assert_not_called()

        created = self.client.post("/bibliographic/workspaces", json={
            "content": {}, "profiles": [{**BINDING, "profile_version": "2.0.0"}],
            "template_id": "monograph", "template_version": "1.0.0",
        })
        self.assertEqual(created.status_code, 201)
        _, revision, binding = (call.args[0] for call in self.session.add.call_args_list)
        self.assertEqual(revision.content, {})
        self.assertEqual((binding.profile_id, binding.profile_version),
                         (BINDING["profile_id"], "2.0.0"))

    def test_creates_incomplete_workspace(self) -> None:
        data = {"title": "Uma obra", "language": None}
        response = self.client.post("/bibliographic/workspaces", json=payload(data))
        self.assertEqual(response.status_code, 201)
        workspace_id = UUID(response.json()["id"])
        self.assertEqual(response.headers["location"], f"/bibliographic/workspaces/{workspace_id}")
        self.assertEqual(response.headers["etag"], '"1"')
        workspace, revision, binding = (call.args[0] for call in self.session.add.call_args_list)
        self.assertIsInstance(binding, WorkspaceRevisionProfile)
        self.assertEqual((binding.entity_key, binding.profile_id, binding.profile_version), ("$", BINDING["profile_id"], "1.0.0"))
        self.assertIsInstance(workspace, Workspace)
        self.assertIsInstance(revision, WorkspaceRevision)
        self.assertEqual(workspace.id, workspace_id)
        self.assertEqual(revision.workspace_id, workspace_id)
        self.assertEqual(revision.content, data)
        expected = self.user.id
        self.assertEqual(workspace.owner_id, expected)
        self.assertEqual(revision.author_id, expected)
        self.session.commit.assert_called_once()

    def test_empty_workspaces_get_distinct_ids(self) -> None:
        first = self.client.post("/bibliographic/workspaces", json=payload({}))
        second = self.client.post("/bibliographic/workspaces", json=payload({}))
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(first.json()["id"], second.json()["id"])

    def test_requires_valid_profile_binding(self):
        for data in ({}, {"content": {}, "profiles": []},
                     {"content": {}, "profiles": [{**BINDING, "entity_key": "other"}]},
                     {"content": {}, "profiles": [BINDING, BINDING]}):
            with self.subTest(data=data):
                self.assertEqual(self.client.post("/bibliographic/workspaces", json=data).status_code, 422)
        self.session.add.assert_not_called()

    def test_rejects_missing_or_incompatible_profile(self):
        from types import SimpleNamespace
        for result in (None, SimpleNamespace(entity_type="instance")):
            self.session.get.return_value = result
            self.session.get.side_effect = None
            self.assertEqual(self.client.post("/bibliographic/workspaces", json=payload({})).status_code, 422)
        self.session.add.assert_not_called()
        self.session.commit.assert_not_called()

    def test_rejects_non_object_body(self) -> None:
        response = self.client.post("/bibliographic/workspaces", json=["invalid"])
        self.assertEqual(response.status_code, 422)
        self.session.add.assert_not_called()

    def test_update_uses_authenticated_author(self) -> None:
        from uuid import uuid4
        workspace_id = uuid4()
        self.session.scalar.return_value = Workspace(id=workspace_id, owner_id=self.user.id, state="open", current_revision=1)
        self.session.scalars.return_value.all.return_value = []
        response = self.client.put(f"/bibliographic/workspaces/{workspace_id}", json={}, headers={"If-Match": '"1"'})
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.session.add.call_args.args[0].author_id,
                         self.user.id)
        self.session.reset_mock()
        response = self.client.put(f"/bibliographic/workspaces/{workspace_id}", json={},
                                   headers={"If-Match": '"1"', "Authorization": ""})
        self.assertEqual(response.status_code, 401)
        self.session.add.assert_not_called()


class WorkspaceServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        from uuid import uuid4
        self.id = uuid4()
        self.user_id = uuid4()
        self.session = Mock()
        self.workspace = Workspace(id=self.id, owner_id=self.user_id, state="open", current_revision=1)
        self.session.scalar.return_value = self.workspace
        self.session.scalars.return_value.all.return_value = []

    def test_update_creates_new_revision(self) -> None:
        from api.cataloging.workspaces import service
        revision = service.update(self.session, self.id, {"title": "Novo"}, '"1"', self.user_id)
        self.assertEqual(revision, 2)
        saved = self.session.add.call_args.args[0]
        self.assertEqual((saved.revision_no, saved.content), (2, {"title": "Novo"}))
        self.assertEqual(saved.author_id, self.user_id)
        self.session.commit.assert_called_once()

    def test_stale_update_is_rejected(self) -> None:
        from fastapi import HTTPException
        from api.cataloging.workspaces import service
        with self.assertRaises(HTTPException) as error:
            service.update(self.session, self.id, {}, '"2"', self.user_id)
        self.assertEqual(error.exception.status_code, 412)
        self.session.commit.assert_not_called()

    def test_missing_precondition_is_rejected(self) -> None:
        from fastapi import HTTPException
        from api.cataloging.workspaces import service
        with self.assertRaises(HTTPException) as error:
            service.update(self.session, self.id, {}, None, self.user_id)
        self.assertEqual(error.exception.status_code, 428)
        self.session.scalar.assert_not_called()

    def test_delete_rejects_missing_and_published(self):
        from fastapi import HTTPException
        from api.cataloging.workspaces import service
        for workspace, status in ((None, 404), (self.workspace, 409)):
            self.workspace.state = 'published'
            self.session.scalar.return_value = workspace
            with self.assertRaises(HTTPException) as error:
                service.delete(self.session, self.id, self.user_id)
            self.assertEqual(error.exception.status_code, status)
        self.session.execute.assert_not_called()
        self.session.commit.assert_not_called()

    def test_delete_removes_children_and_workspace(self):
        from api.cataloging.workspaces import service
        service.delete(self.session, self.id, self.user_id)
        self.assertEqual(self.session.execute.call_count, 2)
        self.session.delete.assert_called_once_with(self.workspace)
        self.session.commit.assert_called_once()

    def test_main_title_handles_single_occurrences_and_incomplete_content(self):
        from api.cataloging.workspaces.publication import main_title
        for content, expected in (
            ({}, None),
            ({"title": {"main_title": "Dom Casmurro"}}, "Dom Casmurro"),
            ({"title": [{"main_title": ["Dom Casmurro"]}]}, "Dom Casmurro"),
            ({"title": None}, None),
            ({"title": "inválido"}, None),
            ({"title": {"main_title": "  "}}, None),
            ({"title": {"main_title": 42}}, None),
        ):
            with self.subTest(content=content):
                self.assertEqual(main_title(content), expected)

    def test_authors_extract_agent_references_from_contributions(self):
        from api.cataloging.workspaces.publication import authors
        self.assertEqual(authors({"contributions": [
            {"agent": "authority-1"}, {"agent": ["authority-2"]},
            {"agent": "authority-1"}, {"agent": {"id": "bad"}}, None,
        ]}), ["authority-1", "authority-2"])
        self.assertEqual(authors({"contributions": {"agent": "authority-3"}}), ["authority-3"])
        self.assertEqual(authors({}), [])


class WorkspaceContractTest(unittest.TestCase):
    def test_openapi_exposes_workspace_routes(self) -> None:
        paths = app.openapi()["paths"]
        self.assertIn("security", paths["/bibliographic/workspaces"]["post"])
        operation = paths["/bibliographic/workspaces"]["get"]
        self.assertIn("security", operation)
        self.assertEqual(operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
                         "#/components/schemas/WorkspaceList")
        self.assertIn("WorkspaceSummary", app.openapi()["components"]["schemas"])
        components = app.openapi()["components"]["schemas"]
        self.assertIn("UserSummary", components)
        self.assertIn("UserSummary", str(components["WorkspaceSummary"]))
        self.assertIn("UserSummary", str(components["WorkspaceContent"]))
        self.assertIn("UserSummary", str(components["PublicationRecord"]))
        self.assertIn("publication_records", components["WorkspaceContent"]["properties"])
        self.assertIn("security", paths["/bibliographic/workspaces/{workspace_id}"]["put"])
        operation = paths["/bibliographic/workspaces/{workspace_id}"]["delete"]
        self.assertIn("security", operation)
        self.assertTrue({"204", "404", "409"} <= operation["responses"].keys())
        self.assertIn("/bibliographic/workspaces", paths)
        self.assertIn("/bibliographic/workspaces/{workspace_id}", paths)
        self.assertNotIn("/bibliographic/drafts", paths)

    def test_workspace_storage_mapping(self) -> None:
        from api.cataloging.workspaces.models import Workspace, WorkspaceRevision, WorkspaceRevisionProfile
        self.assertEqual(Workspace.__tablename__, "workspaces")
        self.assertEqual(WorkspaceRevision.__table__.c.workspace_id.name, "workspace_id")
        self.assertEqual(WorkspaceRevisionProfile.__table__.c.workspace_id.name, "workspace_id")


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class WorkspaceListIntegrationTest(unittest.TestCase):
    make_token = CreateWorkspaceTest.make_token

    def setUp(self):
        CreateWorkspaceTest.setUp(self)
        del app.dependency_overrides[get_current_user]
        from api.database import engine
        from api.cataloging.schema.import_profile import import_profile
        from pathlib import Path
        import json
        from sqlalchemy.orm import Session
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection, join_transaction_mode='create_savepoint')
        app.dependency_overrides[get_session] = lambda: self.session
        self.addCleanup(self.connection.close)
        self.addCleanup(self.transaction.rollback)
        self.addCleanup(self.session.close)
        import_profile(self.session, json.loads((Path(__file__).parents[2] / "cataloging_profiles/bibframe-work-default/1.0.0.json").read_text()))

    def test_listing_owner_pagination_order_and_revision(self):
        ids = []
        for subject in ("user-123", "user-123", "user-123", "other"):
            token = self.make_token(sub=subject)
            response = self.client.post("/bibliographic/workspaces", json=payload({}), headers={"Authorization": f"Bearer {token}"})
            self.assertEqual(response.status_code, 201)
            ids.append(response.json()["id"])
        from sqlalchemy import update
        timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.session.execute(update(Workspace).where(Workspace.id.in_([UUID(value) for value in ids]))
                             .values(updated_at=timestamp))
        self.session.flush()
        expected = sorted(ids[:3], reverse=True)
        first = self.client.get("/bibliographic/workspaces?limit=2").json()
        self.assertEqual((first["total"], first["limit"], first["offset"]), (3, 2, 0))
        self.assertEqual([item["id"] for item in first["items"]], expected[:2])
        self.assertEqual(set(first["items"][0]), {"id", "state", "revision", "title", "authors", "created_at", "updated_at", "created_by", "owner", "last_modified_by"})
        self.assertIsNone(first["items"][0]["title"])
        self.assertEqual(first["items"][0]["authors"], [])
        self.assertEqual(first["items"][0]["state"], "open")
        self.assertEqual(first["items"][0]["created_by"]["id"], first["items"][0]["owner"]["id"])
        self.assertEqual(first["items"][0]["last_modified_by"]["id"], first["items"][0]["owner"]["id"])
        self.assertEqual([item["id"] for item in self.client.get("/bibliographic/workspaces?limit=2&offset=2").json()["items"]], expected[2:])
        self.assertEqual(self.client.get("/bibliographic/workspaces?offset=50").json(),
                         {"items": [], "total": 3, "limit": 20, "offset": 50})
        other = self.client.get("/bibliographic/workspaces", headers={"Authorization": f"Bearer {self.make_token(sub='other')}"}).json()
        self.assertEqual((other["total"], other["items"][0]["id"]), (1, ids[3]))
        empty = self.client.get("/bibliographic/workspaces", headers={"Authorization": f"Bearer {self.make_token(sub='empty')}"}).json()
        self.assertEqual(empty, {"items": [], "total": 0, "limit": 20, "offset": 0})
        self.assertEqual(self.client.put(f"/bibliographic/workspaces/{expected[-1]}", json={
            "title": {"main_title": "Dom Casmurro"},
            "contributions": [{"agent": "authority-1"}, {"agent": "authority-2"}],
        }, headers={"If-Match": '"1"'}).status_code, 204)
        updated = self.client.get("/bibliographic/workspaces").json()["items"][0]
        self.assertEqual((updated["id"], updated["revision"], updated["title"]), (expected[-1], 2, "Dom Casmurro"))
        self.assertEqual(updated["authors"], ["authority-1", "authority-2"])
        self.assertEqual(self.client.put(f"/bibliographic/workspaces/{expected[-1]}", json={"title": [{"main_title": ["   "]}]}, headers={"If-Match": '"2"'}).status_code, 204)
        removed = self.client.get("/bibliographic/workspaces").json()["items"][0]
        self.assertEqual((removed["revision"], removed["title"]), (3, None))

    def test_listing_select_count_is_constant_for_1_10_and_20_items(self):
        from sqlalchemy import event
        from api.cataloging.workspaces import service
        owner_id = UUID(self.client.get("/users/me").json()["id"])
        for _ in range(20):
            response = self.client.post("/bibliographic/workspaces", json=payload({}))
            self.assertEqual(response.status_code, 201)
        counts = {}
        for size in (1, 10, 20):
            statements = []
            def count_select(_conn, _cursor, statement, _parameters, _context, _many):
                if statement.lstrip().upper().startswith("SELECT"):
                    statements.append(statement)
            event.listen(self.connection, "before_cursor_execute", count_select)
            try:
                listed = service.list_workspaces(self.session, owner_id, size, 0)
            finally:
                event.remove(self.connection, "before_cursor_execute", count_select)
            self.assertEqual(len(listed.items), size)
            counts[size] = len(statements)
        self.assertEqual(counts, {1: 2, 10: 2, 20: 2})

    def test_detail_batches_multiple_publications_and_keeps_historical_nulls(self):
        from sqlalchemy import event
        from api.cataloging.works.models import Work
        from api.cataloging.workspaces.models import WorkspacePublicationRecord
        from api.cataloging.workspaces import service
        from api.users.models import User
        from datetime import datetime, timezone
        created = self.client.post("/bibliographic/workspaces", json=payload({}))
        workspace_id = UUID(created.json()["id"])
        owner_id = UUID(self.client.get("/users/me").json()["id"])
        user = self.session.get(User, owner_id)
        keys = ["z", "$", "a"]
        for key in keys:
            work = Work(id=uuid4(), preferred_title=f"Obra {key}")
            self.session.add(work)
            self.session.flush()
            historical = key == "a"
            self.session.add(WorkspacePublicationRecord(
                workspace_id=workspace_id, entity_key=key, revision_no=1, entity_type="work",
                published_by_id=None if historical else owner_id,
                published_at=None if historical else datetime(2026, 12, 13, tzinfo=timezone.utc),
                work_id=work.id,
            ))
        workspace = self.session.get(Workspace, workspace_id)
        workspace.state = "published"
        self.session.flush()
        statements = []
        def count_select(_conn, _cursor, statement, _parameters, _context, _many):
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)
        event.listen(self.connection, "before_cursor_execute", count_select)
        try:
            detail = service.get(self.session, workspace_id, owner_id)
        finally:
            event.remove(self.connection, "before_cursor_execute", count_select)
        self.assertEqual(len(statements), 3)
        self.assertEqual([record.entity_key for record in detail.publication_records], ["$", "a", "z"])
        historical_record = next(record for record in detail.publication_records if record.entity_key == "a")
        self.assertIsNone(historical_record.published_by)
        self.assertIsNone(historical_record.published_at)
        self.assertEqual(detail.publication_records[0].published_by.id, user.id)

    def test_create_validate_and_preserve_profile_on_update(self):
        created = self.client.post('/bibliographic/workspaces', json=payload({}))
        self.assertEqual(created.status_code, 201)
        path = created.headers['location']
        self.assertEqual(self.client.get(path).json()['profiles'], [BINDING])
        detail = self.client.get(path)
        self.assertFalse(detail.json()['valid'])
        self.assertEqual(detail.headers["cache-control"], "private, no-store")
        self.assertEqual(detail.json()["publication_records"], [])
        self.assertEqual(detail.json()["created_by"]["id"], detail.json()["owner"]["id"])
        invalid = self.client.post(path + '/validation')
        self.assertEqual(invalid.status_code, 200)
        self.assertFalse(invalid.json()['valid'])
        self.assertFalse(self.client.get(path).json()['valid'])
        self.assertEqual(invalid.json()['errors'][0]['field'], '/title')
        saved = self.client.put(path, json={'title': {'main_title': 'Dom Casmurro'}},
                                headers={'If-Match': created.headers['etag']})
        self.assertEqual(saved.status_code, 204)
        updated_detail = self.client.get(path).json()
        self.assertEqual(updated_detail['profiles'], [BINDING])
        self.assertFalse(updated_detail['valid'])
        validated = self.client.post(path + '/validation')
        self.assertEqual(validated.status_code, 200)
        self.assertTrue(validated.json()['valid'])
        self.assertEqual(validated.json()['revision'], 2)
        self.assertTrue(self.client.get(path).json()['valid'])

    def test_delete_workspace_and_revisions(self):
        from sqlalchemy import func, select
        created = self.client.post('/bibliographic/workspaces', json=payload({}))
        path = created.headers['location']
        workspace_id = UUID(created.json()['id'])
        self.assertEqual(self.client.put(path, json={'title': 'Novo'}, headers={'If-Match': '"1"'}).status_code, 204)
        other = {'Authorization': f"Bearer {self.make_token(sub='other')}"}
        self.assertEqual(self.client.delete(path, headers=other).status_code, 404)
        self.assertEqual(self.client.delete(path, headers={'Authorization': ''}).status_code, 401)
        response = self.client.delete(path)
        self.assertEqual((response.status_code, response.content), (204, b''))
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.delete(path).status_code, 404)
        for model in (WorkspaceRevision, WorkspaceRevisionProfile):
            count = self.session.scalar(select(func.count()).select_from(model).where(model.workspace_id == workspace_id))
            self.assertEqual(count, 0)
        self.assertNotIn(str(workspace_id), [item['id'] for item in self.client.get('/bibliographic/workspaces').json()['items']])

    def test_delete_published_workspace_is_rejected(self):
        created = self.client.post('/bibliographic/workspaces', json=payload({}))
        workspace = self.session.get(Workspace, UUID(created.json()['id']))
        workspace.state = 'published'
        self.session.flush()
        self.assertEqual(self.client.delete(created.headers['location']).status_code, 409)
        self.assertIsNotNone(self.session.get(Workspace, workspace.id))
