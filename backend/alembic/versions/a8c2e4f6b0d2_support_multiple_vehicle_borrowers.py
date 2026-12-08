"""Support multiple borrower assignments per vehicle.

Revision ID: a8c2e4f6b0d2
Revises: c9d1e3f5a7b2
Create Date: 2026-12-08
"""

from alembic import op
import sqlalchemy as sa


revision = "a8c2e4f6b0d2"
down_revision = "c9d1e3f5a7b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
  op.create_table(
    "vehicle_borrower_assignments",
    sa.Column("vehicle_id", sa.Integer(), nullable=False),
    sa.Column("borrower_id", sa.Integer(), nullable=False),
    sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.vehicle_id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["borrower_id"], ["users.user_id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("vehicle_id", "borrower_id"),
    sa.UniqueConstraint("borrower_id", name="uq_vehicle_borrower_assignments_borrower_id"),
  )

  bind = op.get_bind()
  bind.execute(sa.text(
    """
    INSERT INTO vehicle_borrower_assignments (vehicle_id, borrower_id)
    SELECT vehicle_id, borrower_id FROM vehicles WHERE borrower_id IS NOT NULL
    """
  ))

  op.drop_constraint("uq_vehicles_borrower_id", "vehicles", type_="unique")
  op.drop_constraint("fk_vehicles_borrower_id_users", "vehicles", type_="foreignkey")
  op.drop_column("vehicles", "borrower_id")


def downgrade() -> None:
  bind = op.get_bind()
  multiple_assignments = bind.execute(sa.text(
    """
    SELECT vehicle_id, COUNT(*) AS borrower_count
    FROM vehicle_borrower_assignments
    GROUP BY vehicle_id
    HAVING COUNT(*) > 1
    LIMIT 1
    """
  )).first()
  if multiple_assignments:
    raise RuntimeError(
      "Cannot downgrade vehicle borrower assignments: at least one vehicle has multiple borrowers"
    )

  op.add_column("vehicles", sa.Column("borrower_id", sa.Integer(), nullable=True))
  op.create_foreign_key(
    "fk_vehicles_borrower_id_users", "vehicles", "users", ["borrower_id"], ["user_id"]
  )
  op.create_unique_constraint("uq_vehicles_borrower_id", "vehicles", ["borrower_id"])
  bind.execute(sa.text(
    """
    UPDATE vehicles AS v
    SET borrower_id = a.borrower_id
    FROM vehicle_borrower_assignments AS a
    WHERE a.vehicle_id = v.vehicle_id
    """
  ))
  op.drop_table("vehicle_borrower_assignments")
