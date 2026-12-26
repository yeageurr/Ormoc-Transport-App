import asyncio
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.dependencies.utils import request_params_to_args
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import Update, func, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import BindParameter

from app.core.permissions import _require_approved_driver_profile, _resolve_current_account, get_current_account, require_role
from app.core.exceptions import register_exception_handlers
from app.database import get_db
from app.enums import AccountRole, AccountStatus, AuditAction
from app.main import app
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.routers import accounts as accounts_router
from app.routers import users as users_router
from app.routers.driver_applications_admin import router as driver_applications_admin_router
from app.schemas.driver_application_admin import DriverApplicationRejectRequest
from app.schemas.user import DriverAdminResponse
from app.services.driver_application_resubmit import resubmit_driver_application
from app.services.driver_applications_admin import (
  DRIVER_APPLICATION_NOT_FOUND,
  DRIVER_APPLICATION_NOT_PENDING,
  _build_driver_application_lookup_query,
  _build_driver_applications_query,
  approve_driver_application,
  build_review_claim_statement,
  get_driver_application,
  list_driver_applications,
  reject_driver_application,
)
from app.services import license_photo_storage
from starlette.datastructures import QueryParams


ADMIN_ID = 801
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)

actual_routes_app = FastAPI()
actual_routes_app.include_router(accounts_router.router, prefix="/accounts")
actual_routes_app.include_router(
  driver_applications_admin_router,
  prefix="/admin/driver-applications",
)
actual_routes_app.include_router(users_router.router, prefix="/users")
register_exception_handlers(actual_routes_app)


def make_pair(*, status="pending", user_id=41, driver_id="DRV-0041", submitted_at=None, role=AccountRole.DRIVER):
  account = Account(
    account_id=ADMIN_ID + user_id,
    account_code=f"AC{user_id:08d}",
    username=f"driver.{user_id}",
    email=f"driver{user_id}@example.com",
    password_hash="hash-not-returned",
    role=role,
    status=AccountStatus.ACTIVE,
    must_change_password=False,
    created_on=NOW,
    last_login=NOW,
  )
  user = User(
    user_id=user_id,
    driver_id=driver_id,
    account_id=account.account_id,
    first_name=f"First{user_id}",
    last_name=f"Last{user_id}",
    contact_number=f"09{user_id:09d}",
    email=f"driver{user_id}@example.com",
    license_num=f"LIC{user_id:010d}"[:13],
    license_expiry=NOW + timedelta(days=365),
    application_status=status,
    submitted_at=submitted_at if submitted_at is not None else NOW,
    last_followup_at=NOW - timedelta(minutes=5),
    reviewed_at=NOW - timedelta(days=1) if status != "pending" else None,
    reviewed_by=99 if status != "pending" else None,
    rejection_reason="prior reason" if status == "rejected" else None,
  )
  user.account = account
  return account, user


def _value(expression):
  value = getattr(expression, "value", expression)
  return value


class FakeResult:
  def __init__(self, value=None):
    self.value = value

  def scalar_one_or_none(self):
    return self.value


class FakeQuery:
  def __init__(self, db, model):
    self.db = db
    self.model = model
    self.conditions = []
    self.skip = 0
    self.take = None

  def join(self, *_args, **_kwargs):
    return self

  def options(self, *_args, **_kwargs):
    return self

  def filter(self, *conditions):
    self.conditions.extend(conditions)
    return self

  def order_by(self, *_args):
    return self

  def offset(self, value):
    self.skip = value
    return self

  def limit(self, value):
    self.take = value
    return self

  def _rows(self):
    rows = self.db.users if self.model is User else self.db.accounts
    result = []
    for row in rows:
      if all(self._matches(row, condition) for condition in self.conditions):
        result.append(row)
    if self.model is User:
      result.sort(key=lambda item: (item.submitted_at is None, item.submitted_at or NOW, item.user_id))
    return result

  def _matches(self, row, condition):
    left = condition.left
    is_lower = getattr(left, "name", None) == "lower"
    if is_lower:
      left = next(iter(left.clauses))
    key = getattr(left, "key", None)
    table = getattr(getattr(left, "table", None), "name", None)
    operator = getattr(getattr(condition, "operator", None), "__name__", "eq")
    expected = _value(condition.right)
    if is_lower and isinstance(expected, str):
      expected = expected.lower()
    if table == "accounts" and self.model is User:
      account = next((item for item in self.db.accounts if item.account_id == row.account_id), None)
      actual = getattr(account, key, None)
    else:
      actual = getattr(row, key, None)
    if operator in ("ne", "neq"):
      return actual != expected
    return actual == expected

  def first(self):
    rows = self._rows()
    return rows[0] if rows else None

  def all(self):
    rows = self._rows()[self.skip:]
    return rows if self.take is None else rows[:self.take]

  def count(self):
    return len(self._rows())


class FakeDB:
  def __init__(self, pairs, *, fail_commit=False, fail_add=False):
    self.accounts = [pair[0] for pair in pairs]
    self.users = [pair[1] for pair in pairs]
    self.audit_rows = []
    self.database_now = NOW
    self.fail_commit = fail_commit
    self.fail_add = fail_add
    self._snapshots = {}
    self._audit_length = 0
    self.commit_count = 0
    self.rollback_count = 0

  def query(self, model):
    return FakeQuery(self, model)

  def execute(self, statement):
    assert isinstance(statement, Update)
    assert statement.table.name == "users"
    user = self.users[0] if self.users else None
    required_status = next(
      (
        _value(condition.right)
        for condition in statement._where_criteria
        if getattr(condition.left, "key", None) == "application_status"
      ),
      None,
    )
    if user is None or user.application_status != required_status:
      return FakeResult(None)
    values = {}
    for column, expression in statement._values.items():
      key = getattr(column, "key", str(column))
      if isinstance(expression, BindParameter):
        value = expression.value
      elif getattr(expression, "name", None) == "now":
        value = self.database_now
      else:
        value = expression
      values[key] = value
    self._snapshots[user.user_id] = {
      column.key: getattr(user, column.key)
      for column in User.__table__.columns
    }
    self._audit_length = len(self.audit_rows)
    for key, value in values.items():
      setattr(user, key, value)
    return FakeResult(user.user_id)

  def add(self, row):
    assert isinstance(row, AuditLog)
    if self.fail_add:
      raise RuntimeError("simulated audit insert failure")
    self.audit_rows.append(row)

  def commit(self):
    if self.fail_commit:
      raise RuntimeError("simulated audit insert/commit failure")
    self.commit_count += 1
    self._snapshots.clear()

  def rollback(self):
    self.rollback_count += 1
    for user_id, snapshot in self._snapshots.items():
      user = next((row for row in self.users if row.user_id == user_id), None)
      if user is not None:
        for key, value in snapshot.items():
          setattr(user, key, value)
    del self.audit_rows[self._audit_length:]
    self._snapshots.clear()


def actual_route_request(method, path, *, db, account=None, json_body=None, form_body=None, files=None):
  """Call a registered route through ASGI while overriding all DB access."""
  original_overrides = actual_routes_app.dependency_overrides.copy()
  actual_routes_app.dependency_overrides[get_db] = lambda: db
  if account is not None:
    actual_routes_app.dependency_overrides[get_current_account] = lambda: account

  async def send():
    transport = httpx.ASGITransport(app=actual_routes_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test.local") as client:
      request_options = {}
      if json_body is not None:
        request_options["json"] = json_body
      if form_body is not None:
        request_options["data"] = form_body
      if files is not None:
        request_options["files"] = files
      return await client.request(
        method,
        path,
        headers={"Authorization": "Bearer test-account-token"} if account is not None else None,
        **request_options,
      )

  # This environment's AnyIO worker pool does not wake sync endpoints under
  # ASGITransport. Execute sync FastAPI callables inline for these fake-only
  # tests; route registration, dependency resolution, validation and handlers
  # still run through the ASGI application.
  import fastapi.dependencies.utils
  import fastapi.routing
  import starlette.concurrency

  async def run_sync_inline(function, *args, **kwargs):
    return function(*args, **kwargs)

  patched_functions = (
    (fastapi.dependencies.utils, "run_in_threadpool"),
    (fastapi.routing, "run_in_threadpool"),
    (starlette.concurrency, "run_in_threadpool"),
  )
  original_functions = [(module, name, getattr(module, name)) for module, name in patched_functions]
  try:
    for module, name in patched_functions:
      setattr(module, name, run_sync_inline)
    return asyncio.run(send())
  finally:
    for module, name, original in original_functions:
      setattr(module, name, original)
    actual_routes_app.dependency_overrides.clear()
    actual_routes_app.dependency_overrides.update(original_overrides)


def test_review_claim_is_guarded_by_pending_status_and_returns_user_id():
  statement = build_review_claim_statement(41, 801, "approved", None)
  sql = str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
  assert "application_status = 'pending'" in sql
  assert "RETURNING users.user_id" in sql
  assert "reviewed_by=801" in sql
  assert "reviewed_at=now()" in sql


def _compiled_postgresql(query):
  return str(query.statement.compile(dialect=postgresql.dialect()))


def test_driver_application_list_queries_compile_with_account_onclause_and_filters():
  # An unbound real SQLAlchemy Session builds the production Query without connecting.
  with Session() as db:
    variants = [
      (None, None),
      ("pending", None),
      (None, "DRV-0041"),
      ("rejected", "DRV-0042"),
    ]
    for status_filter, driver_id in variants:
      query = _build_driver_applications_query(
        db,
        status_filter=status_filter,
        driver_id=driver_id,
      )
      sql = _compiled_postgresql(query)
      count_sql = str(
        select(func.count())
        .select_from(query.statement.subquery())
        .compile(dialect=postgresql.dialect())
      )
      assert "JOIN accounts ON users.account_id = accounts.account_id" in sql
      assert "JOIN accounts ON users.account_id = accounts.account_id" in count_sql
      assert "accounts.role" in sql
      if status_filter is not None:
        assert "users.application_status" in sql
      if driver_id is not None:
        assert "users.driver_id" in sql


def test_driver_application_detail_and_review_lookup_query_compiles_with_account_onclause():
  with Session() as db:
    # get_driver_application and _require_driver_applicant share this exact builder.
    query = _build_driver_application_lookup_query(db, 41)
    sql = _compiled_postgresql(query)
  assert "JOIN accounts ON users.account_id = accounts.account_id" in sql
  assert "users.user_id" in sql
  assert "accounts.role" in sql


@pytest.mark.parametrize("application_status", [None, "pending", "approved", "rejected"])
def test_accounts_drivers_query_compiles_with_account_onclause_and_status_filter(application_status):
  with Session() as db:
    query = accounts_router._build_admin_drivers_query(db, application_status)
    sql = _compiled_postgresql(query)
  assert "JOIN accounts ON users.account_id = accounts.account_id" in sql
  assert "accounts.role" in sql
  if application_status is not None:
    assert "users.application_status" in sql


def test_accounts_portal_users_query_compiles_with_account_onclause():
  with Session() as db:
    query = accounts_router._build_portal_users_query(db)
    sql = _compiled_postgresql(query)
  assert "JOIN accounts ON users.account_id = accounts.account_id" in sql
  assert "accounts.role" in sql


@pytest.mark.parametrize("decision,expected", [("approved", "approved"), ("rejected", "rejected")])
def test_pending_application_review_success_is_atomic_and_audited(decision, expected):
  account, user = make_pair()
  db = FakeDB([(account, user)])
  before_password = account.password_hash
  before_account_status = account.status
  if decision == "approved":
    response = approve_driver_application(db, user_id=user.user_id, admin_account_id=ADMIN_ID)
  else:
    response = reject_driver_application(
      db, user_id=user.user_id, admin_account_id=ADMIN_ID, reason="Please correct the license image."
    )
  assert response.model_dump() == {"user_id": user.user_id, "application_status": expected}
  assert user.application_status == expected
  assert user.reviewed_by == ADMIN_ID
  assert user.reviewed_at == NOW
  assert user.last_followup_at == NOW - timedelta(minutes=5)
  assert user.submitted_at == NOW
  assert account.status == before_account_status
  assert account.password_hash == before_password
  assert db.commit_count == 1
  assert len(db.audit_rows) == 1
  audit = db.audit_rows[0]
  assert audit.actor_id == ADMIN_ID
  assert audit.actor_type == "account"
  assert audit.action == AuditAction.UPDATE
  assert audit.target_table == "users" and audit.target_id == user.user_id
  assert audit.details == ("Driver application approved" if expected == "approved" else "Driver application rejected")
  assert audit.context == {"admin_account_id": ADMIN_ID, "user_id": user.user_id}
  assert "Please correct" not in audit.details
  assert all(isinstance(value, int) for value in audit.context.values())
  assert user.rejection_reason == ("Please correct the license image." if expected == "rejected" else None)


def test_rejection_reason_accepts_500_characters_and_trims():
  reason = "R" * 500
  assert DriverApplicationRejectRequest(reason=f" {reason} ").reason == reason


def test_rejection_reason_501_characters_and_blank_are_rejected():
  with pytest.raises(ValueError):
    DriverApplicationRejectRequest(reason="R" * 501)
  with pytest.raises(ValueError):
    DriverApplicationRejectRequest(reason="   ")


@pytest.mark.parametrize("state", ["approved", "rejected"])
def test_non_pending_review_returns_409_without_writes(state):
  account, user = make_pair(status=state)
  db = FakeDB([(account, user)])
  with pytest.raises(HTTPException) as error:
    approve_driver_application(db, user_id=user.user_id, admin_account_id=ADMIN_ID)
  assert error.value.status_code == 409
  assert error.value.detail == DRIVER_APPLICATION_NOT_PENDING
  assert db.commit_count == 0 and db.audit_rows == []


@pytest.mark.parametrize("state", ["approved", "rejected"])
def test_rejecting_already_reviewed_application_returns_409_without_audit(state):
  account, user = make_pair(status=state, user_id=75)
  db = FakeDB([(account, user)])
  with pytest.raises(HTTPException) as error:
    reject_driver_application(
      db,
      user_id=user.user_id,
      admin_account_id=ADMIN_ID,
      reason="A second review is not allowed",
    )
  assert error.value.status_code == 409
  assert error.value.detail == DRIVER_APPLICATION_NOT_PENDING
  assert db.commit_count == 0
  assert db.audit_rows == []


@pytest.mark.parametrize("pairs", [[], [make_pair(role=AccountRole.ADMIN)]])
def test_unknown_or_non_driver_application_returns_404(pairs):
  db = FakeDB(pairs)
  with pytest.raises(HTTPException) as error:
    get_driver_application(db, 41)
  assert error.value.status_code == 404
  assert error.value.detail == DRIVER_APPLICATION_NOT_FOUND


@pytest.mark.parametrize(
  "method,path_suffix,body",
  [
    ("GET", "", None),
    ("POST", "/approve", None),
    ("POST", "/reject", {"reason": "Not eligible"}),
  ],
)
def test_unknown_and_non_driver_ids_have_same_404_on_detail_approve_and_reject(
  method, path_suffix, body
):
  admin, _ = make_pair(user_id=72, role=AccountRole.ADMIN)
  paths = [
    ("/admin/driver-applications/987654", FakeDB([])),
    (
      "/admin/driver-applications/73",
      FakeDB([make_pair(user_id=73, role=AccountRole.ADMIN)]),
    ),
  ]
  for base_path, db in paths:
    path = base_path + path_suffix
    response = actual_route_request(method, path, db=db, account=admin, json_body=body)
    assert response.status_code == 404
    assert response.json()["error"]["message"] == DRIVER_APPLICATION_NOT_FOUND


def test_failed_commit_rolls_back_review_status_and_audit_together():
  account, user = make_pair()
  db = FakeDB([(account, user)], fail_commit=True)
  original = {column.key: getattr(user, column.key) for column in User.__table__.columns}
  with pytest.raises(RuntimeError, match="simulated"):
    approve_driver_application(db, user_id=user.user_id, admin_account_id=ADMIN_ID)
  assert {column.key: getattr(user, column.key) for column in User.__table__.columns} == original
  assert db.audit_rows == []
  assert db.rollback_count == 1


@pytest.mark.parametrize("decision", ["approved", "rejected"])
@pytest.mark.parametrize("failure", ["commit", "audit_add"])
def test_approve_and_reject_failures_rollback_user_review_fields_and_audit(decision, failure):
  account, user = make_pair(user_id=74)
  user.rejection_reason = "Previous rejection kept until a successful decision"
  before = {
    field: getattr(user, field)
    for field in ("application_status", "reviewed_by", "reviewed_at", "rejection_reason")
  }
  db = FakeDB(
    [(account, user)],
    fail_commit=failure == "commit",
    fail_add=failure == "audit_add",
  )
  action = (
    lambda: approve_driver_application(db, user_id=user.user_id, admin_account_id=ADMIN_ID)
    if decision == "approved"
    else reject_driver_application(
      db,
      user_id=user.user_id,
      admin_account_id=ADMIN_ID,
      reason="Changed license image",
    )
  )
  with pytest.raises(RuntimeError, match="simulated audit"):
    action()
  assert {
    field: getattr(user, field)
    for field in ("application_status", "reviewed_by", "reviewed_at", "rejection_reason")
  } == before
  assert db.audit_rows == []
  assert db.rollback_count == 1


def test_approved_review_passes_gate_and_rejected_review_can_resubmit():
  admin_account, approved_user = make_pair(user_id=51)
  approved_db = FakeDB([(admin_account, approved_user)])
  approve_driver_application(approved_db, user_id=approved_user.user_id, admin_account_id=ADMIN_ID)
  _require_approved_driver_profile(approved_db, admin_account)

  rejected_account, rejected_user = make_pair(user_id=52)
  rejected_user.application_status = "rejected"
  rejected_user.reviewed_by = ADMIN_ID
  rejected_user.reviewed_at = NOW
  rejected_user.rejection_reason = "Fix document"
  rejected_db = FakeDB([(rejected_account, rejected_user)])
  result = resubmit_driver_application(
    rejected_db,
    rejected_account,
    __import__("app.schemas.user", fromlist=["DriverApplicationResubmitRequest"]).DriverApplicationResubmitRequest(),
  )
  assert result.application_status == "pending"
  assert rejected_user.application_status == "pending"


def test_approve_clears_existing_rejection_reason_on_resubmitted_pending_application():
  admin, user = make_pair(user_id=53, submitted_at=NOW)
  user.rejection_reason = "Previous rejection text retained during resubmission"
  db = FakeDB([(admin, user)])
  approve_driver_application(db, user_id=user.user_id, admin_account_id=ADMIN_ID)
  assert user.application_status == "approved"
  assert user.rejection_reason is None


def test_reject_route_stores_reason_trimmed_from_padded_request_body():
  admin, _ = make_pair(user_id=55, role=AccountRole.ADMIN)
  driver, user = make_pair(user_id=54)
  db = FakeDB([(driver, user)])
  response = actual_route_request(
    "POST",
    f"/admin/driver-applications/{user.user_id}/reject",
    db=db,
    account=admin,
    json_body={"reason": "  Please correct the license photo.  \n"},
  )
  assert response.status_code == 200
  assert response.json() == {"user_id": user.user_id, "application_status": "rejected"}
  assert user.rejection_reason == "Please correct the license photo."


def test_list_defaults_to_all_statuses_and_supports_status_driver_id_and_pagination():
  pairs = [
    make_pair(user_id=61, driver_id="DRV-0061", status="pending", submitted_at=NOW - timedelta(days=3)),
    make_pair(user_id=62, driver_id="DRV-0062", status="approved", submitted_at=NOW - timedelta(days=2)),
    make_pair(user_id=63, driver_id="DRV-0063", status="rejected", submitted_at=NOW - timedelta(days=1)),
  ]
  db = FakeDB(pairs)
  all_statuses = list_driver_applications(db, status_filter=None, driver_id=None, page=1, limit=2)
  assert all_statuses.total == 3
  assert [item.user_id for item in all_statuses.items] == [61, 62]
  assert all_statuses.items[0].driver_id == "DRV-0061"

  matched = list_driver_applications(db, status_filter="approved", driver_id="DRV-0062", page=1, limit=50)
  assert matched.total == 1
  assert [(item.user_id, item.driver_id) for item in matched.items] == [(62, "DRV-0062")]

  no_match = list_driver_applications(db, status_filter=None, driver_id="NO-SUCH-DRIVER", page=1, limit=50)
  assert no_match.total == 0 and no_match.items == []


def test_list_and_detail_review_items_include_both_ids_and_only_review_fields():
  account, user = make_pair(user_id=71, driver_id="PUBLIC-71", status="rejected")
  db = FakeDB([(account, user)])
  listed = list_driver_applications(db, status_filter=None, driver_id=None, page=1, limit=50).items[0]
  detail = get_driver_application(db, user.user_id)
  expected = {
    "user_id", "driver_id", "first_name", "last_name", "contact_number", "email",
    "license_num", "license_expiry", "application_status", "submitted_at",
    "last_followup_at", "reviewed_at", "rejection_reason",
  }
  assert set(listed.model_dump()) == expected
  assert set(detail.model_dump()) == expected | {"has_license_photo", "has_selfie"}
  assert (listed.user_id, listed.driver_id) == (user.user_id, user.driver_id)
  assert (detail.user_id, detail.driver_id) == (user.user_id, user.driver_id)
  assert detail.has_license_photo is False
  assert detail.has_selfie is False
  assert not {"password_hash", "access_token", "profile_photo_path", "license_photo_path"} & expected


def test_admin_application_detail_reports_photo_presence_without_path(monkeypatch):
  account, user = make_pair(user_id=72, status="rejected")
  user.license_photo_path = "private/object/path.jpg"
  detail = get_driver_application(FakeDB([(account, user)]), user.user_id)
  assert detail.has_license_photo is True
  assert "license_photo_path" not in detail.model_dump()


def test_admin_application_detail_reports_selfie_presence_without_path():
  _, user = make_pair(user_id=721, status="rejected")
  user.selfie_photo_path = "private/selfie.jpg"
  detail = get_driver_application(FakeDB([(user.account, user)]), user.user_id)
  assert detail.has_selfie is True
  assert "selfie_photo_path" not in detail.model_dump()


def test_admin_selfie_url_is_short_lived_and_no_store(monkeypatch):
  admin, _ = make_pair(user_id=731, role=AccountRole.ADMIN)
  _, user = make_pair(user_id=732, status="rejected")
  user.selfie_photo_path = "private/opaque-selfie.jpg"
  monkeypatch.setattr(
    license_photo_storage,
    "create_selfie_signed_url",
    lambda path, expires_in: "https://storage.invalid/selfie" if (path, expires_in) == ("private/opaque-selfie.jpg", 60) else None,
  )
  response = actual_route_request(
    "GET",
    f"/admin/driver-applications/{user.user_id}/selfie",
    db=FakeDB([(admin, admin), (user.account, user)]),
    account=admin,
  )
  assert response.status_code == 200
  assert response.json() == {"url": "https://storage.invalid/selfie", "expires_in": 60}
  assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("has_applicant", [False, True])
def test_admin_selfie_url_404s_for_non_applicant_or_missing_photo(has_applicant):
  admin, _ = make_pair(user_id=733, role=AccountRole.ADMIN)
  pairs = []
  if has_applicant:
    _, user = make_pair(user_id=734, status="pending")
    pairs.append((user.account, user))
    user_id = user.user_id
  else:
    user_id = 9999
  response = actual_route_request(
    "GET",
    f"/admin/driver-applications/{user_id}/selfie",
    db=FakeDB([(admin, admin), *pairs]),
    account=admin,
  )
  assert response.status_code == 404


def test_admin_selfie_storage_failure_is_sanitized(monkeypatch):
  admin, _ = make_pair(user_id=735, role=AccountRole.ADMIN)
  _, user = make_pair(user_id=736, status="pending")
  user.selfie_photo_path = "private/do-not-return.jpg"

  def fail_sign(*_args, **_kwargs):
    raise RuntimeError("secret provider response")

  monkeypatch.setattr(license_photo_storage, "create_selfie_signed_url", fail_sign)
  response = actual_route_request(
    "GET",
    f"/admin/driver-applications/{user.user_id}/selfie",
    db=FakeDB([(admin, admin), (user.account, user)]),
    account=admin,
  )
  assert response.status_code == 503
  assert "private/do-not-return.jpg" not in response.text
  assert "secret provider response" not in response.text


def test_admin_license_photo_url_is_short_lived_and_no_store(monkeypatch):
  admin, _ = make_pair(user_id=73, role=AccountRole.ADMIN)
  _, user = make_pair(user_id=74, status="rejected")
  user.license_photo_path = "private/opaque.jpg"
  monkeypatch.setattr(
    license_photo_storage,
    "create_license_photo_signed_url",
    lambda path, expires_in: "https://storage.invalid/signed" if (path, expires_in) == ("private/opaque.jpg", 60) else None,
  )

  response = actual_route_request(
    "GET",
    f"/admin/driver-applications/{user.user_id}/license-photo",
    db=FakeDB([(admin, admin), (user.account, user)]),
    account=admin,
  )
  assert response.status_code == 200
  assert response.json() == {"url": "https://storage.invalid/signed", "expires_in": 60}
  assert response.headers["cache-control"] == "no-store"


def test_json_resubmit_route_returns_401_without_credentials_and_403_to_admin():
  account, user = make_pair(user_id=75)
  unauthenticated = actual_route_request(
    "POST",
    "/users/me/application/resubmit",
    db=FakeDB([(account, user)]),
    json_body={},
  )
  assert unauthenticated.status_code == 401

  admin, _ = make_pair(user_id=76, role=AccountRole.ADMIN)
  forbidden = actual_route_request(
    "POST",
    "/users/me/application/resubmit",
    db=FakeDB([(admin, admin)]),
    account=admin,
    json_body={},
  )
  assert forbidden.status_code == 403


def test_multipart_resubmit_route_returns_401_without_credentials_and_403_to_admin():
  applicant_account, applicant = make_pair(user_id=78, status="rejected")
  unauthenticated = actual_route_request(
    "POST",
    "/users/me/application/resubmit-with-license-photo",
    db=FakeDB([(applicant_account, applicant)]),
    form_body={"username": "sample.driver"},
    files={"license_photo": ("photo.jpg", b"unused-fake-bytes", "image/jpeg")},
  )
  assert unauthenticated.status_code == 401

  admin, _ = make_pair(user_id=79, role=AccountRole.ADMIN)
  forbidden = actual_route_request(
    "POST",
    "/users/me/application/resubmit-with-license-photo",
    db=FakeDB([(admin, admin)]),
    account=admin,
    form_body={"username": "sample.driver"},
    files={"license_photo": ("photo.jpg", b"unused-fake-bytes", "image/jpeg")},
  )
  assert forbidden.status_code == 403


def test_admin_users_list_response_adds_application_status_only_to_admin_schema():
  assert "application_status" in DriverAdminResponse.model_fields
  assert "application_status" not in __import__("app.schemas.user", fromlist=["UserResponse"]).UserResponse.model_fields


def test_rejection_reason_model_length_and_migration_upgrade_match(monkeypatch):
  assert User.__table__.c.rejection_reason.type.length == 500
  migration_path = Path(__file__).parents[1] / "alembic" / "versions" / "a9d2f4c6b8e1_expand_driver_rejection_reason.py"
  spec = importlib.util.spec_from_file_location("driver_rejection_reason_migration", migration_path)
  migration = importlib.util.module_from_spec(spec)
  assert spec.loader is not None
  spec.loader.exec_module(migration)
  alterations = []
  monkeypatch.setattr(migration.op, "alter_column", lambda *args, **kwargs: alterations.append((args, kwargs)))
  migration.upgrade()
  assert alterations[0][1]["existing_type"].length == 255
  assert alterations[0][1]["type_"].length == User.__table__.c.rejection_reason.type.length == 500


def test_rejection_reason_migration_downgrade_refuses_long_rows(monkeypatch):
  migration_path = Path(__file__).parents[1] / "alembic" / "versions" / "a9d2f4c6b8e1_expand_driver_rejection_reason.py"
  spec = importlib.util.spec_from_file_location("driver_rejection_reason_migration_downgrade", migration_path)
  migration = importlib.util.module_from_spec(spec)
  assert spec.loader is not None
  spec.loader.exec_module(migration)

  class ScalarResult:
    def scalar_one(self):
      return 1

  class Bind:
    def execute(self, _statement):
      return ScalarResult()

  alterations = []
  monkeypatch.setattr(migration.op, "get_bind", lambda: Bind())
  monkeypatch.setattr(migration.op, "alter_column", lambda *args, **kwargs: alterations.append((args, kwargs)))
  with pytest.raises(RuntimeError, match="contain a longer reason"):
    migration.downgrade()
  assert alterations == []


class RecordingQuery:
  def __init__(self):
    self.conditions = []

  def join(self, *_args):
    return self

  def filter(self, *conditions):
    self.conditions.extend(conditions)
    return self

  def options(self, *_args):
    return self

  def all(self):
    return []


class RecordingDB:
  def __init__(self):
    self.query_object = RecordingQuery()

  def query(self, _model):
    return self.query_object


def test_admin_users_list_optional_application_status_filter():
  db = RecordingDB()
  accounts_router.list_drivers(application_status="rejected", db=db, admin=SimpleNamespace(account_id=ADMIN_ID))
  assert any(
    getattr(condition.left, "key", None) == "application_status"
    and getattr(condition.right, "value", None) == "rejected"
    for condition in db.query_object.conditions
  )


def test_get_accounts_drivers_preserves_previous_fields_and_adds_only_application_status():
  admin, _ = make_pair(user_id=77, role=AccountRole.ADMIN)
  driver_account, driver = make_pair(user_id=76)
  db = FakeDB([(driver_account, driver)])
  response = actual_route_request(
    "GET",
    "/accounts/drivers",
    db=db,
    account=admin,
  )
  assert response.status_code == 200
  items = response.json()
  assert len(items) == 1

  previous_driver_admin_fields = {
    "first_name",
    "last_name",
    "contact_number",
    "email",
    "license_num",
    "license_expiry",
    "user_id",
    "driver_id",
    "vehicle_plate_number",
    "account",
    "vehicle_details",
  }
  expected_current_fields = previous_driver_admin_fields | {"application_status"}
  assert set(items[0]) == expected_current_fields
  assert items[0]["application_status"] == "pending"
  assert "application_status" not in __import__("app.schemas.user", fromlist=["UserResponse"]).UserResponse.model_fields


def test_admin_endpoints_reject_unauthenticated_and_non_admin_requests():
  with pytest.raises(HTTPException) as unauthenticated:
    _resolve_current_account(None, FakeDB([]))
  assert unauthenticated.value.status_code == 401

  admin_guard = require_role(AccountRole.ADMIN)
  with pytest.raises(HTTPException) as non_admin:
    admin_guard(SimpleNamespace(account_id=42, role=AccountRole.DRIVER))
  assert non_admin.value.status_code == 403


@pytest.mark.parametrize(
  "method,path,body",
  [
    ("GET", "/admin/driver-applications", None),
    ("GET", "/admin/driver-applications/41", None),
    ("GET", "/admin/driver-applications/41/license-photo", None),
    ("GET", "/admin/driver-applications/41/selfie", None),
    ("POST", "/admin/driver-applications/41/approve", None),
    ("POST", "/admin/driver-applications/41/reject", {"reason": "Review reason"}),
  ],
)
def test_each_admin_application_route_returns_401_without_credentials_and_403_for_driver(
  method, path, body
):
  _, driver_user = make_pair(user_id=41)
  driver_account = driver_user.account
  for response_db in (FakeDB([]), FakeDB([(driver_account, driver_user)])):
    unauthenticated = actual_route_request(method, path, db=response_db, json_body=body)
    assert unauthenticated.status_code == 401

  non_admin = actual_route_request(
    method,
    path,
    db=FakeDB([(driver_account, driver_user)]),
    account=driver_account,
    json_body=body,
  )
  assert non_admin.status_code == 403


def test_application_list_endpoint_status_validation_driver_filter_and_ids():
  pairs = [
    make_pair(user_id=81, driver_id="DRV-0081", status="pending", submitted_at=NOW - timedelta(days=1)),
    make_pair(user_id=82, driver_id="DRV-0082", status="approved", submitted_at=NOW),
  ]
  db = FakeDB(pairs)
  all_statuses = list_driver_applications(db, status_filter=None, driver_id=None, page=1, limit=50)
  assert all_statuses.total == 2
  assert all_statuses.page == 1 and all_statuses.limit == 50
  assert set(all_statuses.model_dump()) == {"items", "total", "page", "limit"}
  assert all_statuses.items[0].user_id == 81
  assert all_statuses.items[0].driver_id == "DRV-0081"

  filtered = list_driver_applications(db, status_filter="approved", driver_id="DRV-0082", page=1, limit=50)
  assert filtered.total == 1
  assert [(row.user_id, row.driver_id) for row in filtered.items] == [(82, "DRV-0082")]

  no_match = list_driver_applications(db, status_filter=None, driver_id="NOT-FOUND", page=1, limit=50)
  assert no_match.total == 0 and no_match.items == []
  list_route = next(
    route
    for node in app.routes
    if getattr(node, "original_router", None) is not None
    and node.include_context.prefix == "/admin/driver-applications"
    for route in node.original_router.routes
    if route.path == "" and "GET" in route.methods
  )
  _values, errors = request_params_to_args(
    list_route.dependant.query_params,
    QueryParams("status=invalid"),
  )
  assert errors and errors[0]["loc"] == ("query", "status")
  validation_response = asyncio.run(
    app.exception_handlers[RequestValidationError](
      SimpleNamespace(), RequestValidationError(errors)
    )
  )
  assert validation_response.status_code == 422

  openapi_parameter = next(
    parameter
    for parameter in app.openapi()["paths"]["/admin/driver-applications"]["get"]["parameters"]
    if parameter["name"] == "status"
  )
  assert openapi_parameter["schema"]["anyOf"][0]["enum"] == ["pending", "approved", "rejected"]
  assert "422" in app.openapi()["paths"]["/admin/driver-applications"]["get"]["responses"]
  limit_parameter = next(
    parameter
    for parameter in app.openapi()["paths"]["/admin/driver-applications"]["get"]["parameters"]
    if parameter["name"] == "limit"
  )
  assert limit_parameter["schema"]["maximum"] == 200


def test_reject_service_accepts_500_chars_and_schema_rejects_501():
  account, user = make_pair(user_id=91)
  db = FakeDB([(account, user)])
  reason = "R" * 500
  reject_driver_application(db, user_id=user.user_id, admin_account_id=ADMIN_ID, reason=reason)
  assert user.rejection_reason == reason

  with pytest.raises(ValidationError):
    DriverApplicationRejectRequest(reason="R" * 501)


def test_review_route_inventory_is_admin_only():
  expected = {
    ("GET", "/admin/driver-applications"),
    ("GET", "/admin/driver-applications/{user_id}"),
    ("POST", "/admin/driver-applications/{user_id}/approve"),
    ("POST", "/admin/driver-applications/{user_id}/reject"),
  }
  observed = set()

  def dependencies(node):
    for dependency in node.dependencies:
      yield dependency
      yield from dependencies(dependency)

  route_candidates = []
  for node in app.routes:
    if getattr(node, "original_router", None) is None:
      route_candidates.append((node, getattr(node, "path", "")))
      continue
    prefix = node.include_context.prefix
    for route in node.original_router.routes:
      route_candidates.append((route, f"{prefix}{route.path}"))

  for route, path in route_candidates:
    methods = getattr(route, "methods", set())
    if path not in {item[1] for item in expected}:
      continue
    for method in methods:
      key = (method, path)
      if key not in expected:
        continue
      observed.add(key)
      role_guards = [
        dependency.call
        for dependency in dependencies(route.dependant)
        if hasattr(dependency.call, "_required_roles")
      ]
      assert role_guards
      assert all(guard._required_roles == (AccountRole.ADMIN,) for guard in role_guards)

  assert observed == expected
