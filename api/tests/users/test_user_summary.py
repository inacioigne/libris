import unittest
from uuid import uuid4

from api.users.models import User
from api.users.schemas import UserMe, UserSummary


class UserSummaryTest(unittest.TestCase):
    def test_summary_accepts_uuid_and_null_picture_from_user(self):
        user_id = uuid4()
        user = User(id=user_id, display_name="Ana Silva", picture_url=None, email="private@example.org")
        summary = UserSummary.model_validate(user)
        self.assertEqual(summary.id, user_id)
        self.assertIsNone(summary.picture_url)
        self.assertEqual(set(summary.model_dump()), {"id", "display_name", "picture_url"})
        self.assertNotIn("email", summary.model_dump())

    def test_summary_json_keeps_nullable_field_and_uuid(self):
        user_id = uuid4()
        summary = UserSummary(id=user_id, display_name="Bruno", picture_url=None)
        self.assertEqual(summary.model_dump(mode="json"), {
            "id": str(user_id), "display_name": "Bruno", "picture_url": None,
        })

    def test_user_me_contract_is_preserved(self):
        fields = set(UserMe.model_fields)
        self.assertTrue({"username", "email", "status", "last_login_at"} <= fields)
        self.assertEqual(set(UserSummary.model_fields), {"id", "display_name", "picture_url"})


if __name__ == "__main__":
    unittest.main()
