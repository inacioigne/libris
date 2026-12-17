"""Registra template e versão junto ao vínculo de perfil da revisão."""
from alembic import op
import sqlalchemy as sa

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("workspace_revision_profiles", sa.Column("template_id", sa.String(), nullable=True))
    op.add_column("workspace_revision_profiles", sa.Column("template_version", sa.String(), nullable=True))


def downgrade():
    op.drop_column("workspace_revision_profiles", "template_version")
    op.drop_column("workspace_revision_profiles", "template_id")
