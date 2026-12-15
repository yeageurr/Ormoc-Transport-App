from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.schemas.dashboard_trips import DashboardTripDetailResponse, DashboardTripsResponse
from app.services.dashboard_trips import get_dashboard_trip_detail, get_dashboard_trips


router = APIRouter()


@router.get("", response_model=DashboardTripsResponse)
def read_dashboard_trips(
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
) -> DashboardTripsResponse:
  return get_dashboard_trips(db)


@router.get("/{trip_id}", response_model=DashboardTripDetailResponse)
def read_dashboard_trip_detail(
  trip_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
) -> DashboardTripDetailResponse:
  return get_dashboard_trip_detail(db, trip_id)
