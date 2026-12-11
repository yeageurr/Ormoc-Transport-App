"""Read-only SQL summaries for the administrator ETA study view."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, case, extract, func, or_
from sqlalchemy.orm import Session

from app.models.eta_evaluation_run import EtaEvaluationRun
from app.models.eta_model_version import EtaModelVersion
from app.models.eta_prediction import EtaPrediction
from app.models.trip import Trip
from app.schemas.eta_study import EtaStudySummaryResponse
from app.services.leg_eligibility import EligibilityThresholds, first_db_exclusion_reason


ELIGIBILITY_BASIS = (
  "Database-retained rules only: completed with an arrival, driver-completed, "
  "not test-flagged, and duration from 3 through 180 minutes. GPS ping-count and "
  "matched-ping rules are not applied because biweekly cleanup archives GPS logs. "
  "evaluate_eta_study.py is the authoritative eligibility result."
)
SUCCESSFUL_PREDICTION = and_(
  EtaPrediction.failure_reason.is_(None),
  EtaPrediction.source != "unavailable",
)


def _duration_minutes_expression(db: Session):
  dialect_name = db.get_bind().dialect.name
  if dialect_name == "sqlite":
    return (func.julianday(Trip.time_arrived) - func.julianday(Trip.time_departed)) * 1440.0
  return extract("epoch", Trip.time_arrived - Trip.time_departed) / 60.0


def _completed_trip_query(db: Session):
  return db.query(Trip).filter(
    Trip.is_complete.is_(True),
    Trip.time_arrived.is_not(None),
  )


def _sql_db_rejection_reason(duration_expression, thresholds: EligibilityThresholds):
  invalid_completion_reason = or_(
    Trip.completion_reason.is_(None),
    ~Trip.completion_reason.in_(("driver", "auto")),
  )
  return case(
    (Trip.completion_reason == "auto", "auto_ended"),
    (invalid_completion_reason, "invalid_completion_reason"),
    (Trip.is_test.is_(True), "test_flagged"),
    (duration_expression < thresholds.min_minutes, "too_short"),
    (duration_expression > thresholds.max_minutes, "too_long"),
    else_=None,
  )


def _prediction_aggregates(db: Session):
  successful_count = func.sum(case((SUCCESSFUL_PREDICTION, 1), else_=0)).label("successful_count")
  null_error_count = func.sum(
    case((and_(SUCCESSFUL_PREDICTION, EtaPrediction.error_seconds.is_(None)), 1), else_=0)
  ).label("null_error_count")
  mae = func.avg(
    case(
      (and_(SUCCESSFUL_PREDICTION, EtaPrediction.error_seconds.is_not(None)), func.abs(EtaPrediction.error_seconds) / 60.0),
      else_=None,
    )
  ).label("mae_minutes")
  mean_signed_error = func.avg(
    case(
      (and_(SUCCESSFUL_PREDICTION, EtaPrediction.error_seconds.is_not(None)), EtaPrediction.error_seconds / 60.0),
      else_=None,
    )
  ).label("mean_signed_error_minutes")
  completed_ids = _completed_trip_query(db).with_entities(Trip.trip_id).subquery()
  return (
    db.query(
      EtaPrediction.trip_id.label("trip_id"),
      successful_count,
      null_error_count,
      mae,
      mean_signed_error,
    )
    .join(completed_ids, completed_ids.c.trip_id == EtaPrediction.trip_id)
    .group_by(EtaPrediction.trip_id)
    .subquery()
  )


def _first_successful_predictions(db: Session):
  ranked = (
    db.query(
      EtaPrediction.trip_id.label("trip_id"),
      EtaPrediction.prediction_id.label("prediction_id"),
      EtaPrediction.predicted_at.label("predicted_at"),
      EtaPrediction.predicted_eta_minutes.label("predicted_eta_minutes"),
      EtaPrediction.source.label("source"),
      EtaPrediction.model_version_id.label("model_version_id"),
      func.row_number()
      .over(
        partition_by=EtaPrediction.trip_id,
        order_by=(EtaPrediction.predicted_at.asc().nullslast(), EtaPrediction.prediction_id.asc()),
      )
      .label("row_number"),
    )
    .filter(SUCCESSFUL_PREDICTION)
    .subquery()
  )
  return db.query(ranked).filter(ranked.c.row_number == 1).subquery()


def _as_utc(value: datetime | None) -> datetime | None:
  if value is None:
    return None
  if value.tzinfo is None:
    return value.replace(tzinfo=timezone.utc)
  return value.astimezone(timezone.utc)


def _float_or_none(value: Any) -> float | None:
  return None if value is None else float(value)


def _db_eligibility(leg: Trip, duration_minutes: float, thresholds: EligibilityThresholds) -> str | None:
  try:
    return first_db_exclusion_reason(
      {
        "trip_id": leg.trip_id,
        "is_complete": bool(leg.is_complete),
        "time_arrived": leg.time_arrived,
        "completion_reason": leg.completion_reason,
        "is_test": bool(leg.is_test),
        "duration_minutes": duration_minutes,
      },
      thresholds,
    )
  except (KeyError, TypeError, ValueError):
    # Malformed legacy rows remain visible but are never labeled eligible.
    return "invalid_completion_reason"


def eta_study_summary(db: Session, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
  """Return stored ETA study information without model loading or writes."""
  if not 1 <= limit <= 200:
    raise ValueError("limit must be between 1 and 200")
  if offset < 0:
    raise ValueError("offset must be non-negative")
  thresholds = EligibilityThresholds()
  duration_expression = _duration_minutes_expression(db)
  rejection_expression = _sql_db_rejection_reason(duration_expression, thresholds)
  completed_query = _completed_trip_query(db)

  total_completed_legs = completed_query.count()
  rejection_counts = dict(
    db.query(rejection_expression.label("reason"), func.count(Trip.trip_id))
    .filter(Trip.is_complete.is_(True), Trip.time_arrived.is_not(None))
    .group_by(rejection_expression)
    .all()
  )
  eligible_by_db_rules = int(rejection_counts.pop(None, 0))
  test_flagged_legs = int(
    completed_query.filter(Trip.is_test.is_(True)).count()
  )

  prediction_aggregates = _prediction_aggregates(db)
  first_prediction = _first_successful_predictions(db)
  leg_rows = (
    db.query(
      Trip,
      duration_expression.label("duration_minutes"),
      prediction_aggregates.c.successful_count,
      prediction_aggregates.c.null_error_count,
      prediction_aggregates.c.mae_minutes,
      prediction_aggregates.c.mean_signed_error_minutes,
      first_prediction.c.predicted_at,
      first_prediction.c.predicted_eta_minutes,
      first_prediction.c.source,
      first_prediction.c.model_version_id,
    )
    .outerjoin(prediction_aggregates, prediction_aggregates.c.trip_id == Trip.trip_id)
    .outerjoin(
      first_prediction,
      and_(first_prediction.c.trip_id == Trip.trip_id, first_prediction.c.row_number == 1),
    )
    .filter(Trip.is_complete.is_(True), Trip.time_arrived.is_not(None))
    .order_by(Trip.time_arrived.desc(), Trip.trip_id.desc())
    .limit(limit)
    .offset(offset)
    .all()
  )

  legs: list[dict[str, Any]] = []
  for row in leg_rows:
    trip = row[0]
    duration = float(row.duration_minutes)
    reason = _db_eligibility(trip, duration, thresholds)
    first_predicted_at = _as_utc(row.predicted_at)
    first_eta = _float_or_none(row.predicted_eta_minutes)
    predicted_arrival = (
      first_predicted_at + timedelta(minutes=first_eta)
      if first_predicted_at is not None and first_eta is not None
      else None
    )
    legs.append({
      "trip_id": trip.trip_id,
      "route_id": trip.route_id,
      "direction": getattr(trip.status, "value", trip.status),
      "start_time": _as_utc(trip.time_departed),
      "actual_arrival_at": _as_utc(trip.time_arrived),
      "actual_duration_minutes": duration,
      "successful_prediction_count": int(row.successful_count or 0),
      "successful_predictions_with_null_error_count": int(row.null_error_count or 0),
      "first_successful_prediction_arrival_at": predicted_arrival,
      "first_successful_prediction_source": row.source,
      "first_successful_prediction_model_version_id": row.model_version_id,
      "leg_mae_minutes": _float_or_none(row.mae_minutes),
      "mean_signed_error_minutes": _float_or_none(row.mean_signed_error_minutes),
      "is_test": bool(trip.is_test),
      "eligible_by_db_rules": reason is None,
      "rejection_reason": reason,
    })

  successful_count_expr = func.sum(case((SUCCESSFUL_PREDICTION, 1), else_=0))
  version_counts = {
    version_id: (int(total or 0), int(successful or 0))
    for version_id, total, successful in db.query(
      EtaPrediction.model_version_id,
      func.count(EtaPrediction.prediction_id),
      successful_count_expr,
    ).group_by(EtaPrediction.model_version_id).all()
  }
  versions = []
  for version in db.query(EtaModelVersion).order_by(EtaModelVersion.version_id.desc()).all():
    total, successful = version_counts.get(version.version_id, (0, 0))
    versions.append({
      "version_id": version.version_id,
      "algorithm": version.algorithm,
      "n_training_trips": version.n_training_trips,
      "data_cutoff": _as_utc(version.data_cutoff),
      "is_active": bool(version.is_active),
      "metrics": version.metrics,
      "prediction_count": total,
      "successful_prediction_count": successful,
    })
  fallback_total, fallback_successful = version_counts.get(None, (0, 0))
  if fallback_total:
    versions.append({
      "version_id": None,
      "algorithm": "fallback",
      "n_training_trips": None,
      "data_cutoff": None,
      "is_active": None,
      "metrics": None,
      "prediction_count": fallback_total,
      "successful_prediction_count": fallback_successful,
    })

  excluded_reason = func.coalesce(EtaPrediction.failure_reason, EtaPrediction.source)
  predictions_excluded_by_reason = dict(
    db.query(excluded_reason, func.count(EtaPrediction.prediction_id))
    .join(Trip, Trip.trip_id == EtaPrediction.trip_id)
    .filter(
      Trip.is_complete.is_(True),
      Trip.time_arrived.is_not(None),
      or_(EtaPrediction.failure_reason.is_not(None), EtaPrediction.source == "unavailable"),
    )
    .group_by(excluded_reason)
    .all()
  )
  predictions_used = int(
    db.query(func.count(EtaPrediction.prediction_id))
    .join(Trip, Trip.trip_id == EtaPrediction.trip_id)
    .filter(
      Trip.is_complete.is_(True),
      Trip.time_arrived.is_not(None),
      SUCCESSFUL_PREDICTION,
    )
    .scalar()
    or 0
  )

  evaluations = [
    {
      "run_id": item.run_id,
      "created_at": _as_utc(item.created_at),
      "algorithm": item.algorithm,
      "model_version_id": item.model_version_id,
      "checkpoint_label": item.checkpoint_label,
      "evaluation_type": item.evaluation_type,
      "status": item.status,
      "n_legs": item.n_legs,
      "n_snapshots": item.n_snapshots,
      "mae_min": _float_or_none(item.mae_min),
      "median_ae_min": _float_or_none(item.median_ae_min),
      "rmse_min": _float_or_none(item.rmse_min),
      "horizon": item.horizon,
      "excluded_rules": item.excluded_rules,
      "notes": item.notes,
    }
    for item in db.query(EtaEvaluationRun)
    .order_by(EtaEvaluationRun.created_at.desc(), EtaEvaluationRun.run_id.desc())
    .limit(50)
    .all()
  ]

  return EtaStudySummaryResponse(
    eligibility_basis=ELIGIBILITY_BASIS,
    legs=legs,
    versions=versions,
    evaluations=evaluations,
    counts={
      "total_completed_legs": total_completed_legs,
      "eligible_by_db_rules": eligible_by_db_rules,
      "test_flagged_legs": test_flagged_legs,
      "predictions_used": predictions_used,
      "predictions_excluded_by_reason": predictions_excluded_by_reason,
    },
  ).model_dump()
