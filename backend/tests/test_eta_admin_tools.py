from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from types import SimpleNamespace

AI_ML_SRC = Path(__file__).resolve().parents[2] / "ai_ml" / "src"
sys.path.insert(0, str(AI_ML_SRC))

from backfill_eta_actuals import backfill_eta_actuals  # noqa: E402
from set_active_eta_model import set_active_eta_model  # noqa: E402


class Query:
  def __init__(self, rows=(), first=None):
    self.rows = list(rows)
    self.first_row = first

  def filter(self, *args):
    return self

  def order_by(self, *args):
    return self

  def all(self):
    return self.rows

  def first(self):
    return self.first_row


class BackfillSession:
  def __init__(self, trips, predictions):
    self.trips = trips
    self.predictions = predictions
    self.committed = False
    self.rolled_back = False

  def query(self, model):
    if model.__name__ == "Trip":
      return Query(self.trips)
    return Query(self.predictions)

  def commit(self):
    self.committed = True

  def rollback(self):
    self.rolled_back = True


def test_backfill_dry_run_does_not_mutate_or_commit():
  actual = datetime(2026, 12, 10, tzinfo=timezone.utc)
  predicted = actual - timedelta(seconds=30)
  trip = SimpleNamespace(trip_id=7, time_arrived=actual)
  row = SimpleNamespace(trip_id=7, predicted_arrival_at=predicted, actual_arrival_at=None, error_seconds=None)
  session = BackfillSession([trip], [row])

  result = backfill_eta_actuals(session)

  assert result["prediction_rows_needing_update"] == 1
  assert row.actual_arrival_at is None
  assert row.error_seconds is None
  assert not session.committed
  assert session.rolled_back


def test_backfill_write_updates_outcome_and_commits():
  actual = datetime(2026, 12, 10, tzinfo=timezone.utc)
  row = SimpleNamespace(trip_id=7, predicted_arrival_at=actual + timedelta(seconds=5), actual_arrival_at=None, error_seconds=None)
  session = BackfillSession([SimpleNamespace(trip_id=7, time_arrived=actual)], [row])

  backfill_eta_actuals(session, write=True)

  assert row.actual_arrival_at == actual
  assert row.error_seconds == -5
  assert session.committed
  assert not session.rolled_back


def test_set_active_model_dry_run_never_changes_active_state(tmp_path, monkeypatch):
  import set_active_eta_model as activation

  artifact = tmp_path / "model.joblib"
  artifact.write_bytes(b"stub")
  selected = SimpleNamespace(version_id=2, algorithm="hgbr", artifact_path=str(artifact), is_active=False)
  current = SimpleNamespace(version_id=1, is_active=True)
  session = SimpleNamespace(
    query=lambda model: Query([current], selected) if model.__name__ == "EtaModelVersion" else Query(),
    commit=lambda: (_ for _ in ()).throw(AssertionError("dry-run committed")),
    rollback=lambda: None,
  )
  monkeypatch.setattr(activation, "resolve_model_path", lambda path: Path(path))

  result = set_active_eta_model(session, 2)

  assert result["write"] is False
  assert result["previous_active_version_ids"] == [1]
  assert current.is_active is True
  assert selected.is_active is False


def test_set_active_model_write_changes_registry(tmp_path, monkeypatch):
  import set_active_eta_model as activation

  artifact = tmp_path / "model.joblib"
  artifact.write_bytes(b"stub")
  selected = SimpleNamespace(version_id=2, algorithm="hgbr", artifact_path=str(artifact), is_active=False)
  current = SimpleNamespace(version_id=1, is_active=True)
  session = SimpleNamespace(
    query=lambda model: Query([current], selected) if model.__name__ == "EtaModelVersion" else Query(),
    commit=lambda: None,
    rollback=lambda: None,
  )
  monkeypatch.setattr(activation, "resolve_model_path", lambda path: Path(path))

  set_active_eta_model(session, 2, write=True)

  assert current.is_active is False
  assert selected.is_active is True
