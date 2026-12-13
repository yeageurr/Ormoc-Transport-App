from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.core.permissions import _resolve_current_account, require_role
from app.enums import AccountRole
from app.models.driver_availability_request import DriverAvailabilityRequest
from app.schemas.driver_availability_request import DriverAvailabilityRequestRespond
from app.services.driver_availability import (
  RESPONSE_ALREADY_ANSWERED_DETAIL,
  RESPONSE_EXPIRED_DETAIL,
  TRIP_IN_PROGRESS_DETAIL,
  _build_response_update,
  respond_to_driver_availability_request,
)


class FakeQuery:
  def __init__(self, rows, now):
    self.rows = list(rows)
    self.now = now

  def filter(self, *conditions):
    for condition in conditions:
      field = condition.left.key
      expected = condition.right
      if getattr(expected, "name", None) == "now":
        expected = self.now
      else:
        expected = expected.value
      self.rows = [
        row for row in self.rows
        if condition.operator(getattr(row, field), expected)
      ]
    return self

  def first(self):
    return self.rows[0] if self.rows else None


class FakeResult:
  def __init__(self, row):
    self.row = row

  def first(self):
    return self.row


class FakeSession:
  def __init__(self, *, request=None, updated=None, now=None):
    self.request = request
    self.updated = updated
    self.now = now or datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
    self.write_targets = []
    self.changed_rows = 0
    self.commits = 0

  def execute(self, statement):
    assert statement.is_update
    self.write_targets.append(statement.table.name)
    if self.updated is not None:
      self.changed_rows += 1
    return FakeResult(self.updated)

  def query(self, model):
    assert model is DriverAvailabilityRequest
    rows = [self.request] if self.request is not None else []
    return FakeQuery(rows, self.now)

  def commit(self):
    self.commits += 1


def _request(
  *,
  driver_id=31,
  status="pending",
  expires_at=None,
):
  now = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  return SimpleNamespace(
    request_id=12,
    driver_id=driver_id,
    status=status,
    responded_at=None,
    expires_at=expires_at or now + timedelta(minutes=10),
  )


def _updated(status):
  now = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  return SimpleNamespace(
    request_id=12,
    status=status,
    responded_at=now,
    expires_at=now + timedelta(minutes=10),
  )


def _respond(db, action="confirm", driver_id=31):
  return respond_to_driver_availability_request(
    db,
    request_id=12,
    driver_id=driver_id,
    action=action,
  )


def _assert_http_error(db, action, status_code, detail, driver_id=31):
  with pytest.raises(HTTPException) as error:
    _respond(db, action=action, driver_id=driver_id)
  assert error.value.status_code == status_code
  assert error.value.detail == detail
  assert db.changed_rows == 0
  assert db.commits == 0


@pytest.mark.parametrize(("action", "expected_status"), [("confirm", "confirmed"), ("decline", "declined")])
def test_driver_can_confirm_or_decline_and_get_response(action, expected_status):
  db = FakeSession(request=_request(), updated=_updated(expected_status))

  response = _respond(db, action=action)

  assert response.model_dump() == {
    "request_id": 12,
    "status": expected_status,
    "responded_at": datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc),
    "expires_at": datetime(2026, 12, 12, 8, 10, tzinfo=timezone.utc),
  }
  assert db.write_targets == ["driver_availability_requests"]
  assert db.changed_rows == 1
  assert db.commits == 1


def test_missing_request_returns_404_without_writing():
  _assert_http_error(FakeSession(), "confirm", 404, "Availability request not found.")


def test_another_drivers_request_returns_same_404_without_writing():
  db = FakeSession(request=_request(driver_id=44))

  _assert_http_error(db, "confirm", 404, "Availability request not found.")


def test_already_answered_request_returns_409_without_writing():
  db = FakeSession(request=_request(status="declined"))

  _assert_http_error(db, "confirm", 409, RESPONSE_ALREADY_ANSWERED_DETAIL)


def test_expired_request_returns_409_without_writing():
  now = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  db = FakeSession(
    request=_request(expires_at=now - timedelta(seconds=1)),
    now=now,
  )

  _assert_http_error(db, "decline", 409, RESPONSE_EXPIRED_DETAIL)


def test_confirm_with_trip_in_progress_returns_409_without_writing():
  db = FakeSession(request=_request())

  _assert_http_error(db, "confirm", 409, TRIP_IN_PROGRESS_DETAIL)


def test_decline_succeeds_even_when_driver_has_trip_in_progress():
  db = FakeSession(request=_request(), updated=_updated("declined"))

  response = _respond(db, action="decline")

  assert response.status == "declined"
  assert db.changed_rows == 1
  assert db.commits == 1


def test_invalid_action_is_rejected_by_literal_schema():
  with pytest.raises(ValidationError):
    DriverAvailabilityRequestRespond(action="ignore")


def test_driver_role_dependency_rejects_non_driver_and_unauthenticated_accounts():
  with pytest.raises(HTTPException) as non_driver_error:
    require_role(AccountRole.DRIVER)(SimpleNamespace(role=AccountRole.ADMIN))
  assert non_driver_error.value.status_code == 403

  with pytest.raises(HTTPException) as unauthenticated_error:
    _resolve_current_account(None, db=FakeSession())
  assert unauthenticated_error.value.status_code == 401


def test_response_update_is_guarded_and_confirm_alone_checks_for_trip():
  confirm = _build_response_update(12, 31, "confirm")
  decline = _build_response_update(12, 31, "decline")
  confirm_sql = " ".join(str(confirm.compile(dialect=postgresql.dialect())).lower().split())
  decline_sql = " ".join(str(decline.compile(dialect=postgresql.dialect())).lower().split())
  confirm_params = confirm.compile(dialect=postgresql.dialect()).params
  decline_params = decline.compile(dialect=postgresql.dialect()).params

  for sql, params in ((confirm_sql, confirm_params), (decline_sql, decline_params)):
    assert sql.startswith("update driver_availability_requests ")
    assert "driver_availability_requests.request_id =" in sql
    assert "driver_availability_requests.driver_id =" in sql
    assert "driver_availability_requests.status =" in sql
    assert "driver_availability_requests.expires_at > now()" in sql
    assert params["status_1"] == "pending"
    assert "responded_at=now()" in sql
  assert "not (exists" in confirm_sql
  assert "from trips" in confirm_sql
  assert "trips" not in decline_sql
