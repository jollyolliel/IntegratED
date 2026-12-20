"""add learner skill_profile

Revision ID: b3c91f7a2d54
Revises: d7a2e5c94b18
Create Date: 2026-12-20 12:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'b3c91f7a2d54'
down_revision = 'd7a2e5c94b18'
branch_labels = None
depends_on = None


def upgrade():
    # Databases built by create_all already have the column.
    columns = {column['name'] for column in sa.inspect(op.get_bind()).get_columns('learners')}
    if 'skill_profile' in columns:
        return
    with op.batch_alter_table('learners', schema=None) as batch_op:
        batch_op.add_column(sa.Column('skill_profile', sa.JSON(), nullable=True))


def downgrade():
    with op.batch_alter_table('learners', schema=None) as batch_op:
        batch_op.drop_column('skill_profile')
