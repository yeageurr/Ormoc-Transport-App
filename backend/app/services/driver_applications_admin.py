from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.orm import Session

from app.enums import AccountRole, AuditAction
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.driver_application_admin import (
  ApplicationStatus,
  DriverApplicationDetail,
  DriverApplicationItem,
  DriverApplicationListResponse,
  DriverApplicationLicensePhotoUrlResponse,
  DriverApplicationReviewResponse,
)


DRIVER_APPLICATION_NOT_FOUND = "Driver application not found."
DRIVER_APPLICATION_NOT_PENDING = "This driver application is no longer pending review."


def _application_item(user: User) -> DriverApplicationItem:
  return DriverApplicationItem.model_validate(user)


def _build_driver_applications_query(
  db: Session,
  *,
  status_filter: ApplicationStatus | None,
  driver_id: str | None,
):
  query = (
    db.query(User)
    .join(Account, User.account_id == Account.account_id)
    .filter(Account.role == AccountRole.DRIVER)
  )
  if status_filter is not None:
    query = query.filter(User.application_status == status_filter)
  if driver_id is not None:
    query = query.filter(User.driver_id == driver_id)
  return query


def _build_driver_application_lookup_query(db: Session, user_id: int):
  return (
    db.query(User)
    .join(Account, User.account_id == Account.account_id)
    .filter(User.user_id == user_id, Account.role == AccountRole.DRIVER)
  )


def list_driver_applications(
  db: Session,
  *,
  status_filter: ApplicationStatus | None,
  driver_id: str | None,
  page: int,
  limit: int,
) -> DriverApplicationListResponse:
  query = _build_driver_applications_query(
    db,
    status_filter=status_filter,
    driver_id=driver_id,
  )

  total = query.count()
  users = (
    query.order_by(User.submitted_at.asc().nulls_last(), User.user_id.asc())
    .offset((page - 1) * limit)
    .limit(limit)
    .all()
  )
  return DriverApplicationListResponse(
    items=[_application_item(user) for user in users],
    total=total,
    page=page,
    limit=limit,
  )


def get_driver_application(db: Session, user_id: int) -> DriverApplicationDetail:
  user = _build_driver_application_lookup_query(db, user_id).first()
  if user is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DRIVER_APPLICATION_NOT_FOUND)
  return DriverApplicationDetail.model_validate(
    {
      **_application_item(user).model_dump(),
      "has_license_photo": bool(user.license_photo_path),
      "has_selfie": bool(user.selfie_photo_path),
    }
  )


def get_driver_application_license_photo_url(
  db: Session,
  user_id: int,
) -> DriverApplicationLicensePhotoUrlResponse:
  user = _build_driver_application_lookup_query(db, user_id).first()
  if user is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DRIVER_APPLICATION_NOT_FOUND)
  if not user.license_photo_path:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="Driver application license photo not found.",
    )
  from app.services.license_photo_storage import create_license_photo_signed_url

  try:
    url = create_license_photo_signed_url(user.license_photo_path, expires_in=60)
  except Exception as exc:
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail="License photo storage is unavailable.",
    ) from exc
  return DriverApplicationLicensePhotoUrlResponse(url=url, expires_in=60)


def get_driver_application_selfie_url(
  db: Session,
  user_id: int,
) -> DriverApplicationLicensePhotoUrlResponse:
  user = _build_driver_application_lookup_query(db, user_id).first()
  if user is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DRIVER_APPLICATION_NOT_FOUND)
  if not user.selfie_photo_path:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="Driver application selfie not found.",
    )
  from app.services.license_photo_storage import create_selfie_signed_url

  try:
    url = create_selfie_signed_url(user.selfie_photo_path, expires_in=60)
  except Exception as exc:
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail="Driver photo storage is unavailable.",
    ) from exc
  return DriverApplicationLicensePhotoUrlResponse(url=url, expires_in=60)


def build_review_claim_statement(
  user_id: int,
  admin_account_id: int,
  decision: Literal["approved", "rejected"],
  reason: str | None,
):
  return (
    update(User)
    .where(User.user_id == user_id, User.application_status == "pending")
    .values(
      application_status=decision,
      reviewed_by=admin_account_id,
      reviewed_at=func.now(),
      rejection_reason=reason,
    )
    .returning(User.user_id)
  )


def _require_driver_applicant(db: Session, user_id: int) -> User:
  user = _build_driver_application_lookup_query(db, user_id).first()
  if user is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DRIVER_APPLICATION_NOT_FOUND)
  return user


def _review_driver_application(
  db: Session,
  *,
  user_id: int,
  admin_account_id: int,
  decision: Literal["approved", "rejected"],
  reason: str | None,
) -> DriverApplicationReviewResponse:
  _require_driver_applicant(db, user_id)
  try:
    claimed_user_id = db.execute(
      build_review_claim_statement(user_id, admin_account_id, decision, reason)
    ).scalar_one_or_none()
    if claimed_user_id is None:
      db.rollback()
      _require_driver_applicant(db, user_id)
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=DRIVER_APPLICATION_NOT_PENDING,
      )

    db.add(
      AuditLog(
        actor_id=admin_account_id,
        actor_type="account",
        action=AuditAction.UPDATE,
        target_table="users",
        target_id=user_id,
        details=(
          "Driver application approved"
          if decision == "approved"
          else "Driver application rejected"
        ),
        context={"admin_account_id": admin_account_id, "user_id": user_id},
      )
    )
    db.commit()
  except HTTPException:
    raise
  except Exception:
    db.rollback()
    raise

  return DriverApplicationReviewResponse(user_id=user_id, application_status=decision)


def approve_driver_application(
  db: Session,
  *,
  user_id: int,
  admin_account_id: int,
) -> DriverApplicationReviewResponse:
  return _review_driver_application(
    db,
    user_id=user_id,
    admin_account_id=admin_account_id,
    decision="approved",
    reason=None,
  )


def reject_driver_application(
  db: Session,
  *,
  user_id: int,
  admin_account_id: int,
  reason: str,
) -> DriverApplicationReviewResponse:
  return _review_driver_application(
    db,
    user_id=user_id,
    admin_account_id=admin_account_id,
    decision="rejected",
    reason=reason,
  )
