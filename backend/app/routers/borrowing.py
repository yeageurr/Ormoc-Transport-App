from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import get_driver_profile, require_approved_driver
from app.database import get_db
from app.models.account import Account
from app.schemas.vehicle_borrowing import (
  VehicleListingRequest,
  VehicleListingResponse,
  VehiclePoolResponse,
)
from app.services.vehicle_borrowing import (
  list_owned_vehicle,
  list_vehicle_pool,
  unlist_owned_vehicle,
)


router = APIRouter()


@router.put("/vehicles/mine/listing", response_model=VehicleListingResponse)
def list_my_vehicle_for_borrowing(
  payload: VehicleListingRequest,
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  return list_owned_vehicle(
    db,
    driver_account,
    pickup_location=payload.pickup_location,
  )


@router.delete("/vehicles/mine/listing", response_model=VehicleListingResponse)
def unlist_my_vehicle_from_borrowing(
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  return unlist_owned_vehicle(db, driver_account)


@router.get("/pool", response_model=VehiclePoolResponse)
def get_vehicle_pool(
  page: Annotated[int, Query(ge=1)] = 1,
  limit: Annotated[int, Query(ge=1, le=200)] = 50,
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  driver = get_driver_profile(db, driver_account)
  return list_vehicle_pool(
    db,
    caller_user_id=driver.user_id,
    page=page,
    limit=limit,
  )
