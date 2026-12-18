"""Expand driver application rejection reason length.

Revision ID: a9d2f4c6b8e1
Revises: c8e6f2a4b0d1
Create Date: 2026-12-17
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a9d2f4c6b8e1"
down_revision: Union[str, Sequence[str], None] = "c8e6f2a4b0d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
  op.alter_column(
    "users",
    "rejection_reason",
    existing_type=sa.String(length=255),
    type_=sa.String(length=500),
    existing_nullable=True,
  )


def downgrade() -> None:
  bind = op.get_bind()
  longer_reasons = int(
    bind.execute(
      sa.text(
        "SELECT COUNT(*) FROM users "
        "WHERE rejection_reason IS NOT NULL AND char_length(rejection_reason) > 255"
      )
    ).scalar_one()
  )
  if longer_reasons:
    raise RuntimeError(
      "Cannot narrow users.rejection_reason to VARCHAR(255): "
      f"{longer_reasons} row(s) contain a longer reason."
    )
  op.alter_column(
    "users",
    "rejection_reason",
    existing_type=sa.String(length=500),
    type_=sa.String(length=255),
    existing_nullable=True,
  )
