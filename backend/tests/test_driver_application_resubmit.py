from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError

from app.core.permissions import require_approved_account, require_approved_driver, require_role
from app.enums import AccountRole, AccountStatus
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.routers import users as users_router
from app.schemas.user import DriverApplicationResubmitRequest
from app.services.driver_registration import PH_TIMEZONE
from app.services.driver_application_resubmit import (
  RESUBMIT_CLAIM_FAILED_MESSAGE,
  RESUBMIT_CONFLICT_MESSAGE,
  RESUBMIT_NOT_REJECTED_MESSAGE,
  build_resubmit_claim_statement,
  resubmit_driver_application,
)


class FakeResult:
  def __init__(self, value):
    self.value = value

  def scalar_one_or_none(self):
    return self.value


class FakeQuery:
  def __init__(self, db, model):
    self.db = db
    self.model = model
    self.conditions = ()

  def filter(self, *conditions):
    self.conditions = conditions
    return self

  def first(self):
    for condition in self.conditions:
      left = condition.left
      is_lower = getattr(left, "name", None) == "lower"
      column = next(iter(left.clauses)) if is_lower else left
      value = getattr(condition.right, "value", None)
      if self.model is User and column.key == "account_id" and value == self.db.account.account_id:
        return self.db.driver
      if column.key not in {"username", "contact_number", "license_num", "email"}:
        continue
      if is_lower and value is not None:
        value = value.lower()
      row = self.db.conflicts.get((self.model, column.key, value))
      if row is None:
        continue
      primary_key = "account_id" if self.model is Account else "user_id"
      excluded_ids = {
        getattr(item.right, "value", None)
        for item in self.conditions
        if getattr(item.left, "key", None) == primary_key
        and getattr(getattr(item, "operator", None), "__name__", "") == "ne"
      }
      if getattr(row, primary_key, None) not in excluded_ids:
        return row
    return None


class FakeSession:
  def __init__(self, status="rejected", username=None, fail_commit=False, claim_returns_none=False):
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    self.account = SimpleNamespace(
      account_id=22,
      username=username or "09123456789",
      email="old@example.com",
      password_hash="original-password-hash",
      role=AccountRole.DRIVER,
      status=AccountStatus.ACTIVE,
    )
    self.driver = SimpleNamespace(
      user_id=33,
      account_id=self.account.account_id,
      driver_id="DRIVER-33",
      first_name="Old",
      last_name="Driver",
      contact_number="09123456789",
      email="old@example.com",
      license_num="OLD1234567890",
      license_expiry=datetime(2030, 1, 29, tzinfo=timezone.utc),
      username=self.account.username,
      application_status=status,
      submitted_at=now,
      last_followup_at=now,
      rejection_reason="Original rejection reason",
      reviewed_by=77,
      reviewed_at=now,
    )
    self.database_now = datetime(2026, 12, 17, 5, 0, tzinfo=timezone.utc)
    self.conflicts = {}
    self.conflicts_after_rollback = None
    self.fail_commit = fail_commit
    self.claim_returns_none = claim_returns_none
    self.claim_statements = []
    self.statements = []
    self.added = []
    self.commit_count = 0
    self.rollback_count = 0
    self._initial_driver = deepcopy(vars(self.driver))
    self._initial_account = deepcopy(vars(self.account))

  def query(self, model):
    return FakeQuery(self, model)

  def add(self, row):
    self.added.append(row)

  def execute(self, statement):
    self.statements.append(statement)
    if getattr(statement, "_returning", ()):
      self.claim_statements.append(statement)
      if self.claim_returns_none or self.driver.application_status != "rejected":
        return FakeResult(None)
      self._apply_values(self.driver, statement)
      return FakeResult(self.driver.user_id)
    table_name = statement.table.name
    target = self.driver if table_name == "users" else self.account
    self._apply_values(target, statement)
    return FakeResult(None)

  def _apply_values(self, target, statement):
    for column, expression in statement._values.items():
      field_name = getattr(column, "key", column)
      if getattr(expression, "name", None) == "now":
        value = self.database_now
      elif hasattr(expression, "value"):
        value = expression.value
      else:
        value = expression
      setattr(target, field_name, value)

  def commit(self):
    self.commit_count += 1
    if self.fail_commit:
      raise IntegrityError("resubmit", {}, ValueError("simulated unique conflict"))

  def rollback(self):
    self.rollback_count += 1
    vars(self.driver).clear()
    vars(self.driver).update(deepcopy(self._initial_driver))
    vars(self.account).clear()
    vars(self.account).update(deepcopy(self._initial_account))
    self.added.clear()
    if self.conflicts_after_rollback is not None:
      self.conflicts = self.conflicts_after_rollback


def _payload(**values):
  return DriverApplicationResubmitRequest(**values)


def _resubmit(db, payload=None):
  return resubmit_driver_application(db, db.account, payload or _payload())


def _assert_pending_response(response):
  assert response.model_dump() == {
    "driver_id": "DRIVER-33",
    "application_status": "pending",
  }


def test_resubmit_empty_body_keeps_details_and_returns_only_public_fields():
  db = FakeSession()
  old_user = deepcopy(vars(db.driver))
  old_account = deepcopy(vars(db.account))

  response = _resubmit(db, _payload())

  _assert_pending_response(response)
  assert db.driver.first_name == old_user["first_name"]
  assert db.driver.last_name == old_user["last_name"]
  assert db.driver.contact_number == old_user["contact_number"]
  assert db.driver.license_num == old_user["license_num"]
  assert db.driver.license_expiry == old_user["license_expiry"]
  assert db.account.username == old_account["username"]
  assert db.driver.application_status == "pending"
  assert db.driver.submitted_at == db.database_now
  assert db.driver.last_followup_at is None
  assert db.driver.rejection_reason == old_user["rejection_reason"]
  assert db.driver.reviewed_by == old_user["reviewed_by"]
  assert db.driver.reviewed_at == old_user["reviewed_at"]
  assert db.account.password_hash == old_account["password_hash"]


@pytest.mark.parametrize(
  ("field", "value", "expected"),
  [
    ("first_name", "NewFirst", "NewFirst"),
    ("last_name", "NewLast", "NewLast"),
    ("contact_number", "09987654321", "09987654321"),
    ("email", "NEW@Example.com", "new@example.com"),
    ("license_num", "NEW1234567890", "NEW1234567890"),
    ("license_expiry", datetime(2032, 2, 3, tzinfo=timezone.utc), datetime(2032, 2, 3, tzinfo=timezone.utc)),
    ("username", "New.Driver", "new.driver"),
  ],
)
def test_resubmit_can_change_each_field_independently(field, value, expected):
  db = FakeSession()
  response = _resubmit(db, _payload(**{field: value}))

  _assert_pending_response(response)
  if field == "email":
    assert db.driver.email == expected
    assert db.account.email == expected
  elif field == "username":
    assert db.account.username == expected
  else:
    assert getattr(db.driver, field) == expected


@pytest.mark.parametrize(
  "license_expiry",
  [
    "2030-01-29",
    "2030-01-29T00:00:00+08:00",
    datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc),
  ],
)
def test_resubmit_stores_license_expiry_as_the_normalized_instant(license_expiry):
  db = FakeSession()
  payload = _payload(license_expiry=license_expiry)

  _resubmit(db, payload)

  expected = datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc)
  assert payload.license_expiry == expected
  assert db.driver.license_expiry == expected


def test_status_prefill_date_round_trips_unchanged_through_resubmit():
  original = datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc)
  status_driver = SimpleNamespace(
    application_status="rejected",
    submitted_at=None,
    rejection_reason="Please correct the details.",
    last_followup_at=None,
    first_name="Test",
    last_name="Driver",
    contact_number="09123456789",
    email="test@example.test",
    license_num="OLD1234567890",
    license_expiry=original,
  )

  class StatusQuery:
    def filter(self, *_conditions):
      return self

    def first(self):
      return status_driver

  class StatusSession:
    def query(self, _model):
      return StatusQuery()

    def execute(self, _statement):
      return SimpleNamespace(scalar_one=lambda: datetime(2026, 12, 18, tzinfo=timezone.utc))

  status_response = users_router.get_my_application_status(
    StatusSession(),
    SimpleNamespace(account_id=15, username="test.driver"),
  )
  assert status_response.license_expiry.isoformat() == "2030-01-29"

  db = FakeSession()
  db.driver.license_expiry = original
  _resubmit(db, _payload(license_expiry=status_response.license_expiry.isoformat()))

  assert db.driver.license_expiry == original
  assert db.driver.license_expiry.astimezone(PH_TIMEZONE).date() == status_response.license_expiry


def test_resubmit_all_fields_together_and_preserves_unsubmitted_fields():
  db = FakeSession()
  response = _resubmit(
    db,
    _payload(
      first_name="  New  ",
      last_name="Person",
      contact_number="09987654321",
      email="NEW@Example.com",
      license_num="NEW1234567890",
      license_expiry=datetime(2032, 2, 3, tzinfo=timezone.utc),
      username="Mixed.Name",
    ),
  )

  _assert_pending_response(response)
  assert db.driver.first_name == "New"
  assert db.driver.last_name == "Person"
  assert db.driver.contact_number == "09987654321"
  assert db.driver.email == db.account.email == "new@example.com"
  assert db.driver.license_num == "NEW1234567890"
  assert db.driver.license_expiry == datetime(2032, 2, 3, tzinfo=timezone.utc)
  assert db.account.username == "mixed.name"


def test_omitted_fields_remain_unchanged_when_one_field_is_submitted():
  db = FakeSession()
  response = _resubmit(db, _payload(first_name="Changed"))

  _assert_pending_response(response)
  assert db.driver.first_name == "Changed"
  assert db.driver.last_name == "Driver"
  assert db.driver.contact_number == "09123456789"
  assert db.driver.email == db.account.email == "old@example.com"
  assert db.driver.license_num == "OLD1234567890"


@pytest.mark.parametrize("username", [None, "omitted"])
def test_null_or_omitted_username_follows_phone_when_default_username(username):
  db = FakeSession()
  values = {"contact_number": "09987654321"}
  if username != "omitted":
    values["username"] = username

  _resubmit(db, _payload(**values))

  assert db.account.username == "09987654321"


def test_custom_username_is_kept_when_phone_changes_without_username():
  db = FakeSession(username="custom.driver")

  _resubmit(db, _payload(contact_number="09987654321", username=None))

  assert db.driver.contact_number == "09987654321"
  assert db.account.username == "custom.driver"


def test_explicit_username_is_used_and_normalized_lowercase():
  db = FakeSession(username="custom.driver")

  _resubmit(db, _payload(username="  New.Name_1  "))

  assert db.account.username == "new.name_1"


def test_all_digit_username_is_compared_with_new_phone():
  valid = FakeSession()
  _resubmit(valid, _payload(contact_number="09987654321", username="09987654321"))
  assert valid.account.username == "09987654321"

  invalid = FakeSession()
  with pytest.raises(HTTPException) as caught:
    _resubmit(invalid, _payload(contact_number="09987654321", username="09123456789"))
  assert caught.value.status_code == 422
  assert "must match your phone number" in caught.value.detail
  assert invalid.claim_statements == []

  current_phone_valid = FakeSession()
  _resubmit(current_phone_valid, _payload(username="09123456789"))
  assert current_phone_valid.account.username == "09123456789"

  current_phone_invalid = FakeSession()
  with pytest.raises(HTTPException) as current_phone_caught:
    _resubmit(current_phone_invalid, _payload(username="09987654321"))
  assert current_phone_caught.value.status_code == 422
  assert current_phone_invalid.claim_statements == []


@pytest.mark.parametrize(
  "values",
  [
    {"first_name": "   "},
    {"last_name": "  "},
    {"contact_number": "09123"},
    {"license_num": "   "},
    {"username": "bad name"},
    {"username": "bad-name"},
    {"first_name": None},
    {"contact_number": None},
    {"license_expiry": None},
  ],
)
def test_resubmit_reuses_registration_validation_for_invalid_values(values):
  with pytest.raises(ValidationError):
    _payload(**values)


def test_resubmit_rejects_expired_license_using_philippine_local_date():
  db = FakeSession()

  with pytest.raises(HTTPException) as caught:
    _resubmit(db, _payload(license_expiry=datetime(2000, 1, 1, tzinfo=timezone.utc)))

  assert caught.value.status_code == 422
  assert caught.value.detail == "Driver license has expired."
  assert db.claim_statements == []


def test_resubmit_allows_license_expiring_today_in_philippine_time():
  from zoneinfo import ZoneInfo

  ph = ZoneInfo("Asia/Manila")
  today = datetime.now(ph).replace(hour=0, minute=0, second=0, microsecond=0)
  db = FakeSession()

  _resubmit(db, _payload(license_expiry=today))

  assert db.driver.license_expiry == today


@pytest.mark.parametrize("application_status", ["pending", "approved"])
def test_only_rejected_applications_can_resubmit(application_status):
  db = FakeSession(status=application_status)
  old_driver = deepcopy(vars(db.driver))
  old_account = deepcopy(vars(db.account))

  with pytest.raises(HTTPException) as caught:
    _resubmit(db, _payload(first_name="Changed"))

  assert caught.value.status_code == 409
  assert caught.value.detail == RESUBMIT_NOT_REJECTED_MESSAGE
  assert vars(db.driver) == old_driver
  assert vars(db.account) == old_account
  assert db.added == []
  assert db.commit_count == 0


def test_conditional_claim_with_zero_returned_rows_is_409_and_writes_nothing():
  db = FakeSession(claim_returns_none=True)
  old_driver = deepcopy(vars(db.driver))
  old_account = deepcopy(vars(db.account))

  with pytest.raises(HTTPException) as caught:
    _resubmit(db)

  assert caught.value.status_code == 409
  assert caught.value.detail == RESUBMIT_CLAIM_FAILED_MESSAGE
  assert len(db.claim_statements) == 1
  assert vars(db.driver) == old_driver
  assert vars(db.account) == old_account
  assert db.added == []
  assert db.rollback_count == 1
  assert db.commit_count == 0


@pytest.mark.parametrize(
  ("model", "field", "value", "payload_values", "expected_detail"),
  [
    (User, "contact_number", "09987654321", {"contact_number": "09987654321"}, "contact_number is already registered."),
    (Account, "username", "09987654321", {"contact_number": "09987654321"}, "contact_number is already registered."),
    (Account, "username", "new.username", {"username": "New.Username"}, "username is already registered."),
    (User, "license_num", "NEW1234567890", {"license_num": "NEW1234567890"}, "license_num is already registered."),
    (User, "email", "new@example.com", {"email": "New@Example.com"}, "email is already registered."),
    (Account, "email", "new@example.com", {"email": "New@Example.com"}, "email is already registered."),
  ],
)
def test_duplicate_fields_return_registration_conflicts_and_exclude_current_rows(
  model, field, value, payload_values, expected_detail
):
  db = FakeSession()
  row_id = 99 if model is User else 98
  primary_key = "user_id" if model is User else "account_id"
  conflict_row = SimpleNamespace(**{primary_key: row_id})
  normalized_value = value.lower() if field in {"username", "email"} else value
  db.conflicts[(model, field, normalized_value)] = conflict_row

  with pytest.raises(HTTPException) as caught:
    _resubmit(db, _payload(**payload_values))

  assert caught.value.status_code == 409
  assert caught.value.detail == expected_detail
  assert db.claim_statements == []
  assert db.driver.application_status == "rejected"
  assert db.added == []
  assert db.commit_count == 0


def test_duplicate_recheck_excludes_all_of_this_applicants_rows():
  db = FakeSession(username="custom.driver")
  db.conflicts.update(
    {
      (Account, "username", "09123456789"): db.account,
      (Account, "username", "custom.driver"): db.account,
      (Account, "email", "old@example.com"): db.account,
      (User, "contact_number", "09123456789"): db.driver,
      (User, "license_num", "OLD1234567890"): db.driver,
      (User, "email", "old@example.com"): db.driver,
    }
  )

  response = _resubmit(db)

  _assert_pending_response(response)


def test_integrity_error_rolls_back_status_details_account_and_audit_and_returns_generic_409():
  db = FakeSession(fail_commit=True)
  old_driver = deepcopy(vars(db.driver))
  old_account = deepcopy(vars(db.account))

  with pytest.raises(HTTPException) as caught:
    _resubmit(
      db,
      _payload(
        first_name="Changed",
        contact_number="09987654321",
        email="new@example.com",
        username="new.driver",
      ),
    )

  assert caught.value.status_code == 409
  assert caught.value.detail == RESUBMIT_CONFLICT_MESSAGE
  assert vars(db.driver) == old_driver
  assert vars(db.account) == old_account
  assert db.added == []
  assert db.rollback_count == 1
  assert db.commit_count == 1


def test_integrity_error_recheck_maps_new_username_collision_to_username_409():
  db = FakeSession(fail_commit=True)
  db.conflicts_after_rollback = {
    (Account, "username", "new.driver"): SimpleNamespace(account_id=99)
  }

  with pytest.raises(HTTPException) as caught:
    _resubmit(db, _payload(username="New.Driver"))

  assert caught.value.status_code == 409
  assert caught.value.detail == "username is already registered."
  assert db.rollback_count == 1
  assert db.driver.application_status == "rejected"


def test_audit_uses_driver_account_and_contains_no_personal_text():
  db = FakeSession()

  _resubmit(db, _payload(first_name="Different", email="new@example.com", username="new.driver"))

  audit = next(row for row in db.added if isinstance(row, AuditLog))
  assert audit.actor_id == db.account.account_id
  assert audit.actor_type == "account"
  assert audit.action.value == "update"
  assert audit.target_table == "users"
  assert audit.target_id == db.driver.user_id
  assert audit.details == "Driver application resubmitted"
  assert audit.context == {"account_id": db.account.account_id, "user_id": db.driver.user_id}
  serialized_audit = f"{audit.details} {audit.context}"
  for personal_value in ("Different", "new@example.com", "new.driver", "09987654321", "NEW1234567890"):
    assert personal_value not in serialized_audit


def test_claim_statement_is_guarded_and_returns_user_id():
  statement = build_resubmit_claim_statement(33)
  sql = str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))

  assert "UPDATE users" in sql
  assert "application_status = 'rejected'" in sql
  assert "RETURNING users.user_id" in sql
  assert "submitted_at=now()" in sql.replace(" ", "")


def test_resubmit_route_requires_driver_role_without_approved_gate():
  from fastapi.routing import APIRoute

  route = next(
    route
    for route in users_router.router.routes
    if isinstance(route, APIRoute) and route.path == "/me/application/resubmit"
  )
  calls = [dependency.call for dependency in route.dependant.dependencies]
  role_dependency = next(call for call in calls if getattr(call, "_required_roles", None))

  assert role_dependency._required_roles == (AccountRole.DRIVER,)
  assert require_approved_driver not in calls
  assert require_approved_account not in calls
  admin = SimpleNamespace(role=AccountRole.ADMIN)
  with pytest.raises(HTTPException) as caught:
    role_dependency(admin)
  assert caught.value.status_code == 403

