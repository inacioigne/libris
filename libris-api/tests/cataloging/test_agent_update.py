"""Testes unitários dos contratos e do parser de concorrência do PUT."""
import unittest
from pydantic import ValidationError

from api.cataloging.authorities.router import _parse_if_match
from api.cataloging.authorities.schemas import AgentUpdateRequest
from fastapi import HTTPException


class AgentUpdateContractTest(unittest.TestCase):
    def valid(self, **data):
        return AgentUpdateRequest(profile_id="agent-person", profile_version="1.0.0", data={
            "preferred_label": "Maria Silva", "sort_label": None, "content": {}, "labels": [], "identifiers": [], **data
        })

    def test_requires_all_replacement_properties(self):
        with self.assertRaises(ValidationError):
            AgentUpdateRequest(profile_id="agent-person", profile_version="1.0.0", data={"preferred_label": "Maria"})

    def test_empty_collections_and_null_sort_label_are_valid(self):
        request = self.valid()
        self.assertEqual(request.data["labels"], [])
        self.assertEqual(request.data["identifiers"], [])
        self.assertIsNone(request.data["sort_label"])

    def test_if_match_accepts_only_single_quoted_positive_numeric_tag(self):
        self.assertEqual(_parse_if_match('"25"'), 25)
        for value in ("25", '"01"', '"0"', '"1", "2"', "*", '"99999999999999999999"'):
            with self.subTest(value=value), self.assertRaises(HTTPException) as err:
                _parse_if_match(value)
            self.assertEqual(err.exception.status_code, 400)
        with self.assertRaises(HTTPException) as err:
            _parse_if_match('W/"1"')
        self.assertEqual(err.exception.status_code, 412)
        with self.assertRaises(HTTPException) as err:
            _parse_if_match(None)
        self.assertEqual(err.exception.status_code, 428)


if __name__ == "__main__":
    unittest.main()
