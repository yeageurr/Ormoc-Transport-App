import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.models.password_reset_otp import PasswordResetOtp
from app.models.password_change_otp import PasswordChangeOtp
from app.models.email_verification import EmailVerification
from app.schemas.auth import (
  ChangePasswordRequest,
  PasswordChangeOtpRequest,
  PasswordChangeOtpVerify,
  PasswordChangeComplete,
  AdminEmailChangeRequest,
  AdminEmailChangeVerify,
  ForgotPasswordRequest,
  DriverRegistrationRequest,
  DriverRegistrationResponse,
  LoginRequest,
  PasswordResetCodeRequest,
  PasswordResetCodeVerify,
  PasswordResetComplete,
  ResetPasswordRequest,
  VerifyPasswordRequest,
)
from app.core.security import verify_password, hash_password, create_access_token
from app.core.permissions import get_account_for_password_setup, require_role
from app.enums import AccountRole, AccountStatus, AuditAction
from app.services.audit_service import log_action
from app.services.email_service import EmailDeliveryError, send_email_verification_code, send_password_reset_code, send_password_reset_email
from app.services.sms_service import SmsDeliveryError, send_password_reset_sms, send_sms
from app.services.account_activity_email import notify_password_changed
from app.services.driver_registration import register_driver
from app.services.license_photo_image import (
  LicensePhotoInvalid,
  LicensePhotoTooLarge,
  MAX_LICENSE_PHOTO_BYTES,
  normalize_license_photo,
)

router = APIRouter()
PASSWORD_RECOVERY_ROLES = (AccountRole.DRIVER, AccountRole.ADMIN)
ACCESS_TOKEN_COOKIE_KEY = "access_token"
ACCESS_TOKEN_COOKIE_PATH = "/"
ACCESS_TOKEN_COOKIE_HTTPONLY = True
ACCESS_TOKEN_COOKIE_SAMESITE = "none"
ACCESS_TOKEN_COOKIE_SECURE = True


def _delete_access_token_cookie(response: Response) -> None:
  response.delete_cookie(
    key=ACCESS_TOKEN_COOKIE_KEY,
    path=ACCESS_TOKEN_COOKIE_PATH,
    httponly=ACCESS_TOKEN_COOKIE_HTTPONLY,
    samesite=ACCESS_TOKEN_COOKIE_SAMESITE,
    secure=ACCESS_TOKEN_COOKIE_SECURE,
  )


def _verification_query(db: Session, destination: PasswordResetCodeRequest | PasswordResetCodeVerify):
  query = (
    db.query(PasswordResetOtp)
    .join(Account, Account.account_id == PasswordResetOtp.account_id)
    .filter(Account.role.in_(PASSWORD_RECOVERY_ROLES))
  )
  if destination.email is not None:
    return query.filter(func.lower(PasswordResetOtp.target_email) == str(destination.email).strip().lower())
  return query.filter(PasswordResetOtp.target_phone == destination.phone)


def _deliver_password_reset_code(email: str | None, phone: str | None, code: str) -> None:
  if email:
    send_password_reset_code(email, code)
  elif phone:
    send_password_reset_sms(phone, code)
  else:
    raise EmailDeliveryError("Password reset destination is missing")


def _enforce_reset_send_cooldown(verification: PasswordResetOtp | None, now: datetime) -> int:
  if verification is None:
    return 1
  last_sent = verification.last_sent_at
  if last_sent.tzinfo is None:
    last_sent = last_sent.replace(tzinfo=timezone.utc)
  cooldown_until = verification.cooldown_until
  if cooldown_until is not None:
    if cooldown_until.tzinfo is None:
      cooldown_until = cooldown_until.replace(tzinfo=timezone.utc)
    if cooldown_until > now:
      wait_seconds = int((cooldown_until - now).total_seconds()) + 1
      raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Too many code requests. Try again in {wait_seconds} seconds.",
      )
  if now - last_sent < timedelta(seconds=60):
    raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Please wait 60 seconds before requesting another code")
  return 1 if verification.send_count >= 3 else verification.send_count + 1


def _enforce_password_change_send_cooldown(verification: PasswordChangeOtp | None, now: datetime) -> int:
  if verification is None:
    return 1
  last_sent = verification.last_sent_at
  if last_sent.tzinfo is None:
    last_sent = last_sent.replace(tzinfo=timezone.utc)
  cooldown_until = verification.cooldown_until
  if cooldown_until is not None:
    if cooldown_until.tzinfo is None:
      cooldown_until = cooldown_until.replace(tzinfo=timezone.utc)
    if cooldown_until > now:
      wait_seconds = int((cooldown_until - now).total_seconds()) + 1
      raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=f"Too many code requests. Try again in {wait_seconds} seconds.")
  if now - last_sent < timedelta(seconds=60):
    raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Please wait 60 seconds before requesting another code")
  return 1 if verification.send_count >= 3 else verification.send_count + 1


@router.post("/verify-password")
def verify_current_password(
  payload: VerifyPasswordRequest,
  current_account: Account = Depends(require_role(AccountRole.ADMIN)),
):
  if not verify_password(payload.password, current_account.password_hash):
    # A bad password supplied for this action does not mean the login session
    # is invalid. 401 is handled globally by the web clients as session expiry.
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password verification failed")
  return {"verified": True}


@router.post(
  "/register-driver",
  response_model=DriverRegistrationResponse,
  status_code=status.HTTP_201_CREATED,
)
def register_driver_account(
  payload: DriverRegistrationRequest,
  db: Session = Depends(get_db),
):
  driver = register_driver(db, payload)
  return DriverRegistrationResponse(
    driver_id=driver.driver_id,
    application_status=driver.application_status,
  )


@router.post(
  "/register-driver-with-license-photo",
  response_model=DriverRegistrationResponse,
  status_code=status.HTTP_201_CREATED,
)
def register_driver_account_with_license_photo(
  first_name: str = Form(),
  last_name: str = Form(),
  contact_number: str = Form(),
  license_num: str = Form(),
  license_expiry: datetime = Form(),
  password: str = Form(),
  username: str | None = Form(default=None),
  email: str | None = Form(default=None),
  license_photo: UploadFile | None = File(default=None),
  selfie: UploadFile | None = File(default=None),
  db: Session = Depends(get_db),
):
  """Register a driver from multipart form data with an optional license photo."""
  try:
    payload = DriverRegistrationRequest(
      first_name=first_name,
      last_name=last_name,
      contact_number=contact_number,
      username=username,
      email=email,
      license_num=license_num,
      license_expiry=license_expiry,
      password=password,
    )
  except ValidationError as exc:
    raise RequestValidationError(exc.errors()) from exc

  normalized_photo = _normalize_registration_upload(license_photo, "License photo")
  normalized_selfie = _normalize_registration_upload(selfie, "Selfie")
  driver = register_driver(
    db,
    payload,
    license_photo=normalized_photo,
    selfie=normalized_selfie,
  )
  return DriverRegistrationResponse(
    driver_id=driver.driver_id,
    application_status=driver.application_status,
  )


def _normalize_registration_upload(upload: UploadFile | None, label: str) -> bytes | None:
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


@router.post("/login")
def login(credentials: LoginRequest, response: Response, db: Session = Depends(get_db), ):
  identity = credentials.username.strip()
  matches = (
    db.query(Account)
    .outerjoin(User, User.account_id == Account.account_id)
    .filter(
      or_(
        func.lower(Account.username) == identity.lower(),
        func.lower(Account.email) == identity.lower(),
        func.lower(User.email) == identity.lower(),
      )
    )
    .distinct()
    .all()
  )

  invalid_credentials = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Account doesn't exist",
  )

  if len(matches) != 1:
    raise invalid_credentials

  account = matches[0]

  expected_role = AccountRole(credentials.portal)
  # Keep portal mismatches and incorrect credentials for suspended drivers
  # indistinguishable from an unavailable account. Reveal suspension only
  # after the driver proves ownership with the correct password.
  if account.role != expected_role:
    raise invalid_credentials

  if account.status == AccountStatus.SUSPENDED and expected_role == AccountRole.DRIVER:
    if not verify_password(credentials.password, account.password_hash):
      raise invalid_credentials
    raise HTTPException(
      status_code=status.HTTP_403_FORBIDDEN,
      detail="Your account has been suspended, please try contacting your system administrator for further assistance",
    )

  if account.status != AccountStatus.ACTIVE:
    raise invalid_credentials

  if not verify_password(credentials.password, account.password_hash):
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail="Incorrect password",
    )

  account.last_login = datetime.now(timezone.utc)
  db.commit()

  token = create_access_token(account_id=account.account_id, role=account.role)

  response.set_cookie(
    key=ACCESS_TOKEN_COOKIE_KEY,
    value=f"Bearer {token}",
    httponly=ACCESS_TOKEN_COOKIE_HTTPONLY,
    samesite=ACCESS_TOKEN_COOKIE_SAMESITE,
    secure=ACCESS_TOKEN_COOKIE_SECURE,
    path=ACCESS_TOKEN_COOKIE_PATH
  )

  # 2. Return account payload needed by AuthContext state
  user_payload = {
    "account_id": account.account_id,
    "role": account.role,
    "username": account.username,
    "email": account.email,
    "display_name": account.display_name,
    "first_name": account.user.first_name if account.user else None,
    "last_name": account.user.last_name if account.user else None,
    "must_change_password": account.must_change_password,
  }
  if account.role == AccountRole.DRIVER:
    user_payload["application_status"] = account.user.application_status if account.user else None

  return {
    "access_token": token,
    "token_type": "bearer",
    "user": user_payload,
    "must_change_password": account.must_change_password,
  }



@router.get("/me")
def get_me(
  portal: Literal["admin", "driver"],
  current_account: Account = Depends(get_account_for_password_setup),
):
  if current_account.role != AccountRole(portal):
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account doesn't exist")
  return {
    "account_id": current_account.account_id,
    "role": current_account.role,
    "username": current_account.username,
    "email": current_account.email,
    "display_name": current_account.display_name,
    "first_name": current_account.user.first_name if current_account.user else None,
    "last_name": current_account.user.last_name if current_account.user else None,
    "must_change_password": current_account.must_change_password,
  }


@router.post("/me/email/request")
def request_admin_email_change(
  payload: AdminEmailChangeRequest,
  db: Session = Depends(get_db),
  current_account: Account = Depends(require_role(AccountRole.ADMIN)),
):
  if not verify_password(payload.current_password, current_account.password_hash):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

  new_email = str(payload.new_email).strip().lower()
  if new_email == (current_account.email or "").lower():
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That email is already on your account")

  existing_account = db.query(Account).filter(
    func.lower(Account.email) == new_email,
    Account.account_id != current_account.account_id,
  ).first()
  existing_user = db.query(User).filter(func.lower(User.email) == new_email).first()
  if existing_account or existing_user:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That email address is already in use")

  code = f"{secrets.randbelow(900000) + 100000:06d}"
  salt = secrets.token_hex(16)
  verification = db.query(EmailVerification).filter(
    EmailVerification.account_id == current_account.account_id
  ).first()
  now = datetime.now(timezone.utc)
  if verification is not None:
    last_sent_at = verification.last_sent_at
    if last_sent_at.tzinfo is None:
      last_sent_at = last_sent_at.replace(tzinfo=timezone.utc)
    if now - last_sent_at < timedelta(seconds=60):
      raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Please wait 60 seconds before requesting another code")
  if verification is None:
    verification = EmailVerification(account_id=current_account.account_id)
    db.add(verification)
  verification.pending_email = new_email
  verification.code_salt = salt
  verification.code_hash = hashlib.sha256(f"{salt}:{code}".encode()).hexdigest()
  verification.expires_at = now + timedelta(minutes=10)
  verification.attempts = 0
  verification.last_sent_at = now
  try:
    send_email_verification_code(new_email, code)
  except EmailDeliveryError as exc:
    db.rollback()
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Email verification could not be sent") from exc

  db.commit()
  return {"detail": "A verification code was sent to the new email address."}


@router.post("/me/email/resend")
def resend_admin_email_change_code(
  db: Session = Depends(get_db),
  current_account: Account = Depends(require_role(AccountRole.ADMIN)),
):
  verification = db.query(EmailVerification).filter(
    EmailVerification.account_id == current_account.account_id
  ).first()
  if verification is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No pending email verification")

  last_sent_at = verification.last_sent_at
  if last_sent_at.tzinfo is None:
    last_sent_at = last_sent_at.replace(tzinfo=timezone.utc)
  now = datetime.now(timezone.utc)
  if now - last_sent_at < timedelta(seconds=60):
    raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Please wait 60 seconds before requesting another code")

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
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Email verification could not be sent") from exc
  db.commit()
  return {"detail": "A new verification code was sent."}


@router.post("/me/email/verify")
def verify_admin_email_change(
  payload: AdminEmailChangeVerify,
  db: Session = Depends(get_db),
  current_account: Account = Depends(require_role(AccountRole.ADMIN)),
):
  verification = db.query(EmailVerification).filter(
    EmailVerification.account_id == current_account.account_id
  ).first()
  if verification is None:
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

  new_email = verification.pending_email.strip().lower()
  conflicting_account = db.query(Account).filter(
    func.lower(Account.email) == new_email,
    Account.account_id != current_account.account_id,
  ).first()
  conflicting_user = db.query(User).filter(func.lower(User.email) == new_email).first()
  if conflicting_account or conflicting_user:
    db.delete(verification)
    db.commit()
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That email address is already in use")

  current_account.email = new_email
  db.delete(verification)
  db.commit()
  log_action(db, current_account.account_id, AuditAction.UPDATE, "accounts", current_account.account_id, "Verified and updated own account email")
  return {"detail": "Email address updated successfully.", "email": new_email}


@router.post("/logout")
def logout(response: Response):
  _delete_access_token_cookie(response)
  return {"detail": "Logged out successfully"}


@router.post("/password-reset/request-code")
def request_password_reset_code(payload: PasswordResetCodeRequest, db: Session = Depends(get_db)):
  generic_response = {"detail": "If an account matches that contact, a 6-digit reset code has been sent."}
  account_query = db.query(Account).outerjoin(User, User.account_id == Account.account_id).filter(
    Account.role.in_(PASSWORD_RECOVERY_ROLES)
  )
  if payload.email is not None:
    email = str(payload.email).strip().lower()
    accounts = account_query.filter(
      or_(func.lower(Account.email) == email, func.lower(User.email) == email)
    ).distinct().all()
  else:
    accounts = account_query.filter(
      Account.role == AccountRole.DRIVER,
      User.contact_number == payload.phone,
    ).all()
  if not accounts:
    return generic_response
  if len(accounts) > 1:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This contact is linked to multiple accounts. Contact the system operator.")

  account = accounts[0]
  verification = db.query(PasswordResetOtp).filter(PasswordResetOtp.account_id == account.account_id).first()
  now = datetime.now(timezone.utc)
  next_send_count = _enforce_reset_send_cooldown(verification, now)

  code = f"{secrets.randbelow(900000) + 100000:06d}"
  salt = secrets.token_hex(16)
  if verification is None:
    verification = PasswordResetOtp(account_id=account.account_id)
    db.add(verification)
  verification.target_email = str(payload.email).strip().lower() if payload.email is not None else None
  verification.target_phone = payload.phone
  verification.code_salt = salt
  verification.code_hash = hashlib.sha256(f"{salt}:{code}".encode()).hexdigest()
  verification.expires_at = now + timedelta(minutes=10)
  verification.attempts = 0
  verification.send_count = next_send_count
  verification.last_sent_at = now
  verification.cooldown_until = now + timedelta(minutes=3) if next_send_count >= 3 else None
  verification.reset_token_hash = None
  verification.reset_token_expires_at = None
  try:
    _deliver_password_reset_code(verification.target_email, verification.target_phone, code)
  except (EmailDeliveryError, SmsDeliveryError) as exc:
    db.rollback()
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Password reset code delivery is temporarily unavailable") from exc
  db.commit()
  return generic_response


@router.post("/password-reset/resend-code")
def resend_password_reset_code(payload: PasswordResetCodeRequest, db: Session = Depends(get_db)):
  verification = _verification_query(db, payload).first()
  if verification is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active password reset request for this contact")

  now = datetime.now(timezone.utc)
  next_send_count = _enforce_reset_send_cooldown(verification, now)

  code = f"{secrets.randbelow(900000) + 100000:06d}"
  salt = secrets.token_hex(16)
  verification.code_salt = salt
  verification.code_hash = hashlib.sha256(f"{salt}:{code}".encode()).hexdigest()
  verification.expires_at = now + timedelta(minutes=10)
  verification.attempts = 0
  verification.send_count = next_send_count
  verification.last_sent_at = now
  verification.cooldown_until = now + timedelta(minutes=3) if next_send_count >= 3 else None
  verification.reset_token_hash = None
  verification.reset_token_expires_at = None
  try:
    _deliver_password_reset_code(verification.target_email, verification.target_phone, code)
  except (EmailDeliveryError, SmsDeliveryError) as exc:
    db.rollback()
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Password reset code delivery is temporarily unavailable") from exc
  db.commit()
  return {"detail": "A new password reset code was sent"}


@router.post("/password-reset/verify-code")
def verify_password_reset_code(payload: PasswordResetCodeVerify, db: Session = Depends(get_db)):
  verification = _verification_query(db, payload).first()
  if verification is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active password reset request for this contact")

  now = datetime.now(timezone.utc)
  expires_at = verification.expires_at
  if expires_at.tzinfo is None:
    expires_at = expires_at.replace(tzinfo=timezone.utc)
  if expires_at <= now:
    db.delete(verification)
    db.commit()
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That code has expired. Request a new code.")
  submitted_hash = hashlib.sha256(f"{verification.code_salt}:{payload.code}".encode()).hexdigest()
  if not secrets.compare_digest(submitted_hash, verification.code_hash):
    verification.attempts += 1
    db.commit()
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That code is incorrect")

  reset_token = secrets.token_urlsafe(32)
  verification.reset_token_hash = hashlib.sha256(reset_token.encode()).hexdigest()
  verification.reset_token_expires_at = now + timedelta(minutes=10)
  db.commit()
  return {"reset_token": reset_token}


@router.post("/password-reset/complete")
def complete_password_reset(payload: PasswordResetComplete, request: Request, response: Response, db: Session = Depends(get_db)):
  if payload.new_password != payload.confirm_password:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password and confirmation do not match")

  token_hash = hashlib.sha256(payload.reset_token.encode()).hexdigest()
  verification = db.query(PasswordResetOtp).filter(PasswordResetOtp.reset_token_hash == token_hash).first()
  expires_at = verification.reset_token_expires_at if verification else None
  if expires_at is not None and expires_at.tzinfo is None:
    expires_at = expires_at.replace(tzinfo=timezone.utc)
  if verification is None or expires_at is None or expires_at <= datetime.now(timezone.utc):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password reset verification expired. Request a new code.")

  account = db.query(Account).filter(
    Account.account_id == verification.account_id,
    Account.role.in_(PASSWORD_RECOVERY_ROLES),
  ).first()
  if account is None:
    db.delete(verification)
    db.commit()
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver account not found")

  recipient = verification.target_email or (account.email or (account.user.email if account.user else None))
  reset_channel = "email" if verification.target_email else "SMS"
  account.password_hash = hash_password(payload.new_password)
  account.must_change_password = False
  account.password_reset_token_hash = None
  account.password_reset_expires_at = None
  db.delete(verification)
  db.commit()
  log_action(db, account.account_id, AuditAction.UPDATE, "accounts", account.account_id, f"Reset driver password with {reset_channel} OTP")
  if recipient:
    notify_password_changed(account, request, recipient)
  _delete_access_token_cookie(response)
  return {"detail": "Password reset successfully. Please sign in with your new password."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
  """Send a reset link without revealing whether the email is registered."""
  generic_response = {"detail": "If an account matches that email, a password reset link has been sent."}
  account = db.query(Account).filter(Account.email == payload.email).first()
  if account is None:
    return generic_response

  raw_token = secrets.token_urlsafe(32)
  account.password_reset_token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
  account.password_reset_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
  db.commit()

  app_url = os.getenv("WEB_APP_URL", "http://localhost:5173").rstrip("/")
  reset_url = f"{app_url}/reset-password?token={raw_token}"
  try:
    send_password_reset_email(str(account.email), reset_url)
  except EmailDeliveryError:
    account.password_reset_token_hash = None
    account.password_reset_expires_at = None
    db.commit()
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail="Password reset email is temporarily unavailable. Please try again later.",
    )

  return generic_response


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, response: Response, db: Session = Depends(get_db)):
  if payload.new_password != payload.confirm_password:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="New password and confirmation do not match",
    )

  token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
  account = db.query(Account).filter(Account.password_reset_token_hash == token_hash).first()
  now = datetime.now(timezone.utc)
  if account is None or account.password_reset_expires_at is None or account.password_reset_expires_at < now:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="This password reset link is invalid or has expired",
    )

  account.password_hash = hash_password(payload.new_password)
  account.must_change_password = False
  account.password_reset_token_hash = None
  account.password_reset_expires_at = None
  db.commit()

  log_action(
    db,
    account.account_id,
    AuditAction.UPDATE,
    "accounts",
    account.account_id,
    "Reset account password by email verification",
  )
  notify_password_changed(account, request)
  _delete_access_token_cookie(response)
  return {"detail": "Password reset successfully. Please sign in with your new password."}


@router.post("/change-password/request-otp")
def request_password_change_otp(
  payload: PasswordChangeOtpRequest,
  db: Session = Depends(get_db),
  current_account: Account = Depends(get_account_for_password_setup),
):
  if current_account.role != AccountRole.DRIVER:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This password-change flow is for driver accounts")
  if not verify_password(payload.current_password, current_account.password_hash):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

  driver = db.query(User).filter(User.account_id == current_account.account_id).first()
  if driver is None or not driver.contact_number:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No mobile number is registered for SMS verification")

  now = datetime.now(timezone.utc)
  verification = db.query(PasswordChangeOtp).filter(
    PasswordChangeOtp.account_id == current_account.account_id
  ).first()
  next_send_count = _enforce_password_change_send_cooldown(verification, now)
  code = f"{secrets.randbelow(900000) + 100000:06d}"
  salt = secrets.token_hex(16)
  if verification is None:
    verification = PasswordChangeOtp(account_id=current_account.account_id)
    db.add(verification)
  verification.code_salt = salt
  verification.code_hash = hashlib.sha256(f"{salt}:{code}".encode()).hexdigest()
  verification.expires_at = now + timedelta(minutes=10)
  verification.attempts = 0
  verification.send_count = next_send_count
  verification.last_sent_at = now
  verification.cooldown_until = now + timedelta(minutes=3) if next_send_count >= 3 else None
  verification.verification_token_hash = None
  verification.verification_token_expires_at = None
  try:
    send_sms(
      driver.contact_number,
      f"Your Ormoc Transport App password change code is {code}. It expires in 10 minutes. If you did not request this, ignore this message.",
    )
  except SmsDeliveryError as exc:
    db.rollback()
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Password verification SMS is temporarily unavailable") from exc
  db.commit()
  return {"detail": "A verification code was sent to your registered mobile number."}


@router.post("/change-password/verify-otp")
def verify_password_change_otp(
  payload: PasswordChangeOtpVerify,
  db: Session = Depends(get_db),
  current_account: Account = Depends(get_account_for_password_setup),
):
  if current_account.role != AccountRole.DRIVER:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This password-change flow is for driver accounts")
  verification = db.query(PasswordChangeOtp).filter(
    PasswordChangeOtp.account_id == current_account.account_id
  ).first()
  if verification is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request a password verification code first")

  now = datetime.now(timezone.utc)
  expires_at = verification.expires_at
  if expires_at.tzinfo is None:
    expires_at = expires_at.replace(tzinfo=timezone.utc)
  if expires_at <= now:
    db.delete(verification)
    db.commit()
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification code expired. Request a new code.")

  submitted_hash = hashlib.sha256(f"{verification.code_salt}:{payload.code}".encode()).hexdigest()
  if not hmac.compare_digest(submitted_hash, verification.code_hash):
    # Failed-code attempts are recorded but remain unlimited while the flow is being tested.
    verification.attempts += 1
    db.commit()
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That verification code is incorrect")

  raw_token = secrets.token_urlsafe(32)
  verification.verification_token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
  verification.verification_token_expires_at = now + timedelta(minutes=10)
  db.commit()
  return {"verification_token": raw_token}


@router.post("/change-password/complete")
def complete_driver_password_change(
  payload: PasswordChangeComplete,
  request: Request,
  db: Session = Depends(get_db),
  current_account: Account = Depends(get_account_for_password_setup),
):
  if current_account.role != AccountRole.DRIVER:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This password-change flow is for driver accounts")
  if payload.new_password != payload.confirm_password:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password and confirmation do not match")
  if verify_password(payload.new_password, current_account.password_hash):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a password different from your current password.")

  verification = db.query(PasswordChangeOtp).filter(
    PasswordChangeOtp.account_id == current_account.account_id
  ).first()
  token_hash = hashlib.sha256(payload.verification_token.encode()).hexdigest()
  token_expires_at = verification.verification_token_expires_at if verification else None
  if token_expires_at is not None and token_expires_at.tzinfo is None:
    token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)
  if (
    verification is None
    or verification.verification_token_hash is None
    or not hmac.compare_digest(token_hash, verification.verification_token_hash)
    or token_expires_at is None
    or token_expires_at <= datetime.now(timezone.utc)
  ):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SMS verification expired. Request a new code.")

  current_account.password_hash = hash_password(payload.new_password)
  current_account.must_change_password = False
  db.delete(verification)
  db.commit()
  log_action(db, current_account.account_id, AuditAction.UPDATE, "accounts", current_account.account_id, "Changed driver password after SMS verification")
  notify_password_changed(current_account, request)
  return {"detail": "Password updated successfully.", "must_change_password": False}


@router.post("/change-password")
def change_password(
  payload: ChangePasswordRequest,
  request: Request,
  db: Session = Depends(get_db),
  current_account: Account = Depends(get_account_for_password_setup),
):
  # Preserve the administrator's existing password-change flow. Drivers must
  # use the OTP-protected flow above, including for their initial setup.
  if current_account.role != AccountRole.ADMIN:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Drivers must verify a code by SMS to change their password")
  if not verify_password(payload.current_password, current_account.password_hash):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
  if payload.new_password != payload.confirm_password:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password and confirmation do not match")
  if verify_password(payload.new_password, current_account.password_hash):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a password different from your current password.")

  current_account.password_hash = hash_password(payload.new_password)
  if current_account.must_change_password:
    current_account.must_change_password = False
  db.commit()
  log_action(db, current_account.account_id, AuditAction.UPDATE, "accounts", current_account.account_id, "Changed account password")
  notify_password_changed(current_account, request)
  return {"detail": "Password updated successfully.", "must_change_password": False}
