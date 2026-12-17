from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.enums import AccountRole, AccountStatus
from app.models.account import Account
from app.models.user import User
from app.routers import users as users_router
from app.schemas.user import UserUpdate


class ProfileQuery:
  def __init__(self, db, model):
    self.db = db
    self.model = model

  def filter(self, *_conditions):
    self.db.filters.setdefault(self.model, []).append(_conditions)
    return self

  def first(self):
    if self.model is Account:
      return self.db.account_username_conflict
    if self.model is User:
      self.db.user_queries += 1
      if self.db.user_queries == 1:
        return self.db.user
      return self.db.user_phone_conflict
    return None


class ProfileSession:
  def __init__(
    self,
    user,
    account_username_conflict=None,
    user_phone_conflict=None,
    fail_commit=False,
  ):
    self.user = user
    self.account_username_conflict = account_username_conflict
    self.user_phone_conflict = user_phone_conflict
    self.user_queries = 0
    self.commit_count = 0
    self.filters = {}
    self.fail_commit = fail_commit
    self.rollback_count = 0

  def query(self, model):
    return ProfileQuery(self, model)

  def commit(self):
    self.commit_count += 1
    if self.fail_commit:
      raise IntegrityError("update", {}, ValueError("simulated unique violation"))

  def rollback(self):
    self.rollback_count += 1

  def refresh(self, _row):
    pass


def _profile(old_phone="09123456789", username=None):
  now = datetime(2026, 12, 17, tzinfo=timezone.utc)
  account = SimpleNamespace(
    account_id=10,
    account_code="TEST000010",
    username=username or old_phone,
    email=None,
    role=AccountRole.DRIVER,
    status=AccountStatus.ACTIVE,
    created_on=now,
    last_login=now,
    must_change_password=False,
    password_hash="test-hash",
  )
  user = SimpleNamespace(
    user_id=20,
    driver_id="TEST-D-20",
    first_name="Test",
    last_name="Driver",
    contact_number=old_phone,
    email=None,
    license_num="TESTLIC2026",
    license_expiry=now,
    vehicle_plate_number=None,
    account=account,
  )
  return user, account


def _update_phone(monkeypatch, user, account, db, new_phone):
  monkeypatch.setattr(users_router, "verify_password", lambda *_args: True)
  monkeypatch.setattr(users_router, "log_action", lambda *_args, **_kwargs: None)
  monkeypatch.setattr(users_router, "notify_driver_profile_updated", lambda *_args: None)
  return users_router.update_my_profile(
    payload=UserUpdate(contact_number=new_phone, current_password="test-password"),
    request=SimpleNamespace(),
    db=db,
    current_account=account,
  )


def test_profile_phone_update_moves_default_username_to_new_phone(monkeypatch):
  old_phone = "09123456789"
  new_phone = "09987654321"
  user, account = _profile(old_phone=old_phone)
  db = ProfileSession(user)

  response = _update_phone(monkeypatch, user, account, db, new_phone)

  assert user.contact_number == new_phone
  assert account.username == new_phone
  assert response.account.username == new_phone
  assert db.commit_count == 1


def test_profile_phone_update_preserves_custom_username(monkeypatch):
  new_phone = "09987654321"
  user, account = _profile(username="custom.driver")
  db = ProfileSession(user)

  response = _update_phone(monkeypatch, user, account, db, new_phone)

  assert user.contact_number == new_phone
  assert account.username == "custom.driver"
  assert response.account.username == "custom.driver"


def test_profile_phone_update_username_collision_keeps_existing_409(monkeypatch):
  new_phone = "09987654321"
  user, account = _profile()
  db = ProfileSession(user, account_username_conflict=object())

  with pytest.raises(HTTPException) as caught:
    _update_phone(monkeypatch, user, account, db, new_phone)

  assert caught.value.status_code == 409
  assert caught.value.detail == "That phone number is already in use"
  assert user.contact_number == "09123456789"
  assert account.username == "09123456789"
  assert db.commit_count == 0


def test_custom_username_phone_change_checks_other_account_and_user_phones(monkeypatch):
  new_phone = "09987654321"
  user, account = _profile(username="custom.driver")
  db = ProfileSession(
    user,
    account_username_conflict=object(),
    user_phone_conflict=object(),
  )

  with pytest.raises(HTTPException) as caught:
    _update_phone(monkeypatch, user, account, db, new_phone)

  assert caught.value.status_code == 409
  assert caught.value.detail == "That phone number is already in use"
  account_filters = " ".join(str(item) for item in db.filters[Account][0])
  user_filters = " ".join(str(item) for item in db.filters[User][1])
  assert "lower(accounts.username)" in account_filters
  assert "accounts.account_id !=" in account_filters
  assert "users.contact_number =" in user_filters
  assert "users.user_id !=" in user_filters
  assert user.contact_number == "09123456789"
  assert account.username == "custom.driver"
  assert db.commit_count == 0


def test_profile_same_phone_does_not_conflict_with_own_account_or_user(monkeypatch):
  phone = "09123456789"
  user, account = _profile(old_phone=phone)
  db = ProfileSession(
    user,
    account_username_conflict=object(),
    user_phone_conflict=object(),
  )

  response = _update_phone(monkeypatch, user, account, db, phone)

  assert user.contact_number == phone
  assert account.username == phone
  assert response.account.username == phone
  assert Account not in db.filters
  assert db.user_queries == 1
  assert db.commit_count == 1


def test_profile_phone_update_integrity_error_rolls_back_to_existing_409(monkeypatch):
  user, account = _profile()
  db = ProfileSession(user, fail_commit=True)

  with pytest.raises(HTTPException) as caught:
    _update_phone(monkeypatch, user, account, db, "09987654321")

  assert caught.value.status_code == 409
  assert caught.value.detail == "That phone number is already in use"
  assert db.commit_count == 1
  assert db.rollback_count == 1
