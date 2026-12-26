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
from app.enums import AccountRole, AccountStatus, AuditAction, VehicleActivityStatus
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
  BorrowRequestReturnConfirmed,
  BorrowRequestReturnResponse,
  BorrowRequestConfirmReturnResponse,
)
from app.services import borrow_requests as service


CALLER_ACCOUNT = SimpleNamespace(account_id=701, role=AccountRole.DRIVER)
CALLER = SimpleNamespace(user_id=70, account_id=701)
OWNER_ACCOUNT = SimpleNamespace(account_id=800, role=AccountRole.DRIVER)
OWNER = SimpleNamespace(user_id=80, account_id=800)
VEHICLE = SimpleNamespace(
  vehicle_id=81,
  owner_id=80,
  is_listed_for_borrow=True,
  verification_status="verified",
  activity_status=VehicleActivityStatus.ACTIVE,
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

  def first(self):
    return self.row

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
    self.condition_values = []

  def filter(self, *conditions):
    self.condition = " ".join(str(condition) for condition in conditions)
    self.condition_values = [getattr(getattr(condition, "right", None), "value", None) for condition in conditions]
    return self

  def populate_existing(self):
    return self

  def first(self):
    if self.model is User:
      return OWNER if 800 in self.condition_values else self.db.user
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
    self.auto_rejected_rows = []
    self.return_claim = None
    self.confirm_claim = None
    self.assignment_delete_claim = None
    self.has_return_assignment = True
    self.incomplete_trip = False
    self.request_before_claim = None
    self.assignment_deleted = False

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
    if "EXISTS (SELECT vehicle_borrower_assignments.vehicle_id" in sql:
      return _Result(scalar=self.has_return_assignment)
    if "EXISTS (SELECT trips.trip_id" in sql:
      return _Result(scalar=self.incomplete_trip)
    if sql.startswith("UPDATE vehicle_borrow_requests") and "return_requested_at IS NULL" in sql:
      if self.return_claim is not None:
        self.request_before_claim = (
          self.existing_request.status,
          self.existing_request.return_requested_at,
        )
        self.existing_request.return_requested_at = self.return_claim.return_requested_at
      return _Result(row=self.return_claim)
    if sql.startswith("UPDATE vehicle_borrow_requests") and "return_requested_at IS NOT NULL" in sql:
      if self.confirm_claim is not None:
        self.request_before_claim = (
          self.existing_request.status,
            getattr(self.existing_request, "ended_at", None),
            getattr(self.existing_request, "return_note", None),
        )
        self.existing_request.status = "ended"
        self.existing_request.ended_at = self.confirm_claim.ended_at
      return _Result(row=self.confirm_claim)
    if sql.startswith("DELETE FROM vehicle_borrower_assignments"):
      self.assignment_deleted = self.assignment_delete_claim is not None
      return _Result(row=self.assignment_delete_claim)
    if "RETURNING vehicle_borrow_requests.request_id, vehicle_borrow_requests.borrower_id" in sql:
      return _Result(rows=self.auto_rejected_rows)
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
    if self.request_before_claim is not None and self.existing_request is not None:
      if len(self.request_before_claim) == 2:
        self.existing_request.status, self.existing_request.return_requested_at = self.request_before_claim
      else:
        self.existing_request.status, self.existing_request.ended_at, self.existing_request.return_note = self.request_before_claim
    self.assignment_deleted = False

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
  events = []
  response = service.create_borrow_request(
    db, CALLER_ACCOUNT, vehicle_id=81, notification_events=events
  )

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
  assert events == [{
    "recipient_user_id": 80,
    "recipient_vehicle_id": None,
    "request_id": 901,
    "message": "A driver requested to borrow your vehicle.",
  }]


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
  events = []
  db.integrity_on_flush = failure == "integrity"
  db.fail_add = failure == "audit"
  db.fail_commit = failure == "commit"
  expected = service.BORROWER_HAS_PENDING_REQUEST if failure == "integrity" else RuntimeError
  with pytest.raises(HTTPException if failure == "integrity" else RuntimeError) as error:
    service.create_borrow_request(
      db, CALLER_ACCOUNT, vehicle_id=81, notification_events=events
    )
  if failure == "integrity":
    assert error.value.status_code == 409 and error.value.detail == expected
  assert db.rollback_count == 1
  assert events == []


def test_cancel_lost_claim_does_not_create_notification_event():
  db = _DB()
  db.cancel_claim = None
  db.existing_request = SimpleNamespace(
    request_id=901, borrower_id=CALLER.user_id, vehicle_id=81,
    status="pending", decided_at=None,
  )
  events = []

  with pytest.raises(HTTPException) as error:
    service.cancel_borrow_request(
      db, CALLER_ACCOUNT, request_id=901, notification_events=events
    )

  assert error.value.status_code == 409
  assert events == []


def test_cancel_claims_pending_request_and_writes_update_audit():
  db = _DB()
  db.cancel_claim = 901
  db.existing_request = SimpleNamespace(
    request_id=901, borrower_id=CALLER.user_id, vehicle_id=81,
    status="cancelled", decided_at=datetime(2030, 1, 2, tzinfo=timezone.utc),
  )
  events = []
  response = service.cancel_borrow_request(
    db, CALLER_ACCOUNT, request_id=901, notification_events=events
  )
  assert response.status == "cancelled"
  assert db.added[0].action == AuditAction.UPDATE
  assert db.added[0].details == "Borrow request cancelled"
  assert db.commit_count == 1
  assert events == [{
    "recipient_user_id": None,
    "recipient_vehicle_id": 81,
    "request_id": 901,
    "message": "A borrow request for your vehicle was cancelled.",
  }]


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
  for request_status in ("pending", "approved", "rejected", "cancelled", "ended", "all"):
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


def test_incoming_page_statement_selects_vehicle_id():
  page_statement, _ = service._build_incoming_statements(
    80, request_status="all", page=1, limit=50
  )

  assert "vehicle_borrow_requests.vehicle_id AS vehicle_id" in _sql(page_statement)


def test_incoming_status_filter_accepts_ended_and_all_includes_it():
  ended_page, _ = service._build_incoming_statements(
    80, request_status="ended", page=1, limit=50
  )
  all_page, _ = service._build_incoming_statements(
    80, request_status="all", page=1, limit=50
  )
  assert "vehicle_borrow_requests.status = 'ended'" in _sql(ended_page)
  assert "vehicle_borrow_requests.status =" not in _sql(all_page)


def test_incoming_status_filter_accepts_ended_and_all_includes_it():
  ended_page, _ = service._build_incoming_statements(
    80, request_status="ended", page=1, limit=50
  )
  all_page, _ = service._build_incoming_statements(
    80, request_status="all", page=1, limit=50
  )
  assert "vehicle_borrow_requests.status = 'ended'" in _sql(ended_page)
  assert "vehicle_borrow_requests.status =" not in _sql(all_page)


def test_own_list_only_shows_owner_details_for_approved_requests():
  db = _DB()
  db.page_rows = [
    {
      "request_id": 2, "status": "approved", "created_at": datetime(2030, 1, 2, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 3, tzinfo=timezone.utc), "owner_message": "Ready",
      "vehicle_id": 81, "plate_number": "ABC123", "body_color": "#123ABC", "vehicle_type": "jeepney",
      "pickup_location": "Ormoc", "owner_first_name": "Mara", "owner_last_name": "Cruz",
      "owner_contact_number": "09171234567",
      "return_requested_at": None, "ended_at": None, "return_note": None,
    },
    {
      "request_id": 1, "status": "pending", "created_at": datetime(2030, 1, 1, tzinfo=timezone.utc),
      "decided_at": None, "owner_message": None, "vehicle_id": 82, "plate_number": "DEF456",
      "body_color": "#456DEF", "vehicle_type": "van", "pickup_location": None,
      "owner_first_name": "Nina", "owner_last_name": "Reyes", "owner_contact_number": "09987654321",
      "return_requested_at": None, "ended_at": None, "return_note": None,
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
      "request_id": 3, "vehicle_id": 81, "status": "pending", "created_at": datetime(2030, 1, 1, tzinfo=timezone.utc),
      "decided_at": None, "owner_message": None, "borrower_first_name": "Juan", "borrower_last_name": "Dela Cruz",
      "borrower_contact_number": "09171234567", "borrower_license_num": "ABC1234567890",
      "borrower_license_expiry": datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc),
      "return_requested_at": None, "ended_at": None, "return_note": None,
    },
    {
      "request_id": 4, "vehicle_id": 81, "status": "rejected", "created_at": datetime(2030, 1, 2, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 3, tzinfo=timezone.utc), "owner_message": None,
      "borrower_first_name": "Ana", "borrower_last_name": "Santos", "borrower_contact_number": "09987654321",
      "borrower_license_num": "123456", "borrower_license_expiry": datetime(2030, 1, 1, tzinfo=timezone.utc),
      "return_requested_at": None, "ended_at": None, "return_note": None,
    },
    {
      "request_id": 5, "vehicle_id": 81, "status": "cancelled", "created_at": datetime(2030, 1, 3, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 4, tzinfo=timezone.utc), "owner_message": None,
      "borrower_first_name": "Lee", "borrower_last_name": "Tan", "borrower_contact_number": "09110000000",
      "borrower_license_num": "XYZ1234567", "borrower_license_expiry": datetime(2030, 1, 1, tzinfo=timezone.utc),
      "return_requested_at": None, "ended_at": None, "return_note": None,
    },
    {
      "request_id": 6, "vehicle_id": 81, "status": "approved", "created_at": datetime(2030, 1, 4, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 5, tzinfo=timezone.utc), "owner_message": "Approved",
      "borrower_first_name": "Kai", "borrower_last_name": "Dela Cruz", "borrower_contact_number": "09220000000",
      "borrower_license_num": "SHORT", "borrower_license_expiry": datetime(2030, 1, 1, tzinfo=timezone.utc),
      "return_requested_at": None, "ended_at": None, "return_note": None,
    },
    {
      "request_id": 7, "vehicle_id": 81, "status": "ended", "created_at": datetime(2030, 1, 5, tzinfo=timezone.utc),
      "decided_at": datetime(2030, 1, 6, tzinfo=timezone.utc), "owner_message": None,
      "borrower_first_name": "Former", "borrower_last_name": "Borrower", "borrower_contact_number": "09110000001",
      "borrower_license_num": "XYZ1234567", "borrower_license_expiry": datetime(2030, 1, 1, tzinfo=timezone.utc),
      "return_requested_at": datetime(2030, 1, 5, tzinfo=timezone.utc),
      "ended_at": datetime(2030, 1, 6, tzinfo=timezone.utc), "return_note": "Returned",
    },
  ]
  db.count_result = 5

  response = service.list_incoming_borrow_requests(
    db, CALLER_ACCOUNT, request_status="all", page=1, limit=50
  )
  assert response.total == 5
  assert [item.vehicle_id for item in response.items] == [81, 81, 81, 81, 81]
  assert response.items[0].borrower.model_dump() == {
    "first_name": "Juan", "last_name": "Dela Cruz", "contact_number": "09171234567",
    "license_number_masked": "ABC•••••••890", "license_expiry_date": date(2030, 1, 29),
  }
  assert response.items[1].borrower is None
  assert response.items[2].borrower is None
  assert response.items[3].borrower.license_number_masked == "•••••"
  assert response.items[4].borrower is None
  assert response.items[4].return_note == "Returned"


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
    borrowing, "request_borrow_return",
    lambda *_args, **_kwargs: BorrowRequestReturnResponse(
      request_id=1, status="approved", return_requested_at=now
    ),
  )
  monkeypatch.setattr(
    borrowing, "confirm_borrow_return",
    lambda *_args, **_kwargs: BorrowRequestConfirmReturnResponse(
      request_id=1, status="ended", ended_at=now, return_note=None
    ),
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
        request_id=1, vehicle_id=81, status="pending", created_at=now, decided_at=None,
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
  returned = _request(app, "POST", "/borrowing/requests/1/return")
  confirmed = _request(app, "POST", "/borrowing/requests/1/confirm-return")
  confirmed_empty = _request(app, "POST", "/borrowing/requests/1/confirm-return", json={})
  confirmed_null = _request(app, "POST", "/borrowing/requests/1/confirm-return", json={"note": None})
  confirmed_blank = _request(app, "POST", "/borrowing/requests/1/confirm-return", json={"note": "  "})
  confirmed_long = _request(app, "POST", "/borrowing/requests/1/confirm-return", json={"note": "x" * 256})
  mine = _request(app, "GET", "/borrowing/requests/mine")
  incoming = _request(app, "GET", "/borrowing/requests/incoming")

  assert set(created.json()) == {"request_id", "vehicle_id", "status", "created_at"}
  assert set(cancelled.json()) == {"request_id", "status", "decided_at"}
  assert set(returned.json()) == {"request_id", "status", "return_requested_at"}
  assert set(confirmed.json()) == {"request_id", "status", "ended_at", "return_note"}
  assert confirmed_empty.status_code == 200 and confirmed_null.status_code == 200
  assert confirmed_blank.status_code == 422 and confirmed_long.status_code == 422
  assert set(mine.json()) == {"items", "total", "page", "limit"}
  assert set(incoming.json()) == {"items", "total", "page", "limit"}
  assert set(mine.json()["items"][0]) == {
    "request_id", "status", "created_at", "decided_at", "owner_message",
    "return_requested_at", "ended_at", "return_note", "vehicle", "owner",
  }
  assert set(mine.json()["items"][0]["vehicle"]) == {
    "vehicle_id", "plate_number", "body_color", "vehicle_type", "pickup_location",
  }
  assert set(mine.json()["items"][0]["owner"]) == {"name", "contact_number"}
  assert set(incoming.json()["items"][0]) == {
    "request_id", "vehicle_id", "status", "created_at", "decided_at", "owner_message",
    "return_requested_at", "ended_at", "return_note", "borrower",
  }
  assert set(incoming.json()["items"][0]["borrower"]) == {
    "first_name", "last_name", "contact_number", "license_number_masked", "license_expiry_date",
  }
  assert created.status_code == 201 and cancelled.status_code == 200
  assert returned.status_code == 200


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


def test_incoming_route_accepts_ended_status_filter(monkeypatch):
  from app.routers import borrowing
  seen = []
  monkeypatch.setattr(borrowing, "list_incoming_borrow_requests", lambda _db, _account, **kwargs: (
    seen.append(kwargs) or IncomingBorrowRequestResponse(items=[], total=0, page=kwargs["page"], limit=kwargs["limit"])
  ))
  response = _request(_app(object()), "GET", "/borrowing/requests/incoming?status=ended")
  assert response.status_code == 200
  assert seen[0]["request_status"] == "ended"


def test_create_route_rejects_nonpositive_vehicle_id():
  response = _request(_app(object()), "POST", "/borrowing/requests", json={"vehicle_id": 0})
  assert response.status_code == 422


def _return_request(*, status_value="approved", return_requested_at=None):
  return SimpleNamespace(
    request_id=901, borrower_id=CALLER.user_id, vehicle_id=81,
    status=status_value, return_requested_at=return_requested_at,
    ended_at=None, return_note=None,
  )


def test_return_success_writes_audit_and_uses_conditional_claim():
  db = _DB()
  db.existing_request = _return_request()
  now = datetime(2030, 1, 2, tzinfo=timezone.utc)
  db.return_claim = SimpleNamespace(return_requested_at=now)

  events = []
  response = service.request_borrow_return(
    db, CALLER_ACCOUNT, request_id=901, notification_events=events
  )

  assert response.model_dump() == {
    "request_id": 901, "status": "approved", "return_requested_at": now,
  }
  assert db.commit_count == 1 and db.rollback_count == 0
  audit = db.added[0]
  assert audit.action == AuditAction.UPDATE
  assert audit.target_table == "vehicle_borrow_requests"
  assert audit.details == "Borrower requested vehicle return"
  assert audit.context == {"account_id": 701, "vehicle_id": 81, "request_id": 901}
  assert events == [{
    "recipient_user_id": None,
    "recipient_vehicle_id": 81,
    "request_id": 901,
    "message": "The borrower requested to return your vehicle.",
  }]


@pytest.mark.parametrize(
  ("existing", "assignment", "incomplete", "activity", "expected"),
  [
    (None, True, False, VehicleActivityStatus.ACTIVE, 404),
    (_return_request(), True, False, VehicleActivityStatus.ACTIVE, 200),
    (_return_request(status_value="ended"), True, False, VehicleActivityStatus.ACTIVE, 409),
    (_return_request(return_requested_at=datetime(2030, 1, 1, tzinfo=timezone.utc)), True, False, VehicleActivityStatus.ACTIVE, 409),
    (_return_request(), False, False, VehicleActivityStatus.ACTIVE, 409),
    (_return_request(), True, True, VehicleActivityStatus.ACTIVE, 409),
    (_return_request(), True, False, VehicleActivityStatus.ON_ROUTE, 409),
    (_return_request(), True, False, VehicleActivityStatus.LOADING, 409),
  ],
)
def test_return_checks_ownership_status_assignment_trip_and_activity(existing, assignment, incomplete, activity, expected):
  db = _DB(vehicle=SimpleNamespace(**{**vars(VEHICLE), "activity_status": activity}))
  db.existing_request = existing
  db.has_return_assignment = assignment
  db.incomplete_trip = incomplete
  if existing is None:
    db.existing_request = None
  else:
    db.return_claim = SimpleNamespace(return_requested_at=datetime(2030, 1, 2, tzinfo=timezone.utc))
  if expected == 404:
    with pytest.raises(HTTPException) as error:
      service.request_borrow_return(db, CALLER_ACCOUNT, request_id=901)
    assert error.value.status_code == 404
    return
  if expected == 200:
    assert service.request_borrow_return(db, CALLER_ACCOUNT, request_id=901).status == "approved"
    return
  with pytest.raises(HTTPException) as error:
    service.request_borrow_return(db, CALLER_ACCOUNT, request_id=901)
  assert error.value.status_code == expected
  assert db.rollback_count == 1
  assert db.commit_count == 0


def test_return_lost_claim_does_not_create_notification_event():
  db = _DB()
  db.existing_request = _return_request()
  db.return_claim = None
  events = []

  with pytest.raises(HTTPException) as error:
    service.request_borrow_return(
      db, CALLER_ACCOUNT, request_id=901, notification_events=events
    )

  assert error.value.status_code == 409
  assert events == []


def test_return_other_borrower_is_same_404_and_double_tap_is_409():
  other = _return_request()
  other.borrower_id = 999
  db = _DB()
  db.existing_request = other
  with pytest.raises(HTTPException) as error:
    service.request_borrow_return(db, CALLER_ACCOUNT, request_id=901)
  assert error.value.status_code == 404

  db = _DB()
  db.existing_request = _return_request(return_requested_at=datetime(2030, 1, 1, tzinfo=timezone.utc))
  with pytest.raises(HTTPException) as error:
    service.request_borrow_return(db, CALLER_ACCOUNT, request_id=901)
  assert error.value.status_code == 409
  assert error.value.detail == service.BORROW_RETURN_ALREADY_REQUESTED


def test_backfilled_approved_request_can_complete_return_without_old_return_timestamp():
  db = _DB()
  db.existing_request = _return_request(return_requested_at=None)
  db.return_claim = SimpleNamespace(
    return_requested_at=datetime(2030, 1, 2, tzinfo=timezone.utc)
  )
  db.confirm_claim = SimpleNamespace(ended_at=datetime(2030, 1, 3, tzinfo=timezone.utc))
  db.assignment_delete_claim = (81, 70, 901)

  requested = service.request_borrow_return(db, CALLER_ACCOUNT, request_id=901)
  ended = service.confirm_borrow_return(db, OWNER_ACCOUNT, request_id=901, note=None)

  assert requested.return_requested_at == datetime(2030, 1, 2, tzinfo=timezone.utc)
  assert ended.status == "ended" and ended.ended_at == datetime(2030, 1, 3, tzinfo=timezone.utc)
  assert ended.return_note is None
  assert db.commit_count == 2
  assert [row.details for row in db.added] == [
    "Borrower requested vehicle return", "Vehicle return confirmed",
  ]


@pytest.mark.parametrize("note", [None, "Good condition"])
def test_confirm_return_ends_request_deletes_assignment_and_audits(note):
  db = _DB(
    vehicle=SimpleNamespace(**{**vars(VEHICLE), "is_listed_for_borrow": False}),
    caller=OWNER,
  )
  db.existing_request = SimpleNamespace(
    request_id=901, borrower_id=CALLER.user_id, vehicle_id=81, status="approved",
    return_requested_at=datetime(2030, 1, 1, tzinfo=timezone.utc),
  )
  db.confirm_claim = SimpleNamespace(ended_at=datetime(2030, 1, 2, tzinfo=timezone.utc))
  db.assignment_delete_claim = (81, 70, 901)

  events = []
  response = service.confirm_borrow_return(
    db, OWNER_ACCOUNT, request_id=901, note=note, notification_events=events
  )

  assert response.model_dump() == {
    "request_id": 901, "status": "ended",
    "ended_at": datetime(2030, 1, 2, tzinfo=timezone.utc), "return_note": note,
  }
  assert db.commit_count == 1 and db.rollback_count == 0
  assert db.vehicle.is_listed_for_borrow is False  # confirm never changes listing state
  assert db.added[0].action == AuditAction.UPDATE
  assert db.added[0].details == "Vehicle return confirmed"
  assert "return_note" not in str(db.added[0].context)
  if note is not None:
    assert note not in str(db.added[0].context)
  assert events == [{
    "recipient_user_id": 70,
    "recipient_vehicle_id": None,
    "request_id": 901,
    "message": "The owner confirmed the vehicle return.",
  }]


def test_confirm_return_incomplete_trip_rolls_back_without_claim_or_assignment_delete():
  db = _DB(caller=OWNER)
  req = _return_request()
  req.return_requested_at = datetime(2030, 1, 1, tzinfo=timezone.utc)
  db.existing_request = req
  db.incomplete_trip = True
  db.confirm_claim = SimpleNamespace(ended_at=datetime(2030, 1, 2, tzinfo=timezone.utc))
  db.assignment_delete_claim = (81, 70, 901)

  with pytest.raises(HTTPException) as error:
    service.confirm_borrow_return(db, OWNER_ACCOUNT, request_id=901, note=None)

  assert error.value.status_code == 409
  assert req.status == "approved"
  assert req.return_requested_at == datetime(2030, 1, 1, tzinfo=timezone.utc)
  assert db.rollback_count == 1 and db.commit_count == 0 and not db.added


def test_confirm_return_assignment_delete_miss_rolls_back_claim_and_audit():
  db = _DB(caller=OWNER)
  req = _return_request()
  req.return_requested_at = datetime(2030, 1, 1, tzinfo=timezone.utc)
  db.existing_request = req
  db.confirm_claim = SimpleNamespace(ended_at=datetime(2030, 1, 2, tzinfo=timezone.utc))
  db.assignment_delete_claim = None

  with pytest.raises(HTTPException) as error:
    service.confirm_borrow_return(db, OWNER_ACCOUNT, request_id=901, note="Returned")

  assert error.value.status_code == 409
  assert req.status == "approved" and req.ended_at is None and req.return_note is None
  assert db.rollback_count == 1 and db.commit_count == 0 and not db.added


def test_confirm_return_lost_claim_does_not_create_notification_event():
  db = _DB(caller=OWNER)
  db.existing_request = _return_request(
    return_requested_at=datetime(2030, 1, 1, tzinfo=timezone.utc)
  )
  db.confirm_claim = None
  events = []

  with pytest.raises(HTTPException) as error:
    service.confirm_borrow_return(
      db, OWNER_ACCOUNT, request_id=901, note=None, notification_events=events
    )

  assert error.value.status_code == 409
  assert events == []


def test_confirm_return_another_owners_request_is_404():
  other_vehicle = SimpleNamespace(**{**vars(VEHICLE), "owner_id": 99})
  db = _DB(vehicle=other_vehicle, caller=OWNER)
  db.existing_request = SimpleNamespace(
    request_id=901, borrower_id=70, vehicle_id=81, status="approved",
    return_requested_at=datetime(2030, 1, 1, tzinfo=timezone.utc),
  )
  with pytest.raises(HTTPException) as error:
    service.confirm_borrow_return(db, OWNER_ACCOUNT, request_id=901, note=None)
  assert error.value.status_code == 404


@pytest.mark.parametrize("existing, expected", [
  (None, 404),
  (_return_request(status_value="ended", return_requested_at=datetime(2030, 1, 1, tzinfo=timezone.utc)), 409),
  (_return_request(return_requested_at=None), 409),
])
def test_confirm_return_missing_or_ineligible_request_has_expected_status(existing, expected):
  db = _DB(caller=OWNER)
  db.existing_request = existing
  if existing is not None:
    db.confirm_claim = SimpleNamespace(ended_at=datetime(2030, 1, 2, tzinfo=timezone.utc))
  with pytest.raises(HTTPException) as error:
    service.confirm_borrow_return(db, OWNER_ACCOUNT, request_id=901, note=None)
  assert error.value.status_code == expected


def test_return_claim_and_confirm_lock_queries_compile_for_postgresql():
  lock_sql = _sql(service._vehicle_lock_statement(81))
  return_sql = _sql(service._build_return_request_claim_statement(901, 70))
  confirm_sql = _sql(service._build_confirm_return_claim_statement(901, 81, 80, return_note=None))
  assert lock_sql.endswith("FOR UPDATE") and "FROM vehicles" in lock_sql
  assert "vehicle_borrow_requests.return_requested_at IS NULL" in return_sql
  assert "vehicle_borrow_requests.status = 'approved'" in return_sql
  assert "RETURNING vehicle_borrow_requests.request_id" in return_sql
  assert "vehicle_borrow_requests.return_requested_at IS NOT NULL" in confirm_sql
  assert "vehicles.owner_id = 80" in confirm_sql
  assert "RETURNING vehicle_borrow_requests.request_id" in confirm_sql


@pytest.mark.parametrize("body", [{}, {"note": None}, {"note": "x" * 255}])
def test_confirm_return_body_validation_and_optional_body(body):
  payload = BorrowRequestReturnConfirmed.model_validate(body)
  assert payload.note is None if body != {"note": "x" * 255} else len(payload.note) == 255


@pytest.mark.parametrize("body", [{"note": "   "}, {"note": "x" * 256}])
def test_confirm_return_body_validation_rejects_blank_and_oversized_notes(body):
  with pytest.raises(Exception):
    BorrowRequestReturnConfirmed.model_validate(body)


def test_confirm_return_body_trims_note():
  assert BorrowRequestReturnConfirmed.model_validate({"note": "  Good  "}).note == "Good"


@pytest.mark.parametrize(
  ("path", "service_name", "error_status"),
  [
    ("/borrowing/requests/901/return", "request_borrow_return", 404),
    ("/borrowing/requests/901/return", "request_borrow_return", 409),
    ("/borrowing/requests/901/confirm-return", "confirm_borrow_return", 404),
    ("/borrowing/requests/901/confirm-return", "confirm_borrow_return", 409),
  ],
)
def test_return_routes_propagate_service_404_and_409(monkeypatch, path, service_name, error_status):
  from app.routers import borrowing

  def fail(*_args, **_kwargs):
    raise HTTPException(status_code=error_status, detail="return flow conflict")

  monkeypatch.setattr(borrowing, service_name, fail)
  response = _request(_app(object()), "POST", path)
  assert response.status_code == error_status

