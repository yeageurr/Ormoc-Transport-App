from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.driver_availability_request import RouteAvailabilityResponse
from app.services.driver_availability import get_route_availability_counts


router = APIRouter()


@router.get("/route-availability", response_model=list[RouteAvailabilityResponse])
def list_route_availability(
  db: Session = Depends(get_db),
) -> list[RouteAvailabilityResponse]:
  return get_route_availability_counts(db)
