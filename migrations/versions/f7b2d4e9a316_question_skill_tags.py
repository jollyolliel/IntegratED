"""add questions.skill and questions.target

Revision ID: f7b2d4e9a316
Revises: e5a1c3d8f204
Create Date: 2026-12-21 11:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'f7b2d4e9a316'
down_revision = 'e5a1c3d8f204'
branch_labels = None
depends_on = None

_COLUMNS = (
    ('skill', sa.String(length=60)),
    ('target', sa.String(length=40)),
)


def upgrade():
    inspector = sa.inspect(op.get_bind())
    # Databases built by create_all may already have the columns.
    if 'questions' not in inspector.get_table_names():
        return
    existing = {column['name'] for column in inspector.get_columns('questions')}
    with op.batch_alter_table('questions', schema=None) as batch_op:
        for name, type_ in _COLUMNS:
            if name not in existing:
                batch_op.add_column(sa.Column(name, type_, nullable=True))


def downgrade():
    with op.batch_alter_table('questions', schema=None) as batch_op:
        for name, _type in reversed(_COLUMNS):
            batch_op.drop_column(name)
