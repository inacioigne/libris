import hashlib
import os
import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

from api.auth import Identity, authenticated_identity, get_jwks_client
from api.main import app

ISSUER = "https://example.test/Realm/"
SUBJECT = " Opaque-é "


class IdentityAuthenticationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"OIDC_ISSUER": ISSUER, "OIDC_AUDIENCE": "libris-api"}))
        self.jwks = Mock()
        self.jwks.get_signing_key_from_jwt.return_value = SimpleNamespace(key=self.key.public_key())

    def credentials(self, **changes):
        claims = dict(iss=ISSUER, sub=SUBJECT, aud="libris-api", typ="Bearer",
                      exp=datetime.now(UTC) + timedelta(minutes=5))
        token = jwt.encode(claims | changes, self.key, algorithm="RS256")
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    def authenticate(self, **claims):
        return authenticated_identity(self.credentials(**claims), self.jwks)

    def test_original_id_and_immutability(self):
        identity = Identity(ISSUER, SUBJECT)
        expected = hashlib.sha256(b'["https://example.test/Realm/"," Opaque-\xc3\xa9 "]').hexdigest()
        self.assertEqual(identity.id, "oidc:" + expected)
        self.assertEqual(identity.id, replace(identity, username="u", display_name="Nome",
                                              email="a@example.test", picture_url="https://a.test").id)
        self.assertNotEqual(identity.id, replace(identity, issuer=ISSUER.rstrip("/")).id)
        with self.assertRaises(FrozenInstanceError):
            identity.username = "u"

    def test_verified_claims_and_name_precedence(self):
        identity = self.authenticate(preferred_username=" user ", name=" Nome ", given_name="Outro",
                                     email=" user@example.test ", picture=" https://example.test/p.png ")
        self.assertEqual(identity, Identity(ISSUER, SUBJECT, "user", "Nome", "user@example.test",
                                            "https://example.test/p.png"))

    def test_composed_name(self):
        self.assertEqual(self.authenticate(given_name=" Ana ", family_name=" Costa ").display_name, "Ana Costa")
        self.assertEqual(self.authenticate(name=[], family_name="Costa").display_name, "Costa")

    def test_missing_empty_invalid_and_overlong_claims(self):
        for claims in (
            {},
            dict(preferred_username="  ", name="", given_name="", family_name=" ", email="", picture=""),
            dict(preferred_username=[], name={}, given_name=12, family_name=False, email={}, picture=12),
            dict(name="invalid\x00", email="not-an-email"),
        ):
            with self.subTest(claims=claims):
                self.assertEqual(self.authenticate(**claims), Identity(ISSUER, SUBJECT))

        identity = self.authenticate(name="a" * 256, preferred_username="b" * 256,
                                     email="x" * 310 + "@example.test")
        self.assertEqual((identity.display_name, identity.username, identity.email), ("a" * 255, "b" * 255, None))

    def test_invalid_picture_urls(self):
        for picture in ("data:image/png;base64,AAAA", "AAAA", "ftp://example.test/x", "//example.test/x",
                        "https:///x", "https://[invalid", "https://example.test:bad", "https://bad host/x"):
            with self.subTest(picture=picture):
                self.assertIsNone(self.authenticate(picture=picture).picture_url)

    def test_invalid_access_tokens_do_not_provision(self):
        expired = datetime.now(UTC) - timedelta(seconds=5)
        tokens = [self.credentials(**changes).credentials for changes in (
            dict(exp=expired), dict(iss=ISSUER.rstrip("/")), dict(aud="other"),
            dict(typ="ID"), dict(sub=" "), dict(sub=20), dict(exp=None),
        )]
        other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        tokens.extend([
            "not-a-token",
            jwt.encode(dict(iss=ISSUER, sub=SUBJECT, aud="libris-api", typ="Bearer",
                            exp=datetime.now(UTC) + timedelta(minutes=5)), other_key, algorithm="RS256"),
        ])
        self.enterContext(patch.dict(app.dependency_overrides, {get_jwks_client: lambda: self.jwks}))
        provision = self.enterContext(patch("api.users.service.resolve_or_provision_user"))
        client = self.enterContext(TestClient(app))
        for path in ("/bibliographic/workspaces", "/users/me"):
            for index, token in enumerate([None, *tokens]):
                with self.subTest(path=path, case=index):
                    headers = {"Authorization": f"Bearer {token}"} if token else {}
                    response = client.get(path, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")
        provision.assert_not_called()

    def test_users_me_jwks_unavailable(self):
        self.jwks.get_signing_key_from_jwt.side_effect = jwt.PyJWKClientConnectionError("offline")
        self.enterContext(patch.dict(app.dependency_overrides, {get_jwks_client: lambda: self.jwks}))
        client = self.enterContext(TestClient(app))
        self.assertEqual(client.get("/users/me", headers={"Authorization": "Bearer test"}).status_code, 503)
