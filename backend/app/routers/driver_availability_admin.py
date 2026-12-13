from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.permissions import require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.schemas.driver_availability_request import (
  AdminAvailabilityOverview,
  DriverAvailabilityRequestCreate,
  DriverAvailabilityRequestResponse,
)
from app.services.driver_availability import ask_driver_availability, get_driver_availability_overview


router = APIRouter()


@router.post(
  "",
  response_model=DriverAvailabilityRequestResponse,
  status_code=status.HTTP_201_CREATED,
)
def create_driver_availability_request(
  payload: DriverAvailabilityRequestCreate,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
) -> DriverAvailabilityRequestResponse:
  return ask_driver_availability(
    db,
    driver_id=payload.driver_id,
    admin_account_id=admin.account_id,
  )


@router.get("/overview", response_model=AdminAvailabilityOverview)
def get_availability_overview(
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
) -> AdminAvailabilityOverview:
  return get_driver_availability_overview(db)
