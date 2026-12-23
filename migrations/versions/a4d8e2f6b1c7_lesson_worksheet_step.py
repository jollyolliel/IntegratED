"""a worksheet step after a lesson, and who has done it

Revision ID: a4d8e2f6b1c7
Revises: d7a2e5c94b18
Create Date: 2026-12-23

`lessons.worksheet_id` names the worksheet that follows a lesson, filled by the next
content import. `worksheet_completions` holds one row per learner and sheet they marked
done there. Both only add, so the revision still serving during the deploy is unaffected.
"""

import sqlalchemy as sa
from alembic import op

revision = "a4d8e2f6b1c7"
down_revision = "d7a2e5c94b18"
branch_labels = None
depends_on = None

_FK = "fk_lessons_worksheet_id_worksheets"


def upgrade():
    # A database built by db.create_all() already has both.
    inspector = sa.inspect(op.get_bind())
    if "worksheet_id" not in {column["name"] for column in inspector.get_columns("lessons")}:
        with op.batch_alter_table("lessons") as batch_op:
            batch_op.add_column(sa.Column("worksheet_id", sa.Integer(), nullable=True))
            batch_op.create_foreign_key(_FK, "worksheets", ["worksheet_id"], ["id"], ondelete="SET NULL")
    if not inspector.has_table("worksheet_completions"):
        op.create_table(
            "worksheet_completions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("learner_id", sa.Integer(), sa.ForeignKey("learners.id"), nullable=False),
            sa.Column("worksheet_id", sa.Integer(), sa.ForeignKey("worksheets.id"), nullable=False),
            sa.Column("completed_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("learner_id", "worksheet_id", name="uq_worksheet_completions_learner_worksheet"),
        )


def downgrade():
    op.drop_table("worksheet_completions")
    with op.batch_alter_table("lessons") as batch_op:
        batch_op.drop_constraint(_FK, type_="foreignkey")
        batch_op.drop_column("worksheet_id")
