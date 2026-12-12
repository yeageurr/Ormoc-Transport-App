from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.core.permissions import _resolve_current_account, require_role
from app.enums import AccountRole
from app.models.user import User
from app.routers.driver_presence import _build_presence_upsert, driver_heartbeat


class FakeQuery:
  def __init__(self, result):
    self.result = result

  def filter(self, *_conditions):
    return self

  def first(self):
    return self.result


class FakeSession:
  def __init__(self, profile=None, now_values=()):
    self.profile = profile
    self.now_values = iter(now_values)
    self.rows = {}
    self.touched_tables = []
    self.commit_count = 0

  def query(self, model):
    assert model is User
    return FakeQuery(self.profile)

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
