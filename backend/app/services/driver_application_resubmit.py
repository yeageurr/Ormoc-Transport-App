from datetime import datetime
import logging
from types import SimpleNamespace

from fastapi import HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import SessionLocal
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
from app.services import license_photo_storage


RESUBMIT_NOT_REJECTED_MESSAGE = "Only rejected applications can be resubmitted."
RESUBMIT_CLAIM_FAILED_MESSAGE = "This application is no longer available for resubmission."
RESUBMIT_CONFLICT_MESSAGE = "Application could not be resubmitted because of a conflicting record."
RESUBMIT_STORAGE_UNAVAILABLE_MESSAGE = "Driver photo storage is unavailable."
logger = logging.getLogger(__name__)


def build_resubmit_claim_statement(
  user_id: int,
  old_license_photo_path: str | None = None,
  old_selfie_photo_path: str | None = None,
):
  path_condition = (
    User.license_photo_path.is_(None)
    if old_license_photo_path is None
    else User.license_photo_path == old_license_photo_path
  )
  selfie_condition = (
    User.selfie_photo_path.is_(None)
    if old_selfie_photo_path is None
    else User.selfie_photo_path == old_selfie_photo_path
  )
  return (
    update(User)
    .where(
      User.user_id == user_id,
      User.application_status == "rejected",
      path_condition,
      selfie_condition,
    )
    .values(
      application_status="pending",
      submitted_at=func.now(),
      last_followup_at=None,
    )
    .returning(User.user_id)
  )


def ensure_driver_application_rejected(db: Session, account: Account) -> User:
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
  return driver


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
  license_photo: bytes | None = None,
  selfie: bytes | None = None,
) -> DriverApplicationResubmitResponse:
  driver = ensure_driver_application_rejected(db, account)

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
  old_license_photo_path = driver.license_photo_path
  old_selfie_photo_path = driver.selfie_photo_path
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

  new_photo_path = None
  new_selfie_path = None
  uploaded: list[tuple[str, str]] = []
  current_label = "License photo"
  try:
    if license_photo is not None:
      current_label = "License photo"
      new_photo_path = license_photo_storage.new_license_photo_path()
      uploaded.append(("license photo", new_photo_path))
      license_photo_storage.upload_license_photo(new_photo_path, license_photo)
    if selfie is not None:
      current_label = "Selfie"
      new_selfie_path = license_photo_storage.new_selfie_photo_path()
      uploaded.append(("selfie", new_selfie_path))
      license_photo_storage.upload_selfie_photo(new_selfie_path, selfie)
  except Exception as exc:
    db.rollback()
    _discard_new_objects(uploaded)
    logger.error("%s upload failed (%s)", current_label, type(exc).__name__)
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail=RESUBMIT_STORAGE_UNAVAILABLE_MESSAGE,
    ) from exc

  try:
    claim_result = db.execute(
      build_resubmit_claim_statement(user_id, old_license_photo_path, old_selfie_photo_path)
    )
    claimed_user_id = claim_result.scalar_one_or_none()
    if claimed_user_id is None:
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=RESUBMIT_CLAIM_FAILED_MESSAGE,
      )
    if user_changes:
      db.execute(update(User).where(User.user_id == user_id).values(**user_changes))
    if account_changes:
      db.execute(update(Account).where(Account.account_id == account_id).values(**account_changes))
    if new_photo_path is not None:
      db.execute(
        update(User)
        .where(User.user_id == user_id)
        .values(license_photo_path=new_photo_path)
      )
    if new_selfie_path is not None:
      db.execute(
        update(User)
        .where(User.user_id == user_id)
        .values(selfie_photo_path=new_selfie_path)
      )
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
  except HTTPException:
    db.rollback()
    _discard_new_objects(uploaded)
    raise
  except IntegrityError as exc:
    db.rollback()
    _discard_new_objects(uploaded)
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
    _discard_new_objects(uploaded)
    raise

  try:
    db.commit()
  except Exception as commit_exc:
    db.rollback()
    if uploaded:
      try:
        committed_paths = _read_photo_paths_fresh(user_id)
      except Exception as read_exc:
        # Keep both uploaded objects when commit outcome cannot be determined.
        logger.error("Driver photo commit outcome could not be checked (%s)", type(read_exc).__name__)
        uploaded.clear()
        raise commit_exc
      committed_license, committed_selfie = committed_paths
      kept_paths = {committed_license, committed_selfie}
      _discard_new_objects([(kind, path) for kind, path in uploaded if path not in kept_paths])
      uploaded.clear()
      if new_photo_path in kept_paths or new_selfie_path in kept_paths:
        _discard_old_objects(
          old_license_photo_path,
          old_selfie_photo_path,
          new_photo_path,
          new_selfie_path,
        )
        return DriverApplicationResubmitResponse(
          driver_id=driver_public_id,
          application_status="pending",
        )
    if isinstance(commit_exc, IntegrityError):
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
      ) from commit_exc
    raise

  _discard_old_objects(
    old_license_photo_path,
    old_selfie_photo_path,
    new_photo_path,
    new_selfie_path,
  )

  return DriverApplicationResubmitResponse(
    driver_id=driver_public_id,
    application_status="pending",
  )


def _discard_new_objects(paths: list[tuple[str, str]]) -> None:
  for kind, path in paths:
    try:
      if kind == "selfie":
        license_photo_storage.delete_selfie_photo(path)
      else:
        license_photo_storage.delete_license_photo(path)
    except Exception as exc:
      logger.error("%s cleanup failed (%s)", kind.capitalize(), type(exc).__name__)


def _discard_old_objects(
  old_license_path: str | None,
  old_selfie_path: str | None,
  new_license_path: str | None,
  new_selfie_path: str | None,
) -> None:
  old_objects = []
  if old_license_path is not None and new_license_path is not None and old_license_path != new_license_path:
    old_objects.append(("license photo", old_license_path))
  if old_selfie_path is not None and new_selfie_path is not None and old_selfie_path != new_selfie_path:
    old_objects.append(("selfie", old_selfie_path))
  for kind, path in old_objects:
    try:
      if kind == "selfie":
        license_photo_storage.delete_selfie_photo(path)
      else:
        license_photo_storage.delete_license_photo(path)
    except Exception as exc:
      logger.error("Previous %s cleanup failed (%s)", kind, type(exc).__name__)


def _read_photo_paths_fresh(user_id: int) -> tuple[str | None, str | None]:
  with SessionLocal() as fresh_db:
    user = fresh_db.query(User).filter(User.user_id == user_id).first()
    return (
      (user.license_photo_path, user.selfie_photo_path)
      if user is not None
      else (None, None)
    )
