from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.core.permissions import _resolve_current_account, require_role
from app.enums import AccountRole
from app.models.driver_availability_request import DriverAvailabilityRequest
from app.models.user import User
from app.routers.driver_presence import _build_presence_upsert, driver_heartbeat


class FakeQuery:
  def __init__(self, model, results, now):
    self.model = model
    self.results = list(results)
    self.now = now

  def filter(self, *conditions):
    if self.model is not DriverAvailabilityRequest:
      return self

    for condition in conditions:
      field = condition.left.key
      expected = condition.right
      if getattr(expected, "name", None) == "now":
        expected = self.now
      else:
        expected = expected.value
      self.results = [
        row for row in self.results
        if condition.operator(getattr(row, field), expected)
      ]
    return self

  def first(self):
    return self.results[0] if self.results else None


class FakeSession:
  def __init__(self, profile=None, now_values=(), pending_requests=(), now=None):
    self.profile = profile
    self.now_values = iter(now_values)
    self.pending_requests = list(pending_requests)
    self.now = now or datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
    self.rows = {}
    self.touched_tables = []
    self.read_tables = []
    self.commit_count = 0

  def query(self, model):
    self.read_tables.append(model.__tablename__)
    if model is User:
      return FakeQuery(model, [self.profile] if self.profile is not None else [], self.now)
    if model is DriverAvailabilityRequest:
      return FakeQuery(model, self.pending_requests, self.now)
    raise AssertionError(f"Unexpected query against {model.__tablename__}")

  def execute(self, statement):
    assert statement.table.name == "driver_presence"
    driver_id = statement.compile(dialect=postgresql.dialect()).params["driver_id"]
    self.rows[driver_id] = next(self.now_values)
    self.touched_tables.append(statement.table.name)

  def commit(self):
    self.commit_count += 1


def test_driver_heartbeat_inserts_then_updates_and_returns_expected_shape():
  first_seen = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  second_seen = first_seen + timedelta(seconds=15)
  db = FakeSession(
    profile=SimpleNamespace(user_id=31),
    now_values=(first_seen, second_seen),
  )
  account = SimpleNamespace(account_id=17)

  first_response = driver_heartbeat(db=db, current_driver=account)
  assert first_response.model_dump() == {"active": True, "pending_request": None}
  assert db.rows == {31: first_seen}

  second_response = driver_heartbeat(db=db, current_driver=account)
  assert second_response.model_dump() == {"active": True, "pending_request": None}
  assert db.rows == {31: second_seen}
  assert db.touched_tables == ["driver_presence", "driver_presence"]
  assert db.commit_count == 2


def test_driver_heartbeat_returns_only_the_unexpired_pending_request():
  now = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  expires_at = now + timedelta(minutes=30)
  request = SimpleNamespace(
    request_id=12,
    driver_id=31,
    route_id=6,
    status="pending",
    expires_at=expires_at,
  )
  db = FakeSession(
    profile=SimpleNamespace(user_id=31),
    now_values=(now,),
    pending_requests=(request,),
    now=now,
  )

  response = driver_heartbeat(db=db, current_driver=SimpleNamespace(account_id=17))

  assert response.model_dump() == {
    "active": True,
    "pending_request": {
      "request_id": 12,
      "route_id": 6,
      "expires_at": expires_at,
    },
  }
  assert request.status == "pending"
  assert db.read_tables == ["users", "driver_availability_requests"]
  assert db.touched_tables == ["driver_presence"]
  assert db.commit_count == 1


def test_driver_heartbeat_ignores_expired_pending_request():
  now = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  request = SimpleNamespace(
    request_id=12,
    driver_id=31,
    route_id=6,
    status="pending",
    expires_at=now - timedelta(seconds=1),
  )
  db = FakeSession(
    profile=SimpleNamespace(user_id=31),
    now_values=(now,),
    pending_requests=(request,),
    now=now,
  )

  response = driver_heartbeat(db=db, current_driver=SimpleNamespace(account_id=17))

  assert response.pending_request is None
  assert request.status == "pending"
  assert db.touched_tables == ["driver_presence"]


@pytest.mark.parametrize("request_status", ["confirmed", "declined", "expired"])
def test_driver_heartbeat_ignores_non_pending_requests(request_status):
  now = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  request = SimpleNamespace(
    request_id=12,
    driver_id=31,
    route_id=6,
    status=request_status,
    expires_at=now + timedelta(minutes=30),
  )
  db = FakeSession(
    profile=SimpleNamespace(user_id=31),
    now_values=(now,),
    pending_requests=(request,),
    now=now,
  )

  response = driver_heartbeat(db=db, current_driver=SimpleNamespace(account_id=17))

  assert response.pending_request is None
  assert db.touched_tables == ["driver_presence"]


def test_driver_heartbeat_does_not_return_another_drivers_request():
  now = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  request = SimpleNamespace(
    request_id=99,
    driver_id=44,
    route_id=6,
    status="pending",
    expires_at=now + timedelta(minutes=30),
  )
  db = FakeSession(
    profile=SimpleNamespace(user_id=31),
    now_values=(now,),
    pending_requests=(request,),
    now=now,
  )

  response = driver_heartbeat(db=db, current_driver=SimpleNamespace(account_id=17))

  assert response.pending_request is None


def test_driver_heartbeat_response_has_exact_top_level_json_keys():
  now = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
  db = FakeSession(profile=SimpleNamespace(user_id=31), now_values=(now,))

  response_json = driver_heartbeat(
    db=db,
    current_driver=SimpleNamespace(account_id=17),
  ).model_dump()

  assert list(response_json.keys()) == ["active", "pending_request"]


def test_driver_heartbeat_upsert_compiles_to_single_table_postgresql_conflict_update():
  statement = _build_presence_upsert(31)
  sql = " ".join(str(statement.compile(dialect=postgresql.dialect())).lower().split())

  assert statement.table.name == "driver_presence"
  assert sql.startswith("insert into driver_presence ")
  assert "on conflict (driver_id) do update set last_seen_at = now()" in sql
  assert sql.count("now()") == 2
  assert "gps_logs" not in sql
  assert "driver_locations" not in sql
  assert "trips" not in sql
  assert "eta_predictions" not in sql
  assert "notifications" not in sql


def test_driver_heartbeat_rejects_non_driver_role():
  with pytest.raises(HTTPException) as error:
    require_role(AccountRole.DRIVER)(SimpleNamespace(role=AccountRole.ADMIN))

  assert error.value.status_code == 403


def test_driver_heartbeat_rejects_unauthenticated_account():
  with pytest.raises(HTTPException) as error:
    _resolve_current_account(None, db=FakeSession())

  assert error.value.status_code == 401


def test_driver_heartbeat_rejects_driver_account_without_user_profile():
  db = FakeSession(profile=None)

  with pytest.raises(HTTPException) as error:
    driver_heartbeat(db=db, current_driver=SimpleNamespace(account_id=17))

  assert error.value.status_code == 403
  assert db.touched_tables == []
  assert db.commit_count == 0
