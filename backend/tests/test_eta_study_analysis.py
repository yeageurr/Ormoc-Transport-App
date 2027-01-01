from datetime import datetime, timedelta, timezone
import inspect
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pandas as pd
import pytest

AI_ML_SRC = Path(__file__).resolve().parents[2] / "ai_ml" / "src"
sys.path.insert(0, str(AI_ML_SRC))

import evaluate_eta_study as study  # noqa: E402
import train_model  # noqa: E402


def synthetic_rows(count: int = 12) -> pd.DataFrame:
  start = datetime(2026, 1, 1, tzinfo=timezone.utc)
  rows = []
  for i in range(count):
    rows.append({
      "trip_id": i + 1,
      "route_id": 2,
      "route_key": "2:Route A",
      "time_arrived": (start + timedelta(minutes=i * 30)).isoformat(),
      "recorded_at": (start + timedelta(minutes=i * 30 - 10)).isoformat(),
      "duration_minutes": 20 + i,
      "remaining_distance_km": 4.0,
      "route_distance_km": 10.0,
      "current_speed_kmh": 18.0,
      "route_average_speed_kmh": 12.0,
      "trip_elapsed_minutes": 10.0,
      "local_hour": 7,
      "day_of_week": 1,
      "is_returning": 0,
      "eta_remaining_minutes": float(10 + i),
      "remaining_route_fraction": 0.75 if i % 3 == 0 else 0.50 if i % 3 == 1 else 0.25,
    })
  return pd.DataFrame(rows)


def test_hgbr_parameters_are_shared_and_unchanged():
  expected = {
    "loss": "absolute_error",
    "learning_rate": 0.06,
    "max_iter": 250,
    "max_leaf_nodes": 15,
    "l2_regularization": 1.0,
    "random_state": 42,
  }
  assert train_model.HGBR_PARAMS == expected
  assert study.HGBR_PARAMS is train_model.HGBR_PARAMS
  assert "HistGradientBoostingRegressor(**HGBR_PARAMS)" in inspect.getsource(train_model.train)
  assert "make_estimators(with_ridge=with_ridge)" in inspect.getsource(study._fit_and_predict)
  assert "HistGradientBoostingRegressor(**HGBR_PARAMS)" in inspect.getsource(study.make_estimators)


def test_tukey_filter_is_per_route_and_leaves_small_routes_unfiltered():
  rows = synthetic_rows(10)
  rows.loc[5, "duration_minutes"] = 200
  rows.loc[6:9, "route_id"] = 3
  rows.loc[6:9, "route_key"] = "3:Route B"
  rows.loc[6:9, "duration_minutes"] = [1, 10, 10, 200]

  kept, details = study.tukey_duration_filter(rows)

  assert "6" not in kept  # outlier on the route with six legs
  assert {"7", "8", "9", "10"}.issubset(kept)  # four-leg route is not filtered
  assert details["2"]["filtered"] is True
  assert details["3"]["filtered"] is False
  assert details["3"]["removed_legs"] == 0


def test_below_training_floor_reports_baseline_only_without_fitting(monkeypatch):
  rows = synthetic_rows(10)
  monkeypatch.setattr(study, "_fit_and_predict", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not train")))

  metrics, _, _ = study.run_walk_forward(rows, checkpoint_size=5, training_floor=30)

  assert metrics
  assert {row["status"] for row in metrics if row["algorithm"] == "baseline"} == {"completed"}
  trained_rows = [row for row in metrics if row["algorithm"] in {"hgbr", "random_forest"}]
  assert trained_rows
  assert {row["status"] for row in trained_rows} == {"skipped"}
  assert all("baseline only" in row["notes"] for row in trained_rows)


def test_walk_forward_splits_by_trip_and_completion_time(monkeypatch):
  rows = synthetic_rows(20)
  observed = []

  def fake_fit(train_rows, test_rows, *, with_ridge):
    train_ids = set(train_rows.trip_id.astype(str))
    test_ids = set(test_rows.trip_id.astype(str))
    observed.append((train_ids, test_ids, max(train_rows.time_arrived), min(test_rows.time_arrived)))
    predictions = {
      "hgbr": test_rows.eta_remaining_minutes.astype(float),
      "random_forest": test_rows.eta_remaining_minutes.astype(float) + 1,
      "baseline": test_rows.eta_remaining_minutes.astype(float) + 2,
    }
    return study.common_prediction_rows(test_rows, predictions)[0], list(predictions)

  monkeypatch.setattr(study, "_fit_and_predict", fake_fit)
  study.run_walk_forward(rows, checkpoint_size=5, training_floor=5)

  assert observed
  for train_ids, test_ids, last_train_time, first_test_time in observed:
    assert train_ids.isdisjoint(test_ids)
    assert last_train_time < first_test_time


def test_failed_live_prediction_rows_are_filtered_and_comparison_uses_common_rows():
  valid = SimpleNamespace(failure_reason=None, source="trained_model", schema_version=1, error_seconds=5)
  failed = SimpleNamespace(failure_reason="off_route", source="unavailable", schema_version=1, error_seconds=None)
  unavailable = SimpleNamespace(failure_reason="error", source="unavailable", schema_version=1, error_seconds=None)

  accepted, dropped = study.filter_live_rows_by_quality([valid, failed, unavailable])
  rows = pd.DataFrame({"trip_id": [1, 2], "target": [1.0, 2.0]})
  common, common_drop = study.common_prediction_rows(rows, {
    "hgbr": [1.0, 2.0],
    "random_forest": [1.5, float("nan")],
    "baseline": [2.0, 2.5],
  })

  assert accepted == [valid]
  assert dropped == {"failure_reason:off_route": 1, "failure_reason:error": 1}
  assert common.trip_id.tolist() == [1]
  assert common_drop["non_finite_or_missing_prediction"] == 1


def test_horizons_select_nearest_remaining_route_fraction():
  rows = synthetic_rows(3)
  rows["trip_id"] = [1, 1, 1]
  rows["sample"] = ["start", "middle", "end"]
  rows["remaining_route_fraction"] = [0.75, 0.50, 0.25]

  assert study.select_horizon_rows(rows, "25")["sample"].tolist() == ["start"]
  assert study.select_horizon_rows(rows, "50")["sample"].tolist() == ["middle"]
  assert study.select_horizon_rows(rows, "75")["sample"].tolist() == ["end"]


def test_leg_level_aggregation_averages_within_each_leg_first():
  rows = pd.DataFrame({
    "trip_id": [1, 1, 2],
    "route_id": [2, 2, 2],
    "eta_remaining_minutes": [10.0, 10.0, 10.0],
    "prediction_hgbr": [10.0, 12.0, 20.0],
  })

  metrics, _ = study.calculate_metrics(rows, ["hgbr"])

  assert metrics["hgbr"]["mae_min"] == 5.5
  assert metrics["hgbr"]["rmse_min"] == (51.0 ** 0.5)
  assert metrics["hgbr"]["snapshot_mae_min"] == 4.0
  assert metrics["hgbr"]["per_leg_mae"] == {"1": 1.0, "2": 10.0}


def test_statistics_are_skipped_without_required_sample_sizes():
  results = study.statistical_summary([], [])

  assert results["trend"]["status"] == "not computed, sample too small"
  assert "p_value" not in results["trend"]
  assert all(item["status"] == "not computed, sample too small" for item in results["paired_wilcoxon"].values())
  assert all("p_value" not in item for item in results["paired_wilcoxon"].values())


def test_live_signed_errors_do_not_cancel_between_early_and_late_predictions():
  rows = pd.DataFrame({
    "trip_id": [1, 2],
    "route_id": [2, 2],
    "eta_remaining_minutes": [15.0, 5.0],  # predicted ETA 10 + signed errors +5/-5 minutes
    "prediction_hgbr": [10.0, 10.0],
  })

  metrics, _ = study.calculate_metrics(rows, ["hgbr"])

  assert metrics["hgbr"]["mae_min"] == 5.0
  assert metrics["hgbr"]["rmse_min"] == 5.0


def test_registered_training_membership_requires_exact_ids_cutoff_and_snapshots():
  rows = synthetic_rows(4)
  version = SimpleNamespace(
    metrics={"training_trip_ids": [1, 2]},
    n_training_trips=2,
    n_training_snapshots=2,
    data_cutoff=datetime(2026, 1, 1, 1, tzinfo=timezone.utc),
  )
  training, error = study._model_training_rows(version, rows)

  assert error is None
  assert set(training.trip_id.astype(str)) == {"1", "2"}
  assert len(training) == 2

  version.metrics = {"training_trip_ids": [1, 99]}
  training, error = study._model_training_rows(version, rows)
  assert training is None
  assert "unavailable" in error


class FakeQuery:
  def __init__(self, rows):
    self.rows = list(rows)

  def outerjoin(self, *args):
    return self

  def join(self, *args):
    return self

  def filter(self, *args):
    return self

  def distinct(self):
    return self

  def all(self):
    return self.rows


class FakeLiveDb:
  def __init__(self, predictions, version):
    self.predictions = predictions
    self.version = version

  def query(self, *entities):
    if len(entities) == 1 and entities[0] is study.EtaPrediction.trip_id:
      return FakeQuery([])
    if entities == (study.EtaPrediction, study.Trip):
      return FakeQuery(self.predictions)
    if entities == (study.EtaModelVersion,):
      return FakeQuery([self.version])
    raise AssertionError(f"Unexpected query entities: {entities}")


def make_live_fixture(*, training_ids=(1, 2)):
  rows = synthetic_rows(4)
  start = datetime(2026, 1, 1, tzinfo=timezone.utc)
  cutoff = start + timedelta(minutes=45)
  version = SimpleNamespace(
    version_id=41,
    algorithm="hgbr",
    metrics={"training_trip_ids": list(training_ids)} if training_ids is not None else {},
    n_training_trips=2,
    n_training_snapshots=2,
    data_cutoff=cutoff,
  )
  predictions = []
  trip_pairs = []
  for index, row in rows.iterrows():
    trip_id = int(row.trip_id)
    trip = SimpleNamespace(
      trip_id=trip_id,
      route_id=int(row.route_id),
      time_arrived=datetime.fromisoformat(row.time_arrived),
      trip_duration_minutes=float(row.duration_minutes),
    )
    features = study.build_features(row.to_dict()).iloc[0].to_dict()
    prediction = SimpleNamespace(
      prediction_id=index + 1,
      trip_id=trip_id,
      failure_reason=None,
      source="trained_model",
      schema_version=study.SCHEMA_VERSION,
      error_seconds=300 if trip_id == 3 else -300 if trip_id == 4 else 0,
      features=features,
      predicted_eta_minutes=10.0,
      model_version_id=41,
      predicted_at=datetime.fromisoformat(row.recorded_at),
    )
    predictions.append((prediction, trip))
    trip_pairs.append((prediction, trip))
  return rows, version, trip_pairs, start, cutoff


def install_stub_sklearn(monkeypatch, estimator_class):
  sklearn = ModuleType("sklearn")
  ensemble = ModuleType("sklearn.ensemble")
  linear_model = ModuleType("sklearn.linear_model")
  pipeline = ModuleType("sklearn.pipeline")
  preprocessing = ModuleType("sklearn.preprocessing")
  ensemble.RandomForestRegressor = estimator_class
  linear_model.Ridge = object
  pipeline.make_pipeline = lambda *args: None
  preprocessing.StandardScaler = object
  sklearn.ensemble = ensemble
  monkeypatch.setitem(sys.modules, "sklearn", sklearn)
  monkeypatch.setitem(sys.modules, "sklearn.ensemble", ensemble)
  monkeypatch.setitem(sys.modules, "sklearn.linear_model", linear_model)
  monkeypatch.setitem(sys.modules, "sklearn.pipeline", pipeline)
  monkeypatch.setitem(sys.modules, "sklearn.preprocessing", preprocessing)


def test_live_evaluation_trains_rf_on_registered_legs_and_scores_only_after_cutoff(monkeypatch):
  rows, version, predictions, study_start, cutoff = make_live_fixture()
  fit_trip_ids = []
  original_build_features = study.build_features

  def capture_training_rows(frame):
    fit_trip_ids.append(set(frame.trip_id.astype(int)))
    return original_build_features(frame)

  class StubRandomForest:
    def __init__(self, **kwargs):
      self.fit_x = None

    def fit(self, features, targets):
      self.fit_x = features
      return self

    def predict(self, features):
      return pd.Series([10.0] * len(features))

  monkeypatch.setattr(study, "build_features", capture_training_rows)
  install_stub_sklearn(monkeypatch, StubRandomForest)

  metrics, paired, dropped, _ = study.run_live_evaluation(
    FakeLiveDb(predictions, version),
    {"1", "2", "3", "4"},
    rows,
    study_start,
  )

  assert fit_trip_ids == [{1, 2}]
  assert dropped["completed_on_or_before_model_cutoff"] == 2
  all_leg_hgbr = next(
    row for row in metrics
    if row["algorithm"] == "hgbr" and row["horizon"] == "overall" and row["route_id"] == "all"
  )
  all_leg_rf = next(
    row for row in metrics
    if row["algorithm"] == "random_forest" and row["horizon"] == "overall" and row["route_id"] == "all"
  )
  assert all_leg_hgbr["n_legs"] == 2
  assert all_leg_rf["n_legs"] == 2
  assert all_leg_hgbr["mae_min"] == 5.0
  live_pairs = [row for row in paired if row.get("horizon") == "overall" and row.get("route_id") == "all"]
  assert {row["trip_id"] for row in live_pairs} == {"3", "4"}
  assert [row["hgbr_vs_baseline"][0] for row in live_pairs] == [5.0, 5.0]


def test_live_row_with_incomplete_features_is_counted_and_excluded_from_all_algorithms(monkeypatch):
  rows, version, predictions, study_start, _ = make_live_fixture()
  bad_row = synthetic_rows(5).iloc[-1]
  rows = pd.concat([rows, bad_row.to_frame().T], ignore_index=True)
  bad_trip = SimpleNamespace(
    trip_id=5,
    route_id=2,
    time_arrived=datetime.fromisoformat(bad_row.time_arrived),
    trip_duration_minutes=float(bad_row.duration_minutes),
  )
  bad_prediction = SimpleNamespace(
    prediction_id=5,
    trip_id=5,
    failure_reason=None,
    source="trained_model",
    schema_version=study.SCHEMA_VERSION,
    error_seconds=60,
    features={"remaining_route_fraction": 0.5},
    predicted_eta_minutes=10.0,
    model_version_id=41,
    predicted_at=datetime.fromisoformat(bad_row.recorded_at),
  )
  predictions.append((bad_prediction, bad_trip))

  class StubRandomForest:
    def __init__(self, **kwargs):
      pass

    def fit(self, features, targets):
      return self

    def predict(self, features):
      return pd.Series([10.0] * len(features))

  install_stub_sklearn(monkeypatch, StubRandomForest)

  metrics, paired, dropped, _ = study.run_live_evaluation(
    FakeLiveDb(predictions, version),
    {"1", "2", "3", "4", "5"},
    rows,
    study_start,
  )

  assert dropped["incomplete_features"] == 1
  overall_rows = [
    row for row in metrics
    if row["horizon"] == "overall" and row["route_id"] == "all"
    and row["algorithm"] in {"hgbr", "random_forest", "baseline"}
  ]
  assert {row["algorithm"] for row in overall_rows} == {"hgbr", "random_forest", "baseline"}
  assert {row["n_legs"] for row in overall_rows} == {2}
  assert {row["trip_id"] for row in paired if row.get("horizon") == "overall" and row.get("route_id") == "all"} == {"3", "4"}


def test_real_hgbr_and_random_forest_fit_on_synthetic_rows():
  pytest.importorskip("sklearn")
  rows = synthetic_rows(12)
  estimators = study.make_estimators()
  features = study.build_features(rows)
  target = rows[study.TARGET_COLUMN]

  assert set(estimators) == {"hgbr", "random_forest"}
  for estimator in estimators.values():
    estimator.fit(features, target)
    predictions = estimator.predict(features)
    assert len(predictions) == len(rows)
    assert all(pd.notna(value) for value in predictions)


def test_live_model_without_training_ids_skips_rf_and_marks_version_noncomparable(monkeypatch):
  rows, version, predictions, study_start, _ = make_live_fixture(training_ids=None)
  database = FakeLiveDb(predictions, version)

  metrics, _, dropped, _ = study.run_live_evaluation(
    database,
    {"1", "2", "3", "4"},
    rows,
    study_start,
  )

  assert dropped["version_41_rf_not_comparable"] == 2
  rf_rows = [row for row in metrics if row["algorithm"] == "random_forest"]
  assert rf_rows
  assert {row["status"] for row in rf_rows} == {"skipped"}


def test_report_markdown_lists_failed_prediction_drop_counts(tmp_path):
  path = tmp_path / "summary.md"
  one_leg = synthetic_rows(1)
  no_legs = one_leg.iloc[0:0].copy()
  study._write_markdown(
    path,
    started=datetime(2026, 1, 1, tzinfo=timezone.utc),
    trip_count=4,
    test_count=0,
    eligible_count=4,
    seed_legs=one_leg,
    live_legs=no_legs,
    manifest={"not_completed_count": 0, "per_rule_counts": {}, "eligible_legs_per_route": {}},
    current_summary={"not_completed_count": 0, "per_rule_counts": {}, "eligible_legs_per_route": {}},
    route_outliers={},
    metrics=[],
    stats={},
    dropped={"failure_reason:off_route": 3, "failure_reason:error": 2, "incomplete_features": 1},
  )

  report = path.read_text(encoding="utf-8")
  assert "| failure_reason:error | 2 |" in report
  assert "| failure_reason:off_route | 3 |" in report
  assert "| incomplete_features | 1 |" in report


def test_database_rows_are_rolled_back_unless_write_is_explicit():
  class FakeDb:
    def __init__(self):
      self.added = None
      self.committed = False
      self.rolled_back = False

    def add_all(self, rows):
      self.added = rows

    def commit(self):
      self.committed = True

    def rollback(self):
      self.rolled_back = True

  dry_db = FakeDb()
  assert study.persist_evaluation_rows(dry_db, [{"dummy": True}], write=False) == 1
  assert dry_db.added is None
  assert not dry_db.committed
  assert dry_db.rolled_back

  write_db = FakeDb()
  study.persist_evaluation_rows(write_db, [], write=True)
  assert write_db.added == []
  assert write_db.committed


def test_manifest_thresholds_filter_current_database_rows(monkeypatch):
  from ai_ml.src.leg_eligibility import summarize_legs

  database_leg = {
    "trip_id": 919,
    "route_key": "2: Route A",
    "is_complete": True,
    "time_arrived": "2026-01-01T08:30:00+00:00",
    "completion_reason": "driver",
    "is_test": False,
    "duration_minutes": 20,
    "gps_ping_count": 19,
    "matched_ping_count": 19,
  }

  class FakeQuery:
    def filter(self, *_args):
      return self

    def scalar(self):
      return 0

  class FakeDb:
    def query(self, *_args):
      return FakeQuery()

    def close(self):
      pass

  monkeypatch.setattr(study, "SessionLocal", FakeDb)

  def fake_collect_rows(thresholds):
    summary = summarize_legs([database_leg], thresholds)
    return summary["eligible_legs"], summary, {}

  monkeypatch.setattr(sys.modules["export_training_data"], "collect_rows", fake_collect_rows)

  strict = study._thresholds_from_manifest({"thresholds": {
    "min_minutes": 3, "max_minutes": 180, "min_pings": 50, "min_matched_pings": 10,
  }})
  strict_rows = study._database_counts_and_current_export(strict)[2]
  assert strict_rows == []
  _, strict_eligible_ids = study._combine_export_and_database_rows(
    pd.DataFrame([{"trip_id": 101}]), strict_rows,
  )
  assert "919" not in strict_eligible_ids

  permissive = study._thresholds_from_manifest({"thresholds": {
    "min_minutes": 3, "max_minutes": 180, "min_pings": 10, "min_matched_pings": 10,
  }})
  permissive_rows = study._database_counts_and_current_export(permissive)[2]
  assert [row["trip_id"] for row in permissive_rows] == [919]
  _, permissive_eligible_ids = study._combine_export_and_database_rows(
    pd.DataFrame([{"trip_id": 101}]), permissive_rows,
  )
  assert "919" in permissive_eligible_ids


@pytest.mark.parametrize("manifest", [
  {},
  {"thresholds": {"min_minutes": 3, "max_minutes": 180, "min_pings": 10}},
  {"thresholds": {"min_minutes": 3, "max_minutes": 2, "min_pings": 10, "min_matched_pings": 10}},
  {"thresholds": None},
])
def test_missing_or_invalid_manifest_thresholds_raise_clear_error(manifest):
  with pytest.raises(ValueError, match="manifest is missing or has invalid thresholds"):
    study._thresholds_from_manifest(manifest)


@pytest.mark.parametrize("manifest", [
  {},
  {"thresholds": {"min_minutes": 3, "max_minutes": 180, "min_pings": 10}},
  {"thresholds": {"min_minutes": 3, "max_minutes": 2, "min_pings": 10, "min_matched_pings": 10}},
])
def test_trainer_rejects_missing_or_invalid_manifest_thresholds(tmp_path, manifest):
  path = tmp_path / "manifest.json"
  path.write_text(json.dumps(manifest), encoding="utf-8")

  with pytest.raises(ValueError, match="manifest is missing or has invalid thresholds"):
    train_model._validate_manifest_thresholds(path)


def test_summary_eligibility_section_prints_export_thresholds(tmp_path):
  path = tmp_path / "summary.md"
  one_leg = synthetic_rows(1)
  study._write_markdown(
    path,
    started=datetime(2026, 1, 1, tzinfo=timezone.utc),
    trip_count=1,
    test_count=0,
    eligible_count=1,
    seed_legs=one_leg,
    live_legs=one_leg.iloc[0:0].copy(),
    manifest={
      "thresholds": {"min_minutes": 3, "max_minutes": 180, "min_pings": 50, "min_matched_pings": 10},
      "not_completed_count": 0,
      "per_rule_counts": {},
      "eligible_legs_per_route": {},
    },
    current_summary={"not_completed_count": 0, "per_rule_counts": {}, "eligible_legs_per_route": {}},
    route_outliers={},
    metrics=[],
    stats={},
    dropped={},
  )

  report = path.read_text(encoding="utf-8")
  assert '"min_pings": 50' in report
