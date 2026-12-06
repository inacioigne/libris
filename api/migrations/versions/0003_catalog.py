"""Cria as tabelas mínimas do catálogo publicado."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("works", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("preferred_title", sa.String(), nullable=False))
    op.create_table("authorities", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("type", sa.String(), nullable=False), sa.Column("preferred_label", sa.String(), nullable=False))
    op.create_table("work_contributions", sa.Column("work_id", sa.Uuid(), sa.ForeignKey("works.id"), primary_key=True), sa.Column("authority_id", sa.Uuid(), sa.ForeignKey("authorities.id"), primary_key=True), sa.Column("role_uri", sa.String(), primary_key=True), sa.Column("position", sa.Integer(), nullable=False))
    op.create_table("instances", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("work_id", sa.Uuid(), sa.ForeignKey("works.id"), nullable=False), sa.Column("title", sa.String()), sa.Column("edition", sa.String()), sa.Column("publisher", sa.String()), sa.Column("date", sa.String()), sa.Column("year", sa.Integer()), sa.Column("carrier_uri", sa.String()))
    op.create_index("ix_instances_work_id", "instances", ["work_id"])
    op.create_table("instance_identifiers", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("instance_id", sa.Uuid(), sa.ForeignKey("instances.id"), nullable=False), sa.Column("scheme", sa.String(), nullable=False), sa.Column("value", sa.String(), nullable=False), sa.Column("value_normalized", sa.String()), sa.Column("qualifier", sa.String()))
    op.create_index("ix_instance_identifiers_instance_id", "instance_identifiers", ["instance_id"])


def downgrade():
    op.drop_table("instance_identifiers")
    op.drop_table("instances")
    op.drop_table("work_contributions")
    op.drop_table("authorities")
    op.drop_table("works")
