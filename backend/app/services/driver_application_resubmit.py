from datetime import datetime
from types import SimpleNamespace

from fastapi import HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.enums import AuditAction
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.user import (
  DriverApplicationResubmitRequest,
  DriverApplicationResubmitResponse,
)
from app.schemas.validators import validate_driver_username
from app.services.driver_registration import (
  PH_TIMEZONE,
  _duplicate_field,
  _license_expiry_date_in_ph,
  _raise_duplicate,
)


RESUBMIT_NOT_REJECTED_MESSAGE = "Only rejected applications can be resubmitted."
RESUBMIT_CLAIM_FAILED_MESSAGE = "This application is no longer available for resubmission."
RESUBMIT_CONFLICT_MESSAGE = "Application could not be resubmitted because of a conflicting record."


def build_resubmit_claim_statement(user_id: int):
  return (
    update(User)
    .where(
      User.user_id == user_id,
      User.application_status == "rejected",
    )
    .values(
      application_status="pending",
      submitted_at=func.now(),
      last_followup_at=None,
    )
    .returning(User.user_id)
  )


def _resubmit_candidate(
  driver: User,
  account: Account,
  payload: DriverApplicationResubmitRequest,
):
  supplied = payload.model_fields_set
  phone = payload.contact_number if "contact_number" in supplied else driver.contact_number
  first_name = payload.first_name if "first_name" in supplied else driver.first_name
  last_name = payload.last_name if "last_name" in supplied else driver.last_name
  license_num = payload.license_num if "license_num" in supplied else driver.license_num
  license_expiry = payload.license_expiry if "license_expiry" in supplied else driver.license_expiry
  email = payload.email if "email" in supplied else driver.email

  if payload.username is not None:
    username = validate_driver_username(payload.username, phone)
  elif account.username == driver.contact_number:
    username = phone
  else:
    username = account.username
    if username.isdigit() and username != phone:
      raise ValueError("A numeric username must match your phone number")

  candidate = SimpleNamespace(
    first_name=first_name,
    last_name=last_name,
    contact_number=phone,
    username=username,
    license_num=license_num,
    license_expiry=license_expiry,
    email=email,
  )
  return candidate, supplied


def resubmit_driver_application(
  db: Session,
  account: Account,
  payload: DriverApplicationResubmitRequest,
) -> DriverApplicationResubmitResponse:
  driver = db.query(User).filter(User.account_id == account.account_id).first()
  if driver is None:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="No driver application linked to this account",
    )
  if driver.application_status != "rejected":
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=RESUBMIT_NOT_REJECTED_MESSAGE,
    )

  try:
    candidate, supplied = _resubmit_candidate(driver, account, payload)
    # The license date is compared in the same Philippine-local convention as registration.
    if _license_expiry_date_in_ph(candidate.license_expiry) < datetime.now(PH_TIMEZONE).date():
      raise ValueError("Driver license has expired.")
  except ValueError as exc:
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

  duplicate_field = _duplicate_field(
    db,
    candidate,
    exclude_user_id=driver.user_id,
    exclude_account_id=account.account_id,
  )
  if duplicate_field:
    _raise_duplicate(duplicate_field)

  user_id = driver.user_id
  account_id = account.account_id
  driver_public_id = driver.driver_id
  user_changes = {}
  for field in ("first_name", "last_name", "contact_number", "license_num", "license_expiry"):
    if field in supplied:
      user_changes[field] = getattr(candidate, field)
  if "email" in supplied:
    user_changes["email"] = str(candidate.email).strip().lower() if candidate.email is not None else None

  account_changes = {}
  if candidate.username != account.username:
    account_changes["username"] = candidate.username
  if "email" in supplied:
    account_changes["email"] = str(candidate.email).strip().lower() if candidate.email is not None else None

  try:
    claim_result = db.execute(build_resubmit_claim_statement(user_id))
    claimed_user_id = claim_result.scalar_one_or_none()
    if claimed_user_id is None:
      db.rollback()
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=RESUBMIT_CLAIM_FAILED_MESSAGE,
      )
    if user_changes:
      db.execute(update(User).where(User.user_id == user_id).values(**user_changes))
    if account_changes:
      db.execute(update(Account).where(Account.account_id == account_id).values(**account_changes))
    db.add(
      AuditLog(
        actor_id=account_id,
        actor_type="account",
        action=AuditAction.UPDATE,
        target_table="users",
        target_id=user_id,
        details="Driver application resubmitted",
        context={"account_id": account_id, "user_id": user_id},
      )
    )
    db.commit()
  except HTTPException:
    raise
  except IntegrityError as exc:
    db.rollback()
    duplicate_field = _duplicate_field(
      db,
      candidate,
      exclude_user_id=user_id,
      exclude_account_id=account_id,
    )
    if duplicate_field:
      _raise_duplicate(duplicate_field)
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=RESUBMIT_CONFLICT_MESSAGE,
    ) from exc
  except Exception:
    db.rollback()
    raise

  return DriverApplicationResubmitResponse(
    driver_id=driver_public_id,
    application_status="pending",
  )
