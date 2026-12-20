from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.schemas.vehicle_registration_admin import (
  VehicleRegistrationDetail,
  VehicleRegistrationListResponse,
  VehicleRegistrationRejectRequest,
  VehicleRegistrationReviewResponse,
  VehicleVerificationStatus,
)
from app.services.vehicle_registrations_admin import (
  approve_vehicle_registration,
  get_vehicle_registration,
  list_vehicle_registrations,
  reject_vehicle_registration,
)


router = APIRouter()


@router.get("", response_model=VehicleRegistrationListResponse)
def list_registrations(
  status_filter: Annotated[VehicleVerificationStatus, Query(alias="status")] = "pending",
  page: int = Query(default=1, ge=1),
  limit: int = Query(default=50, ge=1, le=200),
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return list_vehicle_registrations(
    db,
    status_filter=status_filter,
    page=page,
    limit=limit,
  )


@router.get("/{vehicle_id}", response_model=VehicleRegistrationDetail)
def get_registration(
  vehicle_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return get_vehicle_registration(db, vehicle_id)


@router.post("/{vehicle_id}/approve", response_model=VehicleRegistrationReviewResponse)
def approve_registration(
  vehicle_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return approve_vehicle_registration(db, vehicle_id=vehicle_id, admin_account_id=admin.account_id)


@router.post("/{vehicle_id}/reject", response_model=VehicleRegistrationReviewResponse)
def reject_registration(
  vehicle_id: int,
  payload: VehicleRegistrationRejectRequest,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return reject_vehicle_registration(
    db,
    vehicle_id=vehicle_id,
    admin_account_id=admin.account_id,
    reason=payload.reason,
  )
