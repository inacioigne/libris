"""Verifica as migrações e a integridade de usuários no PostgreSQL."""

import os
import unittest
from datetime import datetime, timezone
from uuid import uuid4

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.database import engine
from api.users.models import User, UserIdentity

REVISION = "0008"
PREVIOUS_REVISION = "0007"
ISSUER = "https://example.test/Realms/Libris"


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste")
class UserPersistenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.connection = engine.connect()
        cls.addClassCleanup(cls.connection.close)
        transaction = cls.connection.begin()
        cls.addClassCleanup(transaction.rollback)
        schema = f"test_users_{uuid4().hex}"
        cls.connection.execute(text(f"CREATE SCHEMA {schema}"))
        cls.connection.execute(text(f"SET LOCAL search_path TO {schema}"))

        cls.config = Config("alembic.ini")
        cls.config.attributes["connection"] = cls.connection
        command.upgrade(cls.config, REVISION)

    def setUp(self):
        savepoint = self.connection.begin_nested()
        self.addCleanup(savepoint.rollback)
        self.session = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        self.addCleanup(self.session.close)

    def assert_constraint(self, name, action):
        with self.assertRaises(IntegrityError) as caught:
            with self.session.begin_nested():
                action()
                self.session.flush()
        self.assertEqual(caught.exception.orig.diag.constraint_name, name)

    def test_upgrade_downgrade_and_upgrade(self):
        def assert_tables(present, revision):
            tables = set(inspect(self.connection).get_table_names())
            self.assertEqual({"users", "user_identities"} & tables, present)
            self.assertIn("workspaces", tables)
            self.assertEqual(MigrationContext.configure(self.connection).get_current_revision(), revision)

        assert_tables({"users", "user_identities"}, REVISION)
        command.downgrade(self.config, PREVIOUS_REVISION)
        assert_tables(set(), PREVIOUS_REVISION)
        command.upgrade(self.config, REVISION)
        assert_tables({"users", "user_identities"}, REVISION)

    def test_user_defaults_and_orm_update(self):
        user = User(display_name="Catalogador")
        self.session.add(user)
        self.session.flush()

        self.assertEqual(user.id.version, 4)
        self.assertEqual(user.status, "active")
        self.assertIsNotNone(user.created_at.tzinfo)
        self.assertIsNotNone(user.updated_at.tzinfo)
        self.assertIsNone(user.email)
        self.assertIsNone(user.picture_url)
        self.assertIsNone(user.last_login_at)
        self.assertEqual(user.identities, [])

        # now() é estável dentro da transação; compare com uma data anterior.
        previous = datetime(2000, 1, 1, tzinfo=timezone.utc)
        user.updated_at = previous
        self.session.flush()
        user.display_name = "Nome atualizado"
        self.session.flush()
        self.assertGreater(user.updated_at, previous)
        self.assertIsNone(user.last_login_at)

    def test_database_uuid_defaults(self):
        user_id = self.session.execute(text(
            "INSERT INTO users (display_name) VALUES ('Catalogador') RETURNING id"
        )).scalar_one()
        identity_id = self.session.execute(
            text("INSERT INTO user_identities (user_id, issuer, subject) "
                 "VALUES (:user_id, :issuer, 'Opaque') RETURNING id"),
            {"user_id": user_id, "issuer": ISSUER},
        ).scalar_one()
        self.assertEqual(user_id.version, 4)
        self.assertEqual(identity_id.version, 4)

    def test_invalid_users(self):
        for name, user in (
            ("ck_users_status", User(display_name="Válido", status="pending")),
            ("ck_users_display_name", User(display_name="")),
            ("ck_users_display_name", User(display_name="   ")),
        ):
            with self.subTest(name=name, display_name=user.display_name):
                self.assert_constraint(name, lambda: self.session.add(user))

    def test_identity_pair_and_bidirectional_relationship(self):
        email = "shared@example.test"
        first = User(display_name="Primeiro", email=email)
        second = User(display_name="Segundo", email=email)
        identities = [
            UserIdentity(user=first, issuer=ISSUER, subject="Opaque"),
            UserIdentity(user=first, issuer=ISSUER, subject="opaque"),
            UserIdentity(user=second, issuer="https://other.example.test", subject="Opaque"),
        ]
        self.session.add_all(identities)
        self.session.flush()
        self.session.expire_all()
        self.assertEqual(set(first.identities), set(identities[:2]))
        self.assertEqual(second.identities, identities[2:])
        self.assertIs(identities[0].user, first)
        self.assertIs(identities[2].user, second)
        self.assertEqual(identities[0].issuer, ISSUER)
        self.assertEqual(identities[0].subject, "Opaque")
        self.assertEqual(identities[0].id.version, 4)
        self.assertIsNone(identities[0].last_synced_at)

        duplicate = UserIdentity(user_id=second.id, issuer=ISSUER, subject="Opaque")
        self.assert_constraint("uq_user_identities_issuer_subject", lambda: self.session.add(duplicate))
        self.assert_constraint("fk_user_identities_user_id_users", lambda: self.session.delete(first))

    def test_invalid_identities(self):
        user = User(display_name="Catalogador")
        self.session.add(user)
        self.session.flush()
        for issuer, subject, user_id, name in (
            (ISSUER, "Opaque", uuid4(), "fk_user_identities_user_id_users"),
            ("", "Opaque", user.id, "ck_user_identities_issuer"),
            ("   ", "Opaque", user.id, "ck_user_identities_issuer"),
            (ISSUER, "", user.id, "ck_user_identities_subject"),
            (ISSUER, "   ", user.id, "ck_user_identities_subject"),
        ):
            with self.subTest(issuer=issuer, subject=subject, constraint=name):
                identity = UserIdentity(user_id=user_id, issuer=issuer, subject=subject)
                self.assert_constraint(name, lambda: self.session.add(identity))
