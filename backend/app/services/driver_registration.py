from datetime import datetime, timezone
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


PH_TIMEZONE = ZoneInfo("Asia/Manila")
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


def _duplicate_field(db: Session, payload: DriverRegistrationRequest) -> str | None:
  if (
    db.query(Account).filter(Account.username == payload.contact_number).first()
    or db.query(User).filter(User.contact_number == payload.contact_number).first()
  ):
    return "contact_number"
  username = payload.username or payload.contact_number
  if username.lower() != payload.contact_number.lower() and db.query(Account).filter(
    func.lower(Account.username) == username.lower()
  ).first():
    return "username"
  if db.query(User).filter(User.license_num == payload.license_num).first():
    return "license_num"
  if payload.email is not None:
    normalized_email = str(payload.email).strip().lower()
    if (
      db.query(Account).filter(func.lower(Account.email) == normalized_email).first()
      or db.query(User).filter(func.lower(User.email) == normalized_email).first()
    ):
      return "email"
  return None


def register_driver(db: Session, payload: DriverRegistrationRequest) -> User:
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

  try:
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
    duplicate_field = _duplicate_field(db, payload)
    if duplicate_field:
      _raise_duplicate(duplicate_field)
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="Registration could not be completed because of a conflicting record.",
    ) from exc
