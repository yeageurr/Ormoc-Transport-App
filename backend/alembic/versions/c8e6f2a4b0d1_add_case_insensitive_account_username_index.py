"""Add case-insensitive unique index on account usernames.

Revision ID: c8e6f2a4b0d1
Revises: d8a3f1c6b9e2
Create Date: 2026-12-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c8e6f2a4b0d1"
down_revision: Union[str, Sequence[str], None] = "d8a3f1c6b9e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


COLLISION_GROUPS_SQL = sa.text(
  """
  SELECT COUNT(*)
  FROM (
    SELECT lower(username)
    FROM accounts
    GROUP BY lower(username)
    HAVING COUNT(*) > 1
  ) AS username_collision_groups
  """
)


def _assert_no_username_collision_groups(bind) -> None:
  collision_groups = int(bind.execute(COLLISION_GROUPS_SQL).scalar_one())
  if collision_groups:
    raise RuntimeError(
      "Cannot create uq_accounts_username_lower: "
      f"{collision_groups} case-insensitive username collision group(s) found; "
      "resolve them before retrying the migration."
    )


def upgrade() -> None:
  bind = op.get_bind()
  _assert_no_username_collision_groups(bind)
  op.create_index(
    "uq_accounts_username_lower",
    "accounts",
    [sa.text("lower(username)")],
    unique=True,
  )


def downgrade() -> None:
  op.drop_index("uq_accounts_username_lower", table_name="accounts")
