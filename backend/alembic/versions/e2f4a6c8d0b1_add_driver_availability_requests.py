"""Add driver availability requests.

Revision ID: e2f4a6c8d0b1
Revises: d7a1b3c5e9f2
Create Date: 2026-12-12
"""

from alembic import op
import sqlalchemy as sa


revision = "e2f4a6c8d0b1"
down_revision = "d7a1b3c5e9f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
  op.create_table(
    "driver_availability_requests",
    sa.Column("request_id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("driver_id", sa.Integer(), nullable=False),
    sa.Column("route_id", sa.Integer(), nullable=False),
    sa.Column("status", sa.String(length=20), server_default=sa.text("'pending'"), nullable=False),
    sa.Column("requested_by", sa.Integer(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(
      "status IN ('pending', 'confirmed', 'declined', 'expired')",
      name="ck_driver_availability_requests_status",
    ),
    sa.ForeignKeyConstraint(["driver_id"], ["users.user_id"]),
    sa.ForeignKeyConstraint(["route_id"], ["routes.route_id"]),
    sa.ForeignKeyConstraint(["requested_by"], ["accounts.account_id"]),
    sa.PrimaryKeyConstraint("request_id"),
  )
  op.create_index(
    "uq_driver_availability_requests_pending_driver",
    "driver_availability_requests",
    ["driver_id"],
    unique=True,
    postgresql_where=sa.text("status = 'pending'"),
  )
  op.create_index(
    "ix_driver_availability_requests_route_status_expires_at",
    "driver_availability_requests",
    ["route_id", "status", "expires_at"],
    unique=False,
  )


def downgrade() -> None:
  op.drop_index(
    "ix_driver_availability_requests_route_status_expires_at",
    table_name="driver_availability_requests",
  )
  op.drop_index(
    "uq_driver_availability_requests_pending_driver",
    table_name="driver_availability_requests",
  )
  op.drop_table("driver_availability_requests")
