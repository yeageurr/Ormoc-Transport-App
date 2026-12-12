from sqlalchemy import and_, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload
from fastapi import HTTPException, status

from app.enums import AccountRole, AccountStatus
from app.models.driver_availability_request import DriverAvailabilityRequest
from app.models.driver_presence import DriverPresence
from app.models.route import Route
from app.models.trip import Trip
from app.models.user import User
from app.schemas.driver_availability_request import (
  RouteAvailabilityResponse,
  DriverAvailabilityRequestResponded,
  DriverAvailabilityRequestResponse,
)


DRIVER_ACTIVE_WINDOW_MINUTES = 2
AVAILABILITY_REQUEST_EXPIRY_MINUTES = 30

DRIVER_NOT_FOUND_DETAIL = "Driver not found."
DRIVER_ACCOUNT_INACTIVE_DETAIL = "Driver account is not active."
DRIVER_NOT_ACTIVE_DETAIL = "Driver is not active: no recent app heartbeat was recorded."
TRIP_IN_PROGRESS_DETAIL = "Driver has a trip in progress."
NO_PREVIOUS_TRIP_DETAIL = "Driver has no previous trip to determine a route."
ALREADY_ASKED_DETAIL = "Driver already has an unexpired availability request."
REQUEST_RACE_DETAIL = "An availability request was created concurrently; please refresh and try again."
RESPONSE_ALREADY_ANSWERED_DETAIL = "This availability request was already answered or has expired."
RESPONSE_EXPIRED_DETAIL = "This availability request has expired."

PENDING_REQUEST_UNIQUE_INDEX = "uq_driver_availability_requests_pending_driver"


def _expire_stale_pending_statement(driver_id: int):
  return (
    update(DriverAvailabilityRequest)
    .where(
      DriverAvailabilityRequest.driver_id == driver_id,
      DriverAvailabilityRequest.status == "pending",
      DriverAvailabilityRequest.expires_at <= func.now(),
    )
    .values(status="expired")
  )


def _create_pending_request_statement(driver_id: int, route_id: int, requested_by: int):
  return (
    insert(DriverAvailabilityRequest)
    .values(
      driver_id=driver_id,
      route_id=route_id,
      status="pending",
      requested_by=requested_by,
      created_at=func.now(),
      expires_at=func.now() + text(
        f"INTERVAL '{AVAILABILITY_REQUEST_EXPIRY_MINUTES} minutes'"
      ),
    )
    .returning(
      DriverAvailabilityRequest.request_id,
      DriverAvailabilityRequest.driver_id,
      DriverAvailabilityRequest.route_id,
      DriverAvailabilityRequest.status,
      DriverAvailabilityRequest.expires_at,
    )
  )


def _is_pending_request_unique_violation(error: IntegrityError) -> bool:
  original = getattr(error, "orig", None)
  diagnostic = getattr(original, "diag", None)
  return getattr(diagnostic, "constraint_name", None) == PENDING_REQUEST_UNIQUE_INDEX


def _build_response_update(request_id: int, driver_id: int, action: str):
  statement = (
    update(DriverAvailabilityRequest)
    .where(
      DriverAvailabilityRequest.request_id == request_id,
      DriverAvailabilityRequest.driver_id == driver_id,
      DriverAvailabilityRequest.status == "pending",
      DriverAvailabilityRequest.expires_at > func.now(),
    )
    .values(
      status="confirmed" if action == "confirm" else "declined",
      responded_at=func.now(),
    )
    .returning(
      DriverAvailabilityRequest.request_id,
      DriverAvailabilityRequest.status,
      DriverAvailabilityRequest.responded_at,
      DriverAvailabilityRequest.expires_at,
    )
  )
  if action == "confirm":
    no_trip_in_progress = ~select(Trip.trip_id).where(
      Trip.driver_id == driver_id,
      Trip.is_complete.is_(False),
    ).exists()
    statement = statement.where(no_trip_in_progress)
  return statement


def respond_to_driver_availability_request(
  db: Session,
  *,
  request_id: int,
  driver_id: int,
  action: str,
) -> DriverAvailabilityRequestResponded:
  result = db.execute(_build_response_update(request_id, driver_id, action))
  updated = result.first()
  if updated is not None:
    db.commit()
    return DriverAvailabilityRequestResponded(
      request_id=updated.request_id,
      status=updated.status,
      responded_at=updated.responded_at,
      expires_at=updated.expires_at,
    )

  request = (
    db.query(DriverAvailabilityRequest)
    .filter(DriverAvailabilityRequest.request_id == request_id)
    .first()
  )
  if request is None or request.driver_id != driver_id:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="Availability request not found.",
    )
  if request.status != "pending":
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=RESPONSE_ALREADY_ANSWERED_DETAIL,
    )

  expired_request = (
    db.query(DriverAvailabilityRequest)
    .filter(
      DriverAvailabilityRequest.request_id == request_id,
      DriverAvailabilityRequest.expires_at <= func.now(),
    )
    .first()
  )
  if expired_request is not None:
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=RESPONSE_EXPIRED_DETAIL,
    )

  if action == "confirm":
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=TRIP_IN_PROGRESS_DETAIL)

  raise HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="Availability request could not be updated. Please refresh and try again.",
  )


def _build_route_availability_statement():
  count_distinct_drivers = func.count(
    func.distinct(DriverAvailabilityRequest.driver_id)
  ).label("available_count")
  return (
    select(Route.route_id, count_distinct_drivers)
    .select_from(Route)
    .outerjoin(
      DriverAvailabilityRequest,
      and_(
        DriverAvailabilityRequest.route_id == Route.route_id,
        DriverAvailabilityRequest.status == "confirmed",
        DriverAvailabilityRequest.expires_at > func.now(),
      ),
    )
    .where(Route.is_active.is_(True))
    .group_by(Route.route_id)
    .order_by(Route.route_id)
  )


def get_route_availability_counts(db: Session):
  rows = db.execute(_build_route_availability_statement()).all()
  return [
    RouteAvailabilityResponse(route_id=route_id, available_count=available_count)
    for route_id, available_count in rows
  ]


def ask_driver_availability(
  db: Session,
  *,
  driver_id: int,
  admin_account_id: int,
) -> DriverAvailabilityRequestResponse:
  driver = (
    db.query(User)
    .options(joinedload(User.account))
    .filter(User.user_id == driver_id)
    .first()
  )
  if driver is None or driver.account.role != AccountRole.DRIVER:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DRIVER_NOT_FOUND_DETAIL)

  if driver.account.status != AccountStatus.ACTIVE:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DRIVER_ACCOUNT_INACTIVE_DETAIL)

  active_presence_cutoff = func.now() - text(
    f"INTERVAL '{DRIVER_ACTIVE_WINDOW_MINUTES} minutes'"
  )
  presence = (
    db.query(DriverPresence)
    .filter(
      DriverPresence.driver_id == driver_id,
      DriverPresence.last_seen_at >= active_presence_cutoff,
    )
    .first()
  )
  if presence is None:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DRIVER_NOT_ACTIVE_DETAIL)

  in_progress_trip = (
    db.query(Trip)
    .filter(Trip.driver_id == driver_id, Trip.is_complete.is_(False))
    .first()
  )
  if in_progress_trip is not None:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=TRIP_IN_PROGRESS_DETAIL)

  latest_trip = (
    db.query(Trip)
    .filter(Trip.driver_id == driver_id)
    .order_by(Trip.time_departed.desc(), Trip.trip_id.desc())
    .first()
  )
  if latest_trip is None:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=NO_PREVIOUS_TRIP_DETAIL)

  db.execute(_expire_stale_pending_statement(driver_id))
  existing_request = (
    db.query(DriverAvailabilityRequest)
    .filter(
      DriverAvailabilityRequest.driver_id == driver_id,
      DriverAvailabilityRequest.status == "pending",
      DriverAvailabilityRequest.expires_at > func.now(),
    )
    .first()
  )
  if existing_request is not None:
    db.commit()
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=ALREADY_ASKED_DETAIL)

  try:
    result = db.execute(
      _create_pending_request_statement(driver_id, latest_trip.route_id, admin_account_id)
    )
    created = result.one()
    db.commit()
  except IntegrityError as error:
    db.rollback()
    if _is_pending_request_unique_violation(error):
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=REQUEST_RACE_DETAIL) from error
    raise

  return DriverAvailabilityRequestResponse(
    request_id=created.request_id,
    driver_id=created.driver_id,
    route_id=created.route_id,
    status=created.status,
    expires_at=created.expires_at,
  )
