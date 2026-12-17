import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from fastapi import HTTPException
from api.cataloging.workspaces.validation import validate
from api.main import app


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.id = uuid4()
        self.user_id = uuid4()
        self.profile = json.loads((Path(__file__).parents[2] / 'cataloging_profiles/work/profiles/bibframe-work-default/2.0.0.json').read_text())
        self.session = Mock()
        self.row = SimpleNamespace(revision_no=3, content={'title': {'main_title': 'Obra'}},
                                   entity_key='$', profile_id=self.profile['id'], profile_version='2.0.0', definition=self.profile)
        self.session.execute.return_value.all.return_value = [self.row]

    def test_valid_and_repeatable_without_mutation(self):
        first = validate(self.session, self.id, self.user_id)
        self.assertEqual(first, validate(self.session, self.id, self.user_id))
        self.assertTrue(first.valid)
        self.assertEqual((first.errors, first.warnings, first.revision), ([], [], 3))
        self.assertEqual(self.session.commit.call_count, 2)
        self.session.add.assert_not_called()

    def test_multiple_nested_errors_and_occurrence(self):
        self.row.content = {'title': {}, 'contributions': [{}, {}], 'language': [42]}
        result = validate(self.session, self.id, self.user_id)
        self.assertFalse(result.valid)
        self.assertEqual([(e.code, e.field) for e in result.errors],
                         [('required', '/title/main_title'), ('type', '/language/0'),
                          ('required', '/contributions/0/agent'), ('required', '/contributions/1/agent')])

    def test_exact_version_and_operational_errors(self):
        self.assertEqual(validate(self.session, self.id, self.user_id).profiles[0].profile_version, '2.0.0')
        self.row.definition = None
        with self.assertRaises(HTTPException) as error:
            validate(self.session, self.id, self.user_id)
        self.assertEqual(error.exception.status_code, 503)

    def test_missing_or_missing_revision(self):
        for rows in ([], [SimpleNamespace(revision_no=None)]):
            self.session.execute.return_value.all.return_value = rows
            with self.assertRaises(HTTPException) as error:
                validate(self.session, self.id, self.user_id)
            self.assertEqual(error.exception.status_code, 404)

    def test_openapi(self):
        operation = app.openapi()['paths']['/bibliographic/workspaces/{workspace_id}/validation']['post']
        self.assertIn('security', operation)
        self.assertNotIn('requestBody', operation)
        self.assertIn('200', operation['responses'])
