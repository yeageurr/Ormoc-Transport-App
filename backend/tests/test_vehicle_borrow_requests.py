import asyncio
from datetime import date, datetime, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import register_exception_handlers
from app.core.permissions import require_approved_driver
from app.database import get_db
from app.enums import AccountRole, AccountStatus, AuditAction
from app.models.audit_log import AuditLog
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.models.vehicle_borrow_request import VehicleBorrowRequest
from app.routers.borrowing import router
from app.schemas.borrow_request import (
  BorrowRequestBorrower,
  BorrowRequestCancelled,
  BorrowRequestCreated,
  BorrowRequestMineItem,
  BorrowRequestMineResponse,
  BorrowRequestOwner,
  BorrowRequestVehicle,
  IncomingBorrowRequestItem,
  IncomingBorrowRequestResponse,
)
from app.services import borrow_requests as service


CALLER_ACCOUNT = SimpleNamespace(account_id=701, role=AccountRole.DRIVER)
CALLER = SimpleNamespace(user_id=70, account_id=701)
VEHICLE = SimpleNamespace(
  vehicle_id=81,
  owner_id=80,
  is_listed_for_borrow=True,
  verification_status="verified",
)


class _Scalars:
  def __init__(self, value=None):
    self.value = value

  def first(self):
    return self.value


class _Mappings:
  def __init__(self, value):
    self.value = value

  def all(self):
    return self.value


class _Result:
  def __init__(self, *, scalar=None, row=None, rows=None):
    self.scalar = scalar
    self.row = row
    self.rows = rows or []

  def scalars(self):
    return _Scalars(self.row)

  def scalar_one_or_none(self):
    return self.scalar

  def scalar_one(self):
    return self.scalar

  def mappings(self):
    return _Mappings(self.rows)


class _Query:
  def __init__(self, db, model):
    self.db = db
    self.model = model
    self.condition = ""

  def filter(self, *conditions):
    self.condition = " ".join(str(condition) for condition in conditions)
    return self

  def first(self):
    if self.model is User:
      return self.db.user
    if self.model is Vehicle.vehicle_id:
      return self.db.owned_vehicle
    if self.model is VehicleBorrowerAssignment:
      if "borrower_id" in self.condition:
        return self.db.borrower_assignment
      return self.db.vehicle_assignment
    if self.model is VehicleBorrowRequest:
      return self.db.existing_request
    raise AssertionError(f"Unexpected query: {self.model}")


class _DB:
  def __init__(self, *, vehicle=VEHICLE, caller=CALLER, owner_status=AccountStatus.ACTIVE):
    self.vehicle = vehicle
    self.user = caller
    self.owner_status = owner_status
    self.owned_vehicle = None
    self.vehicle_assignment = None
    self.borrower_assignment = None
    self.existing_request = None
    self.added = []
    self.commit_count = 0
    self.rollback_count = 0
    self.fail_flush = False
    self.fail_commit = False
    self.fail_add = False
    self.integrity_on_flush = False
    self.execute_index = 0
    self.cancel_claim = None

  def execute(self, statement):
    sql = str(statement)
    if "FOR UPDATE" in sql and "vehicles" in sql:
      self.execute_index += 1
      return _Result(row=self.vehicle)
    if "FOR UPDATE" in sql and "users" in sql:
      self.execute_index += 1
      return _Result(row=self.user)
    if "accounts.status" in sql:
      return _Result(scalar=self.owner_status)
    if "RETURNING vehicle_borrow_requests.request_id" in sql:
      return _Result(scalar=self.cancel_claim)
    if "SELECT vehicle_borrow_requests.request_id" in sql:
      if "count(*)" in sql:
        return _Result(scalar=self.count_result)
      return _Result(rows=self.page_rows)
    raise AssertionError(f"Unexpected SQL: {sql}")

  def query(self, model):
    return _Query(self, model)

  def add(self, row):
    if self.fail_add and isinstance(row, AuditLog):
      raise RuntimeError("audit insert failed")
    assert isinstance(row, (AuditLog, VehicleBorrowRequest))
    self.added.append(row)

  def flush(self):
    if self.integrity_on_flush:
      raise IntegrityError("insert", {}, RuntimeError("unique violation"))
    if self.fail_flush:
      raise RuntimeError("flush failed")
    for row in self.added:
      if isinstance(row, VehicleBorrowRequest):
        row.request_id = 901
        row.created_at = datetime(2030, 1, 1, tzinfo=timezone.utc)

  def commit(self):
    self.commit_count += 1
    if self.fail_commit:
      raise RuntimeError("commit failed")

  def rollback(self):
    self.rollback_count += 1
    self.added.clear()

  page_rows = []
  count_result = 0


def _app(db=None):
  app = FastAPI()
  app.include_router(router, prefix="/borrowing")
  register_exception_handlers(app)
  app.dependency_overrides[get_db] = lambda: db
  app.dependency_overrides[require_approved_driver] = lambda: CALLER_ACCOUNT
  return app


def _request(app, method, path, **kwargs):
  async def send():
    async with httpx.AsyncClient(
      transport=httpx.ASGITransport(app=app), base_url="http://test.local"
    ) as client:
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


def _sql(statement):
  return str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def test_create_request_locks_vehicle_then_borrower_and_writes_numeric_create_audit():
  db = _DB()
  response = service.create_borrow_request(db, CALLER_ACCOUNT, vehicle_id=81)

  assert db.execute_index == 2
  assert response.model_dump() == {
    "request_id": 901,
    "vehicle_id": 81,
    "status": "pending",
    "created_at": datetime(2030, 1, 1, tzinfo=timezone.utc),
  }
  request, audit = db.added
  assert request.status == "pending"
  assert audit.action == AuditAction.CREATE
  assert audit.target_table == "vehicle_borrow_requests"
  assert audit.details == "Borrow request created"
  assert audit.context == {"account_id": 701, "vehicle_id": 81, "request_id": 901}
  assert db.commit_count == 1


def test_own_vehicle_conflict_precedes_availability_even_when_listed_and_verified():
  own_vehicle = SimpleNamespace(
    vehicle_id=81, owner_id=CALLER.user_id, is_listed_for_borrow=True,
    verification_status="verified",
  )
  db = _DB(vehicle=own_vehicle)
  with pytest.raises(HTTPException) as error:
    service.create_borrow_request(db, CALLER_ACCOUNT, vehicle_id=81)
  assert error.value.status_code == 409
  assert error.value.detail == service.BORROW_OWN_VEHICLE
  assert db.execute_index == 2
  assert db.commit_count == 0


def test_create_missing_vehicle_is_404_and_availability_checks_share_distinct_409():
  missing = _DB(vehicle=None)
  with pytest.raises(HTTPException) as error:
    service.create_borrow_request(missing, CALLER_ACCOUNT, vehicle_id=81)
  assert error.value.status_code == 404

  for vehicle, owner_status, assignment in (
    (SimpleNamespace(**{**vars(VEHICLE), "is_listed_for_borrow": False}), AccountStatus.ACTIVE, None),
    (SimpleNamespace(**{**vars(VEHICLE), "verification_status": "pending"}), AccountStatus.ACTIVE, None),
    (VEHICLE, AccountStatus.SUSPENDED, None),
    (VEHICLE, AccountStatus.ACTIVE, SimpleNamespace(vehicle_id=81)),
  ):
    db = _DB(vehicle=vehicle, owner_status=owner_status)
    db.vehicle_assignment = assignment
    with pytest.raises(HTTPException) as error:
      service.create_borrow_request(db, CALLER_ACCOUNT, vehicle_id=81)
    assert error.value.status_code == 409
    assert error.value.detail == service.BORROW_VEHICLE_UNAVAILABLE


@pytest.mark.parametrize(
  ("field", "expected"),
  [
    ("owned_vehicle", service.BORROWER_OWNS_VEHICLE),
    ("borrower_assignment", service.BORROWER_HAS_ASSIGNMENT),
    ("existing_request", service.BORROWER_HAS_PENDING_REQUEST),
  ],
)
def test_create_rejects_borrower_ownership_assignment_and_pending_request(field, expected):
  db = _DB()
  setattr(db, field, SimpleNamespace(request_id=900))
  with pytest.raises(HTTPException) as error:
    service.create_borrow_request(db, CALLER_ACCOUNT, vehicle_id=81)
  assert error.value.status_code == 409
  assert error.value.detail == expected


@pytest.mark.parametrize("owned_status", ["pending", "rejected", "verified"])
def test_borrower_own_vehicle_check_includes_every_verification_status(owned_status):
  db = _DB()
  db.owned_vehicle = SimpleNamespace(vehicle_id=99, verification_status=owned_status)
  with pytest.raises(HTTPException) as error:
    service.create_borrow_request(db, CALLER_ACCOUNT, vehicle_id=81)
  assert error.value.status_code == 409
  assert error.value.detail == service.BORROWER_OWNS_VEHICLE


@pytest.mark.parametrize("failure", ["integrity", "audit", "commit"])
def test_create_rolls_back_integrity_audit_and_commit_failures(failure):
  db = _DB()
  db.integrity_on_flush = failure == "integrity"
  db.fail_add = failure == "audit"
  db.fail_commit = failure == "commit"
  expected = service.BORROWER_HAS_PENDING_REQUEST if failure == "integrity" else RuntimeError
  with pytest.raises(HTTPException if failure == "integrity" else RuntimeError) as error:
    service.create_borrow_request(db, CALLER_ACCOUNT, vehicle_id=81)
  if failure == "integrity":
    assert error.value.status_code == 409 and error.value.detail == expected
  assert db.rollback_count == 1


def test_cancel_claims_pending_request_and_writes_update_audit():
  db = _DB()
  db.cancel_claim = 901
  db.existing_request = SimpleNamespace(
    request_id=901, borrower_id=CALLER.user_id, vehicle_id=81,
    status="cancelled", decided_at=datetime(2030, 1, 2, tzinfo=timezone.utc),
  )
  response = service.cancel_borrow_request(db, CALLER_ACCOUNT, request_id=901)
  assert response.status == "cancelled"
  assert db.added[0].action == AuditAction.UPDATE
  assert db.added[0].details == "Borrow request cancelled"
  assert db.commit_count == 1


@pytest.mark.parametrize("existing_request", [None, SimpleNamespace(request_id=901, borrower_id=999, status="pending")])
def test_cancel_missing_or_other_borrowers_request_is_same_404(existing_request):
  db = _DB()
  db.cancel_claim = None
  db.existing_request = existing_request
  with pytest.raises(HTTPException) as error:
    service.cancel_borrow_request(db, CALLER_ACCOUNT, request_id=901)
  assert error.value.status_code == 404
  assert error.value.detail == service.BORROW_REQUEST_NOT_FOUND
  assert db.rollback_count == 1


def test_cancel_own_nonpending_request_is_409_with_current_status():
  db = _DB()
  db.cancel_claim = None
  db.existing_request = SimpleNamespace(request_id=901, borrower_id=70, status="approved")
  with pytest.raises(HTTPException) as error:
    service.cancel_borrow_request(db, CALLER_ACCOUNT, request_id=901)
  assert error.value.status_code == 409
  assert "approved" in error.value.detail


def test_create_lock_and_list_queries_compile_with_expected_order_and_explicit_user_account_join():
  vehicle_sql = _sql(service._vehicle_lock_statement(81))
  borrower_sql = _sql(service._borrower_lock_statement(701))
  incoming, _count = service._build_incoming_statements(
    80, request_status="pending", page=2, limit=10
  )
  incoming_sql = _sql(incoming)
  assert "FROM vehicles" in vehicle_sql and vehicle_sql.endswith("FOR UPDATE")
  assert "WHERE vehicles.vehicle_id = 81" in vehicle_sql
  assert "FROM users" in borrower_sql and "users.account_id = 701" in borrower_sql
  assert borrower_sql.endswith("FOR UPDATE")
  assert "ORDER BY vehicle_borrow_requests.created_at ASC, vehicle_borrow_requests.request_id ASC" in incoming_sql
  assert "LIMIT 10 OFFSET 10" in incoming_sql
  assert "users.account_id = accounts.account_id" not in incoming_sql


def test_incoming_status_filter_and_sensitive_borrower_fields_are_status_scoped():
  for request_status in ("pending", "approved", "rejected", "cancelled", "all"):
    page_statement, _count = service._build_incoming_statements(
      80, request_status=request_status, page=1, limit=50
    )
    sql = _sql(page_statement)
    assert ("vehicle_borrow_requests.status = '" + request_status + "'") in sql if request_status != "all" else "vehicle_borrow_requests.status =" not in sql

  masked = service.mask_license_number("ABC1234567890")
  assert masked == "ABC•••••••890"
  assert service.mask_license_number("123456789") == "•••••••••"
  assert service.philippine_date_from_stored_datetime(
    datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc)
  ) == date(2030, 1, 29)


def test_own_list_only_shows_owner_details_for_approved_requests():
  db = _DB()
  db.page_rows = [
    {
      "request_id": 2, "status": "approved", "created_at": datetime(2030, 1, 2, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 3, tzinfo=timezone.utc), "owner_message": "Ready",
      "vehicle_id": 81, "plate_number": "ABC123", "body_color": "#123ABC", "vehicle_type": "jeepney",
      "pickup_location": "Ormoc", "owner_first_name": "Mara", "owner_last_name": "Cruz",
      "owner_contact_number": "09171234567",
    },
    {
      "request_id": 1, "status": "pending", "created_at": datetime(2030, 1, 1, tzinfo=timezone.utc),
      "decided_at": None, "owner_message": None, "vehicle_id": 82, "plate_number": "DEF456",
      "body_color": "#456DEF", "vehicle_type": "van", "pickup_location": None,
      "owner_first_name": "Nina", "owner_last_name": "Reyes", "owner_contact_number": "09987654321",
    },
  ]
  db.count_result = 2

  response = service.list_my_borrow_requests(db, CALLER_ACCOUNT, page=1, limit=50)
  assert response.total == 2
  assert response.items[0].owner.model_dump() == {"name": "Mara Cruz", "contact_number": "09171234567"}
  assert response.items[1].owner is None
  assert response.items[0].vehicle.model_dump() == {
    "vehicle_id": 81, "plate_number": "ABC123", "body_color": "#123ABC",
    "vehicle_type": "jeepney", "pickup_location": "Ormoc",
  }


def test_incoming_list_masks_license_and_only_exposes_pending_or_approved_borrowers():
  db = _DB()
  db.page_rows = [
    {
      "request_id": 3, "status": "pending", "created_at": datetime(2030, 1, 1, tzinfo=timezone.utc),
      "decided_at": None, "owner_message": None, "borrower_first_name": "Juan", "borrower_last_name": "Dela Cruz",
      "borrower_contact_number": "09171234567", "borrower_license_num": "ABC1234567890",
      "borrower_license_expiry": datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc),
    },
    {
      "request_id": 4, "status": "rejected", "created_at": datetime(2030, 1, 2, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 3, tzinfo=timezone.utc), "owner_message": None,
      "borrower_first_name": "Ana", "borrower_last_name": "Santos", "borrower_contact_number": "09987654321",
      "borrower_license_num": "123456", "borrower_license_expiry": datetime(2030, 1, 1, tzinfo=timezone.utc),
    },
    {
      "request_id": 5, "status": "cancelled", "created_at": datetime(2030, 1, 3, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 4, tzinfo=timezone.utc), "owner_message": None,
      "borrower_first_name": "Lee", "borrower_last_name": "Tan", "borrower_contact_number": "09110000000",
      "borrower_license_num": "XYZ1234567", "borrower_license_expiry": datetime(2030, 1, 1, tzinfo=timezone.utc),
    },
    {
      "request_id": 6, "status": "approved", "created_at": datetime(2030, 1, 4, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 5, tzinfo=timezone.utc), "owner_message": "Approved",
      "borrower_first_name": "Kai", "borrower_last_name": "Dela Cruz", "borrower_contact_number": "09220000000",
      "borrower_license_num": "SHORT", "borrower_license_expiry": datetime(2030, 1, 1, tzinfo=timezone.utc),
    },
  ]
  db.count_result = 4

  response = service.list_incoming_borrow_requests(
    db, CALLER_ACCOUNT, request_status="all", page=1, limit=50
  )
  assert response.total == 4
  assert response.items[0].borrower.model_dump() == {
    "first_name": "Juan", "last_name": "Dela Cruz", "contact_number": "09171234567",
    "license_number_masked": "ABC•••••••890", "license_expiry_date": date(2030, 1, 29),
  }
  assert response.items[1].borrower is None
  assert response.items[2].borrower is None
  assert response.items[3].borrower.license_number_masked == "•••••"


def test_incoming_list_for_driver_without_user_profile_is_empty():
  db = _DB(caller=None)
  response = service.list_incoming_borrow_requests(
    db, CALLER_ACCOUNT, request_status="pending", page=1, limit=50
  )
  assert response.model_dump() == {"items": [], "total": 0, "page": 1, "limit": 50}


def test_incoming_list_for_owner_without_vehicle_is_empty():
  db = _DB()
  db.page_rows = []
  db.count_result = 0
  response = service.list_incoming_borrow_requests(
    db, CALLER_ACCOUNT, request_status="pending", page=1, limit=50
  )
  assert response.model_dump() == {"items": [], "total": 0, "page": 1, "limit": 50}


def test_mine_query_is_newest_first():
  page_statement, _count = service._build_mine_statements(70, page=2, limit=10)
  sql = _sql(page_statement)
  assert "ORDER BY vehicle_borrow_requests.created_at DESC, vehicle_borrow_requests.request_id DESC" in sql
  assert "LIMIT 10 OFFSET 10" in sql


def test_route_models_serialize_exact_keys_for_all_four_routes(monkeypatch):
  from app.routers import borrowing

  now = datetime(2030, 1, 1, tzinfo=timezone.utc)
  monkeypatch.setattr(
    borrowing, "create_borrow_request",
    lambda *_args, **_kwargs: BorrowRequestCreated(request_id=1, vehicle_id=81, status="pending", created_at=now),
  )
  monkeypatch.setattr(
    borrowing, "cancel_borrow_request",
    lambda *_args, **_kwargs: BorrowRequestCancelled(request_id=1, status="cancelled", decided_at=now),
  )
  monkeypatch.setattr(
    borrowing, "list_my_borrow_requests",
    lambda *_args, **_kwargs: BorrowRequestMineResponse(
      items=[BorrowRequestMineItem(
        request_id=1, status="approved", created_at=now, decided_at=now,
        owner_message=None,
        vehicle=BorrowRequestVehicle(
          vehicle_id=81, plate_number="ABC123", body_color="#123ABC",
          vehicle_type="jeepney", pickup_location="Ormoc",
        ),
        owner=BorrowRequestOwner(name="Owner Name", contact_number="09171234567"),
      )], total=1, page=1, limit=50,
    ),
  )
  monkeypatch.setattr(
    borrowing, "list_incoming_borrow_requests",
    lambda *_args, **_kwargs: IncomingBorrowRequestResponse(
      items=[IncomingBorrowRequestItem(
        request_id=1, status="pending", created_at=now, decided_at=None,
        owner_message=None,
        borrower=BorrowRequestBorrower(
          first_name="Borrower", last_name="Name", contact_number="09171234567",
          license_number_masked="ABC•••••123", license_expiry_date=date(2030, 1, 29),
        ),
      )], total=1, page=1, limit=50,
    ),
  )
  app = _app(object())
  created = _request(app, "POST", "/borrowing/requests", json={"vehicle_id": 81})
  cancelled = _request(app, "POST", "/borrowing/requests/1/cancel")
  mine = _request(app, "GET", "/borrowing/requests/mine")
  incoming = _request(app, "GET", "/borrowing/requests/incoming")

  assert set(created.json()) == {"request_id", "vehicle_id", "status", "created_at"}
  assert set(cancelled.json()) == {"request_id", "status", "decided_at"}
  assert set(mine.json()) == {"items", "total", "page", "limit"}
  assert set(incoming.json()) == {"items", "total", "page", "limit"}
  assert set(mine.json()["items"][0]) == {
    "request_id", "status", "created_at", "decided_at", "owner_message", "vehicle", "owner",
  }
  assert set(mine.json()["items"][0]["vehicle"]) == {
    "vehicle_id", "plate_number", "body_color", "vehicle_type", "pickup_location",
  }
  assert set(mine.json()["items"][0]["owner"]) == {"name", "contact_number"}
  assert set(incoming.json()["items"][0]) == {
    "request_id", "status", "created_at", "decided_at", "owner_message", "borrower",
  }
  assert set(incoming.json()["items"][0]["borrower"]) == {
    "first_name", "last_name", "contact_number", "license_number_masked", "license_expiry_date",
  }
  assert created.status_code == 201 and cancelled.status_code == 200


@pytest.mark.parametrize("path", [
  "/borrowing/requests/mine?page=0",
  "/borrowing/requests/mine?limit=201",
  "/borrowing/requests/incoming?page=0",
  "/borrowing/requests/incoming?limit=201",
  "/borrowing/requests/incoming?status=unknown",
])
def test_route_query_validation_rejects_invalid_pagination_and_status(monkeypatch, path):
  from app.routers import borrowing
  monkeypatch.setattr(borrowing, "list_my_borrow_requests", lambda *_args, **_kwargs: BorrowRequestMineResponse(items=[], total=0, page=1, limit=50))
  monkeypatch.setattr(borrowing, "list_incoming_borrow_requests", lambda *_args, **_kwargs: IncomingBorrowRequestResponse(items=[], total=0, page=1, limit=50))
  response = _request(_app(object()), "GET", path)
  assert response.status_code == 422


def test_route_lists_accept_limit_200(monkeypatch):
  from app.routers import borrowing
  monkeypatch.setattr(borrowing, "list_my_borrow_requests", lambda _db, _account, *, page, limit: BorrowRequestMineResponse(items=[], total=0, page=page, limit=limit))
  monkeypatch.setattr(borrowing, "list_incoming_borrow_requests", lambda _db, _account, *, request_status, page, limit: IncomingBorrowRequestResponse(items=[], total=0, page=page, limit=limit))
  app = _app(object())
  assert _request(app, "GET", "/borrowing/requests/mine?limit=200").json()["limit"] == 200
  assert _request(app, "GET", "/borrowing/requests/incoming?limit=200").json()["limit"] == 200


def test_create_route_rejects_nonpositive_vehicle_id():
  response = _request(_app(object()), "POST", "/borrowing/requests", json={"vehicle_id": 0})
  assert response.status_code == 422

