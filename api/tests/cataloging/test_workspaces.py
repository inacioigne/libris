import unittest
from unittest.mock import Mock
from uuid import UUID

from fastapi.testclient import TestClient

from api.database import get_session
from api.main import app
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision


class CreateWorkspaceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.session = Mock()
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.clear)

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
        revision = service.update(self.session, self.id, {"title": "Novo"}, '"1"')
        self.assertEqual(revision, 2)
        saved = self.session.add.call_args.args[0]
        self.assertEqual((saved.revision_no, saved.content), (2, {"title": "Novo"}))
        self.session.commit.assert_called_once()

    def test_stale_update_is_rejected(self) -> None:
        from fastapi import HTTPException
        from api.cataloging.workspaces import service
        with self.assertRaises(HTTPException) as error:
            service.update(self.session, self.id, {}, '"2"')
        self.assertEqual(error.exception.status_code, 412)
        self.session.commit.assert_not_called()

    def test_missing_precondition_is_rejected(self) -> None:
        from fastapi import HTTPException
        from api.cataloging.workspaces import service
        with self.assertRaises(HTTPException) as error:
            service.update(self.session, self.id, {}, None)
        self.assertEqual(error.exception.status_code, 428)
        self.session.scalar.assert_not_called()


class WorkspaceContractTest(unittest.TestCase):
    def test_openapi_exposes_workspace_routes(self) -> None:
        paths = app.openapi()["paths"]
        self.assertIn("/bibliographic/workspaces", paths)
        self.assertIn("/bibliographic/workspaces/{workspace_id}", paths)
        self.assertNotIn("/bibliographic/drafts", paths)

    def test_legacy_storage_mapping_preserves_existing_data(self) -> None:
        from api.cataloging.workspaces.models import Workspace, WorkspaceRevision, WorkspaceRevisionProfile
        self.assertEqual(Workspace.__tablename__, "drafts")
        self.assertEqual(WorkspaceRevision.__table__.c.draft_id.name, "draft_id")
        self.assertEqual(WorkspaceRevisionProfile.__table__.c.draft_id.name, "draft_id")
