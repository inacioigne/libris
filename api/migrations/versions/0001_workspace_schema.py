"""Cria o esquema inicial ou adota e renomeia as tabelas legadas."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    tables = set(sa.inspect(connection).get_table_names())
    legacy = {"drafts", "draft_revisions", "draft_revision_profiles"}
    current = {"workspaces", "workspace_revisions", "workspace_revision_profiles"}
    profiles = {"cataloging_profiles", "cataloging_profile_versions"}
    if legacy <= tables and profiles <= tables and not (current & tables):
        for old, new in (("drafts", "workspaces"), ("draft_revisions", "workspace_revisions"),
                         ("draft_revision_profiles", "workspace_revision_profiles")):
            op.rename_table(old, new)
        return
    if (legacy | current | profiles) & tables:
        raise RuntimeError("Esquema existente incompleto ou ambíguo; migração interrompida")
    op.create_table("cataloging_profiles", sa.Column("id", sa.String(), primary_key=True),
                    sa.Column("entity_type", sa.String(), nullable=False),
                    sa.CheckConstraint("entity_type IN ('work', 'instance', 'item')", name="ck_profile_entity_type"))
    op.create_table("cataloging_profile_versions", sa.Column("profile_id", sa.String(), sa.ForeignKey("cataloging_profiles.id"), primary_key=True),
                    sa.Column("version", sa.String(), primary_key=True), sa.Column("definition", JSONB(), nullable=False))
    op.create_table("workspaces", sa.Column("id", sa.Uuid(), primary_key=True),
                    sa.Column("owner_id", sa.String(), nullable=False), sa.Column("state", sa.String(), nullable=False, server_default="open"),
                    sa.Column("current_revision", sa.Integer(), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
                    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
                    sa.CheckConstraint("state IN ('open', 'published')", name="ck_draft_state"),
                    sa.CheckConstraint("current_revision > 0", name="ck_draft_current_revision"))
    op.create_index("ix_workspaces_owner_id", "workspaces", ["owner_id"])
    op.create_table("workspace_revisions", sa.Column("draft_id", sa.Uuid(), sa.ForeignKey("workspaces.id"), primary_key=True),
                    sa.Column("revision_no", sa.Integer(), primary_key=True), sa.Column("content", JSONB(), nullable=False),
                    sa.Column("author_id", sa.String(), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
                    sa.CheckConstraint("revision_no > 0", name="ck_workspace_revision_no"))
    op.create_foreign_key("fk_draft_current_revision", "workspaces", "workspace_revisions", ["id", "current_revision"],
                          ["draft_id", "revision_no"], deferrable=True, initially="DEFERRED")
    op.create_table("workspace_revision_profiles", sa.Column("draft_id", sa.Uuid(), primary_key=True),
                    sa.Column("revision_no", sa.Integer(), primary_key=True), sa.Column("entity_key", sa.String(), primary_key=True),
                    sa.Column("profile_id", sa.String(), nullable=False), sa.Column("profile_version", sa.String(), nullable=False),
                    sa.ForeignKeyConstraint(["draft_id", "revision_no"], ["workspace_revisions.draft_id", "workspace_revisions.revision_no"]),
                    sa.ForeignKeyConstraint(["profile_id", "profile_version"], ["cataloging_profile_versions.profile_id", "cataloging_profile_versions.version"]))


def downgrade():
    raise RuntimeError("A migração inicial não suporta downgrade automático")
