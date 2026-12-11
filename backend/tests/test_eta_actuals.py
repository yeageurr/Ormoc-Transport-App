from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.services.eta_actuals import update_trip_prediction_actuals


class PredictionQuery:
  def __init__(self, rows):
    self.rows = rows

  def filter(self, *args):
    return self

  def all(self):
    return self.rows


class PredictionSession:
  def __init__(self, rows):
    self.rows = rows

  def query(self, model):
    return PredictionQuery(self.rows)


def test_actuals_set_signed_error_and_are_idempotent():
  actual = datetime(2026, 12, 10, 8, tzinfo=timezone.utc)
  row = SimpleNamespace(predicted_arrival_at=actual - timedelta(seconds=90), actual_arrival_at=None, error_seconds=None)
  db = PredictionSession([row])

  assert update_trip_prediction_actuals(db, 3, actual) == 1
  assert row.actual_arrival_at == actual
  assert row.error_seconds == 90
  assert update_trip_prediction_actuals(db, 3, actual) == 1
  assert row.error_seconds == 90


def test_actuals_leave_error_empty_when_prediction_has_no_arrival():
  actual = datetime(2026, 12, 10, 8, tzinfo=timezone.utc)
  row = SimpleNamespace(predicted_arrival_at=None, actual_arrival_at=None, error_seconds=42)

  update_trip_prediction_actuals(PredictionSession([row]), 3, actual)

  assert row.actual_arrival_at == actual
  assert row.error_seconds is None
