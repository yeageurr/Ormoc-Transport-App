"""Add vehicle verification and borrowing-listing fields.

Revision ID: b2c4e6f8a0d2
Revises: a9d2f4c6b8e1
"""

from alembic import op
import sqlalchemy as sa


revision = "b2c4e6f8a0d2"
down_revision = "a9d2f4c6b8e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
  op.add_column(
    "vehicles",
    sa.Column("verification_status", sa.String(length=20), nullable=True),
  )
  op.execute("UPDATE vehicles SET verification_status = 'verified'")
  op.alter_column(
    "vehicles",
    "verification_status",
    existing_type=sa.String(length=20),
    nullable=False,
    server_default="pending",
  )

  op.add_column(
    "vehicles",
    sa.Column("reviewed_by", sa.Integer(), nullable=True),
  )
  op.create_foreign_key(
    "fk_vehicles_reviewed_by_accounts",
    "vehicles",
    "accounts",
    ["reviewed_by"],
    ["account_id"],
  )
  op.add_column(
    "vehicles",
    sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
  )
  op.add_column(
    "vehicles",
    sa.Column("rejection_reason", sa.String(length=500), nullable=True),
  )
  op.add_column(
    "vehicles",
    sa.Column("registration_doc_path", sa.String(length=255), nullable=True),
  )
  op.add_column(
    "vehicles",
    sa.Column(
      "is_listed_for_borrow",
      sa.Boolean(),
      nullable=False,
      server_default=sa.text("false"),
    ),
  )
  op.add_column(
    "vehicles",
    sa.Column("pickup_location", sa.String(length=120), nullable=True),
  )

  op.create_check_constraint(
    "ck_vehicles_verification_status",
    "vehicles",
    "verification_status IN ('pending','verified','rejected')",
  )
  op.create_check_constraint(
    "ck_vehicles_listed_only_when_verified",
    "vehicles",
    "NOT is_listed_for_borrow OR verification_status = 'verified'",
  )


def downgrade() -> None:
  op.drop_constraint(
    "ck_vehicles_listed_only_when_verified", "vehicles", type_="check"
  )
  op.drop_constraint("ck_vehicles_verification_status", "vehicles", type_="check")
  op.drop_constraint("fk_vehicles_reviewed_by_accounts", "vehicles", type_="foreignkey")
  op.drop_column("vehicles", "pickup_location")
  op.drop_column("vehicles", "is_listed_for_borrow")
  op.drop_column("vehicles", "registration_doc_path")
  op.drop_column("vehicles", "rejection_reason")
  op.drop_column("vehicles", "reviewed_at")
  op.drop_column("vehicles", "reviewed_by")
  op.drop_column("vehicles", "verification_status")
