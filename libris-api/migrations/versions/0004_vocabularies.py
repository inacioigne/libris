"""Cria as tabelas de vocabulários controlados versionados."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "vocabularies",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("label", sa.String(), nullable=False),
        sa.Column("scheme_uri", sa.String(), nullable=False, unique=True),
        sa.Column("source_uri", sa.String(), nullable=False),
    )
    op.create_table(
        "vocabulary_versions",
        sa.Column("vocabulary_id", sa.String(), sa.ForeignKey("vocabularies.id"), primary_key=True),
        sa.Column("version", sa.String(), primary_key=True),
        sa.Column("source_uri", sa.String(), nullable=False),
        sa.Column("checksum", sa.String(), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "vocabulary_concepts",
        sa.Column("vocabulary_id", sa.String(), sa.ForeignKey("vocabularies.id"), primary_key=True),
        sa.Column("uri", sa.String(), primary_key=True),
    )
    op.create_table(
        "vocabulary_version_concepts",
        sa.Column("vocabulary_id", sa.String(), primary_key=True),
        sa.Column("version", sa.String(), primary_key=True),
        sa.Column("concept_uri", sa.String(), primary_key=True),
        sa.Column("code", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("labels", JSONB(), nullable=False),
        sa.ForeignKeyConstraint(["vocabulary_id", "version"], ["vocabulary_versions.vocabulary_id", "vocabulary_versions.version"]),
        sa.ForeignKeyConstraint(["vocabulary_id", "concept_uri"], ["vocabulary_concepts.vocabulary_id", "vocabulary_concepts.uri"]),
        sa.CheckConstraint("status IN ('active', 'deprecated')", name="ck_vocabulary_version_concept_status"),
    )


def downgrade():
    op.drop_table("vocabulary_version_concepts")
    op.drop_table("vocabulary_concepts")
    op.drop_table("vocabulary_versions")
    op.drop_table("vocabularies")
