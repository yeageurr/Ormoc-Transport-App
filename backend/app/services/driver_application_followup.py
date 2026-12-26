import logging
import math
import os
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.user import (
  DriverApplicationFollowupResponse,
  DriverApplicationStatusResponse,
)
from app.services.email_service import send_account_activity_email

logger = logging.getLogger(__name__)

FOLLOWUP_MINIMUM_AGE = timedelta(hours=6)
FOLLOWUP_COOLDOWN = timedelta(minutes=3)
ADMIN_NOTIFY_EMAIL_SETTING = "ADMIN_NOTIFY_EMAIL"


def _as_utc(value: datetime) -> datetime:
  if value.tzinfo is None:
    return value.replace(tzinfo=timezone.utc)
  return value.astimezone(timezone.utc)


def _database_now(db: Session) -> datetime:
  return db.execute(select(func.now())).scalar_one()


def _get_driver(db: Session, account_id: int) -> User:
  driver = db.query(User).filter(User.account_id == account_id).first()
  if driver is None:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="No driver application linked to this account",
    )
  return driver


def _followup_times(
  driver: User,
  now: datetime,
) -> tuple[datetime | None, datetime | None, bool]:
  current_time = _as_utc(now)
  available_at = None
  if driver.application_status == "pending" and driver.submitted_at is not None:
    available_at = _as_utc(driver.submitted_at) + FOLLOWUP_MINIMUM_AGE

  cooldown_until = None
  if driver.last_followup_at is not None:
    candidate = _as_utc(driver.last_followup_at) + FOLLOWUP_COOLDOWN
    if candidate > current_time:
      cooldown_until = candidate

  can_follow_up = (
    driver.application_status == "pending"
    and available_at is not None
    and current_time >= available_at
    and cooldown_until is None
  )
  return available_at, cooldown_until, can_follow_up


def get_driver_application_status(
  db: Session,
  account_id: int,
) -> DriverApplicationStatusResponse:
  driver = _get_driver(db, account_id)
  now = _database_now(db)
  available_at, cooldown_until, can_follow_up = _followup_times(driver, now)
  return DriverApplicationStatusResponse(
    application_status=driver.application_status,
    has_selfie=driver.selfie_photo_path is not None,
    submitted_at=driver.submitted_at,
    rejection_reason=driver.rejection_reason if driver.application_status == "rejected" else None,
    followup_available_at=available_at,
    followup_cooldown_until=cooldown_until,
    can_follow_up=can_follow_up,
    server_time=now,
  )


def _raise_ineligible_or_cooldown(driver: User, now: datetime) -> None:
  if driver.application_status != "pending":
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="Only pending applications can request a follow-up.",
    )
  if driver.submitted_at is None:
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="Submission time is unavailable, so follow-up cannot be sent.",
    )

  current_time = _as_utc(now)
  available_at = _as_utc(driver.submitted_at) + FOLLOWUP_MINIMUM_AGE
  if current_time < available_at:
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=f"Follow-up is available at {available_at.isoformat()}.",
    )

  _available_at, cooldown_until, _can_follow_up = _followup_times(driver, current_time)
  if cooldown_until is not None:
    retry_after = max(1, math.ceil((cooldown_until - current_time).total_seconds()))
    raise HTTPException(
      status_code=status.HTTP_429_TOO_MANY_REQUESTS,
      detail=f"Please wait until {cooldown_until.isoformat()} before following up again.",
      headers={"Retry-After": str(retry_after)},
    )


def _release_cooldown_claim(
  db: Session,
  user_id: int,
  claimed_at: datetime,
  previous_last_followup_at: datetime | None,
) -> bool:
  result = db.execute(
    update(User)
    .where(
      User.user_id == user_id,
      User.last_followup_at == claimed_at,
    )
    .values(last_followup_at=previous_last_followup_at)
  )
  released = result.rowcount == 1
  if released:
    db.commit()
  else:
    db.rollback()
  return released


def send_driver_application_followup(
  db: Session,
  account_id: int,
) -> DriverApplicationFollowupResponse:
  driver = _get_driver(db, account_id)
  now = _database_now(db)

  # Eligibility errors take precedence over configuration errors.
  _raise_ineligible_or_cooldown(driver, now)

  recipient = os.getenv(ADMIN_NOTIFY_EMAIL_SETTING, "").strip()
  if not recipient:
    logger.error("ADMIN_NOTIFY_EMAIL is missing; applicant follow-up cannot be sent")
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail="Admin notification email is not configured.",
    )

  previous_last_followup_at = driver.last_followup_at
  claim_statement = (
    update(User)
    .where(
      User.user_id == driver.user_id,
      User.application_status == "pending",
      User.submitted_at <= func.now() - FOLLOWUP_MINIMUM_AGE,
      or_(
        User.last_followup_at.is_(None),
        User.last_followup_at <= func.now() - FOLLOWUP_COOLDOWN,
      ),
    )
    .values(last_followup_at=func.now())
    .returning(User.last_followup_at)
  )
  claimed_at = db.execute(claim_statement).scalar_one_or_none()
  if claimed_at is None:
    db.rollback()
    # Re-read to give the losing concurrent request the right status or Retry-After.
    driver = _get_driver(db, account_id)
    now = _database_now(db)
    _raise_ineligible_or_cooldown(driver, now)
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="The follow-up could not be claimed. Please try again.",
    )

  claimed_user_id = driver.user_id
  driver_public_id = driver.driver_id
  submission_time = _as_utc(driver.submitted_at).isoformat()
  db.commit()

  subject = f"Driver application follow-up: {driver_public_id} (submitted {submission_time})"
  notice = (
    "A driver application follow-up was requested.\n"
    f"Driver ID: {driver_public_id}\n"
    f"Submitted at: {submission_time}"
  )
  try:
    send_account_activity_email(recipient, subject, notice)
  except Exception as send_error:
    logger.error(
      "Applicant follow-up email delivery failed (%s)",
      type(send_error).__name__,
    )
    try:
      _release_cooldown_claim(
        db,
        claimed_user_id,
        claimed_at,
        previous_last_followup_at,
      )
    except Exception as release_error:
      db.rollback()
      logger.error(
        "Applicant follow-up cooldown claim could not be released (%s)",
        type(release_error).__name__,
      )
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail="Could not send the follow-up email. Please try again.",
    )

  return DriverApplicationFollowupResponse(
    followup_cooldown_until=_as_utc(claimed_at) + FOLLOWUP_COOLDOWN,
  )
