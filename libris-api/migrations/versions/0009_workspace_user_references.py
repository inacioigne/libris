"""Migra propriedade e autoria sem descartar a referência histórica."""
import hashlib
import json
from collections import defaultdict

from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None
REFERENCES = (("workspaces", "owner"), ("workspace_revisions", "author"))


def identity_map(db):
    mapping = defaultdict(set)
    for issuer, subject, uid in db.exec_driver_sql(
        "SELECT issuer, subject, user_id FROM user_identities JOIN users ON users.id=user_id"
    ):
        pair = json.dumps([issuer, subject], ensure_ascii=False, separators=(",", ":"))
        mapping["oidc:" + hashlib.sha256(pair.encode("utf-8")).hexdigest()].add(uid)
    return mapping


def diagnose(db, mapping):
    report = {}
    refs = set()
    for table in ("users", "user_identities", "workspaces", "workspace_revisions",
                  "workspace_revision_profiles", "workspace_publication_records", "works"):
        report[table] = db.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one()
    for table, role in REFERENCES:
        keys = set(db.exec_driver_sql(f"SELECT DISTINCT {role}_id FROM {table}").scalars())
        report[role] = len(keys)
        report[f"{table}_pendentes"] = sum(len(mapping.get(key, ())) != 1 for key in keys)
        refs.update(keys)
    report["resolvidos"] = sum(len(mapping.get(key, ())) == 1 for key in refs)
    report["ambiguos"] = sum(len(mapping.get(key, ())) > 1 for key in refs)
    report["pendentes"] = len(refs) - report["resolvidos"]
    return report


def locked_mapping():
    op.execute("LOCK TABLE users, user_identities IN SHARE MODE")
    op.execute("LOCK TABLE workspaces, workspace_revisions IN ACCESS EXCLUSIVE MODE")
    op.execute("SET CONSTRAINTS ALL IMMEDIATE")
    return identity_map(op.get_bind())


def stage(mapping):
    op.execute("CREATE TEMP TABLE workspace_identity_map (legacy text PRIMARY KEY, uid uuid NOT NULL) ON COMMIT DROP")
    rows = [{"key": key, "uid": uid} for key, users in mapping.items() if len(users) == 1 for uid in users]
    if rows:
        op.get_bind().execute(sa.text("INSERT INTO workspace_identity_map VALUES (:key, :uid)"), rows)


def upgrade():
    mapping = locked_mapping()
    report = diagnose(op.get_bind(), mapping)
    if report["pendentes"]:
        raise RuntimeError(f"Referências pendentes: {report}. Provisione as identidades originais via GET /users/me na API anterior.")
    stage(mapping)
    op.drop_index("ix_workspaces_owner_id", table_name="workspaces")
    for table, role in REFERENCES:
        field = f"{role}_id"
        tmp = f"{role}_user_id"
        op.add_column(table, sa.Column(tmp, sa.Uuid()))
        op.execute(f"UPDATE {table} t SET {tmp}=m.uid FROM workspace_identity_map m WHERE t.{field}=m.legacy")
        op.execute("SET CONSTRAINTS ALL IMMEDIATE")
        op.alter_column(table, field, new_column_name=f"legacy_{field}", nullable=True)
        op.alter_column(table, tmp, new_column_name=field, nullable=False)
        op.create_foreign_key(f"fk_{table}_{field}_users", table, "users", [field], ["id"], ondelete="RESTRICT")
        op.create_index(f"ix_{table}_{field}", table, [field])
    op.execute("DROP TABLE pg_temp.workspace_identity_map")


def downgrade():
    mapping = locked_mapping()
    by_user = defaultdict(list)
    for key, users in mapping.items():
        for uid in users:
            by_user[uid].append(key)
    for table, role in REFERENCES:
        for uid, original in op.get_bind().exec_driver_sql(
            f"SELECT DISTINCT {role}_id, legacy_{role}_id FROM {table}"
        ):
            if original is None and len(by_user[uid]) == 1:
                original = by_user[uid][0]
            if mapping.get(original) != {uid}:
                raise RuntimeError(f"Downgrade impossível: identidade ausente, incompatível ou ambígua em {table}.{role}_id")
    stage(mapping)
    for table, role in REFERENCES:
        field = f"{role}_id"
        legacy = f"legacy_{field}"
        op.execute(f"UPDATE {table} t SET {legacy}=m.legacy FROM workspace_identity_map m WHERE t.{legacy} IS NULL AND t.{field}=m.uid")
        op.execute("SET CONSTRAINTS ALL IMMEDIATE")
        op.drop_index(f"ix_{table}_{field}", table_name=table)
        op.drop_constraint(f"fk_{table}_{field}_users", table, type_="foreignkey")
        op.drop_column(table, field)
        op.alter_column(table, legacy, new_column_name=field, nullable=False)
    op.create_index("ix_workspaces_owner_id", "workspaces", ["owner_id"])
    op.execute("DROP TABLE pg_temp.workspace_identity_map")


if __name__ == "__main__":
    from api.database import engine

    with engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        print(diagnose(connection, identity_map(connection)))
