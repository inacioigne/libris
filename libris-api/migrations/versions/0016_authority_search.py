"""Persist searchable preferred labels and install trigram indexes."""
from unicodedata import combining, normalize

from alembic import op
import sqlalchemy as sa

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def _normalize_label(value: str) -> str:
    value = normalize("NFKD", " ".join(value.split()).strip()).casefold()
    return "".join(char for char in value if not combining(char))


def upgrade():
    op.add_column("authorities", sa.Column("normalized_preferred_label", sa.Text(), nullable=True))
    bind = op.get_bind()
    table = sa.table("authorities", sa.column("id", sa.Uuid()), sa.column("preferred_label", sa.Text()),
                     sa.column("normalized_preferred_label", sa.Text()))
    last_id = None
    while True:
        query = sa.select(table.c.id, table.c.preferred_label).order_by(table.c.id).limit(500)
        if last_id is not None:
            query = query.where(table.c.id > last_id)
        batch = bind.execute(query).all()
        if not batch:
            break
        updates = []
        for row in batch:
            normalized = _normalize_label(row.preferred_label)
            if not normalized:
                raise RuntimeError(f"Authority {row.id} possui preferred_label vazio após normalização")
            updates.append({"target_id": row.id, "normalized_preferred_label": normalized})
        bind.execute(table.update().where(table.c.id == sa.bindparam("target_id")), updates)
        last_id = batch[-1].id
    op.alter_column("authorities", "normalized_preferred_label", nullable=False)
    op.create_check_constraint("ck_authorities_normalized_preferred_label", "authorities",
                               "btrim(normalized_preferred_label) <> ''")
    op.create_index("ix_authorities_normalized_preferred_label", "authorities",
                    ["normalized_preferred_label", "id"])
    # Extension may require elevated DB privileges. Keep extension creation separate from
    # index creation so deployment can provision pg_trgm explicitly when CREATE EXTENSION is denied.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE INDEX ix_authorities_normalized_label_trgm ON authorities USING gin (normalized_preferred_label gin_trgm_ops)")
    op.execute("CREATE INDEX ix_authority_labels_normalized_label_trgm ON authority_labels USING gin (normalized_label gin_trgm_ops)")


def downgrade():
    op.execute("DROP INDEX IF EXISTS ix_authority_labels_normalized_label_trgm")
    op.execute("DROP INDEX IF EXISTS ix_authorities_normalized_label_trgm")
    op.drop_index("ix_authorities_normalized_preferred_label", table_name="authorities")
    op.drop_constraint("ck_authorities_normalized_preferred_label", "authorities", type_="check")
    op.drop_column("authorities", "normalized_preferred_label")
