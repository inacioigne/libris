"""Normalização pura e integração PostgreSQL para o modelo de autoridades."""
import os
import unittest
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.cataloging.authorities.models import (
    Agent, Authority, AuthorityIdentifier, AuthorityLabel, normalize_identifier, normalize_label,
)
from api.cataloging.works.models import Work, WorkContribution
from api.database import Base, engine as application_engine
from api.users.models import User


class AuthorityNormalizationTest(unittest.TestCase):
    def test_names(self):
        self.assertEqual(normalize_label("  José   da Silva  "), "jose da silva")

    def test_preferred_label_is_normalized_on_creation_and_update(self):
        authority = Authority(type="agent", preferred_label="José  da Silva")
        self.assertEqual(authority.normalized_preferred_label, "jose da silva")
        authority.preferred_label = "MARIA"
        self.assertEqual(authority.normalized_preferred_label, "maria")

    def test_identifiers(self):
        self.assertEqual(normalize_identifier("ORCID", "0000-0002-1825-0097"), "0000000218250097")
        self.assertEqual(normalize_identifier("viaf", "  123  "), "123")

    def test_identifier_normalization_is_independent_of_assignment_order(self):
        value = "0000-0002-1825-0097"
        for fields in ({"scheme": " ORCID ", "value": value}, {"value": value, "scheme": " ORCID "}):
            with self.subTest(fields=list(fields)):
                identifier = AuthorityIdentifier(**fields)
                self.assertEqual(identifier.scheme, "orcid")
                self.assertEqual(identifier.value, value)
                self.assertEqual(identifier.normalized_value, "0000000218250097")


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL descartável")
class AuthorityPostgresTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(application_engine.connect())
        self.addCleanup(self.db.begin().rollback)
        self.db.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        schema = f"authority_{uuid4().hex}"
        self.db.exec_driver_sql(f"CREATE SCHEMA {schema}")
        self.db.exec_driver_sql(f"SET LOCAL search_path TO {schema}, public")
        # Create tables in the isolated schema using the same connection/search_path.
        Base.metadata.create_all(self.db, tables=[User.__table__, Authority.__table__, Agent.__table__, AuthorityLabel.__table__, AuthorityIdentifier.__table__, Work.__table__, WorkContribution.__table__])
        self.session = self.enterContext(Session(self.db))

    def authority(self, label="Nome", kind="agent"):
        authority = Authority(type=kind, preferred_label=label)
        self.session.add(authority)
        self.session.flush()
        return authority

    def test_defaults_relations_and_audit(self):
        user = User(display_name="Catalogador")
        authority = Authority(type="agent", preferred_label="Assis", created_by=user, updated_by=user)
        authority.agent = Agent(class_uri="http://id.loc.gov/ontologies/bibframe/Person")
        self.session.add(authority)
        self.session.flush()
        self.assertEqual((authority.status, authority.current_revision), ("active", 1))
        self.assertIsNotNone(authority.created_at.tzinfo)
        self.assertEqual(authority.agent.content, {})

    def test_label_normalization_and_null_language_uniqueness(self):
        authority = self.authority()
        authority.labels.extend([AuthorityLabel(label="  José   da Silva  "), AuthorityLabel(label="Outro")])
        self.session.flush()
        self.assertEqual(authority.labels[0].normalized_label, "jose da silva")
        authority.labels.append(AuthorityLabel(label="JOSE DA SILVA"))
        with self.assertRaises(IntegrityError):
            self.session.flush()

    def test_identifiers_global_uniqueness(self):
        first, second = self.authority(), self.authority("Outra")
        first.identifiers.append(AuthorityIdentifier(scheme="ORCID", value="0000-0002-1825-0097"))
        self.session.flush()
        item = first.identifiers[0]
        self.assertEqual((item.scheme, item.normalized_value), ("orcid", "0000000218250097"))
        second.identifiers.append(AuthorityIdentifier(scheme="orcid", value="https://orcid.org/0000000218250097"))
        with self.assertRaises(IntegrityError):
            self.session.flush()

    def test_agent_root_must_be_object_and_type_constrained_values(self):
        authority = self.authority()
        authority.agent = Agent(class_uri="http://id.loc.gov/ontologies/bibframe/Organization", content=["invalid"])
        with self.assertRaises(IntegrityError):
            self.session.flush()

    def test_agent_association_rejects_non_agent_authority_in_orm(self):
        authority = self.authority(kind="place")
        authority.agent = Agent(class_uri="http://id.loc.gov/ontologies/bibframe/Agent")
        with self.assertRaisesRegex(ValueError, "tipo 'agent'"):
            self.session.flush()

    def test_contribution_prevents_authority_delete(self):
        authority = self.authority()
        work = Work(preferred_title="Obra")
        self.session.add(work)
        self.session.flush()
        self.session.add(WorkContribution(work_id=work.id, authority_id=authority.id, role_uri="author"))
        self.session.flush()
        with self.assertRaises(IntegrityError):
            self.session.delete(authority)
            self.session.flush()
