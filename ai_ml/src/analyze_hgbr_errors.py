"""Analyze out-of-sample HGBR ETA errors using only evaluator CSV files."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

RANDOM_STATE = 42
GROUP_FOLD_COUNT = 5
MIN_TRIPS_FOR_ANALYSIS = 5
MIN_RMSE_IMPROVEMENT = 0.05
MIN_BETTER_FOLDS = 4
PERMUTATION_REPEATS = 5
PROGRESS_BIN_COUNT = 10
RF_ANALYZER_PARAMS = {
  "n_estimators": 200,
  "min_samples_leaf": 5,
  "random_state": RANDOM_STATE,
  "n_jobs": 1,
}
CONDITION_FEATURES = (
  "route_id", "progress", "remaining_distance_km", "current_speed_kmh",
  "trip_elapsed_minutes", "local_hour", "day_of_week", "is_returning", "prediction",
)
GROWTH_FEATURES = (*CONDITION_FEATURES, "training_legs")
REQUIRED_PREDICTION_COLUMNS = (
  "trip_id", "actual", "prediction", "algorithm", "route_id", "evaluation_type", "scenario",
  "progress", "remaining_distance_km", "current_speed_kmh", "trip_elapsed_minutes",
  "local_hour", "day_of_week", "is_returning",
)


def filter_hgbr_rows(rows: pd.DataFrame, *, evaluation_type: str) -> pd.DataFrame:
  """Select only the requested out-of-sample HGBR scenario and validate inputs."""
  missing = [column for column in REQUIRED_PREDICTION_COLUMNS if column not in rows.columns]
  if missing:
    raise ValueError(f"Prediction CSV is missing required columns: {', '.join(missing)}")
  selected = rows.loc[
    (rows["algorithm"] == "hgbr")
    & (rows["scenario"] == "all_eligible")
    & (rows["evaluation_type"] == evaluation_type)
  ].copy()
  if selected.empty:
    return selected
  numeric_columns = [column for column in REQUIRED_PREDICTION_COLUMNS if column not in {"trip_id", "algorithm", "evaluation_type", "scenario"}]
  selected = selected.dropna(subset=["trip_id", *numeric_columns]).copy()
  for column in numeric_columns:
    selected[column] = pd.to_numeric(selected[column], errors="coerce")
  selected = selected.dropna(subset=numeric_columns).copy()
  selected = selected.loc[np.isfinite(selected[numeric_columns]).all(axis=1)].copy()
  selected["trip_id"] = selected["trip_id"].astype(str)
  selected["absolute_error_min"] = (selected["actual"] - selected["prediction"]).abs()
  return selected


def trip_equal_weights(trip_ids: pd.Series) -> np.ndarray:
  """Give every trip total weight one, independent of its snapshot count."""
  counts = trip_ids.astype(str).value_counts()
  return trip_ids.astype(str).map(lambda trip_id: 1.0 / counts[trip_id]).to_numpy(dtype=float)


def _weighted_rmse(actual: np.ndarray, predicted: np.ndarray, weights: np.ndarray) -> float:
  return math.sqrt(float(np.average(np.square(actual - predicted), weights=weights)))


def model_input_frame(frame: pd.DataFrame, *, include_training_legs: bool = False) -> pd.DataFrame:
  feature_columns = GROWTH_FEATURES if include_training_legs else CONDITION_FEATURES
  missing = [column for column in feature_columns if column not in frame.columns]
  if missing:
    raise ValueError(f"Analysis rows are missing model inputs: {', '.join(missing)}")
  return frame.loc[:, feature_columns].copy()


def grouped_fold_indices(trip_ids: pd.Series | np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
  from sklearn.model_selection import GroupKFold

  groups = np.asarray(trip_ids, dtype=str)
  splitter = GroupKFold(n_splits=GROUP_FOLD_COUNT)
  return list(splitter.split(np.zeros((len(groups), 1)), groups, groups))


def cross_validated_error_analysis(
  frame: pd.DataFrame,
  *,
  include_training_legs: bool = False,
) -> dict[str, Any]:
  """Compare a trip-weighted RF with a fold-mean dummy using held-out GroupKFold."""
  feature_columns = GROWTH_FEATURES if include_training_legs else CONDITION_FEATURES
  distinct_trips = int(frame["trip_id"].astype(str).nunique()) if not frame.empty else 0
  if distinct_trips < MIN_TRIPS_FOR_ANALYSIS:
    return {
      "status": "skipped",
      "message": f"analysis skipped: {distinct_trips} trips; exactly five GroupKFold folds require at least {MIN_TRIPS_FOR_ANALYSIS}",
      "n_trips": distinct_trips,
      "oof": pd.DataFrame(),
      "importance": pd.DataFrame(),
      "summary": {},
    }

  from sklearn.compose import ColumnTransformer
  from sklearn.ensemble import RandomForestRegressor
  from sklearn.inspection import permutation_importance
  from sklearn.pipeline import Pipeline
  from sklearn.preprocessing import OneHotEncoder

  numeric_features = [feature for feature in feature_columns if feature != "route_id"]
  x = model_input_frame(frame, include_training_legs=include_training_legs)
  x["route_id"] = x["route_id"].astype(str)
  y = frame["absolute_error_min"].to_numpy(dtype=float)
  groups = frame["trip_id"].astype(str).to_numpy()
  weights = trip_equal_weights(frame["trip_id"])
  oof_rows: list[pd.DataFrame] = []
  fold_rows: list[dict[str, Any]] = []
  fold_importances: list[pd.DataFrame] = []

  for fold, (train_indices, test_indices) in enumerate(grouped_fold_indices(groups), start=1):
    train_x, test_x = x.iloc[train_indices], x.iloc[test_indices]
    train_y, test_y = y[train_indices], y[test_indices]
    train_weights, test_weights = weights[train_indices], weights[test_indices]
    preprocess = ColumnTransformer(
      [("route", OneHotEncoder(handle_unknown="ignore"), ["route_id"]), ("numeric", "passthrough", numeric_features)],
      remainder="drop",
    )
    model = Pipeline([
      ("features", preprocess),
      ("forest", RandomForestRegressor(**RF_ANALYZER_PARAMS)),
    ])
    model.fit(train_x, train_y, forest__sample_weight=train_weights)
    forest_predictions = model.predict(test_x)
    dummy_prediction = float(np.average(train_y, weights=train_weights))
    dummy_predictions = np.full(test_y.shape, dummy_prediction, dtype=float)
    forest_rmse = _weighted_rmse(test_y, forest_predictions, test_weights)
    dummy_rmse = _weighted_rmse(test_y, dummy_predictions, test_weights)
    fold_rows.append({
      "fold": fold,
      "n_test_trips": int(pd.Series(groups[test_indices]).nunique()),
      "random_forest_rmse_min": forest_rmse,
      "dummy_rmse_min": dummy_rmse,
      "random_forest_mae_min": float(np.average(np.abs(test_y - forest_predictions), weights=test_weights)),
      "dummy_mae_min": float(np.average(np.abs(test_y - dummy_predictions), weights=test_weights)),
      "random_forest_better": forest_rmse < dummy_rmse,
    })
    held_out = frame.iloc[test_indices].copy()
    held_out["fold"] = fold
    held_out["random_forest_estimated_error_min"] = forest_predictions
    held_out["dummy_estimated_error_min"] = dummy_predictions
    oof_rows.append(held_out)

    def held_out_negative_rmse(estimator, test_features, test_targets):
      return -_weighted_rmse(np.asarray(test_targets, dtype=float), estimator.predict(test_features), test_weights)

    importance = permutation_importance(
      model,
      test_x,
      test_y,
      scoring=held_out_negative_rmse,
      n_repeats=PERMUTATION_REPEATS,
      random_state=RANDOM_STATE,
      n_jobs=1,
    )
    fold_importances.append(pd.DataFrame({
      "fold": fold,
      "feature": feature_columns,
      "importance_mean_rmse_increase_min": importance.importances_mean,
      "importance_std": importance.importances_std,
    }))

  oof = pd.concat(oof_rows, ignore_index=True)
  pooled_forest_rmse = _weighted_rmse(
    oof["absolute_error_min"].to_numpy(dtype=float),
    oof["random_forest_estimated_error_min"].to_numpy(dtype=float),
    trip_equal_weights(oof["trip_id"]),
  )
  pooled_dummy_rmse = _weighted_rmse(
    oof["absolute_error_min"].to_numpy(dtype=float),
    oof["dummy_estimated_error_min"].to_numpy(dtype=float),
    trip_equal_weights(oof["trip_id"]),
  )
  better_folds = sum(bool(row["random_forest_better"]) for row in fold_rows)
  reliable = (
    pooled_forest_rmse <= pooled_dummy_rmse * (1 - MIN_RMSE_IMPROVEMENT)
    and better_folds >= MIN_BETTER_FOLDS
  )
  importance_frame = pd.concat(fold_importances, ignore_index=True) if reliable else pd.DataFrame()
  summary = {
    "random_forest_pooled_rmse_min": pooled_forest_rmse,
    "dummy_pooled_rmse_min": pooled_dummy_rmse,
    "random_forest_pooled_mae_min": float(np.average(
      np.abs(oof["absolute_error_min"] - oof["random_forest_estimated_error_min"]),
      weights=trip_equal_weights(oof["trip_id"]),
    )),
    "dummy_pooled_mae_min": float(np.average(
      np.abs(oof["absolute_error_min"] - oof["dummy_estimated_error_min"]),
      weights=trip_equal_weights(oof["trip_id"]),
    )),
    "better_folds": better_folds,
    "reliable_pattern_found": reliable,
    "folds": fold_rows,
  }
  return {
    "status": "completed",
    "message": "pattern met the decision rule" if reliable else "no reliable pattern found",
    "n_trips": distinct_trips,
    "oof": oof,
    "importance": importance_frame,
    "summary": summary,
  }


def error_by_route_and_progress(frame: pd.DataFrame) -> pd.DataFrame:
  if frame.empty:
    return pd.DataFrame(columns=("route_id", "progress_bin", "n_trips", "trip_weighted_mae_min"))
  prepared = frame.copy()
  prepared["progress_bin"] = pd.cut(
    prepared["progress"], bins=np.linspace(0, 1, PROGRESS_BIN_COUNT + 1), include_lowest=True,
  ).astype(str)
  prepared["trip_weight"] = trip_equal_weights(prepared["trip_id"])
  grouped = prepared.groupby(["route_id", "progress_bin"], observed=False, dropna=False)
  return grouped.apply(lambda group: pd.Series({
    "n_trips": group["trip_id"].nunique(),
    "trip_weighted_mae_min": float(np.average(group["absolute_error_min"], weights=group["trip_weight"])),
  }), include_groups=False).reset_index()


def growth_direction_summary(growth_frame: pd.DataFrame) -> dict[str, Any]:
  if growth_frame.empty:
    return {"status": "skipped", "message": "growth direction unavailable: no matching backtest growth rows"}

  from scipy.stats import theilslopes, wilcoxon

  per_trip = growth_frame.groupby(["training_legs", "trip_id"], as_index=False)["absolute_error_min"].mean()
  sizes = sorted(per_trip["training_legs"].unique())
  measured = per_trip.groupby("training_legs")["absolute_error_min"].mean()
  if len(sizes) < 2:
    return {
      "status": "not computed",
      "direction": "no clear change",
      "message": "growth direction not computed: fewer than two training sizes",
      "measured_mae_by_training_legs": {int(size): float(measured.loc[size]) for size in sizes},
    }
  slope = theilslopes(measured.to_numpy(dtype=float), np.asarray(sizes, dtype=float))
  first = per_trip.loc[per_trip["training_legs"] == sizes[0]].set_index("trip_id")["absolute_error_min"]
  last = per_trip.loc[per_trip["training_legs"] == sizes[-1]].set_index("trip_id")["absolute_error_min"]
  paired = pd.concat([first.rename("smallest"), last.rename("largest")], axis=1).dropna()
  improved = int((paired["largest"] < paired["smallest"]).sum())
  worsened = int((paired["largest"] > paired["smallest"]).sum())
  if not (paired["largest"] != paired["smallest"]).any():
    p_value = 1.0
  else:
    p_value = float(wilcoxon(paired["smallest"], paired["largest"], alternative="two-sided").pvalue)
  if p_value >= 0.05:
    direction = "no clear change"
  elif float(paired["largest"].mean()) < float(paired["smallest"].mean()):
    direction = "error fell"
  else:
    direction = "error rose"
  return {
    "status": "completed",
    "theil_sen_slope_min_per_training_leg": float(slope.slope),
    "slope_label": "descriptive; training sets overlap",
    "smallest_training_legs": int(sizes[0]),
    "largest_training_legs": int(sizes[-1]),
    "paired_trips": int(len(paired)),
    "trips_improved": improved,
    "trips_worsened": worsened,
    "wilcoxon_p_value": p_value,
    "direction": direction,
  }


def _growth_table(growth_frame: pd.DataFrame, growth_oof: pd.DataFrame) -> pd.DataFrame:
  if growth_frame.empty:
    return pd.DataFrame(columns=("training_legs", "n_legs", "measured_leg_mae_min", "rf_estimated_error_min"))
  rows = []
  for training_size, group in growth_frame.groupby("training_legs", sort=True):
    weights = trip_equal_weights(group["trip_id"])
    measured = float(np.average(group["absolute_error_min"], weights=weights))
    estimated = None
    if not growth_oof.empty:
      estimated_group = growth_oof.loc[growth_oof["training_legs"] == training_size]
      if not estimated_group.empty:
        estimated = float(np.average(
          estimated_group["random_forest_estimated_error_min"],
          weights=trip_equal_weights(estimated_group["trip_id"]),
        ))
    rows.append({
      "training_legs": int(training_size),
      "n_legs": int(group["trip_id"].nunique()),
      "measured_leg_mae_min": measured,
      "rf_estimated_error_min": estimated,
    })
  return pd.DataFrame(rows)


def pooled_score_report_lines(result: dict[str, Any]) -> list[str]:
  summary = result["summary"]
  fold_count = len(summary.get("folds", []))
  wins = summary.get("better_folds", 0)
  return [
    f"Pooled trip-weighted held-out RMSE: RF `{summary.get('random_forest_pooled_rmse_min', '—')}` min; dummy `{summary.get('dummy_pooled_rmse_min', '—')}` min.",
    f"Secondary trip-weighted MAE: RF `{summary.get('random_forest_pooled_mae_min', '—')}` min; dummy `{summary.get('dummy_pooled_mae_min', '—')}` min.",
    f"Random Forest won `{wins}` of `{fold_count}` folds by RMSE.",
  ]


def growth_rf_reliability_note(reliable: bool) -> str | None:
  if reliable:
    return None
  return "Random Forest estimates are not reliable and must not be interpreted."


def growth_rf_chart_label(reliable: bool) -> str:
  if reliable:
    return "Held-out RF error estimate"
  return "Held-out RF error estimate (Random Forest estimates are not reliable and must not be interpreted.)"


def write_analysis_charts(
  output_dir: Path,
  conditions_by_route_progress: pd.DataFrame,
  growth_table: pd.DataFrame,
  conditions_importance: pd.DataFrame,
  growth_importance: pd.DataFrame,
  *,
  growth_rf_reliable: bool,
) -> str | None:
  try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
  except ImportError:
    return "Charts skipped: matplotlib is not installed; CSVs and report were still written."

  if not growth_table.empty:
    figure, axis = plt.subplots(figsize=(8, 5))
    axis.plot(growth_table["training_legs"], growth_table["measured_leg_mae_min"], marker="o", label="Measured HGBR leg MAE")
    axis.plot(growth_table["training_legs"], growth_table["rf_estimated_error_min"], marker="o", label=growth_rf_chart_label(growth_rf_reliable))
    axis.set(xlabel="HGBR training legs", ylabel="Absolute ETA error (minutes)", title="Fixed-holdout HGBR error as training grows")
    axis.legend()
    figure.tight_layout()
    figure.savefig(output_dir / "hgbr_growth_measured_vs_rf.png", dpi=160)
    plt.close(figure)

  if not conditions_by_route_progress.empty:
    figure, axis = plt.subplots(figsize=(10, 5))
    routes = conditions_by_route_progress["route_id"].astype(str).unique().tolist()
    for route in routes:
      subset = conditions_by_route_progress.loc[conditions_by_route_progress["route_id"].astype(str) == route]
      axis.plot(subset["progress_bin"], subset["trip_weighted_mae_min"], marker="o", label=f"Route {route}")
    axis.set(xlabel="Trip progress bin", ylabel="Trip-weighted HGBR absolute error (minutes)", title="HGBR error by route and progress")
    axis.tick_params(axis="x", rotation=45)
    if len(routes) <= 12:
      axis.legend(fontsize="small")
    figure.tight_layout()
    figure.savefig(output_dir / "hgbr_error_by_route_progress.png", dpi=160)
    plt.close(figure)

  for name, importance in (("conditions", conditions_importance), ("growth", growth_importance)):
    if importance.empty:
      continue
    grouped = importance.groupby("feature")["importance_mean_rmse_increase_min"].mean().sort_values()
    figure, axis = plt.subplots(figsize=(8, max(4, len(grouped) * 0.35)))
    axis.barh(grouped.index, grouped.values, color="#3186a6")
    axis.set(xlabel="Held-out RMSE increase after permutation (minutes)", title=f"{name.title()} error-pattern permutation importance")
    figure.tight_layout()
    figure.savefig(output_dir / f"hgbr_{name}_permutation_importance.png", dpi=160)
    plt.close(figure)
  return None


def analyze_csvs(
  predictions_path: Path,
  growth_predictions_path: Path,
  output_dir: Path,
  *,
  evaluation_type: str = "backtest",
) -> Path:
  if evaluation_type not in {"backtest", "live"}:
    raise ValueError("evaluation_type must be backtest or live")
  predictions = pd.read_csv(predictions_path)
  growth_predictions = pd.read_csv(growth_predictions_path)
  conditions = filter_hgbr_rows(predictions, evaluation_type=evaluation_type)
  growth = filter_hgbr_rows(growth_predictions, evaluation_type=evaluation_type)
  if not growth.empty:
    growth["training_legs"] = pd.to_numeric(growth["training_legs"], errors="coerce")
    growth = growth.dropna(subset=["training_legs"]).copy()
  conditions_result = cross_validated_error_analysis(conditions)
  growth_result = cross_validated_error_analysis(growth, include_training_legs=True)
  growth_direction = growth_direction_summary(growth)
  by_route_progress = error_by_route_and_progress(conditions)
  growth_table = _growth_table(growth, growth_result["oof"])

  output_dir.mkdir(parents=True, exist_ok=True)
  conditions_result["oof"].to_csv(output_dir / "conditions_oof_predictions.csv", index=False)
  conditions_result["importance"].to_csv(output_dir / "conditions_permutation_importance.csv", index=False)
  by_route_progress.to_csv(output_dir / "error_by_route_progress.csv", index=False)
  growth_result["oof"].to_csv(output_dir / "growth_oof_predictions.csv", index=False)
  growth_result["importance"].to_csv(output_dir / "growth_permutation_importance.csv", index=False)
  growth_table.to_csv(output_dir / "growth_measured_vs_rf.csv", index=False)

  chart_message = write_analysis_charts(
    output_dir,
    by_route_progress,
    growth_table,
    conditions_result["importance"],
    growth_result["importance"],
    growth_rf_reliable=bool(growth_result["summary"].get("reliable_pattern_found", False)),
  )
  retrospective_description = (
    "This is a retrospective backtest of saved out-of-sample predictions, not a causal analysis."
    if evaluation_type == "backtest"
    else "This is a retrospective analysis of saved live predictions, not a causal analysis."
  )
  lines = [
    "# HGBR ETA Error Analysis", "",
    "Actual arrival times measure HGBR accuracy; Random Forest analyzes the resulting absolute-error pattern.",
    retrospective_description,
    f"Evaluation type: `{evaluation_type}`. Conditions trips used: `{conditions_result['n_trips']}`. Growth trips used: `{growth_result['n_trips']}`.", "",
    "## Conditions", "",
    conditions_result["message"],
    *pooled_score_report_lines(conditions_result), "",
    "## Growth", "",
    growth_result["message"],
    "| Training legs | Holdout trips | Measured HGBR leg MAE (min) | RF estimate from held-out folds (min) |",
    "|---:|---:|---:|---:|",
  ]
  for row in growth_table.to_dict(orient="records"):
    rf_estimate = "—" if pd.isna(row["rf_estimated_error_min"]) else f"{row['rf_estimated_error_min']:.3f}"
    lines.append(
      f"| {row['training_legs']} | {row['n_legs']} | {row['measured_leg_mae_min']:.3f} | {rf_estimate} |"
    )
  growth_reliability_note = growth_rf_reliability_note(
    bool(growth_result["summary"].get("reliable_pattern_found", False)),
  )
  if growth_reliability_note:
    lines.append(growth_reliability_note)
  lines.extend(pooled_score_report_lines(growth_result))
  lines.append("")
  lines += [
    f"Measured-error direction: `{growth_direction.get('direction', growth_direction.get('message', 'unavailable'))}`.",
    f"Theil-Sen slope: `{growth_direction.get('theil_sen_slope_min_per_training_leg', '—')}` minutes per training leg ({growth_direction.get('slope_label', 'not computed')}).",
    f"Paired trips: `{growth_direction.get('paired_trips', '—')}`; improved: `{growth_direction.get('trips_improved', '—')}`; worsened: `{growth_direction.get('trips_worsened', '—')}`; Wilcoxon p-value: `{growth_direction.get('wilcoxon_p_value', '—')}`.", "",
    "## Limitations", "",
    "- Progress and remaining distance are correlated and can share permutation importance.",
    "- The fixed holdout is small; results are descriptive and may change as more trips accumulate.",
    "- Hour and weekday patterns come from a limited number of trips.",
    "- Permutation importance shows association, not cause.",
  ]
  if chart_message:
    lines += ["", chart_message]
  report_path = output_dir / "analysis_summary.md"
  report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
  if chart_message:
    print(chart_message)
  return report_path


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--predictions", type=Path, required=True)
  parser.add_argument("--growth-predictions", type=Path, required=True)
  parser.add_argument("--output-dir", type=Path, required=True)
  parser.add_argument("--evaluation-type", choices=("backtest", "live"), default="backtest")
  args = parser.parse_args()
  print(analyze_csvs(args.predictions, args.growth_predictions, args.output_dir, evaluation_type=args.evaluation_type))


if __name__ == "__main__":
  main()
