import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql.dml import Update

from app.core.exceptions import register_exception_handlers
from app.core.permissions import require_approved_driver
from app.database import get_db
from app.enums import AccountRole, AccountStatus, AuditAction
from app.models.audit_log import AuditLog
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.models.vehicle_borrow_request import VehicleBorrowRequest
from app.routers.borrowing import router
from app.schemas.borrow_request import BorrowRequestDecision, BorrowRequestReject
from app.services import borrow_requests as service


OWNER_ACCOUNT = SimpleNamespace(account_id=10, role=AccountRole.DRIVER)
OWNER = SimpleNamespace(user_id=100, account_id=10)
BORROWER = SimpleNamespace(user_id=200, account_id=20, application_status="approved")
VEHICLE = SimpleNamespace(
  vehicle_id=300, owner_id=100, is_listed_for_borrow=True, verification_status="verified",
)
REQUEST = SimpleNamespace(request_id=400, vehicle_id=300, borrower_id=200, status="pending")
NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


class Result:
  def __init__(self, *, row=None, rows=None, scalar=None):
    self.row = row
    self.rows = rows or []
    self.scalar = scalar

  def first(self):
    return self.row

  def scalars(self):
    return self

  def all(self):
    return self.rows

  def mappings(self):
    return self

  def scalar_one(self):
    return self.scalar

  def scalar_one_or_none(self):
    return self.scalar


class ReviewDB:
  def __init__(self, *, claim=True, auto_ids=(), fail_flush=False, vehicle=None):
    self.claim = claim
    self.auto_ids = list(auto_ids)
    self.scalar_values = iter((AccountStatus.ACTIVE, False, False, AccountStatus.ACTIVE, False, False))
    self.added = []
    self.fail_flush = fail_flush
    self.commits = 0
    self.rollbacks = 0
    self.vehicle = vehicle or VEHICLE
    self.before_listed = self.vehicle.is_listed_for_borrow

  def execute(self, statement):
    sql = str(statement)
    if isinstance(statement, Update) and statement.table.name == "vehicle_borrow_requests":
      if len(statement._where_criteria) > 2:
        return Result(rows=[
          {"request_id": request_id, "borrower_id": request_id + 1000}
          for request_id in self.auto_ids
        ])
      if self.claim:
        return Result(row=SimpleNamespace(request_id=400, decided_at=NOW))
      return Result(row=None)
    if "SELECT" in sql:
      return Result(scalar=next(self.scalar_values))
    raise AssertionError(sql)

  def add(self, row):
    assert isinstance(row, (AuditLog, VehicleBorrowerAssignment))
    self.added.append(row)

  def flush(self):
    if self.fail_flush:
      raise IntegrityError("insert", {}, RuntimeError("unique assignment conflict"))

  def commit(self):
    self.commits += 1
    if self.fail_flush:
      raise IntegrityError("commit flush", {}, RuntimeError("unique assignment conflict"))

  def rollback(self):
    self.rollbacks += 1
    self.vehicle.is_listed_for_borrow = self.before_listed
    self.added.clear()


def _review_context(monkeypatch, *, request=None):
  owner = SimpleNamespace(user_id=OWNER.user_id, account_id=OWNER.account_id)
  vehicle = SimpleNamespace(**vars(VEHICLE))
  borrower = SimpleNamespace(**vars(BORROWER))
  current_request = request or SimpleNamespace(**vars(REQUEST))
  monkeypatch.setattr(service, "_review_request_context", lambda *_args: (owner, current_request))
  monkeypatch.setattr(service, "_find_owned_request", lambda *_args: current_request)
  monkeypatch.setattr(service, "_lock_review_vehicle", lambda *_args: vehicle)
  monkeypatch.setattr(service, "_lock_review_borrower", lambda *_args: borrower)
  return vehicle


def _app(db, owner=OWNER_ACCOUNT):
  app = FastAPI()
  app.include_router(router, prefix="/borrowing")
  register_exception_handlers(app)
  app.dependency_overrides[get_db] = lambda: db
  app.dependency_overrides[require_approved_driver] = lambda: owner
  return app


def _request(app, method, path, **kwargs):
  async def send():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test.local") as client:
      return await client.request(method, path, **kwargs)

  import fastapi.dependencies.utils
  import fastapi.routing
  import starlette.concurrency
  modules = (fastapi.dependencies.utils, fastapi.routing, starlette.concurrency)
  originals = [(module, module.run_in_threadpool) for module in modules]

  async def inline(function, *args, **kwargs):
    return function(*args, **kwargs)

  try:
    for module in modules:
      module.run_in_threadpool = inline
    return asyncio.run(send())
  finally:
    for module, original in originals:
      module.run_in_threadpool = original


def test_decision_schemas_trim_and_validate_optional_and_required_messages():
  assert BorrowRequestDecision.model_validate({"owner_message": "  okay  "}).owner_message == "okay"
  assert BorrowRequestDecision.model_validate({}).owner_message is None
  assert BorrowRequestReject.model_validate({"owner_message": "  no  "}).owner_message == "no"
  for schema, data in (
    (BorrowRequestDecision, {"owner_message": "  "}),
    (BorrowRequestDecision, {"owner_message": "x" * 256}),
    (BorrowRequestReject, {}),
    (BorrowRequestReject, {"owner_message": "   "}),
    (BorrowRequestReject, {"owner_message": "x" * 256}),
  ):
    with pytest.raises(Exception):
      schema.model_validate(data)


def test_approve_claims_auto_rejects_assigns_unlists_and_audits_every_action(monkeypatch):
  vehicle = _review_context(monkeypatch)
  db = ReviewDB(auto_ids=(401, 402), vehicle=vehicle)
  events = []
  response = service.approve_borrow_request(
    db, OWNER_ACCOUNT, request_id=400, owner_message="Welcome aboard",
    notification_events=events,
  )
  assert response.model_dump() == {"request_id": 400, "status": "approved", "decided_at": NOW}
  assert vehicle.is_listed_for_borrow is False
  assignments = [row for row in db.added if isinstance(row, VehicleBorrowerAssignment)]
  audits = [row for row in db.added if isinstance(row, AuditLog)]
  assert len(assignments) == 1
  assert (assignments[0].vehicle_id, assignments[0].borrower_id, assignments[0].request_id) == (300, 200, 400)
  assert [row.details for row in audits] == [
    "Borrow request approved",
    "Borrow request auto-rejected after another request was approved",
    "Borrow request auto-rejected after another request was approved",
  ]
  assert all("message" not in row.context for row in audits)
  assert db.commits == 1 and db.rollbacks == 0
  assert events == [
    {
      "recipient_user_id": 200,
      "recipient_vehicle_id": None,
      "request_id": 400,
      "message": "Your vehicle borrow request was approved.",
    },
    {
      "recipient_user_id": 1401,
      "recipient_vehicle_id": None,
      "request_id": 401,
      "message": "Your vehicle borrow request was declined because another request was approved.",
    },
    {
      "recipient_user_id": 1402,
      "recipient_vehicle_id": None,
      "request_id": 402,
      "message": "Your vehicle borrow request was declined because another request was approved.",
    },
  ]


def test_reject_claims_with_database_time_and_adds_one_static_audit(monkeypatch):
  _review_context(monkeypatch)
  db = ReviewDB()
  events = []
  response = service.reject_borrow_request(
    db, OWNER_ACCOUNT, request_id=400, owner_message="Not available",
    notification_events=events,
  )
  assert response.model_dump() == {"request_id": 400, "status": "rejected", "decided_at": NOW}
  assert len(db.added) == 1 and isinstance(db.added[0], AuditLog)
  assert db.added[0].details == "Borrow request rejected"
  assert db.commits == 1
  assert events == [{
    "recipient_user_id": 200,
    "recipient_vehicle_id": None,
    "request_id": 400,
    "message": "Your vehicle borrow request was rejected.",
  }]


@pytest.mark.parametrize("mode", ["lost_claim", "integrity"])
def test_reject_failure_rolls_back_claim_and_audit(monkeypatch, mode):
  _review_context(monkeypatch)
  db = ReviewDB(claim=mode != "lost_claim", fail_flush=mode == "integrity")
  events = []
  with pytest.raises(HTTPException) as error:
    service.reject_borrow_request(
      db, OWNER_ACCOUNT, request_id=400, owner_message="Declined",
      notification_events=events,
    )
  assert error.value.status_code == 409
  assert db.rollbacks == 1 and db.commits == (1 if mode == "integrity" else 0) and db.added == []
  assert events == []


@pytest.mark.parametrize("mode", ["lost_claim", "integrity"])
def test_approve_failure_rolls_back_assignment_auto_reject_unlist_and_audits(monkeypatch, mode):
  vehicle = _review_context(monkeypatch)
  db = ReviewDB(
    claim=mode != "lost_claim",
    auto_ids=(401,),
    fail_flush=mode == "integrity",
    vehicle=vehicle,
  )
  if mode == "lost_claim":
    db.claim = False
  events = []
  with pytest.raises(HTTPException) as error:
    service.approve_borrow_request(
      db, OWNER_ACCOUNT, request_id=400, owner_message=None,
      notification_events=events,
    )
  assert error.value.status_code == 409
  assert db.rollbacks == 1 and db.commits == 0 and db.added == []
  assert vehicle.is_listed_for_borrow is True
  assert events == []


@pytest.mark.parametrize("request_status", ["approved", "rejected", "cancelled"])
def test_review_of_nonpending_request_returns_409(monkeypatch, request_status):
  request = SimpleNamespace(
    request_id=400, vehicle_id=300, borrower_id=200, status=request_status,
  )
  _review_context(monkeypatch, request=request)
  db = ReviewDB()
  with pytest.raises(HTTPException) as error:
    service.approve_borrow_request(db, OWNER_ACCOUNT, request_id=400, owner_message=None)
  assert error.value.status_code == 409
  assert db.added == [] and db.commits == 0


@pytest.mark.parametrize("request_status", ["approved", "rejected", "cancelled"])
def test_reject_of_nonpending_request_returns_409_without_audit(monkeypatch, request_status):
  request = SimpleNamespace(
    request_id=400, vehicle_id=300, borrower_id=200, status=request_status,
  )
  _review_context(monkeypatch, request=request)
  db = ReviewDB(claim=False)
  with pytest.raises(HTTPException) as error:
    service.reject_borrow_request(db, OWNER_ACCOUNT, request_id=400, owner_message="Declined")
  assert error.value.status_code == 409
  assert db.rollbacks == 1 and db.added == [] and db.commits == 0


def test_review_lock_statements_refresh_existing_objects_and_compile_in_order():
  create_vehicle_sql = str(service._vehicle_lock_statement(301).compile(
    dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
  ))
  assert create_vehicle_sql.endswith("FOR UPDATE") and "vehicles.vehicle_id = 301" in create_vehicle_sql
  assert service._vehicle_lock_statement(301)._execution_options["populate_existing"] is True
  vehicle_sql = str(service._vehicle_review_lock_statement(300).compile(
    dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
  ))
  borrower_sql = str(service._borrower_lock_statement(20).compile(
    dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
  ))
  assert vehicle_sql.endswith("FOR UPDATE") and "vehicles.vehicle_id = 300" in vehicle_sql
  assert borrower_sql.endswith("FOR UPDATE") and "users.account_id = 20" in borrower_sql
  assert service._vehicle_review_lock_statement(300)._execution_options["populate_existing"] is True
  assert service._borrower_lock_statement(20)._execution_options["populate_existing"] is True
  review_borrower_sql = str(service._borrower_user_lock_statement(200).compile(
    dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
  ))
  assert review_borrower_sql.endswith("FOR UPDATE") and "users.user_id = 200" in review_borrower_sql
  assert service._borrower_user_lock_statement(200)._execution_options["populate_existing"] is True


def test_claim_and_auto_reject_use_database_clock_and_store_each_message():
  claim = str(service._build_borrow_request_claim_statement(
    400, decision="approved", owner_message="Welcome",
  ).compile(dialect=postgresql.dialect()))
  reject = str(service._build_borrow_request_claim_statement(
    401, decision="rejected", owner_message="Declined",
  ).compile(dialect=postgresql.dialect()))
  auto_reject = str(service._build_auto_reject_requests_statement(300, 400).compile(
    dialect=postgresql.dialect()
  ))
  for statement in (claim, reject, auto_reject):
    assert "now()" in statement
    assert "decided_at" in statement
  assert "owner_message" in claim and "owner_message" in reject
  assert service.BORROW_AUTO_REJECT_MESSAGE == "Another request was approved for this vehicle."


def test_approve_and_reject_routes_serialize_response_models(monkeypatch):
  import app.routers.borrowing as borrowing
  from app.schemas.borrow_request import BorrowRequestDecisionResponse

  monkeypatch.setattr(borrowing, "approve_borrow_request", lambda *_args, **_kwargs: BorrowRequestDecisionResponse(
    request_id=400, status="approved", decided_at=NOW,
  ))
  monkeypatch.setattr(borrowing, "reject_borrow_request", lambda *_args, **_kwargs: BorrowRequestDecisionResponse(
    request_id=400, status="rejected", decided_at=NOW,
  ))
  app = _app(object())
  approved = _request(app, "POST", "/borrowing/requests/400/approve", json={})
  approved_without_body = _request(app, "POST", "/borrowing/requests/400/approve")
  rejected = _request(app, "POST", "/borrowing/requests/400/reject", json={"owner_message": "Declined"})
  assert approved.status_code == 200 and approved.json()["status"] == "approved"
  assert approved_without_body.status_code == 200
  assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"
  assert set(approved.json()) == {"request_id", "status", "decided_at"}
  assert set(rejected.json()) == {"request_id", "status", "decided_at"}


@pytest.mark.parametrize(
  ("path", "payload"),
  [
    ("/borrowing/requests/400/approve", {"owner_message": " "}),
    ("/borrowing/requests/400/approve", {"owner_message": "x" * 256}),
    ("/borrowing/requests/400/reject", {}),
    ("/borrowing/requests/400/reject", {"owner_message": "  "}),
    ("/borrowing/requests/400/reject", {"owner_message": "x" * 256}),
  ],
)
def test_decision_routes_reject_invalid_owner_messages_with_422(path, payload):
  response = _request(_app(object()), "POST", path, json=payload)
  assert response.status_code == 422
