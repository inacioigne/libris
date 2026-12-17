"""Permite profiles versionados da entidade agent."""
from alembic import op
import sqlalchemy as sa

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_profile_entity_type", "cataloging_profiles", type_="check")
    op.create_check_constraint(
        "ck_profile_entity_type", "cataloging_profiles",
        "entity_type IN ('work', 'instance', 'item', 'agent')",
    )


def downgrade():
    agents = op.get_bind().execute(sa.text(
        "SELECT count(*) FROM cataloging_profiles WHERE entity_type = 'agent'"
    )).scalar_one()
    if agents:
        raise RuntimeError(
            f"Downgrade 0014 interrompido: existem {agents} profiles agent; "
            "remova-os explicitamente antes de restaurar a constraint anterior."
        )
    op.drop_constraint("ck_profile_entity_type", "cataloging_profiles", type_="check")
    op.create_check_constraint(
        "ck_profile_entity_type", "cataloging_profiles",
        "entity_type IN ('work', 'instance', 'item')",
    )
