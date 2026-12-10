"""Apply completed-trip outcomes to every ETA snapshot for later analysis."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models.eta_prediction import EtaPrediction


def update_trip_prediction_actuals(
  db: Session,
  trip_id: int,
  actual_arrival_at: datetime,
) -> int:
  """Idempotently set arrival and signed prediction error for one trip."""
  rows = db.query(EtaPrediction).filter(EtaPrediction.trip_id == trip_id).all()
  for row in rows:
    row.actual_arrival_at = actual_arrival_at
    row.error_seconds = (
      (actual_arrival_at - row.predicted_arrival_at).total_seconds()
      if row.predicted_arrival_at is not None else None
    )
  return len(rows)
