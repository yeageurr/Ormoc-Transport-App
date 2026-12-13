"""Add driver app presence timestamps.

Revision ID: d7a1b3c5e9f2
Revises: f6a2c8d0e4b1
Create Date: 2026-12-12
"""

from alembic import op
import sqlalchemy as sa


revision = "d7a1b3c5e9f2"
down_revision = "f6a2c8d0e4b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
  op.create_table(
    "driver_presence",
    sa.Column("driver_id", sa.Integer(), autoincrement=False, nullable=False),
    sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    sa.ForeignKeyConstraint(["driver_id"], ["users.user_id"]),
    sa.PrimaryKeyConstraint("driver_id"),
  )


def downgrade() -> None:
  op.drop_table("driver_presence")
