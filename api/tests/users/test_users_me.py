import os
import unittest
from dataclasses import replace
from datetime import datetime
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from api.auth import Identity, authenticated_identity
from api.database import engine
from api.main import app
from api.users import service
from api.users.models import User, UserIdentity


class UserMeDocsTest(unittest.TestCase):
    def test_openapi(self):
        with TestClient(app) as client:
            docs = client.get("/openapi.json").json()
        operation = docs["paths"]["/users/me"]["get"]
        self.assertEqual(operation["tags"], ["users"])
        self.assertEqual(set(operation["responses"]), {"200", "401", "403", "503"})
        scheme, = operation["security"][0]
        self.assertEqual(docs["components"]["securitySchemes"][scheme]["scheme"], "bearer")


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class UserMeTest(unittest.TestCase):
    def setUp(self):
        self.identity = Identity("https://me.example.test", "a")
        self.auth_calls = 0

        def authenticate():
            self.auth_calls += 1
            return self.identity

        self.enterContext(patch.dict(app.dependency_overrides, {authenticated_identity: authenticate}))
        self.client = self.enterContext(TestClient(app))
        self.addCleanup(self.clean_users)

    def clean_users(self):
        with Session(engine) as session, session.begin():
            ids = session.scalars(delete(UserIdentity).where(
                UserIdentity.issuer == self.identity.issuer
            ).returning(UserIdentity.user_id)).all()
            session.execute(delete(User).where(User.id.in_(ids)))

    def profile(self, **params):
        response = self.client.get("/users/me", params=params)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "private, no-store")
        return response.json()

    def test_profile_lifecycle(self):
        with patch.object(service, "resolve_or_provision_user", wraps=service.resolve_or_provision_user) as provision:
            profile = self.profile()
            provision.assert_called_once()
        self.assertEqual(self.auth_calls, 1)
        self.assertEqual(set(profile), set("id display_name username email picture_url status created_at updated_at last_login_at".split()))
        self.assertEqual(profile["status"], "active")
        for field in ("username", "email", "picture_url", "last_login_at"):
            self.assertIsNone(profile[field])
        for field in ("created_at", "updated_at"):
            self.assertIsNotNone(datetime.fromisoformat(profile[field]).utcoffset())
        with Session(engine) as reader:
            user = reader.get(User, UUID(profile["id"]))
            external, = user.identities
            self.assertEqual((external.issuer, external.subject), (self.identity.issuer, self.identity.subject))
        minimal = self.identity
        self.identity = replace(minimal, display_name="Ana", username="ana", email="ana@example.org",
                                picture_url="https://example.org/a.png")
        updated = self.profile()
        self.assertEqual(updated["id"], profile["id"])
        for field in ("username", "display_name", "email", "picture_url"):
            self.assertEqual(updated[field], getattr(self.identity, field))
        self.identity = minimal
        self.assertEqual(self.profile(), updated)
        for status in ("blocked", "inactive"):
            with self.subTest(status=status):
                with Session(engine) as session, session.begin():
                    session.get(User, user.id).status = status
                response = self.client.get("/users/me")
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json(), {"detail": "Acesso negado"})
                with Session(engine) as reader:
                    self.assertEqual(reader.get(User, user.id).status, status)

    def test_isolation(self):
        self.identity = replace(self.identity, email="shared@example.org", username="ana")
        a = self.profile()
        other = replace(self.identity, subject="b", username="bia")
        self.identity = other
        b = self.profile(user_id=a["id"])
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(b["username"], "bia")
        with Session(engine) as session, session.begin():
            session.add(UserIdentity(user_id=UUID(a["id"]), issuer=other.issuer, subject="linked"))
        self.identity = replace(other, subject="linked", username=None)
        linked = self.profile()
        self.assertEqual(linked["id"], a["id"])
        self.assertIsNone(linked["username"])
        self.identity = replace(other, subject="a", username=None)
        self.assertEqual(self.profile(user_id=b["id"]), a)
