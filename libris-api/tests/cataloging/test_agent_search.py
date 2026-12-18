"""Testes de construção SQL e contrato da pesquisa de agentes."""
import unittest

from sqlalchemy.dialects import postgresql

from api.cataloging.authorities.search import search_agents


class _Rows:
    def all(self):
        return []


class _Session:
    def __init__(self):
        self.statements = []

    def scalar(self, statement):
        self.statements.append(statement)
        return 0

    def execute(self, statement):
        self.statements.append(statement)
        return _Rows()


class AgentSearchQueryTest(unittest.TestCase):
    def run_search(self, **params):
        session = _Session()
        result = search_agents(session, class_uri=None, profile_id=None, status="active",
                               limit=20, offset=0, **params)
        self.assertEqual((result.items, result.total, result.limit, result.offset), ([], 0, 20, 0))
        return session

    def test_name_search_is_bound_and_deduplicated_before_pagination(self):
        session = self.run_search(q=" Silva   José ", scheme=None, identifier=None)
        sql = str(session.statements[-1].compile(dialect=postgresql.dialect()))
        self.assertIn("row_number() OVER (PARTITION BY agent_matches.authority_id", sql)
        self.assertIn("ESCAPE", sql)
        self.assertIn("HAVING count(distinct(agent_matches.source)) = 1", sql)
        self.assertIn("LIMIT", sql)

    def test_identifier_and_name_are_both_required_when_combined(self):
        session = self.run_search(q="José", scheme="orcid", identifier="0000-0002-1825-0097")
        sql = str(session.statements[-1].compile(dialect=postgresql.dialect()))
        self.assertIn("count(distinct(agent_matches.source))", sql)
        self.assertIn("agent_matches.source", sql)

    def test_identifier_only_search_is_exact(self):
        session = self.run_search(q=None, scheme="orcid", identifier="0000-0002-1825-0097")
        sql = str(session.statements[-1].compile(dialect=postgresql.dialect()))
        self.assertIn("authority_identifiers.normalized_value", sql)
        self.assertIn("authority_identifiers.scheme", sql)


if __name__ == "__main__":
    unittest.main()
