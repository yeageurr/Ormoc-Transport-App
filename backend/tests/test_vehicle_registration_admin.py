from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import Update
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import BindParameter

from app.core.permissions import require_role
from app.enums import AccountRole, AccountStatus, AuditAction, VehicleActivityStatus, VehicleCondition
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.vehicle import Vehicle
from app.routers.vehicles import _build_borrowable_vehicles_query
from app.schemas.vehicle import VehicleAdminResponse
from app.schemas.vehicle_registration_admin import VehicleRegistrationRejectRequest
from app.services.vehicle_registrations_admin import (
  VEHICLE_REGISTRATION_NOT_FOUND,
  VEHICLE_REGISTRATION_NOT_PENDING,
  _build_vehicle_registrations_query,
  approve_vehicle_registration,
  build_vehicle_review_claim_statement,
  get_vehicle_registration,
  list_vehicle_registrations,
  reject_vehicle_registration,
)


NOW = datetime(2026, 12, 20, 4, 0, tzinfo=timezone.utc)
ADMIN_ID = 901


def _owner(user_id=41):
  return SimpleNamespace(
    user_id=user_id,
    driver_id=f"DRV-{user_id:04d}",
    first_name="Juan",
    last_name="Dela Cruz",
    contact_number="09171234567",
    email="juan@example.test",
    license_num="LIC1234567890",
    license_expiry=NOW,
    application_status="approved",
    submitted_at=NOW,
    last_followup_at=None,
    reviewed_at=None,
    rejection_reason=None,
  )


def _vehicle(
  vehicle_id=31,
  *,
  status_value="pending",
  created_on=NOW,
  registration_doc_path="private/orcr/marked-object",
  owner=None,
):
  return SimpleNamespace(
    vehicle_id=vehicle_id,
    owner_id=(owner or _owner()).user_id,
    owner=owner or _owner(),
    plate_number=f"ABC{vehicle_id}",
    body_number=f"BODY{vehicle_id}",
    body_color="#123ABC",
    vehicle_type="jeepney",
    registry_expiration=NOW,
    verification_status=status_value,
    rejection_reason="previous reason" if status_value == "rejected" else None,
    created_on=created_on,
    reviewed_at=NOW if status_value != "pending" else None,
    reviewed_by=ADMIN_ID if status_value != "pending" else None,
    registration_doc_path=registration_doc_path,
    is_registered=status_value == "verified",
    is_listed_for_borrow=False,
    activity_status=VehicleActivityStatus.ACTIVE,
    condition=VehicleCondition.NEW,
    borrower_id=None,
    borrower_ids=[],
    updated_on=None,
  )


def _value(expression):
  return getattr(expression, "value", expression)


class FakeResult:
  def __init__(self, value=None):
    self.value = value

  def scalar_one_or_none(self):
    return self.value


class FakeQuery:
  def __init__(self, db, model):
    self.db = db
    self.model = model
    self.conditions = []
    self.skip = 0
    self.take = None
    self.orders = []

  def options(self, *_args, **_kwargs):
    return self

  def filter(self, *conditions):
    self.conditions.extend(conditions)
    return self

  def order_by(self, *orders):
    self.orders.extend(orders)
    return self

  def offset(self, value):
    self.skip = value
    return self

  def limit(self, value):
    self.take = value
    return self

  def _rows(self):
    rows = list(self.db.vehicles)
    for condition in self.conditions:
      key = condition.left.key
      expected = _value(condition.right)
      rows = [row for row in rows if getattr(row, key) == expected]
    for order in reversed(self.orders):
      expression = getattr(order, "element", order)
      key = expression.key
      rows.sort(key=lambda row: getattr(row, key))
    return rows

  def count(self):
    return len(self._rows())

  def all(self):
    rows = self._rows()[self.skip:]
    return rows if self.take is None else rows[:self.take]

  def first(self):
    rows = self._rows()
    return rows[0] if rows else None


class FakeDB:
  def __init__(self, vehicles, *, lose_claim=False):
    self.vehicles = list(vehicles)
    self.audit_rows = []
    self.lose_claim = lose_claim
    self.commit_count = 0
    self.rollback_count = 0
    self.snapshot = None

  def query(self, model):
    assert model is Vehicle
    return FakeQuery(self, model)

  def execute(self, statement):
    assert isinstance(statement, Update)
    vehicle_id = next(_value(condition.right) for condition in statement._where_criteria if condition.left.key == "vehicle_id")
    required_status = next(_value(condition.right) for condition in statement._where_criteria if condition.left.key == "verification_status")
    vehicle = next((row for row in self.vehicles if row.vehicle_id == vehicle_id), None)
    if self.lose_claim or vehicle is None or vehicle.verification_status != required_status:
      return FakeResult()
    self.snapshot = {
      key: getattr(vehicle, key)
      for key in ("verification_status", "is_registered", "reviewed_by", "reviewed_at", "rejection_reason")
    }
    for column, expression in statement._values.items():
      key = getattr(column, "key", str(column))
      if isinstance(expression, BindParameter):
        value = expression.value
      elif getattr(expression, "name", None) == "now":
        value = NOW
      else:
        value = expression
      setattr(vehicle, key, value)
    return FakeResult(vehicle.vehicle_id)

  def add(self, row):
    assert isinstance(row, AuditLog)
    self.audit_rows.append(row)

  def commit(self):
    self.commit_count += 1
    self.snapshot = None

  def rollback(self):
    self.rollback_count += 1
    if self.snapshot is not None:
      vehicle = self.vehicles[0]
      for key, value in self.snapshot.items():
        setattr(vehicle, key, value)
    self.snapshot = None
    self.audit_rows.clear()


def test_vehicle_registration_list_filters_orders_and_paginates():
  rows = [
    _vehicle(33, created_on=NOW),
    _vehicle(31, created_on=NOW.replace(day=19)),
    _vehicle(32, status_value="verified", created_on=NOW.replace(day=18)),
  ]
  db = FakeDB(rows)
  result = list_vehicle_registrations(db, status_filter="pending", page=1, limit=1)
  assert result.total == 2
  assert result.page == 1 and result.limit == 1
  assert [item.vehicle_id for item in result.items] == [31]
  assert result.items[0].owner.user_id == 41
  assert result.items[0].has_document is True
  assert "registration_doc_path" not in result.items[0].model_dump()


def test_vehicle_registration_detail_includes_only_allowed_owner_details():
  vehicle = _vehicle()
  detail = get_vehicle_registration(FakeDB([vehicle]), vehicle.vehicle_id)
  assert detail.owner.driver_id == "DRV-0041"
  assert detail.owner.email == "juan@example.test"
  assert detail.owner.license_num == "LIC1234567890"
  assert "registration_doc_path" not in detail.model_dump()
  with pytest.raises(HTTPException) as error:
    get_vehicle_registration(FakeDB([]), 999)
  assert error.value.status_code == 404
  assert error.value.detail == VEHICLE_REGISTRATION_NOT_FOUND


def test_vehicle_review_claim_is_conditioned_on_pending_and_uses_database_clock():
  statement = build_vehicle_review_claim_statement(31, ADMIN_ID, "verified", None)
  sql = str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
  assert "vehicles.verification_status = 'pending'" in sql
  assert "reviewed_by=901" in sql
  assert "reviewed_at=now()" in sql
  assert "RETURNING vehicles.vehicle_id" in sql


@pytest.mark.parametrize("decision", ["verified", "rejected"])
def test_vehicle_registration_review_is_atomic_and_audited_without_reason(decision):
  vehicle = _vehicle()
  db = FakeDB([vehicle])
  reason = "Do not copy this text to audit" if decision == "rejected" else None
  result = (
    approve_vehicle_registration(db, vehicle_id=31, admin_account_id=ADMIN_ID)
    if decision == "verified"
    else reject_vehicle_registration(db, vehicle_id=31, admin_account_id=ADMIN_ID, reason=reason)
  )
  expected_status = "verified" if decision == "verified" else "rejected"
  assert result.model_dump() == {"vehicle_id": 31, "verification_status": expected_status}
  assert vehicle.verification_status == expected_status
  assert vehicle.is_registered is (decision == "verified")
  assert vehicle.reviewed_by == ADMIN_ID and vehicle.reviewed_at == NOW
  assert vehicle.rejection_reason == reason
  assert db.commit_count == 1 and len(db.audit_rows) == 1
  audit = db.audit_rows[0]
  assert audit.action == AuditAction.UPDATE
  assert audit.actor_id == ADMIN_ID and audit.actor_type == "account"
  assert audit.target_table == "vehicles" and audit.target_id == 31
  assert audit.details == ("Vehicle registration approved" if decision == "verified" else "Vehicle registration rejected")
  assert audit.context == {"admin_account_id": ADMIN_ID, "vehicle_id": 31}
  assert all(isinstance(value, int) for value in audit.context.values())
  assert reason is None or reason not in audit.details and reason not in str(audit.context)


@pytest.mark.parametrize("state", ["verified", "rejected"])
@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_non_pending_vehicle_review_returns_409_without_audit(state, decision):
  db = FakeDB([_vehicle(status_value=state)])
  with pytest.raises(HTTPException) as error:
    if decision == "approve":
      approve_vehicle_registration(db, vehicle_id=31, admin_account_id=ADMIN_ID)
    else:
      reject_vehicle_registration(db, vehicle_id=31, admin_account_id=ADMIN_ID, reason="Reason")
  assert error.value.status_code == 409
  assert error.value.detail == VEHICLE_REGISTRATION_NOT_PENDING
  assert db.commit_count == 0 and not db.audit_rows


def test_lost_vehicle_review_claim_returns_409_without_audit():
  db = FakeDB([_vehicle()], lose_claim=True)
  with pytest.raises(HTTPException) as error:
    approve_vehicle_registration(db, vehicle_id=31, admin_account_id=ADMIN_ID)
  assert error.value.status_code == 409
  assert error.value.detail == VEHICLE_REGISTRATION_NOT_PENDING
  assert db.rollback_count == 1 and db.commit_count == 0 and not db.audit_rows


def test_vehicle_reject_reason_trims_and_validates_length():
  reason = "R" * 500
  assert VehicleRegistrationRejectRequest(reason=f" {reason} ").reason == reason
  for invalid in ("", "   ", "R" * 501):
    with pytest.raises(ValueError):
      VehicleRegistrationRejectRequest(reason=invalid)


def test_non_admin_is_forbidden_by_registration_review_role_dependency():
  checker = require_role(AccountRole.ADMIN)
  driver = Account(
    account_id=44,
    account_code="AC00000044",
    username="driver44",
    password_hash="hash",
    role=AccountRole.DRIVER,
    status=AccountStatus.ACTIVE,
    must_change_password=False,
    created_on=NOW,
    last_login=NOW,
  )
  with pytest.raises(HTTPException) as error:
    checker(account=driver)
  assert error.value.status_code == 403


def test_vehicle_admin_response_has_additive_review_fields():
  assert {"verification_status", "rejection_reason", "reviewed_at", "is_listed_for_borrow"} <= set(VehicleAdminResponse.model_fields)


def test_borrowable_vehicle_query_filters_to_verified_and_keeps_existing_conditions():
  with Session() as db:
    query = _build_borrowable_vehicles_query(db)
    sql = str(query.statement.compile(dialect=postgresql.dialect()))
  assert "vehicles.verification_status =" in sql
  assert "vehicles.activity_status =" in sql
  assert "accounts.status =" in sql
