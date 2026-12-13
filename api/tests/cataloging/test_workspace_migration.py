"""Ida e volta da etapa 6 em schema exclusivo do banco de testes."""
import os
import unittest
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth import Identity
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision
from api.database import engine


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL descartável")
class WorkspaceMigrationTest(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(engine.connect())
        self.addCleanup(self.db.begin().rollback)
        schema = f"stage6_{uuid4().hex}"
        self.db.exec_driver_sql(f"CREATE SCHEMA {schema}")
        self.db.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
        self.config = Config("alembic.ini", attributes={"connection": self.db})
        command.upgrade(self.config, "0008")

    def sql(self, query, **args):
        return self.db.execute(text(query), args)

    def identity(self, uid=None):
        if uid is None:
            uid = self.sql("INSERT INTO users(display_name) VALUES ('Teste') RETURNING id").scalar_one()
        identity = Identity("https://Á.test/", f"测试{uuid4()}")
        self.sql("INSERT INTO user_identities(user_id,issuer,subject) VALUES (:u,:i,:s)",
                 u=uid, i=identity.issuer, s=identity.subject)
        return uid, identity.id

    def workspace(self, owner, author):
        wid = uuid4()
        self.sql("INSERT INTO workspaces(id,current_revision,owner_id) VALUES (:w,1,:o)", w=wid, o=owner)
        self.sql("""INSERT INTO workspace_revisions(workspace_id,revision_no,content,author_id)
                    VALUES (:w,1,'{"title":["É"]}',:a)""", w=wid, a=author)
        return wid

    def snapshot(self):
        tables = ("workspaces", "workspace_revisions", "workspace_revision_profiles",
                  "works", "workspace_publication_records")
        return [self.sql(f"SELECT to_jsonb(t) FROM {table} t ORDER BY 1").scalars().all() for table in tables]

    def upgrade(self):
        command.upgrade(self.config, "0009")

    def downgrade(self):
        command.downgrade(self.config, "0008")

    def test_empty(self):
        self.upgrade()
        self.downgrade()

    def test_history_integrity_and_roundtrip(self):
        owner, first = self.identity()
        _, alias = self.identity(owner)
        author, other = self.identity()
        wid = self.workspace(first, other)
        self.workspace(alias, alias)
        self.sql("""INSERT INTO workspace_revisions(workspace_id,revision_no,content,author_id)
                    VALUES (:w,2,'{}',:a)""", w=wid, a=alias)
        self.sql("UPDATE workspaces SET current_revision=2,state='published' WHERE id=:w", w=wid)
        work = uuid4()
        self.sql("INSERT INTO works(id,preferred_title) VALUES (:w,'Título')", w=work)
        self.sql("INSERT INTO workspace_publication_records VALUES (:w,'$',2,'work',:id)", w=wid, id=work)
        self.sql("INSERT INTO cataloging_profiles(id,entity_type) VALUES ('p','work')")
        self.sql("INSERT INTO cataloging_profile_versions(profile_id,version,definition) VALUES ('p','1','{}')")
        self.sql("INSERT INTO workspace_revision_profiles VALUES (:w,2,'$','p','1')", w=wid)
        before = self.snapshot()
        self.upgrade()
        with Session(self.db) as session:
            self.assertEqual(session.get(Workspace, wid).owner.id, owner)
            self.assertEqual(session.get(WorkspaceRevision, (wid, 1)).author.id, author)
        self.sql("UPDATE users SET status='inactive' WHERE id=:u", u=author)
        self.author_identity = self.sql("SELECT issuer,subject FROM user_identities WHERE user_id=:u", u=author).one()
        self.sql("DELETE FROM user_identities WHERE user_id=:u", u=author)
        for table, field, uid in (("workspaces", "owner_id", owner), ("workspace_revisions", "author_id", author)):
            name = f"fk_{table}_{field}_users"
            inspector = inspect(self.db)
            fk = next(f for f in inspector.get_foreign_keys(table) if f["name"] == name)
            self.assertEqual((fk["referred_table"], fk["referred_columns"], fk["options"]["ondelete"]),
                             ("users", ["id"], "RESTRICT"))
            column = next(c for c in inspector.get_columns(table) if c["name"] == field)
            self.assertEqual((str(column["type"]), column["nullable"]), ("UUID", False))
            self.assertEqual([i["name"] for i in inspector.get_indexes(table) if i["column_names"] == [field]],
                             [f"ix_{table}_{field}"])
            with self.assertRaises(IntegrityError), self.db.begin_nested():
                self.sql(f"UPDATE {table} SET {field}=:u", u=uuid4())
            with self.assertRaises(IntegrityError), self.db.begin_nested():
                self.sql("DELETE FROM user_identities WHERE user_id=:u", u=uid)
                self.sql("DELETE FROM users WHERE id=:u", u=uid)
        with self.assertRaisesRegex(RuntimeError, "incompatível"), self.db.begin_nested():
            self.downgrade()
        # Reestabelecer a identidade exata, sem inferir por dados cadastrais.
        self.sql("INSERT INTO user_identities(user_id,issuer,subject) VALUES (:u,:i,:s)",
                 u=author, i=self.author_identity.issuer, s=self.author_identity.subject)
        self.downgrade()
        self.assertEqual(before, self.snapshot())
        self.upgrade()

    def test_new_rows_require_single_identity(self):
        author, original = self.identity()
        self.upgrade()
        self.sql("SET CONSTRAINTS ALL DEFERRED")
        wid = self.workspace(author, author)
        with self.db.begin_nested() as sp:
            self.identity(author)
            with self.assertRaisesRegex(RuntimeError, "ambígua"), self.db.begin_nested():
                self.downgrade()
            self.assertEqual(self.sql("SELECT version_num FROM alembic_version").scalar_one(), "0009")
            sp.rollback()
        self.downgrade()
        self.assertEqual(self.sql("SELECT owner_id FROM workspaces WHERE id=:w", w=wid).scalar_one(), original)
        self.assertEqual(self.sql("SELECT author_id FROM workspace_revisions").scalar_one(), original)
        self.upgrade()

    def test_pending_references_rollback(self):
        _, valid = self.identity()
        unknown = Identity("issuer", "missing").id
        for owner, author, table in ((unknown, valid, "workspaces"), (valid, unknown, "workspace_revisions"),
                                     ("anonymous", valid, "workspaces")):
            with self.subTest(table=table), self.db.begin_nested() as seed:
                self.workspace(owner, author)
                before = self.snapshot()
                with self.assertRaisesRegex(RuntimeError, table + "_pendentes': 1"), self.db.begin_nested():
                    self.upgrade()
                self.assertEqual(self.sql("SELECT version_num FROM alembic_version").scalar_one(), "0008")
                self.assertEqual(self.snapshot(), before)
                seed.rollback()
