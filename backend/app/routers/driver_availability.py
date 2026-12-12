from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import get_driver_profile, require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.schemas.driver_availability_request import (
  DriverAvailabilityRequestRespond,
  DriverAvailabilityRequestResponded,
)
from app.services.driver_availability import respond_to_driver_availability_request


router = APIRouter()


@router.post(
  "/{request_id}/respond",
  response_model=DriverAvailabilityRequestResponded,
)
def respond_to_availability_request(
  request_id: int,
  payload: DriverAvailabilityRequestRespond,
  db: Session = Depends(get_db),
  current_driver: Account = Depends(require_role(AccountRole.DRIVER)),
) -> DriverAvailabilityRequestResponded:
  driver = get_driver_profile(db, current_driver)
  return respond_to_driver_availability_request(
    db,
    request_id=request_id,
    driver_id=driver.user_id,
    action=payload.action,
  )
