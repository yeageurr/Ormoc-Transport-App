from datetime import datetime, timedelta, timezone
import asyncio
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import Response
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError
from alembic.script import ScriptDirectory

from app.core.driver_registration_rate_limit import (
  REGISTRATION_RATE_LIMIT_ATTEMPTS,
  REGISTRATION_RATE_LIMIT_WINDOW_SECONDS,
  DRIVER_REGISTRATION_MULTIPART_PATH,
  DRIVER_APPLICATION_RESUBMIT_PATHS,
  DriverRegistrationRateLimitMiddleware,
  consume_resubmit_attempt,
  consume_registration_attempt,
  get_client_ip,
  reset_registration_rate_limit_state,
  _attempts_by_ip,
)
from app.core.security import verify_password
from app.enums import AccountRole, AccountStatus
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.routers.auth import register_driver_account
from app.schemas.auth import DriverRegistrationRequest, DriverRegistrationResponse
from app.schemas.user import EmailOtpVerify
from app.services import driver_registration


PH = ZoneInfo("Asia/Manila")


@pytest.fixture(autouse=True)
def reset_registration_limiter():
  reset_registration_rate_limit_state()
  yield
  reset_registration_rate_limit_state()


def _payload_values(**changes):
  values = {
    "first_name": "Sample",
    "last_name": "Driver",
    "contact_number": "09123456789",
    "email": "  Example@Email.com ",
    "license_num": "ABC1234567890",
    "license_expiry": datetime.now(PH) + timedelta(days=10),
    "password": "StrongPass1",
  }
  values.update(changes)
  return values


def _payload(**changes):
  return DriverRegistrationRequest(**_payload_values(**changes))


class FakeQuery:
  def __init__(self, db, model):
    self.db = db
    self.model = model
    self.conditions = ()

  def filter(self, *conditions):
    self.conditions = conditions
    self.db.conditions.extend((self.model, condition) for condition in conditions)
    return self

  def first(self):
    for condition in self.conditions:
      left = condition.left
      field = getattr(left, "key", None)
      if field is None and hasattr(left, "clauses"):
        field = next(iter(left.clauses)).key
      value = getattr(condition.right, "value", None)
      conflict = self.db.conflicts.get(
        (self.model, field, value),
        self.db.conflicts.get((self.model, field)),
      )
      if conflict is not None:
        return conflict
    return None


class FakeSession:
  def __init__(self, conflicts=None, conflicts_after_rollback=None, fail_on_flush=None):
    self.conflicts = conflicts or {}
    self.conflicts_after_rollback = conflicts_after_rollback
    self.fail_on_flush = fail_on_flush
    self.added = []
    self.conditions = []
    self.flush_count = 0
    self.commit_count = 0
    self.rollback_count = 0

  def query(self, model):
    return FakeQuery(self, model)

  def add(self, value):
    self.added.append(value)

  def flush(self):
    self.flush_count += 1
    if self.fail_on_flush == self.flush_count:
      raise IntegrityError("insert", {}, ValueError("simulated unique violation"))
    for value in self.added:
      if isinstance(value, Account) and value.account_id is None:
        value.account_id = 101
      if isinstance(value, User) and value.user_id is None:
        value.user_id = 202

  def commit(self):
    self.commit_count += 1

  def rollback(self):
    self.rollback_count += 1
    if self.conflicts_after_rollback is not None:
      self.conflicts = self.conflicts_after_rollback


def _patch_id_generators(monkeypatch):
  monkeypatch.setattr(driver_registration, "generate_account_code", lambda db: "2026123")
  monkeypatch.setattr(driver_registration, "generate_driver_id", lambda db: "12345-2026")


def test_registration_creates_pending_active_driver_with_hashed_password_and_audit(monkeypatch):
  _patch_id_generators(monkeypatch)
  db = FakeSession()
  payload = _payload()
  started_at = datetime.now(timezone.utc)

  response = register_driver_account(payload=payload, db=db)
  finished_at = datetime.now(timezone.utc)

  account = next(row for row in db.added if isinstance(row, Account))
  driver = next(row for row in db.added if isinstance(row, User))
  audit = next(row for row in db.added if isinstance(row, AuditLog))
  assert response.model_dump() == {
    "driver_id": "12345-2026",
    "application_status": "pending",
  }
  assert account.username == payload.username
  assert account.role == AccountRole.DRIVER
  assert account.status == AccountStatus.ACTIVE
  assert account.must_change_password is False
  assert account.email == "example@email.com"
  assert verify_password(payload.password, account.password_hash)
  assert driver.application_status == "pending"
  assert driver.submitted_at.tzinfo is not None
  assert driver.submitted_at.utcoffset() == timedelta(0)
  assert started_at <= driver.submitted_at <= finished_at
  assert driver.last_followup_at is None
  assert driver.email == "example@email.com"
  assert driver.license_expiry == payload.license_expiry
  assert driver.vehicle is None
  assert audit.actor_id is None
  assert audit.actor_type == "public"
  assert db.commit_count == 1


@pytest.mark.parametrize(
  "license_expiry",
  [
    "2030-01-29",
    "2030-01-29T00:00:00+08:00",
    datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc),
  ],
)
def test_registration_stores_license_expiry_as_the_normalized_instant(license_expiry, monkeypatch):
  _patch_id_generators(monkeypatch)
  payload = _payload(license_expiry=license_expiry)
  db = FakeSession()

  register_driver_account(payload=payload, db=db)

  driver = next(row for row in db.added if isinstance(row, User))
  expected = datetime(2030, 1, 28, 16, 0, tzinfo=timezone.utc)
  assert payload.license_expiry == expected
  assert driver.license_expiry == expected


def test_alembic_scripts_have_one_head_without_loading_environment_or_database():
  backend_dir = Path(__file__).resolve().parents[1]
  scripts = ScriptDirectory(str(backend_dir / "alembic"))

  assert len(scripts.get_heads()) == 1


@pytest.mark.parametrize(
  ("model", "field", "payload_changes", "message_field"),
  [
    (Account, "username", {}, "contact_number"),
    (User, "contact_number", {}, "contact_number"),
    (User, "license_num", {}, "license_num"),
    (Account, "email", {}, "email"),
    (User, "email", {}, "email"),
  ],
)
def test_duplicate_prechecks_return_field_specific_conflicts(
  model, field, payload_changes, message_field
):
  db = FakeSession(conflicts={(model, field): object()})

  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(db, _payload(**payload_changes))

  assert caught.value.status_code == 409
  assert message_field in caught.value.detail
  assert db.added == []
  assert db.commit_count == 0


def test_expired_license_is_rejected_and_expiry_value_is_not_modified():
  db = FakeSession()
  expired_day = datetime.now(PH).date() - timedelta(days=1)
  expired = _payload(license_expiry=expired_day.isoformat())

  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(db, expired)

  assert caught.value.status_code == 422
  assert "expired" in caught.value.detail.lower()
  assert db.added == []


def test_license_expiry_date_today_is_still_valid(monkeypatch):
  _patch_id_generators(monkeypatch)
  db = FakeSession()
  today_expiry = _payload(license_expiry=datetime.now(PH).replace(hour=0, minute=0, second=0, microsecond=0))

  driver_registration.register_driver(db, today_expiry)

  driver = next(row for row in db.added if isinstance(row, User))
  assert driver.license_expiry == today_expiry.license_expiry


def test_weak_password_is_rejected_by_registration_schema():
  with pytest.raises(ValueError, match="Password must be at least 8 characters"):
    _payload(password="weakpass")


def test_invalid_phone_number_is_rejected_by_registration_schema():
  with pytest.raises(ValueError, match="Contact number must be exactly 11 digits"):
    _payload(contact_number="0912345")


@pytest.mark.parametrize("code", ["123456", "12x456"])
def test_email_otp_code_validator_accepts_only_six_digits(code):
  if code == "123456":
    assert EmailOtpVerify(code=code).code == code
  else:
    with pytest.raises(ValidationError):
      EmailOtpVerify(code=code)


def test_registration_strips_names_and_license_and_rejects_blank_values():
  payload = _payload(
    first_name="  Ana  ",
    last_name=" Driver ",
    license_num=" ABC123 ",
  )
  assert payload.first_name == "Ana"
  assert payload.last_name == "Driver"
  assert payload.license_num == "ABC123"

  with pytest.raises(ValidationError):
    _payload(first_name="   ")
  with pytest.raises(ValidationError):
    _payload(license_num="   ")


def test_registration_rejects_password_over_72_utf8_bytes():
  password = "A" + ("a" * 71) + "1"
  assert len(password.encode("utf-8")) == 73

  with pytest.raises(ValidationError, match="72 UTF-8 bytes"):
    _payload(password=password)


def test_registration_non_string_email_is_a_validation_error():
  with pytest.raises(ValidationError):
    DriverRegistrationRequest.model_validate(_payload_values(email=123))


def test_registration_empty_email_is_normalized_to_none():
  assert _payload(email="   ").email is None


def test_integrity_error_reruns_duplicate_checks_and_returns_same_field_error(monkeypatch):
  _patch_id_generators(monkeypatch)
  db = FakeSession(
    conflicts_after_rollback={(User, "license_num"): object()},
    fail_on_flush=1,
  )

  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(db, _payload())

  assert caught.value.status_code == 409
  assert "license_num" in caught.value.detail
  assert db.rollback_count == 1
  assert db.commit_count == 0


@pytest.mark.parametrize(
  ("model", "field", "conflict_value", "expected_detail"),
  [
    (Account, "username", "09123456789", "contact_number is already registered."),
    (User, "license_num", "ABC1234567890", "license_num is already registered."),
    (Account, "email", "example@email.com", "email is already registered."),
  ],
)
def test_integrity_error_fallback_preserves_phone_license_and_email_conflicts(
  monkeypatch, model, field, conflict_value, expected_detail
):
  _patch_id_generators(monkeypatch)
  db = FakeSession(
    conflicts_after_rollback={(model, field, conflict_value): object()},
    fail_on_flush=1,
  )

  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(db, _payload())

  assert caught.value.status_code == 409
  assert caught.value.detail == expected_detail
  assert db.rollback_count == 1
  assert db.commit_count == 0


def test_registration_custom_username_is_normalized_and_keeps_response_shape(monkeypatch):
  _patch_id_generators(monkeypatch)
  db = FakeSession()

  response = register_driver_account(
    payload=_payload(username="  SaMpLe.Driver_1  "),
    db=db,
  )

  account = next(row for row in db.added if isinstance(row, Account))
  assert account.username == "sample.driver_1"
  assert response.model_dump() == {
    "driver_id": "12345-2026",
    "application_status": "pending",
  }


@pytest.mark.parametrize("username", [None, "omitted"])
def test_registration_username_defaults_to_phone(username):
  values = _payload_values()
  if username != "omitted":
    values["username"] = username
  payload = DriverRegistrationRequest(**values)

  assert payload.username == payload.contact_number


@pytest.mark.parametrize("username", ["abc", "a" * 30])
def test_registration_username_accepts_length_boundaries(username):
  assert _payload(username=username).username == username.lower()


@pytest.mark.parametrize("username", ["ab", "a" * 31, "bad name", "bad-name"])
def test_registration_username_rejects_invalid_length_or_characters(username):
  with pytest.raises(ValidationError):
    _payload(username=username)


def test_registration_username_rejects_blank_and_whitespace_only():
  for username in ("", "   \t"):
    with pytest.raises(ValidationError, match="Username must not be blank"):
      _payload(username=username)


def test_registration_username_rejects_numeric_squatting_but_accepts_own_phone():
  with pytest.raises(ValidationError, match="must match your phone number"):
    _payload(username="09987654321")

  assert _payload(username="09123456789").username == "09123456789"


def test_phone_duplicate_checks_account_username_even_with_custom_username():
  phone = "09123456789"
  db = FakeSession(conflicts={(Account, "username", phone): object()})

  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(
      db,
      _payload(contact_number=phone, username="sample.custom"),
    )

  assert caught.value.status_code == 409
  assert caught.value.detail == "contact_number is already registered."
  account_username_checks = [
    condition for model, condition in db.conditions
    if model is Account and getattr(condition.left, "key", None) == "username"
  ]
  assert len(account_username_checks) == 1


def test_username_duplicate_precheck_is_case_insensitive_and_field_specific():
  db = FakeSession(conflicts={(Account, "username", "custom.name"): object()})

  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(db, _payload(username="Custom.Name"))

  assert caught.value.status_code == 409
  assert caught.value.detail == "username is already registered."


def test_integrity_error_for_case_insensitive_username_index_maps_to_username_conflict(monkeypatch):
  _patch_id_generators(monkeypatch)
  db = FakeSession(
    conflicts_after_rollback={(Account, "username", "custom.name"): object()},
    fail_on_flush=1,
  )

  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(db, _payload(username="Custom.Name"))

  assert caught.value.status_code == 409
  assert caught.value.detail == "username is already registered."
  assert db.rollback_count == 1


def test_unmatched_integrity_error_returns_generic_conflict(monkeypatch):
  _patch_id_generators(monkeypatch)
  db = FakeSession(fail_on_flush=1)

  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(db, _payload())

  assert caught.value.status_code == 409
  assert caught.value.detail == "Registration could not be completed because of a conflicting record."
  assert db.rollback_count == 1


def test_rightmost_forwarded_for_entry_is_used_and_missing_header_falls_back():
  forwarded = SimpleNamespace(
    headers={"x-forwarded-for": "198.51.100.10, 203.0.113.20"},
    client=SimpleNamespace(host="10.0.0.5"),
  )
  direct = SimpleNamespace(headers={}, client=SimpleNamespace(host="10.0.0.6"))
  empty_forwarded = SimpleNamespace(
    headers={"x-forwarded-for": "198.51.100.10,   "},
    client=SimpleNamespace(host="10.0.0.7"),
  )

  assert get_client_ip(forwarded) == "203.0.113.20"
  assert get_client_ip(direct) == "10.0.0.6"
  assert get_client_ip(empty_forwarded) == "10.0.0.7"


def test_registration_email_prechecks_are_case_insensitive():
  db = FakeSession()

  assert driver_registration._duplicate_field(db, _payload()) is None
  email_conditions = [
    condition for model, condition in db.conditions
    if getattr(condition.left, "name", None) == "lower"
  ]

  assert len(email_conditions) == 2
  assert {str(condition.left) for condition in email_conditions} == {
    "lower(accounts.email)",
    "lower(users.email)",
  }


def test_registration_route_is_public_and_has_the_limited_response_schema():
  from app.main import app

  operation = app.openapi()["paths"]["/auth/register-driver"]["post"]
  assert "security" not in operation
  response_schema = operation["responses"]["201"]["content"]["application/json"]["schema"]
  assert response_schema["$ref"].endswith("/DriverRegistrationResponse")
  assert set(DriverRegistrationRequest.model_fields) == {
    "first_name",
    "last_name",
    "contact_number",
    "username",
    "email",
    "license_num",
    "license_expiry",
    "password",
  }
  assert set(DriverRegistrationResponse.model_fields) == {"driver_id", "application_status"}


def test_registration_limiter_allows_configured_attempts_then_returns_retry_after(monkeypatch):
  app = FastAPI()
  middleware = DriverRegistrationRateLimitMiddleware(app)
  current_time = [100.0]
  monkeypatch.setattr("app.core.driver_registration_rate_limit.monotonic", lambda: current_time[0])

  async def call_next(_request):
    return Response(status_code=422)

  def dispatch_once():
    scope = {
      "type": "http",
      "asgi": {"version": "3.0"},
      "http_version": "1.1",
      "method": "POST",
      "scheme": "http",
      "path": "/auth/register-driver",
      "raw_path": b"/auth/register-driver",
      "query_string": b"",
      "root_path": "",
      "headers": [(b"x-forwarded-for", b"198.51.100.10, 203.0.113.20")],
      "client": ("10.0.0.5", 1234),
      "server": ("test", 80),
    }
    return asyncio.run(middleware.dispatch(Request(scope), call_next))

  for _ in range(REGISTRATION_RATE_LIMIT_ATTEMPTS):
    assert dispatch_once().status_code == 422

  denied = dispatch_once()
  assert denied.status_code == 429
  assert denied.headers["retry-after"] == str(REGISTRATION_RATE_LIMIT_WINDOW_SECONDS)
  blocked_again = dispatch_once()
  assert blocked_again.status_code == 429
  assert blocked_again.headers["retry-after"] == denied.headers["retry-after"]

  current_time[0] += REGISTRATION_RATE_LIMIT_WINDOW_SECONDS + 1
  allowed_after_oldest_expires = dispatch_once()
  assert allowed_after_oldest_expires.status_code == 422


def test_cors_is_outermost_so_limiter_responses_get_cors_headers():
  from fastapi.middleware.cors import CORSMiddleware
  from app.core.registration_body_limit import RegistrationBodyLimitMiddleware
  from app.main import app

  assert app.user_middleware[0].cls is CORSMiddleware
  assert app.user_middleware[1].cls is DriverRegistrationRateLimitMiddleware
  assert app.user_middleware[2].cls is RegistrationBodyLimitMiddleware


def test_stale_ip_entries_are_purged_and_window_rolls_forward():
  assert consume_registration_attempt("stale-ip", now=0) is None
  for index in range(REGISTRATION_RATE_LIMIT_ATTEMPTS):
    assert consume_registration_attempt("active-ip", now=100 + index) is None
  assert consume_registration_attempt("active-ip", now=200) == 3500
  assert len(_attempts_by_ip["active-ip"]) == REGISTRATION_RATE_LIMIT_ATTEMPTS

  assert consume_registration_attempt(
    "other-ip",
    now=REGISTRATION_RATE_LIMIT_WINDOW_SECONDS + 1,
  ) is None
  assert "stale-ip" not in _attempts_by_ip


def test_resubmit_json_and_multipart_share_six_attempt_counter_separate_from_registration(monkeypatch):
  middleware = DriverRegistrationRateLimitMiddleware(FastAPI())
  monkeypatch.setattr("app.core.driver_registration_rate_limit.monotonic", lambda: 100.0)

  async def call_next(_request):
    return Response(status_code=200)

  def dispatch(path):
    scope = {
      "type": "http",
      "asgi": {"version": "3.0"},
      "http_version": "1.1",
      "method": "POST",
      "scheme": "http",
      "path": path,
      "raw_path": path.encode(),
      "query_string": b"",
      "root_path": "",
      "headers": [(b"x-forwarded-for", b"203.0.113.140")],
      "client": ("10.0.0.5", 1234),
      "server": ("test", 80),
    }
    return asyncio.run(middleware.dispatch(Request(scope), call_next))

  paths = [
    "/users/me/application/resubmit",
    "/users/me/application/resubmit-with-license-photo/",
  ] * 3
  assert all(dispatch(path).status_code == 200 for path in paths)
  denied = dispatch("/users/me/application/resubmit")
  assert denied.status_code == 429
  assert denied.headers["retry-after"] == str(REGISTRATION_RATE_LIMIT_WINDOW_SECONDS)
  assert consume_registration_attempt("203.0.113.140", now=100) is None
  assert DRIVER_APPLICATION_RESUBMIT_PATHS == frozenset(
    {
      "/users/me/application/resubmit",
      "/users/me/application/resubmit-with-license-photo",
    }
  )


def test_registration_limiter_shares_counter_with_multipart_path_and_trailing_slash():
  middleware = DriverRegistrationRateLimitMiddleware(FastAPI())
  paths = ["/auth/register-driver"] * 5 + [DRIVER_REGISTRATION_MULTIPART_PATH]

  async def call_next(_request):
    return Response(status_code=422)

  def dispatch(path):
    scope = {
      "type": "http",
      "asgi": {"version": "3.0"},
      "http_version": "1.1",
      "method": "POST",
      "scheme": "http",
      "path": path,
      "raw_path": path.encode(),
      "query_string": b"",
      "root_path": "",
      "headers": [(b"x-forwarded-for", b"203.0.113.80")],
      "client": ("10.0.0.5", 1234),
      "server": ("test", 80),
    }
    return asyncio.run(middleware.dispatch(Request(scope), call_next))

  for path in paths[:5]:
    assert dispatch(path).status_code == 422
  assert dispatch(paths[5]).status_code == 422
  assert dispatch("/auth/register-driver").status_code == 429

  reset_registration_rate_limit_state()
  for _ in range(REGISTRATION_RATE_LIMIT_ATTEMPTS - 1):
    assert dispatch("/auth/register-driver").status_code == 422
  trailing = dispatch(f"{DRIVER_REGISTRATION_MULTIPART_PATH}/")
  assert trailing.status_code == 422
  assert dispatch(DRIVER_REGISTRATION_MULTIPART_PATH).status_code == 429


@pytest.mark.parametrize("attempt_result", [422, 409, 503])
def test_limiter_counts_invalid_duplicate_and_storage_failure_responses(attempt_result):
  middleware = DriverRegistrationRateLimitMiddleware(FastAPI())
  next_status = [201]

  async def call_next(_request):
    return Response(status_code=next_status[0])

  def dispatch(path):
    scope = {
      "type": "http",
      "asgi": {"version": "3.0"},
      "http_version": "1.1",
      "method": "POST",
      "scheme": "http",
      "path": path,
      "raw_path": path.encode(),
      "query_string": b"",
      "root_path": "",
      "headers": [(b"x-forwarded-for", b"203.0.113.90")],
      "client": ("10.0.0.5", 1234),
      "server": ("test", 80),
    }
    return asyncio.run(middleware.dispatch(Request(scope), call_next))

  for _ in range(REGISTRATION_RATE_LIMIT_ATTEMPTS - 1):
    assert dispatch("/auth/register-driver").status_code == 201
  next_status[0] = attempt_result
  assert dispatch(DRIVER_REGISTRATION_MULTIPART_PATH).status_code == attempt_result
  next_status[0] = 201
  assert dispatch("/auth/register-driver").status_code == 429


def test_registration_with_photo_stores_only_private_path_and_uploads_jpeg(monkeypatch):
  uploaded = []
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "new_license_photo_path",
    lambda: "driver-applications/random.jpg",
  )
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "upload_license_photo",
    lambda path, content: uploaded.append((path, content)),
  )
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "delete_license_photo",
    lambda _path: None,
  )
  db = FakeSession()

  driver = driver_registration.register_driver(db, _payload(), b"normalized-jpeg")

  assert uploaded == [("driver-applications/random.jpg", b"normalized-jpeg")]
  assert driver.license_photo_path == "driver-applications/random.jpg"
  assert db.commit_count == 1
  audit = next(value for value in db.added if isinstance(value, AuditLog))
  assert audit.details == "Driver self-registration application submitted"
  assert audit.context == {"account_id": 101, "user_id": 202}
  assert "random.jpg" not in audit.details


def test_photo_upload_failure_rolls_back_without_adding_registration_rows(monkeypatch):
  deleted = []
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "new_license_photo_path",
    lambda: "driver-applications/random.jpg",
  )

  def fail_upload(_path, _content):
    raise driver_registration.license_photo_storage.LicensePhotoStorageError()

  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_license_photo", fail_upload)
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "delete_license_photo",
    lambda path: deleted.append(path),
  )
  db = FakeSession()

  with pytest.raises(HTTPException) as raised:
    driver_registration.register_driver(db, _payload(), b"normalized-jpeg")

  assert raised.value.status_code == 503
  assert db.added == []
  assert db.commit_count == 0
  assert db.rollback_count == 1
  assert deleted == ["driver-applications/random.jpg"]


def test_registration_uploads_selfie_to_private_path(monkeypatch):
  uploads = []
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_selfie_photo_path", lambda: "driver-selfies/random.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_selfie_photo", lambda path, content: uploads.append((path, content)))
  monkeypatch.setattr(driver_registration.license_photo_storage, "delete_selfie_photo", lambda _path: None)
  db = FakeSession()
  driver = driver_registration.register_driver(db, _payload(), selfie=b"normalized-selfie")
  assert uploads == [("driver-selfies/random.jpg", b"normalized-selfie")]
  assert driver.selfie_photo_path == "driver-selfies/random.jpg"
  assert driver.license_photo_path is None


def test_selfie_upload_failure_attempts_cleanup_for_both_objects(monkeypatch, caplog):
  deleted = []
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_license_photo_path", lambda: "driver-applications/license.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_selfie_photo_path", lambda: "driver-selfies/selfie.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_license_photo", lambda *_args: None)
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "upload_selfie_photo",
    lambda *_args: (_ for _ in ()).throw(RuntimeError("private selfie error")),
  )

  def delete_license(path):
    deleted.append(("license", path))
    raise RuntimeError("private delete failure")

  monkeypatch.setattr(driver_registration.license_photo_storage, "delete_license_photo", delete_license)
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "delete_selfie_photo",
    lambda path: deleted.append(("selfie", path)),
  )
  db = FakeSession()
  with pytest.raises(HTTPException) as caught:
    driver_registration.register_driver(db, _payload(), b"license", selfie=b"selfie")
  assert caught.value.status_code == 503
  assert deleted == [
    ("license", "driver-applications/license.jpg"),
    ("selfie", "driver-selfies/selfie.jpg"),
  ]
  assert "RuntimeError" in caplog.text
  assert "private delete failure" not in caplog.text
  assert db.added == []


def _fresh_photo_path_session(user):
  class Query:
    def filter(self, *_conditions):
      return self

    def first(self):
      return user

  class FreshSession:
    def __enter__(self):
      return self

    def __exit__(self, *_args):
      return False

    def query(self, _model):
      return Query()

  return FreshSession()


def _registration_session_with_commit_error():
  class CommitErrorSession(FakeSession):
    def commit(self):
      self.commit_count += 1
      raise RuntimeError("simulated uncertain registration commit")

  return CommitErrorSession()


def test_registration_commit_error_with_saved_both_photo_paths_keeps_both_objects(monkeypatch):
  deleted = []
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_license_photo_path", lambda: "new/license.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_selfie_photo_path", lambda: "new/selfie.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_license_photo", lambda *_args: None)
  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_selfie_photo", lambda *_args: None)
  monkeypatch.setattr(driver_registration.license_photo_storage, "delete_license_photo", deleted.append)
  monkeypatch.setattr(driver_registration.license_photo_storage, "delete_selfie_photo", deleted.append)
  db = _registration_session_with_commit_error()
  saved_user = SimpleNamespace(
    license_photo_path="new/license.jpg",
    selfie_photo_path="new/selfie.jpg",
  )
  monkeypatch.setattr(driver_registration, "SessionLocal", lambda: _fresh_photo_path_session(saved_user))

  driver = driver_registration.register_driver(
    db,
    _payload(),
    license_photo=b"license",
    selfie=b"selfie",
  )

  assert driver.license_photo_path == "new/license.jpg"
  assert driver.selfie_photo_path == "new/selfie.jpg"
  assert deleted == []


def test_registration_commit_error_with_no_saved_row_deletes_both_new_objects(monkeypatch):
  deleted = []
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_license_photo_path", lambda: "new/license.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_selfie_photo_path", lambda: "new/selfie.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_license_photo", lambda *_args: None)
  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_selfie_photo", lambda *_args: None)
  monkeypatch.setattr(driver_registration.license_photo_storage, "delete_license_photo", deleted.append)
  monkeypatch.setattr(driver_registration.license_photo_storage, "delete_selfie_photo", deleted.append)
  db = _registration_session_with_commit_error()
  monkeypatch.setattr(driver_registration, "SessionLocal", lambda: _fresh_photo_path_session(None))

  with pytest.raises(RuntimeError, match="uncertain registration commit"):
    driver_registration.register_driver(db, _payload(), license_photo=b"license", selfie=b"selfie")

  assert deleted == ["new/license.jpg", "new/selfie.jpg"]


def test_registration_commit_error_with_failed_fresh_read_keeps_both_new_objects(monkeypatch, caplog):
  deleted = []
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_license_photo_path", lambda: "new/license.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "new_selfie_photo_path", lambda: "new/selfie.jpg")
  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_license_photo", lambda *_args: None)
  monkeypatch.setattr(driver_registration.license_photo_storage, "upload_selfie_photo", lambda *_args: None)
  monkeypatch.setattr(driver_registration.license_photo_storage, "delete_license_photo", deleted.append)
  monkeypatch.setattr(driver_registration.license_photo_storage, "delete_selfie_photo", deleted.append)
  monkeypatch.setattr(
    driver_registration,
    "SessionLocal",
    lambda: (_ for _ in ()).throw(OSError("private re-read error")),
  )

  with pytest.raises(RuntimeError, match="uncertain registration commit"):
    driver_registration.register_driver(
      _registration_session_with_commit_error(),
      _payload(),
      license_photo=b"license",
      selfie=b"selfie",
    )

  assert deleted == []
  assert "OSError" in caplog.text
  assert "private re-read error" not in caplog.text


def test_database_failure_after_photo_upload_rolls_back_and_deletes_object(monkeypatch):
  uploaded = []
  deleted = []
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "new_license_photo_path",
    lambda: "driver-applications/random.jpg",
  )
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "upload_license_photo",
    lambda path, content: uploaded.append((path, content)),
  )
  monkeypatch.setattr(
    driver_registration.license_photo_storage,
    "delete_license_photo",
    lambda path: deleted.append(path),
  )
  db = FakeSession(fail_on_flush=1)

  with pytest.raises(HTTPException) as raised:
    driver_registration.register_driver(db, _payload(), b"normalized-jpeg")

  assert raised.value.status_code == 409
  assert uploaded == [("driver-applications/random.jpg", b"normalized-jpeg")]
  assert deleted == ["driver-applications/random.jpg"]
  assert db.rollback_count == 1
  assert db.commit_count == 0
