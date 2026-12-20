"""add topics.skills, topics.targets and topics.strand

Revision ID: e5a1c3d8f204
Revises: d4e9b27c5a18
Create Date: 2026-12-21 09:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'e5a1c3d8f204'
down_revision = 'd4e9b27c5a18'
branch_labels = None
depends_on = None

_COLUMNS = (
    ('skills', sa.JSON()),
    ('targets', sa.JSON()),
    ('strand', sa.String(length=8)),
)


def upgrade():
    inspector = sa.inspect(op.get_bind())
    # Databases built by create_all may already have the columns.
    if 'topics' not in inspector.get_table_names():
        return
    existing = {column['name'] for column in inspector.get_columns('topics')}
    with op.batch_alter_table('topics', schema=None) as batch_op:
        for name, type_ in _COLUMNS:
            if name not in existing:
                batch_op.add_column(sa.Column(name, type_, nullable=True))


def downgrade():
    with op.batch_alter_table('topics', schema=None) as batch_op:
        for name, _type in reversed(_COLUMNS):
            batch_op.drop_column(name)
