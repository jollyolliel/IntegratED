"""add skills_check_items.prompt_ipa

Revision ID: d4e9b27c5a18
Revises: d4e7b95a1c36
Create Date: 2026-12-20 18:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'd4e9b27c5a18'
down_revision = 'd4e7b95a1c36'
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    # Databases built by create_all (or a release that ran before the table) may already differ.
    if 'skills_check_items' not in inspector.get_table_names():
        return
    if 'prompt_ipa' in {column['name'] for column in inspector.get_columns('skills_check_items')}:
        return
    with op.batch_alter_table('skills_check_items', schema=None) as batch_op:
        batch_op.add_column(sa.Column('prompt_ipa', sa.String(length=40), nullable=True))


def downgrade():
    with op.batch_alter_table('skills_check_items', schema=None) as batch_op:
        batch_op.drop_column('prompt_ipa')
