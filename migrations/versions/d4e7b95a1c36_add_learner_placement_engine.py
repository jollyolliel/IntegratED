"""add learners.placement_engine

Revision ID: d4e7b95a1c36
Revises: c8d2a41e7b90
Create Date: 2026-12-20 14:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'd4e7b95a1c36'
down_revision = 'c8d2a41e7b90'
branch_labels = None
depends_on = None


def upgrade():
    # Databases built by create_all already have the column.
    columns = {c['name'] for c in sa.inspect(op.get_bind()).get_columns('learners')}
    if 'placement_engine' in columns:
        return
    with op.batch_alter_table('learners', schema=None) as batch_op:
        batch_op.add_column(sa.Column('placement_engine', sa.String(length=16), nullable=True))


def downgrade():
    with op.batch_alter_table('learners', schema=None) as batch_op:
        batch_op.drop_column('placement_engine')
