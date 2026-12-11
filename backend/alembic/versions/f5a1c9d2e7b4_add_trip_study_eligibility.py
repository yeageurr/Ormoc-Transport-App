"""Add trip completion source and study exclusion flag.

Revision ID: f5a1c9d2e7b4
Revises: a8c2e4f6b0d2
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa


revision = "f5a1c9d2e7b4"
down_revision = "a8c2e4f6b0d2"
branch_labels = None
depends_on = None

AUTO_END_LIMIT_MINUTES = 24 * 60
AUTO_END_TOLERANCE_MINUTES = 5
AUTO_END_BACKFILL_THRESHOLD_MINUTES = AUTO_END_LIMIT_MINUTES - AUTO_END_TOLERANCE_MINUTES


def upgrade() -> None:
  op.add_column("trips", sa.Column("completion_reason", sa.String(length=10), nullable=True))
  op.add_column(
    "trips",
    sa.Column("is_test", sa.Boolean(), server_default=sa.false(), nullable=False),
  )

  op.execute(
    sa.text(
      f"""
      UPDATE trips
      SET completion_reason = CASE
        WHEN time_arrived IS NOT NULL
          AND EXTRACT(EPOCH FROM (time_arrived - time_departed)) / 60 >= {AUTO_END_BACKFILL_THRESHOLD_MINUTES}
          THEN 'auto'
        ELSE 'driver'
      END
      WHERE is_complete IS TRUE
      """
    )
  )
  op.create_check_constraint(
    "ck_trips_completion_reason",
    "trips",
    "completion_reason IS NULL OR completion_reason IN ('driver', 'auto')",
  )


def downgrade() -> None:
  op.drop_constraint("ck_trips_completion_reason", "trips", type_="check")
  op.drop_column("trips", "is_test")
  op.drop_column("trips", "completion_reason")
