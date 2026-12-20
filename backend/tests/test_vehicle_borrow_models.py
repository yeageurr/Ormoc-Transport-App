from sqlalchemy import CheckConstraint, String
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex

from app.models import Notification, Vehicle, VehicleBorrowerAssignment, VehicleBorrowRequest
from app.models.vehicle_statuses import (
  VEHICLE_BORROW_REQUEST_STATUSES,
  VEHICLE_VERIFICATION_STATUSES,
)


def _checks(table):
  return {constraint.name: " ".join(str(constraint.sqltext).split())
          for constraint in table.constraints if isinstance(constraint, CheckConstraint)}


def test_vehicle_verification_and_listing_columns_match_constraints_and_defaults():
  table = Vehicle.__table__
  expected_columns = {
    "verification_status",
    "reviewed_by",
    "reviewed_at",
    "rejection_reason",
    "registration_doc_path",
    "is_listed_for_borrow",
    "pickup_location",
  }
  assert expected_columns <= set(table.columns.keys())

  verification = table.c.verification_status
  assert isinstance(verification.type, String) and verification.type.length == 20
  assert verification.nullable is False
  assert str(verification.server_default.arg) == "pending"
  assert table.c.reviewed_by.nullable is True
  assert next(iter(table.c.reviewed_by.foreign_keys)).target_fullname == "accounts.account_id"
  assert table.c.reviewed_at.type.timezone is True and table.c.reviewed_at.nullable is True
  assert isinstance(table.c.rejection_reason.type, String)
  assert table.c.rejection_reason.type.length == 500 and table.c.rejection_reason.nullable is True
  assert table.c.registration_doc_path.type.length == 255
  assert table.c.registration_doc_path.nullable is True
  assert table.c.is_listed_for_borrow.nullable is False
  assert str(table.c.is_listed_for_borrow.server_default.arg) == "false"
  assert table.c.pickup_location.type.length == 120 and table.c.pickup_location.nullable is True

  checks = _checks(table)
  assert checks["ck_vehicles_verification_status"] == (
    "verification_status IN ('pending','verified','rejected')"
  )
  assert checks["ck_vehicles_listed_only_when_verified"] == (
    "NOT is_listed_for_borrow OR verification_status = 'verified'"
  )
  assert VEHICLE_VERIFICATION_STATUSES == ("pending", "verified", "rejected")


def test_vehicle_borrow_request_columns_checks_and_indexes():
  table = VehicleBorrowRequest.__table__
  assert set(table.columns.keys()) == {
    "request_id",
    "vehicle_id",
    "borrower_id",
    "status",
    "owner_message",
    "return_note",
    "created_at",
    "decided_at",
    "return_requested_at",
    "ended_at",
  }
  assert table.c.request_id.primary_key is True
  assert isinstance(table.c.status.type, String) and table.c.status.type.length == 20
  assert table.c.status.nullable is False
  assert str(table.c.status.server_default.arg) == "pending"
  assert table.c.created_at.type.timezone is True
  assert table.c.created_at.nullable is False
  assert table.c.created_at.server_default is not None
  for name in ("owner_message", "return_note"):
    assert table.c[name].type.length == 255 and table.c[name].nullable is True
  for name in ("decided_at", "return_requested_at", "ended_at"):
    assert table.c[name].type.timezone is True and table.c[name].nullable is True

  checks = _checks(table)
  assert checks["ck_vehicle_borrow_requests_status"] == (
    "status IN ('pending','approved','rejected','cancelled','ended')"
  )
  assert VEHICLE_BORROW_REQUEST_STATUSES == (
    "pending", "approved", "rejected", "cancelled", "ended"
  )

  indexes = {index.name: index for index in table.indexes}
  pending_index = indexes["uq_vehicle_borrow_requests_pending_borrower"]
  assert pending_index.unique is True
  assert [column.name for column in pending_index.columns] == ["borrower_id"]
  predicate = str(pending_index.dialect_options["postgresql"]["where"])
  assert predicate == "status = 'pending'"
  assert "WHERE status = 'pending'" in str(
    CreateIndex(pending_index).compile(dialect=postgresql.dialect())
  )
  route_index = indexes["ix_vehicle_borrow_requests_vehicle_status"]
  assert [column.name for column in route_index.columns] == ["vehicle_id", "status"]

  assert next(iter(table.c.vehicle_id.foreign_keys)).ondelete == "CASCADE"
  assert next(iter(table.c.borrower_id.foreign_keys)).ondelete == "CASCADE"


def test_vehicle_borrow_assignment_request_reference_and_unique_vehicle_constraint():
  table = VehicleBorrowerAssignment.__table__
  request_id = table.c.request_id
  assert request_id.nullable is True
  foreign_key = next(iter(request_id.foreign_keys))
  assert foreign_key.target_fullname == "vehicle_borrow_requests.request_id"
  assert foreign_key.ondelete == "SET NULL"
  unique_constraints = {constraint.name: constraint for constraint in table.constraints}
  assert "uq_vehicle_borrower_assignments_vehicle_id" in unique_constraints
  assert [column.name for column in unique_constraints[
    "uq_vehicle_borrower_assignments_vehicle_id"
  ].columns] == ["vehicle_id"]
  assert "uq_vehicle_borrower_assignments_borrower_id" in unique_constraints


def test_notification_reference_columns_are_nullable_and_unindexed():
  table = Notification.__table__
  assert isinstance(table.c.reference_type.type, String)
  assert table.c.reference_type.type.length == 30
  assert table.c.reference_type.nullable is True
  assert table.c.reference_id.type.python_type is int
  assert table.c.reference_id.nullable is True
  assert not any(
    "reference_type" in {column.name for column in index.columns}
    or "reference_id" in {column.name for column in index.columns}
    for index in table.indexes
  )
