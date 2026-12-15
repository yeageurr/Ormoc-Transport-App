from datetime import datetime, timedelta, timezone
from math import asin, cos, radians, sin, sqrt

from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from app.enums import TripStatus
from app.models.eta_prediction import EtaPrediction
from app.models.gps_log import GpsLog
from app.models.route import Route
from app.models.trip import Trip
from app.models.trip_pause_event import TripPauseEvent
from app.schemas.dashboard_trips import (
  DashboardAttentionTrip,
  DashboardIncomingTrip,
  DashboardOutgoingTrip,
  DashboardRecentTrip,
  DashboardTripDetailResponse,
  DashboardTripsResponse,
)


INCOMING_DISTANCE_METERS = 250
FRESH_SECONDS = 120
STATIONARY_WINDOW_MINUTES = 10
STATIONARY_RADIUS_METERS = 50
OVERDUE_MULTIPLIER = 1.5
RECENT_LIMIT = 10
EARTH_RADIUS_METERS = 6_371_000


def distance_to_bounding_box_meters(
  latitude: float,
  longitude: float,
  min_latitude: float,
  min_longitude: float,
  max_latitude: float,
  max_longitude: float,
) -> float:
  latitude = float(latitude)
  longitude = float(longitude)
  min_latitude = float(min_latitude)
  min_longitude = float(min_longitude)
  max_latitude = float(max_latitude)
  max_longitude = float(max_longitude)

  if min_latitude <= latitude <= max_latitude and min_longitude <= longitude <= max_longitude:
    return 0.0

  nearest_latitude = min(max(latitude, min_latitude), max_latitude)
  nearest_longitude = min(max(longitude, min_longitude), max_longitude)
  latitude_delta = radians(nearest_latitude - latitude)
  longitude_delta = radians(nearest_longitude - longitude)
  start_latitude = radians(latitude)
  end_latitude = radians(nearest_latitude)
  haversine = (
    sin(latitude_delta / 2) ** 2
    + cos(start_latitude) * cos(end_latitude) * sin(longitude_delta / 2) ** 2
  )
  return EARTH_RADIUS_METERS * 2 * asin(sqrt(haversine))


def _trip_relationship_options():
  return (
    joinedload(Trip.vehicle),
    joinedload(Trip.route).joinedload(Route.origin),
    joinedload(Trip.route).joinedload(Route.destination),
  )


def _build_live_trips_statement():
  return (
    select(Trip)
    .options(*_trip_relationship_options())
    .where(
      Trip.is_complete.is_(False),
      Trip.is_test.is_(False),
      Trip.status.in_((TripStatus.OUTGOING, TripStatus.RETURNING)),
    )
    .order_by(Trip.trip_id)
  )


def _build_recent_trips_statement():
  return (
    select(Trip)
    .options(*_trip_relationship_options())
    .where(Trip.is_complete.is_(True), Trip.is_test.is_(False))
    .order_by(Trip.time_arrived.desc().nulls_last(), Trip.trip_id.desc())
    .limit(RECENT_LIMIT)
  )


def _build_trip_detail_statement(trip_id: int):
  return (
    select(Trip)
    .options(
      joinedload(Trip.vehicle),
      joinedload(Trip.driver),
      joinedload(Trip.route).joinedload(Route.origin),
      joinedload(Trip.route).joinedload(Route.destination),
    )
    .where(Trip.trip_id == trip_id)
  )


def _build_latest_gps_statement(trip_ids: list[int]):
  return (
    select(GpsLog)
    .where(GpsLog.trip_id.in_(trip_ids))
    .distinct(GpsLog.trip_id)
    .order_by(GpsLog.trip_id, GpsLog.recorded_at.desc(), GpsLog.gps_log_id.desc())
  )


def _build_stationary_gps_statement(trip_ids: list[int], cutoff: datetime):
  return (
    select(GpsLog)
    .where(GpsLog.trip_id.in_(trip_ids), GpsLog.recorded_at >= cutoff)
    .order_by(GpsLog.trip_id, GpsLog.recorded_at.desc(), GpsLog.gps_log_id.desc())
  )


def _build_open_pause_statement(trip_ids: list[int]):
  return (
    select(TripPauseEvent.trip_id)
    .where(
      TripPauseEvent.trip_id.in_(trip_ids),
      TripPauseEvent.resumed_at.is_(None),
    )
    .distinct()
  )


def _build_latest_eta_statement(trip_ids: list[int]):
  return (
    select(EtaPrediction)
    .where(
      EtaPrediction.trip_id.in_(trip_ids),
      EtaPrediction.failure_reason.is_(None),
      EtaPrediction.source != "unavailable",
      EtaPrediction.predicted_at.is_not(None),
      EtaPrediction.predicted_at >= func.now() - text(f"INTERVAL '{FRESH_SECONDS} seconds'"),
    )
    .order_by(
      EtaPrediction.trip_id,
      EtaPrediction.predicted_at.desc(),
      EtaPrediction.prediction_id.desc(),
    )
  )


def _as_utc(value: datetime) -> datetime:
  if value.tzinfo is None:
    return value.replace(tzinfo=timezone.utc)
  return value.astimezone(timezone.utc)


def _latest_eligible_eta_by_trip(
  predictions: list[EtaPrediction],
  *,
  now: datetime,
) -> dict[int, EtaPrediction]:
  latest_by_trip = {}
  latest_order_by_trip = {}
  cutoff = _as_utc(now) - timedelta(seconds=FRESH_SECONDS)
  for prediction in predictions:
    if (
      prediction.failure_reason is not None
      or prediction.source == "unavailable"
      or prediction.predicted_at is None
      or _as_utc(prediction.predicted_at) < cutoff
    ):
      continue
    order = (_as_utc(prediction.predicted_at), prediction.prediction_id)
    if prediction.trip_id not in latest_order_by_trip or order > latest_order_by_trip[prediction.trip_id]:
      latest_by_trip[prediction.trip_id] = prediction
      latest_order_by_trip[prediction.trip_id] = order
  return latest_by_trip


def _vehicle_fields(trip: Trip) -> tuple[str, str]:
  return trip.vehicle.plate_number, trip.vehicle.body_number


def _distance_between_pings_meters(first: GpsLog, second: GpsLog) -> float:
  first_latitude = float(first.latitude)
  first_longitude = float(first.longitude)
  second_latitude = float(second.latitude)
  second_longitude = float(second.longitude)
  latitude_delta = radians(second_latitude - first_latitude)
  longitude_delta = radians(second_longitude - first_longitude)
  first_latitude_radians = radians(first_latitude)
  second_latitude_radians = radians(second_latitude)
  haversine = (
    sin(latitude_delta / 2) ** 2
    + cos(first_latitude_radians) * cos(second_latitude_radians) * sin(longitude_delta / 2) ** 2
  )
  return 2 * EARTH_RADIUS_METERS * asin(sqrt(haversine))


def _is_trip_stationary(
  pings: list[GpsLog],
  has_open_pause: bool,
  *,
  now: datetime,
  cutoff: datetime,
) -> bool:
  if has_open_pause or not pings:
    return False

  reference_time = _as_utc(now)
  window_cutoff = _as_utc(cutoff)
  window_pings = [
    ping for ping in pings
    if ping.recorded_at is not None and window_cutoff <= _as_utc(ping.recorded_at) <= reference_time
  ]
  if len(window_pings) < 3:
    return False

  newest_ping = max(
    window_pings,
    key=lambda ping: (_as_utc(ping.recorded_at), getattr(ping, "gps_log_id", 0)),
  )
  newest_time = _as_utc(newest_ping.recorded_at)
  if reference_time - newest_time > timedelta(seconds=FRESH_SECONDS):
    return False

  oldest_time = min(_as_utc(ping.recorded_at) for ping in window_pings)
  if reference_time - oldest_time < timedelta(minutes=9):
    return False

  return all(
    _distance_between_pings_meters(ping, newest_ping) <= STATIONARY_RADIUS_METERS
    for ping in window_pings
  )


def _make_live_trip(
  trip: Trip,
  *,
  now: datetime,
  eta_by_trip: dict[int, EtaPrediction],
  stationary: bool = False,
) -> dict:
  plate_number, body_number = _vehicle_fields(trip)
  eta = eta_by_trip.get(trip.trip_id)
  eta_minutes = None
  if (
    eta is not None
    and eta.failure_reason is None
    and eta.source != "unavailable"
    and eta.predicted_at is not None
    and _as_utc(eta.predicted_at) >= now - timedelta(seconds=FRESH_SECONDS)
  ):
    eta_minutes = float(eta.predicted_eta_minutes) if eta.predicted_eta_minutes is not None else None

  elapsed_minutes = round((now - _as_utc(trip.time_departed)).total_seconds() / 60, 1)
  route_average = trip.route.average_travel_duration
  average_duration_minutes = float(route_average) if route_average is not None else None
  overdue = False
  if average_duration_minutes is not None and average_duration_minutes > 0:
    # Elapsed time includes paused time; it does not subtract trip pauses.
    overdue = elapsed_minutes > average_duration_minutes * OVERDUE_MULTIPLIER

  return {
    "trip_id": trip.trip_id,
    "plate_number": plate_number,
    "body_number": body_number,
    "route_id": trip.route_id,
    "origin_terminal_name": trip.route.origin.terminal_name,
    "destination_name": trip.route.destination.name,
    "time_departed": trip.time_departed,
    "elapsed_minutes": elapsed_minutes,
    "overdue": overdue,
    "average_duration_minutes": average_duration_minutes,
    "stationary": stationary,
    "eta_minutes": eta_minutes,
  }


def _assemble_dashboard_trips(
  live_trips: list[Trip],
  recent_trips: list[Trip],
  gps_by_trip: dict[int, GpsLog],
  eta_by_trip: dict[int, EtaPrediction],
  *,
  generated_at: datetime,
  stationary_pings_by_trip: dict[int, list[GpsLog]] | None = None,
  open_pause_trip_ids: set[int] | None = None,
  stationary_cutoff: datetime | None = None,
) -> DashboardTripsResponse:
  now = _as_utc(generated_at)
  outgoing = []
  incoming = []
  incoming_trip_ids = set()
  route_count_map = {}

  for trip in live_trips:
    if trip.is_test or trip.is_complete or trip.status not in (TripStatus.OUTGOING, TripStatus.RETURNING):
      continue
    counts = route_count_map.setdefault(trip.route_id, {"outgoing_count": 0, "returning_count": 0})
    if trip.status == TripStatus.OUTGOING:
      counts["outgoing_count"] += 1
    else:
      counts["returning_count"] += 1

  route_counts = [
    {
      "route_id": route_id,
      **route_count_map[route_id],
    }
    for route_id in sorted(route_count_map)
  ]

  stationary_by_trip = {}
  if (
    stationary_pings_by_trip is not None
    and open_pause_trip_ids is not None
    and stationary_cutoff is not None
  ):
    stationary_by_trip = {
      trip.trip_id: _is_trip_stationary(
        stationary_pings_by_trip.get(trip.trip_id, []),
        trip.trip_id in open_pause_trip_ids,
        now=now,
        cutoff=stationary_cutoff,
      )
      for trip in live_trips
    }

  for trip in live_trips:
    if trip.is_test:
      continue
    ping = gps_by_trip.get(trip.trip_id)
    if trip.status == TripStatus.OUTGOING:
      outgoing.append(DashboardOutgoingTrip(**_make_live_trip(
        trip,
        now=now,
        eta_by_trip=eta_by_trip,
        stationary=stationary_by_trip.get(trip.trip_id, False),
      )))
      continue
    if trip.status != TripStatus.RETURNING or ping is None:
      continue
    if _as_utc(ping.recorded_at) < now - timedelta(seconds=FRESH_SECONDS):
      continue

    origin = trip.route.origin
    distance = distance_to_bounding_box_meters(
      ping.latitude,
      ping.longitude,
      origin.min_latitude,
      origin.min_longitude,
      origin.max_latitude,
      origin.max_longitude,
    )
    if distance <= INCOMING_DISTANCE_METERS:
      incoming.append(
        DashboardIncomingTrip(
          **_make_live_trip(
            trip,
            now=now,
            eta_by_trip=eta_by_trip,
            stationary=stationary_by_trip.get(trip.trip_id, False),
          ),
          distance_to_terminal_meters=round(distance),
        )
      )
      incoming_trip_ids.add(trip.trip_id)

  attention = []
  for trip in live_trips:
    if (
      trip.is_test
      or trip.is_complete
      or trip.status != TripStatus.RETURNING
      or trip.trip_id in incoming_trip_ids
    ):
      continue

    live_trip = _make_live_trip(
      trip,
      now=now,
      eta_by_trip=eta_by_trip,
      stationary=stationary_by_trip.get(trip.trip_id, False),
    )
    if not live_trip["overdue"] and not live_trip["stationary"]:
      continue

    ping = gps_by_trip.get(trip.trip_id)
    distance = None
    if ping is not None and _as_utc(ping.recorded_at) >= now - timedelta(seconds=FRESH_SECONDS):
      origin = trip.route.origin
      distance = round(distance_to_bounding_box_meters(
        ping.latitude,
        ping.longitude,
        origin.min_latitude,
        origin.min_longitude,
        origin.max_latitude,
        origin.max_longitude,
      ))

    attention.append(
      DashboardAttentionTrip(
        **live_trip,
        distance_to_terminal_meters=distance,
      )
    )
  attention.sort(key=lambda trip: (-trip.elapsed_minutes, trip.trip_id))

  recent = []
  for trip in recent_trips[:RECENT_LIMIT]:
    if trip.is_test:
      continue
    plate_number, body_number = _vehicle_fields(trip)
    recent.append(
      DashboardRecentTrip(
        trip_id=trip.trip_id,
        plate_number=plate_number,
        body_number=body_number,
        route_id=trip.route_id,
        origin_terminal_name=trip.route.origin.terminal_name,
        destination_name=trip.route.destination.name,
        time_departed=trip.time_departed,
        time_arrived=trip.time_arrived,
        duration_minutes=float(trip.trip_duration_minutes) if trip.trip_duration_minutes is not None else None,
        auto_ended=trip.completion_reason == "auto",
      )
    )

  return DashboardTripsResponse(
    generated_at=now,
    incoming_distance_meters=INCOMING_DISTANCE_METERS,
    fresh_seconds=FRESH_SECONDS,
    route_counts=route_counts,
    outgoing=outgoing,
    incoming=incoming,
    attention=attention,
    recent=recent,
  )


def get_dashboard_trips(db: Session) -> DashboardTripsResponse:
  generated_at = datetime.now(timezone.utc)
  stationary_cutoff = generated_at - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  live_trips = list(db.execute(_build_live_trips_statement()).scalars().unique().all())
  recent_trips = list(db.execute(_build_recent_trips_statement()).scalars().unique().all())

  gps_by_trip = {}
  eta_by_trip = {}
  stationary_pings_by_trip = {}
  open_pause_trip_ids = set()
  trip_ids = [trip.trip_id for trip in live_trips]
  if trip_ids:
    gps_by_trip = {
      row.trip_id: row
      for row in db.execute(_build_latest_gps_statement(trip_ids)).scalars().all()
    }
    eta_by_trip = _latest_eligible_eta_by_trip(
      list(db.execute(_build_latest_eta_statement(trip_ids)).scalars().all()),
      now=generated_at,
    )
    for ping in db.execute(_build_stationary_gps_statement(trip_ids, stationary_cutoff)).scalars().all():
      stationary_pings_by_trip.setdefault(ping.trip_id, []).append(ping)
    open_pause_trip_ids = set(db.execute(_build_open_pause_statement(trip_ids)).scalars().all())

  return _assemble_dashboard_trips(
    live_trips,
    recent_trips,
    gps_by_trip,
    eta_by_trip,
    generated_at=generated_at,
    stationary_pings_by_trip=stationary_pings_by_trip,
    open_pause_trip_ids=open_pause_trip_ids,
    stationary_cutoff=stationary_cutoff,
  )


def get_dashboard_trip_detail(db: Session, trip_id: int) -> DashboardTripDetailResponse:
  trips = db.execute(_build_trip_detail_statement(trip_id)).scalars().unique().all()
  if not trips:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

  trip = trips[0]
  driver = trip.driver
  return DashboardTripDetailResponse(
    trip_id=trip.trip_id,
    status=str(getattr(trip.status, "value", trip.status)),
    is_complete=trip.is_complete,
    time_departed=trip.time_departed,
    time_arrived=trip.time_arrived,
    duration_minutes=float(trip.trip_duration_minutes) if trip.trip_duration_minutes is not None else None,
    distance_traveled_km=float(trip.distance_traveled_km) if trip.distance_traveled_km is not None else None,
    average_speed_km=float(trip.average_speed_km) if trip.average_speed_km is not None else None,
    auto_ended=trip.completion_reason == "auto",
    plate_number=trip.vehicle.plate_number,
    body_number=trip.vehicle.body_number,
    route_id=trip.route_id,
    origin_terminal_name=trip.route.origin.terminal_name,
    destination_name=trip.route.destination.name,
    driver_name=f"{driver.first_name} {driver.last_name}",
    driver_code=driver.driver_id,
    contact_number=driver.contact_number,
    email=driver.email,
    license_number=driver.license_num,
    license_expiry=driver.license_expiry,
  )
