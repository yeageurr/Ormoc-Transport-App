"""Backfill completed-trip outcomes into ETA prediction history."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
  sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models.eta_prediction import EtaPrediction  # noqa: E402
from app.models.trip import Trip  # noqa: E402


def backfill_eta_actuals(db, *, write: bool = False) -> dict[str, int]:
  """Set actual arrival/error for completed trips; repeatable without deletion."""
  trips = (
    db.query(Trip)
    .filter(Trip.is_complete.is_(True), Trip.time_arrived.is_not(None))
    .order_by(Trip.trip_id.asc())
    .all()
  )
  updated_rows = 0
  changed_rows = 0
  for trip in trips:
    predictions = db.query(EtaPrediction).filter(EtaPrediction.trip_id == trip.trip_id).all()
    for prediction in predictions:
      actual_error = (
        (trip.time_arrived - prediction.predicted_arrival_at).total_seconds()
        if prediction.predicted_arrival_at is not None else None
      )
      changed = (
        prediction.actual_arrival_at != trip.time_arrived
        or prediction.error_seconds != actual_error
      )
      if changed:
        changed_rows += 1
      updated_rows += 1
      if write:
        prediction.actual_arrival_at = trip.time_arrived
        prediction.error_seconds = actual_error
  if write:
    db.commit()
  else:
    db.rollback()
  return {
    "completed_trips": len(trips),
    "prediction_rows_checked": updated_rows,
    "prediction_rows_needing_update": changed_rows,
  }


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  action = parser.add_mutually_exclusive_group()
  action.add_argument("--dry-run", action="store_true", help="Preview updates (the default).")
  action.add_argument("--write", action="store_true", help="Write the backfill changes.")
  args = parser.parse_args()
  db = SessionLocal()
  try:
    result = backfill_eta_actuals(db, write=args.write)
    mode = "WRITE" if args.write else "DRY RUN"
    print(f"Mode: {mode}")
    print(f"Completed trips checked: {result['completed_trips']}")
    print(f"ETA prediction rows checked: {result['prediction_rows_checked']}")
    print(f"ETA prediction rows needing update: {result['prediction_rows_needing_update']}")
  finally:
    db.close()


if __name__ == "__main__":
  main()
