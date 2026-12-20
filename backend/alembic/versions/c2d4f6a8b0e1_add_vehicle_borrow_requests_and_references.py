"""Add vehicle borrowing requests and notification references.

Revision ID: c2d4f6a8b0e1
Revises: b2c4e6f8a0d2
"""

from alembic import op
import sqlalchemy as sa


revision = "c2d4f6a8b0e1"
down_revision = "b2c4e6f8a0d2"
branch_labels = None
depends_on = None


ASSIGNMENT_COLLISION_GROUPS_SQL = sa.text(
  """
  SELECT COUNT(*)
  FROM (
    SELECT vehicle_id
    FROM vehicle_borrower_assignments
    GROUP BY vehicle_id
    HAVING COUNT(*) > 1
  ) AS assignment_collision_groups
  """
)


def _assert_no_multiple_vehicle_assignments(bind) -> None:
  collision_groups = int(bind.execute(ASSIGNMENT_COLLISION_GROUPS_SQL).scalar_one())
  if collision_groups:
    raise RuntimeError(
      "Cannot create uq_vehicle_borrower_assignments_vehicle_id: "
      f"{collision_groups} vehicle assignment group(s) contain multiple rows; "
      "resolve them before retrying the migration."
    )


def upgrade() -> None:
  bind = op.get_bind()
  _assert_no_multiple_vehicle_assignments(bind)

  op.create_table(
    "vehicle_borrow_requests",
    sa.Column("request_id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("vehicle_id", sa.Integer(), nullable=False),
    sa.Column("borrower_id", sa.Integer(), nullable=False),
    sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
    sa.Column("owner_message", sa.String(length=255), nullable=True),
    sa.Column("return_note", sa.String(length=255), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("return_requested_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint(
      "status IN ('pending','approved','rejected','cancelled','ended')",
      name="ck_vehicle_borrow_requests_status",
    ),
    sa.ForeignKeyConstraint(
      ["vehicle_id"],
      ["vehicles.vehicle_id"],
      name="fk_vehicle_borrow_requests_vehicle_id_vehicles",
      ondelete="CASCADE",
    ),
    sa.ForeignKeyConstraint(
      ["borrower_id"],
      ["users.user_id"],
      name="fk_vehicle_borrow_requests_borrower_id_users",
      ondelete="CASCADE",
    ),
    sa.PrimaryKeyConstraint("request_id"),
  )
  op.create_index(
    "uq_vehicle_borrow_requests_pending_borrower",
    "vehicle_borrow_requests",
    ["borrower_id"],
    unique=True,
    postgresql_where=sa.text("status = 'pending'"),
  )
  op.create_index(
    "ix_vehicle_borrow_requests_vehicle_status",
    "vehicle_borrow_requests",
    ["vehicle_id", "status"],
  )

  op.add_column(
    "vehicle_borrower_assignments",
    sa.Column("request_id", sa.Integer(), nullable=True),
  )
  op.create_foreign_key(
    "fk_vba_request_id_vbr",
    "vehicle_borrower_assignments",
    "vehicle_borrow_requests",
    ["request_id"],
    ["request_id"],
    ondelete="SET NULL",
  )
  op.execute(
    sa.text(
      """
      WITH inserted AS (
        INSERT INTO vehicle_borrow_requests (
          vehicle_id,
          borrower_id,
          status,
          created_at,
          decided_at
        )
        SELECT vehicle_id, borrower_id, 'approved', assigned_at, assigned_at
        FROM vehicle_borrower_assignments
        RETURNING request_id, vehicle_id, borrower_id
      )
      UPDATE vehicle_borrower_assignments AS a
      SET request_id = inserted.request_id
      FROM inserted
      WHERE a.vehicle_id = inserted.vehicle_id
        AND a.borrower_id = inserted.borrower_id
      """
    )
  )
  op.create_unique_constraint(
    "uq_vehicle_borrower_assignments_vehicle_id",
    "vehicle_borrower_assignments",
    ["vehicle_id"],
  )

  op.add_column(
    "notifications",
    sa.Column("reference_type", sa.String(length=30), nullable=True),
  )
  op.add_column(
    "notifications",
    sa.Column("reference_id", sa.Integer(), nullable=True),
  )


def downgrade() -> None:
  op.drop_column("notifications", "reference_id")
  op.drop_column("notifications", "reference_type")

  op.drop_constraint(
    "uq_vehicle_borrower_assignments_vehicle_id",
    "vehicle_borrower_assignments",
    type_="unique",
  )
  op.drop_constraint(
    "fk_vba_request_id_vbr",
    "vehicle_borrower_assignments",
    type_="foreignkey",
  )
  op.drop_column("vehicle_borrower_assignments", "request_id")

  op.drop_index(
    "ix_vehicle_borrow_requests_vehicle_status",
    table_name="vehicle_borrow_requests",
  )
  op.drop_index(
    "uq_vehicle_borrow_requests_pending_borrower",
    table_name="vehicle_borrow_requests",
  )
  op.drop_table("vehicle_borrow_requests")
