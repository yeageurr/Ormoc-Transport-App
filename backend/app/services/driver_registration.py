from datetime import datetime, timezone
import logging
from typing import Protocol
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.enums import AccountRole, AccountStatus, AuditAction
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.auth import DriverRegistrationRequest
from app.services.account_service import generate_account_code, generate_driver_id
from app.services import license_photo_storage


logger = logging.getLogger(__name__)


PH_TIMEZONE = ZoneInfo("Asia/Manila")


class DriverDuplicateCandidate(Protocol):
  contact_number: str
  username: str | None
  license_num: str
  email: object | None


_DUPLICATE_MESSAGES = {
  "contact_number": "contact_number is already registered.",
  "username": "username is already registered.",
  "license_num": "license_num is already registered.",
  "email": "email is already registered.",
}


def _license_expiry_date_in_ph(value: datetime):
  if value.tzinfo is None:
    value = value.replace(tzinfo=timezone.utc)
  return value.astimezone(PH_TIMEZONE).date()


def _raise_duplicate(field: str) -> None:
  raise HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail=_DUPLICATE_MESSAGES[field],
  )


def _duplicate_field(
  db: Session,
  payload: DriverDuplicateCandidate,
  exclude_user_id: int | None = None,
  exclude_account_id: int | None = None,
) -> str | None:
  account_phone_filters = [Account.username == payload.contact_number]
  if exclude_account_id is not None:
    account_phone_filters.append(Account.account_id != exclude_account_id)
  user_phone_filters = [User.contact_number == payload.contact_number]
  if exclude_user_id is not None:
    user_phone_filters.append(User.user_id != exclude_user_id)
  if (
    db.query(Account).filter(*account_phone_filters).first()
    or db.query(User).filter(*user_phone_filters).first()
  ):
    return "contact_number"
  username = payload.username or payload.contact_number
  if username.lower() != payload.contact_number.lower():
    username_filters = [func.lower(Account.username) == username.lower()]
    if exclude_account_id is not None:
      username_filters.append(Account.account_id != exclude_account_id)
    if db.query(Account).filter(*username_filters).first():
      return "username"
  license_filters = [User.license_num == payload.license_num]
  if exclude_user_id is not None:
    license_filters.append(User.user_id != exclude_user_id)
  if db.query(User).filter(*license_filters).first():
    return "license_num"
  if payload.email is not None:
    normalized_email = str(payload.email).strip().lower()
    account_email_filters = [func.lower(Account.email) == normalized_email]
    user_email_filters = [func.lower(User.email) == normalized_email]
    if exclude_account_id is not None:
      account_email_filters.append(Account.account_id != exclude_account_id)
    if exclude_user_id is not None:
      user_email_filters.append(User.user_id != exclude_user_id)
    if (
      db.query(Account).filter(*account_email_filters).first()
      or db.query(User).filter(*user_email_filters).first()
    ):
      return "email"
  return None


def _discard_uploaded_license_photo(path: str | None) -> None:
  if path is None:
    return
  try:
    license_photo_storage.delete_license_photo(path)
  except license_photo_storage.LicensePhotoStorageError as exc:
    # Never log the object path, applicant details, or the provider response.
    logger.error("License photo cleanup failed after registration error (%s)", type(exc).__name__)


def register_driver(
  db: Session,
  payload: DriverRegistrationRequest,
  license_photo: bytes | None = None,
) -> User:
  if _license_expiry_date_in_ph(payload.license_expiry) < datetime.now(PH_TIMEZONE).date():
    raise HTTPException(
      status_code=422,
      detail="Driver license has expired.",
    )

  duplicate_field = _duplicate_field(db, payload)
  if duplicate_field:
    _raise_duplicate(duplicate_field)

  email = str(payload.email).strip().lower() if payload.email is not None else None
  username = payload.username or payload.contact_number
  photo_path = None
  if license_photo is not None:
    photo_path = license_photo_storage.new_license_photo_path()
    try:
      license_photo_storage.upload_license_photo(photo_path, license_photo)
    except license_photo_storage.LicensePhotoStorageError as exc:
      db.rollback()
      # A provider may have stored the object even when its response was lost.
      _discard_uploaded_license_photo(photo_path)
      raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="License photo storage is unavailable.",
      ) from exc

  try:
    account = Account(
      account_code=generate_account_code(db),
      username=username,
      email=email,
      password_hash=hash_password(payload.password),
      role=AccountRole.DRIVER,
      status=AccountStatus.ACTIVE,
      must_change_password=False,
    )
    db.add(account)
    db.flush()
    driver = User(
      driver_id=generate_driver_id(db),
      account_id=account.account_id,
      first_name=payload.first_name,
      last_name=payload.last_name,
      contact_number=payload.contact_number,
      email=email,
      license_num=payload.license_num,
      license_expiry=payload.license_expiry,
      application_status="pending",
      submitted_at=datetime.now(timezone.utc),
      license_photo_path=photo_path,
    )
    db.add(driver)
    db.flush()
    db.add(
      AuditLog(
        actor_id=None,
        actor_type="public",
        action=AuditAction.CREATE,
        target_table="users",
        target_id=driver.user_id,
        details="Driver self-registration application submitted",
        context={"account_id": account.account_id, "user_id": driver.user_id},
      )
    )
    db.commit()
    return driver
  except IntegrityError as exc:
    db.rollback()
    _discard_uploaded_license_photo(photo_path)
    duplicate_field = _duplicate_field(db, payload)
    if duplicate_field:
      _raise_duplicate(duplicate_field)
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="Registration could not be completed because of a conflicting record.",
    ) from exc
  except Exception:
    db.rollback()
    _discard_uploaded_license_photo(photo_path)
    raise
