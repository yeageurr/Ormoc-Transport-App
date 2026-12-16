"""Add driver application status and review details to users.

Revision ID: f7a8b9c0d1e2
Revises: e2f4a6c8d0b1
Create Date: 2026-12-17
"""

from alembic import op
import sqlalchemy as sa


revision = "f7a8b9c0d1e2"
down_revision = "e2f4a6c8d0b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
  op.add_column(
    "users",
    sa.Column(
      "application_status",
      sa.String(length=20),
      server_default=sa.text("'approved'"),
      nullable=False,
    ),
  )
  op.alter_column(
    "users",
    "application_status",
    existing_type=sa.String(length=20),
    server_default=None,
    existing_nullable=False,
  )
  op.add_column("users", sa.Column("reviewed_by", sa.Integer(), nullable=True))
  op.add_column("users", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
  op.add_column("users", sa.Column("rejection_reason", sa.String(length=255), nullable=True))
  op.add_column("users", sa.Column("profile_photo_path", sa.String(length=255), nullable=True))
  op.add_column("users", sa.Column("license_photo_path", sa.String(length=255), nullable=True))
  op.create_check_constraint(
    "ck_users_application_status",
    "users",
    "application_status IN ('pending','approved','rejected')",
  )
  op.create_foreign_key(
    "fk_users_reviewed_by_accounts",
    "users",
    "accounts",
    ["reviewed_by"],
    ["account_id"],
  )


def downgrade() -> None:
  op.drop_constraint("ck_users_application_status", "users", type_="check")
  op.drop_constraint("fk_users_reviewed_by_accounts", "users", type_="foreignkey")
  op.drop_column("users", "license_photo_path")
  op.drop_column("users", "profile_photo_path")
  op.drop_column("users", "rejection_reason")
  op.drop_column("users", "reviewed_at")
  op.drop_column("users", "reviewed_by")
  op.drop_column("users", "application_status")
