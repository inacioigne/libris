import os
from datetime import datetime, timezone
import unittest
from uuid import uuid4
from unittest.mock import Mock
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from api.database import engine, get_session
from api.main import app
from api.users.models import User
from api.cataloging.works.models import Work, Authority, WorkContribution, Instance, InstanceIdentifier
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision

class WorkValidationTest(unittest.TestCase):
    def test_invalid_queries_and_openapi(self):
        session = Mock()
        app.dependency_overrides[get_session] = lambda: session
        self.addCleanup(app.dependency_overrides.clear)
        client = TestClient(app)
        for query in ('?q=', '?q=+++', '?isbn=', '?isbn=123', '?q=a&isbn=9788535914849', '?limit=0&q=a'):
            self.assertEqual(client.get('/works' + query).status_code, 422)
        session.execute.assert_not_called()
        examples = app.openapi()['paths']['/works']['get']['responses']['200']['content']['application/json']['examples']
        self.assertEqual(set(examples), {'q', 'isbn'})

@unittest.skipUnless(os.getenv('LIBRIS_TEST_DATABASE') == '1', 'requer PostgreSQL de teste migrado')
class WorkSearchIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection)
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.clear)
        self.addCleanup(self.connection.close)
        self.addCleanup(self.transaction.rollback)
        self.addCleanup(self.session.close)
        self.work = Work(id=uuid4(), preferred_title='Dom Casmurro')
        self.other = Work(id=uuid4(), preferred_title='Dom Casmurro')
        author = Authority(id=uuid4(), type='agent', preferred_label='Machado de Assis')
        self.session.add_all([self.work, self.other, author])
        self.session.flush()
        self.session.add_all([WorkContribution(work_id=self.work.id, authority_id=author.id, role_uri='author', position=0), WorkContribution(work_id=self.work.id, authority_id=author.id, role_uri='writer', position=1)])
        self.instances = [Instance(id=uuid4(), work_id=self.work.id, edition=str(i)) for i in range(3)]
        self.session.add_all(self.instances)
        self.session.flush()
        self.session.add_all([InstanceIdentifier(id=uuid4(), instance_id=self.instances[0].id, scheme='isbn', value='978-85-359-1484-9'), InstanceIdentifier(id=uuid4(), instance_id=self.instances[0].id, scheme='ISBN', value='9788535914849'), InstanceIdentifier(id=uuid4(), instance_id=self.instances[1].id, scheme='isbn', value='9788535914849'), InstanceIdentifier(id=uuid4(), instance_id=self.instances[2].id, scheme='isbn', value='0306406152')])
        user = User(display_name="Teste")
        self.session.add(user)
        self.session.flush()
        workspace_id = uuid4()
        self.session.add(Workspace(id=workspace_id, created_by_id=user.id, owner_id=user.id, current_revision=1))
        self.session.add(WorkspaceRevision(workspace_id=workspace_id, revision_no=1, content={'title': 'Dom Casmurro', 'isbn': '9788535914849'}, author_id=user.id))
        self.session.flush()

    def test_text_and_pagination(self):
        result = self.client.get('/works', params={'q': '  CASMURRO  ', 'limit': 1}).json()
        self.assertEqual(result['total'], 2)
        ids = [result['items'][0]['id'], self.client.get('/works', params={'q': 'casmurro', 'limit': 1, 'offset': 1}).json()['items'][0]['id']]
        self.assertEqual(ids, sorted([str(self.work.id), str(self.other.id)]))
        result = self.client.get('/works', params={'q': 'machado'}).json()
        self.assertEqual([x['id'] for x in result['items']], [str(self.work.id)])
        self.assertEqual(result['items'][0]['authors'], ['Machado de Assis'])
        self.assertEqual(self.client.get('/works?q=semcorrespondencia').json()['items'], [])

    def test_isbn_instances(self):
        compact = self.client.get('/works?isbn=9788535914849').json()
        formatted = self.client.get('/works', params={'isbn': '978-85 359-1484-9'}).json()
        self.assertEqual(compact, formatted)
        self.assertEqual(compact['total'], 1)
        self.assertEqual({i['id'] for i in compact['items'][0]['instances']}, {str(i.id) for i in self.instances[:2]})
        self.assertEqual(self.client.get('/works?isbn=0306406152').json()['total'], 1)
        self.assertEqual(self.client.get('/works?isbn=097522980X').json()['items'], [])

class WorkReuseIntegrationTest(unittest.TestCase):
    def setUp(self):
        from sqlalchemy import create_engine
        from sqlalchemy.pool import StaticPool
        from api.database import Base
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine, tables=[Work.__table__, Authority.__table__, WorkContribution.__table__, Instance.__table__, InstanceIdentifier.__table__])
        self.session = Session(self.engine)
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.clear)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.session.close)
        self.work = Work(id=uuid4(), preferred_title='Obra singular')
        self.other = Work(id=uuid4(), preferred_title='Outra obra')
        self.empty = Work(id=uuid4(), preferred_title='Vazia')
        author = Authority(id=uuid4(), type='agent', preferred_label='Autora')
        self.session.add_all([self.work, self.other, self.empty, author])
        self.session.flush()
        self.session.add(WorkContribution(work_id=self.work.id, authority_id=author.id, role_uri='author', position=0))
        self.first = Instance(id=uuid4(), work_id=self.work.id, title='Título da edição', edition='1ª', publisher='Editora', year=2020, carrier_uri='formato')
        self.second = Instance(id=uuid4(), work_id=self.work.id, edition='2ª')
        self.session.add_all([self.first, self.second, Instance(id=uuid4(), work_id=self.other.id)])
        self.session.flush()
        self.session.add_all([InstanceIdentifier(id=uuid4(), instance_id=self.first.id, scheme='ISBN', value='isbn-a'), InstanceIdentifier(id=uuid4(), instance_id=self.first.id, scheme='isbn', value='isbn-b'), InstanceIdentifier(id=uuid4(), instance_id=self.first.id, scheme='other', value='outro')])
        self.session.commit()

    def test_recent_works_without_filter(self):
        self.work.created_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
        self.other.created_at = datetime(2022, 1, 1, tzinfo=timezone.utc)
        self.empty.created_at = datetime(2021, 1, 1, tzinfo=timezone.utc)
        self.session.commit()
        first = self.client.get('/works?limit=2').json()
        self.assertEqual(first['total'], 3)
        self.assertEqual([item['id'] for item in first['items']], [str(self.other.id), str(self.empty.id)])
        self.assertEqual(self.client.get('/works?limit=2&offset=2').json()['items'][0]['id'], str(self.work.id))
        self.assertEqual(self.client.get('/works?offset=10').json()['items'], [])

    def test_search_to_instance_and_pagination(self):
        work_id = self.client.get('/works', params={'q': 'singular'}).json()['items'][0]['id']
        detail = self.client.get(f'/works/{work_id}')
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json(), {'id': work_id, 'title': 'Obra singular', 'authors': ['Autora']})
        result = self.client.get(f'/works/{work_id}/instances').json()
        self.assertEqual(result['total'], 2)
        self.assertEqual({item['id'] for item in result['items']}, {str(self.first.id), str(self.second.id)})
        first = next(item for item in result['items'] if item['id'] == str(self.first.id))
        self.assertEqual(first['isbn'], ['isbn-a', 'isbn-b'])
        self.assertEqual((first['title'], first['edition'], first['publisher'], first['year'], first['carrier_uri']), ('Título da edição', '1ª', 'Editora', 2020, 'formato'))
        second = next(item for item in result['items'] if item['id'] == str(self.second.id))
        self.assertEqual(second['isbn'], [])
        self.assertIsNone(second['publisher'])
        for item in result['items']:
            self.assertEqual(self.client.get(f"/instances/{item['id']}").json(), item)
            self.assertEqual(item['work_id'], work_id)
        pages = [self.client.get(f'/works/{work_id}/instances', params={'limit': 1, 'offset': n}).json() for n in (0, 1)]
        self.assertEqual([page['items'][0]['id'] for page in pages], sorted([str(self.first.id), str(self.second.id)]))
        self.assertTrue(all(page['total'] == 2 for page in pages))
        self.assertEqual(self.client.get(f'/works/{work_id}/instances?offset=10').json()['items'], [])

    def test_empty_missing_invalid_and_openapi(self):
        self.assertEqual(self.client.get(f'/works/{self.empty.id}/instances').json(), {'items': [], 'total': 0, 'limit': 20, 'offset': 0})
        missing = uuid4()
        for path in (f'/works/{missing}', f'/works/{missing}/instances', f'/instances/{missing}'):
            self.assertEqual(self.client.get(path).status_code, 404)
        for path in ('/works/invalido', '/works/invalido/instances', '/instances/invalido', f'/works/{self.empty.id}/instances?limit=0'):
            self.assertEqual(self.client.get(path).status_code, 422)
        for path in ('/works/{work_id}', '/works/{work_id}/instances', '/instances/{instance_id}'):
            operation = app.openapi()['paths'][path]['get']
            self.assertIn('404', operation['responses'])
            self.assertNotIn('security', operation)
