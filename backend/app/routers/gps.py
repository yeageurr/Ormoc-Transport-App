from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.account import Account
from app.models.trip import Trip
from app.models.gps_log import GpsLog
from app.models.driver_location import DriverLocation
from app.schemas.gps_log import CurrentLocationPing, GpsPing, GpsLogResponse
from app.core.permissions import get_driver_profile, require_role
from app.enums import AccountRole
from app.services.eta_service import record_eta_prediction

router = APIRouter()


@router.post("/current")
def update_current_location( payload: CurrentLocationPing, db: Session = Depends(get_db), current_driver: Account = Depends(require_role(AccountRole.DRIVER)), ):
  """Store the latest foreground fix for the Commuter live map."""
  driver = get_driver_profile(db, current_driver)

  active_trip = (
    db.query(Trip)
    .filter(
      Trip.is_complete.is_(False),
      Trip.driver_id == driver.user_id,
    )
    .first()
  )
  vehicle = active_trip.vehicle if active_trip else driver.active_vehicle

  if vehicle is None:
    raise HTTPException(
      status_code = status.HTTP_404_NOT_FOUND, 
      detail = "No vehicle is assigned to this driver"
    )

  if active_trip is None:
    vehicle_trip = db.query(Trip).filter(
      Trip.is_complete.is_(False),
      Trip.vehicle_id == vehicle.vehicle_id,
    ).first()
    if vehicle_trip:
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="This vehicle is currently being used for another driver's active trip",
      )

  location = db.query(DriverLocation).filter(
    DriverLocation.driver_id == driver.user_id
  ).first()

  if location is None:
    location = DriverLocation(driver_id=driver.user_id)
    db.add(location)

  location.vehicle_id = vehicle.vehicle_id
  location.latitude = payload.latitude
  location.longitude = payload.longitude
  location.speed_kmh = payload.speed_kmh
  location.recorded_at = datetime.now(ZoneInfo("UTC"))
  db.commit()
  return {"detail": "Current location updated"}


@router.post("", response_model=GpsLogResponse, status_code=status.HTTP_201_CREATED)
def log_gps_ping(
  payload: GpsPing,
  background_tasks: BackgroundTasks,
  db: Session = Depends(get_db),
  current_driver: Account = Depends(require_role(AccountRole.DRIVER)),
):

  trip = db.query(Trip).filter(Trip.trip_id == payload.trip_id).first()
  if trip is None:
    raise HTTPException(
      status_code = status.HTTP_404_NOT_FOUND,
      detail="Trip not found"
    )

  if trip.driver_id != get_driver_profile(db, current_driver).user_id:
    raise HTTPException(
      status_code = status.HTTP_403_FORBIDDEN,
      detail = "This trip does not belong to you",
    )

  if trip.is_complete:
    raise HTTPException(
      status_code = status.HTTP_400_BAD_REQUEST,
      detail = "Cannot log GPS pings for a completed trip",
    )

  gps_log = GpsLog(
    trip_id=payload.trip_id,
    latitude=payload.latitude,
    longitude=payload.longitude,
    speed_kmh=payload.speed_kmh,
    accuracy_meters=payload.accuracy_meters,
  )

  db.add(gps_log)
  db.commit()
  db.refresh(gps_log)
  background_tasks.add_task(record_eta_prediction, trip.trip_id, gps_log.gps_log_id)
  return gps_log


@router.get("/trip/{trip_id}", response_model=list[GpsLogResponse])
def get_trip_path(
  trip_id: int,
  db: Session = Depends(get_db),
  current_account: Account = Depends(require_role(AccountRole.DRIVER)),
):
  """Full GPS trail for a trip — used to draw the route path after the fact."""
  trip = db.query(Trip).filter(Trip.trip_id == trip_id).first()
  if trip is None:
    raise HTTPException(
      status_code = status.HTTP_404_NOT_FOUND, 
      detail = "Trip not found"
    )

  driver = get_driver_profile(db, current_account)
  if trip.driver_id != driver.user_id:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

  return (
    db.query(GpsLog)
    .filter(GpsLog.trip_id == trip_id)
    .order_by(GpsLog.recorded_at.asc())
    .all()
  )
