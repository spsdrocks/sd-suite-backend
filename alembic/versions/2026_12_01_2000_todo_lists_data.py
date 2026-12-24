"""Add items column to todo_lists table

Revision ID: 002
Revises: 001
Create Date: 2026-12-01
"""

from alembic import op


revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE todo_lists
        ADD COLUMN items JSONB DEFAULT '{}'::jsonb
    """);


def downgrade() -> None:
    op.execute("""
        ALTER TABLE todo_lists
        DROP COLUMN items
    """);