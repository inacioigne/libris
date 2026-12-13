import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from threading import Barrier
from unittest.mock import patch

from sqlalchemy import event, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth import Identity
from api.database import engine
from api.users import service
from api.users.models import User, UserIdentity
from api.users.service import resolve_or_provision_user

IDENTITY = Identity("https://example.test/Realm/", " Opaque ", "ana", "Ana Costa",
                    "ana@example.test", "https://example.test/ana.png")
UPDATED = replace(IDENTITY, display_name="Ana Lima", username="lima", email="lima@example.test",
                  picture_url="https://example.test/new.png")
MINIMAL = Identity(IDENTITY.issuer, IDENTITY.subject)


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class UserProvisioningTest(unittest.TestCase):
    def setUp(self):
        self.session = self.enterContext(Session(engine))

    def assert_counts(self, users, identities):
        self.assertEqual(self.session.scalar(select(func.count()).select_from(User)), users)
        self.assertEqual(self.session.scalar(select(func.count()).select_from(UserIdentity)), identities)

    def assert_profile(self, user, attributes):
        self.assertEqual((user.display_name, user.email, user.picture_url, user.identities[0].username),
                         (attributes.display_name, attributes.email, attributes.picture_url, attributes.username))

    def test_first_provisioning_and_commit(self):
        user = resolve_or_provision_user(self.session, IDENTITY)
        user_id = user.id
        # Limpeza apenas dos registros que este teste já confirmou.
        def cleanup():
            with Session(engine) as session, session.begin():
                user = session.get(User, user_id)
                session.delete(user.identities[0])
                session.delete(user)

        self.session.commit()
        self.addCleanup(cleanup)
        with Session(engine) as reader:
            user = reader.get(User, user_id)
            external, = user.identities
            self.assert_profile(user, IDENTITY)
            self.assertEqual(user.id.version, 4)
            self.assertEqual(external.id.version, 4)
            self.assertEqual(external.user_id, user_id)
            self.assertEqual((external.issuer, external.subject), (IDENTITY.issuer, IDENTITY.subject))
            self.assertEqual(user.status, "active")
            self.assertIsNone(user.last_login_at)
            self.assertIsNotNone(external.last_synced_at.utcoffset())

    def test_creation_fallbacks_and_case_sensitive_pair(self):
        for identity, expected in (
            (MINIMAL, "Usuário Libris"),
            (replace(MINIMAL, subject=" opaque ", username=" ana "), "ana"),
            (replace(MINIMAL, subject="another", email=IDENTITY.email), "Usuário Libris"),
        ):
            self.assertEqual(resolve_or_provision_user(self.session, identity).display_name, expected)
        self.assert_counts(3, 3)

    def test_invalid_pair_is_rejected(self):
        for identity in (replace(MINIMAL, issuer=" "), replace(MINIMAL, subject="")):
            with self.assertRaises(ValueError):
                resolve_or_provision_user(self.session, identity)
        self.assert_counts(0, 0)

    def test_idempotence_does_not_emit_update(self):
        user = resolve_or_provision_user(self.session, IDENTITY)
        external, = user.identities
        before = user.created_at, user.updated_at, external.created_at, external.last_synced_at
        statements = []

        def record(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        connection = self.session.connection()
        event.listen(connection, "before_cursor_execute", record)
        try:
            self.assertIs(resolve_or_provision_user(self.session, IDENTITY), user)
            self.assertEqual((user.created_at, user.updated_at, external.created_at, external.last_synced_at),
                             before)
            self.assert_counts(1, 1)
        finally:
            event.remove(connection, "before_cursor_execute", record)
        self.assertFalse(any(statement.lstrip().upper().startswith("UPDATE") for statement in statements))

    def test_synchronizes_changes_but_preserves_missing_invalid_and_lower_quality_data(self):
        user = resolve_or_provision_user(self.session, IDENTITY)
        external, = user.identities
        original_keys = user.id, external.id, external.issuer, external.subject, external.user_id
        original_creation = user.created_at, external.created_at
        old = datetime(2000, 1, 1, tzinfo=UTC)
        user.updated_at = external.last_synced_at = user.last_login_at = old
        self.assertIs(resolve_or_provision_user(self.session, UPDATED), user)
        self.assert_profile(user, UPDATED)
        self.assertEqual(original_keys, (user.id, external.id, external.issuer, external.subject, external.user_id))
        self.assertEqual(original_creation, (user.created_at, external.created_at))
        self.assertGreater(user.updated_at, old)
        self.assertEqual(user.last_login_at, old)
        self.assertGreater(external.last_synced_at, old)
        synchronized_at = external.last_synced_at
        for identity in (MINIMAL, replace(MINIMAL, username=" ", display_name="", email="invalid",
                                          picture_url="data:image/png;base64,A")):
            self.assertIs(resolve_or_provision_user(self.session, identity), user)
            self.assert_profile(user, UPDATED)
            self.assertEqual(external.last_synced_at, synchronized_at)
        resolve_or_provision_user(self.session, replace(MINIMAL, username="novo"))
        self.assertEqual(user.display_name, UPDATED.display_name)
        self.assertEqual(external.username, "novo")
        self.assert_counts(1, 1)

    def test_no_linking_by_email_username_or_partial_pair(self):
        local = User(display_name="Local", email=IDENTITY.email)
        self.session.add(local)
        ids = {resolve_or_provision_user(self.session, candidate).id for candidate in (
            IDENTITY, replace(IDENTITY, issuer=IDENTITY.issuer.rstrip("/")),
            replace(IDENTITY, subject="outro"),
        )}
        self.assertEqual(len(ids), 3)
        self.assertNotIn(local.id, ids)
        self.assert_counts(4, 3)

    def test_multiple_identities_only_fill_missing_shared_fields(self):
        user = resolve_or_provision_user(self.session, replace(IDENTITY, picture_url=None))
        primary, = user.identities
        secondary = UserIdentity(user=user, issuer="https://secondary.test", subject=IDENTITY.subject, username="old")
        self.session.add(secondary)
        original_sync = primary.last_synced_at
        original_update = user.updated_at
        old = datetime(2000, 1, 1, tzinfo=UTC)
        user.updated_at = old
        self.assertIs(resolve_or_provision_user(self.session, replace(UPDATED, picture_url=None,
                                                                     issuer=secondary.issuer)), user)
        self.assertEqual(user.updated_at, old)  # Só username mudou.
        self.assertIs(resolve_or_provision_user(self.session, replace(UPDATED, issuer=secondary.issuer)), user)
        self.assertGreaterEqual(user.updated_at, original_update)
        self.assertEqual((user.display_name, user.email, user.picture_url),
                         (IDENTITY.display_name, IDENTITY.email, UPDATED.picture_url))
        self.assertEqual((primary.username, primary.last_synced_at), (IDENTITY.username, original_sync))
        self.assertEqual(secondary.username, UPDATED.username)
        self.assert_counts(1, 2)

    def test_preserves_local_status_and_skips_all_sync(self):
        user = resolve_or_provision_user(self.session, IDENTITY)
        external, = user.identities
        synced = external.last_synced_at
        for status in ("blocked", "inactive"):
            with self.subTest(status=status):
                user.status = status
                self.assertIs(resolve_or_provision_user(self.session, UPDATED), user)
                self.assertEqual(user.status, status)
                self.assert_profile(user, IDENTITY)
                self.assertEqual(external.last_synced_at, synced)
                self.assert_counts(1, 1)

    def test_caller_rollback_removes_both_records(self):
        resolve_or_provision_user(self.session, IDENTITY)
        self.assert_counts(1, 1)
        self.session.rollback()
        self.assert_counts(0, 0)

    def test_unrelated_identity_constraint_error_is_propagated_without_orphan(self):
        self.session.execute(text("ALTER TABLE user_identities ADD CONSTRAINT test_reject_identity CHECK (false)"))
        with self.assertRaises(IntegrityError) as caught:
            resolve_or_provision_user(self.session, IDENTITY)
        self.assertEqual(caught.exception.orig.diag.constraint_name, "test_reject_identity")
        self.assert_counts(0, 0)

    def test_concurrent_provisioning_preserves_prior_work_in_both_transactions(self):
        barrier = Barrier(2, timeout=10)
        real_find = service._find_identity
        subject = str(self.id())
        identity = replace(IDENTITY, subject=subject)

        def find_after_barrier(session, value):
            result = real_find(session, value)
            if not session.info.get("first_lookup_complete"):
                session.info["first_lookup_complete"] = True
                self.assertIsNone(result)
                barrier.wait()
            else:
                session.info["recovered_conflict"] = True
            return result

        def cleanup():
            with Session(engine) as session, session.begin():
                external = session.scalar(select(UserIdentity).filter_by(issuer=identity.issuer, subject=subject))
                if external is not None:
                    session.delete(external)
                    session.delete(external.user)
                for user in session.scalars(select(User).where(User.display_name.in_(prior_names))):
                    session.delete(user)

        def worker(prior_name):
            with Session(engine) as session, session.begin():
                session.execute(text("SET LOCAL statement_timeout = '15s'"))
                backend = session.scalar(text("SELECT pg_backend_pid()"))
                session.add(User(display_name=prior_name))
                user_id = resolve_or_provision_user(session, identity).id
                return user_id, backend, bool(session.info.get("recovered_conflict"))

        prior_names = [subject + ":1", subject + ":2"]
        self.addCleanup(cleanup)
        with patch.object(service, "_find_identity", side_effect=find_after_barrier):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(worker, prior_names))
        first, second = results
        self.assertEqual(first[0], second[0])
        self.assertNotEqual(first[1], second[1])
        self.assertEqual(sum(result[2] for result in results), 1)
        self.assert_counts(3, 1)
        self.assertEqual(set(self.session.scalars(select(User.display_name))), set(prior_names) | {IDENTITY.display_name})
