"""Evolui autoridades e cria especializações, formas e identificadores.

Downgrade remove todos os dados das novas tabelas e colunas de authorities
introduzidas nesta revisão.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    invalid_labels = op.get_bind().execute(sa.text(
        "SELECT count(*) FROM authorities WHERE btrim(preferred_label) = ''"
    )).scalar_one()
    if invalid_labels:
        raise RuntimeError(
            f"Migration 0013 interrompida: {invalid_labels} autoridades têm preferred_label vazio ou composto por espaços; "
            "corrija os registros explicitamente antes de aplicar a constraint."
        )
    op.add_column("authorities", sa.Column("status", sa.String(), server_default=sa.text("'active'"), nullable=False))
    op.add_column("authorities", sa.Column("current_revision", sa.Integer(), server_default=sa.text("1"), nullable=False))
    op.add_column("authorities", sa.Column("created_by_id", sa.Uuid(), nullable=True))
    op.add_column("authorities", sa.Column("updated_by_id", sa.Uuid(), nullable=True))
    op.add_column("authorities", sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.add_column("authorities", sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_check_constraint("ck_authorities_preferred_label", "authorities", "btrim(preferred_label) <> ''")
    op.create_check_constraint("ck_authorities_status", "authorities", "status IN ('active', 'inactive')")
    op.create_check_constraint("ck_authorities_current_revision", "authorities", "current_revision >= 1")
    op.create_foreign_key("fk_authorities_created_by_id_users", "authorities", "users", ["created_by_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_authorities_updated_by_id_users", "authorities", "users", ["updated_by_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_authorities_type_status", "authorities", ["type", "status"])
    op.create_index("ix_authorities_preferred_label", "authorities", ["preferred_label"])

    op.create_table(
        "agents",
        sa.Column("authority_id", sa.Uuid(), nullable=False),
        sa.Column("class_uri", sa.Text(), nullable=False),
        sa.Column("sort_label", sa.Text()),
        sa.Column("content", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.CheckConstraint("btrim(class_uri) <> ''", name="ck_agents_class_uri"),
        sa.CheckConstraint("jsonb_typeof(content) = 'object'", name="ck_agents_content_object"),
        sa.ForeignKeyConstraint(["authority_id"], ["authorities.id"], name="fk_agents_authority_id_authorities", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("authority_id"),
    )
    op.create_index("ix_agents_class_uri", "agents", ["class_uri"])

    op.create_table(
        "authority_labels",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("authority_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("normalized_label", sa.Text(), nullable=False),
        sa.Column("label_type", sa.String(), server_default=sa.text("'variant'"), nullable=False),
        sa.Column("language", sa.String()),
        sa.CheckConstraint("btrim(label) <> ''", name="ck_authority_labels_label"),
        sa.CheckConstraint("btrim(normalized_label) <> ''", name="ck_authority_labels_normalized_label"),
        sa.CheckConstraint("label_type IN ('variant', 'alternative', 'abbreviated')", name="ck_authority_labels_type"),
        sa.CheckConstraint("language IS NULL OR btrim(language) <> ''", name="ck_authority_labels_language"),
        sa.ForeignKeyConstraint(["authority_id"], ["authorities.id"], name="fk_authority_labels_authority_id_authorities", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_authority_labels_authority_id", "authority_labels", ["authority_id"])
    op.create_index("ix_authority_labels_normalized_label", "authority_labels", ["normalized_label"])
    op.create_index("uq_authority_labels_identity", "authority_labels",
                    ["authority_id", "label_type", "normalized_label", sa.text("(coalesce(language, ''))")], unique=True)

    op.create_table(
        "authority_identifiers",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("authority_id", sa.Uuid(), nullable=False),
        sa.Column("scheme", sa.String(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("normalized_value", sa.Text(), nullable=False),
        sa.Column("uri", sa.Text()),
        sa.CheckConstraint("btrim(scheme) <> ''", name="ck_authority_identifiers_scheme"),
        sa.CheckConstraint("btrim(value) <> ''", name="ck_authority_identifiers_value"),
        sa.CheckConstraint("btrim(normalized_value) <> ''", name="ck_authority_identifiers_normalized_value"),
        sa.ForeignKeyConstraint(["authority_id"], ["authorities.id"], name="fk_authority_identifiers_authority_id_authorities", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("authority_id", "scheme", "normalized_value", name="uq_authority_identifiers_authority_scheme_value"),
    )
    op.create_index("ix_authority_identifiers_authority_id", "authority_identifiers", ["authority_id"])
    op.create_index("ix_authority_identifiers_scheme_normalized", "authority_identifiers", ["scheme", "normalized_value"])
    op.create_index("uq_authority_identifiers_known_global", "authority_identifiers", ["scheme", "normalized_value"], unique=True,
                    postgresql_where=sa.text("scheme IN ('orcid','viaf','isni','lccn','wikidata','lattes','ror')"))

    op.execute(sa.text("""INSERT INTO agents (authority_id, class_uri, content)
                        SELECT id, 'http://id.loc.gov/ontologies/bibframe/Agent', '{}'::jsonb
                        FROM authorities WHERE type = 'agent'"""))


def downgrade():
    op.drop_index("uq_authority_identifiers_known_global", table_name="authority_identifiers")
    op.drop_index("ix_authority_identifiers_scheme_normalized", table_name="authority_identifiers")
    op.drop_index("ix_authority_identifiers_authority_id", table_name="authority_identifiers")
    op.drop_table("authority_identifiers")
    op.drop_index("uq_authority_labels_identity", table_name="authority_labels")
    op.drop_index("ix_authority_labels_normalized_label", table_name="authority_labels")
    op.drop_index("ix_authority_labels_authority_id", table_name="authority_labels")
    op.drop_table("authority_labels")
    op.drop_index("ix_agents_class_uri", table_name="agents")
    op.drop_table("agents")
    op.drop_index("ix_authorities_preferred_label", table_name="authorities")
    op.drop_index("ix_authorities_type_status", table_name="authorities")
    op.drop_constraint("fk_authorities_updated_by_id_users", "authorities", type_="foreignkey")
    op.drop_constraint("fk_authorities_created_by_id_users", "authorities", type_="foreignkey")
    op.drop_constraint("ck_authorities_current_revision", "authorities", type_="check")
    op.drop_constraint("ck_authorities_status", "authorities", type_="check")
    op.drop_constraint("ck_authorities_preferred_label", "authorities", type_="check")
    for column in ("updated_at", "created_at", "updated_by_id", "created_by_id", "current_revision", "status"):
        op.drop_column("authorities", column)
