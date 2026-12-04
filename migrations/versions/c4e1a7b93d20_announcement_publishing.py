"""announcement drafts, scheduling and retirement

Revision ID: c4e1a7b93d20
Revises: b2f7d4a81c36
Create Date: 2026-12-04

Announcements move from a bucket file to the admin screen (issue #12). `publish_at` (NULL = draft),
`live_seq` (go-live order, the high-water key users' `last_seen_announcement_id` is compared with)
and `retired_at`. Every existing row was live already, so it gets `publish_at = created_at` and
`live_seq = id`: the marks users hold are ids, so they keep meaning the same thing. A database
built by `db.create_all()` already has the columns, so each step checks first.
"""

import sqlalchemy as sa
from alembic import op

revision = "c4e1a7b93d20"
down_revision = "b2f7d4a81c36"
branch_labels = None
depends_on = None


TABLE = "feature_announcements"
NEW_COLUMNS = ("publish_at", "live_seq", "retired_at")


def _inspector():
    return sa.inspect(op.get_bind())


def upgrade():
    columns = {c["name"] for c in _inspector().get_columns(TABLE)}
    if all(name in columns for name in NEW_COLUMNS):
        return
    with op.batch_alter_table(TABLE) as batch_op:
        if "publish_at" not in columns:
            batch_op.add_column(sa.Column("publish_at", sa.DateTime(), nullable=True))
        if "live_seq" not in columns:
            batch_op.add_column(sa.Column("live_seq", sa.Integer(), nullable=True))
        if "retired_at" not in columns:
            batch_op.add_column(sa.Column("retired_at", sa.DateTime(), nullable=True))
    op.execute(f"UPDATE {TABLE} SET publish_at = created_at, live_seq = id WHERE live_seq IS NULL")
    with op.batch_alter_table(TABLE) as batch_op:
        batch_op.create_unique_constraint("uq_feature_announcements_live_seq", ["live_seq"])


def downgrade():
    # Drafts and scheduled rows never went live; the old schema would show them at once.
    op.execute(f"DELETE FROM {TABLE} WHERE live_seq IS NULL")
    with op.batch_alter_table(TABLE) as batch_op:
        batch_op.drop_constraint("uq_feature_announcements_live_seq", type_="unique")
        batch_op.drop_column("retired_at")
        batch_op.drop_column("live_seq")
        batch_op.drop_column("publish_at")
