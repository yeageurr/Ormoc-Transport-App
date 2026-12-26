"""Add private selfie path to driver applications.

Revision ID: e9b2c4d6f8a0
Revises: c2d4f6a8b0e1
"""

from alembic import op
import sqlalchemy as sa


revision = "e9b2c4d6f8a0"
down_revision = "c2d4f6a8b0e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
  op.add_column("users", sa.Column("selfie_photo_path", sa.String(length=255), nullable=True))


def downgrade() -> None:
  op.drop_column("users", "selfie_photo_path")
