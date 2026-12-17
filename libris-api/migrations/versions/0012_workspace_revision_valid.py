"""Registra se cada revisão de workspace passou na validação."""
from alembic import op
import sqlalchemy as sa

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "workspace_revisions",
        sa.Column("valid", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade():
    op.drop_column("workspace_revisions", "valid")
