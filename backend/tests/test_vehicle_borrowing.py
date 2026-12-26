import asyncio
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from sqlalchemy import Update
from sqlalchemy.dialects import postgresql

from app.core.exceptions import register_exception_handlers
from app.core.permissions import get_current_account
from app.database import get_db
from app.enums import AccountRole, AccountStatus, AuditAction, VehicleCondition
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.models.vehicle_borrow_request import VehicleBorrowRequest
from app.routers.borrowing import router as borrowing_router
from app.schemas.vehicle_borrowing import VehicleListingRequest
from app.services.vehicle_borrowing import (
  VEHICLE_HAS_INCOMPLETE_TRIP,
  VEHICLE_IS_LENT_OUT,
  VEHICLE_NOT_FOUND,
  VEHICLE_NOT_VERIFIED,
  _build_cancel_pending_requests_statement,
  _build_vehicle_pool_statements,
  list_owned_vehicle,
  unlist_owned_vehicle,
)


ACCOUNT = SimpleNamespace(account_id=700, role=AccountRole.DRIVER, status=AccountStatus.ACTIVE)
OWNER = SimpleNamespace(user_id=70, application_status="approved")


def _vehicle(
  *,
  vehicle_id=71,
  verification_status="verified",
  listed=False,
  pickup_location="Central terminal",
):
  return SimpleNamespace(
    vehicle_id=vehicle_id,
    owner_id=OWNER.user_id,
    verification_status=verification_status,
    is_listed_for_borrow=listed,
    pickup_location=pickup_location,
  )


def _borrow_request_row(request_id, vehicle_id=71, status_value="pending", borrower_id=None):
  return SimpleNamespace(
    request_id=request_id,
    vehicle_id=vehicle_id,
    status=status_value,
    borrower_id=borrower_id if borrower_id is not None else request_id + 100,
  )


class FakeQuery:
  def __init__(self, db, target):
    self.db = db
    self.target = target
    self.conditions = []

  def filter(self, *conditions):
    self.conditions.extend(conditions)
    return self

  def with_for_update(self):
    self.db.vehicle_lock_requested = True
    return self

  def populate_existing(self):
    self.db.populate_existing_requested = True
    return self

  def first(self):
    if self.target is User:
      return self.db.user
    if self.target is Vehicle:
      return next(
        (row for row in self.db.vehicles if row.owner_id == OWNER.user_id),
        None,
      )
    if self.target is VehicleBorrowerAssignment:
      return self.db.assignment
    if self.target is Trip.trip_id:
      return self.db.incomplete_trip
    raise AssertionError(f"Unexpected fake query target: {self.target}")


class FakeRows:
  def __init__(self, values):
    self.values = values

  def all(self):
    return self.values


class FakeExecuteResult:
  def __init__(self, values=None, scalar=None):
    self.values = values or []
    self.scalar = scalar

  def scalars(self):
    return FakeRows(self.values)

  def scalar_one(self):
    return self.scalar

  def mappings(self):
    return FakeRows(self.values)


class FakeDB:
  def __init__(self, vehicles=None, requests=None, *, assignment=None, incomplete_trip=None, pool_rows=None):
    self.vehicles = list(vehicles or [])
    self.requests = list(requests or [])
    self.assignment = assignment
    self.incomplete_trip = incomplete_trip
    self.user = OWNER
    self.pool_rows = list(pool_rows or [])
    self.audit_rows = []
    self.commit_count = 0
    self.rollback_count = 0
    self.vehicle_lock_requested = False
    self.populate_existing_requested = False
    self.fail_add = False
    self.fail_commit = False
    self._initial_vehicle_values = [
      (vehicle, vehicle.is_listed_for_borrow, vehicle.pickup_location)
      for vehicle in self.vehicles
    ]
    self._initial_request_statuses = [(request, request.status) for request in self.requests]

  def query(self, target):
    return FakeQuery(self, target)

  def execute(self, statement):
    if not isinstance(statement, Update):
      if "eligible_pool_vehicles" in str(statement):
        if statement._limit_clause is None:
          return FakeExecuteResult(scalar=len(self.pool_rows))
        offset = getattr(statement._offset_clause, "value", 0)
        limit = statement._limit_clause.value
        return FakeExecuteResult(values=self.pool_rows[offset:offset + limit])
      raise AssertionError(f"Unexpected fake statement: {statement}")
    assert isinstance(statement, Update)
    assert statement.table.name == VehicleBorrowRequest.__tablename__
    cancelled = []
    for request in self.requests:
      if request.status == "pending" and request.vehicle_id == 71:
        request.status = "cancelled"
        cancelled.append({"request_id": request.request_id, "borrower_id": request.borrower_id})
    return FakeExecuteResult(values=cancelled)

  def add(self, row):
    if self.fail_add:
      raise RuntimeError("forced audit insert failure")
    assert isinstance(row, AuditLog)
    self.audit_rows.append(row)

  def commit(self):
    self.commit_count += 1
    if self.fail_commit:
      raise RuntimeError("forced commit failure")

  def rollback(self):
    self.rollback_count += 1
    for vehicle, listed, pickup in self._initial_vehicle_values:
      vehicle.is_listed_for_borrow = listed
      vehicle.pickup_location = pickup
    for request, old_status in self._initial_request_statuses:
      request.status = old_status
    self.audit_rows.clear()


def test_put_listing_sets_trimmed_location_and_writes_one_numeric_id_audit():
  vehicle = _vehicle()
  db = FakeDB([vehicle])

  result = list_owned_vehicle(db, ACCOUNT, pickup_location="  Ormoc terminal  ")

  assert db.vehicle_lock_requested
  assert db.populate_existing_requested
  assert result.model_dump() == {
    "vehicle_id": 71,
    "is_listed_for_borrow": True,
    "pickup_location": "Ormoc terminal",
    "cancelled_request_count": 0,
  }
  audit = db.audit_rows[0]
  assert len(db.audit_rows) == 1 and db.commit_count == 1
  assert audit.action == AuditAction.UPDATE
  assert audit.details == "Vehicle listed for borrowing"
  assert audit.context == {"account_id": ACCOUNT.account_id, "vehicle_id": 71}


@pytest.mark.parametrize(
  ("db", "expected_status", "expected_message"),
  [
    (FakeDB([]), 404, VEHICLE_NOT_FOUND),
    (FakeDB([_vehicle(verification_status="pending")]), 409, VEHICLE_NOT_VERIFIED),
    (FakeDB([_vehicle()], assignment=SimpleNamespace(vehicle_id=71)), 409, VEHICLE_IS_LENT_OUT),
    (FakeDB([_vehicle()], incomplete_trip=SimpleNamespace(trip_id=800)), 409, VEHICLE_HAS_INCOMPLETE_TRIP),
  ],
)
def test_put_listing_rejects_missing_unverified_lent_or_incomplete_vehicle(
  db, expected_status, expected_message
):
  with pytest.raises(HTTPException) as error:
    list_owned_vehicle(db, ACCOUNT, pickup_location="Pickup")
  assert error.value.status_code == expected_status
  assert error.value.detail == expected_message
  assert db.commit_count == 0 and not db.audit_rows


def test_put_listing_is_repeatable_and_updates_pickup_location():
  vehicle = _vehicle(listed=True)
  db = FakeDB([vehicle])

  first = list_owned_vehicle(db, ACCOUNT, pickup_location="New place")
  second = list_owned_vehicle(db, ACCOUNT, pickup_location="New place")

  assert first.model_dump() == second.model_dump()
  assert second.is_listed_for_borrow is True
  assert vehicle.pickup_location == "New place"
  assert db.commit_count == 2 and len(db.audit_rows) == 2


def test_pickup_location_rejects_blank_whitespace_and_over_120_characters():
  db = FakeDB([_vehicle()])
  for value in ("", "   ", "P" * 121):
    with pytest.raises((ValueError, RequestValidationError)):
      list_owned_vehicle(db, ACCOUNT, pickup_location=value)

  for value in ("", "   ", "P" * 121):
    with pytest.raises(ValueError):
      VehicleListingRequest(pickup_location=value)


def test_delete_lent_vehicle_conflicts_even_when_already_unlisted():
  vehicle = _vehicle(listed=False)
  db = FakeDB([vehicle], assignment=SimpleNamespace(vehicle_id=71))

  with pytest.raises(HTTPException) as error:
    unlist_owned_vehicle(db, ACCOUNT)

  assert error.value.status_code == 409
  assert error.value.detail == VEHICLE_IS_LENT_OUT
  assert db.commit_count == 0 and not db.audit_rows


def test_delete_unlisted_vehicle_is_idempotent_after_assignment_check():
  vehicle = _vehicle(listed=False, pickup_location="Stored pickup")
  db = FakeDB([vehicle])
  events = []

  result = unlist_owned_vehicle(db, ACCOUNT, notification_events=events)

  assert result.model_dump() == {
    "vehicle_id": 71,
    "is_listed_for_borrow": False,
    "pickup_location": "Stored pickup",
    "cancelled_request_count": 0,
  }
  assert db.commit_count == 0 and db.rollback_count == 0 and not db.audit_rows
  assert events == []


def test_delete_missing_owned_vehicle_returns_404():
  with pytest.raises(HTTPException) as error:
    unlist_owned_vehicle(FakeDB([]), ACCOUNT)
  assert error.value.status_code == 404
  assert error.value.detail == VEHICLE_NOT_FOUND


def test_delete_listing_cancels_pending_requests_and_writes_each_audit():
  vehicle = _vehicle(listed=True)
  requests = [
    _borrow_request_row(1),
    _borrow_request_row(2),
    _borrow_request_row(3, status_value="approved"),
  ]
  db = FakeDB([vehicle], requests)
  events = []

  result = unlist_owned_vehicle(db, ACCOUNT, notification_events=events)

  assert result.cancelled_request_count == 2
  assert vehicle.is_listed_for_borrow is False
  assert vehicle.pickup_location == "Central terminal"
  assert [request.status for request in requests] == ["cancelled", "cancelled", "approved"]
  assert db.commit_count == 1 and len(db.audit_rows) == 3
  assert db.audit_rows[0].details == "Vehicle unlisted from borrowing"
  assert [row.details for row in db.audit_rows[1:]] == [
    "Borrow request cancelled",
    "Borrow request cancelled",
  ]
  assert [row.context["request_id"] for row in db.audit_rows[1:]] == [1, 2]
  assert events == [
    {
      "recipient_user_id": 101,
      "recipient_vehicle_id": None,
      "request_id": 1,
      "message": "Your vehicle borrow request was cancelled because the vehicle was unlisted.",
    },
    {
      "recipient_user_id": 102,
      "recipient_vehicle_id": None,
      "request_id": 2,
      "message": "Your vehicle borrow request was cancelled because the vehicle was unlisted.",
    },
  ]


@pytest.mark.parametrize("fail_on", ["add", "commit"])
def test_listing_audit_failure_rolls_back_vehicle_and_audit(fail_on):
  vehicle = _vehicle()
  db = FakeDB([vehicle])
  db.fail_add = fail_on == "add"
  db.fail_commit = fail_on == "commit"

  with pytest.raises(RuntimeError):
    list_owned_vehicle(db, ACCOUNT, pickup_location="New place")

  assert vehicle.is_listed_for_borrow is False
  assert vehicle.pickup_location == "Central terminal"
  assert db.rollback_count == 1 and not db.audit_rows


def test_unlisting_audit_failure_rolls_back_vehicle_request_and_audits():
  vehicle = _vehicle(listed=True)
  request = _borrow_request_row(1)
  db = FakeDB([vehicle], [request])
  db.fail_add = True
  events = []

  with pytest.raises(RuntimeError):
    unlist_owned_vehicle(db, ACCOUNT, notification_events=events)

  assert vehicle.is_listed_for_borrow is True
  assert request.status == "pending"
  assert db.rollback_count == 1 and not db.audit_rows
  assert events == []


def _request_client(rows, pool_rows=None):
  driver = SimpleNamespace(
    account_id=ACCOUNT.account_id,
    role=AccountRole.DRIVER,
    status=AccountStatus.ACTIVE,
  )
  db = FakeDB(rows, pool_rows=pool_rows)
  app = FastAPI()
  app.include_router(borrowing_router, prefix="/borrowing")
  register_exception_handlers(app)
  app.dependency_overrides[get_db] = lambda: db
  app.dependency_overrides[get_current_account] = lambda: driver
  return app, db


def _request(app, method, path, **kwargs):
  async def send():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test.local") as client:
      return await client.request(method, path, **kwargs)

  import fastapi.dependencies.utils
  import fastapi.routing
  import starlette.concurrency

  modules = (fastapi.dependencies.utils, fastapi.routing, starlette.concurrency)
  originals = [(module, module.run_in_threadpool) for module in modules]
  async def run_sync_inline(function, *args, **call_kwargs):
    return function(*args, **call_kwargs)

  try:
    for module in modules:
      module.run_in_threadpool = run_sync_inline
    return asyncio.run(send())
  finally:
    for module, original in originals:
      module.run_in_threadpool = original


def _pool_row(vehicle_id, *, origin=None, destination=None):
  return {
    "vehicle_id": vehicle_id,
    "plate_number": f"ABC{vehicle_id}",
    "body_number": f"BODY{vehicle_id}",
    "body_color": "#123ABC",
    "vehicle_type": "jeepney",
    "condition": VehicleCondition.NEW,
    "pickup_location": "Ormoc terminal",
    "owner_first_name": "Juan",
    "owner_last_name": "Dela Cruz",
    "origin_name": origin,
    "destination_name": destination,
  }


def test_route_level_listing_and_unlisting_responses():
  vehicle = _vehicle()
  app, db = _request_client([vehicle])

  listed = _request(
    app,
    "PUT",
    "/borrowing/vehicles/mine/listing",
    json={"pickup_location": "  Ormoc terminal  "},
  )
  assert listed.status_code == 200
  assert listed.json() == {
    "vehicle_id": 71,
    "is_listed_for_borrow": True,
    "pickup_location": "Ormoc terminal",
    "cancelled_request_count": 0,
  }

  unlisted = _request(app, "DELETE", "/borrowing/vehicles/mine/listing")
  assert unlisted.status_code == 200
  assert unlisted.json()["is_listed_for_borrow"] is False
  assert unlisted.json()["pickup_location"] == "Ormoc terminal"
  assert db.commit_count == 2


@pytest.mark.parametrize("pickup", ["", "   ", "P" * 121])
def test_route_level_listing_validation_returns_project_error_envelope(pickup):
  app, _db = _request_client([_vehicle()])

  response = _request(
    app,
    "PUT",
    "/borrowing/vehicles/mine/listing",
    json={"pickup_location": pickup},
  )

  assert response.status_code == 422
  assert response.json()["error"]["message"] == "Validation failed"
  assert response.json()["error"]["details"][0]["field"] == "pickup_location"


def test_route_level_pool_serializes_only_allowed_fields_and_handles_missing_route():
  rows = [_pool_row(81), _pool_row(82, origin="Ormoc", destination="Cebu")]
  app, _db = _request_client([], pool_rows=rows)

  response = _request(app, "GET", "/borrowing/pool?page=1&limit=50")

  assert response.status_code == 200
  payload = response.json()
  assert payload["total"] == 2 and payload["page"] == 1 and payload["limit"] == 50
  assert payload["items"][0]["last_trip_route"] is None
  assert payload["items"][1]["last_trip_route"] == {
    "origin_name": "Ormoc",
    "destination_name": "Cebu",
  }
  assert set(payload["items"][0]) == {
    "vehicle_id",
    "plate_number",
    "body_number",
    "body_color",
    "vehicle_type",
    "condition",
    "pickup_location",
    "owner_name",
    "last_trip_route",
  }
  assert "contact_number" not in payload["items"][0]
  assert "owner_id" not in payload["items"][0]


def test_route_level_pool_accepts_limit_200_and_paginates_with_consistent_total():
  rows = [
    _pool_row(81),
    _pool_row(82, origin="Ormoc", destination="Cebu"),
    _pool_row(83, origin="Ormoc", destination="Tacloban"),
  ]
  app, _db = _request_client([], pool_rows=rows)

  max_limit_response = _request(app, "GET", "/borrowing/pool?limit=200")
  assert max_limit_response.status_code == 200
  assert max_limit_response.json()["limit"] == 200
  assert max_limit_response.json()["total"] == 3

  second_page_response = _request(app, "GET", "/borrowing/pool?page=2&limit=1")
  assert second_page_response.status_code == 200
  assert second_page_response.json()["page"] == 2
  assert second_page_response.json()["limit"] == 1
  assert second_page_response.json()["total"] == 3
  assert [item["vehicle_id"] for item in second_page_response.json()["items"]] == [82]


@pytest.mark.parametrize("query", ["page=0", "limit=201"])
def test_route_level_pool_rejects_out_of_range_pagination(query):
  app, _db = _request_client([])
  response = _request(app, "GET", f"/borrowing/pool?{query}")
  assert response.status_code == 422


def test_vehicle_pool_query_uses_explicit_account_join_shared_filters_and_one_ranked_trip_query():
  page_statement, count_statement = _build_vehicle_pool_statements(70)
  page_sql = str(
    page_statement.compile(
      dialect=postgresql.dialect(),
      compile_kwargs={"literal_binds": True},
    )
  )
  count_sql = str(
    count_statement.compile(
      dialect=postgresql.dialect(),
      compile_kwargs={"literal_binds": True},
    )
  )

  assert "users.account_id = accounts.account_id" in page_sql
  assert "NOT (EXISTS" in page_sql
  assert "vehicles.is_listed_for_borrow IS true" in page_sql
  assert "vehicles.verification_status = 'verified'" in page_sql
  assert "accounts.status = 'ACTIVE'" in page_sql
  assert "vehicles.owner_id != 70" in page_sql
  assert "vehicles.activity_status" not in page_sql
  assert "row_number() OVER (PARTITION BY trips.vehicle_id ORDER BY trips.time_departed DESC, trips.trip_id DESC)" in page_sql
  assert "vehicle_borrower_assignments" in count_sql
  assert "vehicles.owner_id != 70" in count_sql
  assert "vehicles.is_listed_for_borrow IS true" in count_sql
  assert "vehicles.verification_status = 'verified'" in count_sql
  assert "accounts.status = 'ACTIVE'" in count_sql
  assert "vehicles.activity_status" not in count_sql


def test_cancel_pending_requests_update_uses_database_clock_and_returning_ids():
  statement = _build_cancel_pending_requests_statement(71)
  sql = str(
    statement.compile(
      dialect=postgresql.dialect(),
      compile_kwargs={"literal_binds": True},
    )
  )
  assert "vehicle_borrow_requests.status = 'pending'" in sql
  assert "vehicle_borrow_requests.vehicle_id =" in sql
  assert "decided_at=now()" in sql
  assert "RETURNING vehicle_borrow_requests.request_id" in sql
