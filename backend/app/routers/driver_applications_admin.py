from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.permissions import require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.schemas.driver_application_admin import (
  ApplicationStatus,
  DriverApplicationDetail,
  DriverApplicationLicensePhotoUrlResponse,
  DriverApplicationListResponse,
  DriverApplicationRejectRequest,
  DriverApplicationReviewResponse,
)
from app.services.driver_applications_admin import (
  approve_driver_application,
  get_driver_application,
  get_driver_application_license_photo_url,
  get_driver_application_selfie_url,
  list_driver_applications,
  reject_driver_application,
)


router = APIRouter()


@router.get("", response_model=DriverApplicationListResponse)
def list_applications(
  status_filter: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
  driver_id: str | None = None,
  page: int = Query(default=1, ge=1),
  limit: int = Query(default=50, ge=1, le=200),
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return list_driver_applications(
    db,
    status_filter=status_filter,
    driver_id=driver_id,
    page=page,
    limit=limit,
  )


@router.get("/{user_id}", response_model=DriverApplicationDetail)
def get_application(
  user_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return get_driver_application(db, user_id)


@router.get(
  "/{user_id}/license-photo",
  response_model=DriverApplicationLicensePhotoUrlResponse,
)
def get_application_license_photo(
  user_id: int,
  response: Response,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  response.headers["Cache-Control"] = "no-store"
  return get_driver_application_license_photo_url(db, user_id)


@router.get(
  "/{user_id}/selfie",
  response_model=DriverApplicationLicensePhotoUrlResponse,
)
def get_application_selfie(
  user_id: int,
  response: Response,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  response.headers["Cache-Control"] = "no-store"
  return get_driver_application_selfie_url(db, user_id)


@router.post("/{user_id}/approve", response_model=DriverApplicationReviewResponse)
def approve_application(
  user_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return approve_driver_application(db, user_id=user_id, admin_account_id=admin.account_id)


@router.post("/{user_id}/reject", response_model=DriverApplicationReviewResponse)
def reject_application(
  user_id: int,
  payload: DriverApplicationRejectRequest,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return reject_driver_application(
    db,
    user_id=user_id,
    admin_account_id=admin.account_id,
    reason=payload.reason,
  )
