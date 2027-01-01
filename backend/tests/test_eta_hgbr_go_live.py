import logging
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

from app.services import eta_prediction
from app.services.eta_features import MODEL_FEATURE_COLUMNS, SCHEMA_VERSION

AI_ML_SRC = Path(__file__).resolve().parents[2] / "ai_ml" / "src"
sys.path.insert(0, str(AI_ML_SRC))
import set_active_eta_model as activation  # noqa: E402


@pytest.fixture(autouse=True)
def reset_model_cache_and_failure_logs():
  eta_prediction._MODEL_CACHE_KEY = None
  eta_prediction._MODEL_CACHE = None
  eta_prediction._MODEL_FAILURE_LOGGED.clear()
  yield
  eta_prediction._MODEL_CACHE_KEY = None
  eta_prediction._MODEL_CACHE = None
  eta_prediction._MODEL_FAILURE_LOGGED.clear()


def sample():
  return {
    "remaining_distance_km": 4.0,
    "route_distance_km": 10.0,
    "current_speed_kmh": 18.0,
    "route_average_speed_kmh": 12.0,
    "trip_elapsed_minutes": 20.0,
    "local_hour": 7,
    "day_of_week": 1,
    "is_returning": 0,
  }


def install_fake_loader(monkeypatch, load):
  joblib = ModuleType("joblib")
  joblib.load = load
  monkeypatch.setitem(sys.modules, "sklearn", ModuleType("sklearn"))
  monkeypatch.setitem(sys.modules, "joblib", joblib)


def valid_bundle(estimator):
  return {
    "schema_version": SCHEMA_VERSION,
    "feature_columns": list(MODEL_FEATURE_COLUMNS),
    "estimator": estimator,
  }


@pytest.mark.parametrize("prediction", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_model_predictions_use_baseline(monkeypatch, tmp_path, prediction):
  class Estimator:
    def predict(self, frame):
      return [prediction]

  artifact = tmp_path / "model.joblib"
  artifact.touch()
  install_fake_loader(monkeypatch, lambda path: valid_bundle(Estimator()))

  result = eta_prediction.predict_eta(sample(), artifact, model_version_id=21)

  assert result.eta_minutes == eta_prediction.baseline_eta_minutes(sample())
  assert result.source == "distance_speed_fallback"
  assert result.model_version_id is None


def test_model_prediction_exception_uses_baseline_and_logs_once_per_version(monkeypatch, tmp_path, caplog):
  class Estimator:
    def predict(self, frame):
      raise RuntimeError("do not include details in once-only log")

  artifact = tmp_path / "model.joblib"
  artifact.touch()
  install_fake_loader(monkeypatch, lambda path: valid_bundle(Estimator()))

  with caplog.at_level(logging.WARNING, logger=eta_prediction.__name__):
    results = [eta_prediction.predict_eta(sample(), artifact, model_version_id=22) for _ in range(3)]

  assert all(result.source == "distance_speed_fallback" for result in results)
  assert all(result.model_version_id is None for result in results)
  failures = [record for record in caplog.records if "ETA inference failed" in record.message]
  assert len(failures) == 1
  assert "RuntimeError" in failures[0].message
  assert "do not include details" not in failures[0].message


def test_frame_construction_exception_uses_baseline(monkeypatch, tmp_path):
  class Estimator:
    def predict(self, frame):
      raise AssertionError("frame should fail first")

  class BrokenPandas:
    @staticmethod
    def DataFrame(*args, **kwargs):
      raise RuntimeError("frame failed")

  artifact = tmp_path / "model.joblib"
  artifact.touch()
  install_fake_loader(monkeypatch, lambda path: valid_bundle(Estimator()))
  eta_prediction._MODEL_CACHE_KEY = None
  eta_prediction._MODEL_CACHE = (Estimator(), BrokenPandas)
  eta_prediction._MODEL_CACHE_KEY = (23, str(artifact))

  result = eta_prediction.predict_eta(sample(), artifact, model_version_id=23)

  assert result.source == "distance_speed_fallback"
  assert result.eta_minutes == eta_prediction.baseline_eta_minutes(sample())
  assert result.model_version_id is None


def test_no_usable_baseline_returns_unavailable_after_model_error(monkeypatch, tmp_path):
  class Estimator:
    def predict(self, frame):
      raise RuntimeError("bad estimator")

  artifact = tmp_path / "model.joblib"
  artifact.touch()
  install_fake_loader(monkeypatch, lambda path: valid_bundle(Estimator()))
  unusable = {**sample(), "current_speed_kmh": 0.0, "route_average_speed_kmh": 0.0}

  result = eta_prediction.predict_eta(unusable, artifact, model_version_id=24)

  assert result.eta_minutes is None
  assert result.source == "unavailable"
  assert result.model_version_id is None


@pytest.mark.parametrize("failure", [ImportError("dependency"), OSError("corrupt"), KeyError("estimator"), AttributeError("bundle"), ValueError("schema"), RuntimeError("load")])
def test_load_failures_fallback_on_first_and_later_calls_and_log_once(monkeypatch, tmp_path, caplog, failure):
  artifact = tmp_path / "bad-model.joblib"
  artifact.touch()
  calls = []

  def fail_load(path):
    calls.append(path)
    raise failure

  install_fake_loader(monkeypatch, fail_load)
  with caplog.at_level(logging.WARNING, logger=eta_prediction.__name__):
    results = [eta_prediction.predict_eta(sample(), artifact, model_version_id=31) for _ in range(3)]

  assert [result.source for result in results] == ["distance_speed_fallback"] * 3
  assert all(result.model_version_id is None for result in results)
  assert len(calls) == 1
  load_logs = [record for record in caplog.records if "Could not load ETA model version" in record.message]
  assert len(load_logs) == 1
  assert type(failure).__name__ in load_logs[0].message


def test_missing_model_file_warns_once_with_only_version_and_file_name(tmp_path, caplog):
  artifact = tmp_path / "private" / "missing-model.joblib"
  with caplog.at_level(logging.WARNING, logger=eta_prediction.__name__):
    first = eta_prediction.predict_eta(sample(), artifact, model_version_id=32)
    second = eta_prediction.predict_eta(sample(), artifact, model_version_id=32)

  assert first.source == second.source == "distance_speed_fallback"
  warnings = [record for record in caplog.records if "is missing file" in record.message]
  assert len(warnings) == 1
  assert "32" in warnings[0].message
  assert "missing-model.joblib" in warnings[0].message
  assert str(tmp_path) not in warnings[0].message


@pytest.mark.parametrize("bundle", [
  {"schema_version": SCHEMA_VERSION + 1, "feature_columns": list(MODEL_FEATURE_COLUMNS), "estimator": object()},
  {"schema_version": SCHEMA_VERSION, "feature_columns": [*MODEL_FEATURE_COLUMNS, "extra"], "estimator": object()},
  {"schema_version": SCHEMA_VERSION, "feature_columns": list(MODEL_FEATURE_COLUMNS)},
])
def test_schema_feature_and_missing_estimator_validation_failures_are_cached(monkeypatch, tmp_path, bundle):
  artifact = tmp_path / "invalid-bundle.joblib"
  artifact.touch()
  calls = []
  install_fake_loader(monkeypatch, lambda path: calls.append(path) or bundle)

  results = [eta_prediction.predict_eta(sample(), artifact, model_version_id=35) for _ in range(2)]

  assert all(result.source == "distance_speed_fallback" for result in results)
  assert all(result.model_version_id is None for result in results)
  assert len(calls) == 1


def test_concurrent_request_during_loading_falls_back_then_later_uses_loaded_model(monkeypatch, tmp_path):
  artifact = tmp_path / "model.joblib"
  artifact.touch()
  concurrent_results = []
  load_calls = []

  class Estimator:
    def predict(self, frame):
      return [8.5]

  def load(path):
    load_calls.append(path)
    concurrent_results.append(eta_prediction.predict_eta(sample(), artifact, model_version_id=33))
    return valid_bundle(Estimator())

  install_fake_loader(monkeypatch, load)

  first = eta_prediction.predict_eta(sample(), artifact, model_version_id=33)
  later = eta_prediction.predict_eta(sample(), artifact, model_version_id=33)

  assert concurrent_results[0].source == "distance_speed_fallback"
  assert concurrent_results[0].model_version_id is None
  assert first.source == later.source == "trained_model"
  assert first.model_version_id == later.model_version_id == 33
  assert len(load_calls) == 1


def test_healthy_model_returns_trained_source_and_version(monkeypatch, tmp_path):
  class Estimator:
    def predict(self, frame):
      return [8.5]

  artifact = tmp_path / "healthy.joblib"
  artifact.touch()
  install_fake_loader(monkeypatch, lambda path: valid_bundle(Estimator()))

  result = eta_prediction.predict_eta(sample(), artifact, model_version_id=34)

  assert result.eta_minutes == 8.5
  assert result.source == "trained_model"
  assert result.model_version_id == 34


class ActivationQuery:
  def __init__(self, rows=(), selected=None):
    self.rows = list(rows)
    self.selected = selected

  def filter(self, *args):
    return self

  def order_by(self, *args):
    return self

  def all(self):
    return self.rows

  def first(self):
    return self.selected


def test_deactivate_dry_run_leaves_all_active_versions_unchanged():
  active = [SimpleNamespace(version_id=7, is_active=True), SimpleNamespace(version_id=3, is_active=True)]
  calls = {"commits": 0, "rollbacks": 0}
  session = SimpleNamespace(
    query=lambda model: ActivationQuery(active),
    commit=lambda: calls.__setitem__("commits", calls["commits"] + 1),
    rollback=lambda: calls.__setitem__("rollbacks", calls["rollbacks"] + 1),
  )

  result = activation.set_active_eta_model(session, deactivate=True)

  assert [row.is_active for row in active] == [True, True]
  assert calls == {"commits": 0, "rollbacks": 1}
  assert result["deactivated_version_ids"] == [7, 3]
  assert result["write"] is False


def test_deactivate_write_turns_off_every_active_version():
  active = [SimpleNamespace(version_id=7, is_active=True), SimpleNamespace(version_id=3, is_active=True)]
  calls = []
  session = SimpleNamespace(
    query=lambda model: ActivationQuery(active),
    commit=lambda: calls.append("commit"),
    rollback=lambda: calls.append("rollback"),
  )

  result = activation.set_active_eta_model(session, deactivate=True, write=True)

  assert [row.is_active for row in active] == [False, False]
  assert calls == ["commit"]
  assert result["write"] is True


def test_deactivate_when_nothing_is_active_succeeds():
  calls = []
  session = SimpleNamespace(
    query=lambda model: ActivationQuery([]),
    commit=lambda: calls.append("commit"),
    rollback=lambda: calls.append("rollback"),
  )

  result = activation.set_active_eta_model(session, deactivate=True, write=True)

  assert result["deactivated_version_ids"] == []
  assert result["message"] == "No ETA model version was active"
  assert calls == ["commit"]


def test_deactivate_does_not_check_for_artifact_file(monkeypatch):
  active = SimpleNamespace(version_id=9, is_active=True)
  session = SimpleNamespace(
    query=lambda model: ActivationQuery([active]),
    commit=lambda: None,
    rollback=lambda: None,
  )
  monkeypatch.setattr(activation, "resolve_model_path", lambda path: (_ for _ in ()).throw(AssertionError("deactivate must not inspect the artifact")))

  result = activation.set_active_eta_model(session, deactivate=True, write=True)

  assert result["deactivated_version_ids"] == [9]
  assert active.is_active is False


@pytest.mark.parametrize("arguments", [[], ["--deactivate", "4"], ["--write"]])
def test_activation_cli_rejects_neither_or_both_selection_arguments(monkeypatch, arguments):
  monkeypatch.setattr(sys, "argv", ["set_active_eta_model.py", *arguments])
  monkeypatch.setattr(activation, "SessionLocal", lambda: (_ for _ in ()).throw(AssertionError("must reject before DB session")))

  with pytest.raises(SystemExit) as error:
    activation.main()

  assert error.value.code == 2
