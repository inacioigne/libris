"""Preservação e ida/volta da migration de autoridade em schema PostgreSQL isolado."""
import os
import unittest
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from api.database import engine


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL descartável")
class AuthorityMigrationTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(engine.connect())
        self.addCleanup(self.db.begin().rollback)
        schema = f"authority_migration_{uuid4().hex}"
        self.db.exec_driver_sql(f"CREATE SCHEMA {schema}")
        self.db.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
        self.config = Config("alembic.ini", attributes={"connection": self.db})
        command.upgrade(self.config, "0012")

    def sql(self, query, **params):
        return self.db.execute(text(query), params)

    def test_existing_authorities_and_contributions_survive_roundtrip(self):
        authority_id, work_id = uuid4(), uuid4()
        self.sql("INSERT INTO authorities(id,type,preferred_label) VALUES (:id,'agent','Nome legado')", id=authority_id)
        self.sql("INSERT INTO works(id,preferred_title) VALUES (:id,'Obra')", id=work_id)
        self.sql("INSERT INTO work_contributions(work_id,authority_id,role_uri,position) VALUES (:w,:a,'author',0)", w=work_id, a=authority_id)
        command.upgrade(self.config, "0013")
        self.assertEqual(self.sql("SELECT id,preferred_label,status,current_revision FROM authorities").one(),
                         (authority_id, "Nome legado", "active", 1))
        self.assertEqual(self.sql("SELECT class_uri,content FROM agents WHERE authority_id=:id", id=authority_id).one(),
                         ("http://id.loc.gov/ontologies/bibframe/Agent", {}))
        self.assertEqual(self.sql("SELECT count(*) FROM work_contributions").scalar_one(), 1)
        command.downgrade(self.config, "0012")
        self.assertEqual(self.sql("SELECT id,preferred_label FROM authorities").one(), (authority_id, "Nome legado"))
        self.assertEqual(self.sql("SELECT count(*) FROM work_contributions").scalar_one(), 1)
        command.upgrade(self.config, "0013")
        self.assertEqual(self.sql("SELECT count(*) FROM agents").scalar_one(), 1)

    def test_blank_legacy_label_stops_without_modifying_data(self):
        authority_id = uuid4()
        self.sql("INSERT INTO authorities(id,type,preferred_label) VALUES (:id,'agent','   ')", id=authority_id)
        with self.assertRaisesRegex(RuntimeError, "preferred_label vazio"):
            command.upgrade(self.config, "0013")
        self.assertEqual(self.sql("SELECT preferred_label FROM authorities WHERE id=:id", id=authority_id).scalar_one(), "   ")

    def test_profile_binding_constraints_and_legacy_rows(self):
        authority_id = uuid4()
        self.sql("INSERT INTO authorities(id,type,preferred_label) VALUES (:id,'agent','Legado')", id=authority_id)
        command.upgrade(self.config, "0015")
        self.assertEqual(self.sql("SELECT profile_id,profile_version FROM agents WHERE authority_id=:id", id=authority_id).one(), (None, None))
        self.sql("INSERT INTO cataloging_profiles(id,entity_type) VALUES ('agent-person','agent')")
        self.sql("INSERT INTO cataloging_profile_versions(profile_id,version,definition) VALUES ('agent-person','1.0.0','{}'::jsonb)")
        self.sql("UPDATE agents SET profile_id='agent-person',profile_version='1.0.0' WHERE authority_id=:id", id=authority_id)
        with self.assertRaises(IntegrityError):
            with self.db.begin_nested():
                self.sql("UPDATE agents SET profile_version=NULL WHERE authority_id=:id", id=authority_id)
        with self.assertRaises(IntegrityError):
            with self.db.begin_nested():
                self.sql("UPDATE agents SET profile_version='9.9.9' WHERE authority_id=:id", id=authority_id)
        self.assertEqual(self.sql("SELECT profile_version FROM agents WHERE authority_id=:id", id=authority_id).scalar_one(), "1.0.0")
