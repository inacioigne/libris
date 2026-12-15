"""Alinha as colunas e restrições de workspace sem regravar os dados."""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

COLUMN_TABLES = ("workspace_revisions", "workspace_revision_profiles")

# O esquema inicial e o esquema adotado de instalações legadas têm nomes
# diferentes para algumas restrições geradas pelo PostgreSQL.
CONSTRAINT_NAMES = {
    "workspaces": {
        "ck_draft_state": "ck_workspace_state",
        "ck_draft_current_revision": "ck_workspace_current_revision",
        "fk_draft_current_revision": "fk_workspace_current_revision",
        "drafts_pkey": "workspaces_pkey",
    },
    "workspace_revisions": {
        "workspace_revisions_draft_id_fkey": "workspace_revisions_workspace_id_fkey",
        "draft_revisions_draft_id_fkey": "workspace_revisions_workspace_id_fkey",
        "draft_revisions_pkey": "workspace_revisions_pkey",
        "ck_draft_revision_no": "ck_workspace_revision_no",
    },
    "workspace_revision_profiles": {
        "workspace_revision_profiles_draft_id_revision_no_fkey":
            "workspace_revision_profiles_workspace_id_revision_no_fkey",
        "draft_revision_profiles_draft_id_revision_no_fkey":
            "workspace_revision_profiles_workspace_id_revision_no_fkey",
        "draft_revision_profiles_pkey": "workspace_revision_profiles_pkey",
        "draft_revision_profiles_profile_id_profile_version_fkey":
            "workspace_revision_profiles_profile_id_profile_version_fkey",
    },
}


def upgrade():
    inspector = sa.inspect(op.get_bind())
    for table, names in CONSTRAINT_NAMES.items():
        constraints = [
            inspector.get_pk_constraint(table),
            *inspector.get_check_constraints(table),
            *inspector.get_foreign_keys(table),
        ]
        for constraint in constraints:
            old_name = constraint["name"]
            if old_name in names:
                op.execute(f"ALTER TABLE {table} RENAME CONSTRAINT {old_name} TO {names[old_name]}")

    op.execute("ALTER INDEX IF EXISTS ix_drafts_owner_id RENAME TO ix_workspaces_owner_id")
    for table in COLUMN_TABLES:
        op.alter_column(table, "draft_id", new_column_name="workspace_id")


def downgrade():
    for table in COLUMN_TABLES:
        op.alter_column(table, "workspace_id", new_column_name="draft_id")

    # Restaura os nomes de uma instalação criada pela migração inicial.
    op.execute("ALTER TABLE workspaces RENAME CONSTRAINT ck_workspace_state TO ck_draft_state")
    op.execute("ALTER TABLE workspaces RENAME CONSTRAINT ck_workspace_current_revision TO ck_draft_current_revision")
    op.execute("ALTER TABLE workspaces RENAME CONSTRAINT fk_workspace_current_revision TO fk_draft_current_revision")
    for table, suffix in (
        ("workspace_revisions", ""),
        ("workspace_revision_profiles", "_revision_no"),
    ):
        op.execute(
            f"ALTER TABLE {table} RENAME CONSTRAINT {table}_workspace_id{suffix}_fkey "
            f"TO {table}_draft_id{suffix}_fkey"
        )
