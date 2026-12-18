import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from fastapi import HTTPException
from api.cataloging.workspaces.validation import validate
from api.cataloging.workspaces.reference_validation import validate_references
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

    def test_authority_references_are_resolved_and_paths_preserved(self):
        authority_id = uuid4()
        definition = {'fields': {'items': {'value_type': 'reference', 'max_occurs': None,
            'lookup': {'kind': 'authority', 'id': 'agent'}}}}
        self.session.execute.return_value.all.return_value = []
        errors, warnings = validate_references(self.session, definition,
            {'items': [str(authority_id), 'not-a-uuid', str(authority_id)]})
        self.assertEqual([(item.code, item.field) for item in errors], [
            ('invalid_reference_id', '/items/1'),
            ('authority_not_found', '/items/0'), ('authority_not_found', '/items/2')])
        self.assertEqual(warnings, [])

    def test_vocabulary_uses_fixed_default_version_and_warns_deprecated(self):
        uri = 'http://example.org/concept'
        definition = {'fields': {'term': {'value_type': 'reference', 'lookup': {
            'kind': 'vocabulary', 'id': 'loc-languages'}}}}
        vocabulary = SimpleNamespace(id='loc-languages', scheme_uri='https://scheme')
        self.session.get.return_value = vocabulary
        self.session.scalar.return_value = '1.0.0'
        self.session.execute.return_value.all.return_value = [(uri, 'deprecated')]
        errors, warnings = validate_references(self.session, definition, {'term': uri})
        self.assertEqual(errors, [])
        self.assertEqual([(item.code, item.field) for item in warnings], [('deprecated_concept', '/term')])

    def test_validation_persists_invalid_state(self):
        self.row.content = {'title': {}}
        result = validate(self.session, self.id, self.user_id)
        self.assertFalse(result.valid)
        update_call = self.session.execute.call_args_list[-1]
        self.assertFalse(update_call.args[0].compile().params['valid'])
