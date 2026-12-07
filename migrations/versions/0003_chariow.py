"""Chariow payments: chariow_checkouts table, credit_transactions.chariow_sale_id

Additive only: PayPal columns, rows and indexes are untouched.
Idempotent: init_db() applies the same change at startup.

Revision ID: 0003_chariow
Revises: 0002_microsoft_oauth
Create Date: 2026-12-06
"""
from alembic import op

revision = "0003_chariow"
down_revision = "0002_microsoft_oauth"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE credit_transactions ADD COLUMN IF NOT EXISTS chariow_sale_id TEXT")
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_credit_tx_chariow_sale "
        "ON credit_transactions (chariow_sale_id) WHERE chariow_sale_id IS NOT NULL"
    )
    op.execute("""
        CREATE TABLE IF NOT EXISTS chariow_checkouts (
            ref UUID PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(id),
            pack_id TEXT NOT NULL,
            product_id TEXT NOT NULL,
            sale_id TEXT UNIQUE,
            credits INTEGER NOT NULL,
            expected_amount TEXT NOT NULL,
            currency TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'initiated',
            source TEXT NOT NULL DEFAULT 'app',
            detail TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            credited_at TIMESTAMPTZ
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_chariow_checkouts_user ON chariow_checkouts (user_id, created_at DESC)")


def downgrade():
    op.execute("DROP TABLE IF EXISTS chariow_checkouts")
    op.execute("DROP INDEX IF EXISTS uq_credit_tx_chariow_sale")
    op.execute("ALTER TABLE credit_transactions DROP COLUMN IF EXISTS chariow_sale_id")
