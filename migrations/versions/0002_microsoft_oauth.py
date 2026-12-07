"""Microsoft OAuth: users.microsoft_sub, google_sub becomes optional

Existing rows are untouched: every current account keeps its google_sub.
A user who signs up with Microsoft only has google_sub = NULL.
Idempotent: init_db() applies the same change at startup.

Revision ID: 0002_microsoft_oauth
Revises: 0001_initial
Create Date: 2026-12-06
"""
from alembic import op

revision = "0002_microsoft_oauth"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS microsoft_sub TEXT")
    op.execute("ALTER TABLE users ALTER COLUMN google_sub DROP NOT NULL")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_microsoft_sub ON users (microsoft_sub)")


def downgrade():
    op.execute("DROP INDEX IF EXISTS uq_users_microsoft_sub")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS microsoft_sub")
    # Fails if Microsoft-only accounts exist (google_sub NULL): remove them first.
    op.execute("ALTER TABLE users ALTER COLUMN google_sub SET NOT NULL")
