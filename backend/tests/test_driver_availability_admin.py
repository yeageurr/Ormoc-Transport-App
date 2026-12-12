from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from app.core.permissions import _resolve_current_account, require_role
from app.enums import AccountRole, AccountStatus
from app.models.driver_availability_request import DriverAvailabilityRequest
from app.models.driver_presence import DriverPresence
from app.models.trip import Trip
from app.models.user import User
from app.schemas.driver_availability_request import DriverAvailabilityRequestCreate
from app.services.driver_availability import (
  ALREADY_ASKED_DETAIL,
  AVAILABILITY_REQUEST_EXPIRY_MINUTES,
  DRIVER_ACCOUNT_INACTIVE_DETAIL,
  DRIVER_ACTIVE_WINDOW_MINUTES,
  DRIVER_NOT_ACTIVE_DETAIL,
  DRIVER_NOT_FOUND_DETAIL,
  NO_PREVIOUS_TRIP_DETAIL,
  PENDING_REQUEST_UNIQUE_INDEX,
  REQUEST_RACE_DETAIL,
  TRIP_IN_PROGRESS_DETAIL,
  _create_pending_request_statement,
  _expire_stale_pending_statement,
  ask_driver_availability,
)


class FakeQuery:
  def __init__(self, rows):
    self.rows = list(rows)

  def filter(self, *_conditions):
    return self

  def order_by(self, *_expressions):
    return self

  def options(self, *_options):
    return self

  def first(self):
    return self.rows.pop(0) if self.rows else None


class FakeSession:
  def __init__(
    self,
    *,
    driver=None,
    presence=None,
    trips=(),
    pending_request=None,
    presence_is_recent=True,
    expire_rowcount=0,
    insert_result=None,
    insert_error=None,
  ):
    self.rows = {
      User: [driver] if driver is not None else [],
      DriverPresence: [presence] if presence is not None else [],
      Trip: list(trips),
      DriverAvailabilityRequest: [pending_request] if pending_request is not None else [],
    }
    self.expire_rowcount = expire_rowcount
    self.presence_is_recent = presence_is_recent
    self.insert_result = insert_result
    self.insert_error = insert_error
    self.write_targets = []
    self.commits = 0
    self.rollbacks = 0
    self.query_counts = {}

  def query(self, model):
    if model is DriverPresence and not self.presence_is_recent:
      return FakeQuery([])
    if model is Trip:
      query_index = self.query_counts.get(model, 0)
      self.query_counts[model] = query_index + 1
      rows = self.rows.get(model, [])
      return FakeQuery([rows[query_index]] if query_index < len(rows) else [])
    return FakeQuery(self.rows.get(model, []))

  def execute(self, statement):
    self.write_targets.append(statement.table.name)
    if statement.is_update:
      return SimpleNamespace(rowcount=self.expire_rowcount)
    if self.insert_error is not None:
      raise self.insert_error
    return SimpleNamespace(one=lambda: self.insert_result)

  def commit(self):
    self.commits += 1

  def rollback(self):
    self.rollbacks += 1


def _driver(status=AccountStatus.ACTIVE, role=AccountRole.DRIVER):
  return SimpleNamespace(
    user_id=31,
    account=SimpleNamespace(status=status, role=role),
  )


def _ready_session(**kwargs):
  defaults = {
    "driver": _driver(),
    "presence": SimpleNamespace(driver_id=31),
    # The first Trip query checks for an unfinished trip; the second gets the latest trip.
    "trips": [None, SimpleNamespace(trip_id=81, route_id=6)],
    "insert_result": SimpleNamespace(
      request_id=4,
      driver_id=31,
      route_id=6,
      status="pending",
      expires_at=datetime(2026, 12, 12, 12, 30, tzinfo=timezone.utc),
    ),
  }
  defaults.update(kwargs)
  return FakeSession(**defaults)


def _ask(db):
  return ask_driver_availability(db, driver_id=31, admin_account_id=17)


def _assert_conflict(db, expected_detail):
  with pytest.raises(HTTPException) as error:
    _ask(db)
  assert error.value.status_code == 409
  assert error.value.detail == expected_detail
  return error.value.detail


def test_ask_driver_success_creates_request_with_expected_response():
  db = _ready_session()

  response = _ask(db)

  assert response.model_dump() == {
    "request_id": 4,
    "driver_id": 31,
    "route_id": 6,
    "status": "pending",
    "expires_at": datetime(2026, 12, 12, 12, 30, tzinfo=timezone.utc),
  }
  assert db.write_targets == ["driver_availability_requests", "driver_availability_requests"]
  assert db.commits == 1
  assert db.rollbacks == 0


def test_ask_driver_returns_404_when_driver_does_not_exist():
  db = FakeSession()

  with pytest.raises(HTTPException) as error:
    _ask(db)

  assert error.value.status_code == 404
  assert error.value.detail == DRIVER_NOT_FOUND_DETAIL
  assert db.write_targets == []


@pytest.mark.parametrize(
  ("presence", "presence_is_recent"),
  [(None, True), (SimpleNamespace(driver_id=31, last_seen_at="stale"), False)],
  ids=["missing", "stale"],
)
def test_ask_driver_returns_409_without_recent_presence(presence, presence_is_recent):
  db = _ready_session(presence=presence, presence_is_recent=presence_is_recent)

  _assert_conflict(db, DRIVER_NOT_ACTIVE_DETAIL)


@pytest.mark.parametrize("account_status", [AccountStatus.SUSPENDED, AccountStatus.DISABLED])
def test_ask_driver_rejects_suspended_or_disabled_account(account_status):
  db = _ready_session(driver=_driver(status=account_status))

  _assert_conflict(db, DRIVER_ACCOUNT_INACTIVE_DETAIL)


def test_ask_driver_returns_409_when_trip_is_in_progress():
  in_progress = SimpleNamespace(trip_id=90, is_complete=False)
  db = _ready_session(trips=[in_progress])

  _assert_conflict(db, TRIP_IN_PROGRESS_DETAIL)


def test_ask_driver_returns_409_when_driver_has_no_trips():
  db = _ready_session(trips=[None, None])

  _assert_conflict(db, NO_PREVIOUS_TRIP_DETAIL)


def test_ask_driver_expires_stale_request_then_creates_new_request():
  db = _ready_session(expire_rowcount=1)

  response = _ask(db)

  assert response.request_id == 4
  assert db.write_targets == ["driver_availability_requests", "driver_availability_requests"]
  assert db.commits == 1


def test_ask_driver_returns_409_for_existing_unexpired_request():
  db = _ready_session(
    pending_request=SimpleNamespace(request_id=9, status="pending"),
    expire_rowcount=1,
  )

  _assert_conflict(db, ALREADY_ASKED_DETAIL)

  assert db.write_targets == ["driver_availability_requests"]
  assert db.commits == 1


def test_ask_driver_returns_409_when_pending_unique_index_race_occurs():
  original = SimpleNamespace(diag=SimpleNamespace(constraint_name=PENDING_REQUEST_UNIQUE_INDEX))
  db = _ready_session(insert_error=IntegrityError("insert", {}, original))

  _assert_conflict(db, REQUEST_RACE_DETAIL)

  assert db.write_targets == ["driver_availability_requests", "driver_availability_requests"]
  assert db.commits == 0
  assert db.rollbacks == 1


def test_conflict_details_are_distinct_for_each_conflict_condition():
  scenarios = [
    (_ready_session(presence=None), DRIVER_NOT_ACTIVE_DETAIL),
    (
      _ready_session(trips=[SimpleNamespace(is_complete=False)]),
      TRIP_IN_PROGRESS_DETAIL,
    ),
    (_ready_session(trips=[None, None]), NO_PREVIOUS_TRIP_DETAIL),
    (
      _ready_session(pending_request=SimpleNamespace(status="pending")),
      ALREADY_ASKED_DETAIL,
    ),
    (
      _ready_session(
        insert_error=IntegrityError(
          "insert", {}, SimpleNamespace(diag=SimpleNamespace(constraint_name=PENDING_REQUEST_UNIQUE_INDEX))
        )
      ),
      REQUEST_RACE_DETAIL,
    ),
    (
      _ready_session(driver=_driver(status=AccountStatus.SUSPENDED)),
      DRIVER_ACCOUNT_INACTIVE_DETAIL,
    ),
  ]

  details = [_assert_conflict(db, expected) for db, expected in scenarios]

  assert len(details) == len(set(details))


def test_ask_driver_rejects_non_admin_role():
  with pytest.raises(HTTPException) as error:
    require_role(AccountRole.ADMIN)(SimpleNamespace(role=AccountRole.DRIVER))

  assert error.value.status_code == 403


def test_ask_driver_rejects_unauthenticated_request():
  with pytest.raises(HTTPException) as error:
    _resolve_current_account(None, db=FakeSession())

  assert error.value.status_code == 401


def test_request_statements_use_database_clock_and_only_write_request_table():
  expire_statement = _expire_stale_pending_statement(31)
  insert_statement = _create_pending_request_statement(31, 6, 17)
  expire_sql = " ".join(str(expire_statement.compile(dialect=postgresql.dialect())).lower().split())
  insert_sql = " ".join(str(insert_statement.compile(dialect=postgresql.dialect())).lower().split())

  assert expire_statement.table.name == "driver_availability_requests"
  assert expire_sql.startswith("update driver_availability_requests ")
  assert "expires_at <= now()" in expire_sql
  assert "set status=%(status)s" in expire_sql
  assert expire_statement.compile(dialect=postgresql.dialect()).params["status"] == "expired"
  assert insert_statement.table.name == "driver_availability_requests"
  assert insert_sql.startswith("insert into driver_availability_requests ")
  assert "now() + interval '30 minutes'" in insert_sql
  assert "users" not in expire_sql + insert_sql
  assert "driver_presence" not in expire_sql + insert_sql
  assert "trips" not in expire_sql + insert_sql
  assert DRIVER_ACTIVE_WINDOW_MINUTES == 2
  assert AVAILABILITY_REQUEST_EXPIRY_MINUTES == 30


def test_request_input_uses_internal_user_id():
  assert DriverAvailabilityRequestCreate(driver_id=31).driver_id == 31
