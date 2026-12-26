import asyncio
import json
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.websockets import WebSocketDisconnect

from app.core import exceptions, permissions
from app.core.permissions import (
  get_current_account,
  require_admin_or_approved_driver,
  require_approved_account,
  require_approved_driver,
  require_role,
)
from app.enums import AccountRole, AccountStatus
from app.models.account import Account
from app.models.user import User
from app.routers import auth, users
from app.schemas.auth import LoginRequest
from app.websocket import ws_router


class ProfileQuery:
  def __init__(self, profile):
    self.profile = profile

  def filter(self, *_conditions):
    return self

  def first(self):
    return self.profile


class ProfileSession:
  def __init__(self, profile):
    self.profile = profile
    self.queried = []

  def query(self, model):
    self.queried.append(model)
    assert model is User
    return ProfileQuery(self.profile)


@pytest.mark.parametrize(
  ("application_status", "application_code", "message"),
  [
    ("pending", "application_pending", "Your driver application is pending approval"),
    ("rejected", "application_rejected", "Your driver application was rejected"),
  ],
)
def test_driver_gate_rejects_pending_and_rejected_with_distinct_codes(
  application_status, application_code, message
):
  db = ProfileSession(SimpleNamespace(application_status=application_status))
  account = SimpleNamespace(account_id=11, role=AccountRole.DRIVER)

  with pytest.raises(exceptions.DriverApplicationGateError) as caught:
    require_approved_driver(account=account, db=db)

  assert caught.value.status_code == 403
  assert caught.value.application_code == application_code
  assert caught.value.detail == message
  assert db.queried == [User]


def test_approved_driver_passes_gate_after_one_profile_lookup():
  for dependency in (
    require_approved_driver,
    require_approved_account,
    require_admin_or_approved_driver,
  ):
    db = ProfileSession(SimpleNamespace(application_status="approved"))
    account = SimpleNamespace(account_id=11, role=AccountRole.DRIVER)

    assert dependency(account=account, db=db) is account
    assert db.queried == [User]


@pytest.mark.parametrize("application_status", ["suspended", None])
@pytest.mark.parametrize(
  "dependency",
  [require_approved_driver, require_approved_account, require_admin_or_approved_driver],
)
def test_all_approval_dependencies_fail_closed_on_unexpected_status(
  application_status, dependency
):
  db = ProfileSession(SimpleNamespace(application_status=application_status))
  account = SimpleNamespace(account_id=14, role=AccountRole.DRIVER)

  with pytest.raises(exceptions.DriverApplicationGateError) as caught:
    dependency(account=account, db=db)

  assert caught.value.application_code == "application_not_approved"
  assert caught.value.detail == "Your driver application is not approved"
  assert db.queried == [User]


def test_shared_account_gate_leaves_admin_and_other_roles_unchanged():
  db = ProfileSession(None)
  for role in (AccountRole.ADMIN, "other-role"):
    account = SimpleNamespace(account_id=12, role=role)
    assert require_approved_account(account=account, db=db) is account
  admin_account = SimpleNamespace(account_id=12, role=AccountRole.ADMIN)

  assert require_admin_or_approved_driver(account=admin_account, db=db) is admin_account
  role_checker = require_role(AccountRole.ADMIN, AccountRole.DRIVER)
  with pytest.raises(FastAPIHTTPException):
    role_checker(account=SimpleNamespace(account_id=12, role="other-role"))
  assert db.queried == []


def test_shared_route_gate_requires_approved_driver():
  db = ProfileSession(SimpleNamespace(application_status="pending"))
  account = SimpleNamespace(account_id=13, role=AccountRole.DRIVER)

  with pytest.raises(exceptions.DriverApplicationGateError):
    require_approved_account(account=account, db=db)
  with pytest.raises(exceptions.DriverApplicationGateError):
    require_admin_or_approved_driver(account=account, db=db)
  assert db.queried == [User, User]


def _request():
  return Request({"type": "http", "method": "GET", "path": "/test", "headers": [], "query_string": b"", "server": ("test", 80), "client": ("test", 1), "scheme": "http", "http_version": "1.1"})


def test_application_gate_error_details_are_scoped_and_other_http_errors_stay_null():
  app = FastAPI()
  exceptions.register_exception_handlers(app)
  request = _request()
  gate_handler = app.exception_handlers[exceptions.DriverApplicationGateError]
  generic_handler = app.exception_handlers[StarletteHTTPException]

  gate_response = asyncio.run(
    gate_handler(request, exceptions.DriverApplicationGateError("application_pending", "Pending"))
  )
  other_response = asyncio.run(
    generic_handler(request, FastAPIHTTPException(status_code=409, detail="Conflict"))
  )

  assert json.loads(gate_response.body) == {
    "error": {"code": 403, "message": "Pending", "details": {"application_code": "application_pending"}}
  }
  assert json.loads(other_response.body) == {
    "error": {"code": 409, "message": "Conflict", "details": None}
  }


class StatusQuery:
  def __init__(self, user):
    self.user = user

  def filter(self, *_conditions):
    return self

  def first(self):
    return self.user


class StatusSession:
  def __init__(self, user, now=None):
    self.user = user
    self.now = now or datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)

  def query(self, model):
    assert model is User
    return StatusQuery(self.user)

  def execute(self, _statement):
    return SimpleNamespace(scalar_one=lambda: self.now)


@pytest.mark.parametrize(
  ("application_status", "stored_reason", "expected_reason"),
  [
    ("pending", "private reason", None),
    ("approved", "private reason", None),
    ("rejected", "application incomplete", "application incomplete"),
  ],
)
def test_application_status_endpoint_returns_reason_only_for_rejected(
  application_status, stored_reason, expected_reason
):
  user = SimpleNamespace(
    application_status=application_status,
    selfie_photo_path="private/selfie.jpg" if application_status != "pending" else None,
    submitted_at=None,
    rejection_reason=stored_reason,
    last_followup_at=None,
    first_name="Ava",
    last_name="Driver",
    contact_number="09171234567",
    email="ava@example.test",
    license_num="LIC1234567890",
    license_expiry=datetime(2030, 1, 29, tzinfo=timezone.utc),
  )
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  response = users.get_my_application_status(
    db=StatusSession(user, now),
    current_driver=SimpleNamespace(account_id=15, username="ava.driver"),
  )

  response_data = response.model_dump()
  assert {key: response_data[key] for key in (
    "application_status", "submitted_at", "rejection_reason"
  )} == {
    "application_status": application_status,
    "submitted_at": None,
    "rejection_reason": expected_reason,
  }
  assert response_data["followup_available_at"] is None
  assert response_data["followup_cooldown_until"] is None
  assert response_data["can_follow_up"] is False
  assert response_data["server_time"] == now
  assert response_data["has_selfie"] is (application_status != "pending")
  assert "selfie_photo_path" not in response_data
  details = (
    "first_name", "last_name", "contact_number", "email", "license_num",
    "license_expiry", "username",
  )
  if application_status == "rejected":
    assert {key: response_data[key] for key in details} == {
      "first_name": "Ava",
      "last_name": "Driver",
      "contact_number": "09171234567",
      "email": "ava@example.test",
      "license_num": "LIC1234567890",
      "license_expiry": date(2030, 1, 29),
      "username": "ava.driver",
    }
  else:
    assert all(response_data[key] is None for key in details)


@pytest.mark.parametrize(
  ("stored_expiry", "expected_date"),
  [
    (datetime(2030, 1, 28, 15, 59, tzinfo=timezone.utc), date(2030, 1, 28)),
    (datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc), date(2030, 1, 29)),
  ],
)
def test_rejected_application_status_returns_license_expiry_as_manila_date(
  stored_expiry, expected_date
):
  user = SimpleNamespace(
    application_status="rejected",
    selfie_photo_path=None,
    submitted_at=None,
    rejection_reason="Please correct the details.",
    last_followup_at=None,
    first_name="Ava",
    last_name="Driver",
    contact_number="09171234567",
    email="ava@example.test",
    license_num="LIC1234567890",
    license_expiry=stored_expiry,
  )
  response = users.get_my_application_status(
    db=StatusSession(user),
    current_driver=SimpleNamespace(account_id=15, username="ava.driver"),
  )

  assert response.license_expiry == expected_date


class LoginQuery:
  def __init__(self, accounts):
    self.accounts = accounts if isinstance(accounts, list) else [accounts]
    self.condition = None

  def outerjoin(self, *_args):
    return self

  def filter(self, condition):
    self.condition = condition
    return self

  def distinct(self):
    return self

  def all(self):
    terms = self.condition.clauses if hasattr(self.condition, "clauses") else (self.condition,)
    matches = []
    for account in self.accounts:
      for term in terms:
        left = term.left
        is_lower = getattr(left, "name", None) == "lower"
        column = next(iter(left.clauses)) if is_lower else left
        if column.table.name == "accounts":
          value = getattr(account, column.key, None)
        else:
          value = getattr(getattr(account, "user", None), column.key, None)
        expected = getattr(term.right, "value", None)
        if is_lower and value is not None:
          value = value.lower()
        if value == expected:
          matches.append(account)
          break
    return matches


class LoginSession:
  def __init__(self, accounts):
    self.accounts = accounts

  def query(self, model):
    assert model is Account
    return LoginQuery(self.accounts)

  def commit(self):
    pass


class FakeResponse:
  def set_cookie(self, **_kwargs):
    pass


@pytest.mark.parametrize(
  ("role", "profile_status"),
  [(AccountRole.DRIVER, "pending"), (AccountRole.ADMIN, None)],
)
def test_login_adds_application_status_only_to_driver_user_object(
  monkeypatch, role, profile_status
):
  profile = None if role == AccountRole.ADMIN else SimpleNamespace(
    first_name="Test", last_name="Driver", application_status=profile_status
  )
  account = SimpleNamespace(
    account_id=21,
    role=role,
    status=AccountStatus.ACTIVE,
    username="test-user",
    email=None,
    display_name=None,
    user=profile,
    must_change_password=False,
    password_hash="hash",
    last_login=None,
  )
  monkeypatch.setattr(auth, "verify_password", lambda *_args: True)
  monkeypatch.setattr(auth, "create_access_token", lambda **_kwargs: "token")

  response = auth.login(
    LoginRequest(username="test-user", password="secret", portal=role.value),
    FakeResponse(),
    LoginSession(account),
  )

  if role == AccountRole.DRIVER:
    assert response["user"]["application_status"] == "pending"
  else:
    assert "application_status" not in response["user"]


def _login_test_account(username="Mixed.User", email=None, user_email=None):
  now = datetime(2026, 12, 17, tzinfo=timezone.utc)
  profile = SimpleNamespace(
    first_name="Test",
    last_name="Driver",
    application_status="approved",
    email=user_email,
  )
  return SimpleNamespace(
    account_id=31,
    role=AccountRole.DRIVER,
    status=AccountStatus.ACTIVE,
    username=username,
    email=email,
    display_name=None,
    user=profile,
    must_change_password=False,
    password_hash="hash",
    last_login=now,
  )


def test_login_matches_case_insensitive_username_and_keeps_response_shape(monkeypatch):
  account = _login_test_account()
  monkeypatch.setattr(auth, "verify_password", lambda *_args: True)
  monkeypatch.setattr(auth, "create_access_token", lambda **_kwargs: "token")

  response = auth.login(
    LoginRequest(username="MIXED.USER", password="secret", portal="driver"),
    FakeResponse(),
    LoginSession(account),
  )

  assert response["user"]["username"] == "Mixed.User"
  assert set(response) == {"access_token", "token_type", "user", "must_change_password"}


@pytest.mark.parametrize("submitted_username", ["Old.User", "old.user"])
def test_login_accepts_legacy_mixed_case_username_without_registration_validation(
  monkeypatch, submitted_username
):
  account = _login_test_account(username="Old.User")
  monkeypatch.setattr(auth, "verify_password", lambda *_args: True)
  monkeypatch.setattr(auth, "create_access_token", lambda **_kwargs: "token")

  response = auth.login(
    LoginRequest(username=submitted_username, password="secret", portal="driver"),
    FakeResponse(),
    LoginSession(account),
  )

  assert response["user"]["username"] == "Old.User"


def test_login_with_legacy_username_matching_another_accounts_email_returns_multiple_match_401(
  monkeypatch,
):
  legacy_username_account = _login_test_account(username="Old@User")
  email_account = _login_test_account(username="another-account", email="Old@User")
  monkeypatch.setattr(auth, "verify_password", lambda *_args: True)
  monkeypatch.setattr(auth, "create_access_token", lambda **_kwargs: "token")

  with pytest.raises(FastAPIHTTPException) as caught:
    auth.login(
      LoginRequest(username="old@user", password="secret", portal="driver"),
      FakeResponse(),
      LoginSession([legacy_username_account, email_account]),
    )

  assert caught.value.status_code == 401
  assert caught.value.detail == "Account doesn't exist"


def test_login_still_matches_email_case_insensitively(monkeypatch):
  account = _login_test_account(user_email="Driver@Example.com")
  monkeypatch.setattr(auth, "verify_password", lambda *_args: True)
  monkeypatch.setattr(auth, "create_access_token", lambda **_kwargs: "token")

  response = auth.login(
    LoginRequest(username="DRIVER@example.COM", password="secret", portal="driver"),
    FakeResponse(),
    LoginSession(account),
  )

  assert response["user"]["username"] == "Mixed.User"


@pytest.mark.parametrize(
  ("username", "password", "expected_detail"),
  [
    ("missing-user", "secret", "Account doesn't exist"),
    ("Mixed.User", "wrong", "Incorrect password"),
  ],
)
def test_login_error_messages_and_status_codes_are_unchanged(
  monkeypatch, username, password, expected_detail
):
  account = _login_test_account()
  monkeypatch.setattr(auth, "verify_password", lambda *_args: password != "wrong")

  with pytest.raises(FastAPIHTTPException) as caught:
    auth.login(
      LoginRequest(username=username, password=password, portal="driver"),
      FakeResponse(),
      LoginSession(account),
    )

  assert caught.value.status_code == 401
  assert caught.value.detail == expected_detail


class FakeWebSocket:
  def __init__(self):
    self.headers = {"authorization": "Bearer token"}
    self.cookies = {}
    self.closed = []
    self.received = []

  async def close(self, code, reason=None):
    self.closed.append((code, reason))

  async def receive_text(self):
    raise WebSocketDisconnect(code=1000)


class WebSocketQuery:
  def __init__(self, result):
    self.result = result

  def filter(self, *_conditions):
    return self

  def first(self):
    return self.result


class WebSocketSession:
  def __init__(self, account, profile=None):
    self.account = account
    self.profile = profile
    self.closed = False

  def query(self, model):
    if model is Account:
      return WebSocketQuery(self.account)
    if model is User:
      return WebSocketQuery(self.profile)
    raise AssertionError(f"Unexpected query: {model}")

  def close(self):
    self.closed = True


@pytest.mark.parametrize("application_status", ["pending", "rejected"])
def test_websocket_closes_unapproved_driver_with_policy_code(monkeypatch, application_status):
  account = SimpleNamespace(
    account_id=31,
    role=AccountRole.DRIVER,
    status=AccountStatus.ACTIVE,
    must_change_password=False,
  )
  db = WebSocketSession(account, SimpleNamespace(application_status=application_status))
  websocket = FakeWebSocket()
  monkeypatch.setattr(ws_router, "decode_access_token", lambda _token: {"account_id": 31})
  monkeypatch.setattr(ws_router, "SessionLocal", lambda: db)
  monkeypatch.setattr(ws_router.manager, "connect", lambda *_args: pytest.fail("must not connect"))

  asyncio.run(ws_router.websocket_endpoint(websocket))

  assert websocket.closed == [(1008, "Driver application is not approved")]
  assert db.closed


@pytest.mark.parametrize(
  ("role", "application_status"),
  [(AccountRole.DRIVER, "approved"), (AccountRole.ADMIN, None)],
)
def test_websocket_keeps_approved_driver_and_admin_behavior(monkeypatch, role, application_status):
  account = SimpleNamespace(
    account_id=32,
    role=role,
    status=AccountStatus.ACTIVE,
    must_change_password=False,
  )
  profile = None if role == AccountRole.ADMIN else SimpleNamespace(application_status=application_status)
  db = WebSocketSession(account, profile)
  websocket = FakeWebSocket()
  connected = []
  disconnected = []
  async def connect(_websocket, account_id):
    connected.append(account_id)
  monkeypatch.setattr(ws_router, "decode_access_token", lambda _token: {"account_id": 32})
  monkeypatch.setattr(ws_router, "SessionLocal", lambda: db)
  monkeypatch.setattr(ws_router.manager, "connect", connect)
  monkeypatch.setattr(ws_router.manager, "disconnect", lambda account_id: disconnected.append(account_id))

  asyncio.run(ws_router.websocket_endpoint(websocket))

  assert websocket.closed == []
  assert connected == [32]
  assert disconnected == [32]
  assert db.closed


OPEN_ROUTE_ALLOWLIST = {
  ("POST", "/auth/login"),
  ("POST", "/auth/logout"),
  ("POST", "/auth/register-driver"),
  ("GET", "/auth/me"),
  ("POST", "/auth/password-reset/request-code"),
  ("POST", "/auth/password-reset/resend-code"),
  ("POST", "/auth/password-reset/verify-code"),
  ("POST", "/auth/password-reset/complete"),
  ("POST", "/auth/forgot-password"),
  ("POST", "/auth/reset-password"),
  ("POST", "/auth/change-password/request-otp"),
  ("POST", "/auth/change-password/verify-otp"),
  ("POST", "/auth/change-password/complete"),
  ("POST", "/auth/change-password"),
  ("GET", "/users/me/application"),
  ("POST", "/users/me/application/followup"),
  ("POST", "/users/me/application/resubmit"),
  ("POST", "/users/me/application/resubmit-with-license-photo"),
}

ADMIN_ONLY_ROUTE_ALLOWLIST = {
  ("POST", "/auth/verify-password"),
  ("POST", "/auth/me/email/request"),
  ("POST", "/auth/me/email/resend"),
  ("POST", "/auth/me/email/verify"),
  ("GET", "/accounts/portal-users"),
  ("GET", "/accounts/drivers"),
  ("GET", "/admin/driver-applications"),
  ("GET", "/admin/driver-applications/{user_id}"),
  ("GET", "/admin/driver-applications/{user_id}/license-photo"),
  ("GET", "/admin/driver-applications/{user_id}/selfie"),
  ("POST", "/admin/driver-applications/{user_id}/approve"),
  ("POST", "/admin/driver-applications/{user_id}/reject"),
  ("PATCH", "/accounts/drivers/{user_id}/suspend"),
  ("PATCH", "/accounts/drivers/{user_id}/reactivate"),
  ("GET", "/vehicles/eligible-owners"),
  ("GET", "/vehicles/eligible-borrowers"),
  ("GET", "/vehicles"),
  ("GET", "/vehicles/borrowable"),
  ("GET", "/vehicles/admin/registrations"),
  ("GET", "/vehicles/admin/registrations/{vehicle_id}"),
  ("POST", "/vehicles/admin/registrations/{vehicle_id}/approve"),
  ("POST", "/vehicles/admin/registrations/{vehicle_id}/reject"),
  ("GET", "/vehicles/{vehicle_id}"),
  ("GET", "/trips"),
  ("GET", "/admin/eta-model/status"),
  ("GET", "/admin/eta-study/summary"),
  ("POST", "/admin/driver-availability-requests"),
  ("GET", "/admin/driver-availability-requests/overview"),
  ("GET", "/admin/dashboard-trips"),
  ("GET", "/admin/dashboard-trips/{trip_id}"),
  ("GET", "/audit-logs"),
  ("GET", "/audit-logs/{audit_id}"),
  ("PATCH", "/routes/{route_id}/geometry"),
  ("POST", "/routes/{route_id}/geometry/directions"),
  ("GET", "/users/{user_id}"),
}

APPROVED_DRIVER_ROUTE_EXPECTATIONS = {
  ("GET", "/borrowing/vehicles/mine"),
  ("PUT", "/borrowing/vehicles/mine/listing"),
  ("DELETE", "/borrowing/vehicles/mine/listing"),
  ("GET", "/borrowing/pool"),
  ("POST", "/borrowing/requests"),
  ("POST", "/borrowing/requests/{request_id}/cancel"),
  ("GET", "/borrowing/requests/mine"),
  ("GET", "/borrowing/requests/incoming"),
  ("POST", "/borrowing/requests/{request_id}/approve"),
  ("POST", "/borrowing/requests/{request_id}/reject"),
  ("POST", "/borrowing/requests/{request_id}/return"),
  ("POST", "/borrowing/requests/{request_id}/confirm-return"),
}


def _app_routes_with_prefixes(app):
  for node in app.routes:
    if isinstance(node, APIRoute):
      yield node, node.path
      continue
    included_router = getattr(node, "original_router", None)
    if included_router is None:
      continue
    prefix = node.include_context.prefix
    for route in included_router.routes:
      if isinstance(route, APIRoute):
        yield route, prefix + route.path


def _dependency_calls(dependant):
  calls = [dependant.call]
  for child in dependant.dependencies:
    calls.extend(_dependency_calls(child))
  return calls


def test_all_driver_authenticated_routes_are_gated_or_explicitly_allowlisted():
  # Importing main creates the app and lazy engine only; no dependency opens a DB connection.
  from app.main import app

  entries = list(_app_routes_with_prefixes(app))
  by_key = {
    (method, path): route
    for route, path in entries
    for method in route.methods
  }
  assert APPROVED_DRIVER_ROUTE_EXPECTATIONS <= by_key.keys()
  assert OPEN_ROUTE_ALLOWLIST <= by_key.keys()
  assert ADMIN_ONLY_ROUTE_ALLOWLIST <= by_key.keys()

  for route, path in entries:
    key_set = {(method, path) for method in route.methods}
    if key_set & OPEN_ROUTE_ALLOWLIST:
      calls = _dependency_calls(route.dependant)
      assert not any(
        call in (require_approved_driver, require_approved_account, require_admin_or_approved_driver)
        for call in calls
      ), f"Open route was gated: {key_set}"
    if key_set <= ADMIN_ONLY_ROUTE_ALLOWLIST:
      calls = _dependency_calls(route.dependant)
      assert any(
        getattr(call, "_required_roles", ()) == (AccountRole.ADMIN,)
        for call in calls
      ), f"Admin allowlist route lost its admin role check: {key_set}"

  for route, path in entries:
    calls = _dependency_calls(route.dependant)
    required_roles = [getattr(call, "_required_roles", ()) for call in calls]
    driver_role_protected = any(AccountRole.DRIVER in roles for roles in required_roles)
    current_account_protected = get_current_account in calls
    if not driver_role_protected and not current_account_protected:
      continue

    key_set = {(method, path) for method in route.methods}
    has_gate = any(call in (require_approved_driver, require_approved_account, require_admin_or_approved_driver) for call in calls)
    if key_set & APPROVED_DRIVER_ROUTE_EXPECTATIONS:
      assert require_approved_driver in calls, f"Borrowing route is missing the approved-driver gate: {key_set}"
    assert has_gate or key_set <= OPEN_ROUTE_ALLOWLIST or key_set <= ADMIN_ONLY_ROUTE_ALLOWLIST, (
      f"Authenticated route is missing the approved-driver gate or an explicit allowlist entry: {key_set}"
    )

  public_commuter_routes = [
    (route, path)
    for route, path in entries
    if path.startswith("/public/") and path != "/public/passenger-queue/driver/count"
  ]
  assert all(
    not any(
      call in (require_approved_driver, require_approved_account, require_admin_or_approved_driver)
      for call in _dependency_calls(route.dependant)
    )
    for route, _path in public_commuter_routes
  )
