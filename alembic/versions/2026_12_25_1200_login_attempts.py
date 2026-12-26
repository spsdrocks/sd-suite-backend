"""Add login attempts table

Revision ID: 004
Revises: 003
Create Date: 2026-12-25
"""

from alembic import op

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE login_attempts (
            client VARCHAR(64) PRIMARY KEY,
            attempts INTEGER NOT NULL DEFAULT 1,
            window_started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS login_attempts")
