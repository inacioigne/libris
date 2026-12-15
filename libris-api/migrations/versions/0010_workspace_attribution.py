"""Preserva o criador e identifica novas publicações."""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

PUBLICATIONS = "workspace_publication_records"
CREATOR_FK = "fk_workspaces_created_by_id_users"
PUBLISHER_FK = "fk_workspace_publication_records_published_by_id_users"
CREATOR_INDEX = "ix_workspaces_created_by_id"
PUBLISHER_INDEX = "ix_workspace_publication_records_published_by_id"
METADATA_CHECK = "ck_publication_record_publication_metadata"


def upgrade():
    op.execute("LOCK TABLE workspaces, workspace_publication_records IN ACCESS EXCLUSIVE MODE")
    op.execute("LOCK TABLE workspace_revisions IN SHARE MODE")
    op.execute("SET CONSTRAINTS ALL IMMEDIATE")
    missing = op.get_bind().scalar(sa.text("""
        SELECT count(*) FROM workspaces w
        LEFT JOIN workspace_revisions r ON r.workspace_id=w.id AND r.revision_no=1
        LEFT JOIN users u ON u.id=r.author_id
        WHERE u.id IS NULL
    """))
    if missing:
        raise RuntimeError(f"{missing} workspace(s) sem revisão 1 com autor válido; verifique o histórico antes do upgrade.")
    op.add_column("workspaces", sa.Column("created_by_id", sa.Uuid()))
    op.execute("""UPDATE workspaces w SET created_by_id=r.author_id
                  FROM workspace_revisions r WHERE r.workspace_id=w.id AND r.revision_no=1""")
    op.create_foreign_key(CREATOR_FK, "workspaces", "users", ["created_by_id"], ["id"], ondelete="RESTRICT")
    op.alter_column("workspaces", "created_by_id", nullable=False)
    op.create_index(CREATOR_INDEX, "workspaces", ["created_by_id"])

    op.add_column(PUBLICATIONS, sa.Column("published_by_id", sa.Uuid()))
    op.add_column(PUBLICATIONS, sa.Column("published_at", sa.DateTime(timezone=True)))
    op.create_foreign_key(PUBLISHER_FK, PUBLICATIONS, "users", ["published_by_id"], ["id"], ondelete="RESTRICT")
    op.create_index(PUBLISHER_INDEX, PUBLICATIONS, ["published_by_id"])
    op.create_check_constraint(METADATA_CHECK, PUBLICATIONS, "(published_by_id IS NULL) = (published_at IS NULL)")


def downgrade():
    op.drop_constraint(METADATA_CHECK, PUBLICATIONS, type_="check")
    op.drop_index(PUBLISHER_INDEX, table_name=PUBLICATIONS)
    op.drop_constraint(PUBLISHER_FK, PUBLICATIONS, type_="foreignkey")
    op.drop_column(PUBLICATIONS, "published_at")
    op.drop_column(PUBLICATIONS, "published_by_id")
    op.drop_index(CREATOR_INDEX, table_name="workspaces")
    op.drop_constraint(CREATOR_FK, "workspaces", type_="foreignkey")
    op.drop_column("workspaces", "created_by_id")
