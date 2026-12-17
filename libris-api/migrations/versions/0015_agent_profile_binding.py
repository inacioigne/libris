"""Vincula agentes à versão exata do profile usada na catalogação.

O downgrade remove apenas os vínculos adicionados; registros legados e demais
dados de agentes são preservados.
"""
from alembic import op
import sqlalchemy as sa

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("agents", sa.Column("profile_id", sa.String(), nullable=True))
    op.add_column("agents", sa.Column("profile_version", sa.String(), nullable=True))
    op.create_check_constraint(
        "ck_agents_profile_binding_pair", "agents",
        "(profile_id IS NULL AND profile_version IS NULL) OR "
        "(profile_id IS NOT NULL AND profile_version IS NOT NULL)",
    )
    op.create_foreign_key(
        "fk_agents_profile_version", "agents", "cataloging_profile_versions",
        ["profile_id", "profile_version"], ["profile_id", "version"],
        ondelete="RESTRICT",
    )


def downgrade():
    op.drop_constraint("fk_agents_profile_version", "agents", type_="foreignkey")
    op.drop_constraint("ck_agents_profile_binding_pair", "agents", type_="check")
    op.drop_column("agents", "profile_version")
    op.drop_column("agents", "profile_id")
