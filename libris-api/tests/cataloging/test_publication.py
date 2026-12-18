import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi import HTTPException
from api.cataloging.workspaces import publication, service
from api.cataloging.workspaces.models import Workspace, WorkspacePublicationRecord
from api.cataloging.workspaces.schemas import WorkspaceValidation, ValidationProfile, ValidationIssue
from api.cataloging.works.models import Work, WorkBibliographicContent
from api.cataloging.works.models import WorkContribution
from api.main import app


class PublicationTest(unittest.TestCase):
    def setUp(self):
        self.id = uuid4()
        self.user_id = uuid4()
        self.session = Mock()
        self.workspace = Workspace(id=self.id, owner_id=self.user_id, state='open', current_revision=2)
        self.session.scalar.return_value = self.workspace
        self.result = WorkspaceValidation(workspace_id=self.id, revision=2, valid=True, errors=[], warnings=[],
            profiles=[ValidationProfile(entity_key='$', profile_id='bibframe-work-default', profile_version='1.0.0')])
        self.content = {'title': {'main_title': 'Obra'}, 'language': ['http://example.org/por']}

    def publish(self):
        from api.cataloging.workspaces.schemas import PublicationRecord
        from api.users.schemas import UserSummary
        def persisted_records(*_):
            record = next(call.args[0] for call in self.session.add.call_args_list
                          if isinstance(call.args[0], WorkspacePublicationRecord))
            return [PublicationRecord(entity_key=record.entity_key, entity_type=record.entity_type,
                id=record.work_id, published_by=UserSummary(id=self.user_id, display_name="Tester", picture_url=None),
                published_at=None)]
        with patch.object(publication.validation, 'validate_snapshot', return_value=(self.result, self.content)) as validate, \
             patch.object(publication, 'records_for_workspace', side_effect=persisted_records):
            result = publication.publish(self.session, self.id, self.user_id)
        validate.assert_called_once_with(self.session, self.id, self.user_id)
        return result

    def test_valid_publication_and_snapshot(self):
        result, created = self.publish()
        self.assertTrue(created)
        self.assertEqual((result.revision, result.records[0].entity_key, self.workspace.state), (2, '$', 'published'))
        work, content, record = [call.args[0] for call in self.session.add.call_args_list]
        self.assertIsInstance(work, Work)
        self.assertEqual((work.id, work.preferred_title), (result.records[0].id, 'Obra'))
        self.assertIsInstance(content, WorkBibliographicContent)
        self.assertEqual(content.content, self.content)
        self.assertEqual((record.work_id, record.revision_no), (work.id, 2))
        self.assertIsNotNone(self.session.scalar.call_args_list[0].args[0]._for_update_arg)
        self.session.commit.assert_called_once()

    def test_invalid_rolls_back(self):
        self.result.valid = False
        self.result.errors = [ValidationIssue(code='required', message='Obrigatório', field='/title')]
        with self.assertRaises(HTTPException) as error:
            self.publish()
        self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(error.exception.detail['errors'][0]['field'], '/title')
        self.assertEqual(self.workspace.state, 'open')
        self.session.add.assert_not_called()
        self.session.rollback.assert_called_once()

    def test_not_found_or_unowned(self):
        self.session.scalar.return_value = None
        with self.assertRaises(HTTPException) as error:
            publication.publish(self.session, self.id, self.user_id)
        self.assertEqual(error.exception.status_code, 404)
        self.session.add.assert_not_called()

    def test_repeat_returns_persisted_id(self):
        work_id = uuid4()
        self.workspace.state = 'published'
        self.session.scalars.return_value.all.return_value = [WorkspacePublicationRecord(
            workspace_id=self.id, revision_no=2, entity_key='$', entity_type='work', work_id=work_id)]
        from api.cataloging.workspaces.schemas import PublicationRecord
        with patch.object(publication, 'records_for_workspace', return_value=[PublicationRecord(
                entity_key='$', entity_type='work', id=work_id, published_by=None, published_at=None)]):
            result, created = publication.publish(self.session, self.id, self.user_id)
        self.assertFalse(created)
        self.assertEqual(result.records[0].id, work_id)
        self.session.add.assert_not_called()

    def test_failure_rolls_back(self):
        self.session.flush.side_effect = RuntimeError('failure')
        with self.assertRaises(RuntimeError):
            self.publish()
        self.assertEqual(self.workspace.state, 'open')
        self.session.rollback.assert_called_once()
        self.session.commit.assert_not_called()

    def test_profile_2_publication_preserves_contribution_occurrences(self):
        agent_a, agent_b = str(uuid4()), str(uuid4())
        self.result.profiles[0].profile_version = '2.0.0'
        self.content = {'title': {'main_title': 'Obra'}, 'contributions': [
            {'agent': agent_a, 'roles': ['urn:aut', 'urn:edt']},
            {'agent': agent_b, 'roles': []},
            {'agent': agent_a, 'roles': ['urn:aut']},
        ]}
        self.publish()
        rows = self.session.add_all.call_args.args[0]
        self.assertEqual([(row.authority_id, row.role_uri, row.position) for row in rows], [
            (UUID(agent_a), 'urn:aut', 0), (UUID(agent_a), 'urn:edt', 0),
            (UUID(agent_b), None, 1), (UUID(agent_a), 'urn:aut', 2),
        ])

    def test_profile_2_without_contributions(self):
        self.result.profiles[0].profile_version = '2.0.0'
        self.content = {'title': {'main_title': 'Obra'}}
        self.publish()
        self.session.add_all.assert_called_once_with([])

    def test_unsupported_profile_rejected(self):
        self.result.profiles[0].profile_version = '9.9.9'
        with self.assertRaises(HTTPException) as error:
            self.publish()
        self.assertEqual(error.exception.status_code, 409)
        self.session.add.assert_not_called()

    def test_published_workspace_cannot_be_edited(self):
        self.workspace.state = 'published'
        with self.assertRaises(HTTPException) as error:
            service.update(self.session, self.id, {}, '"2"', self.user_id)
        self.assertEqual(error.exception.status_code, 409)

    def test_openapi(self):
        operation = app.openapi()['paths']['/bibliographic/workspaces/{workspace_id}/publication']['post']
        self.assertIn('security', operation)
        self.assertTrue({'200', '201', '404', '409', '422', '503'} <= set(operation['responses']))


from .test_workspaces import WorkspaceListIntegrationTest, payload
from sqlalchemy import func, select
from uuid import UUID


class PublicationIntegrationTest(WorkspaceListIntegrationTest):
    def test_publication_flow_and_access(self):
        created = self.client.post('/bibliographic/workspaces', json=payload({}))
        path = created.headers['location']
        invalid = self.client.post(path + '/publication')
        self.assertEqual(invalid.status_code, 422)
        self.assertFalse(invalid.json()['detail']['valid'])
        self.assertEqual(self.session.scalar(select(func.count()).select_from(WorkspacePublicationRecord).where(WorkspacePublicationRecord.workspace_id == UUID(created.json()['id']))), 0)
        self.assertEqual(self.session.get(Workspace, UUID(created.json()['id'])).state, 'open')
        updated = self.client.put(path, json={'title': {'main_title': 'Publicado'}, 'language': ['urn:language']},
                                  headers={'If-Match': '"1"'})
        self.assertEqual(updated.status_code, 204)
        other = self.make_token(sub='other')
        self.assertEqual(self.client.post(path + '/publication', headers={'Authorization': f'Bearer {other}'}).status_code, 404)
        self.assertEqual(self.client.post(f'/bibliographic/workspaces/{uuid4()}/publication').status_code, 404)
        first = self.client.post(path + '/publication')
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json()['revision'], 2)
        record = first.json()['records'][0]
        work = self.session.get(Work, UUID(record['id']))
        self.assertEqual(work.preferred_title, 'Publicado')
        self.assertEqual(self.session.get(WorkBibliographicContent, work.id).content['language'], ['urn:language'])
        self.assertEqual(self.client.post(path + '/publication').json(), first.json())
        self.assertEqual(self.client.post(path + '/publication').status_code, 200)
        self.assertEqual(self.session.scalar(select(func.count()).select_from(Work).where(Work.id == work.id)), 1)
        self.assertEqual(self.client.put(path, json={}, headers={'If-Match': '"2"'}).status_code, 409)
