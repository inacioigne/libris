"""Adiciona uma recomendação explícita por perfil."""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("cataloging_profiles", sa.Column("recommended_version", sa.String(), nullable=True))
    op.create_foreign_key(
        "fk_profile_recommended_version", "cataloging_profiles", "cataloging_profile_versions",
        ["id", "recommended_version"], ["profile_id", "version"],
    )
    op.execute("""
        CREATE FUNCTION validate_recommended_profile_label() RETURNS trigger AS $$
        BEGIN
            IF NEW.recommended_version IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM cataloging_profile_versions v
                WHERE v.profile_id = NEW.id AND v.version = NEW.recommended_version
                  AND jsonb_typeof(v.definition->'label') = 'string'
                  AND v.definition->>'label' ~ '[^[:space:]]'
            ) THEN
                RAISE EXCEPTION 'A versão recomendada deve existir e ter label textual não vazio';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER validate_recommended_profile_label
        BEFORE INSERT OR UPDATE OF id, recommended_version ON cataloging_profiles
        FOR EACH ROW EXECUTE FUNCTION validate_recommended_profile_label()
    """)


def downgrade():
    op.execute("DROP TRIGGER validate_recommended_profile_label ON cataloging_profiles")
    op.execute("DROP FUNCTION validate_recommended_profile_label()")
    op.drop_constraint("fk_profile_recommended_version", "cataloging_profiles", type_="foreignkey")
    op.drop_column("cataloging_profiles", "recommended_version")
