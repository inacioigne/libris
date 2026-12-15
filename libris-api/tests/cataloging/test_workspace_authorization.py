from dataclasses import replace
import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from jwt.exceptions import DecodeError, ExpiredSignatureError, PyJWKClientConnectionError
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.auth import Identity, authenticated_identity, get_jwks_client
from api.cataloging.profiles.import_profile import import_profile
from api.cataloging.works.models import Work
from api.cataloging.workspaces import service
from api.cataloging.workspaces.models import (
    Workspace, WorkspacePublicationRecord, WorkspaceRevision, WorkspaceRevisionProfile,
)
from api.database import engine, get_session
from api.main import app
from api.users.models import UserIdentity

ROOT = '/bibliographic/workspaces'
ISSUER = 'https://identity.example.org/realms/libris'
A = Identity(ISSUER, 'cataloger-a')
B = Identity(ISSUER, 'cataloger-b')
PROFILE = Path(__file__).parents[2] / 'cataloging_profiles/bibframe-work-default/1.0.0.json'
BINDING = {'entity_key': '$', 'profile_id': 'bibframe-work-default', 'profile_version': '1.0.0'}
CONTENT = {'title': {'main_title': 'Obra de teste'}}
PAYLOAD = {'content': CONTENT, 'profiles': [BINDING]}
NOT_FOUND = {'detail': 'Workspace não encontrado'}


class WorkspaceAuthenticationTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(app.dependency_overrides.clear)
        self.client = self.enterContext(TestClient(app))

    def test_public_health_skips_provisioning(self):
        def unexpected_session():
            self.fail("Rota pública tentou abrir sessão de provisionamento")

        app.dependency_overrides[get_session] = unexpected_session
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_all_operations_require_a_valid_token(self):
        path = f'{ROOT}/{uuid4()}'
        operations = [
            ('POST', ROOT, {'json': PAYLOAD}), ('GET', ROOT, {}),
            ('GET', path, {}), ('PUT', path, {'json': CONTENT, 'headers': {'If-Match': '"1"'}}),
            ('DELETE', path, {}), ('POST', path + '/validation', {}), ('POST', path + '/publication', {}),
        ]
        jwks = Mock()
        app.dependency_overrides[get_jwks_client] = lambda: jwks
        for error, status in [(None, 401), (DecodeError(), 401), (ExpiredSignatureError(), 401),
                              (PyJWKClientConnectionError(), 503)]:
            jwks.get_signing_key_from_jwt.side_effect = error
            for method, url, kwargs in operations:
                with self.subTest(method=method, url=url, error=type(error).__name__):
                    headers = dict(kwargs.get('headers', {}))
                    if error is not None:
                        headers['Authorization'] = 'Bearer token-de-teste'
                    response = self.client.request(method, url, **(kwargs | {'headers': headers}))
                    self.assertEqual(response.status_code, status)
                    self.assertNotIn('etag', response.headers)
                    if status == 401:
                        self.assertEqual(response.headers['www-authenticate'], 'Bearer')

    def test_openapi_documents_authorization_and_operation_responses(self):
        paths = app.openapi()['paths']
        item = ROOT + '/{workspace_id}'
        expected = {
            (ROOT, 'post'): {201, 422},
            (ROOT, 'get'): {200, 422},
            (item, 'get'): {200, 404, 422},
            (item, 'put'): {204, 404, 409, 412, 422, 428},
            (item, 'delete'): {204, 404, 409, 422},
            (item + '/validation', 'post'): {200, 404, 422},
            (item + '/publication', 'post'): {200, 201, 404, 409, 422},
        }
        for (path, method), codes in expected.items():
            with self.subTest(path=path, method=method):
                operation = paths[path][method]
                self.assertEqual(operation['security'], [{'HTTPBearer': []}])
                self.assertEqual(set(operation['responses']), {str(code) for code in codes | {401, 403, 503}})
                if 404 in codes:
                    self.assertIn('sem acesso', operation['responses']['404']['description'])


@unittest.skipUnless(os.getenv('LIBRIS_TEST_DATABASE') == '1', 'requer PostgreSQL de teste migrado')
class WorkspaceAuthorizationTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(app.dependency_overrides.clear)
        self.connection = self.enterContext(engine.connect())
        transaction = self.connection.begin()
        self.addCleanup(transaction.rollback)
        self.session = self.enterContext(Session(bind=self.connection, join_transaction_mode='create_savepoint'))
        self.client = self.enterContext(TestClient(app))
        self.as_identity(A)
        app.dependency_overrides[get_session] = lambda: self.session
        import_profile(self.session, json.loads(PROFILE.read_text()))

    def as_identity(self, identity):
        app.dependency_overrides[authenticated_identity] = lambda: identity

    def create_workspace(self):
        response = self.client.post(ROOT, json=PAYLOAD)
        self.assertEqual(response.status_code, 201, response.text)
        workspace_id = UUID(response.json()['id'])
        self.assertEqual(response.headers['location'], f'{ROOT}/{workspace_id}')
        self.assertEqual(response.headers['etag'], '"1"')
        return workspace_id, response.headers['location']

    def snapshot(self, workspace_id):
        self.session.expire_all()
        workspace = self.session.get(Workspace, workspace_id)
        revisions = self.session.scalars(select(WorkspaceRevision).filter_by(workspace_id=workspace_id)
                                         .order_by(WorkspaceRevision.revision_no))
        profiles = self.session.scalars(select(WorkspaceRevisionProfile).filter_by(workspace_id=workspace_id)
                                        .order_by(WorkspaceRevisionProfile.revision_no, WorkspaceRevisionProfile.entity_key))
        return (
            workspace.owner_id, workspace.state, workspace.current_revision, workspace.updated_at,
            [(r.revision_no, r.author_id, r.content) for r in revisions],
            [(p.revision_no, p.entity_key, p.profile_id, p.profile_version) for p in profiles],
        )

    def assert_hidden(self, response):
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), NOT_FOUND)
        self.assertNotIn('etag', response.headers)

    def test_failed_commit_prevents_creation(self):
        from sqlalchemy.exc import OperationalError

        client = self.enterContext(TestClient(app, raise_server_exceptions=False))
        with patch.object(self.session, "commit", side_effect=OperationalError(None, None, Exception("interno"))):
            with patch.object(service, "create") as create:
                response = client.post(ROOT, json=PAYLOAD)
                self.assertEqual(response.status_code, 500)
                self.assertNotIn("interno", response.text)
                create.assert_not_called()
        self.assertIsNone(self.session.scalar(select(UserIdentity.id).filter_by(issuer=A.issuer, subject=A.subject)))

    def test_disabled_accounts_cannot_create_workspace(self):
        self.assertEqual(self.client.get(ROOT).status_code, 200)
        external = self.session.scalars(select(UserIdentity).filter_by(issuer=A.issuer, subject=A.subject)).one()
        user = external.user
        original = user.display_name
        self.as_identity(replace(A, display_name="Nome alterado"))
        for status in ("inactive", "blocked"):
            user.status = status
            self.session.commit()
            response = self.client.post(ROOT, json=PAYLOAD)
            self.assertEqual((response.status_code, response.json()), (403, {"detail": "Acesso negado"}))
            self.assertEqual((user.status, user.display_name), (status, original))
            self.assertIsNone(self.session.scalar(select(Workspace.id).filter_by(owner_id=user.id)))

    def test_creation_and_get_are_bound_to_authenticated_identity(self):
        for field in ('created_by_id', 'owner_id', 'author_id', 'published_by_id', 'published_at'):
            self.assertEqual(self.client.post(ROOT, json=PAYLOAD | {field: B.id}).status_code, 422)
        self.assertEqual(self.client.get(ROOT).json()['total'], 0)
        workspace_id, path = self.create_workspace()
        owner, _, _, _, revisions, _ = self.snapshot(workspace_id)
        uid = UUID(self.client.get("/users/me").json()["id"])
        self.assertEqual(owner, uid)
        self.assertEqual(revisions, [(1, uid, CONTENT)])
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['etag'], '"1"')
        self.assertEqual(response.json()['id'], str(workspace_id))
        self.assertEqual(response.json()['revision'], 1)
        self.assertEqual(response.json()['content'], CONTENT)
        self.assertEqual(response.json()['profiles'], [BINDING])
        self.assertEqual(response.json()['created_by']['id'], str(uid))
        self.assertEqual(response.json()['owner']['id'], str(uid))
        self.assertEqual(response.json()['last_modified_by']['id'], str(uid))
        self.assertEqual(response.json()['publication_records'], [])
        self.assertEqual(response.headers['cache-control'], 'private, no-store')
        self.as_identity(B)
        self.assert_hidden(self.client.get(path, params={'owner_id': A.id}, headers={'X-User-ID': A.id}))
        self.assert_hidden(self.client.get(f'{ROOT}/{uuid4()}'))

    def test_linked_identity_and_profile_changes_preserve_ownership(self):
        _, path = self.create_workspace()
        uid = UUID(self.client.get("/users/me").json()["id"])
        self.session.add(UserIdentity(user_id=uid, issuer=B.issuer, subject=B.subject))
        self.session.commit()
        for identity in (A, B):
            self.as_identity(replace(identity, email="shared@example.test", username="novo", display_name="Novo"))
            self.assertEqual(self.client.get(path).status_code, 200)
        self.as_identity(replace(B, subject="outro", email="shared@example.test"))
        self.assert_hidden(self.client.get(path))

    def test_publication_failure_after_flush_restores_catalog(self):
        from sqlalchemy import event
        from api.cataloging.works.models import WorkBibliographicContent

        wid, path = self.create_workspace()
        works = set(self.session.scalars(select(Work.id)))
        contents = set(self.session.scalars(select(WorkBibliographicContent.work_id)))

        def fail_insert(mapper, connection, record):
            raise RuntimeError("falha de persistência simulada")

        event.listen(WorkspacePublicationRecord, "after_insert", fail_insert)
        try:
            with self.assertRaisesRegex(RuntimeError, "falha de persistência"):
                self.client.post(path + "/publication")
        finally:
            event.remove(WorkspacePublicationRecord, "after_insert", fail_insert)
        self.assertEqual(self.session.get(Workspace, wid).state, "open")
        self.assertIsNone(self.session.get(WorkspacePublicationRecord, (wid, "$")))
        self.assertEqual(set(self.session.scalars(select(Work.id))), works)
        self.assertEqual(set(self.session.scalars(select(WorkBibliographicContent.work_id))), contents)

    def test_creator_revision_author_and_publisher_are_independent(self):
        wid, path = self.create_workspace()
        workspace = self.session.get(Workspace, wid)
        creator = UUID(self.client.get("/users/me").json()["id"])
        self.assertEqual((workspace.created_by.id, workspace.owner.id), (creator, creator))
        self.as_identity(B)
        editor = UUID(self.client.get("/users/me").json()["id"])
        workspace.owner_id = editor
        self.session.commit()
        self.as_identity(A)
        self.assert_hidden(self.client.get(path))
        self.as_identity(B)
        self.assertEqual(self.client.put(path, json=CONTENT, headers={"If-Match": '"1"'}).status_code, 204)
        self.assertEqual(self.client.put(path, json={}, headers={"If-Match": '"1"'}).status_code, 412)
        self.as_identity(replace(B, subject="publicador"))
        publisher = UUID(self.client.get("/users/me").json()["id"])
        workspace.owner_id = publisher
        self.session.commit()
        workspace.owner.status = "blocked"
        self.session.commit()
        self.assertEqual(self.client.post(path + "/publication").status_code, 403)
        workspace.owner.status = "active"
        self.session.commit()
        first = self.client.post(path + "/publication")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.headers['cache-control'], 'private, no-store')
        self.assertEqual(first.json()['records'][0]['published_by']['id'], str(publisher))
        record = self.session.get(WorkspacePublicationRecord, (wid, "$"))
        stamp = record.published_at
        self.assertEqual(first.json()['records'][0]['published_at'], stamp.isoformat().replace('+00:00', 'Z'))
        self.assertIsNotNone(stamp.utcoffset())
        self.assertEqual(record.published_by.id, publisher)
        self.assertEqual((workspace.created_by.id, workspace.owner.id), (creator, publisher))
        self.assertEqual([self.session.get(WorkspaceRevision, (wid, n)).author.id for n in (1, 2)],
                         [creator, editor])
        detail = self.client.get(path).json()
        self.assertEqual(detail["created_by"]["id"], str(creator))
        self.assertEqual(detail["owner"]["id"], str(publisher))
        self.assertEqual(detail["last_modified_by"]["id"], str(editor))
        self.assertEqual(detail["publication_records"], first.json()["records"])
        self.assertEqual(self.client.get(ROOT).json()["items"][0]["last_modified_by"]["id"], str(editor))
        workspace.owner_id = editor
        self.session.commit()
        self.assert_hidden(self.client.post(path + "/publication"))
        self.as_identity(B)
        repeated = self.client.post(path + "/publication")
        self.assertEqual((repeated.status_code, repeated.json()), (200, first.json()))
        self.assertEqual((record.published_by_id, record.published_at), (publisher, stamp))
        record.published_by_id = record.published_at = None
        self.session.commit()
        self.assertEqual(self.client.post(path + "/publication").status_code, 200)
        self.assertEqual((record.published_by_id, record.published_at), (None, None))
        historical = self.client.post(path + "/publication")
        self.assertEqual(historical.json()['records'][0]['published_by'], None)
        self.assertEqual(historical.json()['records'][0]['published_at'], None)

    def test_list_isolates_items_total_and_pages(self):
        a_ids = {str(self.create_workspace()[0]) for _ in range(2)}
        self.as_identity(B)
        self.assertEqual(self.client.get(ROOT).json(), {'items': [], 'total': 0, 'limit': 20, 'offset': 0})
        b_id, _ = self.create_workspace()
        result = self.client.get(ROOT).json()
        self.assertEqual((result['total'], [r['id'] for r in result['items']]), (1, [str(b_id)]))
        self.as_identity(A)
        seen = []
        for offset in range(3):
            page = self.client.get(ROOT, params={'limit': 1, 'offset': offset}).json()
            self.assertEqual((page['total'], page['limit'], page['offset']), (2, 1, offset))
            self.assertEqual(len(page['items']), int(offset < 2))
            seen.extend(item['id'] for item in page['items'])
        self.assertEqual(set(seen), a_ids)

    def test_update_preconditions_and_unauthorized_attempts_leave_no_changes(self):
        workspace_id, path = self.create_workspace()
        before = self.snapshot(workspace_id)
        missing = f'{ROOT}/{uuid4()}'
        self.as_identity(B)
        for tag in ('"1"', '"99"'):
            for url in (path, missing):
                self.assert_hidden(self.client.put(url, json={}, headers={'If-Match': tag}))
        for url in (path, missing):
            self.assertEqual(self.client.put(url, json={}).status_code, 428)
        self.as_identity(A)
        self.assertEqual(self.client.put(path, json={}, headers={'If-Match': '"99"'}).status_code, 412)
        self.assertEqual(self.snapshot(workspace_id), before)
        content = CONTENT | {'owner_id': B.id, 'author_id': B.id, 'current_revision': 99, 'state': 'published'}
        response = self.client.put(path, json=content, headers={'If-Match': '"1"'})
        self.assertEqual((response.status_code, response.headers['etag']), (204, '"2"'))
        owner, state, revision, _, revisions, profiles = self.snapshot(workspace_id)
        uid = before[0]
        self.assertEqual((owner, state, revision), (uid, 'open', 2))
        self.assertEqual(revisions, [(1, uid, CONTENT), (2, uid, content)])
        self.assertEqual(profiles, [(1, '$', BINDING['profile_id'], '1.0.0'),
                                    (2, '$', BINDING['profile_id'], '1.0.0')])

    def test_delete_cannot_remove_another_users_workspace_or_revisions(self):
        workspace_id, path = self.create_workspace()
        self.assertEqual(self.client.put(path, json=CONTENT, headers={'If-Match': '"1"'}).status_code, 204)
        before = self.snapshot(workspace_id)
        self.as_identity(B)
        self.assert_hidden(self.client.delete(path))
        self.assert_hidden(self.client.delete(f'{ROOT}/{uuid4()}'))
        self.assertEqual(self.snapshot(workspace_id), before)
        self.as_identity(A)
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertIsNone(self.session.get(Workspace, workspace_id))
        for model in (WorkspaceRevision, WorkspaceRevisionProfile):
            self.assertEqual(self.session.scalars(select(model).filter_by(workspace_id=workspace_id)).all(), [])

    def test_validation_does_not_disclose_issues_or_profiles(self):
        _, path = self.create_workspace()
        self.assertEqual(self.client.put(path, json={}, headers={'If-Match': '"1"'}).status_code, 204)
        response = self.client.post(path + '/validation')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['profiles'], [BINDING])
        self.assertEqual(response.json()['revision'], 2)
        self.assertTrue(response.json()['errors'])
        self.as_identity(B)
        self.assert_hidden(self.client.post(path + '/validation'))
        self.assert_hidden(self.client.post(f'{ROOT}/{uuid4()}/validation'))

    def test_publication_remains_atomic_and_idempotent_only_for_owner(self):
        workspace_id, path = self.create_workspace()
        before = self.snapshot(workspace_id)
        works = set(self.session.scalars(select(Work.id)))
        self.as_identity(B)
        self.assert_hidden(self.client.post(path + '/publication'))
        self.assert_hidden(self.client.post(f'{ROOT}/{uuid4()}/publication'))
        self.assertEqual(self.snapshot(workspace_id), before)
        self.assertEqual(set(self.session.scalars(select(Work.id))), works)
        records = select(WorkspacePublicationRecord).filter_by(workspace_id=workspace_id)
        self.assertEqual(self.session.scalars(records).all(), [])
        self.as_identity(A)
        published = self.client.post(path + '/publication')
        self.assertEqual(published.status_code, 201, published.text)
        work_id = UUID(published.json()['records'][0]['id'])
        self.assertEqual(set(self.session.scalars(select(Work.id))), works | {work_id})
        self.assertEqual(self.session.scalars(records).one().work_id, work_id)
        after = self.snapshot(workspace_id)
        self.assertEqual(after[1], 'published')
        repeated = self.client.post(path + '/publication')
        self.assertEqual((repeated.status_code, repeated.json()), (200, published.json()))
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.put(path, json={}, headers={'If-Match': '"1"'}).status_code, 409)
        self.assertEqual(self.client.delete(path).status_code, 409)
        self.as_identity(B)
        self.assert_hidden(self.client.post(path + '/publication'))
        self.assertEqual(self.snapshot(workspace_id), after)
        self.assertEqual(set(self.session.scalars(select(Work.id))), works | {work_id})
        self.assertEqual(self.session.scalars(records).one().work_id, work_id)

    def test_same_subject_from_another_issuer_is_isolated_at_service_layer(self):
        workspace_id, _ = self.create_workspace()
        other = Identity('https://other.example.org/realms/libris', A.subject)
        self.assertRegex(A.id, r'^oidc:[0-9a-f]{64}$')
        self.assertNotEqual(A.id, other.id)
        uid = UUID(self.client.get("/users/me").json()["id"])
        self.as_identity(other)
        other_uid = UUID(self.client.get("/users/me").json()["id"])
        self.assertEqual(self.snapshot(workspace_id)[0], uid)
        self.assertEqual(service.get(self.session, workspace_id, uid).id, workspace_id)
        with self.assertRaises(HTTPException) as error:
            service.get(self.session, workspace_id, other_uid)
        self.assertEqual((error.exception.status_code, error.exception.detail), (404, NOT_FOUND['detail']))

@unittest.skipUnless(os.getenv('LIBRIS_TEST_DATABASE') == '1', 'requer PostgreSQL de teste migrado')
class ProvisioningTransactionTest(unittest.TestCase):
    def test_list_commits_creation_and_sync_once_per_request(self):
        identity = replace(A, subject=str(uuid4()), display_name="Primeiro nome")
        calls = []

        def authenticate():
            calls.append(identity)
            return identity

        def cleanup():
            with Session(engine) as session, session.begin():
                external = session.scalar(query)
                if external:
                    user = external.user
                    session.delete(external)
                    session.flush()
                    session.delete(user)

        query = select(UserIdentity).filter_by(issuer=identity.issuer, subject=identity.subject)
        self.addCleanup(cleanup)
        self.enterContext(patch.dict(app.dependency_overrides, {authenticated_identity: authenticate}))
        client = self.enterContext(TestClient(app))
        ids = []
        for name in ("Primeiro nome", "Segundo nome"):
            identity = replace(identity, display_name=name)
            self.assertEqual(client.get(ROOT).status_code, 200)
            with Session(engine) as session:
                external = session.scalars(query).one()
                ids.append(external.user_id)
                self.assertEqual(external.user.display_name, name)
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(len(calls), 2)
