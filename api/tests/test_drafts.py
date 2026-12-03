import unittest
from unittest.mock import Mock
from uuid import UUID

from fastapi.testclient import TestClient

from api.database import get_session
from api.main import app
from api.models import Draft, DraftRevision


class CreateDraftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.session = Mock()
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.clear)

    def test_creates_incomplete_draft(self) -> None:
        data = {"title": "Uma obra", "language": None}
        response = self.client.post("/bibliographic/drafts", json=data)
        self.assertEqual(response.status_code, 201)
        draft_id = UUID(response.json()["id"])
        self.assertEqual(response.headers["location"], f"/bibliographic/drafts/{draft_id}")
        self.assertEqual(response.headers["etag"], '"1"')
        draft, revision = (call.args[0] for call in self.session.add.call_args_list)
        self.assertIsInstance(draft, Draft)
        self.assertIsInstance(revision, DraftRevision)
        self.assertEqual(draft.id, draft_id)
        self.assertEqual(revision.draft_id, draft_id)
        self.assertEqual(revision.content, data)
        self.session.commit.assert_called_once()

    def test_empty_drafts_get_distinct_ids(self) -> None:
        first = self.client.post("/bibliographic/drafts", json={})
        second = self.client.post("/bibliographic/drafts", json={})
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(first.json()["id"], second.json()["id"])

    def test_rejects_non_object_body(self) -> None:
        response = self.client.post("/bibliographic/drafts", json=["invalid"])
        self.assertEqual(response.status_code, 422)
        self.session.add.assert_not_called()
