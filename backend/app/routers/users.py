from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.schemas.user import (
  DriverApplicationFollowupResponse,
  DriverApplicationResubmitRequest,
  DriverApplicationResubmitResponse,
  DriverApplicationStatusResponse,
  EmailOtpVerify,
  UserResponse,
  UserUpdate,
  UserUpdateResponse,
)
from app.services.license_photo_image import (
  LicensePhotoInvalid,
  LicensePhotoTooLarge,
  MAX_LICENSE_PHOTO_BYTES,
  normalize_license_photo,
)
from app.core.permissions import require_role, require_approved_account
from app.core.security import verify_password
from app.enums import AccountRole
from app.services.audit_service import log_action
from app.models.email_verification import EmailVerification
from app.services.email_service import EmailDeliveryError, send_email_verification_code
from app.services.account_activity_email import notify_driver_profile_updated
from app.services.driver_application_followup import (
  get_driver_application_status,
  send_driver_application_followup,
)
from app.services.driver_application_resubmit import (
  ensure_driver_application_rejected,
  resubmit_driver_application,
)
from app.schemas.validators import philippine_date_from_stored_datetime

router = APIRouter()


async def parse_driver_application_resubmit_form(
  request: Request,
) -> DriverApplicationResubmitRequest:
  form = await request.form()
  field_names = {
    "first_name",
    "last_name",
    "contact_number",
    "email",
    "license_num",
    "license_expiry",
    "username",
  }
  values = {name: form.get(name) for name in field_names if name in form}
  try:
    return DriverApplicationResubmitRequest(**values)
  except ValidationError as exc:
    raise RequestValidationError(exc.errors()) from exc


@router.get("/me", response_model=UserResponse)
def get_my_profile(db: Session = Depends(get_db), current_account: Account = Depends(require_approved_account), ):
  user = (
    db.query(User)
    .options(
      joinedload(User.account),
      joinedload(User.vehicle).joinedload(Vehicle.borrower_assignments),
      joinedload(User.borrower_assignments).joinedload(VehicleBorrowerAssignment.vehicle),
    )
    .filter(User.account_id == current_account.account_id)
    .first()
  )
  if user is None:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="No profile linked to this account (admin accounts do not have a User row)"
    )
  profile = UserResponse.model_validate(user)
  active_vehicle = user.active_vehicle
  return profile.model_copy(update={"vehicle_plate_number": active_vehicle.plate_number if active_vehicle else None})


@router.patch("/me", response_model=UserUpdateResponse)
def update_my_profile(payload: UserUpdate, request: Request, db: Session = Depends(get_db), current_account: Account = Depends(require_approved_account), ):
  user = db.query(User).filter(User.account_id == current_account.account_id).first()
  if user is None:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="No profile linked to this account"
    )

  update_data = payload.model_dump(exclude_unset=True)
  new_contact_number = update_data.pop("contact_number", None)
  current_password = update_data.pop("current_password", None)
  phone_changed = new_contact_number is not None and new_contact_number != user.contact_number
  username_follows_phone = current_account.username == user.contact_number
  first_name_changed = "first_name" in update_data and update_data["first_name"] != user.first_name
  last_name_changed = "last_name" in update_data and update_data["last_name"] != user.last_name
  previous_emails = (current_account.email, user.email)
  email_was_provided = "email" in update_data
  email_changed = "email" in update_data and update_data["email"] != user.email
  new_email = update_data.pop("email", user.email)
  protected_profile_change = phone_changed or email_changed

  if protected_profile_change:
    if not current_password:
      raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Verify your current password to change your phone number or email",
      )
    if not verify_password(current_password, current_account.password_hash):
      raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Current password is incorrect",
      )

    if phone_changed:
      existing_account = (
        db.query(Account)
        .filter(
          func.lower(Account.username) == new_contact_number.lower(),
          Account.account_id != current_account.account_id,
        )
        .first()
      )
      existing_user = (
        db.query(User)
        .filter(User.contact_number == new_contact_number, User.user_id != user.user_id)
        .first()
      )
      if existing_account or existing_user:
        raise HTTPException(
          status_code=status.HTTP_409_CONFLICT,
          detail="That phone number is already in use",
        )

    if email_changed and new_email is not None:
      existing_account_email = (
        db.query(Account)
        .filter(Account.email == new_email, Account.account_id != current_account.account_id)
        .first()
      )
      existing_user_email = (
        db.query(User)
        .filter(User.email == new_email, User.user_id != user.user_id)
        .first()
      )
      if existing_account_email or existing_user_email:
        raise HTTPException(
          status_code=status.HTTP_409_CONFLICT,
          detail="That email address is already in use",
        )

  if phone_changed:
    user.contact_number = new_contact_number
    if username_follows_phone:
      current_account.username = new_contact_number

  for field, value in update_data.items():
    setattr(user, field, value)

  pending_email = None
  if email_changed and new_email:
    code = f"{secrets.randbelow(900000) + 100000:06d}"
    salt = secrets.token_hex(16)
    verification = (
      db.query(EmailVerification)
      .filter(EmailVerification.account_id == current_account.account_id)
      .first()
    )
    if verification is None:
      verification = EmailVerification(account_id=current_account.account_id)
      db.add(verification)
    verification.pending_email = str(new_email)
    verification.code_salt = salt
    verification.code_hash = hashlib.sha256(f"{salt}:{code}".encode()).hexdigest()
    verification.expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    verification.attempts = 0
    verification.last_sent_at = datetime.now(timezone.utc)
    try:
      send_email_verification_code(str(new_email), code)
    except EmailDeliveryError as exc:
      db.rollback()
      raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    pending_email = str(new_email)
  elif email_changed:
    # Clearing an email address does not require mailbox verification.
    user.email = None
    current_account.email = None

  profile_changed_now = phone_changed or first_name_changed or last_name_changed or (email_changed and new_email is None)

  if email_was_provided and not pending_email:
    # An explicit save of the currently active address cancels any older OTP.
    db.query(EmailVerification).filter(
      EmailVerification.account_id == current_account.account_id
    ).delete(synchronize_session=False)

  try:
    db.commit()
  except IntegrityError as exc:
    db.rollback()
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="That phone number is already in use",
    ) from exc
  db.refresh(user)

  from app.enums import AuditAction
  changed_fields = []
  if phone_changed:
    changed_fields.append("login phone number")
  if email_changed:
    changed_fields.append("email verification requested" if pending_email else "email")
  details = f"Updated own profile, including {', '.join(changed_fields)}" if changed_fields else "Updated own profile"
  log_action(db, current_account.account_id, AuditAction.UPDATE, "users", user.user_id, details)
  if profile_changed_now:
    notify_driver_profile_updated((*previous_emails, user.email, current_account.email), request)
  response = UserUpdateResponse.model_validate(user)
  response.email_verification_pending = pending_email is not None
  response.pending_email = pending_email
  return response


@router.post("/me/verify-email", response_model=UserResponse)
def verify_my_email(payload: EmailOtpVerify, request: Request, db: Session = Depends(get_db), current_account: Account = Depends(require_approved_account)):
  user = db.query(User).filter(User.account_id == current_account.account_id).first()
  verification = db.query(EmailVerification).filter(
    EmailVerification.account_id == current_account.account_id
  ).first()
  if user is None or verification is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No pending email verification")

  now = datetime.now(timezone.utc)
  expires_at = verification.expires_at
  if expires_at.tzinfo is None:
    expires_at = expires_at.replace(tzinfo=timezone.utc)
  if expires_at <= now:
    db.delete(verification)
    db.commit()
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification code expired. Request a new code.")
  if verification.attempts >= 5:
    raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many incorrect codes. Request a new code.")

  submitted_hash = hashlib.sha256(f"{verification.code_salt}:{payload.code}".encode()).hexdigest()
  if not hmac.compare_digest(submitted_hash, verification.code_hash):
    verification.attempts += 1
    db.commit()
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That verification code is incorrect.")

  pending_email = verification.pending_email
  conflicting_account = db.query(Account).filter(
    Account.email == pending_email,
    Account.account_id != current_account.account_id,
  ).first()
  conflicting_user = db.query(User).filter(
    User.email == pending_email,
    User.user_id != user.user_id,
  ).first()
  if conflicting_account or conflicting_user:
    db.delete(verification)
    db.commit()
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That email address is already in use")

  previous_emails = (user.email, current_account.email)
  user.email = pending_email
  current_account.email = pending_email
  db.delete(verification)
  db.commit()
  db.refresh(user)
  from app.enums import AuditAction
  log_action(db, current_account.account_id, AuditAction.UPDATE, "users", user.user_id, "Verified and updated own email")
  notify_driver_profile_updated((*previous_emails, user.email, current_account.email), request)
  return user


@router.post("/me/verify-email/resend")
def resend_my_email_code(db: Session = Depends(get_db), current_account: Account = Depends(require_approved_account)):
  verification = db.query(EmailVerification).filter(
    EmailVerification.account_id == current_account.account_id
  ).first()
  if verification is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No pending email verification")

  now = datetime.now(timezone.utc)
  last_sent_at = verification.last_sent_at
  if last_sent_at.tzinfo is None:
    last_sent_at = last_sent_at.replace(tzinfo=timezone.utc)
  if now - last_sent_at < timedelta(seconds=60):
    raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Please wait before requesting another code")

  code = f"{secrets.randbelow(900000) + 100000:06d}"
  salt = secrets.token_hex(16)
  verification.code_salt = salt
  verification.code_hash = hashlib.sha256(f"{salt}:{code}".encode()).hexdigest()
  verification.expires_at = now + timedelta(minutes=10)
  verification.attempts = 0
  verification.last_sent_at = now
  try:
    send_email_verification_code(verification.pending_email, code)
  except EmailDeliveryError as exc:
    db.rollback()
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
  db.commit()
  return {"detail": "A new verification code was sent"}


@router.get("/me/application", response_model=DriverApplicationStatusResponse)
def get_my_application_status(
  db: Session = Depends(get_db),
  current_driver: Account = Depends(require_role(AccountRole.DRIVER)),
) -> DriverApplicationStatusResponse:
  application = get_driver_application_status(db, current_driver.account_id)
  if application.application_status != "rejected":
    return application

  driver = db.query(User).filter(User.account_id == current_driver.account_id).first()
  if driver is None:
    return application

  return application.model_copy(update={
    "first_name": driver.first_name,
    "last_name": driver.last_name,
    "contact_number": driver.contact_number,
    "email": driver.email,
    "license_num": driver.license_num,
    "license_expiry": philippine_date_from_stored_datetime(driver.license_expiry),
    "username": current_driver.username,
  })


@router.post(
  "/me/application/followup",
  response_model=DriverApplicationFollowupResponse,
)
def follow_up_on_application(
  db: Session = Depends(get_db),
  current_driver: Account = Depends(require_role(AccountRole.DRIVER)),
) -> DriverApplicationFollowupResponse:
  return send_driver_application_followup(db, current_driver.account_id)


@router.post(
  "/me/application/resubmit",
  response_model=DriverApplicationResubmitResponse,
)
def resubmit_my_application(
  payload: DriverApplicationResubmitRequest,
  db: Session = Depends(get_db),
  current_driver: Account = Depends(require_role(AccountRole.DRIVER)),
) -> DriverApplicationResubmitResponse:
  return resubmit_driver_application(db, current_driver, payload)


@router.post(
  "/me/application/resubmit-with-license-photo",
  response_model=DriverApplicationResubmitResponse,
)
def resubmit_my_application_with_license_photo(
  payload: DriverApplicationResubmitRequest = Depends(parse_driver_application_resubmit_form),
  license_photo: UploadFile | None = File(default=None),
  selfie: UploadFile | None = File(default=None),
  db: Session = Depends(get_db),
  current_driver: Account = Depends(require_role(AccountRole.DRIVER)),
) -> DriverApplicationResubmitResponse:
  ensure_driver_application_rejected(db, current_driver)
  normalized_photo = _normalize_resubmit_upload(license_photo, "License photo")
  normalized_selfie = _normalize_resubmit_upload(selfie, "Selfie")

  return resubmit_driver_application(
    db,
    current_driver,
    payload,
    license_photo=normalized_photo,
    selfie=normalized_selfie,
  )


def _normalize_resubmit_upload(upload: UploadFile | None, label: str) -> bytes | None:
  if upload is None:
    return None
  try:
    source = upload.file.read(MAX_LICENSE_PHOTO_BYTES + 1)
    if len(source) > MAX_LICENSE_PHOTO_BYTES:
      raise HTTPException(
        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        detail=f"{label} must be 5 MiB or smaller.",
      )
    return normalize_license_photo(source, file_label=label)
  except LicensePhotoTooLarge as exc:
    raise HTTPException(
      status_code=status.HTTP_413_CONTENT_TOO_LARGE,
      detail=str(exc),
    ) from exc
  except LicensePhotoInvalid as exc:
    raise HTTPException(
      status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
      detail=str(exc),
    ) from exc
  finally:
    upload.file.close()


# Endpoint for an admin checking a driver profile
@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: int, db: Session = Depends(get_db), admin: Account = Depends(require_role(AccountRole.ADMIN)), ):
  user = db.query(User).filter(User.user_id == user_id).first()
  if user is None:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="User not found"
    )
  return user
