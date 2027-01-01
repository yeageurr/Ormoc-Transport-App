from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from types import SimpleNamespace

import pandas as pd
import pytest

AI_ML_SRC = Path(__file__).resolve().parents[2] / "ai_ml" / "src"
sys.path.insert(0, str(AI_ML_SRC))

import analyze_hgbr_errors as analysis  # noqa: E402
import evaluate_eta_study as study  # noqa: E402


def synthetic_eta_rows(trips: int, snapshots: int = 2) -> pd.DataFrame:
  start = datetime(2020, 1, 1, tzinfo=timezone.utc)
  records = []
  for trip_index in range(trips):
    for snapshot_index in range(snapshots):
      recorded = start + timedelta(days=trip_index, minutes=snapshot_index * 5)
      progress = min(0.9, 0.1 + snapshot_index * 0.2 + (trip_index % 3) * 0.01)
      records.append({
        "trip_id": str(trip_index + 1),
        "route_id": trip_index % 4 + 1,
        "route_key": f"{trip_index % 4 + 1}:Route",
        "time_arrived": (start + timedelta(days=trip_index, minutes=30)).isoformat(),
        "recorded_at": recorded.isoformat(),
        "duration_minutes": 30.0,
        "remaining_distance_km": 9.0 * (1 - progress),
        "route_distance_km": 9.0,
        "current_speed_kmh": 12.0 + (trip_index % 8),
        "route_average_speed_kmh": 15.0,
        "trip_elapsed_minutes": 5.0 + snapshot_index * 5,
        "local_hour": trip_index % 24,
        "day_of_week": trip_index % 7,
        "is_returning": trip_index % 2,
        "eta_remaining_minutes": 15.0 + snapshot_index * 2,
        "remaining_route_fraction": 1 - progress,
      })
  return pd.DataFrame(records)


def synthetic_analysis_rows(*, trips: int, snapshots: int = 3, planted: bool) -> pd.DataFrame:
  import numpy as np

  rng = np.random.default_rng(8 if planted else 42)
  rows = []
  for trip_index in range(trips):
    route_id = trip_index % 4
    for snapshot_index in range(snapshots):
      progress = (snapshot_index + (trip_index % 5) * 0.1) / (snapshots + 0.5)
      error = 2 + 12 * progress + route_id * 1.8 + rng.normal(0, 0.15) if planted else rng.uniform(0, 25)
      rows.append({
        "trip_id": f"trip-{trip_index}",
        "actual": 30.0 + error,
        "prediction": 30.0,
        "algorithm": "hgbr",
        "route_id": route_id,
        "evaluation_type": "backtest",
        "scenario": "all_eligible",
        "progress": progress,
        "remaining_distance_km": 8 * (1 - progress),
        "current_speed_kmh": float(rng.integers(8, 35)),
        "trip_elapsed_minutes": float(snapshot_index * 4 + trip_index % 9),
        "local_hour": trip_index % 24,
        "day_of_week": trip_index % 7,
        "is_returning": trip_index % 2,
        "training_legs": 30 + snapshot_index * 5,
        "recorded_at": (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=trip_index, minutes=snapshot_index)).isoformat(),
        "absolute_error_min": error,
      })
  return pd.DataFrame(rows)


def test_prediction_csv_keeps_old_columns_and_appends_analysis_fields():
  row = synthetic_eta_rows(1, 2).iloc[0].to_dict()
  row.update({
    "actual": 14.0,
    "prediction": 12.0,
    "algorithm": "hgbr",
    "evaluation_type": "backtest",
    "scenario": "all_eligible",
    "checkpoint_label": "seed-wf-001",
    "training_legs": 30,
  })
  second = {**row, "recorded_at": (datetime.fromisoformat(row["recorded_at"]) + timedelta(minutes=5)).isoformat()}

  exported = study._prepare_prediction_csv_rows([row, second])

  assert tuple(exported[0]) == study.PREDICTION_CSV_COLUMNS
  assert study.PREDICTION_CSV_COLUMNS[:7] == (
    "trip_id", "actual", "prediction", "algorithm", "route_id", "evaluation_type", "scenario",
  )
  assert exported[0]["snapshot_index"] == 1
  assert exported[1]["snapshot_index"] == 2
  assert exported[0]["progress"] == pytest.approx(1 - row["remaining_route_fraction"])
  assert exported[0]["checkpoint_label"] == "seed-wf-001"
  assert exported[0]["training_legs"] == 30
  assert "latitude" not in exported[0] and "longitude" not in exported[0]


def test_fixed_growth_splits_share_holdout_and_keep_it_out_of_training():
  rows = synthetic_eta_rows(50)

  splits, message = study.fixed_holdout_growth_splits(rows)

  assert message is None
  assert [size for size, _, _ in splits] == [30, 35, 40]
  fixed_holdout = splits[0][2]
  assert len(fixed_holdout) == 10
  for _, training_ids, holdout_ids in splits:
    assert holdout_ids == fixed_holdout
    assert set(training_ids).isdisjoint(holdout_ids)
  assert fixed_holdout == [str(value) for value in range(41, 51)]


def test_growth_skips_when_fewer_than_thirty_legs_precede_holdout():
  splits, message = study.fixed_holdout_growth_splits(synthetic_eta_rows(36))

  assert splits == []
  assert "30 are required" in message


def test_fixed_holdout_growth_predictions_reuse_one_holdout_for_each_size():
  pytest.importorskip("sklearn")
  rows = synthetic_eta_rows(50, snapshots=2)

  metrics, predictions, message = study.run_fixed_holdout_growth(rows)

  assert message is None
  assert [row["training_legs"] for row in metrics] == [30, 35, 40]
  assert {row["trip_id"] for row in predictions if row["training_legs"] == 30} == {
    row["trip_id"] for row in predictions if row["training_legs"] == 40
  }
  assert all(row["algorithm"] == "hgbr" and row["scenario"] == "all_eligible" for row in predictions)
  assert all(row["evaluation_type"] == "backtest" for row in predictions)
  assert {row["snapshot_index"] for row in predictions} == {1, 2}


def test_growth_metrics_do_not_enter_existing_database_insert_payload(monkeypatch, tmp_path):
  source_rows = synthetic_eta_rows(8, snapshots=1)
  metric_rows = [{
    "scenario": "all_eligible", "route_id": "all", "checkpoint_label": "seed-wf-001",
    "algorithm": "hgbr", "evaluation_type": "backtest", "status": "completed",
    "horizon": "overall", "n_legs": 8, "n_snapshots": 8, "mae_min": 2.0,
    "median_ae_min": 2.0, "rmse_min": 2.0, "training_legs": 30,
  }]
  inserted_payloads = []

  class FakeDb:
    def rollback(self):
      pass

    def close(self):
      pass

  fake_db = FakeDb()
  monkeypatch.setattr(study, "SessionLocal", lambda: fake_db)
  monkeypatch.setattr(study, "_database_counts_and_current_export", lambda _thresholds: (8, 0, [], {"eligible_leg_count": 8}, {}))
  monkeypatch.setattr(study, "_load_seed_rows", lambda *_: (source_rows, {"thresholds": {
    "min_minutes": 3, "max_minutes": 180, "min_pings": 10, "min_matched_pings": 10,
  }}))
  monkeypatch.setattr(study, "print_manifest_summary", lambda *args, **kwargs: None)
  monkeypatch.setattr(study, "_combine_export_and_database_rows", lambda *_: (source_rows.copy(), set(source_rows.trip_id)))
  monkeypatch.setattr(study, "_run_walk_forward_scenarios", lambda *args, **kwargs: (metric_rows, [], [], {}))
  monkeypatch.setattr(study, "run_fixed_holdout_growth", lambda *_: ([{"training_legs": 30, "n_legs": 2, "leg_mae_min": 1.0, "median_ae_min": 1.0, "rmse_min": 1.0}], [], None))
  monkeypatch.setattr(study, "run_live_evaluation", lambda *args, **kwargs: ([], [], {}, []))
  monkeypatch.setattr(study, "_write_charts", lambda *args, **kwargs: None)
  monkeypatch.setattr(study, "_write_markdown", lambda *args, **kwargs: None)
  monkeypatch.setattr(study, "persist_evaluation_rows", lambda db, rows, *, write: inserted_payloads.extend(rows) or len(rows))

  study.evaluate(
    data_path=tmp_path / "unused.csv",
    manifest_path=tmp_path / "unused.manifest.json",
    study_window_start=datetime(2021, 1, 1, tzinfo=timezone.utc),
    write=True,
    reports_dir=tmp_path / "reports",
  )

  assert len(inserted_payloads) == 1
  assert inserted_payloads[0]["checkpoint_label"] == "seed-wf-001"
  assert list((tmp_path / "reports").glob("eta-study-*/growth_metrics.csv"))


def test_analyzer_filters_evaluation_type_and_excludes_forbidden_model_inputs():
  rows = synthetic_analysis_rows(trips=6, planted=True)
  live_row = rows.iloc[0].copy()
  live_row["evaluation_type"] = "live"
  rows = pd.concat([rows, live_row.to_frame().T], ignore_index=True)
  selected = analysis.filter_hgbr_rows(rows, evaluation_type="backtest")
  x = analysis.model_input_frame(selected)

  assert set(selected["evaluation_type"]) == {"backtest"}
  assert len(selected) == 18
  assert tuple(x.columns) == analysis.CONDITION_FEATURES
  assert not {"actual", "absolute_error_min", "trip_id", "recorded_at", "time_arrived"}.intersection(x.columns)
  growth_x = analysis.model_input_frame(selected.assign(training_legs=30), include_training_legs=True)
  assert "training_legs" in growth_x and "actual" not in growth_x


def test_grouped_folds_never_put_a_trip_in_both_sets():
  pytest.importorskip("sklearn")
  rows = synthetic_analysis_rows(trips=10, snapshots=2, planted=True)

  for train_indices, test_indices in analysis.grouped_fold_indices(rows.trip_id):
    train_ids = set(rows.iloc[train_indices].trip_id)
    test_ids = set(rows.iloc[test_indices].trip_id)
    assert train_ids.isdisjoint(test_ids)


def test_planted_error_pattern_beats_dummy_and_random_errors_are_unreliable():
  pytest.importorskip("sklearn")
  planted = analysis.filter_hgbr_rows(synthetic_analysis_rows(trips=100, planted=True), evaluation_type="backtest")
  random = analysis.filter_hgbr_rows(synthetic_analysis_rows(trips=140, planted=False), evaluation_type="backtest")

  planted_result = analysis.cross_validated_error_analysis(planted)
  random_result = analysis.cross_validated_error_analysis(random)

  assert planted_result["summary"]["reliable_pattern_found"] is True
  assert planted_result["summary"]["better_folds"] >= 4
  assert planted_result["importance"].shape[0] > 0
  assert random_result["message"] == "no reliable pattern found"
  assert random_result["summary"]["reliable_pattern_found"] is False
  assert random_result["importance"].empty


def test_report_score_lines_include_pooled_scores_and_fold_wins_for_both_sections():
  report_result = {
    "summary": {
      "random_forest_pooled_rmse_min": 3.1,
      "dummy_pooled_rmse_min": 4.2,
      "random_forest_pooled_mae_min": 2.3,
      "dummy_pooled_mae_min": 3.4,
      "better_folds": 4,
      "folds": [{"fold": fold} for fold in range(1, 6)],
    },
  }

  lines = analysis.pooled_score_report_lines(report_result)

  assert "RF `3.1` min; dummy `4.2` min" in lines[0]
  assert "RF `2.3` min; dummy `3.4` min" in lines[1]
  assert "Random Forest won `4` of `5` folds" in lines[2]


def test_unreliable_growth_warning_is_used_for_report_and_chart_legend():
  warning = "Random Forest estimates are not reliable and must not be interpreted."

  assert analysis.growth_rf_reliability_note(False) == warning
  assert analysis.growth_rf_reliability_note(True) is None
  assert warning in analysis.growth_rf_chart_label(False)
  assert warning not in analysis.growth_rf_chart_label(True)


def test_growth_direction_reports_measured_mae_even_without_rf_reliability():
  pytest.importorskip("scipy")
  records = []
  for trip_index in range(10):
    for training_legs, error in ((30, 10.0), (35, 8.0), (40, 6.0)):
      records.append({"trip_id": str(trip_index), "training_legs": training_legs, "absolute_error_min": error})

  result = analysis.growth_direction_summary(pd.DataFrame(records))

  assert result["direction"] == "error fell"
  assert result["theil_sen_slope_min_per_training_leg"] == pytest.approx(-0.4)
  assert result["trips_improved"] == 10
  assert result["trips_worsened"] == 0
  assert result["paired_trips"] == 10


def test_growth_direction_calls_non_significant_wilcoxon_no_clear_change():
  pytest.importorskip("scipy")
  records = [
    {"trip_id": str(trip_index), "training_legs": training_legs, "absolute_error_min": 5.0}
    for trip_index in range(10)
    for training_legs in (30, 35, 40)
  ]

  result = analysis.growth_direction_summary(pd.DataFrame(records))

  assert result["wilcoxon_p_value"] >= 0.05
  assert result["direction"] == "no clear change"


def test_chart_writer_emits_png_files_when_matplotlib_is_available(tmp_path):
  pytest.importorskip("matplotlib")
  route_progress = pd.DataFrame({
    "route_id": [1, 1], "progress_bin": ["(0.0, 0.1]", "(0.1, 0.2]"],
    "trip_weighted_mae_min": [2.0, 3.0], "n_trips": [4, 4],
  })
  growth = pd.DataFrame({
    "training_legs": [30, 35], "measured_leg_mae_min": [5.0, 4.0], "rf_estimated_error_min": [4.5, 3.8],
  })

  message = analysis.write_analysis_charts(
    tmp_path, route_progress, growth, pd.DataFrame(), pd.DataFrame(), growth_rf_reliable=False,
  )

  assert message is None
  assert (tmp_path / "hgbr_growth_measured_vs_rf.png").is_file()
  assert (tmp_path / "hgbr_error_by_route_progress.png").is_file()
