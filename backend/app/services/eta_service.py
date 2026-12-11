"""Shared ETA input construction, model selection, freshness, and persistence."""

from __future__ import annotations

import logging
import importlib.metadata
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter
from collections import Counter
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import SessionLocal
from app.enums import TripStatus
from app.models.eta_model_version import EtaModelVersion
from app.models.eta_prediction import EtaPrediction
from app.models.gps_log import GpsLog
from app.models.trip import Trip
from app.services.eta_features import SCHEMA_VERSION, build_feature_dict
from app.services.eta_prediction import EtaEstimate, baseline_eta_minutes, load_registered_model, predict_eta
from app.services.route_progress import remaining_route_distance_km

logger = logging.getLogger(__name__)
PH = ZoneInfo("Asia/Manila")
MAX_FIX_AGE_SECONDS = 60
AVAILABLE_SOURCES = ("trained_model", "distance_speed_fallback")
PROJECT_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class EtaCalculation:
  estimate: EtaEstimate
  remaining_distance_km: float | None
  recorded_at: datetime | None
  model_features: dict[str, float] | None
  baseline_eta_minutes: float | None
  failure_reason: str | None = None
  raw_sample: dict[str, float] | None = None


def _as_utc(value: datetime) -> datetime:
  return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def active_model(db: Session) -> EtaModelVersion | None:
  """Read the active model registry row; registry writes belong to Part 4."""
  return (
    db.query(EtaModelVersion)
    .filter(EtaModelVersion.is_active.is_(True))
    .order_by(EtaModelVersion.trained_at.desc(), EtaModelVersion.version_id.desc())
    .first()
  )


def initialize_eta_model() -> None:
  """Warm the active registered artifact once during application startup."""
  db = SessionLocal()
  try:
    version = active_model(db)
    if version is None:
      logger.info(
        "ETA startup: source=distance_speed_fallback; no active registry version; Python=%s",
        sys.version.split()[0],
      )
      return
    path = resolve_model_path(version.artifact_path)
    started = perf_counter()
    try:
      loaded = path.is_file() and load_registered_model(path, version.version_id)
    except Exception:
      logger.exception("ETA startup: could not load registered model version %s", version.version_id)
      loaded = False
    elapsed = perf_counter() - started
    logger.info(
      "ETA startup: source=%s active_version_id=%s model_file_present=%s load_seconds=%.3f Python=%s",
      "trained_model" if loaded else "distance_speed_fallback",
      version.version_id,
      path.is_file(),
      elapsed,
      sys.version.split()[0],
    )
  except Exception:
    logger.exception(
      "ETA startup: registry unavailable; serving distance/speed fallback; Python=%s",
      sys.version.split()[0],
    )
  finally:
    db.close()


def eta_model_status(db: Session) -> dict[str, object]:
  """Admin diagnostic for active artifact availability and recent sources."""
  version = active_model(db)
  model_file_present = False
  serving_trained_model = False
  if version is not None:
    path = resolve_model_path(version.artifact_path)
    model_file_present = path.is_file()
    if model_file_present:
      try:
        serving_trained_model = load_registered_model(path, version.version_id)
      except Exception:
        logger.exception("ETA status: could not load model version %s", version.version_id)

  recent_sources = [
    source
    for (source,) in (
      db.query(EtaPrediction.source)
      .order_by(EtaPrediction.created_at.desc(), EtaPrediction.prediction_id.desc())
      .limit(100)
      .all()
    )
  ]
  return {
    "active_version_id": version.version_id if version else None,
    "source_in_use": "trained_model" if serving_trained_model else "fallback",
    "scikit_learn_version": _installed_version("scikit-learn"),
    "joblib_version": _installed_version("joblib"),
    "pandas_version": _installed_version("pandas"),
    "model_file_present": model_file_present,
    "last_100_prediction_source_counts": dict(Counter(recent_sources)),
  }


def _installed_version(package_name: str) -> str | None:
  try:
    return importlib.metadata.version(package_name)
  except importlib.metadata.PackageNotFoundError:
    return None


def resolve_model_path(artifact_path: str) -> Path:
  """Resolve backend-relative artifacts and the legacy repository-relative path."""
  path = Path(artifact_path)
  if path.is_absolute():
    return path
  backend_root = PROJECT_ROOT / "backend"
  candidates = (backend_root / path, PROJECT_ROOT / path)
  return next((candidate for candidate in candidates if candidate.is_file()), candidates[0])


def build_eta_inputs(trip: Trip, ping: GpsLog | None, now: datetime | None = None) -> EtaCalculation:
  """Build the model inputs from one persisted ping, using its recorded_at clock."""
  if ping is None:
    return EtaCalculation(EtaEstimate(None, "unavailable"), None, None, None, None, "no_fix")

  recorded_at = _as_utc(ping.recorded_at)
  route = trip.route
  if route is None:
    return EtaCalculation(EtaEstimate(None, "unavailable"), None, recorded_at, None, None, "off_route")

  route_distance = float(route.distance or 0)
  average_duration_minutes = float(route.average_travel_duration or 0)
  route_average_speed = route_distance * 60 / average_duration_minutes if average_duration_minutes > 0 else 0
  departed_at = _as_utc(trip.time_departed)
  local_time = recorded_at.astimezone(PH)

  def raw_sample_for(remaining_km: float) -> dict[str, float]:
    return {
      "remaining_distance_km": remaining_km,
      "route_distance_km": route_distance,
      "current_speed_kmh": max(0.0, float(ping.speed_kmh or 0)),
      "route_average_speed_kmh": route_average_speed,
      "trip_elapsed_minutes": max(0.0, (recorded_at - departed_at).total_seconds() / 60),
      "local_hour": local_time.hour,
      "day_of_week": local_time.weekday(),
      "is_returning": int(trip.status == TripStatus.RETURNING),
    }

  progress = remaining_route_distance_km(
    route.route_geometry,
    float(ping.latitude),
    float(ping.longitude),
    route_distance,
    returning=trip.status == TripStatus.RETURNING,
  )
  if progress is None:
    # Preserve the normal off-route failure while recording the route-projected
    # distance/speed baseline when the route geometry itself is usable.
    projected = remaining_route_distance_km(
      route.route_geometry,
      float(ping.latitude),
      float(ping.longitude),
      route_distance,
      returning=trip.status == TripStatus.RETURNING,
      enforce_snap_limit=False,
    )
    if projected is None:
      return EtaCalculation(EtaEstimate(None, "unavailable"), None, recorded_at, None, None, "off_route")
    projected_remaining_km, _ = projected
    sample = raw_sample_for(projected_remaining_km)
    try:
      baseline = baseline_eta_minutes(sample)
    except ValueError:
      baseline = None
    return EtaCalculation(
      EtaEstimate(None, "unavailable"), projected_remaining_km,
      recorded_at, None, baseline, "off_route", sample,
    )

  remaining_km, _snap_distance_m = progress
  sample = raw_sample_for(remaining_km)
  try:
    features = build_feature_dict(sample)
    baseline = baseline_eta_minutes(sample)
  except ValueError:
    return EtaCalculation(EtaEstimate(None, "unavailable"), remaining_km, recorded_at, None, None, "error", sample)

  now_utc = _as_utc(now or datetime.now(timezone.utc))
  if (now_utc - recorded_at).total_seconds() > MAX_FIX_AGE_SECONDS:
    return EtaCalculation(EtaEstimate(None, "unavailable"), remaining_km, recorded_at, features, baseline, "stale_fix", sample)
  return EtaCalculation(EtaEstimate(None, "unavailable"), remaining_km, recorded_at, features, baseline, None, sample)


def calculate_eta(db: Session, trip: Trip, ping: GpsLog | None, now: datetime | None = None) -> EtaCalculation:
  """Calculate an ETA from the persisted ping; does not write prediction rows."""
  try:
    calculation = build_eta_inputs(trip, ping, now)
  except Exception:
    logger.exception("Could not construct ETA inputs for trip %s", getattr(trip, "trip_id", None))
    return EtaCalculation(
      EtaEstimate(None, "unavailable"), None,
      _as_utc(ping.recorded_at) if ping is not None else None,
      None, None, "error",
    )
  if calculation.failure_reason:
    return calculation
  assert ping is not None

  try:
    active = active_model(db)
    path = resolve_model_path(active.artifact_path) if active else None
    estimate = predict_eta(
      calculation.raw_sample or {},
      model_path=path,
      model_version_id=active.version_id if active else None,
    )
  except ValueError:
    return EtaCalculation(
      EtaEstimate(None, "unavailable"), calculation.remaining_distance_km,
      calculation.recorded_at, calculation.model_features,
      calculation.baseline_eta_minutes, "error", calculation.raw_sample,
    )
  except Exception:
    logger.exception("ETA inference failed for trip %s", trip.trip_id)
    return EtaCalculation(
      EtaEstimate(None, "unavailable"), calculation.remaining_distance_km,
      calculation.recorded_at, calculation.model_features,
      calculation.baseline_eta_minutes, "error", calculation.raw_sample,
    )

  if estimate.eta_minutes is None:
    return EtaCalculation(
      estimate, calculation.remaining_distance_km, calculation.recorded_at,
      calculation.model_features, calculation.baseline_eta_minutes, "speed_zero",
      calculation.raw_sample,
    )
  return EtaCalculation(
    estimate, calculation.remaining_distance_km, calculation.recorded_at,
    calculation.model_features, calculation.baseline_eta_minutes, None,
    calculation.raw_sample,
  )


def latest_fresh_prediction(db: Session, trip_id: int, now: datetime | None = None) -> EtaPrediction | None:
  """Return a successful prediction less than 60 seconds old, if one exists."""
  now_utc = _as_utc(now or datetime.now(timezone.utc))
  latest = (
    db.query(EtaPrediction)
    .options(joinedload(EtaPrediction.gps_log))
    .filter(EtaPrediction.trip_id == trip_id)
    .order_by(EtaPrediction.predicted_at.desc().nullslast(), EtaPrediction.prediction_id.desc())
    .first()
  )
  if latest is None or not is_fresh_successful_prediction(latest, now_utc):
    return None
  return latest


def is_fresh_successful_prediction(prediction: EtaPrediction, now: datetime) -> bool:
  """Failed or old latest rows must trigger an on-demand estimate."""
  if prediction.source not in AVAILABLE_SOURCES or prediction.predicted_eta_minutes is None or prediction.predicted_at is None:
    return False
  predicted_at = _as_utc(prediction.predicted_at)
  age_seconds = (_as_utc(now) - predicted_at).total_seconds()
  return 0 <= age_seconds < MAX_FIX_AGE_SECONDS


def record_eta_prediction(trip_id: int, gps_log_id: int) -> None:
  """Background entry point: owns and closes its DB session; never raises."""
  db = SessionLocal()
  calculation: EtaCalculation | None = None
  ping: GpsLog | None = None
  trip: Trip | None = None
  try:
    existing = db.query(EtaPrediction.prediction_id).filter(
      EtaPrediction.trip_id == trip_id,
      EtaPrediction.gps_log_id == gps_log_id,
    ).first()
    if existing:
      return

    trip = (
      db.query(Trip)
      .options(joinedload(Trip.route))
      .filter(Trip.trip_id == trip_id)
      .first()
    )
    ping = db.query(GpsLog).filter(GpsLog.gps_log_id == gps_log_id, GpsLog.trip_id == trip_id).first()
    if trip is None:
      logger.error("Cannot record ETA for missing trip %s", trip_id)
      return

    calculation = calculate_eta(db, trip, ping)
    estimate = calculation.estimate
    failure_reason = calculation.failure_reason
    if estimate.eta_minutes is None and failure_reason is None:
      failure_reason = "speed_zero"
    source = estimate.source if estimate.eta_minutes is not None else "unavailable"
    row = EtaPrediction(
      trip_id=trip_id,
      gps_log_id=gps_log_id,
      predicted_at=calculation.recorded_at,
      predicted_eta_minutes=estimate.eta_minutes if source != "unavailable" else None,
      predicted_arrival_at=(calculation.recorded_at + timedelta(minutes=estimate.eta_minutes))
        if calculation.recorded_at is not None and estimate.eta_minutes is not None else None,
      source=source,
      failure_reason=failure_reason if source == "unavailable" else None,
      model_version_id=estimate.model_version_id if source == "trained_model" else None,
      schema_version=SCHEMA_VERSION,
      features=calculation.model_features,
      remaining_distance_km=calculation.remaining_distance_km,
      baseline_eta_minutes=calculation.baseline_eta_minutes,
    )
    # The background task can finish after trip completion. Preserve the actual
    # outcome in that race instead of relying on a later backfill.
    completed_at = getattr(trip, "time_arrived", None)
    if getattr(trip, "is_complete", False) and completed_at is not None:
      row.actual_arrival_at = completed_at
      row.error_seconds = (
        (completed_at - row.predicted_arrival_at).total_seconds()
        if row.predicted_arrival_at is not None else None
      )
    db.add(row)
    db.commit()
  except IntegrityError:
    db.rollback()
    # The same ping can be processed more than once; the unique constraint wins.
    logger.info("ETA prediction already recorded for trip %s ping %s", trip_id, gps_log_id)
  except Exception:
    db.rollback()
    logger.exception("ETA prediction failed for trip %s ping %s", trip_id, gps_log_id)
    try:
      row = EtaPrediction(
        trip_id=trip_id,
        gps_log_id=gps_log_id,
        predicted_at=calculation.recorded_at if calculation else (_as_utc(ping.recorded_at) if ping else None),
        source="unavailable",
        failure_reason="error",
        schema_version=SCHEMA_VERSION,
        features=calculation.model_features if calculation else None,
        remaining_distance_km=calculation.remaining_distance_km if calculation else None,
        baseline_eta_minutes=calculation.baseline_eta_minutes if calculation else None,
      )
      completed_at = getattr(trip, "time_arrived", None) if trip is not None else None
      if trip is not None and getattr(trip, "is_complete", False) and completed_at is not None:
        row.actual_arrival_at = completed_at
      db.add(row)
      db.commit()
    except IntegrityError:
      db.rollback()
    except Exception:
      db.rollback()
      logger.exception("Could not persist unavailable ETA row for trip %s ping %s", trip_id, gps_log_id)
  finally:
    db.close()
