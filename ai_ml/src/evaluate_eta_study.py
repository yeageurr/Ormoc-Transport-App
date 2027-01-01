"""Run read-only ETA walk-forward and live evaluation; --write stores run summaries."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

AI_ML_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = AI_ML_ROOT.parent
BACKEND_ROOT = REPOSITORY_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
  sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models.eta_evaluation_run import EtaEvaluationRun  # noqa: E402
from app.models.eta_model_version import EtaModelVersion  # noqa: E402
from app.models.eta_prediction import EtaPrediction  # noqa: E402
from app.models.trip import Trip  # noqa: E402
from app.services.eta_features import MODEL_FEATURE_COLUMNS, SCHEMA_VERSION  # noqa: E402
from app.services.eta_prediction import _baseline_eta  # noqa: E402
from export_training_data import collect_rows  # noqa: E402
from features import GROUP_COLUMN, TARGET_COLUMN, build_features  # noqa: E402
from leg_eligibility import (  # noqa: E402
  EligibilityThresholds,
  load_and_validate_manifest,
  print_manifest_summary,
)
from train_model import HGBR_PARAMS, MIN_TRIPS, _validate_export_eligibility  # noqa: E402


DEFAULT_DATA_PATH = AI_ML_ROOT / "data" / "trips_export.csv"
DEFAULT_MANIFEST_PATH = AI_ML_ROOT / "data" / "trips_export.manifest.json"
DEFAULT_REPORTS_DIR = AI_ML_ROOT / "reports"
DEFAULT_CHECKPOINT_SIZE = 5
MIN_ROUTE_LEGS_FOR_OUTLIER_FENCE = 5
TUKEY_IQR_MULTIPLIER = 1.5
MIN_TREND_CHECKPOINTS = 4
MIN_WILCOXON_PAIRED_LEGS = 6
RF_PARAMS = {"n_estimators": 200, "min_samples_leaf": 5, "random_state": 42, "n_jobs": 1}
GROWTH_HOLDOUT_FRACTION = 0.20
GROWTH_MIN_TRAINING_LEGS = 30
GROWTH_TRAINING_LEG_STEP = 5
PREDICTION_BASE_COLUMNS = (
  "trip_id", "actual", "prediction", "algorithm", "route_id", "evaluation_type", "scenario",
)
PREDICTION_ANALYSIS_COLUMNS = (
  "checkpoint_label", "training_legs", "snapshot_index", "progress", "local_hour", "day_of_week",
  *MODEL_FEATURE_COLUMNS,
)
PREDICTION_CSV_COLUMNS = PREDICTION_BASE_COLUMNS + PREDICTION_ANALYSIS_COLUMNS
ALGORITHM_NAMES = {
  "hgbr": "HGBR",
  "random_forest": "Random Forest",
  "baseline": "Distance/speed baseline",
  "ridge": "Ridge",
}
HORIZONS = {
  "overall": None,
  "25": 0.75,
  "50": 0.50,
  "75": 0.25,
}
LIVE_FAILURE_ORDER = ("failure_reason", "unavailable_source", "schema_version", "missing_error_seconds")
REQUIRED_THRESHOLD_KEYS = frozenset(("min_minutes", "max_minutes", "min_pings", "min_matched_pings"))


def parse_timestamp(value: str) -> datetime:
  """Parse an explicit-timezone ISO timestamp and normalize it to UTC."""
  parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
  if parsed.tzinfo is None:
    raise ValueError("Timestamp must include a timezone, for example 2026-12-10T00:00:00Z")
  return parsed.astimezone(timezone.utc)


def make_estimators(*, with_ridge: bool = False) -> dict[str, Any]:
  """Create fresh in-memory estimators for each checkpoint or live version."""
  from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
  from sklearn.linear_model import Ridge
  from sklearn.pipeline import make_pipeline
  from sklearn.preprocessing import StandardScaler

  estimators: dict[str, Any] = {
    "hgbr": HistGradientBoostingRegressor(**HGBR_PARAMS),
    "random_forest": RandomForestRegressor(**RF_PARAMS),
  }
  if with_ridge:
    estimators["ridge"] = make_pipeline(StandardScaler(), Ridge())
  return estimators


def tukey_duration_filter(legs: pd.DataFrame) -> tuple[set[str], dict[str, dict[str, Any]]]:
  """Return retained trip IDs and route-level duration fences/removal counts."""
  retained: set[str] = set()
  details: dict[str, dict[str, Any]] = {}
  for route_id, route_legs in legs.groupby("route_id", dropna=False, sort=True):
    route_key = str(route_id) if pd.notna(route_id) else "unknown"
    route_legs = route_legs.drop_duplicates(GROUP_COLUMN)
    durations = pd.to_numeric(route_legs["duration_minutes"], errors="coerce").dropna()
    trip_ids = route_legs[GROUP_COLUMN].astype(str)
    if len(durations) < MIN_ROUTE_LEGS_FOR_OUTLIER_FENCE:
      retained.update(trip_ids)
      details[route_key] = {
        "eligible_legs": int(len(durations)),
        "filtered": False,
        "removed_legs": 0,
        "reason": f"fewer than {MIN_ROUTE_LEGS_FOR_OUTLIER_FENCE} eligible legs",
      }
      continue
    q1 = float(durations.quantile(0.25))
    q3 = float(durations.quantile(0.75))
    spread = q3 - q1
    lower = q1 - TUKEY_IQR_MULTIPLIER * spread
    upper = q3 + TUKEY_IQR_MULTIPLIER * spread
    keep = route_legs["duration_minutes"].between(lower, upper, inclusive="both")
    retained.update(route_legs.loc[keep, GROUP_COLUMN].astype(str))
    details[route_key] = {
      "eligible_legs": int(len(durations)),
      "filtered": True,
      "q1_minutes": q1,
      "q3_minutes": q3,
      "lower_fence_minutes": lower,
      "upper_fence_minutes": upper,
      "removed_legs": int((~keep).sum()),
    }
  return retained, details


def common_prediction_rows(rows: pd.DataFrame, predictions: dict[str, Iterable[float]]) -> tuple[pd.DataFrame, dict[str, int]]:
  """Keep the exact same valid snapshots for every named algorithm."""
  result = rows.copy()
  for algorithm, values in predictions.items():
    result[f"prediction_{algorithm}"] = list(values)
  numeric = result[[f"prediction_{algorithm}" for algorithm in predictions]].apply(pd.to_numeric, errors="coerce")
  valid = numeric.notna().all(axis=1) & numeric.map(math.isfinite).all(axis=1)
  dropped = {"non_finite_or_missing_prediction": int((~valid).sum())}
  return result.loc[valid].copy(), dropped


def select_horizon_rows(rows: pd.DataFrame, horizon: str) -> pd.DataFrame:
  """Select one snapshot per leg nearest the specified remaining-route fraction."""
  target = HORIZONS[horizon]
  if target is None:
    return rows.copy()
  if "remaining_route_fraction" not in rows:
    raise ValueError("Rows lack remaining_route_fraction for horizon selection")
  prepared = rows.assign(
    _horizon_gap=(pd.to_numeric(rows["remaining_route_fraction"], errors="coerce") - target).abs(),
    _recorded_sort=pd.to_datetime(rows["recorded_at"], utc=True, errors="coerce"),
  )
  selected_indices = prepared.sort_values([GROUP_COLUMN, "_horizon_gap", "_recorded_sort"]).groupby(GROUP_COLUMN, sort=False).head(1).index
  return rows.loc[selected_indices].copy()


def calculate_metrics(rows: pd.DataFrame, algorithms: Iterable[str]) -> tuple[dict[str, dict[str, Any]], pd.DataFrame]:
  """Aggregate snapshot errors within each leg before aggregating across legs."""
  algorithm_names = list(algorithms)
  if rows.empty:
    return {}, rows
  leg_metrics: list[dict[str, Any]] = []
  snapshot_rows = rows.copy()
  for algorithm in algorithm_names:
    prediction_column = f"prediction_{algorithm}"
    signed_error = pd.to_numeric(snapshot_rows[TARGET_COLUMN], errors="coerce") - pd.to_numeric(snapshot_rows[prediction_column], errors="coerce")
    snapshot_rows[f"error_{algorithm}"] = signed_error
    snapshot_rows[f"absolute_error_{algorithm}"] = signed_error.abs()
    snapshot_rows[f"squared_error_{algorithm}"] = signed_error.pow(2)
    snapshot_rows[f"absolute_percentage_error_{algorithm}"] = (
      signed_error.abs() / pd.to_numeric(snapshot_rows[TARGET_COLUMN], errors="coerce")
    ).where(pd.to_numeric(snapshot_rows[TARGET_COLUMN], errors="coerce") > 0)

  for trip_id, group in snapshot_rows.groupby(GROUP_COLUMN, sort=False):
    record: dict[str, Any] = {GROUP_COLUMN: str(trip_id), "route_id": group["route_id"].iloc[0], "snapshots": int(len(group))}
    for algorithm in algorithm_names:
      absolute = group[f"absolute_error_{algorithm}"]
      squared = group[f"squared_error_{algorithm}"]
      percentage = group[f"absolute_percentage_error_{algorithm}"].dropna()
      record[f"mae_{algorithm}"] = float(absolute.mean())
      record[f"mse_{algorithm}"] = float(squared.mean())
      record[f"mape_{algorithm}"] = float(percentage.mean() * 100) if len(percentage) else None
    leg_metrics.append(record)

  leg_frame = pd.DataFrame(leg_metrics)
  summary: dict[str, dict[str, Any]] = {}
  for algorithm in algorithm_names:
    per_leg_mae = leg_frame[f"mae_{algorithm}"]
    per_leg_mse = leg_frame[f"mse_{algorithm}"]
    per_leg_mape = leg_frame[f"mape_{algorithm}"].dropna()
    snapshot_error = snapshot_rows[f"error_{algorithm}"]
    summary[algorithm] = {
      "mae_min": float(per_leg_mae.mean()),
      "mse_min2": float(per_leg_mse.mean()),
      "median_ae_min": float(per_leg_mae.median()),
      "rmse_min": math.sqrt(float(per_leg_mse.mean())),
      "snapshot_mae_min": float(snapshot_error.abs().mean()),
      "snapshot_rmse_min": math.sqrt(float(snapshot_error.pow(2).mean())),
      "mape_percent": float(per_leg_mape.mean()) if len(per_leg_mape) else None,
      "n_legs": int(len(leg_frame)),
      "n_snapshots": int(len(snapshot_rows)),
      "per_leg_mae": dict(zip(leg_frame[GROUP_COLUMN], per_leg_mae.astype(float))),
    }
  return summary, leg_frame


def statistical_summary(
  checkpoint_rows: list[dict[str, Any]],
  paired_leg_rows: list[dict[str, Any]],
) -> dict[str, Any]:
  """Compute trend and paired tests only when their sample minimums are met."""
  trained = [row for row in checkpoint_rows if row.get("algorithm") == "hgbr" and row.get("horizon") == "overall" and row.get("status") == "completed" and row.get("route_id") == "all" and row.get("scenario") == "all_eligible" and row.get("evaluation_type") == "backtest"]
  if len(trained) < MIN_TREND_CHECKPOINTS:
    trend: dict[str, Any] = {"status": "not computed, sample too small", "n_checkpoints": len(trained)}
  else:
    from scipy.stats import kendalltau, theilslopes

    x = [float(row["training_legs"]) for row in trained]
    y = [float(row["mae_min"]) for row in trained]
    slope = theilslopes(y, x)
    mk = kendalltau(x, y)
    trend = {
      "status": "computed",
      "n_checkpoints": len(trained),
      "theil_sen_slope_mae_minutes_per_training_leg": float(slope.slope),
      "mann_kendall_tau": float(mk.statistic),
      "mann_kendall_p_value": float(mk.pvalue),
      "limitation": "Few checkpoints limit statistical power.",
    }

  paired: dict[str, Any] = {}
  for comparison in ("hgbr_vs_baseline", "hgbr_vs_random_forest"):
    pairs = [row for row in paired_leg_rows if comparison in row and row.get(comparison) is not None and row.get("horizon") == "overall" and row.get("scenario") == "all_eligible" and row.get("evaluation_type") == "backtest" and row.get("route_id") == "all"]
    paired[comparison] = _wilcoxon_result(pairs, comparison)
    live_groups: dict[str, list[dict[str, Any]]] = {}
    for row in paired_leg_rows:
      if comparison in row and row.get(comparison) is not None and row.get("horizon") == "overall" and row.get("scenario") == "all_eligible" and row.get("evaluation_type") == "live" and row.get("route_id") == "all":
        live_groups.setdefault(str(row.get("checkpoint_label")), []).append(row)
    for version_label, version_pairs in live_groups.items():
      paired[f"live:{version_label}:{comparison}"] = _wilcoxon_result(version_pairs, comparison)
  return {"trend": trend, "paired_wilcoxon": paired}


def _wilcoxon_result(pairs: list[dict[str, Any]], comparison: str) -> dict[str, Any]:
  if len(pairs) < MIN_WILCOXON_PAIRED_LEGS:
    return {"status": "not computed, sample too small", "n_paired_legs": len(pairs)}
  left, right = zip(*(row[comparison] for row in pairs))
  if all(abs(a - b) < 1e-12 for a, b in zip(left, right)):
    return {"status": "not computed, all paired differences are zero", "n_paired_legs": len(pairs)}
  from scipy.stats import wilcoxon

  result = wilcoxon(left, right, zero_method="wilcox", alternative="two-sided")
  return {
    "status": "computed",
    "n_paired_legs": len(pairs),
    "statistic": float(result.statistic),
    "p_value": float(result.pvalue),
  }


def _route_leg_table(rows: pd.DataFrame) -> pd.DataFrame:
  return rows.drop_duplicates(GROUP_COLUMN)[[GROUP_COLUMN, "route_id", "route_key", "time_arrived", "duration_minutes"]].copy()


def _fit_and_predict(
  train_rows: pd.DataFrame,
  test_rows: pd.DataFrame,
  *,
  with_ridge: bool,
) -> tuple[pd.DataFrame, list[str]]:
  algorithms = make_estimators(with_ridge=with_ridge)
  train_features = build_features(train_rows)
  test_features = build_features(test_rows)
  target = pd.to_numeric(train_rows[TARGET_COLUMN], errors="raise")
  predictions: dict[str, Iterable[float]] = {}
  for name, estimator in algorithms.items():
    estimator.fit(train_features, target)
    predictions[name] = estimator.predict(test_features).clip(0)
  baseline = []
  for row in test_rows.to_dict(orient="records"):
    # Same helper used by API prediction; raw export rows share the feature inputs.
    from app.services.eta_prediction import baseline_eta_minutes

    baseline.append(baseline_eta_minutes(row))
  predictions["baseline"] = baseline
  common, _ = common_prediction_rows(test_rows, predictions)
  return common, list(predictions)


def _baseline_only(test_rows: pd.DataFrame) -> pd.DataFrame:
  from app.services.eta_prediction import baseline_eta_minutes

  rows = test_rows.copy()
  rows["prediction_baseline"] = [baseline_eta_minutes(row) for row in rows.to_dict(orient="records")]
  return rows


def _database_counts_and_current_export(
  thresholds: EligibilityThresholds,
) -> tuple[int, int, list[dict[str, Any]], dict[str, Any], dict[str, int]]:
  from sqlalchemy import func

  from export_training_data import collect_rows

  db = SessionLocal()
  try:
    trip_count = int(db.query(func.count(Trip.trip_id)).scalar() or 0)
    test_trip_count = int(db.query(func.count(Trip.trip_id)).filter(Trip.is_test.is_(True)).scalar() or 0)
  finally:
    db.close()
  print(f"Database trips: {trip_count}")
  print(f"Database test-flagged trips: {test_trip_count}")
  current_rows, current_summary, skipped = collect_rows(thresholds)
  print(f"Eligible legs currently represented in database GPS logs: {current_summary['eligible_leg_count']}")
  return trip_count, test_trip_count, current_rows, current_summary, skipped


def _load_seed_rows(data_path: Path, manifest_path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
  if not data_path.is_file():
    raise ValueError(f"ETA export CSV is missing: {data_path}; export it before evaluation")
  raw = pd.read_csv(data_path)
  if not manifest_path.is_file():
    raise ValueError(
      f"Eligibility manifest is required but missing: {manifest_path}. "
      "Re-export the training data before evaluation."
    )
  try:
    raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
  except (OSError, json.JSONDecodeError) as error:
    raise ValueError(f"Could not read eligibility manifest {manifest_path}: {error}") from error
  _thresholds_from_manifest(raw_manifest)
  manifest = load_and_validate_manifest(manifest_path, csv_row_count=len(raw))
  if raw.empty:
    raise ValueError(f"ETA export CSV contains no eligible snapshots: {data_path}")
  validated = _validate_export_eligibility(raw, manifest)
  return validated, manifest


def _thresholds_from_manifest(manifest: dict[str, Any]) -> EligibilityThresholds:
  """Build evaluator thresholds without silently reverting to defaults."""
  try:
    values = manifest["thresholds"]
    if not isinstance(values, dict):
      raise TypeError("thresholds must be an object")
    missing = REQUIRED_THRESHOLD_KEYS - values.keys()
    unexpected = values.keys() - REQUIRED_THRESHOLD_KEYS
    if missing or unexpected:
      raise ValueError(
        f"threshold keys must be exactly {sorted(REQUIRED_THRESHOLD_KEYS)}; "
        f"missing={sorted(missing)}, unexpected={sorted(unexpected)}"
      )
    return EligibilityThresholds(**values)
  except (KeyError, TypeError, ValueError) as error:
    raise ValueError(f"ETA export manifest is missing or has invalid thresholds: {error}") from error


def _combine_export_and_database_rows(
  csv_rows: pd.DataFrame,
  database_rows: list[dict[str, Any]],
) -> tuple[pd.DataFrame, set[str]]:
  """Keep export snapshots for archived trips, add DB-only eligible trips."""
  csv_ids = set(csv_rows[GROUP_COLUMN].astype(str))
  current = pd.DataFrame(database_rows)
  if current.empty:
    return csv_rows.copy(), csv_ids
  db_only = current.loc[~current[GROUP_COLUMN].astype(str).isin(csv_ids)]
  combined = pd.concat([csv_rows, db_only], ignore_index=True, sort=False)
  return combined, set(combined[GROUP_COLUMN].astype(str))


def _apply_study_window(rows: pd.DataFrame, start: datetime) -> tuple[pd.DataFrame, pd.DataFrame]:
  arrivals = pd.to_datetime(rows["time_arrived"], utc=True, errors="coerce")
  if arrivals.isna().any():
    raise ValueError("Eligible export rows contain an invalid or missing time_arrived value")
  prepared = rows.copy()
  prepared["_arrival_utc"] = arrivals
  seed_ids = set(prepared.loc[arrivals < start, GROUP_COLUMN].astype(str))
  live_ids = set(prepared.loc[arrivals >= start, GROUP_COLUMN].astype(str))
  seed = prepared.loc[prepared[GROUP_COLUMN].astype(str).isin(seed_ids)].copy()
  live = prepared.loc[prepared[GROUP_COLUMN].astype(str).isin(live_ids)].copy()
  return seed, live


def _apply_outlier_scenario(
  seed: pd.DataFrame,
  live: pd.DataFrame,
  *,
  exclude_outliers: bool,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, dict[str, Any]]]:
  combined = pd.concat([seed, live], ignore_index=True, sort=False)
  retained, route_details = tukey_duration_filter(_route_leg_table(combined))
  if not exclude_outliers:
    return seed, live, route_details
  return (
    seed.loc[seed[GROUP_COLUMN].astype(str).isin(retained)].copy(),
    live.loc[live[GROUP_COLUMN].astype(str).isin(retained)].copy(),
    route_details,
  )


def _metrics_for_group(
  rows: pd.DataFrame,
  algorithms: list[str],
  *,
  scenario: str,
  evaluation_type: str,
  checkpoint_label: str,
  training_legs: int,
  model_version_id: int | None = None,
  route_id: Any = "all",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
  output: list[dict[str, Any]] = []
  paired: list[dict[str, Any]] = []
  available_algorithms = [
    algorithm for algorithm in algorithms
    if f"prediction_{algorithm}" in rows
    and pd.to_numeric(rows[f"prediction_{algorithm}"], errors="coerce").notna().any()
  ]
  valid_rows = rows.copy()
  if available_algorithms:
    prediction_values = valid_rows[[f"prediction_{algorithm}" for algorithm in available_algorithms]].apply(pd.to_numeric, errors="coerce")
    valid_mask = prediction_values.notna().all(axis=1) & prediction_values.map(math.isfinite).all(axis=1)
    valid_rows = valid_rows.loc[valid_mask].copy()
  for horizon in HORIZONS:
    horizon_rows = select_horizon_rows(valid_rows, horizon)
    available = [algorithm for algorithm in available_algorithms if f"prediction_{algorithm}" in horizon_rows]
    if not available:
      continue
    summary, leg_frame = calculate_metrics(horizon_rows, available)
    for algorithm in algorithms:
      label = f"{scenario}/{evaluation_type}/{checkpoint_label}/{route_id}/{algorithm}/{horizon}"
      if algorithm not in summary:
        output.append({
          "scenario": scenario, "evaluation_type": evaluation_type,
          "checkpoint_label": label[:100], "route_id": route_id,
          "algorithm": algorithm, "horizon": horizon, "status": "skipped",
          "n_legs": 0, "n_snapshots": 0, "mae_min": None, "median_ae_min": None,
          "rmse_min": None, "training_legs": training_legs,
          "model_version_id": model_version_id,
          "notes": "Algorithm unavailable for this comparison group.",
        })
        continue
      metrics = summary[algorithm]
      route_insufficient = route_id != "all" and metrics["n_legs"] < MIN_ROUTE_LEGS_FOR_OUTLIER_FENCE
      output.append({
        "scenario": scenario, "evaluation_type": evaluation_type,
        "checkpoint_label": label[:100], "route_id": route_id,
        "algorithm": algorithm, "horizon": horizon, "status": "completed",
        "n_legs": metrics["n_legs"], "n_snapshots": metrics["n_snapshots"],
        "mae_min": metrics["mae_min"], "mse_min2": metrics["mse_min2"],
        "median_ae_min": metrics["median_ae_min"],
        "rmse_min": metrics["rmse_min"], "snapshot_mae_min": metrics["snapshot_mae_min"],
        "snapshot_rmse_min": metrics["snapshot_rmse_min"], "mape_percent": metrics["mape_percent"],
        "training_legs": training_legs, "model_version_id": model_version_id,
        "notes": (
          "Insufficient route sample for route-level claims (<5 eligible legs). "
          if route_insufficient else ""
        ) + "Leg-level metrics average within legs first; snapshot metrics are secondary.",
      })
    if "hgbr" in summary:
      for _, leg in leg_frame.iterrows():
        item: dict[str, Any] = {
          "trip_id": str(leg[GROUP_COLUMN]), "scenario": scenario,
          "evaluation_type": evaluation_type, "horizon": horizon,
          "route_id": route_id,
          "checkpoint_label": checkpoint_label,
          "model_version_id": model_version_id,
        }
        if "baseline" in summary:
          item["hgbr_vs_baseline"] = (float(leg["mae_hgbr"]), float(leg["mae_baseline"]))
        if "random_forest" in summary:
          item["hgbr_vs_random_forest"] = (float(leg["mae_hgbr"]), float(leg["mae_random_forest"]))
        paired.append(item)
  return output, paired


def run_walk_forward(
  seed_rows: pd.DataFrame,
  *,
  checkpoint_size: int = DEFAULT_CHECKPOINT_SIZE,
  training_floor: int = MIN_TRIPS,
  with_ridge: bool = False,
  exclude_outliers: bool = False,
  outlier_reference_rows: pd.DataFrame | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
  """Run expanding-window checkpoints; every evaluated trip follows training trips."""
  if checkpoint_size < 1:
    raise ValueError("checkpoint_size must be at least 1")
  legs = _route_leg_table(seed_rows).sort_values(["time_arrived", GROUP_COLUMN]).reset_index(drop=True)
  filtered_ids: set[str] | None = None
  route_outliers: dict[str, Any] = {}
  if exclude_outliers:
    reference = _route_leg_table(outlier_reference_rows) if outlier_reference_rows is not None else legs
    filtered_ids, route_outliers = tukey_duration_filter(reference)
    seed_rows = seed_rows.loc[seed_rows[GROUP_COLUMN].astype(str).isin(filtered_ids)].copy()
    legs = _route_leg_table(seed_rows).sort_values(["time_arrived", GROUP_COLUMN]).reset_index(drop=True)

  metric_rows: list[dict[str, Any]] = []
  paired_rows: list[dict[str, Any]] = []
  prediction_rows: list[dict[str, Any]] = []
  ids = legs[GROUP_COLUMN].astype(str).tolist()
  for block_index, block_start in enumerate(range(0, len(ids), checkpoint_size), start=1):
    test_ids = set(ids[block_start:block_start + checkpoint_size])
    training_ids = set(ids[:block_start])
    test_rows = seed_rows.loc[seed_rows[GROUP_COLUMN].astype(str).isin(test_ids)].copy()
    checkpoint = f"seed-wf-{block_index:03d}"
    training_count = len(training_ids)
    algorithm_names = ["hgbr", "random_forest", "baseline"] + (["ridge"] if with_ridge else [])

    if training_count < training_floor:
      baseline_rows = _baseline_only(test_rows)
      scenario_name = "all_eligible" if not exclude_outliers else "tukey_filtered"
      for route_id in ["all", *sorted(baseline_rows["route_id"].dropna().unique())]:
        route_rows = baseline_rows if route_id == "all" else baseline_rows.loc[baseline_rows["route_id"] == route_id]
        outputs, pairs = _metrics_for_group(
          route_rows, ["baseline"], scenario=scenario_name,
          evaluation_type="backtest", checkpoint_label=checkpoint,
          training_legs=training_count, route_id=route_id,
        )
        metric_rows.extend(outputs)
        paired_rows.extend(pairs)
      for algorithm in algorithm_names:
        if algorithm == "baseline":
          continue
        for route_id in ["all", *sorted(test_rows["route_id"].dropna().unique())]:
          route_rows = test_rows if route_id == "all" else test_rows.loc[test_rows["route_id"] == route_id]
          for horizon in HORIZONS:
            metric_rows.append({
              "scenario": scenario_name,
              "evaluation_type": "backtest", "checkpoint_label": f"{checkpoint}/{route_id}/{algorithm}/{horizon}"[:100],
              "route_id": route_id, "algorithm": algorithm, "horizon": horizon, "status": "skipped",
              "n_legs": int(route_rows[GROUP_COLUMN].nunique()), "n_snapshots": len(route_rows),
              "mae_min": None, "median_ae_min": None, "rmse_min": None,
              "training_legs": training_count, "model_version_id": None,
              "notes": f"baseline only (checkpoint zero): training floor is {training_floor} eligible legs.",
            })
      prediction_rows.extend(baseline_rows.assign(
        checkpoint=checkpoint, checkpoint_label=checkpoint,
        training_legs=training_count, scenario=scenario_name,
      ).to_dict(orient="records"))
      continue

    training_rows = seed_rows.loc[seed_rows[GROUP_COLUMN].astype(str).isin(training_ids)].copy()
    try:
      common_rows, trained_algorithms = _fit_and_predict(training_rows, test_rows, with_ridge=with_ridge)
    except ImportError as error:
      raise RuntimeError("Install scikit-learn before evaluating trained algorithms") from error
    algorithm_names = trained_algorithms
    scenario_name = "all_eligible" if not exclude_outliers else "tukey_filtered"
    for route_id in ["all", *sorted(common_rows["route_id"].dropna().unique())]:
      route_rows = common_rows if route_id == "all" else common_rows.loc[common_rows["route_id"] == route_id]
      outputs, pairs = _metrics_for_group(
        route_rows, algorithm_names, scenario=scenario_name,
        evaluation_type="backtest", checkpoint_label=checkpoint,
        training_legs=training_count, route_id=route_id,
      )
      metric_rows.extend(outputs)
      paired_rows.extend(pairs)
    prediction_rows.extend(common_rows.assign(
      checkpoint=checkpoint, checkpoint_label=checkpoint,
      training_legs=training_count, scenario=scenario_name,
    ).to_dict(orient="records"))
  return metric_rows, paired_rows, prediction_rows


def fixed_holdout_growth_splits(seed_rows: pd.DataFrame) -> tuple[list[tuple[int, list[str], list[str]]], str | None]:
  """Return expanding training prefixes and one fixed newest-leg holdout."""
  legs = _route_leg_table(seed_rows).copy()
  legs["time_arrived"] = pd.to_datetime(legs["time_arrived"], utc=True, errors="coerce")
  legs = legs.dropna(subset=["time_arrived"]).sort_values(["time_arrived", GROUP_COLUMN]).reset_index(drop=True)
  trip_ids = legs[GROUP_COLUMN].astype(str).tolist()
  holdout_count = math.floor(len(trip_ids) * GROWTH_HOLDOUT_FRACTION)
  if holdout_count < 1:
    return [], f"growth analysis skipped: fewer than {math.ceil(1 / GROWTH_HOLDOUT_FRACTION)} eligible legs; no 20% holdout can be formed"
  training_ids = trip_ids[:-holdout_count]
  holdout_ids = trip_ids[-holdout_count:]
  if len(training_ids) < GROWTH_MIN_TRAINING_LEGS:
    return [], f"growth analysis skipped: only {len(training_ids)} legs precede the fixed holdout; {GROWTH_MIN_TRAINING_LEGS} are required"

  splits = [
    (training_size, training_ids[:training_size], holdout_ids)
    for training_size in range(GROWTH_MIN_TRAINING_LEGS, len(training_ids) + 1, GROWTH_TRAINING_LEG_STEP)
  ]
  return splits, None


def run_fixed_holdout_growth(seed_rows: pd.DataFrame) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str | None]:
  """Fit HGBR on growing earliest-leg prefixes against one fixed holdout."""
  splits, skip_message = fixed_holdout_growth_splits(seed_rows)
  if skip_message:
    return [], [], skip_message

  from sklearn.ensemble import HistGradientBoostingRegressor

  metrics: list[dict[str, Any]] = []
  predictions: list[dict[str, Any]] = []
  rows = seed_rows.copy()
  rows[GROUP_COLUMN] = rows[GROUP_COLUMN].astype(str)
  for training_size, training_ids, holdout_ids in splits:
    training_rows = rows.loc[rows[GROUP_COLUMN].isin(training_ids)].copy()
    holdout_rows = rows.loc[rows[GROUP_COLUMN].isin(holdout_ids)].copy()
    estimator = HistGradientBoostingRegressor(**HGBR_PARAMS)
    estimator.fit(build_features(training_rows), pd.to_numeric(training_rows[TARGET_COLUMN], errors="raise"))
    values = estimator.predict(build_features(holdout_rows)).clip(0)

    per_leg: list[dict[str, float]] = []
    for trip_id, trip_rows in holdout_rows.assign(prediction=values).groupby(GROUP_COLUMN, sort=False):
      signed_error = pd.to_numeric(trip_rows[TARGET_COLUMN], errors="raise") - trip_rows["prediction"]
      per_leg.append({"trip_id": str(trip_id), "mae": float(signed_error.abs().mean()), "mse": float(signed_error.pow(2).mean())})
    leg_mae = [row["mae"] for row in per_leg]
    metrics.append({
      "training_legs": training_size,
      "n_legs": len(per_leg),
      "leg_mae_min": float(pd.Series(leg_mae).mean()),
      "median_ae_min": float(pd.Series(leg_mae).median()),
      "rmse_min": math.sqrt(float(pd.Series([row["mse"] for row in per_leg]).mean())),
    })
    for source, prediction in zip(holdout_rows.to_dict(orient="records"), values):
      predictions.append({
        **source,
        "trip_id": str(source[GROUP_COLUMN]),
        "actual": float(source[TARGET_COLUMN]),
        "prediction": float(prediction),
        "algorithm": "hgbr",
        "route_id": source.get("route_id"),
        "evaluation_type": "backtest",
        "scenario": "all_eligible",
        "checkpoint_label": f"growth-hgbr-{training_size:05d}",
        "training_legs": training_size,
      })
  return metrics, _prepare_prediction_csv_rows(predictions), None


def _prediction_drop_reason(row: Any) -> str | None:
  if row.failure_reason:
    return f"failure_reason:{row.failure_reason}"
  if row.source == "unavailable":
    return "unavailable_source"
  if row.schema_version != SCHEMA_VERSION:
    return "schema_version"
  if row.error_seconds is None:
    return "missing_error_seconds"
  return None


def filter_live_rows_by_quality(rows: Iterable[Any]) -> tuple[list[Any], dict[str, int]]:
  """Apply the study's exact required live-row filter and count each exclusion."""
  accepted: list[Any] = []
  dropped: Counter[str] = Counter()
  for row in rows:
    reason = _prediction_drop_reason(row)
    if reason is None:
      accepted.append(row)
    else:
      dropped[reason] += 1
  return accepted, dict(dropped)


def _feature_snapshot(value: Any) -> dict[str, float] | None:
  if not isinstance(value, dict) or any(name not in value for name in MODEL_FEATURE_COLUMNS):
    return None
  try:
    features = {name: float(value[name]) for name in MODEL_FEATURE_COLUMNS}
  except (TypeError, ValueError):
    return None
  if not all(math.isfinite(item) for item in features.values()):
    return None
  return features


def _model_training_rows(
  version: EtaModelVersion,
  study_rows: pd.DataFrame,
) -> tuple[pd.DataFrame | None, str | None]:
  metrics = version.metrics or {}
  training_ids = metrics.get("training_trip_ids") if isinstance(metrics, dict) else None
  if not isinstance(training_ids, list) or not training_ids:
    return None, "model version does not record training_trip_ids; exact RF training set cannot be verified"
  training_ids = {str(item) for item in training_ids}
  if len(training_ids) != version.n_training_trips:
    return None, "recorded training trip ID count does not match n_training_trips"
  selected = study_rows.loc[study_rows[GROUP_COLUMN].astype(str).isin(training_ids)].copy()
  present = set(selected[GROUP_COLUMN].astype(str))
  if present != training_ids:
    return None, f"training data is unavailable for {len(training_ids - present)} recorded training leg(s)"
  arrivals = pd.to_datetime(selected["time_arrived"], utc=True, errors="coerce")
  cutoff = version.data_cutoff
  cutoff = cutoff.replace(tzinfo=timezone.utc) if cutoff.tzinfo is None else cutoff.astimezone(timezone.utc)
  if arrivals.isna().any() or not bool((arrivals < cutoff).all()):
    return None, "one or more recorded training legs do not finish before the registered data cutoff"
  if len(selected) != version.n_training_snapshots:
    return None, f"available training snapshots ({len(selected)}) do not match registered count ({version.n_training_snapshots})"
  return selected, None


def run_live_evaluation(
  db,
  eligible_trip_ids: set[str],
  study_rows: pd.DataFrame,
  study_window_start: datetime,
  *,
  with_ridge: bool = False,
  exclude_outliers: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int], list[dict[str, Any]]]:
  """Score successful stored live rows and re-score RF/baseline on common inputs."""
  orphaned = (
    db.query(EtaPrediction.trip_id)
    .outerjoin(Trip, EtaPrediction.trip_id == Trip.trip_id)
    .filter(Trip.trip_id.is_(None))
    .distinct()
    .all()
  )
  orphaned_ids = sorted({str((trip_id,)[0]) for (trip_id,) in orphaned if str(trip_id) not in eligible_trip_ids})
  if orphaned_ids:
    raise ValueError(
      "ETA prediction trips are missing from both the export CSV and trips table: "
      + ", ".join(orphaned_ids[:20])
    )

  predictions = (
    db.query(EtaPrediction, Trip)
    .join(Trip, EtaPrediction.trip_id == Trip.trip_id)
    .filter(Trip.time_arrived.is_not(None), Trip.time_arrived >= study_window_start)
    .all()
  )

  versions = {row.version_id: row for row in db.query(EtaModelVersion).all()}
  eligible_legs = _route_leg_table(study_rows)
  if exclude_outliers:
    retained, _ = tukey_duration_filter(eligible_legs)
    eligible_trip_ids = retained

  drop_counts: Counter[str] = Counter()
  quality_rows: list[Any] = []
  for prediction, trip in predictions:
    if str(prediction.trip_id) not in eligible_trip_ids:
      drop_counts["ineligible_trip"] += 1
      continue
    quality_rows.append(prediction)
  accepted_rows, failed_counts = filter_live_rows_by_quality(quality_rows)
  drop_counts.update(failed_counts)
  accepted_prediction_ids = {row.prediction_id for row in accepted_rows}
  valid_by_version: dict[int | None, list[dict[str, Any]]] = {}
  route_keys_by_trip = {
    str(row[GROUP_COLUMN]): str(row.get("route_key") or f"{row.get('route_id')}:unknown")
    for row in study_rows.drop_duplicates(GROUP_COLUMN).to_dict(orient="records")
  }
  for prediction, trip in predictions:
    if prediction.prediction_id not in accepted_prediction_ids:
      continue
    arrived = trip.time_arrived
    arrived = arrived.replace(tzinfo=timezone.utc) if arrived.tzinfo is None else arrived.astimezone(timezone.utc)
    trip_id = str(prediction.trip_id)
    features = _feature_snapshot(prediction.features)
    if features is None:
      drop_counts["incomplete_features"] += 1
      continue
    if prediction.predicted_eta_minutes is None:
      drop_counts["invalid_features_or_missing_eta"] += 1
      continue
    version_id = prediction.model_version_id
    version = versions.get(version_id) if version_id is not None else None
    if version_id is not None and version is None:
      drop_counts["unknown_model_version"] += 1
      continue
    cutoff = version.data_cutoff if version is not None else study_window_start
    cutoff = cutoff.replace(tzinfo=timezone.utc) if cutoff.tzinfo is None else cutoff.astimezone(timezone.utc)
    if arrived <= cutoff:
      drop_counts["completed_on_or_before_model_cutoff"] += 1
      continue
    actual_eta = float(prediction.predicted_eta_minutes) + float(prediction.error_seconds) / 60.0
    if actual_eta < 0:
      drop_counts["negative_reconstructed_actual_eta"] += 1
      continue
    valid_by_version.setdefault(version_id, []).append({
      "trip_id": trip_id,
      "route_id": trip.route_id,
      "route_key": route_keys_by_trip.get(trip_id, f"{trip.route_id}:unknown"),
      "time_arrived": arrived.isoformat(),
      "duration_minutes": float(trip.trip_duration_minutes or 0),
      "recorded_at": prediction.predicted_at.isoformat() if prediction.predicted_at else "",
      **features,
      TARGET_COLUMN: actual_eta,
      "prediction_hgbr": float(prediction.predicted_eta_minutes) if version and version.algorithm == "hgbr" else None,
      "prediction_random_forest": None,
      "prediction_baseline": _baseline_eta(features),
      "_prediction_id": prediction.prediction_id,
    })

  output_rows: list[dict[str, Any]] = []
  paired_rows: list[dict[str, Any]] = []
  scatter_rows: list[dict[str, Any]] = []
  seed_rows, _live_rows = _apply_study_window(study_rows, study_window_start)
  for version_id, stored_rows in valid_by_version.items():
    model_version = versions.get(version_id) if version_id is not None else None
    stored = pd.DataFrame(stored_rows)
    result_algorithms: list[str] = ["hgbr", "random_forest", "baseline"] + (["ridge"] if with_ridge else [])
    # Train one RF (and optional Ridge) from the exact registered HGBR leg set.
    if model_version is not None:
      training_rows, training_error = _model_training_rows(model_version, study_rows)
      training_count = model_version.n_training_trips
    else:
      training_rows = seed_rows
      training_error = None
      training_count = int(seed_rows[GROUP_COLUMN].nunique())
      if training_count < MIN_TRIPS:
        training_error = f"only {training_count} seed legs are available; training floor is {MIN_TRIPS}"
    if training_error is None and training_rows is not None and not training_rows.empty:
      from sklearn.ensemble import RandomForestRegressor
      from sklearn.linear_model import Ridge
      from sklearn.pipeline import make_pipeline
      from sklearn.preprocessing import StandardScaler

      train_x = build_features(training_rows)
      train_y = pd.to_numeric(training_rows[TARGET_COLUMN], errors="raise")
      rf = RandomForestRegressor(**RF_PARAMS).fit(train_x, train_y)
      test_x = pd.DataFrame(
        [{name: row[name] for name in MODEL_FEATURE_COLUMNS} for row in stored_rows],
        columns=MODEL_FEATURE_COLUMNS,
      )
      stored["prediction_random_forest"] = rf.predict(test_x).clip(0)
      result_algorithms.append("random_forest")
      if with_ridge:
        ridge = make_pipeline(StandardScaler(), Ridge()).fit(train_x, train_y)
        stored["prediction_ridge"] = ridge.predict(test_x).clip(0)
        result_algorithms.append("ridge")
    elif training_error:
      drop_counts[f"version_{version_id}_rf_not_comparable"] += len(stored)
      # HGBR and baseline remain reportable; RF is explicitly marked skipped.

    comparable_algorithms = [
      algorithm for algorithm in ("hgbr", "random_forest", "baseline", "ridge")
      if f"prediction_{algorithm}" in stored
      and pd.to_numeric(stored[f"prediction_{algorithm}"], errors="coerce").notna().any()
    ]
    if comparable_algorithms:
      stored, quality_drop = common_prediction_rows(
        stored,
        {algorithm: stored[f"prediction_{algorithm}"] for algorithm in comparable_algorithms},
      )
      if quality_drop["non_finite_or_missing_prediction"]:
        drop_counts[f"version_{version_id}:non_finite_or_missing_prediction"] += quality_drop["non_finite_or_missing_prediction"]

    version_label = f"fallback-window-{study_window_start.date()}" if version_id is None else f"model-version-{version_id}"
    for route_id in ["all", *sorted(stored["route_id"].dropna().unique())]:
      subset = stored if route_id == "all" else stored.loc[stored["route_id"] == route_id]
      route_algorithms = result_algorithms.copy()
      outputs, pairs = _metrics_for_group(
        subset, route_algorithms, scenario="tukey_filtered" if exclude_outliers else "all_eligible",
        evaluation_type="live", checkpoint_label=version_label,
        training_legs=training_count, model_version_id=version_id, route_id=route_id,
      )
      output_rows.extend(outputs)
      paired_rows.extend(pairs)
      if route_id == "all":
        for algorithm in route_algorithms:
          pred_col = f"prediction_{algorithm}"
          if pred_col in subset:
            for source in subset.to_dict(orient="records"):
              scatter_rows.append({
                **source,
                "trip_id": str(source[GROUP_COLUMN]),
                "actual": float(source[TARGET_COLUMN]),
                "prediction": None if pd.isna(source[pred_col]) else float(source[pred_col]),
                "algorithm": algorithm,
                "route_id": source.get("route_id"),
                "evaluation_type": "live",
                "scenario": "tukey_filtered" if exclude_outliers else "all_eligible",
                "checkpoint_label": version_label,
                "training_legs": training_count,
              })
  return output_rows, paired_rows, dict(drop_counts), scatter_rows


def _run_walk_forward_scenarios(
  seed_rows: pd.DataFrame,
  *, checkpoint_size: int,
  with_ridge: bool,
  outlier_reference_rows: pd.DataFrame,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
  all_rows, all_pairs, all_predictions = run_walk_forward(seed_rows, checkpoint_size=checkpoint_size, with_ridge=with_ridge)
  tukey_rows, tukey_pairs, tukey_predictions = run_walk_forward(
    seed_rows, checkpoint_size=checkpoint_size, with_ridge=with_ridge,
    exclude_outliers=True, outlier_reference_rows=outlier_reference_rows,
  )
  return all_rows + tukey_rows, all_pairs + tukey_pairs, all_predictions + tukey_predictions, {
    "all_eligible": {"metrics": all_rows, "paired": all_pairs, "predictions": all_predictions},
    "tukey_filtered": {"metrics": tukey_rows, "paired": tukey_pairs, "predictions": tukey_predictions},
  }


def _decode_cyclic_feature(row: dict[str, Any], name: str, period: int) -> int | None:
  sine = pd.to_numeric(pd.Series([row.get(f"{name}_sin")]), errors="coerce").iloc[0]
  cosine = pd.to_numeric(pd.Series([row.get(f"{name}_cos")]), errors="coerce").iloc[0]
  if pd.isna(sine) or pd.isna(cosine):
    return None
  angle = math.atan2(float(sine), float(cosine)) % (2 * math.pi)
  return int(round(angle * period / (2 * math.pi))) % period


def _prepare_prediction_csv_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
  """Append analysis metadata while retaining the original prediction fields."""
  prepared: list[dict[str, Any]] = []
  snapshot_times: dict[tuple[str, str, str], set[int]] = {}
  for index, source in enumerate(rows):
    row = dict(source)
    trip_id = str(row.get("trip_id", row.get(GROUP_COLUMN, "")))
    evaluation_type = str(row.get("evaluation_type", "backtest"))
    scenario = str(row.get("scenario", "all_eligible"))
    timestamp = pd.to_datetime(row.get("recorded_at"), utc=True, errors="coerce")
    snapshot_ms = int(timestamp.value // 1_000_000) if pd.notna(timestamp) else index
    snapshot_times.setdefault((trip_id, evaluation_type, scenario), set()).add(snapshot_ms)
    row["trip_id"] = trip_id
    row["evaluation_type"] = evaluation_type
    row["scenario"] = scenario
    row["checkpoint_label"] = row.get("checkpoint_label", row.get("checkpoint", ""))
    row["training_legs"] = row.get("training_legs", 0)
    remaining_fraction = pd.to_numeric(pd.Series([row.get("remaining_route_fraction")]), errors="coerce").iloc[0]
    row["progress"] = float(1 - remaining_fraction) if pd.notna(remaining_fraction) else None
    if row.get("local_hour") is None or pd.isna(row.get("local_hour")):
      row["local_hour"] = _decode_cyclic_feature(row, "local_hour", 24)
    if row.get("day_of_week") is None or pd.isna(row.get("day_of_week")):
      row["day_of_week"] = _decode_cyclic_feature(row, "day_of_week", 7)
    for column in MODEL_FEATURE_COLUMNS:
      row.setdefault(column, None)
    row["_snapshot_group"] = (trip_id, evaluation_type, scenario)
    row["_snapshot_ms"] = snapshot_ms
    prepared.append(row)

  snapshot_indices = {
    group: {timestamp: index for index, timestamp in enumerate(sorted(times), start=1)}
    for group, times in snapshot_times.items()
  }
  output: list[dict[str, Any]] = []
  for row in prepared:
    row["snapshot_index"] = snapshot_indices[row["_snapshot_group"]][row["_snapshot_ms"]]
    output.append({column: row.get(column) for column in PREDICTION_CSV_COLUMNS})
  return output


def _write_csv(path: Path, rows: list[dict[str, Any]], *, fieldnames: tuple[str, ...] | None = None) -> None:
  if not rows:
    if fieldnames:
      with path.open("w", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=fieldnames).writeheader()
    else:
      path.write_text("\n", encoding="utf-8")
    return
  columns = list(fieldnames) if fieldnames else list(dict.fromkeys(key for row in rows for key in row))
  with path.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)


def _write_charts(report_dir: Path, metric_rows: list[dict[str, Any]], prediction_rows: list[dict[str, Any]]) -> None:
  import matplotlib
  matplotlib.use("Agg")
  import matplotlib.pyplot as plt

  # Learning curve: primary leg-level MAE by training legs.
  fig, axis = plt.subplots(figsize=(8, 5))
  for scenario in ("all_eligible", "tukey_filtered"):
    for algorithm in ("hgbr", "random_forest", "baseline", "ridge"):
      values = [row for row in metric_rows if row["scenario"] == scenario and row["evaluation_type"] == "backtest" and row["route_id"] == "all" and row["algorithm"] == algorithm and row["horizon"] == "overall" and row["status"] == "completed"]
      if values:
        axis.plot([row["training_legs"] for row in values], [row["mae_min"] for row in values], marker="o", label=f"{ALGORITHM_NAMES[algorithm]} ({scenario})")
  axis.set(xlabel="Cumulative training legs", ylabel="Leg-level MAE (minutes)", title="Walk-forward learning curve")
  if axis.lines:
    axis.legend(fontsize="small")
  fig.tight_layout(); fig.savefig(report_dir / "learning_curve.png", dpi=160); plt.close(fig)

  fig, axis = plt.subplots(figsize=(8, 5))
  horizons = ["overall", "25", "50", "75"]
  algorithms = ["hgbr", "random_forest", "baseline", "ridge"]
  positions = list(range(len(horizons)))
  width = 0.8 / max(1, len(algorithms))
  for i, algorithm in enumerate(algorithms):
    values = []
    for horizon in horizons:
      matching = [row["mae_min"] for row in metric_rows if row["evaluation_type"] == "backtest" and row["scenario"] == "all_eligible" and row["route_id"] == "all" and row["algorithm"] == algorithm and row["horizon"] == horizon and row["status"] == "completed"]
      values.append(float(pd.Series(matching).mean()) if matching else float("nan"))
    axis.bar([p - 0.4 + width * (i + 0.5) for p in positions], values, width, label=ALGORITHM_NAMES[algorithm])
  axis.set_xticks(positions, horizons); axis.set(xlabel="Route-progress horizon", ylabel="Mean checkpoint leg-level MAE (minutes)", title="Error by horizon")
  if any(axis.patches): axis.legend(fontsize="small")
  fig.tight_layout(); fig.savefig(report_dir / "error_by_horizon.png", dpi=160); plt.close(fig)

  scatter = [row for row in prediction_rows if row.get("prediction") is not None and row.get("actual") is not None and row.get("scenario", "all_eligible") == "all_eligible"]
  fig, axis = plt.subplots(figsize=(6, 6))
  if scatter:
    axis.scatter([row["actual"] for row in scatter], [row["prediction"] for row in scatter], alpha=0.55, s=16)
    lower = min(min(row["actual"], row["prediction"]) for row in scatter)
    upper = max(max(row["actual"], row["prediction"]) for row in scatter)
    axis.plot([lower, upper], [lower, upper], "--", color="gray")
  axis.set(xlabel="Actual remaining ETA (minutes)", ylabel="Predicted ETA (minutes)", title="Predicted versus actual")
  fig.tight_layout(); fig.savefig(report_dir / "predicted_vs_actual.png", dpi=160); plt.close(fig)

  errors = [float(row["actual"]) - float(row["prediction"]) for row in scatter]
  fig, axis = plt.subplots(figsize=(8, 5))
  if errors: axis.hist(errors, bins=min(30, max(5, int(math.sqrt(len(errors))))), color="#3186a6", alpha=0.8)
  axis.set(xlabel="Actual minus predicted ETA (minutes)", ylabel="Snapshot count", title="Prediction error distribution")
  fig.tight_layout(); fig.savefig(report_dir / "error_distribution.png", dpi=160); plt.close(fig)


def _write_markdown(
  path: Path,
  *,
  started: datetime,
  trip_count: int,
  test_count: int,
  eligible_count: int,
  seed_legs: pd.DataFrame,
  live_legs: pd.DataFrame,
  manifest: dict[str, Any],
  current_summary: dict[str, Any],
  route_outliers: dict[str, Any],
  metrics: list[dict[str, Any]],
  stats: dict[str, Any],
  dropped: dict[str, int],
) -> None:
  lines = [
    "# ETA Prediction Study Summary", "",
    f"Generated: {datetime.now(timezone.utc).isoformat()}",
    f"Study window start: {started.isoformat()}",
    f"Trips currently in database: {trip_count}",
    f"Test-flagged trips currently in database: {test_count}",
    f"Unique eligible legs from export plus current database: {eligible_count}",
    f"Seed legs (completed before window): {seed_legs[GROUP_COLUMN].nunique()}",
    f"Live legs (completed on/after window): {live_legs[GROUP_COLUMN].nunique()}",
    "",
    "## Eligibility and exclusions", "",
    "Part 1 export manifest counts:", "",
    "```json", json.dumps({"thresholds": manifest.get("thresholds"), "not_completed_count": manifest.get("not_completed_count"), "per_rule_counts": manifest.get("per_rule_counts"), "eligible_legs_per_route": manifest.get("eligible_legs_per_route")}, indent=2), "```", "",
    "Current database eligibility counts (separate from archived export counts):", "",
    "```json", json.dumps({"not_completed_count": current_summary.get("not_completed_count"), "per_rule_counts": current_summary.get("per_rule_counts"), "eligible_legs_per_route": current_summary.get("eligible_legs_per_route")}, indent=2), "```", "",
    f"GPS pings skipped by the current export collector: `{json.dumps(current_summary.get('skipped_pings', {}))}`", "",
    "## Duration outlier sensitivity", "",
    f"The filtered version uses per-route Tukey duration fences with multiplier {TUKEY_IQR_MULTIPLIER}; routes with fewer than {MIN_ROUTE_LEGS_FOR_OUTLIER_FENCE} eligible legs are not filtered.", "",
    "| Route ID | Eligible legs | Filtered | Removed legs | Duration fences (minutes) |", "|---|---:|---|---:|---|",
  ]
  for route, detail in route_outliers.items():
    lines.append(f"| {route} | {detail.get('eligible_legs', 0)} | {'Yes' if detail.get('filtered') else 'No'} | {detail.get('removed_legs', 0)} | {detail.get('lower_fence_minutes', '—')} to {detail.get('upper_fence_minutes', '—')} |")
  lines += ["", "## Results", "", "| Scenario | Evaluation | Checkpoint | Route | Algorithm | Horizon | Legs | Snapshots | Leg MAE (min) | Mean per-leg MSE (min²) | Median AE (min) | Leg RMSE (min) | Snapshot MAE (min) | Snapshot RMSE (min) | MAPE (%) | Status |", "|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
  for row in metrics:
    fmt = lambda value: "—" if value is None else f"{value:.3f}"
    lines.append("| " + " | ".join(str(value) for value in (
      row.get("scenario"), row.get("evaluation_type"), row.get("checkpoint_label"), row.get("route_id"),
      ALGORITHM_NAMES.get(row.get("algorithm"), row.get("algorithm")), row.get("horizon"), row.get("n_legs"), row.get("n_snapshots"),
      fmt(row.get("mae_min")), fmt(row.get("mse_min2")), fmt(row.get("median_ae_min")), fmt(row.get("rmse_min")), fmt(row.get("snapshot_mae_min")),
      fmt(row.get("snapshot_rmse_min")), fmt(row.get("mape_percent")), row.get("status"),
    )) + " |")
  lines += ["", "## Live prediction rows dropped", "", "| Reason | Rows |", "|---|---:|"]
  for reason, count in sorted(dropped.items()):
    lines.append(f"| {reason} | {count} |")
  lines += ["", "## Statistical tests", "", "```json", json.dumps(stats, indent=2), "```", "",
    "## Interpretation and limitations", "",
    "- Leg-level metrics are primary: snapshot errors are summarized within each leg before results are averaged across legs.",
    "- Snapshot-level metrics are secondary; horizon metrics use one nearest-progress snapshot per leg.",
    "- MAPE can inflate near arrival because actual remaining ETA becomes small; zero-target snapshots are omitted from MAPE and are not omitted from the other metrics.",
    "- The route average-travel-duration value is static route configuration used by the ETA feature/baseline, not an observed trip outcome.",
    "- Small route samples and few checkpoints limit generalization and statistical power; routes under five eligible legs are flagged as insufficient for route-level claims.",
    "- Models fit for this report are kept in memory only; no estimator artifact is saved.", ""]
  path.write_text("\n".join(lines), encoding="utf-8")


def _db_run_payloads(rows: list[dict[str, Any]], manifest: dict[str, Any], dropped: dict[str, int], outlier_detail: dict[str, Any]) -> list[dict[str, Any]]:
  result = []
  for row in rows:
    excluded = {
      "part1_manifest_not_completed": manifest.get("not_completed_count", 0),
      "part1_manifest_per_rule_counts": manifest.get("per_rule_counts", {}),
      "live_prediction_rows_dropped": dropped,
      "tukey_duration_outlier_removals_by_route": outlier_detail,
    }
    notes = f"scenario={row['scenario']}; route_id={row['route_id']}; training_legs={row.get('training_legs', 0)}; {row.get('notes', '')}"
    result.append({
      "algorithm": row["algorithm"],
      "model_version_id": row.get("model_version_id"),
      "checkpoint_label": str(row["checkpoint_label"])[:100],
      "evaluation_type": row["evaluation_type"],
      "status": row["status"],
      "n_legs": int(row.get("n_legs") or 0),
      "n_snapshots": int(row.get("n_snapshots") or 0),
      "mae_min": row.get("mae_min"),
      "median_ae_min": row.get("median_ae_min"),
      "rmse_min": row.get("rmse_min"),
      "horizon": row["horizon"],
      "excluded_rules": excluded,
      "notes": notes,
    })
  return result


def persist_evaluation_rows(db, rows: list[dict[str, Any]], *, write: bool) -> int:
  """Write rows only when explicitly requested; otherwise close with rollback."""
  if write:
    db.add_all([EtaEvaluationRun(**row) for row in rows])
    db.commit()
  else:
    db.rollback()
  return len(rows)


def evaluate(
  *,
  data_path: Path,
  manifest_path: Path,
  study_window_start: datetime,
  checkpoint_size: int = DEFAULT_CHECKPOINT_SIZE,
  with_ridge: bool = False,
  write: bool = False,
  reports_dir: Path = DEFAULT_REPORTS_DIR,
) -> Path:
  if checkpoint_size < 1:
    raise ValueError("--checkpoint-size must be at least 1")
  if study_window_start.tzinfo is None:
    raise ValueError("--study-window-start must include a timezone")
  csv_rows, manifest = _load_seed_rows(data_path, manifest_path)
  thresholds = _thresholds_from_manifest(manifest)
  trip_count, test_count, database_rows, current_summary, skipped = _database_counts_and_current_export(thresholds)
  current_summary["skipped_pings"] = skipped
  merged, eligible_ids = _combine_export_and_database_rows(csv_rows, database_rows)
  print(f"Eligible legs across export and current database: {len(eligible_ids)}")
  print_manifest_summary(manifest, prefix="Part 1 export manifest")
  merged["time_arrived"] = pd.to_datetime(merged["time_arrived"], utc=True, errors="coerce")
  merged["route_id"] = pd.to_numeric(merged["route_id"], errors="coerce")
  merged["duration_minutes"] = pd.to_numeric(merged["duration_minutes"], errors="coerce")
  transformed = build_features(merged)
  for column in MODEL_FEATURE_COLUMNS:
    merged[column] = transformed[column].to_numpy()
  seed, live = _apply_study_window(merged, study_window_start)
  route_outliers = tukey_duration_filter(_route_leg_table(merged))[1]

  all_metrics, all_pairs, all_predictions, _scenario_results = _run_walk_forward_scenarios(
    seed, checkpoint_size=checkpoint_size, with_ridge=with_ridge,
    outlier_reference_rows=merged,
  )
  growth_metrics, growth_predictions, growth_skip_message = run_fixed_holdout_growth(seed)
  if growth_skip_message:
    print(growth_skip_message)
  db = SessionLocal()
  try:
    live_rows: list[dict[str, Any]] = []
    live_pairs: list[dict[str, Any]] = []
    all_dropped: dict[str, int] = {}
    live_scatter: list[dict[str, Any]] = []
    for filtered in (False, True):
      metric, pairs, dropped, scatter = run_live_evaluation(
        db, eligible_ids, merged, study_window_start, with_ridge=with_ridge, exclude_outliers=filtered,
      )
      scenario_name = "tukey_filtered" if filtered else "all_eligible"
      for row in metric:
        row["scenario"] = scenario_name
      live_rows.extend(metric); live_pairs.extend(pairs); live_scatter.extend(scatter)
      for reason, count in dropped.items():
        all_dropped[f"{scenario_name}:{reason}"] = count
    all_metrics.extend(live_rows)
    walk_pairs = all_pairs + live_pairs
    stats = statistical_summary(all_metrics, walk_pairs)

    run_label = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_dir = reports_dir / f"eta-study-{run_label}"
    suffix = 2
    while report_dir.exists():
      report_dir = reports_dir / f"eta-study-{run_label}-{suffix}"
      suffix += 1
    report_dir.mkdir(parents=True, exist_ok=False)
    metric_path = report_dir / "metrics.csv"
    paired_path = report_dir / "paired_tests.csv"
    prediction_path = report_dir / "predictions.csv"
    growth_prediction_path = report_dir / "growth_predictions.csv"
    growth_metric_path = report_dir / "growth_metrics.csv"
    summary_path = report_dir / "summary.md"

    # Make CSVs from records, preserving both walk-forward and live predictions.
    scatter_predictions: list[dict[str, Any]] = []
    for rows in (all_predictions, live_scatter):
      for row in rows:
        if "actual" in row and "prediction" in row:
          scatter_predictions.append(row)
        elif row.get("prediction_hgbr") is not None:
          for algorithm in ("hgbr", "random_forest", "baseline", "ridge"):
            pred_key = f"prediction_{algorithm}"
            if row.get(pred_key) is not None:
              scatter_predictions.append({
                **row,
                "trip_id": row.get(GROUP_COLUMN),
                "actual": row.get(TARGET_COLUMN),
                "prediction": row[pred_key],
                "algorithm": algorithm,
                "route_id": row.get("route_id"),
                "evaluation_type": "backtest",
                "scenario": row.get("scenario", "all_eligible"),
              })
        elif row.get("prediction_baseline") is not None:
          scatter_predictions.append({
            **row,
            "trip_id": row.get(GROUP_COLUMN),
            "actual": row.get(TARGET_COLUMN),
            "prediction": row["prediction_baseline"],
            "algorithm": "baseline",
            "route_id": row.get("route_id"),
            "evaluation_type": "backtest",
            "scenario": row.get("scenario", "all_eligible"),
          })
    _write_csv(metric_path, all_metrics)
    paired_csv_rows: list[dict[str, Any]] = [
      {"row_type": "test_summary", "comparison": key, **value}
      for key, value in stats["paired_wilcoxon"].items()
    ]
    for pair in walk_pairs:
      if pair.get("horizon") != "overall" or pair.get("scenario") != "all_eligible" or pair.get("route_id") != "all":
        continue
      for comparison in ("hgbr_vs_baseline", "hgbr_vs_random_forest"):
        values = pair.get(comparison)
        if values is None:
          continue
        hgbr_error, comparator_error = values
        paired_csv_rows.append({
          "row_type": "paired_leg",
          "comparison": comparison,
          "evaluation_type": pair.get("evaluation_type"),
          "checkpoint_label": pair.get("checkpoint_label"),
          "model_version_id": pair.get("model_version_id"),
          "trip_id": pair.get("trip_id"),
          "hgbr_leg_mae_min": hgbr_error,
          "comparator_leg_mae_min": comparator_error,
          "hgbr_minus_comparator_mae_min": hgbr_error - comparator_error,
        })
    _write_csv(paired_path, paired_csv_rows)
    _write_csv(prediction_path, _prepare_prediction_csv_rows(scatter_predictions), fieldnames=PREDICTION_CSV_COLUMNS)
    _write_csv(growth_prediction_path, growth_predictions, fieldnames=PREDICTION_CSV_COLUMNS)
    _write_csv(growth_metric_path, growth_metrics, fieldnames=(
      "training_legs", "n_legs", "leg_mae_min", "median_ae_min", "rmse_min",
    ))
    _write_charts(report_dir, all_metrics, scatter_predictions)
    _write_markdown(
      summary_path, started=study_window_start, trip_count=trip_count,
      test_count=test_count, eligible_count=len(eligible_ids), seed_legs=seed,
      live_legs=live, manifest=manifest, current_summary=current_summary,
      route_outliers=route_outliers, metrics=all_metrics, stats=stats, dropped=all_dropped,
    )

    if write:
      db_rows = _db_run_payloads(all_metrics, manifest, all_dropped, route_outliers)
      inserted = persist_evaluation_rows(db, db_rows, write=True)
      print(f"Inserted {inserted} eta_evaluation_runs records.")
    else:
      would_insert = persist_evaluation_rows(db, all_metrics, write=False)
      print(f"Dry run: would insert {would_insert} eta_evaluation_runs records; database unchanged.")
  except Exception:
    db.rollback()
    raise
  finally:
    db.close()
  print(f"ETA study report directory: {report_dir}")
  return report_dir


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH)
  parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
  parser.add_argument("--study-window-start", required=True, help="ISO-8601 timestamp with timezone; no default is used.")
  parser.add_argument("--checkpoint-size", type=int, default=DEFAULT_CHECKPOINT_SIZE)
  parser.add_argument("--with-ridge", action="store_true")
  parser.add_argument("--write", action="store_true", help="Insert evaluation summaries into eta_evaluation_runs.")
  parser.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
  args = parser.parse_args()
  try:
    start = parse_timestamp(args.study_window_start)
    report_dir = evaluate(
      data_path=args.data, manifest_path=args.manifest,
      study_window_start=start, checkpoint_size=args.checkpoint_size,
      with_ridge=args.with_ridge, write=args.write, reports_dir=args.reports_dir,
    )
  except (ValueError, OSError) as error:
    parser.error(str(error))
  print(report_dir)


if __name__ == "__main__":
  main()
