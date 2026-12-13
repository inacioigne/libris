"""Migração de atribuições em um schema descartável do PostgreSQL de testes."""
import os
import unittest
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from api.database import engine


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de testes")
class AttributionMigrationTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(engine.connect())
        self.addCleanup(self.db.begin().rollback)
        schema = f"stage7_{uuid4().hex}"
        self.db.exec_driver_sql(f"CREATE SCHEMA {schema}")
        self.db.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
        self.config = Config("alembic.ini", attributes={"connection": self.db})
        command.upgrade(self.config, "0009")
        self.db.exec_driver_sql("SET CONSTRAINTS ALL DEFERRED")

    def run_sql(self, query, **params):
        return self.db.execute(text(query), params)

    def user(self):
        return self.run_sql("INSERT INTO users(display_name) VALUES ('Teste') RETURNING id").scalar_one()

    def seed(self, first):
        owner, author, wid = self.user(), self.user(), uuid4()
        self.run_sql("""INSERT INTO workspaces(id,current_revision,owner_id,legacy_owner_id,state,updated_at)
                        VALUES (:w,2,:o,'original','published','2000-01-01')""", w=wid, o=owner)
        for n in ([1, 2] if first else [2]):
            self.run_sql("""INSERT INTO workspace_revisions(workspace_id,revision_no,author_id,content,legacy_author_id)
                            VALUES (:w,:n,:u,'{"title":["É"]}','histórico')""", w=wid, n=n, u=author if n == 1 else owner)
        work = uuid4()
        self.run_sql("INSERT INTO works(id,preferred_title) VALUES (:w,'Teste')", w=work)
        self.run_sql("INSERT INTO workspace_publication_records VALUES (:w,'$',2,'work',:id)", w=wid, id=work)
        return author

    def snapshot(self):
        return [self.run_sql(f"SELECT to_jsonb(t) FROM {table} t ORDER BY 1").scalars().all()
                for table in ("workspaces", "workspace_revisions", "workspace_publication_records", "works")]

    def test_empty(self):
        command.upgrade(self.config, "0010")

    def test_single_revision(self):
        uid, wid = self.user(), uuid4()
        self.run_sql("INSERT INTO workspaces(id,current_revision,owner_id) VALUES (:w,1,:u)", w=wid, u=uid)
        self.run_sql("""INSERT INTO workspace_revisions(workspace_id,revision_no,author_id,content)
                        VALUES (:w,1,:u,'{}')""", w=wid, u=uid)
        command.upgrade(self.config, "0010")
        self.assertEqual(self.run_sql("SELECT created_by_id FROM workspaces").scalar_one(), uid)

    def test_missing_first_revision(self):
        self.seed(False)
        before = self.snapshot()
        with self.assertRaisesRegex(RuntimeError, "sem revisão 1"), self.db.begin_nested():
            command.upgrade(self.config, "0010")
        self.assertEqual(self.run_sql("SELECT version_num FROM alembic_version").scalar_one(), "0009")
        self.assertEqual(self.snapshot(), before)

    def test_history_constraints_and_roundtrip(self):
        author = self.seed(True)
        before = self.snapshot()
        command.upgrade(self.config, "0010")
        self.assertEqual(self.run_sql("SELECT created_by_id FROM workspaces").scalar_one(), author)
        pub = "workspace_publication_records"
        self.assertEqual(tuple(self.run_sql(f"SELECT published_by_id,published_at FROM {pub}").one()), (None, None))
        for table, field in (("workspaces", "created_by_id"), (pub, "published_by_id")):
            inspector = inspect(self.db)
            column = next(c for c in inspector.get_columns(table) if c["name"] == field)
            self.assertEqual((str(column["type"]), column["nullable"]), ("UUID", table == pub))
            self.assertIn(f"ix_{table}_{field}", [i["name"] for i in inspector.get_indexes(table)])
            extra = ",published_at=now()" if table == pub else ""
            with self.assertRaises(IntegrityError), self.db.begin_nested():
                self.run_sql(f"UPDATE {table} SET {field}=:u{extra}", u=uuid4())
            # Um usuário referenciado exclusivamente pela FK sob teste.
            uid = self.user()
            self.run_sql(f"UPDATE {table} SET {field}=:u{extra}", u=uid)
            with self.assertRaises(IntegrityError) as caught, self.db.begin_nested():
                self.run_sql("DELETE FROM users WHERE id=:u", u=uid)
            self.assertEqual(caught.exception.orig.diag.constraint_name, f"fk_{table}_{field}_users")
            self.run_sql("UPDATE users SET status='inactive' WHERE id=:u", u=uid)
            self.assertEqual(self.run_sql(f"SELECT {field} FROM {table}").scalar_one(), uid)
        for field in ("published_by_id", "published_at"):
            with self.assertRaises(IntegrityError) as caught, self.db.begin_nested():
                self.run_sql(f"UPDATE {pub} SET {field}=NULL")
            self.assertEqual(caught.exception.orig.diag.constraint_name, "ck_publication_record_publication_metadata")
        command.downgrade(self.config, "0009")
        self.assertEqual(self.snapshot(), before)
        command.upgrade(self.config, "0010")
        self.assertEqual(self.run_sql("SELECT created_by_id FROM workspaces").scalar_one(), author)
