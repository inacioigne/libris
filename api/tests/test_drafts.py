import unittest
from uuid import UUID

from fastapi.testclient import TestClient

from api.drafts import drafts
from api.main import app


class CreateDraftTest(unittest.TestCase):
    def setUp(self) -> None:
        drafts.clear()
        self.client = TestClient(app)

    def test_creates_incomplete_draft(self) -> None:
        data = {"title": "Uma obra", "language": None}
        response = self.client.post("/bibliographic/drafts", json=data)

        self.assertEqual(response.status_code, 201)
        draft_id = UUID(response.json()["id"])
        self.assertEqual(response.headers["location"], f"/bibliographic/drafts/{draft_id}")
        self.assertEqual(response.headers["etag"], '"1"')
        self.assertEqual(drafts[draft_id], data)

    def test_empty_drafts_get_distinct_ids(self) -> None:
        first = self.client.post("/bibliographic/drafts", json={})
        second = self.client.post("/bibliographic/drafts", json={})

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(first.json()["id"], second.json()["id"])

    def test_rejects_non_object_body(self) -> None:
        response = self.client.post("/bibliographic/drafts", json=["invalid"])

        self.assertEqual(response.status_code, 422)
        self.assertEqual(drafts, {})
