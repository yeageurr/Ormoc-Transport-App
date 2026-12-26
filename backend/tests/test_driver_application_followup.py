import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
import httpx
from sqlalchemy.dialects import postgresql
from sqlalchemy.sql.dml import Update

from app.database import get_db
from app.enums import AccountRole
from app.models.user import User
from app.routers import users as users_router
from app.routers.users import get_my_application_status
from app.services import driver_application_followup as followup
from app.services import email_service


class FakeResult:
  def __init__(self, scalar=None, rowcount=0):
    self._scalar = scalar
    self.rowcount = rowcount

  def scalar_one(self):
    return self._scalar

  def scalar_one_or_none(self):
    return self._scalar


class SharedUser:
  def __init__(
    self,
    *,
    user_id=41,
    account_id=15,
    driver_id="DRV-0041",
    application_status="pending",
    submitted_at=None,
    last_followup_at=None,
    rejection_reason=None,
    first_name="Test",
    last_name="Driver",
    contact_number="09171234567",
    email="test@example.test",
    license_num="TEST123456789",
    license_expiry=None,
    selfie_photo_path=None,
  ):
    self.user_id = user_id
    self.account_id = account_id
    self.driver_id = driver_id
    self.application_status = application_status
    self.submitted_at = submitted_at
    self.last_followup_at = last_followup_at
    self.rejection_reason = rejection_reason
    self.first_name = first_name
    self.last_name = last_name
    self.contact_number = contact_number
    self.email = email
    self.license_num = license_num
    self.license_expiry = license_expiry
    self.selfie_photo_path = selfie_photo_path

  def snapshot(self):
    return SimpleNamespace(**self.__dict__)


class FakeQuery:
  def __init__(self, state):
    self.state = state

  def filter(self, *_conditions):
    return self

  def first(self):
    with self.state.lock:
      return FakeUserSnapshot(self.state)


class FakeUserSnapshot:
  def __init__(self, state):
    object.__setattr__(self, "_state", state)
    object.__setattr__(self, "_values", state.user.snapshot().__dict__)

  def __getattr__(self, name):
    if self._state.expire_after_commit and self._state.commits:
      raise AssertionError(f"ORM attribute {name} accessed after commit")
    try:
      return self._values[name]
    except KeyError as exc:
      raise AttributeError(name) from exc


class FakeDatabase:
  def __init__(self, user, now):
    self.user = user
    self.now = now
    self.lock = threading.Lock()
    self.claims = 0
    self.releases = 0
    self.commits = 0
    self.rollbacks = 0
    self.statements = []
    self.force_newer_claim_before_release = False
    self.expire_after_commit = False
    self.release_error = None

  def query(self, model):
    assert model is User
    return FakeQuery(self)

  def execute(self, statement):
    self.statements.append(statement)
    if not isinstance(statement, Update):
      return FakeResult(self.now)

    compiled = statement.compile(dialect=postgresql.dialect())
    sql = compiled.string
    if statement._returning:
      with self.lock:
        if self.user.application_status != "pending":
          return FakeResult()
        if self.user.submitted_at is None:
          return FakeResult()
        if self.user.submitted_at > self.now - timedelta(hours=6):
          return FakeResult()
        if (
          self.user.last_followup_at is not None
          and self.user.last_followup_at > self.now - timedelta(minutes=3)
        ):
          return FakeResult()
        assert "UPDATE users SET last_followup_at=now()" in sql
        assert "RETURNING users.last_followup_at" in sql
        self.user.last_followup_at = self.now
        self.claims += 1
        return FakeResult(self.now)

    params = compiled.params
    expected_claim = params["last_followup_at_1"]
    previous_value = params["last_followup_at"]
    if self.release_error is not None:
      raise self.release_error
    with self.lock:
      if self.force_newer_claim_before_release:
        self.user.last_followup_at = self.now + timedelta(minutes=1)
      if self.user.last_followup_at != expected_claim:
        return FakeResult(rowcount=0)
      self.user.last_followup_at = previous_value
      self.releases += 1
      return FakeResult(rowcount=1)

  def commit(self):
    self.commits += 1

  def rollback(self):
    self.rollbacks += 1


def _eligible_user(now, **kwargs):
  kwargs.setdefault("submitted_at", now - timedelta(hours=6))
  return SharedUser(**kwargs)


def _call(db, monkeypatch, *, email="admin@example.test", sender=None):
  monkeypatch.setenv("ADMIN_NOTIFY_EMAIL", email)
  if sender is not None:
    monkeypatch.setattr(followup, "send_account_activity_email", sender)
  return followup.send_driver_application_followup(db, account_id=15)


def test_followup_refuses_before_six_hours_and_allows_exact_boundary(monkeypatch):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  too_early = FakeDatabase(
    SharedUser(submitted_at=now - timedelta(hours=6) + timedelta(microseconds=1)),
    now,
  )
  monkeypatch.delenv("ADMIN_NOTIFY_EMAIL", raising=False)
  with pytest.raises(HTTPException) as caught:
    followup.send_driver_application_followup(too_early, account_id=15)
  assert caught.value.status_code == 409
  assert "available at" in caught.value.detail
  assert too_early.claims == 0

  exact_boundary = FakeDatabase(_eligible_user(now), now)
  response = _call(exact_boundary, monkeypatch, sender=lambda *_args: None)
  assert response.followup_cooldown_until == now + timedelta(minutes=3)
  assert exact_boundary.claims == 1


def test_cooldown_refusal_retry_after_rounds_up_and_exact_boundary_is_allowed(monkeypatch):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  almost_ready = _eligible_user(
    now,
    last_followup_at=now - timedelta(minutes=3) + timedelta(seconds=1, microseconds=200_000),
  )
  db = FakeDatabase(almost_ready, now)
  monkeypatch.setenv("ADMIN_NOTIFY_EMAIL", "admin@example.test")

  with pytest.raises(HTTPException) as caught:
    followup.send_driver_application_followup(db, account_id=15)
  assert caught.value.status_code == 429
  assert caught.value.headers["Retry-After"] == "2"
  assert db.claims == 0

  at_boundary = FakeDatabase(
    _eligible_user(now, last_followup_at=now - timedelta(minutes=3)),
    now,
  )
  response = _call(at_boundary, monkeypatch, sender=lambda *_args: None)
  assert response.followup_cooldown_until == now + timedelta(minutes=3)
  assert at_boundary.claims == 1


def test_real_app_handler_preserves_followup_retry_after_with_fake_dependencies():
  from app.main import app

  route = next(
    route
    for route in users_router.router.routes
    if getattr(route, "path", None) == "/me/application/followup"
  )
  role_dependency = next(
    dependency.call
    for dependency in route.dependant.dependencies
    if getattr(dependency.call, "_required_roles", ()) == (AccountRole.DRIVER,)
  )

  async def fake_cooldown_dependency():
    raise HTTPException(
      status_code=429,
      detail="Please wait until 2026-12-17T08:01:00+00:00 before following up again.",
      headers={"Retry-After": "60"},
    )

  async def fake_database_dependency():
    yield object()

  app.dependency_overrides[role_dependency] = fake_cooldown_dependency
  app.dependency_overrides[get_db] = fake_database_dependency
  try:
    async def request_real_app():
      transport = httpx.ASGITransport(app=app)
      async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post("/users/me/application/followup")

    response = asyncio.run(request_real_app())
  finally:
    app.dependency_overrides.pop(role_dependency, None)
    app.dependency_overrides.pop(get_db, None)

  assert response.status_code == 429
  assert response.headers["Retry-After"] == "60"
  assert response.json() == {
    "error": {
      "code": 429,
      "message": "Please wait until 2026-12-17T08:01:00+00:00 before following up again.",
      "details": None,
    }
  }


@pytest.mark.parametrize("application_status", ["approved", "rejected"])
def test_non_pending_application_is_refused_before_missing_setting(application_status, monkeypatch):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  db = FakeDatabase(
    _eligible_user(now, application_status=application_status),
    now,
  )
  monkeypatch.delenv("ADMIN_NOTIFY_EMAIL", raising=False)

  with pytest.raises(HTTPException) as caught:
    followup.send_driver_application_followup(db, account_id=15)

  assert caught.value.status_code == 409
  assert db.claims == 0


def test_pending_without_submission_time_fails_closed_for_status_and_endpoint(monkeypatch):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  user = SharedUser(submitted_at=None)
  status_response = get_my_application_status(FakeDatabase(user, now), SimpleNamespace(account_id=15))
  assert status_response.followup_available_at is None
  assert status_response.can_follow_up is False

  db = FakeDatabase(user, now)
  monkeypatch.delenv("ADMIN_NOTIFY_EMAIL", raising=False)
  with pytest.raises(HTTPException) as caught:
    followup.send_driver_application_followup(db, account_id=15)
  assert caught.value.status_code == 409
  assert "Submission time is unavailable" in caught.value.detail
  assert db.claims == 0


@pytest.mark.parametrize(
  ("user", "expected_status"),
  [
    (lambda now: SharedUser(application_status="approved", submitted_at=now), False),
    (lambda now: SharedUser(application_status="rejected", submitted_at=now), False),
    (lambda now: SharedUser(application_status="pending", submitted_at=None), False),
    (lambda now: SharedUser(application_status="pending", submitted_at=now), False),
    (lambda now: SharedUser(application_status="pending", submitted_at=now - timedelta(hours=6)), True),
    (
      lambda now: SharedUser(
        application_status="pending",
        submitted_at=now - timedelta(hours=6),
        last_followup_at=now - timedelta(minutes=2),
      ),
      False,
    ),
    (
      lambda now: SharedUser(
        application_status="pending",
        submitted_at=now - timedelta(hours=6),
        last_followup_at=now - timedelta(minutes=3),
      ),
      True,
    ),
  ],
)
def test_application_status_followup_fields_by_state(user, expected_status):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  record = user(now)
  response = get_my_application_status(
    FakeDatabase(record, now),
    SimpleNamespace(account_id=15, username="test.driver"),
  )

  assert response.application_status == record.application_status
  assert response.has_selfie is (record.selfie_photo_path is not None)
  assert response.submitted_at == record.submitted_at
  assert response.rejection_reason is None
  assert response.server_time == now
  assert response.can_follow_up is expected_status
  if record.application_status == "pending" and record.submitted_at is not None:
    assert response.followup_available_at == record.submitted_at + timedelta(hours=6)
  else:
    assert response.followup_available_at is None
  if record.last_followup_at and record.last_followup_at + timedelta(minutes=3) > now:
    assert response.followup_cooldown_until == record.last_followup_at + timedelta(minutes=3)
  else:
    assert response.followup_cooldown_until is None


@pytest.mark.parametrize("admin_address", [None, "", "   "])
def test_missing_or_blank_admin_setting_returns_503_without_claim(admin_address, monkeypatch, caplog):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  db = FakeDatabase(_eligible_user(now), now)
  if admin_address is None:
    monkeypatch.delenv("ADMIN_NOTIFY_EMAIL", raising=False)
  else:
    monkeypatch.setenv("ADMIN_NOTIFY_EMAIL", admin_address)

  with pytest.raises(HTTPException) as caught:
    followup.send_driver_application_followup(db, account_id=15)

  assert caught.value.status_code == 503
  assert db.claims == 0
  assert "ADMIN_NOTIFY_EMAIL is missing" in caplog.text
  assert "admin@example.test" not in caplog.text


@pytest.mark.parametrize(
  "user",
  [
    lambda now: SharedUser(application_status="approved", submitted_at=now),
    lambda now: SharedUser(application_status="pending", submitted_at=now + timedelta(hours=1)),
    lambda now: SharedUser(
      application_status="pending",
      submitted_at=now - timedelta(hours=6),
      last_followup_at=now - timedelta(minutes=2),
    ),
  ],
)
def test_ineligible_or_cooling_down_request_precedes_missing_setting(user, monkeypatch):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  db = FakeDatabase(user(now), now)
  monkeypatch.delenv("ADMIN_NOTIFY_EMAIL", raising=False)

  with pytest.raises(HTTPException) as caught:
    followup.send_driver_application_followup(db, account_id=15)

  assert caught.value.status_code in (409, 429)
  assert db.claims == 0


def test_email_failure_returns_503_and_restores_previous_timestamp(monkeypatch, caplog):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  previous = now - timedelta(minutes=10)
  user = _eligible_user(now, last_followup_at=previous)
  db = FakeDatabase(user, now)
  def fail_send(*_args):
    raise email_service.EmailDeliveryError("fake failure")

  with pytest.raises(HTTPException) as caught:
    _call(db, monkeypatch, sender=fail_send)

  assert caught.value.status_code == 503
  assert db.claims == 1
  assert db.releases == 1
  assert db.user.last_followup_at == previous
  assert "EmailDeliveryError" in caplog.text
  assert "fake failure" not in caplog.text


def test_release_failure_log_contains_exception_type_but_not_message(monkeypatch, caplog):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  db = FakeDatabase(_eligible_user(now), now)
  db.release_error = RuntimeError("sensitive release details")
  def fail_send(*_args):
    raise email_service.EmailDeliveryError("sensitive send details")

  with pytest.raises(HTTPException) as caught:
    _call(db, monkeypatch, sender=fail_send)

  assert caught.value.status_code == 503
  assert "EmailDeliveryError" in caplog.text
  assert "RuntimeError" in caplog.text
  assert "sensitive send details" not in caplog.text
  assert "sensitive release details" not in caplog.text


def test_followup_does_not_touch_orm_attributes_after_claim_commit(monkeypatch):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  db = FakeDatabase(_eligible_user(now), now)
  db.expire_after_commit = True
  sent = []

  response = _call(db, monkeypatch, sender=lambda *args: sent.append(args))

  assert db.commits == 1
  assert response.followup_cooldown_until == now + timedelta(minutes=3)
  assert len(sent) == 1


def test_failed_release_does_not_overwrite_a_newer_claim(monkeypatch):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  user = _eligible_user(now)
  db = FakeDatabase(user, now)
  db.force_newer_claim_before_release = True
  def fail_send(*_args):
    raise email_service.EmailDeliveryError("fake failure")

  with pytest.raises(HTTPException) as caught:
    _call(db, monkeypatch, sender=fail_send)

  assert caught.value.status_code == 503
  assert db.releases == 0
  assert db.user.last_followup_at == now + timedelta(minutes=1)


def test_claim_is_atomic_two_simultaneous_requests_send_one_email(monkeypatch):
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  state = FakeDatabase(_eligible_user(now), now)
  send_lock = threading.Lock()
  sent = []
  monkeypatch.setenv("ADMIN_NOTIFY_EMAIL", "admin@example.test")
  def send(*args):
    with send_lock:
      sent.append(args)
  monkeypatch.setattr(followup, "send_account_activity_email", send)

  def submit():
    return followup.send_driver_application_followup(state, account_id=15)

  with ThreadPoolExecutor(max_workers=2) as executor:
    futures = [executor.submit(submit) for _ in range(2)]
    results = []
    failures = []
    for future in futures:
      try:
        results.append(future.result())
      except HTTPException as exc:
        failures.append(exc)

  assert len(sent) == 1
  assert state.claims == 1
  assert len(results) == 1
  assert len(failures) == 1
  assert failures[0].status_code == 429


class FakeSMTP:
  messages: list[EmailMessage] = []

  def __init__(self, *_args, **_kwargs):
    pass

  def __enter__(self):
    return self

  def __exit__(self, *_args):
    return False

  def ehlo(self):
    pass

  def starttls(self):
    pass

  def login(self, *_args):
    pass

  def send_message(self, message):
    self.messages.append(message)


def test_followup_email_subject_and_rendered_body_have_only_public_id_and_submission_time(monkeypatch):
  FakeSMTP.messages = []
  monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
  monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
  monkeypatch.setenv("SMTP_USERNAME", "sender@example.test")
  monkeypatch.setenv("SMTP_PASSWORD", "fake-password")
  monkeypatch.setenv("SMTP_FROM_EMAIL", "sender@example.test")
  monkeypatch.setenv("SMTP_USE_TLS", "false")
  now = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
  submitted_at = now - timedelta(hours=7, minutes=12)
  user = _eligible_user(
    now,
    driver_id="DRV-PUBLIC-77",
    submitted_at=submitted_at,
  )
  user.first_name = "SensitiveName"
  user.contact_number = "09991234567"
  user.license_num = "LICENSE-SECRET"
  db = FakeDatabase(user, now)
  monkeypatch.setenv("ADMIN_NOTIFY_EMAIL", "admin@example.test")

  followup.send_driver_application_followup(db, account_id=15)

  message = FakeSMTP.messages[0]
  subject = message["Subject"]
  body = message.get_body(preferencelist=("plain",)).get_content()
  submitted_text = submitted_at.isoformat()
  assert "DRV-PUBLIC-77" in subject and submitted_text in subject
  assert "DRV-PUBLIC-77" in body and submitted_text in body
  assert "Greetings," in body
  assert "Best regards,\nOrmoc Transport App" in body
  for forbidden in ("SensitiveName", "09991234567", "LICENSE-SECRET"):
    assert forbidden not in subject
    assert forbidden not in body

