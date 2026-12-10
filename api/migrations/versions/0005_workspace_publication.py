"""Persiste conteúdo bibliográfico e resultados de publicação."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("work_bibliographic_content",
        sa.Column("work_id", sa.Uuid(), sa.ForeignKey("works.id"), primary_key=True),
        sa.Column("content", JSONB(), nullable=False))
    op.create_table("workspace_publication_records",
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id"), primary_key=True),
        sa.Column("entity_key", sa.String(), primary_key=True),
        sa.Column("revision_no", sa.Integer(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("work_id", sa.Uuid(), sa.ForeignKey("works.id"), nullable=False, unique=True),
        sa.ForeignKeyConstraint(["workspace_id", "revision_no"], ["workspace_revisions.draft_id", "workspace_revisions.revision_no"]),
        sa.CheckConstraint("entity_type = 'work'", name="ck_publication_record_entity_type"))


def downgrade():
    op.drop_table("workspace_publication_records")
    op.drop_table("work_bibliographic_content")
