"""Registra a data de cadastro das obras; obras antigas recebem a data da migração."""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("works", sa.Column("created_at", sa.DateTime(timezone=True),
                                     nullable=False, server_default=sa.func.now()))
    op.create_index("ix_works_created_at_id", "works", [sa.text("created_at DESC"), sa.text("id DESC")])


def downgrade():
    op.drop_index("ix_works_created_at_id", table_name="works")
    op.drop_column("works", "created_at")
