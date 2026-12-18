"""Preserva ocorrências ordenadas e contribuições sem papel explícito."""
from alembic import op
import sqlalchemy as sa

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade():
    # A chave anterior colapsava o mesmo agente/papel em posições diferentes e
    # exigia role_uri; o novo identificador distingue cada ocorrência.
    op.add_column("work_contributions", sa.Column(
        "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False,
    ))
    op.drop_constraint("work_contributions_pkey", "work_contributions", type_="primary")
    op.create_primary_key("pk_work_contributions", "work_contributions", ["id"])
    op.alter_column("work_contributions", "role_uri", existing_type=sa.String(), nullable=True)
    op.create_index("ix_work_contributions_work_position", "work_contributions", ["work_id", "position"])
    op.create_index("ix_work_contributions_authority_id", "work_contributions", ["authority_id"])


def downgrade():
    op.drop_index("ix_work_contributions_authority_id", table_name="work_contributions")
    op.drop_index("ix_work_contributions_work_position", table_name="work_contributions")
    # Downgrade falha com segurança se o modelo novo contém dados que a chave
    # legada não consegue representar, em vez de eliminar ou mesclar linhas.
    op.alter_column("work_contributions", "role_uri", existing_type=sa.String(), nullable=False)
    op.drop_constraint("pk_work_contributions", "work_contributions", type_="primary")
    op.create_primary_key("work_contributions_pkey", "work_contributions",
                          ["work_id", "authority_id", "role_uri"])
    op.drop_column("work_contributions", "id")
