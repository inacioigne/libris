"""Backfill e índices da infraestrutura de pesquisa em PostgreSQL descartável."""
import os
import unittest
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from api.database import engine


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL descartável")
class AuthoritySearchMigrationTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(engine.connect())
        self.addCleanup(self.db.begin().rollback)
        schema = f"authority_search_{uuid4().hex}"
        self.db.exec_driver_sql(f"CREATE SCHEMA {schema}")
        self.db.exec_driver_sql(f"SET LOCAL search_path TO {schema}, public")
        self.config = Config("alembic.ini", attributes={"connection": self.db})
        command.upgrade(self.config, "0015")

    def test_backfill_search_indexes_and_downgrade(self):
        authority_id = uuid4()
        self.db.execute(text("INSERT INTO authorities(id,type,preferred_label) VALUES (:id,'agent','José   da Silva')"), {"id": authority_id})
        command.upgrade(self.config, "0016")
        self.assertEqual(self.db.execute(text("SELECT preferred_label,normalized_preferred_label FROM authorities WHERE id=:id"), {"id": authority_id}).one(),
                         ("José   da Silva", "jose da silva"))
        self.assertEqual(self.db.execute(text("SELECT count(*) FROM pg_indexes WHERE schemaname=current_schema() AND indexname IN ('ix_authorities_normalized_label_trgm','ix_authority_labels_normalized_label_trgm')")).scalar_one(), 2)
        command.downgrade(self.config, "0015")
        self.assertEqual(self.db.execute(text("SELECT preferred_label FROM authorities WHERE id=:id"), {"id": authority_id}).scalar_one(), "José   da Silva")
