from datetime import datetime, timezone
from inspect import signature
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.enums import AccountRole
from app.routers.driver_availability_admin import get_availability_overview
from app.schemas.driver_availability_request import (
  AdminAvailabilityOverview,
  RouteAvailabilityResponse,
)
from app.services.driver_availability import (
  AVAILABILITY_OVERVIEW_REQUEST_WINDOW_HOURS,
  DRIVER_ACTIVE_WINDOW_MINUTES,
  _assemble_driver_availability_overview,
  _build_active_availability_drivers_statement,
  _build_in_progress_driver_ids_statement,
  _build_latest_availability_requests_statement,
  _build_latest_trip_routes_statement,
  get_driver_availability_overview,
)


def _driver(user_id=31, *, route_id=6, request_status=None, on_trip=False):
  return {
    "user_id": user_id,
    "driver_code": f"D{user_id}",
    "first_name": "Test",
    "last_name": f"Driver {user_id}",
    "last_seen_at": datetime(2026, 12, 13, 8, 0, tzinfo=timezone.utc),
  }


def _assemble(*, active_drivers=(), in_progress=(), routes_by_driver=None, requests=None):
  return _assemble_driver_availability_overview(
    list(active_drivers),
    set(in_progress),
    routes_by_driver or {},
    requests or {},
    [RouteAvailabilityResponse(route_id=6, available_count=2)],
  )


def test_assembly_blocks_driver_without_previous_trip():
  overview = _assemble(active_drivers=[_driver(route_id=None)], routes_by_driver={})
  driver = overview.drivers[0]

  assert driver.route_id is None
  assert driver.can_ask is False
  assert driver.ask_blocked_reason == "no_previous_trip"


def test_assembly_blocks_driver_on_trip():
  overview = _assemble(active_drivers=[_driver()], in_progress={31})
  driver = overview.drivers[0]

  assert driver.on_trip is True
  assert driver.can_ask is False
  assert driver.ask_blocked_reason == "trip_in_progress"


def test_assembly_blocks_driver_with_pending_request():
  overview = _assemble(
    active_drivers=[_driver()],
    routes_by_driver={31: 6},
    requests={31: {"request_status": "pending", "request_expires_at": datetime(2026, 12, 13, 8, 30, tzinfo=timezone.utc)}},
  )
  driver = overview.drivers[0]

  assert driver.can_ask is False
  assert driver.ask_blocked_reason == "request_pending"


@pytest.mark.parametrize("request_status", [None, "confirmed", "declined", "expired"])
def test_assembly_allows_ask_for_nonpending_or_missing_request(request_status):
  requests = {} if request_status is None else {
    31: {"request_status": request_status, "request_expires_at": datetime(2026, 12, 13, 8, 30, tzinfo=timezone.utc)}
  }
  overview = _assemble(active_drivers=[_driver()], routes_by_driver={31: 6}, requests=requests)

  assert overview.drivers[0].can_ask is True
  assert overview.drivers[0].ask_blocked_reason is None


def test_assembly_uses_block_reason_priority_trip_then_route_then_request():
  driver = _driver()
  pending = {31: {"request_status": "pending", "request_expires_at": None}}

  on_trip = _assemble(active_drivers=[driver], in_progress={31}, requests=pending).drivers[0]
  no_route = _assemble(active_drivers=[driver], requests=pending).drivers[0]
  pending_request = _assemble(active_drivers=[driver], routes_by_driver={31: 6}, requests=pending).drivers[0]

  assert on_trip.ask_blocked_reason == "trip_in_progress"
  assert no_route.ask_blocked_reason == "no_previous_trip"
  assert pending_request.ask_blocked_reason == "request_pending"


def test_expiration_is_computed_in_latest_request_sql_using_database_clock():
  statement = _build_latest_availability_requests_statement([31])
  compiled = statement.compile(dialect=postgresql.dialect())
  sql = " ".join(str(compiled).lower().split())

  assert "case when (driver_availability_requests.status in" in sql
  assert "driver_availability_requests.expires_at <= now()" in sql
  assert "then" in sql
  assert "expired" in compiled.params.values()
  assert ["pending", "confirmed"] in compiled.params.values()
  assert "interval '24 hours'" in sql
  assert AVAILABILITY_OVERVIEW_REQUEST_WINDOW_HOURS == 24


def test_active_driver_query_uses_role_status_and_heartbeat_window():
  statement = _build_active_availability_drivers_statement()
  compiled = statement.compile(dialect=postgresql.dialect())
  sql = " ".join(str(compiled).lower().split())

  assert "join accounts" in sql
  assert "join driver_presence" in sql
  assert "accounts.role =" in sql
  assert "accounts.status =" in sql
  assert f"interval '{DRIVER_ACTIVE_WINDOW_MINUTES} minutes'" in sql
  assert "driver_presence.last_seen_at >= now() -" in sql
  assert "order by users.user_id" in sql
  assert AccountRole.DRIVER.value in compiled.params.values()
  assert "active" in compiled.params.values()


def test_latest_trip_and_request_queries_use_distinct_on_and_required_ordering():
  trip_compiled = _build_latest_trip_routes_statement([31]).compile(dialect=postgresql.dialect())
  request_compiled = _build_latest_availability_requests_statement([31]).compile(dialect=postgresql.dialect())
  trip_sql = " ".join(str(trip_compiled).lower().split())
  request_sql = " ".join(str(request_compiled).lower().split())

  assert "distinct on (trips.driver_id)" in trip_sql
  assert "order by trips.driver_id, trips.time_departed desc, trips.trip_id desc" in trip_sql
  assert "distinct on (driver_availability_requests.driver_id)" in request_sql
  assert "order by driver_availability_requests.driver_id, driver_availability_requests.created_at desc, driver_availability_requests.request_id desc" in request_sql


def test_endpoint_is_admin_only_and_response_has_only_contract_fields():
  parameters = signature(get_availability_overview).parameters
  assert list(parameters) == ["db", "admin"]
  admin_dependency = parameters["admin"].default.dependency
  with pytest.raises(HTTPException) as error:
    admin_dependency(SimpleNamespace(role=AccountRole.DRIVER))
  assert error.value.status_code == 403
  assert admin_dependency(SimpleNamespace(role=AccountRole.ADMIN)).role == AccountRole.ADMIN

  overview = _assemble(
    active_drivers=[_driver()],
    routes_by_driver={31: 6},
  )
  dumped = overview.model_dump()
  assert set(dumped) == {"drivers", "routes"}
  assert set(dumped["drivers"][0]) == {
    "user_id", "driver_code", "name", "route_id", "last_seen_at", "on_trip",
    "request_status", "request_expires_at", "can_ask", "ask_blocked_reason",
  }
  assert dumped["drivers"][0]["name"] == "Test Driver 31"
  assert dumped["routes"] == [{"route_id": 6, "available_count": 2}]
  assert not {"email", "phone", "license", "vehicle_id"} & set(dumped["drivers"][0])


class FakeResult:
  def __init__(self, rows):
    self.rows = rows

  def all(self):
    return self.rows


class FakeSession:
  def __init__(self, result_batches):
    self.result_batches = iter(result_batches)
    self.statements = []
    self.commit_count = 0

  def execute(self, statement):
    self.statements.append(statement)
    return FakeResult(next(self.result_batches))

  def commit(self):
    self.commit_count += 1


def test_service_uses_fixed_selects_and_never_writes_or_commits():
  active = SimpleNamespace(
    user_id=31,
    driver_id="D31",
    first_name="Test",
    last_name="Driver",
    last_seen_at=datetime(2026, 12, 13, 8, 0, tzinfo=timezone.utc),
  )
  db = FakeSession([
    [active],
    [SimpleNamespace(driver_id=31)],
    [SimpleNamespace(driver_id=31, route_id=6)],
    [SimpleNamespace(driver_id=31, request_status="pending", expires_at=datetime(2026, 12, 13, 8, 30, tzinfo=timezone.utc))],
    [(6, 2)],
  ])

  overview = get_driver_availability_overview(db)

  assert isinstance(overview, AdminAvailabilityOverview)
  assert len(db.statements) == 5
  assert all(statement.is_select for statement in db.statements)
  assert db.commit_count == 0
  assert overview.drivers[0].ask_blocked_reason == "trip_in_progress"
  assert overview.routes[0].available_count == 2
