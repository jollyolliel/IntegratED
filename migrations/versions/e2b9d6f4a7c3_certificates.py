"""certificates

Revision ID: e2b9d6f4a7c3
Revises: d7a2e5c94b18
Create Date: 2026-12-23

End-of-year certificates (issue #14). The partial unique index allows one valid certificate per
person and school year, and any number of revoked ones. `holder_id` is NULL once
the holder's account is deleted. A database built by `db.create_all()`
already has the table, so it is checked for first.
"""

import sqlalchemy as sa
from alembic import op

revision = "e2b9d6f4a7c3"
down_revision = "d7a2e5c94b18"
branch_labels = None
depends_on = None


def upgrade():
    if sa.inspect(op.get_bind()).has_table("certificates"):
        return
    op.create_table(
        "certificates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=12), nullable=False),
        sa.Column("holder_id", sa.Integer(), nullable=True),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("school_name", sa.String(length=200), nullable=False),
        sa.Column("school_year", sa.Integer(), nullable=False),
        sa.Column("issued_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["holder_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_certificates_holder_id", "certificates", ["holder_id"])
    op.create_index(
        "uq_certificates_valid_holder_year", "certificates", ["holder_id", "school_year"], unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"), sqlite_where=sa.text("revoked_at IS NULL"),
    )


def downgrade():
    op.drop_table("certificates")
