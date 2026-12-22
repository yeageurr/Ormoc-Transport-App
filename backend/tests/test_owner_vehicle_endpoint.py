import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
from fastapi import FastAPI
from sqlalchemy.dialects import postgresql

from app.core.exceptions import register_exception_handlers
from app.core.permissions import require_approved_driver
from app.database import get_db
from app.enums import AccountRole, AccountStatus, VehicleCondition
from app.routers.borrowing import router
from app.schemas.vehicle_borrowing import OwnedVehicleResponse
from app.services import vehicle_borrowing as service


ACCOUNT = SimpleNamespace(
  account_id=701,
  role=AccountRole.DRIVER,
  status=AccountStatus.ACTIVE,
)
OWNER = SimpleNamespace(user_id=70, account_id=701, application_status="approved")


def _vehicle_row(
  *,
  vehicle_id=81,
  listed=True,
  verification_status="verified",
  assignment_vehicle_id=None,
  borrower_first_name=None,
  borrower_last_name=None,
  request_id=None,
  lent_since=None,
  return_requested_at=None,
):
  return {
    "vehicle_id": vehicle_id,
    "plate_number": f"ABC{vehicle_id}",
    "body_number": f"BODY{vehicle_id}",
    "vehicle_type": "jeepney",
    "body_color": "#123ABC",
    "condition": VehicleCondition.NEW,
    "verification_status": verification_status,
    "is_listed_for_borrow": listed,
    "pickup_location": "Ormoc terminal",
    "assignment_vehicle_id": assignment_vehicle_id,
    "borrower_first_name": borrower_first_name,
    "borrower_last_name": borrower_last_name,
    "request_id": request_id,
    "lent_since": lent_since,
    "return_requested_at": return_requested_at,
    "origin_name": "Ormoc" if vehicle_id == 81 else None,
    "destination_name": "Cebu" if vehicle_id == 81 else None,
  }


class _Mappings:
  def __init__(self, rows):
    self.rows = rows

  def all(self):
    return self.rows


class _Result:
  def __init__(self, rows):
    self.rows = rows

  def mappings(self):
    return _Mappings(self.rows)


class _DB:
  def __init__(self, rows, *, owner_user_id=70):
    self.rows = rows
    self.owner_user_id = owner_user_id
    self.statements = []
    self.add_count = 0
    self.delete_count = 0
    self.commit_count = 0

  def execute(self, statement):
    self.statements.append(statement)
    rows = [row for row_owner_id, row in self.rows if row_owner_id == self.owner_user_id]
    return _Result(rows)

  def add(self, _row):
    self.add_count += 1

  def delete(self, _row):
    self.delete_count += 1

  def commit(self):
    self.commit_count += 1


def _app(db, *, approved_driver=True):
  app = FastAPI()
  app.state.test_db = db
  app.include_router(router, prefix="/borrowing")
  register_exception_handlers(app)
  app.dependency_overrides[get_db] = lambda: db
  if approved_driver:
    app.dependency_overrides[require_approved_driver] = lambda: ACCOUNT
  return app


def _request(app, path="/borrowing/vehicles/mine"):
  async def send():
    async with httpx.AsyncClient(
      transport=httpx.ASGITransport(app=app), base_url="http://test.local"
    ) as client:
      return await client.get(path)

  import fastapi.dependencies.utils
  import fastapi.routing
  import starlette.concurrency

  modules = (fastapi.dependencies.utils, fastapi.routing, starlette.concurrency)
  originals = [(module, module.run_in_threadpool) for module in modules]

  async def run_sync_inline(function, *args, **kwargs):
    return function(*args, **kwargs)

  try:
    for module in modules:
      module.run_in_threadpool = run_sync_inline
    response = asyncio.run(send())
    db = app.state.test_db
    assert (db.add_count, db.delete_count, db.commit_count) == (0, 0, 0)
    return response
  finally:
    for module, original in originals:
      module.run_in_threadpool = original


def _patch_driver_profile(monkeypatch):
  monkeypatch.setattr(service, "get_driver_profile", lambda _db, _account: OWNER)


def test_owner_vehicle_without_owned_vehicle_returns_null_and_never_writes(monkeypatch):
  _patch_driver_profile(monkeypatch)
  db = _DB([])

  response = _request(_app(db))

  assert response.status_code == 200
  assert response.json() == {"vehicle": None}
  assert (db.add_count, db.delete_count, db.commit_count) == (0, 0, 0)


def test_borrower_without_owned_vehicle_gets_null_not_the_borrowed_vehicle(monkeypatch):
  _patch_driver_profile(monkeypatch)
  # The borrower has an assignment in the DB, but no row where Vehicle.owner_id is their user id.
  db = _DB([])

  response = _request(_app(db))

  assert response.status_code == 200
  assert response.json() == {"vehicle": None}
  sql = str(db.statements[0].compile(dialect=postgresql.dialect()))
  assert "vehicles.owner_id =" in sql


def test_another_drivers_owned_vehicle_is_not_returned(monkeypatch):
  _patch_driver_profile(monkeypatch)
  db = _DB([(71, _vehicle_row())])

  response = _request(_app(db))

  assert response.status_code == 200
  assert response.json() == {"vehicle": None}


def test_owned_vehicle_states_are_returned_without_assignment(monkeypatch):
  _patch_driver_profile(monkeypatch)
  for listed, verification_status in (
    (True, "verified"),
    (False, "verified"),
    (False, "pending"),
  ):
    db = _DB([(70, _vehicle_row(listed=listed, verification_status=verification_status))])
    response = _request(_app(db))
    assert response.status_code == 200
    vehicle = response.json()["vehicle"]
    assert vehicle["is_listed_for_borrow"] is listed
    assert vehicle["verification_status"] == verification_status
    assert vehicle["last_trip_route"] == {
      "origin_name": "Ormoc", "destination_name": "Cebu"
    }
    assert vehicle["lent_out"] is None


def test_lent_out_and_return_requested_fields_hide_contact_data(monkeypatch):
  _patch_driver_profile(monkeypatch)
  lent_since = datetime(2030, 1, 2, tzinfo=timezone.utc)
  return_requested_at = datetime(2030, 1, 3, tzinfo=timezone.utc)
  row = _vehicle_row(
    assignment_vehicle_id=81,
    borrower_first_name="Alex",
    borrower_last_name="Driver",
    request_id=901,
    lent_since=lent_since,
    return_requested_at=return_requested_at,
  )
  db = _DB([(70, row)])

  response = _request(_app(db))

  assert response.status_code == 200
  vehicle = response.json()["vehicle"]
  assert vehicle["lent_out"] == {
    "request_id": 901,
    "borrower_name": "Alex Driver",
    "lent_since": "2030-01-02T00:00:00Z",
    "return_requested_at": "2030-01-03T00:00:00Z",
  }
  assert "contact_number" not in vehicle["lent_out"]
  assert "phone" not in vehicle["lent_out"]
  assert set(vehicle) == {
    "vehicle_id", "plate_number", "body_number", "vehicle_type", "body_color",
    "condition", "verification_status", "is_listed_for_borrow", "pickup_location",
    "last_trip_route", "lent_out",
  }


def test_legacy_assignment_keeps_lent_out_with_null_request_fields(monkeypatch):
  _patch_driver_profile(monkeypatch)
  db = _DB([
    (70, _vehicle_row(
      assignment_vehicle_id=81,
      borrower_first_name="Legacy",
      borrower_last_name="Borrower",
    ))
  ])

  response = _request(_app(db))

  assert response.status_code == 200
  assert response.json()["vehicle"]["lent_out"] == {
    "request_id": None,
    "borrower_name": "Legacy Borrower",
    "lent_since": None,
    "return_requested_at": None,
  }


def test_multiple_owned_vehicles_returns_clear_borrowing_conflict(monkeypatch):
  _patch_driver_profile(monkeypatch)
  db = _DB([(70, _vehicle_row(vehicle_id=81)), (70, _vehicle_row(vehicle_id=82))])

  response = _request(_app(db))

  assert response.status_code == 409
  assert response.json()["error"] == {
    "code": 409,
    "message": "Multiple owned vehicles were found for this driver.",
    "details": None,
  }


def test_owned_vehicle_route_requires_approved_driver():
  response = _request(_app(_DB([]), approved_driver=False))
  assert response.status_code == 401


def test_owned_vehicle_query_compiles_with_explicit_assignment_request_match():
  statement = service._build_owned_vehicle_statement(70)
  sql = str(statement.compile(
    dialect=postgresql.dialect(),
    compile_kwargs={"literal_binds": True},
  ))

  assert "vehicles.owner_id = 70" in sql
  assert "vehicle_borrow_requests.request_id = vehicle_borrower_assignments.request_id" in sql
  assert "vehicle_borrow_requests.status = 'approved'" in sql
  assert "vehicle_borrow_requests.vehicle_id = vehicle_borrower_assignments.vehicle_id" in sql
  assert "vehicle_borrow_requests.borrower_id = vehicle_borrower_assignments.borrower_id" in sql
  assert "accounts" not in sql
  assert "LEFT OUTER JOIN vehicle_borrower_assignments" in sql


def test_owned_vehicle_response_schema_has_nullable_vehicle():
  assert OwnedVehicleResponse.model_validate({"vehicle": None}).vehicle is None

