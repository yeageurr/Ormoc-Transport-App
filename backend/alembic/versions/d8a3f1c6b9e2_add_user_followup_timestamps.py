"""Add driver application submission and follow-up timestamps.

Revision ID: d8a3f1c6b9e2
Revises: f7a8b9c0d1e2
Create Date: 2026-12-17
"""

from alembic import op
import sqlalchemy as sa


revision = "d8a3f1c6b9e2"
down_revision = "f7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
  op.add_column(
    "users",
    sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
  )
  op.add_column(
    "users",
    sa.Column("last_followup_at", sa.DateTime(timezone=True), nullable=True),
  )


def downgrade() -> None:
  op.drop_column("users", "last_followup_at")
  op.drop_column("users", "submitted_at")
