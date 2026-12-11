from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.core.permissions import get_driver_profile, require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.models.gps_log import GpsLog
from app.models.trip import Trip
from app.models.user import User
from app.services.eta_service import calculate_eta, latest_fresh_prediction

router = APIRouter()
class EtaResponse(BaseModel):
  trip_id: int
  eta_minutes: float | None
  source: str
  remaining_distance_km: float | None
  location_recorded_at: datetime | None
  model_version: int | None = None


@router.get("/trip/{trip_id}", response_model=EtaResponse)
def get_trip_eta(
  trip_id: int,
  db: Session = Depends(get_db),
  current_account: Account = Depends(require_role(AccountRole.DRIVER)),
):
  """Return a transparent distance/speed estimate for the Driver's active trip.

  This endpoint deliberately labels its estimate as a fallback. A trained
  model is not served until enough reviewed real trip data is available.
  """
  driver = get_driver_profile(db, current_account)
  trip = (
    db.query(Trip)
    .options(joinedload(Trip.route), joinedload(Trip.driver))
    .filter(Trip.trip_id == trip_id)
    .first()
  )
  if trip is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

  trip_driver: User | None = trip.driver
  if trip_driver is None or trip_driver.user_id != driver.user_id:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
  if trip.is_complete:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="ETA is only available for an active trip")

  now = datetime.now(timezone.utc)
  stored = latest_fresh_prediction(db, trip.trip_id, now)
  if stored is not None:
    return EtaResponse(
      trip_id=trip.trip_id,
      eta_minutes=float(stored.predicted_eta_minutes),
      source=stored.source,
      remaining_distance_km=(float(stored.remaining_distance_km) if stored.remaining_distance_km is not None else None),
      location_recorded_at=stored.gps_log.recorded_at if stored.gps_log else stored.predicted_at,
      model_version=stored.model_version_id,
    )

  fix = (
    db.query(GpsLog)
    .filter(GpsLog.trip_id == trip.trip_id)
    .order_by(GpsLog.recorded_at.desc(), GpsLog.gps_log_id.desc())
    .first()
  )
  calculation = calculate_eta(db, trip, fix, now)

  return EtaResponse(
    trip_id=trip.trip_id,
    eta_minutes=calculation.estimate.eta_minutes,
    source=calculation.estimate.source,
    remaining_distance_km=(round(calculation.remaining_distance_km, 3) if calculation.remaining_distance_km is not None else None),
    location_recorded_at=calculation.recorded_at,
    model_version=calculation.estimate.model_version_id,
  )
