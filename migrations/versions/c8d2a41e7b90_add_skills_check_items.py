"""add skills_check_items

Revision ID: c8d2a41e7b90
Revises: b3c91f7a2d54
Create Date: 2026-12-20 13:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'c8d2a41e7b90'
down_revision = 'b3c91f7a2d54'
branch_labels = None
depends_on = None


def upgrade():
    # Databases built by create_all already have the table.
    if 'skills_check_items' in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table('skills_check_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('item_key', sa.String(length=80), nullable=False),
    sa.Column('skill', sa.String(length=60), nullable=False),
    sa.Column('difficulty', sa.SmallInteger(), nullable=False),
    sa.Column('content_type', sa.String(length=30), nullable=False),
    sa.Column('prompt', sa.Text(), nullable=True),
    sa.Column('prompt_audio', sa.String(length=300), nullable=True),
    sa.Column('tutor_text', sa.Text(), nullable=False),
    sa.Column('options', sa.JSON(), nullable=True),
    sa.Column('answer', sa.String(length=120), nullable=True),
    sa.Column('target', sa.String(length=40), nullable=True),
    sa.Column('domain', sa.String(length=30), nullable=True),
    sa.Column('practice', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('criterion', sa.Text(), nullable=True),
    sa.Column('stimulus', sa.JSON(), nullable=True),
    sa.Column('tiles', sa.JSON(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('item_key')
    )
    with op.batch_alter_table('skills_check_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_skills_check_items_skill'), ['skill'], unique=False)


def downgrade():
    with op.batch_alter_table('skills_check_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_skills_check_items_skill'))

    op.drop_table('skills_check_items')
