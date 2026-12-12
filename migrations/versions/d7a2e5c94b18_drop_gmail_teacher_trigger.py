"""drop the prod-only gmail-teachers-join-ACS trigger

Revision ID: d7a2e5c94b18
Revises: c4e1a7b93d20
Create Date: 2026-12-12

Prod carried a hand-made `BEFORE INSERT` trigger, `teachers_gmail_to_acs`, that put every new
school-less `@gmail.com` teacher into school 1 (ACS Athens). Any gmail address could sign up as a
teacher then; now only addresses in `TEACHER_EMAILS` can, and they keep the school (or none) the
app gives them, so the trigger goes. Postgres only, and `IF EXISTS`: no other database ever had it.
"""

from alembic import op

revision = "d7a2e5c94b18"
down_revision = "c4e1a7b93d20"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP TRIGGER IF EXISTS teachers_gmail_to_acs ON teachers")
    op.execute("DROP FUNCTION IF EXISTS assign_gmail_teacher_to_acs()")


def downgrade():
    """Put the trigger back as prod had it (docs/operations/database.md before this revision)."""
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute(
        """
        CREATE OR REPLACE FUNCTION assign_gmail_teacher_to_acs() RETURNS trigger AS $$
        BEGIN
            IF NEW.school_id IS NULL AND lower(NEW.email) LIKE '%@gmail.com' THEN
                NEW.school_id := 1;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER teachers_gmail_to_acs BEFORE INSERT ON teachers "
        "FOR EACH ROW EXECUTE FUNCTION assign_gmail_teacher_to_acs()"
    )
